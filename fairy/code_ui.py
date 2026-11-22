"""The question Fairy asks before it changes a file or runs a command in the coding mode."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import QDialog, QHBoxLayout, QPlainTextEdit, QVBoxLayout

from .material import style_titlebar
from .widgets import button, label


class DiffColors(QSyntaxHighlighter):
    """Added lines green, removed lines red, the rest as is."""

    def __init__(self, document):
        super().__init__(document)
        self.added, self.removed, self.header = (QTextCharFormat() for _ in range(3))
        self.added.setForeground(QColor("#3FB67A"))
        self.removed.setForeground(QColor("#FF6E7C"))
        self.header.setForeground(QColor("#8FA0C0"))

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
        self.setWindowTitle(t("code_approve_edit" if kind == "edit" else "code_approve_command"))
        self.setMinimumWidth(640)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 16)
        layout.setSpacing(10)
        layout.addWidget(
            label(
                t("code_approve_edit" if kind == "edit" else "code_approve_command"), cardTitle=True
            )
        )
        layout.addWidget(label(title if kind == "edit" else t("code_command_in"), strong=True))
        if warn:
            note = label(t("code_command_warn"), note=True)
            note.setStyleSheet(f"color: {main.colors.danger};")
            note.setWordWrap(True)
            layout.addWidget(note)
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        font = QFont("Consolas")
        font.setPixelSize(13)
        view.setFont(font)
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
        self.resize(760, 440 if kind == "edit" else 220)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)

    def showEvent(self, event):
        super().showEvent(event)
        style_titlebar(self, self.colors)
        self.deny.setFocus()
