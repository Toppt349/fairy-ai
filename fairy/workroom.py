"""Fairy's room: what she is doing now, what she did (from her own notes), her diary and her stickers.

Everything here is read from what Fairy really did on this PC (see diary.py); nothing is made up and nothing leaves the PC.
"""

from datetime import date, datetime, timedelta

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from . import diary
from .appearance import stylesheet
from .eye_motion import AnimatedEye
from .widgets import button, label

SHOWN = 60  # Notes listed under "now"
TODAY_HOURS = 24


def sticker_icon(color: str, earned: bool) -> QIcon:
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    main = QColor(color) if earned else QColor("#4a5160")
    p.setBrush(main)
    p.setPen(QPen(QColor("white") if earned else QColor("#6b7384"), 3))
    p.drawEllipse(5, 5, 54, 54)
    p.setPen(QColor("white") if earned else QColor("#9aa3b5"))
    font = QFont("Segoe UI Symbol", 22)
    p.setFont(font)
    p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "★" if earned else "?")
    p.end()
    return QIcon(pix)


class Workroom(QWidget):
    def __init__(self, main, clock=datetime.now):
        super().__init__(None, Qt.WindowType.Window)
        self.main, self.clock = main, clock
        self.setObjectName("workroom")
        self.resize(560, 640)
        self.setStyleSheet(stylesheet(main.colors))
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)
        top = QHBoxLayout()
        self.eye = AnimatedEye(self, main)
        self.eye.setFixedSize(72, 72)
        top.addWidget(self.eye)
        words = QVBoxLayout()
        self.title = label("", strong=True)
        self.status = label("", muted=True)
        self.status.setWordWrap(True)
        words.addWidget(self.title)
        words.addWidget(self.status)
        top.addLayout(words, 1)
        root.addLayout(top)
        self.tabs = QTabWidget()
        self.now = QListWidget()
        self.now.setAccessibleName("now")
        self.tabs.addTab(self.now, "")
        page = QWidget()
        column = QVBoxLayout(page)
        self.day = QComboBox()
        self.day.currentIndexChanged.connect(self.show_day)
        self.page = QTextBrowser()
        column.addWidget(self.day)
        column.addWidget(self.page, 1)
        self.tabs.addTab(page, "")
        self.shelf = QListWidget()
        self.shelf.setViewMode(QListView.ViewMode.IconMode)
        self.shelf.setIconSize(QSize(64, 64))
        self.shelf.setGridSize(QSize(120, 110))
        self.shelf.setResizeMode(QListView.ResizeMode.Adjust)
        self.shelf.setMovement(QListView.Movement.Static)
        self.shelf.setWordWrap(True)
        self.tabs.addTab(self.shelf, "")
        root.addWidget(self.tabs, 1)
        foot = QHBoxLayout()
        self.note = label("", muted=True)
        self.note.setWordWrap(True)
        foot.addWidget(self.note, 1)
        self.clear = button("", flat=True)
        self.clear.clicked.connect(self.ask_clear)
        foot.addWidget(self.clear)
        root.addLayout(foot)
        self.timer = QTimer(self, interval=2000)
        self.timer.timeout.connect(self.refresh)
        self.retranslate()

    def t(self, key: str, **values) -> str:
        return self.main.t(key, **values) if values else self.main.t(key)

    def language(self) -> str:
        return self.main.store.preference("language", "th")

    def retranslate(self) -> None:
        self.setWindowTitle(self.t("workroom"))
        self.title.setText(self.t("workroom"))
        for index, key in enumerate(("workroom_now", "workroom_diary", "workroom_stickers")):
            self.tabs.setTabText(index, self.t(key))
        self.note.setText(self.t("workroom_private"))
        self.clear.setText(self.t("workroom_clear"))
        self.refresh()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.refresh()
        self.timer.start()

    def hideEvent(self, event) -> None:
        self.timer.stop()
        super().hideEvent(event)

    def doing(self) -> str:
        island = getattr(self.main, "island", None)
        state = getattr(island, "state", "idle")
        text = self.t("island_thinking" if state == "waiting" else state)
        return text or state

    def refresh(self) -> None:
        store = self.main.store
        self.status.setText(self.doing())
        since = int((self.clock() - timedelta(hours=TODAY_HOURS)).timestamp())
        self.now.clear()
        rows = store.activities(since=since, limit=SHOWN)
        for at, kind, detail in rows:
            when = datetime.fromtimestamp(at).strftime("%H:%M")
            line = f"{when}  {self.t('act_' + kind)}" + (f": {detail}" if detail else "")
            self.now.addItem(line)
        if not rows:
            self.now.addItem(self.t("workroom_empty"))
        self.fill_days()
        self.fill_stickers()

    def fill_days(self) -> None:
        today = self.clock().date().isoformat()
        days = list(dict.fromkeys([today, *self.main.store.diary_days()]))
        if [self.day.itemData(i) for i in range(self.day.count())] == days:
            self.show_day()
            return
        keep = self.day.currentData()
        self.day.blockSignals(True)
        self.day.clear()
        for day in days:
            self.day.addItem(self.t("workroom_today") if day == today else day, day)
        if keep in days:
            self.day.setCurrentIndex(days.index(keep))
        self.day.blockSignals(False)
        self.show_day()

    def show_day(self) -> None:
        day = self.day.currentData() or date.today().isoformat()
        today = self.clock().date().isoformat()
        self.page.setPlainText(diary.entry(self.main.store, day, today, self.language()))

    def fill_stickers(self) -> None:
        earned = {key for key, _ in self.main.store.stickers()}
        th = self.language() == "th"
        self.shelf.clear()
        for key, (color, name_th, name_en, hint_th, hint_en) in diary.STICKERS.items():
            have = key in earned
            name, hint = (name_th, hint_th) if th else (name_en, hint_en)
            item = QListWidgetItem(sticker_icon(color, have), name if have else "???")
            item.setToolTip(name if have else hint)
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
            self.shelf.addItem(item)

    def ask_clear(self) -> None:
        answer = QMessageBox.question(self, self.t("workroom"), self.t("workroom_clear_ask"))
        if answer == QMessageBox.StandardButton.Yes:
            self.main.store.clear_workroom()
            self.refresh()
