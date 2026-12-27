"""Settings > AI models, for this PC: the models you have, and new ones from Hugging Face."""

import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

from PySide6.QtCore import QEvent, QObject, QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QMenu,
    QProgressBar,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import control_model, hub, setup_ai
from .core import FairyError, Provider
from .icons import icon
from .local_task import Job, size_words
from .model_files import (
    Extra,
    Model,
    absent,
    extras,
    find_models,
    install,
    install_engine,
    install_files,
    load_catalog,
    missing,
)
from .thai_text import ZWSP
from .uninstall import erase, tidy, total
from .widgets import FlowLayout, FormRows, Select, Toggle, button, label
from .workspace import memory

# (label key, words to search, order)
QUICK = (
    ("thai", "typhoon", "fit"),
    ("gemma", "gemma", "fit"),
    ("qwen", "qwen", "fit"),
    ("llama", "llama", "fit"),
    ("code", "coder", "fit"),
    ("vision", "vl", "fit"),
    ("new", "", "lastModified"),
)
ORDERS = ("fit", *hub.ORDERS)  # "fit": what runs well here first, then the most downloaded
FIT_COLORS = {"gpu": "#2FA866", "mixed": "#D08A1E", "big": "#D9485A", "here": "#2FA866"}
FIT_RANK = {"gpu": 0, "mixed": 1, "": 2, "big": 3}
SHOWN = 8  # Results on show before "show more"
GGUF = "GGUF (*.gguf)"


@dataclass(frozen=True)
class Offer:
    """One thing that can be installed. `wanted` and `operation` take whether it should see pictures."""

    name: str
    text: str  # Its line in the list of files
    licence: str
    wanted: Callable  # The files still to be downloaded
    operation: Callable  # The work itself, for the downloads
    big: bool = False


class Dot(QWidget):
    """A colour beside words that say the same."""

    def __init__(self, color: str):
        super().__init__()
        self.color = QColor(color)
        self.setFixedSize(8, 8)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self.color)
        p.drawEllipse(self.rect())


def breakable(text) -> str:
    """A file name or path that may go on to the next line after its marks."""
    text = str(text)
    for mark in "-_./\\":
        text = text.replace(mark, mark + ZWSP)
    return text


def short_names(names: list[str]) -> list[str]:
    """File names without the words they all begin with: what is left is the kind, such as Q4_K_M."""
    shared = os.path.commonprefix(names) if len(names) > 1 else ""
    start = max(shared.rfind(mark) for mark in "-./") + 1
    return [name[start:].removesuffix(".gguf") for name in names]


def wrapped(text: str, **properties):
    item = label(text, **properties)
    item.setWordWrap(True)
    return item


class Fitted:
    """As tall as its wrapped words need at its width.

    Qt guesses the height of wrapped words for a narrower width, and a form goes by that guess
    when its rows come and go.
    """

    def fitted(self, size: QSize) -> QSize:
        height = self.heightForWidth(self.width())
        return size if height < 0 else QSize(size.width(), height)

    def sizeHint(self) -> QSize:
        return self.fitted(super().sizeHint())

    def minimumSizeHint(self) -> QSize:
        return self.fitted(super().minimumSizeHint())


class Row(Fitted, QWidget):
    def __init__(self):
        super().__init__()
        grow(self)


class Rows(Fitted, FormRows):
    """A list of rows inside a card."""

    def __init__(self):
        super().__init__()
        grow(self)

    def event(self, event) -> bool:
        done = super().event(event)
        if event.type() == QEvent.Type.LayoutRequest:
            self.updateGeometry()  # The card measured the list while its last rows were still coming
        return done


def grow(widget) -> None:
    # Qt's form never makes a field taller than its size hint unless the field may grow
    widget.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.MinimumExpanding)


def drop_row(form, widget=None) -> None:
    """Take one row away. It goes a moment later: the button pressed in it is still at work."""
    taken = form.takeRow(0 if widget is None else widget).fieldItem.widget()
    taken.hide()
    taken.deleteLater()


def tab_through(first, rows, *last) -> None:
    """The Tab key goes down the page: rows are made after what stands below them."""
    form, stops = rows.form, [first]
    for number in range(form.rowCount()):
        row = form.itemAt(number, form.ItemRole.SpanningRole).widget()
        inside = row.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
        stops += [item for item in inside if item.focusPolicy() != Qt.FocusPolicy.NoFocus]
    stops += last
    for before, after in zip(stops, stops[1:]):
        QWidget.setTabOrder(before, after)


def drives() -> list[tuple[str, int]]:
    """Each drive that can be read, with its free bytes."""
    found = []
    for drive in os.listdrives() if hasattr(os, "listdrives") else []:
        try:
            found.append((drive, shutil.disk_usage(drive).free))
        except OSError:
            continue  # An empty card reader or disc drive
    return found


