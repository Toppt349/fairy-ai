"""Fairy's browser window: the page she is working in, the address, her steps so far, and a Stop button."""

import os
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QListWidget, QMessageBox, QVBoxLayout, QWidget

from . import web_pane
from .appearance import rgba, stylesheet
from .usage_page import Hero
from .widgets import button, label

KEPT_STEPS = 40


def profile_folder() -> str:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    folder = Path(base) / "Fairy AI" / "browser-profile"
    folder.mkdir(parents=True, exist_ok=True)
    return str(folder)


class WebWindow(QWidget):
    def __init__(self, main, storage: str | None = None):
        super().__init__(None, Qt.WindowType.Window)
        self.main = main
        self.setObjectName("webwindow")
        self.resize(980, 720)
        c = main.colors
        self.setStyleSheet(
            stylesheet(c)
            + f"""
            QWidget#webwindow {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
                stop:0 {c.shell},stop:0.62 {c.sidebar},stop:1 {c.hero_end}); }}
            QListWidget#webSteps {{ background: {rgba(c.surface, 0.7)}; border: 1px solid {c.line}; border-radius: 14px; padding: 6px; }}
            QListWidget#webSteps::item {{ padding: 6px 8px; border-radius: 8px; }}
            QLineEdit#webAddress {{ min-height: 30px; }}
            """
        )
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(12)
        self.hero = Hero(main)
        head = QHBoxLayout(self.hero)
        head.setContentsMargins(22, 14, 18, 14)
        words = QVBoxLayout()
        words.setSpacing(2)
        self.title = label("", eyebrow=True)
        self.status = label("", muted=True)
        self.status.setWordWrap(True)
        words.addWidget(self.title)
        words.addWidget(self.status)
        head.addLayout(words, 1)
        self.stop = button("", flat=True)
        self.stop.clicked.connect(main.stop_response)
        head.addWidget(self.stop)
        root.addWidget(self.hero)
        body = QHBoxLayout()
        body.setSpacing(12)
        left = QVBoxLayout()
        self.address = QLineEdit()
        self.address.setObjectName("webAddress")
        self.address.setReadOnly(True)
        left.addWidget(self.address)
        self.pane = web_pane.WebPane(self, storage if storage is not None else profile_folder())
        left.addWidget(self.pane, 1)
        body.addLayout(left, 1)
        side = QVBoxLayout()
        self.steps = QListWidget()
        self.steps.setObjectName("webSteps")
        self.steps.setAccessibleName("steps")
        self.steps.setFixedWidth(250)
        self.steps.setWordWrap(True)
        side.addWidget(self.steps, 1)
        self.clear = button("", flat=True)
        self.clear.clicked.connect(self.ask_clear)
        side.addWidget(self.clear)
        body.addLayout(side)
        root.addLayout(body, 1)
        self.pane.view.urlChanged.connect(lambda url: self.address.setText(url.toString()))
        self.web = web_pane.Web(self.pane)
        self.retranslate()

    def retranslate(self) -> None:
        t = self.main.t
        self.setWindowTitle(t("web_title"))
        self.title.setText(t("web_title"))
        self.status.setText(t("web_idle"))
        self.stop.setText(t("browser_stop"))
        self.clear.setText(t("web_clear"))

    def start(self, goal: str) -> None:
        self.steps.clear()
        self.status.setText(goal)
        self.show()
        self.raise_()

    def note(self, text: str) -> None:
        self.steps.addItem(text)
        while self.steps.count() > KEPT_STEPS:
            self.steps.takeItem(0)
        self.steps.scrollToBottom()

    def finish(self) -> None:
        self.status.setText(self.main.t("web_idle"))

    def ask_clear(self) -> None:
        if QMessageBox.question(self, self.main.t("web_title"), self.main.t("web_clear_ask")) == QMessageBox.StandardButton.Yes:
            self.pane.profile.cookieStore().deleteAllCookies()
            self.pane.profile.clearHttpCache()

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt name
        self.pane.view.stop()
        super().closeEvent(event)

    def shutdown(self) -> None:
        self.pane.shutdown()
