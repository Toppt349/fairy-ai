"""Slow work for the model page, done in a thread: searching, looking at this PC, and downloads."""

import threading
from functools import partial
from time import monotonic
from urllib.parse import urlsplit

from PySide6.QtCore import QObject, QThread, Signal

from . import control_model, errorlog, setup_ai
from .core import FairyError, Provider
from .local_llm import shared
from .model_files import DownloadError


def size_words(count: int) -> str:
    return f"{count / 1e9:.2f} GB" if count >= 1e9 else f"{count / 1e6:.1f} MB"


class InstallWorker(QThread):
    progress = Signal(object, object)  # Bytes: too large for a 32-bit int
    outcome = Signal(str, object)

    def __init__(self, operation, parent):
        super().__init__(parent)
        self.operation = operation
        self.stop = threading.Event()
        self.told = 0.0

    def tell(self, got, total) -> None:
        """Bytes arrive hundreds of times a second; the window hears of them ten times."""
        if got >= total or monotonic() - self.told > 0.1:
            self.told = monotonic()
            self.progress.emit(got, total)

    def run(self):
        try:
            result = self.operation(progress=self.tell, cancelled=self.stop.is_set)
        except DownloadError as exc:
            self.outcome.emit("local_error_" + exc.code, None)
        except (ValueError, OSError):
            self.outcome.emit("local_error_file", None)
        except Exception as exc:  # noqa: BLE001 - a thread must report, not die silently
            errorlog.note(exc)
            self.outcome.emit("local_error_unknown", None)
        else:
            self.outcome.emit("", result)


class Job(QObject):
    """One piece of slow work at a time. The thread belongs to the window: leaving a page never waits for it."""

    changed = Signal()  # It started, got further or ended

    def __init__(self, main, parent=None):
        super().__init__(parent or main)
        self.main = main
        self.worker = None
        self.got = self.total = 0

    def start(self, operation, then, failed) -> None:
        """Run operation(progress, cancelled), then then(result) or failed(the key of what went wrong)."""
        if self.worker is not None:
            return
        self.then, self.failed, self.got, self.total = then, failed, 0, 0
        self.worker = worker = InstallWorker(operation, self.main)
        worker.progress.connect(self.advance)
        worker.outcome.connect(self.finish)
        worker.finished.connect(worker.deleteLater)
        worker.start()
        self.changed.emit()

    def advance(self, got, total) -> None:
        if self.worker is not None and total:
            self.got, self.total = got, total
            self.changed.emit()

    def finish(self, error: str, result) -> None:
        if self.worker is None:  # Fairy is closing
            return
        self.worker = None
        self.changed.emit()
        if error:
            self.failed(error)
        else:
            self.then(result)

    def cancel(self) -> None:
        if self.worker is not None:
            self.worker.stop.set()


class Downloads(Job):
    """What the window is downloading. It goes on when the page that asked for it is left."""

    def model(self, operation) -> None:
        had = {(m.name, bool(m.mmproj)) for m in shared().library.models()}
        self.start(operation, partial(self.model_ready, had=had), self.trouble)

    def engine(self, operation) -> None:
        self.start(operation, self.engine_ready, self.trouble)

    def setup(self) -> None:
        """The AI picked in the install window: use it, or first fetch what the installer could not."""
        plan, library = setup_ai.saved(), shared().library
        if not plan or self.worker is not None or self.main.store.preference("web_mode") == "offline":
            return
        catalog = shared().catalog
        if setup_ai.wanted(library, catalog, plan):
            self.say(self.main.t("local_setup_on"))

        def operation(progress, cancelled):
            return setup_ai.run(library, catalog, plan, progress, cancelled)

        self.start(operation, self.setup_ready, self.setup_trouble)

    def hearing(self) -> None:
        """The microphone was wanted and nothing here turns speech into text: ask, then fetch the model that does."""
        self.offer("hearing", "voice", shared().catalog.speech)

    def reading(self) -> None:
        """The voice that sounds like a person was switched on and is not here: ask, then fetch it."""
        self.offer("reading", "reading", shared().catalog.reading)

    def offer(self, words: str, part: str, speech) -> None:
        t, engine = self.main.t, shared()
        if self.main.store.preference("web_mode") == "offline":
            return self.say(t(words + "_missing") + " " + t("local_offline"), "danger")
        if self.worker is not None:
            return self.say(t(words + "_missing") + " " + t("local_busy"), "danger")
        body = t(
            words + "_confirm",
            size=size_words(sum(item.bytes for item in speech.files)),
            source=urlsplit(speech.files[0].url).hostname,
            licence=speech.license,
            folder=engine.library.folder,
        )
        if self.main.confirm(t(words + "_title"), body, t("local_download")):
            setup_ai.save({**setup_ai.saved(), part: True})  # Goes on at the next start if it is cut short
            self.setup()

    def setup_ready(self, installed) -> None:
        setup_ai.forget()
        if installed is not None:
            self.model_ready(installed)
        else:
            self.say(self.main.t("local_setup_done"))

    def setup_trouble(self, error: str) -> None:
        if error == "local_error_cancelled":  # The user stopped it: not again at the next start
            setup_ai.forget()
        self.trouble(error)

    @property
    def share(self) -> float:
        return self.got / self.total if self.total else 0.0

    def words(self) -> str:
        if not self.total:
            return self.main.t("local_working")
        if self.got >= self.total:
            return self.main.t("local_checking")
        return self.main.t("local_got", done=size_words(self.got), total=size_words(self.total))

    def say(self, text: str, tone: str = "muted") -> None:
        """On the settings page when it is open, else on the Island and, as that may be off, by the message box."""
        page = self.main.settings_page
        if page is not None:
            page.tell(text, tone)
        else:
            self.main.island.say_notice(text)
            self.main.status.setText(text)

    def model_ready(self, installed, had=()) -> None:
        """Talk with it when there is no other model, or when it was here before (`had`): then "Use this one" was
        pressed and only the engine was missing. A new file is only told about, and never in the middle of a chat."""
        main = self.main
        if control_model.HOLO.search(installed.name):  # Made to point at a screen, not to talk
            self.say(main.t("local_installed_control", name=installed.name))
        elif not main.answering() and (
            self.nothing_to_talk_with()
            or (main.settings_page is not None and (installed.name, bool(installed.mmproj)) in had)
        ):
            try:
                main.use_local_model(installed.name)
            except FairyError as error:
                self.say(main.t.error(error.code), "danger")
        else:
            self.say(main.t("local_installed", name=installed.name))

    def nothing_to_talk_with(self) -> bool:
        """No chat model was chosen, or its file is gone."""
        chat = self.main.profile
        return not chat.model or (chat.provider is Provider.FAIRY and shared().library.find(chat.model) is None)

    def engine_ready(self, build: str) -> None:
        self.say(self.main.t("engine_switched", build=build))

    def trouble(self, error: str) -> None:
        self.say(self.main.t(error), "danger")

    def close(self) -> None:
        """Fairy is closing: what was downloaded so far is kept for next time."""
        self.worker = None
        for worker in self.main.findChildren(InstallWorker):
            worker.stop.set()
            # shortcut: waits for a checksum already running; make hashing cancellable if closing feels stuck
            worker.wait()