class Models(QObject):
    """The cards "mine" and "find" of the settings page, and the line of a running download."""

    def __init__(self, page, section, engine):
        super().__init__(page)
        self.page, self.main, self.t = page, page.host, page.t
        self.engine, self.library = engine, engine.library
        self.catalog = load_catalog()
        self.search, self.files, self.installer = hub.search, hub.repo_files, install_files
        self.starter = install
        self.card = None  # Bytes of memory on the graphics card, once asked
        self.repos, self.panel = [], None
        self.job = Job(self.main, self)
        self.downloading = False
        self.build_mine(section("mine"))
        self.build_find(section("find"))
        self.build_loading()
        self.job.changed.connect(self.show_state)
        self.main.downloads.changed.connect(self.show_state)
        self.show_start()
        self.refresh()

    # What is on this PC

    def build_mine(self, form) -> None:
        t = self.t
        self.empty = wrapped(t("local_empty"))
        form.addRow(self.empty)
        self.recommend = button(t("local_recommend"), primary=True)
        self.recommend.clicked.connect(lambda: self.page.show_section("find"))
        form.addRow(self.recommend)
        self.mine = Rows()
        form.addRow(self.mine)
        line = QHBoxLayout()
        line.setSpacing(8)
        self.folder_models = button(t("local_scan"))
        self.folder_models.clicked.connect(self.use_folder)
        self.own = button(t("local_own"))
        self.own.clicked.connect(self.use_own)
        line.addWidget(self.folder_models)
        line.addWidget(self.own)
        line.addStretch(1)
        form.addRow(line)
        self.others_title = wrapped(t("models_others"), rowName=True)
        form.addRow(self.others_title)
        self.others = Rows()
        form.addRow(self.others)
        self.elsewhere = wrapped(t("models_elsewhere"), note=True)
        form.addRow(self.elsewhere)

    def row(self, name: str, about: str, *ends) -> QWidget:
        """A name with a line of facts under it, and at the right edge what can be done with it."""
        held = Row()
        line = QHBoxLayout(held)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(10)
        words = QVBoxLayout()
        words.setSpacing(3)
        words.addWidget(wrapped(breakable(name), rowName=True))
        held.about = wrapped(about, note=True)
        words.addWidget(held.about)
        line.addLayout(words, 1)
        for item in ends:
            line.addWidget(item, 0, Qt.AlignmentFlag.AlignVCenter)
        return held

    def in_use(self) -> str:
        """The model on this PC that Fairy talks with, if it is one."""
        store = self.page.store
        if store.preference("provider") != Provider.FAIRY:
            return ""
        return store.profile(Provider.FAIRY).model

    def refresh(self) -> None:
        """List the models again, the one in use first."""
        shown, using, form = self.library.models(), self.in_use(), self.mine.form
        while form.rowCount():
            drop_row(form)
        self.used_row = None
        for model in sorted(shown, key=lambda m: m.name != using):
            form.addRow(self.mine_row(model, model.name == using))
        halves = [m for m in self.library.listed() if m.leaving and m.path.is_file()]
        for model in halves:
            form.addRow(self.half_row(model))
        tab_through(self.recommend, self.mine, self.folder_models, self.own)
        self.show_others()
        self.mine.setVisible(bool(shown or halves))
        self.empty.setVisible(not shown)
        self.recommend.setVisible(not shown)
        self.page.name_tab("mine", len(shown))
        self.show_folder()
        self.show_state()
        self.tick()

    def mine_row(self, model, using: bool) -> QWidget:
        t = self.t
        facts = [size_words(model.path.stat().st_size)]
        if model.mmproj:
            facts.append(t("models_sees"))
        facts.append(t("models_owned" if model.owned else "models_yours"))
        words, taken = ("models_use", "models_using"), using
        if control_model.HOLO.search(model.name):  # Made for the screen: it never becomes the chat model here
            words = "models_screen_use", "models_screen_using"
            taken = self.jobs(self.library, self.chat())["screen"] == (Provider.FAIRY, model.name)
            facts += [t("models_talks_too")] if using else []
        if taken:
            end = label(t(words[1]), accent=True)
        else:
            end = button(t(words[0]))
            end.setAccessibleName(f"{t(words[0])}: {model.name}")
            end.clicked.connect(lambda: self.use(model))
        more = button("", iconButton=True)
        more.setFixedSize(32, 32)
        more.setIcon(icon("dots", self.page.colors.muted, 16, self.page.devicePixelRatioF()))
        more.setToolTip(t("models_more"))
        more.setAccessibleName(f"{t('models_more')}: {model.name}")
        more.clicked.connect(lambda: self.pop_up(self.model_menu(model), more))
        row = self.row(model.name, " · ".join(facts), end, more)
        row.setToolTip(str(model.path))
        if using:
            self.used_row, row.model, row.facts = row, model.name, row.about.text()
        return row

    def half_row(self, model) -> QWidget:
        """A model of which something could not be deleted yet."""
        files = self.library.files_of(model, strays=True)
        about = self.t("models_half", count=len(files), size=size_words(total(files)))
        end = button(self.t("models_go_on"))
        end.setAccessibleName(f"{self.t('models_go_on')}: {model.name}")
        end.clicked.connect(lambda: self.drop(model))
        row = self.row(model.name, about, end)
        row.setToolTip(str(model.path))
        return row

    def show_others(self) -> None:
        """The AI here that is no model of the list, with the room it takes."""
        found, form = extras(self.library, self.catalog), self.others.form
        if camera := getattr(self.main, "camera", None):
            from .camera.models import MODELS

            files = tuple(p for key in MODELS if (p := camera.models.path(key)).is_file())
            found += [Extra("camera", "", files)] if files else []
        while form.rowCount():
            drop_row(form)
        for extra in found:
            form.addRow(self.other_row(extra))
        tab_through(self.own, self.others)
        for item in (self.others_title, self.others, self.elsewhere):
            item.setVisible(bool(found))

    def other_row(self, extra) -> QWidget:
        t, title = self.t, self.t("models_other_" + extra.kind, name=extra.name)
        facts = [size_words(total(extra.files))]
        if extra.known:
            facts.append(t("models_effect_" + extra.kind))
            end, press = button(t("models_uninstall")), lambda: self.drop_extra(extra, title)
        else:  # In a folder shared with other programs, and nothing says that Fairy fetched it
            facts.append(t("models_unknown"))
            end = button(t("search_folder_open"))
            press = lambda: os.startfile(extra.files[0].parent)  # noqa: E731, S606 - listed on this page
        end.setAccessibleName(f"{end.text()}: {title}")
        end.clicked.connect(press)
        row = self.row(title, " · ".join(facts), end)
        row.setToolTip(str(extra.files[0]))
        return row

    def tick(self) -> None:
        """Whether the model in use is loaded, and where it runs."""
        if self.used_row is None:
            return
        # Another one may be loaded: the model that works the screen
        stats = self.engine.stats() if self.engine.running(self.used_row.model) else None
        state = self.t("models_waiting")
        if stats is not None:
            state = self.t("models_loaded", device=stats.device)
            if stats.write_speed:
                state += " · " + self.t("perf_speed", value=f"{stats.write_speed:.0f}")
        self.used_row.about.setText(f"{self.used_row.facts} · {state}")

    def pop_up(self, menu: QMenu, under) -> None:
        menu.exec(under.mapToGlobal(QPoint(0, under.height())))
        menu.deleteLater()

    def model_menu(self, model) -> QMenu:
        menu = QMenu(self.page)
        eyes = menu.addAction(self.t("models_eyes_off" if model.mmproj else "models_eyes_on"))
        eyes.triggered.connect(lambda: self.vision(model))
        menu.addSeparator()
        if not model.owned:
            off = menu.addAction(self.t("models_forget"))
            off.triggered.connect(lambda: self.drop(model, delete=False))
        size = size_words(total(self.library.files_of(model, strays=True)))
        words = "models_uninstall" if model.owned else "models_erase"
        gone = menu.addAction(f"{self.t(words)} ({size})…")
        gone.triggered.connect(lambda: self.drop(model))
        return menu

    def use(self, model) -> None:
        """Talk with this model; the engine that runs it is fetched first when there is none."""
        if control_model.HOLO.search(model.name):
            self.use_for_screen(model)
            return
        if not self.library.engine_exe(self.catalog.engine):
            if self.engine_allowed():
                self.main.downloads.model(
                    self.starting(False, existing=model.path, mmproj=model.mmproj)
                )
            return
        try:
            self.main.use_local_model(model.name)
        except FairyError as error:
            self.page.say(error)

    def use_for_screen(self, model) -> None:
        """Work the screen with this model. The chat model stays as it is."""
        engine = self.catalog.engine
        self.assign(control_model.KEY, control_model.value(Provider.FAIRY, model.name), model.name)
        self.main.apply_settings()
        self.refresh()
        self.page.tell(self.t("models_screen_set", name=model.name), "accent")
        if not self.library.engine_exe(engine) and self.engine_allowed():

            def operation(progress, cancelled):
                install_engine(self.library, engine, progress=progress, cancelled=cancelled)
                return engine.build

            self.main.downloads.engine(operation)

    def assign(self, key: str, value: str, name: str = "") -> None:
        """Save who does a job, also in the settings' own list: the page saves again what that shows."""
        self.page.store.set_preference(key, value)
        box = getattr(self.page, key, None)  # `control_model` and `control_guide`
        if box is not None:
            box.blockSignals(True)
            if box.findData(value) < 0:
                box.addItem(name, value)
            box.setCurrentIndex(box.findData(value))
            box.blockSignals(False)

    def may_download(self) -> bool:
        """One download at a time, and none when the user stays offline."""
        if self.offline or self.main.downloads.worker is not None:
            self.page.tell(self.t("local_offline" if self.offline else "local_busy"), "danger")
            return False
        return True

    def engine_allowed(self) -> bool:
        """With the user's own files only the engine may be missing: ask before fetching it."""
        if not self.may_download():
            return False
        engine = self.catalog.engine
        body = self.t(
            "local_engine_confirm",
            size=size_words(engine.file.bytes),
            source=urlsplit(engine.file.url).hostname,
            folder=self.library.folder,
        )
        return self.main.confirm(self.t("local_button"), body, self.t("local_download"))

    def starting(self, eyes: bool, **options) -> Callable:
        def operation(progress, cancelled):
            return self.starter(
                self.library, self.catalog, eyes, progress=progress, cancelled=cancelled, **options
            )

        return operation

    def use_own(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self.page, self.t("local_pick"), "", GGUF)
        if not path:
            return
        eyes, _ = QFileDialog.getOpenFileName(
            self.page, self.t("local_pick_vision"), str(Path(path).parent), GGUF
        )
        self.add([(Path(path), Path(eyes) if eyes else None)])

    def use_folder(self) -> None:
        """Take every model under a folder the user already has; nothing is copied."""
        folder = QFileDialog.getExistingDirectory(self.page, self.t("local_scan_pick"))
        if not folder:
            return
        eyes = QFileDialog.getExistingDirectory(self.page, self.t("local_scan_vision"), folder)
        found = find_models(Path(folder), Path(eyes) if eyes else None)
        if found:
            self.add(found)
        else:
            self.page.tell(self.t("local_scan_none"), "danger")

    def add(self, found) -> None:
        """List the user's own files; a single one is used at once."""
        try:
            added = [self.library.add_existing(path, eyes) for path, eyes in found]
        except (OSError, ValueError):
            self.refresh()
            self.page.tell(self.t("local_error_file"), "danger")
            return
        self.refresh()
        self.page.tell(self.t("models_added", count=len(added)))
        if len(added) == 1:
            self.use(added[0])

    # Who does what, and what happens when a model goes

    def chat(self):
        store = self.page.store
        return store.profile(Provider(store.preference("provider", Provider.LM_STUDIO)))

    def jobs(self, library, chat) -> dict:
        """Which model does which job, asked of the code that picks them."""
        store = self.page.store
        screen = control_model.resolve(store, library, chat)
        found = {"chat": (chat.provider, chat.model), "screen": (screen.provider, screen.model)}
        if screen.provider is Provider.FAIRY:
            found["helper"] = Provider.FAIRY, control_model.guide(store, library) or ""
        return found

    def heirs(self, name: str) -> dict[str, str]:
        """The jobs a model on this PC has now, each with the model that takes over; "" is none."""
        rest = [m for m in self.library.models() if m.name != name]
        without = SimpleNamespace(
            models=lambda: rest, find=lambda wanted: next((m for m in rest if m.name == wanted), None)
        )
        chat, gone = self.chat(), (Provider.FAIRY, name)
        before = self.jobs(self.library, chat)
        if before["chat"] == gone:
            talkers = [m.name for m in rest if not control_model.HOLO.search(m.name)]
            liked = [n for n in self.page.store.local_chat_models() if n in talkers]
            chat = replace(chat, model=next(iter(liked + talkers), ""))
        after = self.jobs(without, chat)
        return {job: after.get(job, gone)[1] for job, who in before.items() if who == gone}

    def hand_over(self, name: str, heirs: dict[str, str]) -> None:
        """Nothing goes on naming a model that is gone: the next question starts another, or asks to choose one."""
        store = self.page.store
        named = (control_model.KEY, control_model.value(Provider.FAIRY, name), control_model.AUTO)
        for key, value, rest in (named, (control_model.GUIDE, name, "")):
            if store.preference(key) == value:
                self.assign(key, rest)
            box = getattr(self.page, key, None)
            if box is not None and box.findData(value) >= 0:
                box.removeItem(box.findData(value))
        if "chat" in heirs:
            self.main.use_local_model(heirs["chat"])
            return
        saved, provider = store.profile(Provider.FAIRY), store.preference("provider")
        if saved.model == name:  # Kept for when the user comes back from an online one
            store.save_settings(
                replace(saved, model=""), self.t.language, store.preference("theme", "dark")
            )
            store.set_preference("provider", provider)
        if heirs:
            self.main.apply_settings()

    def busy(self) -> bool:
        """Whether something at work may need the files; if so the user is told."""
        if getattr(self.main, "_live_session_active", False):
            key = "models_live"
        elif self.main.answering():  # The answer on its way may come from this very file
            key = "models_busy"
        elif self.main.downloads.worker is not None:
            key = "local_busy"
        else:
            return False
        self.page.tell(self.t(key), "danger")
        return True

    def close_engines(self, running: str = "") -> None:
        """End the engines Fairy started: a deleted file keeps its room until the last of them lets go of it."""
        from .freefall import picker

        for engine in (self.engine, picker.engine()):
            if not running or engine.running(running):
                engine.close()

    def listing(self, files, whole=False) -> str:
        """How much goes and from where; `whole`: each file with its full path."""
        files = [*files[-1:], *files[:-1]]  # The model itself first
        whole = whole or len({p.anchor for p in files}) > 1  # On two drives they share no folder
        home = None if whole else Path(os.path.commonpath([p.parent for p in files]))
        names = [f"• {breakable(p.relative_to(home) if home else p)}" for p in files[:SHOWN]]
        names += ["…"] if len(files) > SHOWN else []
        size = self.t("models_room", size=size_words(total(files)), count=len(files))
        where = [self.t("models_place", folder=breakable(home))] if home else []
        return "\n".join([size, *where, *names])

    def drop(self, model, delete=True) -> None:
        """Take a model off the list, and with `delete` its files off the disk, once the user has read what goes."""
        if self.busy():
            return
        t, heirs = self.t, self.heirs(model.name)
        words, last = "models_forget", "models_confirm_forget"
        if delete:
            words, last = "models_erase", "models_confirm_erase"
            if model.owned:
                words, last = "models_uninstall", "models_confirm_uninstall"
        files = self.library.files_of(model, strays=True) if delete else []
        jobs = [
            t("models_job_next" if heir else "models_job_none", job=t("models_job_" + job), name=heir)
            for job, heir in heirs.items()
        ]
        parts = [model.name, self.listing(files, whole=not model.owned) if files else ""]
        parts += ["\n".join([t("models_jobs"), *jobs]) if jobs else "", t(last)]
        if not self.main.confirm(t(words), "\n\n".join(filter(None, parts)), t(words)) or self.busy():
            return
        self.close_engines()
        try:
            done = self.library.remove(model.name, delete_files=delete, theirs=True)
        except OSError:  # The list could not be written
            self.refresh()
            self.page.tell(t("local_error_space"), "danger")
            return
        self.close_engines(running=model.name)  # Started again by a question in between
        if done.freed or not done.left:
            self.hand_over(model.name, heirs)
        self.refresh()
        if delete:
            self.tell_removed(done)
        else:
            self.page.tell(t("models_forgotten"))

    def drop_extra(self, extra, title: str) -> None:
        """Delete a part of Fairy's AI that is no chat model."""
        t, words = self.t, self.t("models_uninstall")
        if self.busy():
            return
        parts = title, self.listing(extra.files), t("models_effect_" + extra.kind)
        body = "\n\n".join((*parts, t("models_confirm_uninstall")))
        if not self.main.confirm(words, body, words) or self.busy():
            return
        voice = self.main.voice if extra.kind in ("speech", "reading") else None
        listening = voice is not None and voice.process is not None and voice.armed
        if voice is not None:
            voice.stop()  # It holds the files open
        elif extra.kind == "camera":
            self.main.camera.close()
        elif extra.kind == "parts":
            setup_ai.forget()  # Else the next start goes on with them
        done = erase(extra.files)
        for path in extra.files:
            tidy(path)
        if listening:
            from .voice_audio import can_hear

            if can_hear():
                voice.start(True)
        self.refresh()
        self.tell_removed(done)

    def tell_removed(self, done) -> None:
        """What the disk says afterwards, never more."""
        t, freed = self.t, size_words(done.freed)
        if not done.left:
            self.page.tell(t("models_removed", size=freed), "accent")
            return
        head = t("models_left_some", size=freed) if done.freed else t("models_left_all")
        names = ", ".join(p.name for p in done.left[:3]) + (" …" if len(done.left) > 3 else "")
        rest = t("models_left", files=breakable(names), size=size_words(total(done.left)))
        why = t("models_left_busy" if done.busy else "models_left_denied")
        self.page.tell(f"{head} {rest} {why}", "danger")

    def vision(self, model) -> None:
        path = None
        if not model.mmproj:
            chosen, _ = QFileDialog.getOpenFileName(
                self.page, self.t("models_eyes_on"), str(model.path.parent), GGUF
            )
            if not chosen:
                return
            path = Path(chosen)
        try:
            self.library.set_vision(model.name, path)  # The next question loads it the new way
        except (OSError, ValueError):
            self.page.tell(self.t("local_error_file"), "danger")
            return
        self.refresh()

    # New models

    def build_find(self, form) -> None:
        t = self.t
        line = QHBoxLayout()
        line.setSpacing(8)
        self.words = QLineEdit(placeholderText=t("search_words"))
        self.words.setAccessibleName(t("search_words"))
        self.words.setClearButtonEnabled(True)
        self.words.returnPressed.connect(self.search_now)
        self.order = Select()
        self.order.setAccessibleName(t("search_order"))
        for key in ORDERS:
            self.order.addItem(t("search_order_" + key), key)
        self.go = button(t("search_go"))
        self.go.clicked.connect(self.search_now)
        line.addWidget(self.words, 1)
        line.addWidget(self.order)
        line.addWidget(self.go)
        form.addRow(line)
        chips = QWidget()
        chips.setProperty("note", True)  # Belongs to the search above it
        flow = FlowLayout(chips, 6)
        grow(chips)
        self.quick = {}
        for key, words, order in QUICK:
            chip = button(t("search_quick_" + key), quick=True)
            chip.clicked.connect(lambda checked=False, w=words, o=order: self.search_for(w, o))
            self.quick[key] = chip
            flow.addWidget(chip)
        form.addRow(chips)
        self.results = Rows()
        form.addRow(self.results)
        self.more = button("", flat=True)
        self.more.clicked.connect(self.show_rest)
        self.more.hide()
        form.addRow(self.more)
        self.where = wrapped("")
        self.change = button(t("search_folder_change"))
        self.change.clicked.connect(lambda: self.pop_up(self.folder_menu(), self.change))
        place = Row()
        line = QHBoxLayout(place)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(18)
        line.addWidget(self.where, 1)
        line.addWidget(self.change)
        form.addRow(place)
        self.sent = wrapped("", note=True)
        form.addRow(self.sent)

    @property
    def offline(self) -> bool:
        return self.page.store.preference("web_mode") == "offline"

    def show_state(self) -> None:
        """What can be pressed now, and how far the download is."""
        downloads, online = self.main.downloads, not self.offline
        running = downloads.worker is not None
        ended, self.downloading = self.downloading and not running, running
        for item in (self.go, *self.quick.values()):
            item.setEnabled(online and self.job.worker is None)
        for item in (self.folder_models, self.own, self.change):
            item.setEnabled(not running)
        self.sent.setText(self.t("search_subtitle" if online else "local_offline"))
        self.show_offer()
        self.loading.setVisible(running)
        self.got.setText(downloads.words())
        self.bar.setValue(int(downloads.share * 1000))
        if ended:  # Something may have arrived
            if self.panel is None and self.job.worker is None:  # Not while a file is being chosen
                self.show_found()
            self.refresh()

    def build_loading(self) -> None:
        """The running download, on show above the cards whichever tab is open."""
        self.loading = QWidget()
        lines = QVBoxLayout(self.loading)
        lines.setContentsMargins(0, 8, 0, 4)
        lines.setSpacing(4)
        top = QHBoxLayout()
        self.got = label("", muted=True)
        self.stop = button(self.t("cancel"), flat=True)
        self.stop.clicked.connect(self.main.downloads.cancel)
        top.addWidget(self.got, 1)
        top.addWidget(self.stop)
        lines.addLayout(top)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setAccessibleName(self.t("local_progress"))
        lines.addWidget(self.bar)

    def show_folder(self) -> None:
        folder = self.library.folder
        existing = next((p for p in (folder, *folder.parents) if p.exists()), None)
        free = size_words(shutil.disk_usage(existing).free) if existing else "?"  # Drive gone
        self.where.setText(self.t("local_place", folder=breakable(folder), free=free))

    def folder_menu(self) -> QMenu:
        menu = QMenu(self.page)
        for name, free in drives():
            item = menu.addAction(self.t("search_drive_item", drive=name, free=size_words(free)))
            item.triggered.connect(
                lambda _=False, drive=name: self.use_location(Path(drive) / "Fairy Models")
            )
        menu.addSeparator()
        menu.addAction(self.t("search_folder_pick")).triggered.connect(self.choose_folder)
        look = menu.addAction(self.t("search_folder_open"))
        look.triggered.connect(self.show_in_explorer)
        look.setEnabled(self.library.folder.is_dir())  # Made by the first download
        return menu

    def show_in_explorer(self) -> None:
        folder = self.library.folder
        if folder.is_dir():
            os.startfile(folder)  # noqa: S606 - the folder the user chose

    def choose_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self.page, self.t("search_folder_change"), str(self.library.folder)
        )
        if chosen:
            self.use_location(Path(chosen))

    def use_location(self, folder: Path) -> None:
        try:
            self.library.set_folder(folder)
        except OSError:
            self.page.tell(self.t("local_folder_denied"), "danger")
            return
        self.page.tell(self.t("search_folder_set"))
        self.show_folder()

    def show_results(self, held) -> None:
        self.shut()
        while self.results.form.rowCount():
            drop_row(self.results.form)
        for row in held:
            self.results.form.addRow(row)
        self.order_results()
        self.results.setVisible(self.results.form.rowCount() > 0)
        self.more.hide()

    def order_results(self) -> None:
        tab_through(self.quick["new"], self.results, self.more, self.change)

    def show_start(self) -> None:
        """Before a search: the model Fairy is made for, unless it is here in full."""
        model, engine = self.catalog.models[0], self.catalog.engine
        self.show_results([])
        if not missing(self.library, self.catalog, True):
            return
        offer = Offer(
            model.file.name.removesuffix(".gguf"),
            "",
            model.license,
            lambda eyes: [item for item, _ in missing(self.library, self.catalog, eyes)],
            self.starting,
        )
        size = size_words(model.file.bytes + engine.file.bytes)
        get = button(self.t("search_install"))
        get.setAccessibleName(f"{self.t('search_install')} {offer.name}")
        row = self.row(offer.name, self.t("local_suggested", size=size), get)
        get.clicked.connect(lambda: self.open(row, [offer], eyes=model.mmproj.bytes))
        self.show_results([row])

    def search_for(self, words: str, order: str) -> None:
        self.words.setText(words)
        self.order.setCurrentIndex(self.order.findData(order))
        self.search_now()

    def search_now(self) -> None:
        words, order = self.words.text().strip(), self.order.currentData()
        if self.offline or self.job.worker is not None:
            return
        if not (words or order in hub.NEWEST):
            self.repos = []
            self.show_found()
            return

        def look(**_):
            found = self.search(words, sort="downloads" if order == "fit" else order)
            return found, self.card or self.engine.card_memory()

        self.page.tell(self.t("search_busy"))
        self.job.start(look, lambda result: self.show_repos(order, *result), self.trouble)

    def trouble(self, error: str) -> None:
        self.page.tell(self.t(error), "danger")

    def fit_of(self, size: int) -> str:
        ram = memory()
        return hub.fit(size, self.card, ram.total if ram else 0)

    def guess(self, repo) -> str:
        """How the usual file of a model would run here, as far as its name says how big it is."""
        size = hub.likely_bytes(hub.describe(repo.id)[3])
        fit = self.fit_of(size) if size else ""
        return fit if self.card or fit == "big" else ""

    def show_repos(self, order: str, repos, card) -> None:
        self.card = card
        if order == "fit":
            repos = sorted(repos, key=lambda repo: FIT_RANK[self.guess(repo)])
        self.repos = repos
        self.page.tell(self.t("model_count" if repos else "search_none", count=len(repos)))
        self.show_found()

    def show_found(self) -> None:
        """What the last search found, or the suggestion that stands there before one."""
        if not self.repos:
            self.show_start()
            return
        self.show_results(self.repo_rows(self.repos[:SHOWN]))
        self.more.setText(self.t("search_more", count=len(self.repos) - SHOWN))
        self.more.setVisible(len(self.repos) > SHOWN)

    def show_rest(self) -> None:
        self.more.hide()
        for row in self.repo_rows(self.repos[SHOWN:]):
            self.results.form.addRow(row)
        self.order_results()

    def repo_rows(self, repos) -> list[QWidget]:
        here = [model.path.as_posix() for model in self.library.models()]
        return [self.repo_row(repo, any(f"/{repo.id}/" in path for path in here)) for repo in repos]

    def repo_row(self, repo, here: bool) -> QWidget:
        """What kind of model it is, how it would run on this PC, and a button to get it."""
        t = self.t
        name, author, family, size, tags = hub.describe(repo.id)
        if repo.gated:
            return self.row(name, t("search_gated", author=author))
        facts = [family] if family else []
        facts += [t("search_size", size=size)] if size else []
        facts += [t("search_tag_" + tag) for tag in tags]
        facts += [t("search_by", author=author), t("search_count", count=f"{repo.downloads:,}")]
        facts += [t("search_updated", date=repo.updated)] if repo.updated else []
        ends, fit = [], "here" if here else self.guess(repo)
        if fit:
            ends += [Dot(FIT_COLORS[fit]), label(t("search_fit_" + fit), note=True)]
        get = button(t("search_install"))
        get.setAccessibleName(f"{t('search_install')} {name}")
        row = self.row(name, " · ".join(facts), *ends, get)
        row.setToolTip(repo.id)
        get.clicked.connect(lambda: self.open_repo(repo, row))
        return row

    def open_repo(self, repo, row) -> None:
        if self.offline or self.job.worker is not None:
            return

        def read(**_):
            return self.files(repo.id), self.card or self.engine.card_memory()

        self.page.tell(self.t("search_busy"))
        self.job.start(read, lambda result: self.show_files(row, *result), self.trouble)

    def show_files(self, row, found, card) -> None:
        self.card = card
        self.page.tell(self.t("settings_live" if found.models else "search_no_files"))
        if not found.models:
            return
        fits = [self.fit_of(choice.bytes) for choice in found.models]
        best = hub.recommended(found.models, fits)
        # The smallest vision file: the card has little room to spare
        eyes = min(found.vision, key=lambda c: c.bytes).files[0] if found.vision else None
        names = short_names([choice.label for choice in found.models])
        offers = [
            self.offer(found, choice, name, eyes, fit, suggested=number == best)
            for number, (choice, name, fit) in enumerate(zip(found.models, names, fits))
        ]
        self.open(row, offers, max(0, best), eyes.bytes if eyes else 0)

    def offer(self, found, choice, name: str, eyes, fit: str, *, suggested: bool) -> Offer:
        model = Model(found.repo, found.revision, found.license, choice.files[0], eyes)

        def wanted(see):
            files = (*choice.files, *((eyes,) if see else ()))
            return [item for item, _ in absent(self.library, self.catalog.engine, model, files)]

        def operation(see):
            return lambda progress, cancelled: self.installer(
                self.library,
                self.catalog,
                found.repo,
                found.revision,
                choice.files,
                eyes if see else None,
                progress=progress,
                cancelled=cancelled,
            )

        text = f"{name} · {size_words(choice.bytes)} · {self.t('search_fit_' + fit)}"
        return Offer(
            found.repo,
            self.t("search_best") + text if suggested else text,
            found.license or self.t("search_unknown_license"),
            wanted,
            operation,
            fit == "big",
        )

    def open(self, row, offers, best=0, eyes=0) -> None:
        """Under the chosen row: which file, whether it should see pictures, and the download itself."""
        self.shut()
        self.offers = offers
        self.panel = Row()
        self.panel.setProperty("note", True)  # Belongs to the row above it
        lines = QVBoxLayout(self.panel)
        lines.setContentsMargins(0, 0, 0, 6)
        lines.setSpacing(10)
        self.file = Select()
        self.file.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.file.setAccessibleName(self.t("search_files"))
        for offer in offers:
            self.file.addItem(offer.text)
        self.file.setCurrentIndex(best)
        self.file.setVisible(len(offers) > 1 or bool(offers[0].text))
        lines.addWidget(self.file)
        self.eyes = Toggle(self.t("search_vision", size=size_words(eyes)))
        self.eyes.at_end = True
        self.eyes.setVisible(eyes > 0)
        lines.addWidget(self.eyes)
        self.get = button("", primary=True)
        lines.addWidget(self.get, 0, Qt.AlignmentFlag.AlignRight)
        self.file.currentIndexChanged.connect(self.show_offer)
        self.eyes.toggled.connect(self.show_offer)
        self.get.clicked.connect(self.get_it)
        form = self.results.form
        form.insertRow(form.getWidgetPosition(row)[0] + 1, self.panel)
        self.order_results()
        self.show_offer()
        self.get.setFocus()
        QTimer.singleShot(50, self.panel, self.show_panel)  # Once it has its place

    def show_panel(self) -> None:
        if self.panel is not None:
            self.page.scroll.ensureWidgetVisible(self.panel, 0, 24)

    def shut(self) -> None:
        if self.panel is not None:
            drop_row(self.results.form, self.panel)
            self.panel = None

    def show_offer(self, *_) -> None:
        """What the button under the chosen file would do."""
        if self.panel is None:
            return
        wanted = self.offers[self.file.currentIndex()].wanted(self.eyes.isChecked())
        size = size_words(sum(item.bytes for item in wanted))
        self.get.setText(self.t("local_get", size=size) if wanted else self.t("models_use"))
        self.get.setEnabled(self.main.downloads.worker is None and not (wanted and self.offline))

    def get_it(self) -> None:
        offer, eyes = self.offers[self.file.currentIndex()], self.eyes.isChecked()
        wanted, engine = offer.wanted(eyes), self.catalog.engine
        files = [
            self.t(
                "local_file",
                name=item.name,
                size=size_words(item.bytes),
                source=urlsplit(item.url).hostname,
                licence=engine.license if item == engine.file else offer.licence,
            )
            for item in wanted
        ]
        body = self.t(
            "search_confirm",
            repo=offer.name,
            files="\n".join(files),
            size=size_words(sum(item.bytes for item in wanted)),
            folder=self.library.folder,
        )
        if offer.big:
            body += self.t("search_too_big")
        if wanted and not self.main.confirm(self.t("search_title"), body, self.t("local_download")):
            return
        self.shut()
        self.page.tell(self.t("settings_live"))
        self.main.downloads.model(offer.operation(eyes))
