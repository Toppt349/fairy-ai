"""Small pieces of the Code page's look: a row of choices that reads as one control, and the welcome screen."""

import time
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .code_history import day_group
from .icons import pixmap
from .widgets import button, label


class Segmented(QWidget):
    """Several exclusive choices in one tray, like the switch at the top of the window."""

    chosen = Signal(str)

    def __init__(self, keys):
        super().__init__()
        self.setObjectName("modeSwitch")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        row = QHBoxLayout(self)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(2)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for key in keys:
            item = button("")
            item.setProperty("choice", key)
            item.setCheckable(True)
            item.clicked.connect(lambda _=False, k=key: self.chosen.emit(k))
            self.group.addButton(item)
            self.buttons[key] = item
            row.addWidget(item)

    def name(self, key: str, text: str, tip: str, group: str) -> None:
        item = self.buttons[key]
        item.setText(text)
        item.setToolTip(tip)
        item.setAccessibleName(f"{group}: {text}")
        item.setAccessibleDescription(tip)

    def set(self, key: str) -> None:
        item = self.buttons.get(key)
        if item is not None:
            item.setChecked(True)

    def current(self) -> str:
        return next((k for k, b in self.buttons.items() if b.isChecked()), "")

    def setEnabled(self, enabled: bool) -> None:  # noqa: N802 (Qt name)
        super().setEnabled(enabled)


class Centered(QWidget):
    """Keeps what it holds in a middle column that stays easy to read on a wide window."""

    def __init__(self, frame=None):
        super().__init__()
        self.frame = frame or self  # What the column is centred in: the feed must not count its scroll bar
        self.limit = 860

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()

    def fit(self) -> None:
        left = max(0, self.frame.width() - self.limit) // 2
        gap = 8 if self.frame is not self else 0  # Between the cards and the scroll bar
        right = max(gap, self.width() - left - self.limit)
        self.layout().setContentsMargins(left, 0, right, 0)


class IdeaCard(QPushButton):
    """A bold name over a muted line of detail, the whole card clickable: an idea, or a project used before."""

    def __init__(self):
        super().__init__()
        self.setObjectName("codeIdea")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 7, 12, 7)
        row.setSpacing(8)
        self.symbol = QLabel()
        self.symbol.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row.addWidget(self.symbol)
        column = QVBoxLayout()
        row.addLayout(column, 1)
        column.setSpacing(2)
        self.name, self.detail = QLabel(), QLabel()
        for line, object_name in ((self.name, "codeIdeaTitle"), (self.detail, "codeIdeaDetail")):
            line.setObjectName(object_name)
            line.setTextFormat(Qt.TextFormat.PlainText)
            line.setWordWrap(True)
            line.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            column.addWidget(line)

    def say(self, name: str, detail: str) -> None:
        self.name.setText(name)
        self.detail.setText(detail)
        self.setAccessibleName(f"{name}: {detail}")

    def sizeHint(self):  # noqa: N802 (Qt name): a button does not ask its layout, and long names were cut
        return self.layout().sizeHint()

    def hasHeightForWidth(self):  # noqa: N802 (Qt name)
        return True

    def heightForWidth(self, width):  # noqa: N802 (Qt name)
        return self.layout().heightForWidth(width)


class Welcome(QWidget):
    """What the page shows before the first task: pick a project, or start from one of a few ideas."""

    idea = Signal(str)  # The text to put in the message box
    choose = Signal()
    use = Signal(str)  # The folder of a project used before

    def __init__(self, t):
        super().__init__()
        self.t = t
        self.setObjectName("codeWelcome")
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 8, 0, 8)
        column.setSpacing(8)
        middle = Qt.AlignmentFlag.AlignHCenter
        self.badge = QLabel()
        self.badge.setObjectName("codeBadge")
        self.badge.setFixedSize(48, 48)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title = label("", strong=True)
        self.title.setObjectName("codeWelcomeTitle")
        self.subtitle = label("", muted=True)
        self.subtitle.setTextFormat(Qt.TextFormat.PlainText)
        for line in (self.title, self.subtitle):
            line.setAlignment(middle)
            line.setWordWrap(True)
        self.pick = button("", primary=True)
        self.pick.clicked.connect(self.choose)
        self.grid_holder, grid = self.grid()
        self.cards: list[IdeaCard] = []
        for index in range(4):
            card = IdeaCard()
            card.clicked.connect(lambda _=False, i=index: self.idea.emit(self.t(f"code_idea_{i + 1}_task")))
            grid.addWidget(card, 0, index)
            grid.setColumnStretch(index, 1)
            self.cards.append(card)
        self.recent_title = label("", muted=True)
        self.recent_holder, self.recent_row = self.grid()
        self.recent: list[IdeaCard] = []
        for index in range(3):
            card = IdeaCard()
            card.clicked.connect(lambda _=False, i=index: self.use.emit(self.recent[i].toolTip()))
            self.recent_row.addWidget(card, 0, index)
            self.recent.append(card)
        column.addStretch(2)
        column.addWidget(self.badge, 0, middle)
        column.addWidget(self.title)
        column.addWidget(self.subtitle)
        column.addSpacing(8)
        column.addWidget(self.pick, 0, middle)
        self.compose = QVBoxLayout()
        self.compose.setContentsMargins(0, 4, 0, 8)
        column.addLayout(self.compose)
        column.addWidget(self.grid_holder)
        column.addSpacing(8)
        column.addWidget(self.recent_title)
        column.addWidget(self.recent_holder)
        column.addStretch(3)

    @staticmethod
    def grid() -> tuple[QWidget, QGridLayout]:
        holder = QWidget()
        grid = QGridLayout(holder)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(8)
        return holder, grid

    def set_icon(self, color: str, dpr: float) -> None:
        self.badge.setPixmap(pixmap("edit", color, 24, dpr))
        for card, glyph in zip(self.cards, ("file", "wrench", "search", "check")):
            card.symbol.setPixmap(pixmap(glyph, color, 16, dpr))
        for card in self.recent:
            card.symbol.setPixmap(pixmap("folder", color, 17, dpr))

    def show_for(self, project: str, recent) -> None:
        """With a project the ideas show; without one the only thing to do is to choose it."""
        t = self.t
        self.title.setText(t("coding_start" if project else "code_first_title"))
        self.subtitle.setText(t("coding_in", project=project) if project else t("code_first_what"))
        self.pick.setText(t("code_pick_folder"))
        self.pick.setVisible(not project)
        self.badge.setVisible(not project)  # With a project the room is for the ideas
        self.grid_holder.setVisible(bool(project))
        for number, card in enumerate(self.cards, 1):
            card.say(t(f"code_idea_{number}"), t(f"code_idea_{number}_what"))
            card.detail.hide()
            card.setToolTip(card.detail.text())
        self.recent_title.setText(t("code_recent"))
        self.recent_title.setVisible(bool(recent))
        self.recent_holder.setVisible(bool(recent))
        for index, card in enumerate(self.recent):
            card.setVisible(index < len(recent))
            self.recent_row.setColumnStretch(index, int(index < len(recent)))
            if index < len(recent):
                folder, used = recent[index]
                card.say(Path(folder).name, self.when(used))
                card.setToolTip(folder)

    def when(self, used: float) -> str:
        day = day_group(used)
        if day < 2:
            return self.t("code_used_yesterday" if day else "code_used_today")
        return self.t("code_used", when=time.strftime("%d/%m/%Y", time.localtime(used)))
