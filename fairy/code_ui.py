"""The question Fairy asks before it changes a file or runs a command in the coding mode."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import QDialog, QHBoxLayout, QPlainTextEdit, QVBoxLayout

from .material import style_titlebar
from .widgets import button, label


class DiffColors(QSyntaxHighlighter):
    """Added lines green, removed lines red, the rest as is. The shades follow the theme (`light` is set by the page)."""

    light = False
    SHADES = {
        False: ("#3FB67A", "#FF6E7C", "#8FA0C0"),
        True: ("#16794A", "#B4232F", "#566384"),
    }

    def __init__(self, document):
        super().__init__(document)
        self.added, self.removed, self.header = (QTextCharFormat() for _ in range(3))
        self.apply()

    def apply(self) -> None:
        for fmt, color in zip(
            (self.added, self.removed, self.header), self.SHADES[type(self).light], strict=True
        ):
            fmt.setForeground(QColor(color))
        self.rehighlight()

    def highlightBlock(self, text):
        if text.startswith(("+++", "---", "@@")):
            self.setFormat(0, len(text), self.header)
        elif text.startswith("+"):
            self.setFormat(0, len(text), self.added)
        elif text.startswith("-"):
            self.setFormat(0, len(text), self.removed)


class Approval(QDialog):
    """Shows the diff of a change or the exact command, and has Allow and Don't allow buttons.

    "Don't allow" is the default button, so pressing Enter by accident changes nothing.
    """

    def __init__(self, main, kind, title, detail, warn):
        super().__init__(main)
        t = main.t
        self.colors = main.colors
        heading = (
            title
            if kind == "project"
            else t({"edit": "code_approve_edit", "mcp": "mcp_approve"}.get(kind, "code_approve_command"))
        )
        self.setWindowTitle(heading)
        self.setMinimumWidth(640)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 16)
        layout.setSpacing(10)
        layout.addWidget(label(heading, cardTitle=True))
        if kind != "project":
            layout.addWidget(label(title if kind in ("edit", "mcp") else t("code_command_in"), strong=True))
        if warn:
            note = label(t("mcp_warn" if kind == "mcp" else "code_command_warn"), note=True)
            note.setStyleSheet(f"color: {main.colors.danger};")
            note.setWordWrap(True)
            layout.addWidget(note)
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setAccessibleName(heading)
        code = (
            "" if kind == "project" else 'font: 14px "Cascadia Mono", "Consolas", "Leelawadee UI";'
        )
        view.setStyleSheet(
            f"QPlainTextEdit {{ background: {self.colors.surface}; color: {self.colors.text}; {code} "
            f"border: 1px solid {self.colors.line}; border-radius: 11px; padding: 8px; }}"
        )
        if code:
            view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        view.setPlainText(detail)
        view.setMinimumHeight(240 if kind == "edit" else 70)
        self.colorizer = DiffColors(view.document()) if kind == "edit" else None
        layout.addWidget(view, 1)
        row = QHBoxLayout()
        row.addStretch()
        self.deny = button(t("code_deny"))
        self.allow = button(t("code_allow"), primary=True)
        self.allow.setAutoDefault(False)
        self.deny.setAutoDefault(True)
        self.deny.setDefault(True)
        self.deny.clicked.connect(self.reject)
        self.allow.clicked.connect(self.accept)
        row.addWidget(self.deny)
        row.addWidget(self.allow)
        layout.addLayout(row)
        self.resize(760, {"edit": 440, "project": 340}.get(kind, 220))
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)

    def showEvent(self, event):
        super().showEvent(event)
        style_titlebar(self, self.colors)
        self.deny.setFocus()
