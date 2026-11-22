"""The cards of the Code page's transcript: what Fairy thinks, plans, reads, changes and runs, step by step.

Every card is built from one plain event (see `CodeAgent.send`), so the same cards can be rebuilt later from a
saved session. Edits and commands that need the user's yes show their buttons inside the card.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from .code_ui import DiffColors
from .widgets import button, label

GLYPHS = {
    "running": "◔",
    "asking": "?",
    "ok": "✓",
    "fail": "✗",
    "rejected": "✗",
    "refused": "⊘",
    "auto": "✓",
}
TOOLS = {"list": "ดูโครงสร้าง", "read": "อ่าน", "search": "ค้น", "edit": "แก้", "run": "รัน"}
MAX_DIFF = 14_000


def mono(size=12) -> QFont:
    font = QFont("Cascadia Mono")
    font.setFamilies(["Cascadia Mono", "Consolas", "Leelawadee UI"])
    font.setPixelSize(size)
    return font


def viewer(text: str, height: int, diff=False) -> QPlainTextEdit:
    view = QPlainTextEdit()
    view.setReadOnly(True)
    view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
    view.setFont(mono())
    view.setPlainText(text)
    view.setMaximumHeight(height)
    view.setMinimumHeight(min(height, 34 + 17 * text.count("\n")))
    view.setFrameShape(QFrame.Shape.NoFrame)
    if diff:
        view.colorizer = DiffColors(view.document())
    return view


class Card(QFrame):
    """A rounded box; its `state` property is what the page's stylesheet colours."""

    def __init__(self, state="ok"):
        super().__init__()
        self.setObjectName("codeCard")
        self.setProperty("state", state)
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(14, 10, 14, 10)
        self.column.setSpacing(8)

    def mark(self, state: str) -> None:
        self.setProperty("state", state)
        self.style().unpolish(self)
        self.style().polish(self)


class UserCard(Card):
    def __init__(self, text: str):
        super().__init__("user")
        self.column.addWidget(label("คุณ", muted=True))
        body = label(text, strong=True)
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.column.addWidget(body)


class Thought(QLabel):
    def __init__(self, text: str):
        super().__init__("✦ " + text)
        self.setObjectName("codeThought")
        self.setWordWrap(True)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)


class Note(QLabel):
    def __init__(self, text: str):
        super().__init__(text)
        self.setObjectName("codeNote")
        self.setWordWrap(True)


class PlanCard(Card):
    """The model's plan as a checklist that fills in as steps are finished."""

    def __init__(self, steps, done):
        super().__init__("plan")
        self.heading = label("แผนงาน", strong=True)
        self.column.addWidget(self.heading)
        self.rows: list[QLabel] = []
        self.update_plan(steps, done)

    def update_plan(self, steps, done) -> None:
        while self.rows:
            row = self.rows.pop()
            row.hide()
            row.deleteLater()
        for index, step in enumerate(steps):
            finished = index in done
            row = QLabel(("☑  " if finished else "☐  ") + step)
            row.setObjectName("codePlanDone" if finished else "codePlanStep")
            row.setWordWrap(True)
            self.column.addWidget(row)
            self.rows.append(row)
        self.heading.setText(f"แผนงาน  {len(done)}/{len(steps)}")


