"""Small pieces of the Code page's look: a row of choices that reads as one control, and the welcome screen."""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .icons import pixmap
from .widgets import button, label


def join_style(buttons) -> None:
    """Tell the stylesheet which button is the first, the last or in the middle of a joined row."""
    last = len(buttons) - 1
    for index, item in enumerate(buttons):
        item.setProperty("seg", True)
        item.setProperty(
            "segpos",
            "only" if last == 0 else "first" if index == 0 else "last" if index == last else "mid",
        )
        item.style().unpolish(item)
        item.style().polish(item)


class Segmented(QWidget):
    """Several exclusive choices drawn as one joined control (better than a wide drop-down for three or four)."""

    chosen = Signal(str)

    def __init__(self, options, tips=None, accessible=""):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for key, text in options:
            item = button(text)
            item.setCheckable(True)
            item.setCursor(Qt.CursorShape.PointingHandCursor)
            if tips and key in tips:
                item.setToolTip(tips[key])
            item.setAccessibleName(f"{accessible}: {text}" if accessible else text)
            item.clicked.connect(lambda _=False, k=key: self.chosen.emit(k))
            self.group.addButton(item)
            self.buttons[key] = item
            row.addWidget(item)
        join_style(list(self.buttons.values()))

    def set(self, key: str) -> None:
        item = self.buttons.get(key)
        if item is not None:
            item.setChecked(True)

    def current(self) -> str:
        return next((k for k, b in self.buttons.items() if b.isChecked()), "")

    def setEnabled(self, enabled: bool) -> None:  # noqa: N802 (Qt name)
        super().setEnabled(enabled)


class IdeaCard(QPushButton):
    """A suggestion: a bold name over a muted line of detail, the whole card clickable."""

    def __init__(self, name: str, detail: str):
        super().__init__()
        self.setObjectName("codeIdea")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(72)
        self.setAccessibleName(f"{name}: {detail}")
        column = QVBoxLayout(self)
        column.setContentsMargins(14, 10, 14, 10)
        column.setSpacing(2)
        for text, object_name in ((name, "codeIdeaTitle"), (detail, "codeIdeaDetail")):
            line = QLabel(text)
            line.setObjectName(object_name)
            line.setWordWrap(True)
            line.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            column.addWidget(line)


IDEAS = (
    (
        "อธิบายโปรเจกต์นี้",
        "อ่านโครงสร้างแล้วสรุปว่าแต่ละส่วนทำอะไร",
        "อธิบายโครงสร้างของโปรเจกต์นี้ แต่ละไฟล์สำคัญทำหน้าที่อะไร และทำงานร่วมกันยังไง",
    ),
    (
        "แก้บั๊กให้เทสต์ผ่าน",
        "รันเทสต์ หาสาเหตุ แล้วเสนอการแก้",
        "รันเทสต์ ดูว่าอะไรพัง แล้วแก้โค้ดให้เทสต์ผ่านทั้งหมด อย่าแก้ไฟล์เทสต์",
    ),
    (
        "ตรวจโค้ดหาปัญหา",
        "หาบั๊กและจุดเสี่ยง ยังไม่แก้ไฟล์",
        "ช่วยตรวจโค้ดของโปรเจกต์นี้ หาบั๊กและจุดเสี่ยง บอกเป็นข้อ ๆ โดยยังไม่ต้องแก้ไฟล์",
    ),
    ("เพิ่มเทสต์", "เขียนเทสต์ให้ส่วนที่ยังไม่มี", "ดูว่าฟังก์ชันไหนยังไม่มีเทสต์ แล้วเขียนเทสต์เพิ่มให้ และรันดูว่าผ่านไหม"),
)


class Welcome(QWidget):
    """What the page shows before the first task: pick a folder, or start from one of a few ideas."""

    idea = Signal(str)  # The text to put in the message box
    choose = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("codeWelcome")
        column = QVBoxLayout(self)
        column.setContentsMargins(8, 26, 8, 8)
        column.setSpacing(10)
        column.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.badge = QLabel()
        self.badge.setObjectName("codeBadge")
        self.badge.setFixedSize(54, 54)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title = label("เขียนโค้ดกับ Fairy", strong=True)
        self.title.setObjectName("codeWelcomeTitle")
        self.subtitle = label("", muted=True)
        self.subtitle.setWordWrap(True)
        self.pick = button("เลือกโฟลเดอร์โปรเจกต์", primary=True)
        self.pick.clicked.connect(self.choose)
        column.addWidget(self.badge)
        column.addWidget(self.title)
        column.addWidget(self.subtitle)
        column.addWidget(self.pick, 0, Qt.AlignmentFlag.AlignLeft)
        self.grid_holder = QWidget()
        grid = QGridLayout(self.grid_holder)
        grid.setContentsMargins(0, 8, 0, 0)
        grid.setSpacing(10)
        self.cards: list[IdeaCard] = []
        for index, (name, detail, prompt) in enumerate(IDEAS):
            card = IdeaCard(name, detail)
            card.clicked.connect(lambda _=False, text=prompt: self.idea.emit(text))
            grid.addWidget(card, index // 2, index % 2)
            self.cards.append(card)
        column.addWidget(self.grid_holder)
        self.tips = label("", note=True)
        self.tips.setWordWrap(True)
        column.addWidget(self.tips)

    def set_icon(self, color: str, dpr: float) -> None:
        self.badge.setPixmap(pixmap("edit", color, 28, dpr))

    def show_for(self, folder_name: str) -> None:
        """With a project the ideas show; without one the only thing to do is to choose it."""
        has_folder = bool(folder_name)
        self.pick.setVisible(not has_folder)
        self.grid_holder.setVisible(has_folder)
        self.subtitle.setText(
            f"โปรเจกต์: {folder_name} — เลือกเรื่องที่อยากทำ หรือพิมพ์สิ่งที่ต้องการในช่องด้านล่าง"
            if has_folder
            else "เลือกโฟลเดอร์โปรเจกต์ก่อน Fairy จะอ่านและแก้เฉพาะในโฟลเดอร์นั้น และขอให้คุณอนุญาตก่อนแก้ไฟล์ทุกครั้ง (ตามโหมดที่เลือก)"
        )
        self.tips.setText(
            "พิมพ์ / เพื่อดูคำสั่ง · @ เพื่อแนบไฟล์ · กดปุ่มไมค์เพื่อพูดสั่งงาน · ทุกการแก้ไฟล์มี diff ให้ดูก่อน และ /undo ย้อนกลับได้"
        )

    def sizeHint(self) -> QSize:  # noqa: N802 (Qt name)
        return QSize(520, 360)
