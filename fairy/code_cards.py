"""The cards of the Code page's transcript: what Fairy thinks, plans, reads, changes and runs, step by step.

Every card is built from one plain event (see `CodeAgent.send`), so the same cards can be rebuilt later from a
saved session. Edits and commands that need the user's yes show their buttons inside the card.
"""

from PySide6.QtCore import QPointF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QKeySequence,
    QPainter,
    QPen,
    QShortcut,
    QTextCursor,
    QTextFormat,
)
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .code_ui import DiffColors, breakable, wrap_detail
from .widgets import button, label

# Drawn, not typed: the fonts on a PC may not have a symbol such as ◔, and it then shows as an empty box.
ICON_COLORS = {
    "running": "#2AA7C9",
    "asking": "#E0A030",
    "ok": "#2FA866",
    "fail": "#E5484D",
    "refused": "#8A94A6",
    "todo": "#8A94A6",
}
ICON_KINDS = {"rejected": "fail", "auto": "ok"}


class StatusIcon(QWidget):
    """A small drawn mark for a step: a ring before it, a dot while it runs, ! while it asks, a tick, a cross, or a bar."""

    def __init__(self, kind="running"):
        super().__init__()
        self.setObjectName("codeGlyph")
        self.setFixedSize(QSize(18, 18))
        self.kind = "running"
        self.set(kind)

    def set(self, kind: str) -> None:
        self.kind = ICON_KINDS.get(kind, kind)
        self.setAccessibleName(self.kind)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor(ICON_COLORS.get(self.kind, ICON_COLORS["ok"]))
        pen = QPen(color, 2.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        c = QPointF(9, 9)
        if self.kind == "running":
            painter.setBrush(color)
            painter.drawEllipse(c, 4.0, 4.0)
        elif self.kind == "todo":
            painter.drawEllipse(c, 5.0, 5.0)
        elif self.kind == "ok":
            painter.drawPolyline([QPointF(4, 9.5), QPointF(7.7, 13), QPointF(14, 5.5)])
        elif self.kind == "fail":
            painter.drawLine(QPointF(5, 5), QPointF(13, 13))
            painter.drawLine(QPointF(13, 5), QPointF(5, 13))
        elif self.kind == "refused":
            painter.drawEllipse(c, 6.0, 6.0)
            painter.drawLine(QPointF(5, 13), QPointF(13, 5))
        else:  # asking
            painter.drawEllipse(c, 6.5, 6.5)
            painter.drawLine(QPointF(9, 6.5), QPointF(9, 9.5))
            painter.drawPoint(QPointF(9, 12.2))


TOOLS = {"list": "ดูโครงสร้าง", "read": "อ่าน", "search": "ค้น", "edit": "แก้", "run": "รัน"}
MAX_DIFF = 14_000


class Viewer(QPlainTextEdit):
    """Read-only code, as tall as its lines up to `limit` (0: as tall as its place allows).

    The font and colours are in the page's stylesheet."""

    def __init__(self, text: str, limit: int, diff=False):
        super().__init__()
        self.limit = limit
        self.setObjectName("codeView")
        self.setReadOnly(True)
        self.setTabChangesFocus(True)
        wrap_detail(self)
        self.setFrameShape(QFrame.Shape.NoFrame)
        if diff:
            self.colorizer = DiffColors(self.document())
        self.show_text(text)

    def show_text(self, text: str) -> None:
        self.setPlainText(text)
        self.tint()
        self.fit()

    def fit(self) -> None:
        if not self.limit:
            return
        lines = max(self.blockCount(), self.document().lineCount())
        tall = self.fontMetrics().lineSpacing() * lines + 28
        self.setFixedHeight(min(self.limit, tall))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self.fit()

    def showEvent(self, event):
        super().showEvent(event)
        self.fit()  # Only now is the font of the stylesheet known

    def tint(self) -> None:
        """A band behind each added or removed line, as wide as the view."""
        if not hasattr(self, "colorizer"):
            return
        added, removed, _ = DiffColors.SHADES[DiffColors.light]
        bands = []
        block = self.document().begin()
        while block.isValid():
            line = block.text()
            if line[:1] in {"+", "-"} and not line.startswith(("+++", "---")):
                band = QTextEdit.ExtraSelection()
                color = QColor(added if line[0] == "+" else removed)
                color.setAlpha(30)
                band.format.setBackground(color)
                band.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
                band.cursor = QTextCursor(block)
                bands.append(band)
            block = block.next()
        self.setExtraSelections(bands)


def viewer(text: str, height: int, diff=False) -> Viewer:
    return Viewer(text, height, diff)


def without_names(diff: str) -> str:
    """A diff without its two lines of file names: the card's title says which file it is."""
    lines = diff.split("\n")
    named = len(lines) > 2 and lines[0].startswith("--- ") and lines[1].startswith("+++ ")
    return ("\n".join(lines[2:]) if named else diff).rstrip("\n")


class ReviewDialog(QDialog):
    """What this session changed, one file at a time, with a way back for the file on show."""

    def __init__(self, parent, t, changes, undo):
        super().__init__(parent)
        self.t, self.changes, self.undo = t, changes, undo
        self.setWindowTitle(t("code_review_title"))
        room = parent.window().size()
        self.resize(min(980, room.width() - 60), min(620, room.height() - 60))
        column = QVBoxLayout(self)
        column.setContentsMargins(20, 16, 20, 16)
        column.setSpacing(12)
        self.heading = label("")
        self.heading.setObjectName("codeReviewName")
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        self.files = QListWidget()
        self.files.setObjectName("codeReviewFiles")
        self.files.setAccessibleName(t("code_review_files"))
        self.files.setFixedWidth(220)
        self.files.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.files.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.files.currentRowChanged.connect(self.show_file)
        self.view = viewer("", 0, diff=True)
        both = QHBoxLayout()
        both.setSpacing(12)
        both.addWidget(self.files)
        both.addWidget(self.view, 1)
        self.mark = StatusIcon("ok")
        self.said = label("")
        self.said.setWordWrap(True)
        self.undo_button = button(t("code_undo_file"))
        self.undo_button.clicked.connect(self.undo_file)
        close = button(t("close"), primary=True)
        close.setDefault(True)
        close.clicked.connect(self.accept)
        foot = QHBoxLayout()
        foot.setSpacing(8)
        foot.addWidget(self.mark)
        foot.addWidget(self.said, 1)
        foot.addWidget(self.undo_button)
        foot.addWidget(close)
        column.addWidget(self.heading)
        column.addLayout(both, 1)
        column.addLayout(foot)
        self.mark.hide()
        self.load()

    def load(self) -> None:
        self.found: dict[str, list] = {}
        for path, *change in self.changes():
            self.found.setdefault(path, []).append(change)
        self.files.blockSignals(True)
        self.files.clear()
        for path in self.found:
            item = QListWidgetItem(f"{path}\n{self.size_of(path)}")
            item.setToolTip(path)
            self.files.addItem(item)
        self.files.setCurrentRow(0)
        self.files.blockSignals(False)
        self.files.setVisible(len(self.found) > 1)
        self.show_file(0)

    def size_of(self, path: str) -> str:
        return f"+{sum(c[1] for c in self.found[path])} −{sum(c[2] for c in self.found[path])}"

    def show_file(self, row: int) -> None:
        self.path = list(self.found)[row] if self.found and row >= 0 else ""
        self.heading.setText(f"{self.path}   {self.size_of(self.path)}" if self.path else "")
        self.view.setAccessibleName(self.path)
        self.view.show_text("\n\n".join(without_names(c[0]) for c in self.found.get(self.path, [])))
        self.undo_button.setEnabled(bool(self.path))

    def undo_file(self) -> None:
        done, text = self.undo(self.path)
        self.mark.set("ok" if done else "fail")
        self.mark.show()
        self.said.setText(text)
        self.load()


class FoldButton(QPushButton):
    """Opens and folds what is under it. The mark is drawn: a typed arrow did not fit and could not be seen."""

    def __init__(self, text="", *, shown=False):
        super().__init__(text)
        self.setObjectName("codeFold")
        self.setProperty("named", bool(text))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if not text:
            self.setFixedSize(28, 28)
        self.point(shown)

    def point(self, shown: bool) -> None:
        self.shown = shown
        self.setAccessibleDescription("เปิดอยู่" if shown else "พับอยู่")
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(self.palette().buttonText().color(), 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.translate(14 if self.text() else self.width() / 2, self.height() / 2)
        if self.shown:
            painter.rotate(90)
        painter.drawPolyline([QPointF(-2, -4), QPointF(2, 0), QPointF(-2, 4)])


class StepsFold(FoldButton):
    """The steps of a finished turn as one line. What failed, asks or answers is never put behind it."""

    def __init__(self, text: str, name: str, steps):
        super().__init__(text)
        self.steps = steps
        self.setAccessibleName(name)
        self.clicked.connect(lambda: self.open(not self.shown))
        self.open(False)

    def open(self, shown: bool) -> None:
        for step in self.steps:
            step.setVisible(shown)
        self.point(shown)


class Card(QFrame):
    """A rounded box; its `state` property is what the page's stylesheet colours."""

    def __init__(self, state="ok"):
        super().__init__()
        self.setObjectName("codeCard")
        self.setProperty("state", state)
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(16, 8, 12, 8)
        self.column.setSpacing(8)

    def mark(self, state: str) -> None:
        self.setProperty("state", state)
        self.style().unpolish(self)
        self.style().polish(self)


class UserCard(Card):
    """What the user asked: the heading of a turn."""

    def __init__(self, text: str, who="คุณ"):
        super().__init__("user")
        body = label(breakable(text))
        body.setAccessibleName(f"{who}: {text}")
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.column.addWidget(body)


class Thought(QLabel):
    def __init__(self, text: str):
        super().__init__(breakable(text))
        self.setTextFormat(Qt.TextFormat.PlainText)  # A model's words are never read as a page
        self.setObjectName("codeThought")
        self.setWordWrap(True)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)


class Note(QLabel):
    def __init__(self, text: str):
        super().__init__(breakable(text))
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setObjectName("codeNote")
        self.setProperty("shell", text.startswith("$ "))  # What a command printed, in the code font
        self.setWordWrap(True)


class PlanCard(Card):
    """The model's plan as a checklist that fills in as steps are finished."""

    def __init__(self, steps, done):
        super().__init__("plan")
        self.heading = label("แผนงาน")
        self.toggle = FoldButton(shown=True)
        self.toggle.setAccessibleName("แสดงหรือพับแผนงาน")
        self.toggle.clicked.connect(self.flip)
        head = QHBoxLayout()
        head.addWidget(self.heading, 1)
        head.addWidget(self.toggle)
        self.column.addLayout(head)
        self.column.setSpacing(4)
        self.rows: list[QWidget] = []
        self.update_plan(steps, done)

    def flip(self) -> None:
        self.toggle.point(not self.toggle.shown)
        for row in self.rows:
            row.setVisible(self.toggle.shown)

    def update_plan(self, steps, done) -> None:
        while self.rows:
            row = self.rows.pop()
            row.hide()
            row.deleteLater()
        for index, step in enumerate(steps):
            finished = index in done
            row = QWidget()
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 0, 0, 0)
            line.setSpacing(8)
            words = label(breakable(step))
            words.setObjectName("codePlanDone" if finished else "codePlanStep")
            words.setWordWrap(True)
            line.addWidget(StatusIcon("ok" if finished else "todo"))
            line.addWidget(words, 1)
            self.column.addWidget(row)
            row.setVisible(self.toggle.shown)
            self.rows.append(row)
        self.heading.setText(f"แผนงาน  {len(done)}/{len(steps)}")


