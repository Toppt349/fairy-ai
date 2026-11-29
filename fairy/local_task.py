"""Network work for the local model dialogs: one job at a time, with progress and cancel."""

import threading

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import QDialog, QHBoxLayout, QProgressBar, QVBoxLayout

from . import errorlog
from .material import style_titlebar
from .model_files import DownloadError
from .widgets import button, dialog_header, label


def size_words(count: int) -> str:
    return f"{count / 1e9:.2f} GB" if count >= 1e9 else f"{count / 1e6:.1f} MB"


class InstallWorker(QThread):
    progress = Signal(object, object)  # Bytes: too large for a 32-bit int
    outcome = Signal(str, object)

    def __init__(self, operation, parent):
        super().__init__(parent)
        self.operation = operation
        self.stop = threading.Event()

    def run(self):
        try:
            result = self.operation(progress=self.progress.emit, cancelled=self.stop.is_set)
        except DownloadError as exc:
            self.outcome.emit("local_error_" + exc.code, None)
        except (ValueError, OSError):
            self.outcome.emit("local_error_file", None)
        except Exception as exc:  # noqa: BLE001 - a thread must report, not die silently
            errorlog.note(exc)
            self.outcome.emit("local_error_unknown", None)
        else:
            self.outcome.emit("", result)


class Embeddable(QDialog):
    """A dialog that can also be a page inside another window."""

    embedded = False
    head = None

    def embed(self):
        self.embedded = True
        self.setWindowFlags(Qt.WindowType.Widget)
        self.head.hide()  # The host window has its own heading
        self.layout().setContentsMargins(0, 0, 0, 0)
        return self

    def reject(self):
        if self.embedded:
            self.window().reject()  # Escape closes the window, not just this page
        else:
            super().reject()


class TaskDialog(Embeddable):
    """A dialog with a body, a progress line, a footer, and at most one running job."""

    def __init__(self, main, title: str, subtitle: str, width: int, height: int):
        super().__init__(main)
        self.main, self.t, self.colors = main, main.t, main.colors
        self.worker = None
        self.then = None
        self.busy_items = []  # Controls that wait while a job runs
        self.setWindowTitle(self.t(title))
        screen = self.screen().availableGeometry()
        self.resize(min(width, screen.width() - 40), min(height, screen.height() - 60))
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 16)
        root.setSpacing(10)
        self.head = dialog_header(
            "models", self.t(title), self.t(subtitle), self.colors, main.devicePixelRatioF()
        )
        root.addWidget(self.head)
        self.body = QVBoxLayout()
        self.body.setSpacing(8)
        root.addLayout(self.body, 1)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setAccessibleName(self.t("local_progress"))
        self.bar.hide()
        root.addWidget(self.bar)
        self.status = label("", muted=True)
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        self.footer = QHBoxLayout()
        self.footer.addStretch()
        self.stop = button(self.t("cancel"), flat=True)
        self.stop.clicked.connect(self.cancel)
        self.footer.addWidget(self.stop, 0, Qt.AlignmentFlag.AlignRight)
        root.addLayout(self.footer)

    def embed(self):
        super().embed()
        self.stop.hide()  # Shown only while there is a job to cancel
        return self

    def stop_job(self):
        if self.worker:
            self.worker.stop.set()
            self.release()

    def showEvent(self, event):
        super().showEvent(event)
        style_titlebar(self, self.colors)

    @property
    def offline(self) -> bool:
        return self.main.store.preference("web_mode") == "offline"

    def run_job(self, operation, then, message: str):
        """Run operation(progress, cancelled) in a thread; then(result) when it succeeds."""
        if self.worker:
            return
        self.then = then
        self.worker = InstallWorker(operation, self)
        self.worker.progress.connect(self.advance)
        self.worker.outcome.connect(self.finish)
        self.busy(True)
        self.status.setText(self.t(message))
        self.worker.start()

    def busy(self, busy: bool):
        for item in self.busy_items:
            item.setEnabled(not busy)
        if self.embedded:
            self.stop.setVisible(busy)
        if not busy:
            self.bar.hide()
            self.refresh()

    def refresh(self):
        """Overridden to enable what the current selection allows."""

    def advance(self, done, total):
        if self.worker is None or not total:
            return
        self.bar.show()
        self.bar.setValue(int(done * 1000 / total))
        self.status.setText(
            self.t("local_got", done=size_words(done), total=size_words(total))
            if done < total
            else self.t("local_checking")
        )

    def finish(self, error: str, result):
        if self.worker is None:  # The dialog was closed meanwhile
            return
        then = self.then
        self.release()
        self.busy(False)
        if error:
            self.status.setText(self.t(error))
        else:
            self.status.setText("")
            then(result)

    def release(self):
        worker, self.worker = self.worker, None
        if worker:
            worker.wait()
            worker.deleteLater()

    def cancel(self):
        if self.worker:
            self.worker.stop.set()
        else:
            self.reject()

    def done(self, result):
        if self.worker:
            self.worker.stop.set()
            self.release()
        super().done(result)
