"""Fairy's room: what she is doing now, what she did (from her own notes), her diary and her stickers.

Everything here is read from what Fairy really did on this PC (see diary.py); nothing is made up and nothing leaves the PC.
"""

import math
from datetime import date, datetime, timedelta

from PySide6.QtCore import QPointF, QSize, Qt, QTimer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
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
from .appearance import rgba, stylesheet
from .eye_motion import AnimatedEye
from .usage_page import Hero
from .widgets import button, label

SHOWN = 60  # Notes listed under "now"
TODAY_HOURS = 24


def star(cx: float, cy: float, outer: float) -> QPolygonF:
    points = []
    for i in range(10):
        radius = outer if i % 2 == 0 else outer * 0.45
        angle = -math.pi / 2 + i * math.pi / 5
        points.append(QPointF(cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return QPolygonF(points)


def sticker_icon(color: str, earned: bool, size: int = 72) -> QIcon:
    """A round badge: a glowing ring and a painted star when earned, a quiet dashed ring when not."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    mid, face = size / 2, size / 2 - 7
    if earned:
        glow = QRadialGradient(mid, mid, size / 2)
        glow.setColorAt(0.6, QColor(color).lighter(120))
        glow.setColorAt(0.62, rgba_color(color, 70))
        glow.setColorAt(1, rgba_color(color, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(mid, mid), size / 2, size / 2)
        p.setBrush(QColor(color))
        p.setPen(QPen(QColor(255, 255, 255, 230), 2.5))
        p.drawEllipse(QPointF(mid, mid), face, face)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("white"))
        p.drawPolygon(star(mid, mid + 1, face * 0.55))
    else:
        pen = QPen(QColor(147, 160, 189, 120), 2, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.setBrush(QColor(147, 160, 189, 28))
        p.drawEllipse(QPointF(mid, mid), face, face)
        p.setPen(QColor(147, 160, 189, 190))
        font = QFont("IBM Plex Sans Thai", int(size * 0.28))
        font.setBold(True)
        p.setFont(font)
        p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "?")
    p.end()
    return QIcon(pix)


def rgba_color(color: str, alpha: int) -> QColor:
    result = QColor(color)
    result.setAlpha(alpha)
    return result


KIND_COLORS = {"chat": "#62E6FF", "search": "#A68BFA", "desktop": "#FF8A4C", "music": "#FF5D8F", "error": "#FF6E7C"}


def dot_icon(color: str) -> QIcon:
    pix = QPixmap(16, 16)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(rgba_color(color, 60))
    p.drawEllipse(QPointF(8, 8), 7, 7)
    p.setBrush(QColor(color))
    p.drawEllipse(QPointF(8, 8), 3.5, 3.5)
    p.end()
    return QIcon(pix)


def card() -> QWidget:
    item = QWidget()
    item.setObjectName("settingsCard")
    item.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    return item


class Workroom(QWidget):
    def __init__(self, main, clock=datetime.now):
        super().__init__(None, Qt.WindowType.Window)
        self.main, self.clock = main, clock
        self.setObjectName("workroom")
        self.resize(600, 720)
        colors = main.colors
        self.setStyleSheet(
            stylesheet(colors)
            + f"""
            QWidget#workroom {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
                stop:0 {colors.shell},stop:0.62 {colors.sidebar},stop:1 {colors.hero_end}); }}
            QTabWidget::pane {{ border: none; }}
            QTabBar {{ background: transparent; }}
            QTabBar::tab {{ background: {rgba(colors.surface, 0.8)}; color: {colors.muted};
                border: 1px solid {colors.line}; border-radius: 15px; padding: 7px 18px; margin: 0 8px 6px 0; }}
            QTabBar::tab:hover {{ color: {colors.text}; background: {colors.hover}; }}
            QTabBar::tab:selected {{ color: {colors.ink}; background: {colors.accent}; border-color: {colors.accent}; }}
            QListWidget#roomList::item {{ padding: 9px 8px; margin: 1px 0; border-radius: 10px; }}
            QListWidget#roomShelf::item {{ border-radius: 14px; padding: 6px; }}
            QComboBox {{ min-height: 30px; }}
            """
        )
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 14)
        root.setSpacing(14)
        self.hero = Hero(main)
        top = QHBoxLayout(self.hero)
        top.setContentsMargins(22, 18, 22, 18)
        top.setSpacing(18)
        self.eye = AnimatedEye(self, main)
        self.eye.setFixedSize(92, 92)
        top.addWidget(self.eye, 0, Qt.AlignmentFlag.AlignVCenter)
        words = QVBoxLayout()
        words.setSpacing(3)
        self.title = label("", eyebrow=True)
        self.status = label("", bigNumber=True)
        self.status.setProperty("medium", True)
        self.status.setWordWrap(True)
        self.facts = label("", muted=True)
        self.facts.setWordWrap(True)
        words.addWidget(self.title)
        words.addWidget(self.status)
        words.addWidget(self.facts)
        top.addLayout(words, 1)
        root.addWidget(self.hero)
        self.tabs = QTabWidget()
        self.tabs.tabBar().setExpanding(False)
        self.tabs.tabBar().setDrawBase(False)
        self.now = QListWidget()
        self.now.setObjectName("roomList")
        self.now.setAccessibleName("now")
        self.now.setIconSize(QSize(16, 16))
        self.tabs.addTab(self.pane(self.now), "")
        inside = QWidget()
        column = QVBoxLayout(inside)
        column.setContentsMargins(0, 0, 0, 0)
        self.day = QComboBox()
        self.day.currentIndexChanged.connect(self.show_day)
        self.page = QTextBrowser()
        column.addWidget(self.day)
        column.addWidget(self.page, 1)
        self.tabs.addTab(self.pane(inside), "")
        self.shelf = QListWidget()
        self.shelf.setObjectName("roomShelf")
        self.shelf.setViewMode(QListView.ViewMode.IconMode)
        self.shelf.setIconSize(QSize(72, 72))
        self.shelf.setGridSize(QSize(124, 118))
        self.shelf.setResizeMode(QListView.ResizeMode.Adjust)
        self.shelf.setMovement(QListView.Movement.Static)
        self.shelf.setWordWrap(True)
        self.tabs.addTab(self.pane(self.shelf), "")
        root.addWidget(self.tabs, 1)
        self.note = label("", note=True)
        self.note.setWordWrap(True)
        root.addWidget(self.note)
        row = QHBoxLayout()
        self.clear = button("", flat=True)
        self.clear.clicked.connect(self.ask_clear)
        row.addWidget(self.clear)
        self.browser = button("", flat=True)
        self.browser.clicked.connect(self.main.open_browser)
        row.addWidget(self.browser)
        self.pictures = button("", flat=True)
        self.pictures.clicked.connect(self.main.open_images)
        row.addWidget(self.pictures)
        row.addStretch(1)
        root.addLayout(row)
        self.timer = QTimer(self, interval=2000)
        self.timer.timeout.connect(self.refresh)
        self.retranslate()

    @staticmethod
    def pane(content: QWidget) -> QWidget:
        """Put a tab's content on a glass card."""
        outer = card()
        inner = QVBoxLayout(outer)
        inner.setContentsMargins(14, 12, 14, 12)
        inner.addWidget(content)
        return outer

    def t(self, key: str, **values) -> str:
        return self.main.t(key, **values) if values else self.main.t(key)

    def language(self) -> str:
        return self.main.store.preference("language", "th")

    def retranslate(self) -> None:
        self.setWindowTitle(self.t("workroom"))
        for index, key in enumerate(("workroom_now", "workroom_diary", "workroom_stickers")):
            self.tabs.setTabText(index, self.t(key))
        self.note.setText(self.t("workroom_private"))
        self.clear.setText(self.t("workroom_clear"))
        self.browser.setText(self.t("web_open"))
        self.pictures.setText(self.t("image_open"))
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
        self.title.setText(self.t("workroom_now"))
        self.status.setText(self.doing())
        counts = store.activity_counts(int((self.clock() - timedelta(hours=TODAY_HOURS)).timestamp()))
        self.facts.setText(
            self.t("workroom_facts", notes=sum(counts.values()), stickers=len(store.stickers()), total=len(diary.STICKERS))
        )
        since = int((self.clock() - timedelta(hours=TODAY_HOURS)).timestamp())
        self.now.clear()
        rows = store.activities(since=since, limit=SHOWN)
        for at, kind, detail in rows:
            when = datetime.fromtimestamp(at).strftime("%H:%M")
            line = f"{when}  {self.t('act_' + kind)}" + (f": {detail}" if detail else "")
            item = QListWidgetItem(dot_icon(KIND_COLORS.get(kind, "#93A0BD")), line)
            self.now.addItem(item)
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
            item.setForeground(QColor(self.main.colors.text if have else self.main.colors.muted))
            item.setToolTip(name if have else hint)
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
            self.shelf.addItem(item)

    def ask_clear(self) -> None:
        answer = QMessageBox.question(self, self.t("workroom"), self.t("workroom_clear_ask"))
        if answer == QMessageBox.StandardButton.Yes:
            self.main.store.clear_workroom()
            self.refresh()
