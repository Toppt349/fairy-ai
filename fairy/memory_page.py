"""The Memory page: what Fairy was asked to remember, to read, correct and delete."""

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from . import memory, tolerant
from .brain_view import CATEGORY_COLORS, BrainView
from .icons import icon
from .mind_ui import MindDialog
from .usage_page import Hero
from .widgets import Fold, Select, Toggle, button, label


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
        self.kind = Select()
        self.kind.setFixedWidth(190)
        for key in memory.CATEGORIES:
            self.kind.addItem(memory.category_name(key, main.t.language), key)
        self.kind.setCurrentIndex(self.kind.findData(row.category))
        self.kind.setAccessibleName(f"{main.t('memory_category')}: {row[1]}")
        self.kind.currentIndexChanged.connect(
            lambda _: page.set_category(self.row_id, self.kind.currentData())
        )
        line.addWidget(self.kind, 0, Qt.AlignmentFlag.AlignTop)
        line.addWidget(self.edit, 0, Qt.AlignmentFlag.AlignTop)
        line.addWidget(self.remove, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(line)
        stamp = datetime.fromtimestamp(row[2]).strftime("%d/%m/%Y")
        meta = main.t("memory_saved_on", date=stamp)
        if row.source == "auto":
            meta += " · " + main.t("memory_learned_tag")
        if row.uses:
            meta += " · " + main.t("memory_used", n=row.uses)
        layout.addWidget(label(meta, note=True))
        self.instead = self.back = None
        if row.old:
            line = QHBoxLayout()
            line.setSpacing(6)
            self.instead = label(main.t("memory_instead", old=row.old), note=True)
            self.instead.setWordWrap(True)
            line.addWidget(self.instead, 1)
            self.back = button(main.t("memory_back"), quick=True)
            self.back.setAccessibleName(f"{main.t('memory_back')}: {row.old}")
            self.back.clicked.connect(lambda: page.bring_back(self.row_id))
            line.addWidget(self.back)
            layout.addLayout(line)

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
        self.mind_button = button("", flat=True)
        self.mind_button.clicked.connect(self.open_mind)
        links = QHBoxLayout()
        links.addWidget(self.mind_button)
        self.room_button = button("", flat=True)
        self.room_button.clicked.connect(self.main.open_workroom)
        links.addWidget(self.room_button)
        links.addStretch(1)
        inner.addLayout(links)
        column.addWidget(hero)

        self.filter: set[str] = set()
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

        self.brain_card = self.card()
        self.brain_title = label("", cardTitle=True)
        self.brain_card.layout().addWidget(self.brain_title)
        self.brain_hint = label("", note=True)
        self.brain_hint.setWordWrap(True)
        self.brain_card.layout().addWidget(self.brain_hint)
        self.chips = {}
        chip_grid = QGridLayout()
        chip_grid.setSpacing(6)
        for index, key in enumerate(memory.CATEGORIES):
            chip = button("", quick=True)
            chip.setCheckable(True)
            chip.clicked.connect(lambda _=False, k=key: self.toggle_category(k))
            self.chips[key] = chip
            chip_grid.addWidget(chip, index // 4, index % 4)
        self.brain_card.layout().addLayout(chip_grid)
        self.brain = BrainView(main)
        self.brain.setMinimumHeight(430)
        self.brain.selected.connect(self.brain_selected)
        self.brain_card.layout().addWidget(self.brain)
        self.pick = QWidget()
        self.pick.setObjectName("brainPick")
        pick = QVBoxLayout(self.pick)
        pick.setContentsMargins(0, 0, 0, 0)
        pick.setSpacing(4)
        self.pick_text = label("", strong=True)
        self.pick_text.setWordWrap(True)
        self.pick_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.pick_meta = label("", note=True)
        self.pick_meta.setWordWrap(True)
        pick.addWidget(self.pick_text)
        pick.addWidget(self.pick_meta)
        self.pick.hide()
        self.brain_card.layout().addWidget(self.pick)
        column.addWidget(self.brain_card)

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

        self.rules = self.card()
        self.use = Toggle("")
        self.use.setChecked(main.store.preference("memory_on", "1") == "1")
        self.use.toggled.connect(lambda on: self.preference("memory_on", on))
        self.online = Toggle("")
        self.online.setChecked(main.store.preference("memory_cloud", "0") == "1")
        self.online.toggled.connect(lambda on: self.preference("memory_cloud", on))
        self.online_note = label("", note=True)
        self.online_note.setWordWrap(True)
        self.auto = Toggle("")
        self.auto.setChecked(main.store.preference("memory_auto", "1") == "1")
        self.auto.toggled.connect(lambda on: self.preference("memory_auto", on))
        self.auto_note = label("", note=True)
        self.auto_note.setWordWrap(True)
        self.rules_title = label("", cardTitle=True)
        self.rules_body = QWidget()
        inside = QVBoxLayout(self.rules_body)
        inside.setContentsMargins(0, 0, 0, 0)
        self.rules.layout().addWidget(self.rules_title)
        self.rules.layout().addWidget(self.rules_body)
        self.rules_fold = Fold(self.rules_title, self.rules_body)
        for item in (self.use, self.online, self.online_note, self.auto, self.auto_note):
            inside.addWidget(item)
        column.addWidget(self.rules)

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

    def open_mind(self):
        dialog = MindDialog(self.main)
        dialog.exec()
        dialog.deleteLater()

    def retranslate(self):
        t = self.main.t
        self.eyebrow.setText(t("memory_title"))
        self.how.setText(t("memory_how"))
        self.entry.setPlaceholderText(t("memory_placeholder"))
        self.entry.setAccessibleName(t("memory_placeholder"))
        self.keep.setText(t("memory_keep"))
        self.mind_button.setText(t("mind_open"))
        self.room_button.setText(t("workroom_open"))
        self.rules_fold.rename(t("memory_settings"))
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
        self.auto.setText(t("memory_auto"))
        self.auto.setAccessibleName(t("memory_auto"))
        self.auto_note.setText(t("memory_auto_note"))
        self.brain_title.setText(t("brain_title"))
        self.brain_hint.setText(t("brain_hint"))
        for key, chip in self.chips.items():
            chip.setAccessibleName(memory.category_name(key, t.language))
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
        items = self.main.store.memory_items()
        count = len(items)
        counts = {key: sum(1 for row in items if row.category == key) for key in memory.CATEGORIES}
        language = self.main.t.language
        for key, chip in self.chips.items():
            ink = CATEGORY_COLORS[key]
            chip.setText(f"{memory.category_name(key, language)} {counts[key]}")
            chip.setChecked(key in self.filter)
            chip.setVisible(counts[key] > 0 or key in self.filter)
            chip.setStyleSheet(
                f"QPushButton {{ border: 1px solid {ink}; border-radius: 13px; padding: 3px 11px;"
                f" font-size: 12px; background: transparent; color: {self.main.colors.text}; }}"
                f"QPushButton:checked {{ background: {QColor(ink).name()}55; }}"
            )
        self.brain.set_items(items)
        self.brain.filter(self.filter)
        self.brain_card.setVisible(True)
        self.brain_selected(self.brain.chosen)
        self.count.setText(self.main.t("memory_count", n=count))
        self.count.setAccessibleName(self.count.text())
        self.clear.setVisible(count > 0)
        self.find.setVisible(count > 6)
        self.draw()
        self.draw_aliases()

    def draw(self):
        rows = self.main.store.memory_items()
        query = self.find.text().strip().casefold() if self.find.isVisible() else ""
        shown = [
            row
            for row in rows
            if query in row.text.casefold() and (not self.filter or row.category in self.filter)
        ]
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

    def toggle_category(self, key):
        """A category chip was pressed: show only those categories in the list and the brain."""
        if key in self.filter:
            self.filter.discard(key)
        else:
            self.filter.add(key)
        for name, chip in self.chips.items():
            chip.setChecked(name in self.filter)
        self.brain.filter(self.filter)
        self.draw()

    def set_category(self, row_id, key):
        self.main.store.set_memory_category(row_id, key)
        self.refresh()

    def brain_selected(self, memory_id):
        """A point in the brain was chosen: say what it is and how it connects."""
        item = next((m for m in self.main.store.memory_items() if m.id == memory_id), None)
        self.pick.setVisible(item is not None)
        if item is None:
            return
        t = self.main.t
        linked = len(self.brain.neighbours())
        self.pick_text.setText(item.text)
        stamp = datetime.fromtimestamp(item.at).strftime("%d/%m/%Y")
        self.pick_meta.setText(
            " · ".join(
                (
                    memory.category_name(item.category, t.language),
                    t("memory_importance", n=item.importance),
                    t("brain_links", n=linked),
                    t("memory_saved_on", date=stamp),
                )
            )
        )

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

    def bring_back(self, row_id):
        """The fact this one took the place of was right after all."""
        self.main.store.undo_memory(row_id)
        self.refresh()

    def ask_clear(self):
        main = self.main
        if main.confirm(
            main.t("memory_clear_title"), main.t("memory_clear_body"), main.t("memory_clear")
        ):
            main.store.clear_memories()
            self.refresh()