class ToolCard(Card):
    """One tool call: a title, a status, and the output behind a click."""

    answered = Signal(bool)  # The user's yes or no, for a card that asked

    def __init__(self, step: int, tool: str, title: str, expanded=False):
        super().__init__("running")
        self.step, self.tool = step, tool
        if tool not in {"edit", "run"}:  # Looking around changes nothing: a line is enough, not a card
            self.setProperty("slim", True)
            self.column.setContentsMargins(16, 0, 12, 0)
        head = QHBoxLayout()
        head.setSpacing(8)
        self.glyph = StatusIcon("running")
        self.title = label(breakable(title), strong=True)
        self.title.setWordWrap(True)
        self.status = label("", muted=True)
        self.toggle = FoldButton(shown=expanded)
        self.toggle.setAccessibleName("แสดงหรือซ่อนรายละเอียด: " + title)
        self.toggle.clicked.connect(self.flip)
        room = self.toggle.sizePolicy()
        room.setRetainSizeWhenHidden(True)
        self.toggle.setSizePolicy(room)
        self.toggle.hide()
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
        self.output: Viewer | None = None
        self.decided = False  # The user's or the rules' answer is already in the status line
        self.asking = QWidget()
        actions = QVBoxLayout(self.asking)
        actions.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        self.warn = label("", note=True)
        self.warn.setWordWrap(True)
        actions.addWidget(self.warn)
        actions.addLayout(row)
        row.addStretch()
        self.deny = button("ไม่อนุญาต")
        self.allow = button("อนุญาต", primary=True)
        self.deny.setAutoDefault(True)
        self.deny.setToolTip("ไม่อนุญาต (Esc)")
        self.allow.setToolTip("อนุญาต (Ctrl+Enter)")
        for keys, allowed in (("Ctrl+Return", True), ("Ctrl+Enter", True), ("Esc", False)):
            # Active while focus is anywhere in the card (the page puts it on the buttons when a yes is needed)
            QShortcut(
                QKeySequence(keys),
                self,
                activated=lambda a=allowed: self.asking.isVisible() and self.reply(a),
            ).setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.deny.clicked.connect(lambda: self.reply(False))
        self.allow.clicked.connect(lambda: self.reply(True))
        row.addWidget(self.deny)
        row.addWidget(self.allow)
        self.full = button("", quick=True)
        self.full.hide()
        actions.addWidget(self.full)
        self.asking.hide()
        self.column.addWidget(self.asking)

    def fold(self, shown: bool) -> None:
        self.body.setVisible(shown)
        self.toggle.point(shown)

    def sync_toggle(self) -> None:
        """The mark shows when there is something to open; what waits for a yes stays open and cannot be folded."""
        self.toggle.setVisible(bool(self.body.findChildren(Viewer)) and self.asking.isHidden())

    def flip(self) -> None:
        self.fold(self.body.isHidden())

    def mouseReleaseEvent(self, event):
        # The whole title line opens the step, not only the small mark at its end.
        head = self.toggle.geometry().bottom() + 6
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < head:
            if not self.toggle.isHidden():
                self.flip()
        super().mouseReleaseEvent(event)

    def reply(self, allowed: bool) -> None:
        self.asking.hide()
        self.sync_toggle()
        self.answered.emit(allowed)

    def show_output(self, text: str) -> None:
        if not text.strip():
            return
        if self.output is None:
            self.output = viewer(text, 240)
            self.body_layout.addWidget(self.output)
        else:
            self.output.show_text(text)
        self.sync_toggle()

    def decision(self, state: str, warn=False) -> None:
        if state == "asking":
            self.fold(True)
            self.mark("asking")
            self.glyph.set("asking")
            self.status.setText("รอคุณอนุญาต")
            if warn:
                self.warn.setText("คำสั่งนี้อาจเปลี่ยนไฟล์หรือเครื่อง ตรวจให้ดีก่อนอนุญาต")
            self.asking.show()
            self.deny.setFocus()
        elif state in {"rejected", "refused"}:
            self.decided = True
            self.asking.hide()
            self.mark("fail")
            self.glyph.set(state)
            self.status.setText(
                "ไม่ได้รับอนุญาต" if state == "rejected" else "ปฏิเสธ (ไม่ปลอดภัย/อ่านอย่างเดียว)"
            )
        elif state in {"applied", "auto"}:
            self.asking.hide()
            self.status.setText("แก้แล้ว" + (" (อัตโนมัติ)" if state == "auto" else ""))
        elif state == "running":
            self.asking.hide()
            self.mark("running")
            self.glyph.set("running")
            self.status.setText("กำลังรัน…")
        self.sync_toggle()

    def result(self, ok: bool, summary: str, output: str) -> None:
        if self.property("state") != "fail" or ok:
            self.mark("ok" if ok else "fail")
            self.glyph.set("ok" if ok else "fail")
        if summary and not self.decided:
            self.status.setToolTip(summary)
            self.status.setText(self.status.fontMetrics().elidedText(summary, Qt.TextElideMode.ElideRight, 155))
        self.show_output(output)


