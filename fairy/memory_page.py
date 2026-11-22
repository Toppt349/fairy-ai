"""The Memory page: what Fairy was asked to remember, to read, correct and delete."""

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from . import memory, tolerant
from .icons import icon
from .usage_page import Hero
from .widgets import Toggle, button, label


class MemoryRow(QWidget):
    """One remembered sentence with edit and delete; editing happens in place."""

    def __init__(self, page, row):
        super().__init__()
        self.page, self.row_id, self.text = page, row[0], row[1]
        main = page.main
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setSpacing(4)
        line = QHBoxLayout()
        line.setSpacing(6)
        self.shown = label(row[1], strong=True)
        self.shown.setWordWrap(True)
        self.shown.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        line.addWidget(self.shown, 1)
        self.editor = QLineEdit(row[1])
        self.editor.setMaxLength(memory.MAX_LENGTH)
        self.editor.hide()
        self.editor.returnPressed.connect(self.save)
        line.addWidget(self.editor, 1)
        dpr = page.devicePixelRatioF()
        self.edit = button("", iconButton=True)
        self.edit.setFixedSize(32, 32)
        self.edit.setIcon(icon("edit", main.colors.muted, 16, dpr))
        self.edit.setToolTip(main.t("memory_edit"))
        self.edit.setAccessibleName(f"{main.t('memory_edit')}: {row[1]}")
        self.edit.clicked.connect(self.begin)
        self.remove = button("", iconButton=True)
        self.remove.setFixedSize(32, 32)
        self.remove.setIcon(icon("trash", main.colors.muted, 16, dpr))
        self.remove.setToolTip(main.t("memory_delete"))
        self.remove.setAccessibleName(f"{main.t('memory_delete')}: {row[1]}")
        self.remove.clicked.connect(lambda: page.delete(self.row_id))
        line.addWidget(self.edit, 0, Qt.AlignmentFlag.AlignTop)
        line.addWidget(self.remove, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(line)
        stamp = datetime.fromtimestamp(row[2]).strftime("%d/%m/%Y")
        layout.addWidget(label(main.t("memory_saved_on", date=stamp), note=True))

    def begin(self):
        self.shown.hide()
        self.editor.show()
        self.editor.setFocus()
        self.editor.selectAll()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.editor.isVisible():
            self.editor.setText(self.text)
            self.editor.hide()
            self.shown.show()
        else:
            super().keyPressEvent(event)

    def save(self):
        self.page.update(self.row_id, self.editor.text())


class AliasRow(QWidget):
    """One taught word, "heard → meant", with a delete button."""

    def __init__(self, page, row):
        super().__init__()
        main = page.main
        line = QHBoxLayout(self)
        line.setContentsMargins(0, 6, 0, 6)
        line.setSpacing(8)
        text = label(f"{row[1]}  →  {row[2]}", strong=True)
        text.setWordWrap(True)
        text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        line.addWidget(text, 1)
        remove = button("", iconButton=True)
        remove.setFixedSize(32, 32)
        remove.setIcon(icon("trash", main.colors.muted, 16, page.devicePixelRatioF()))
        remove.setToolTip(main.t("memory_delete"))
        remove.setAccessibleName(f"{main.t('memory_delete')}: {row[1]} → {row[2]}")
        remove.clicked.connect(lambda: page.delete_alias(row[0]))
        line.addWidget(remove)


class MemoryPage(QScrollArea):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)
        body = QWidget()
        body.setObjectName("memoryBody")
        body.setStyleSheet("#memoryBody { background: transparent; }")
        self.setStyleSheet("QScrollArea { background: transparent; }")
        self.setWidget(body)
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 8, 8)
        column.setSpacing(14)

        self.hero = hero = Hero(main)
        inner = QVBoxLayout(hero)
        inner.setContentsMargins(30, 20, 26, 20)
        inner.setSpacing(6)
        self.eyebrow = label("", eyebrow=True)
        inner.addWidget(self.eyebrow)
        self.count = label("", bigNumber=True)
        self.count.setProperty("medium", True)
        inner.addWidget(self.count)
        self.how = label("", muted=True)
        self.how.setWordWrap(True)
        inner.addWidget(self.how)
        add = QHBoxLayout()
        add.setSpacing(8)
        self.entry = QLineEdit()
        self.entry.setMaxLength(memory.MAX_LENGTH)
        self.entry.returnPressed.connect(self.add)
        add.addWidget(self.entry, 1)
        self.keep = button("", primary=True)
        self.keep.clicked.connect(self.add)
        add.addWidget(self.keep)
        inner.addSpacing(6)
        inner.addLayout(add)
        self.problem = label("", note=True)
        self.problem.hide()
        inner.addWidget(self.problem)
        column.addWidget(hero)

        self.rules = self.card()
        self.use = Toggle("")
        self.use.setChecked(main.store.preference("memory_on", "1") == "1")
        self.use.toggled.connect(lambda on: self.preference("memory_on", on))
        self.online = Toggle("")
        self.online.setChecked(main.store.preference("memory_cloud", "0") == "1")
        self.online.toggled.connect(lambda on: self.preference("memory_cloud", on))
        self.online_note = label("", note=True)
        self.online_note.setWordWrap(True)
        for item in (self.use, self.online, self.online_note):
            self.rules.layout().addWidget(item)
        column.addWidget(self.rules)

        self.list_card = self.card()
        head = QHBoxLayout()
        self.list_title = label("", cardTitle=True)
        head.addWidget(self.list_title, 1)
        self.find = QLineEdit()
        self.find.setClearButtonEnabled(True)
        self.find.setMaximumWidth(240)
        self.find.textChanged.connect(lambda _: self.draw())
        head.addWidget(self.find)
        self.list_card.layout().addLayout(head)
        self.rows_box = QVBoxLayout()
        self.rows_box.setSpacing(0)
        self.list_card.layout().addLayout(self.rows_box)
        self.empty = label("", note=True)
        self.empty.setWordWrap(True)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.list_card.layout().addWidget(self.empty)
        column.addWidget(self.list_card)

        self.alias_card = self.card()
        self.alias_title = label("", cardTitle=True)
        self.alias_card.layout().addWidget(self.alias_title)
        self.alias_note = label("", note=True)
        self.alias_note.setWordWrap(True)
        self.alias_card.layout().addWidget(self.alias_note)
        teach = QHBoxLayout()
        teach.setSpacing(8)
        self.heard = QLineEdit()
        self.heard.setMaxLength(tolerant.MAX_HEARD)
        self.heard.returnPressed.connect(self.teach)
        self.meant = QLineEdit()
        self.meant.setMaxLength(tolerant.MAX_MEANT)
        self.meant.returnPressed.connect(self.teach)
        self.teach_button = button("", primary=True)
        self.teach_button.clicked.connect(self.teach)
        teach.addWidget(self.heard, 1)
        teach.addWidget(label("→"), 0)
        teach.addWidget(self.meant, 1)
        teach.addWidget(self.teach_button)
        self.alias_card.layout().addLayout(teach)
        self.alias_box = QVBoxLayout()
        self.alias_box.setSpacing(0)
        self.alias_card.layout().addLayout(self.alias_box)
        self.alias_empty = label("", note=True)
        self.alias_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.alias_card.layout().addWidget(self.alias_empty)
        column.addWidget(self.alias_card)

        foot = QHBoxLayout()
        self.note = label("", muted=True)
        self.note.setWordWrap(True)
        foot.addWidget(self.note, 1)
        self.clear = button("", flat=True)
        self.clear.clicked.connect(self.ask_clear)
        foot.addWidget(self.clear)
        column.addLayout(foot)
        column.addStretch(1)
        self.retranslate()

    def card(self):
        card = QWidget()
        card.setObjectName("settingsCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 16, 20, 18)
        layout.setSpacing(10)
        return card

    def preference(self, name, on):
        self.main.store.set_preference(name, "1" if on else "0")
        self.online.setEnabled(self.use.isChecked())

    def retranslate(self):
        t = self.main.t
        self.eyebrow.setText(t("memory_title"))
        self.how.setText(t("memory_how"))
        self.entry.setPlaceholderText(t("memory_placeholder"))
        self.entry.setAccessibleName(t("memory_placeholder"))
        self.keep.setText(t("memory_keep"))
        self.use.setText(t("memory_use"))
        self.use.setAccessibleName(t("memory_use"))
        self.online.setText(t("memory_online"))
        self.online.setAccessibleName(t("memory_online"))
        self.online_note.setText(t("memory_online_note"))
        self.list_title.setText(t("memory_list"))
        self.find.setPlaceholderText(t("memory_search"))
        self.find.setAccessibleName(t("memory_search"))
        self.note.setText(t("memory_private"))
        self.clear.setText(t("memory_clear"))
        self.online.setEnabled(self.use.isChecked())
        self.alias_title.setText(t("alias_title"))
        self.alias_note.setText(t("alias_note"))
        self.heard.setPlaceholderText(t("alias_heard"))
        self.heard.setAccessibleName(t("alias_heard"))
        self.meant.setPlaceholderText(t("alias_meant"))
        self.meant.setAccessibleName(t("alias_meant"))
        self.teach_button.setText(t("alias_add"))
        self.alias_empty.setText(t("alias_empty"))
        self.refresh()

    def refresh(self):
        count = len(self.main.store.memories())
        self.count.setText(self.main.t("memory_count", n=count))
        self.count.setAccessibleName(self.count.text())
        self.clear.setVisible(count > 0)
        self.find.setVisible(count > 6)
        self.draw()
        self.draw_aliases()

    def draw(self):
        rows = self.main.store.memories()
        query = self.find.text().strip().casefold() if self.find.isVisible() else ""
        shown = [row for row in rows if query in row[1].casefold()]
        while self.rows_box.count():
            widget = self.rows_box.takeAt(0).widget()
            if widget is not None:
                # Hide it at once: a widget only waiting to be deleted is still painted.
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        for position, row in enumerate(reversed(shown)):  # Newest first
            if position:
                rule = QFrame()
                rule.setFixedHeight(1)
                rule.setStyleSheet(f"background: {self.main.colors.line};")
                self.rows_box.addWidget(rule)
            self.rows_box.addWidget(MemoryRow(self, row))
        self.empty.setVisible(not shown)
        self.empty.setText(self.main.t("memory_no_match" if rows else "memory_empty"))

    def draw_aliases(self):
        rows = self.main.store.aliases()
        while self.alias_box.count():
            widget = self.alias_box.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        for position, row in enumerate(reversed(rows)):
            if position:
                rule = QFrame()
                rule.setFixedHeight(1)
                rule.setStyleSheet(f"background: {self.main.colors.line};")
                self.alias_box.addWidget(rule)
            self.alias_box.addWidget(AliasRow(self, row))
        self.alias_empty.setVisible(not rows)

    def teach(self):
        heard, meant = self.heard.text().strip(), self.meant.text().strip()
        if len(heard) < 2 or not meant or heard.casefold() == meant.casefold():
            return
        if memory.is_secret(heard + " " + meant):
            self.say("memory_secret")
            return
        state, _ = self.main.store.add_alias(heard, meant)
        self.say("alias_full" if state == "full" else "")
        if state != "full":
            self.heard.clear()
            self.meant.clear()
        self.draw_aliases()

    def delete_alias(self, row_id):
        self.main.store.delete_alias(row_id)
        self.draw_aliases()

    def say(self, key, **values):
        self.problem.setText(self.main.t(key, **values) if key else "")
        self.problem.setVisible(bool(key))

    def add(self):
        text = memory.clean(self.entry.text())
        if not text:
            return
        if memory.is_secret(text):
            self.say("memory_secret")
            return
        state, _ = self.main.store.add_memory(text)
        self.say("memory_full" if state == "full" else "memory_exists" if state == "exists" else "")
        if state != "full":
            self.entry.clear()
        self.refresh()

    def update(self, row_id, text):
        text = memory.clean(text)
        if memory.is_secret(text):
            self.say("memory_secret")
        elif self.main.store.update_memory(row_id, text):
            self.say("")
        self.draw()

    def delete(self, row_id):
        self.main.store.delete_memory(row_id)
        self.refresh()

    def ask_clear(self):
        main = self.main
        if main.confirm(
            main.t("memory_clear_title"), main.t("memory_clear_body"), main.t("memory_clear")
        ):
            main.store.clear_memories()
            self.refresh()
