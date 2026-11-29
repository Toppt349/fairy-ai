"""The window listing what Fairy did, with undo where it is possible."""

from datetime import datetime

from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QListWidget, QVBoxLayout

from .core import FairyError
from .material import style_titlebar
from .timeline import Timeline
from .widgets import button, dialog_header, label


class TimelineDialog(QDialog):
    def __init__(self, main, timeline: Timeline):
        super().__init__(main)
        self.main, self.t, self.colors = main, main.t, main.colors
        self.timeline = timeline
        self.shown = []
        self.setWindowTitle(self.t("timeline_title"))
        screen = self.screen().availableGeometry()
        self.resize(min(720, screen.width() - 40), min(600, screen.height() - 60))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 16)
        layout.setSpacing(10)
        layout.addWidget(
            dialog_header(
                "activity",
                self.t("timeline_title"),
                self.t("timeline_subtitle"),
                self.colors,
                main.devicePixelRatioF(),
            )
        )
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setSpacing(2)
        self.list.setAccessibleName(self.t("timeline_title"))
        layout.addWidget(self.list, 1)
        self.status = label("", muted=True)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.keep = QCheckBox(self.t("timeline_keep"))
        self.keep.setChecked(timeline.on)
        layout.addWidget(self.keep)
        row = QHBoxLayout()
        self.wipe = button(self.t("timeline_clear"), flat=True)
        self.undo = button(self.t("timeline_undo"), primary=True)
        for item in (self.wipe, self.undo):
            item.setAutoDefault(False)
            item.setMinimumHeight(40)
        row.addWidget(self.wipe)
        row.addStretch()
        row.addWidget(self.undo)
        layout.addLayout(row)
        self.list.currentRowChanged.connect(self.selected)
        self.undo.clicked.connect(self.take_back)
        self.wipe.clicked.connect(self.clear)
        self.keep.toggled.connect(self.switch)
        self.fill()

    def showEvent(self, event):
        super().showEvent(event)
        style_titlebar(self, self.colors)

    def fill(self):
        self.shown = self.timeline.entries()
        self.list.clear()
        for entry in self.shown:
            when = datetime.fromtimestamp(entry.at).strftime("%d/%m %H:%M")
            kind = self.t("timeline_kind_" + entry.kind)
            mark = "  ·  " + self.t("timeline_can_undo") if entry.undoable else ""
            self.list.addItem(f"{when}  ·  {kind}{mark}\n{entry.title}")
        self.selected(self.list.currentRow())
        if not self.shown:
            self.status.setText(self.t("timeline_empty"))

    def current(self):
        row = self.list.currentRow()
        return self.shown[row] if 0 <= row < len(self.shown) else None

    def selected(self, _row):
        entry = self.current()
        self.undo.setEnabled(bool(entry and entry.undoable))
        if entry and not entry.undoable:
            key = "timeline_no_undo_code" if entry.kind == "code" else "timeline_no_undo"
            self.status.setText(self.t(key))
        elif entry:
            self.status.setText("")

    def take_back(self):
        entry = self.current()
        if not entry or not entry.undoable:
            return
        body = self.t("timeline_confirm_" + entry.kind, what=entry.title)
        if not self.main.confirm(self.t("timeline_title"), body, self.t("timeline_undo")):
            return
        try:
            outcome = self.timeline.undo(entry)
        except FairyError as exc:
            self.status.setText(self.t.error(exc.code))
            return
        self.list.setCurrentRow(-1)
        self.fill()
        self.status.setText(self.t("timeline_" + outcome))
        if outcome == "done" and entry.kind == "memory" and hasattr(self.main, "memory_page"):
            self.main.memory_page.refresh()

    def switch(self, on: bool):
        self.timeline.store.set_preference("timeline_on", str(int(on)))

    def clear(self):
        body = self.t("timeline_confirm_clear")
        if not self.main.confirm(self.t("timeline_title"), body, self.t("timeline_clear")):
            return
        try:
            self.timeline.clear()
        except OSError:
            self.status.setText(self.t("local_error_file"))
            return
        self.list.setCurrentRow(-1)
        self.fill()