class ToolCard(Card):
    """One tool call: a title, a status, and the output behind a click."""

    answered = Signal(bool)  # The user's yes or no, for a card that asked

    def __init__(self, step: int, tool: str, title: str, expanded=False):
        super().__init__("running")
        self.step, self.tool = step, tool
        head = QHBoxLayout()
        head.setSpacing(8)
        self.glyph = QLabel(GLYPHS["running"])
        self.glyph.setObjectName("codeGlyph")
        self.title = label(title, strong=True)
        self.title.setWordWrap(True)
        self.status = label("", muted=True)
        self.toggle = button("▾" if expanded else "▸", flat=True)
        self.toggle.setFixedSize(26, 26)
        self.toggle.setAccessibleName("แสดงหรือซ่อนรายละเอียด: " + title)
        self.toggle.clicked.connect(self.flip)
        head.addWidget(self.glyph)
        head.addWidget(self.title, 1)
        head.addWidget(self.status)
        head.addWidget(self.toggle)
        self.column.addLayout(head)
        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(6)
        self.body.setVisible(expanded)
        self.column.addWidget(self.body)
        self.output: QPlainTextEdit | None = None
        self.decided = False  # The user's or the rules' answer is already in the status line
        self.asking = QWidget()
        row = QHBoxLayout(self.asking)
        row.setContentsMargins(0, 0, 0, 0)
        self.warn = label("", note=True)
        self.warn.setWordWrap(True)
        row.addWidget(self.warn, 1)
        self.deny = button("ไม่อนุญาต")
        self.allow = button("อนุญาต", primary=True)
        self.deny.setAutoDefault(True)
        self.deny.clicked.connect(lambda: self.reply(False))
        self.allow.clicked.connect(lambda: self.reply(True))
        row.addWidget(self.deny)
        row.addWidget(self.allow)
        self.asking.hide()
        self.column.addWidget(self.asking)

    def flip(self) -> None:
        self.body.setVisible(not self.body.isVisible())
        self.toggle.setText("▾" if self.body.isVisible() else "▸")

    def reply(self, allowed: bool) -> None:
        self.asking.hide()
        self.answered.emit(allowed)

    def show_output(self, text: str) -> None:
        if not text.strip():
            return
        if self.output is None:
            self.output = viewer(text, 240)
            self.body_layout.addWidget(self.output)
        else:
            self.output.setPlainText(text)

    def decision(self, state: str, warn=False) -> None:
        if state == "asking":
            self.mark("asking")
            self.glyph.setText(GLYPHS["asking"])
            self.status.setText("รอคุณอนุญาต")
            if warn:
                self.warn.setText("คำสั่งนี้อาจเปลี่ยนไฟล์หรือเครื่อง ตรวจให้ดีก่อนอนุญาต")
            self.asking.show()
            self.deny.setFocus()
        elif state in {"rejected", "refused"}:
            self.decided = True
            self.asking.hide()
            self.mark("fail")
            self.glyph.setText(GLYPHS[state])
            self.status.setText(
                "ไม่ได้รับอนุญาต" if state == "rejected" else "ปฏิเสธ (ไม่ปลอดภัย/อ่านอย่างเดียว)"
            )
        elif state in {"applied", "auto"}:
            self.asking.hide()
            self.status.setText("แก้แล้ว" + (" (อัตโนมัติ)" if state == "auto" else ""))
        elif state == "running":
            self.asking.hide()
            self.mark("running")
            self.glyph.setText(GLYPHS["running"])
            self.status.setText("กำลังรัน…")

    def result(self, ok: bool, summary: str, output: str) -> None:
        if self.property("state") != "fail" or ok:
            self.mark("ok" if ok else "fail")
            self.glyph.setText(GLYPHS["ok" if ok else "fail"])
        if summary and not self.decided:
            self.status.setText(summary)
        self.show_output(output)


class EditCard(ToolCard):
    """A change to a file: the diff is shown at once, with the buttons while it waits for a yes."""

    def __init__(
        self, step: int, path: str, diff: str, added: int, removed: int, new: bool, test_file=False
    ):
        super().__init__(step, "edit", f"{'สร้าง' if new else 'แก้'} {path}", expanded=True)
        self.path = path
        self.test_file = test_file
        if test_file:
            self.warn.setText("นี่คือไฟล์เทสต์ ตรวจให้ดีว่าไม่ได้แก้เพื่อให้เทสต์ผ่านเฉย ๆ (ควรแก้โค้ดที่ถูกทดสอบ)")
        self.status.setText(f"+{added} −{removed}")
        self.diff = viewer(
            diff[:MAX_DIFF] + ("\n…" if len(diff) > MAX_DIFF else ""), 300, diff=True
        )
        self.body_layout.addWidget(self.diff)

    def result(self, ok: bool, summary: str, output: str) -> None:
        # The result of an edit is its decision; the diff already says what changed.
        if ok:
            self.mark("ok")
            self.glyph.setText(GLYPHS["ok"])
        elif self.property("state") != "fail":
            self.mark("fail")
            self.glyph.setText(GLYPHS["fail"])


class CommandCard(ToolCard):
    def __init__(self, step: int, command: str):
        super().__init__(step, "run", "$ " + command, expanded=False)
        self.title.setFont(mono(13))
        self.command = command


class AskCard(Card):
    """A question from Fairy with the likely answers as buttons."""

    chosen = Signal(str)

    def __init__(self, question: str, options):
        super().__init__("ask")
        text = label(question, strong=True)
        text.setWordWrap(True)
        self.column.addWidget(text)
        row = QHBoxLayout()
        row.setSpacing(6)
        for option in options:
            chip = button(option, quick=True)
            chip.clicked.connect(lambda _=False, o=option: self.chosen.emit(o))
            row.addWidget(chip)
        row.addStretch()
        self.column.addLayout(row)
        self.column.addWidget(label("หรือพิมพ์คำตอบของคุณในช่องด้านล่าง", note=True))