class EditCard(ToolCard):
    """A change to a file: the diff is shown at once, with the buttons while it waits for a yes."""

    def __init__(
        self, step: int, path: str, diff: str, added: int, removed: int, new: bool, test_file=False
    ):
        super().__init__(
            step, "edit", f"{'สร้าง' if new else 'แก้'} {path}  +{added} −{removed}", expanded=True
        )
        self.path = path
        self.added, self.removed = added, removed
        self.test_file = test_file
        if test_file:
            self.warn.setText("นี่คือไฟล์เทสต์ ตรวจให้ดีว่าไม่ได้แก้เพื่อให้เทสต์ผ่านเฉย ๆ (ควรแก้โค้ดที่ถูกทดสอบ)")
        self.status.setText(f"+{added} −{removed}")
        self.diff = viewer(
            without_names(diff)[:MAX_DIFF] + ("\n…" if len(diff) > MAX_DIFF else ""), 300, diff=True
        )
        self.body_layout.addWidget(self.diff)
        self.sync_toggle()

    def decision(self, state: str, warn=False) -> None:
        super().decision(state, warn)
        if state in {"applied", "auto"}:
            # Once it is done the diff is a record: fold it so a long job stays readable (one click opens it again).
            self.fold(False)
            self.status.setText(
                f"แก้แล้ว  +{self.added} −{self.removed}" + (" (อัตโนมัติ)" if state == "auto" else "")
            )

    def result(self, ok: bool, summary: str, output: str) -> None:
        # The result of an edit is its decision; the diff already says what changed.
        if ok:
            self.mark("ok")
            self.glyph.set("ok")
        elif self.property("state") != "fail":
            self.mark("fail")
            self.glyph.set("fail")


class CommandCard(ToolCard):
    def __init__(self, step: int, command: str):
        long = len(command) > 55 or "\n" in command
        super().__init__(step, "run", "$ " + (command[:14] + "…" if long else command), expanded=long)
        if long:
            self.command_view = viewer(command, 164)
            self.body_layout.addWidget(self.command_view)
            self.sync_toggle()
        self.title.setObjectName("codeCommand")
        self.command = command


class AskCard(Card):
    """A question from Fairy with the likely answers as buttons."""

    chosen = Signal(str)

    def __init__(self, question: str, options):
        super().__init__("ask")
        text = label(breakable(question))
        text.setWordWrap(True)
        self.column.addWidget(text)
        row = QHBoxLayout()
        row.setSpacing(6)
        for option in options:
            chip = button(option, quick=True, ask=True)
            chip.clicked.connect(lambda _=False, o=option: self.chosen.emit(o))
            row.addWidget(chip)
        row.addStretch()
        self.column.addLayout(row)
        self.column.addWidget(label("หรือพิมพ์คำตอบของคุณในช่องด้านล่าง", note=True))
