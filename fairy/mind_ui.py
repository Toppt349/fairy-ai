"""What Fairy "feels" and what she has noticed about the user's habits: see it, switch it off, delete it."""

from datetime import datetime

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from .material import style_titlebar
from .widgets import button, dialog_header, label, scroll_body

METERS = ("energy", "cheer", "closeness", "focus")


class MindDialog(QDialog):
    def __init__(self, main):
        super().__init__(main)
        self.main, self.t = main, main.t
        t = self.t
        self.setWindowTitle(t("mind_title"))
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        area, body = scroll_body(self, 560, 640)
        outer.addWidget(area, 1)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(22, 20, 22, 12)
        layout.setSpacing(10)
        layout.addWidget(
            dialog_header(
                "models", t("mind_title"), t("mind_subtitle"), main.colors, main.devicePixelRatioF()
            )
        )
        self.mind_on = QCheckBox(t("mind_on"))
        self.mind_on.setChecked(main.store.preference("mind_on", "1") == "1")
        self.mind_on.toggled.connect(lambda on: self.switch("mind_on", on))
        layout.addWidget(self.mind_on)
        self.mood = label("", cardTitle=True)
        layout.addWidget(self.mood)
        self.meters = {}
        for name in METERS:
            row = QHBoxLayout()
            title = label(t("mind_" + name))
            title.setMinimumWidth(110)
            meter = QProgressBar()
            meter.setRange(0, 100)
            meter.setTextVisible(False)
            meter.setAccessibleName(t("mind_" + name))
            row.addWidget(title)
            row.addWidget(meter, 1)
            layout.addLayout(row)
            self.meters[name] = meter
        self.why = label("", muted=True)
        self.why.setWordWrap(True)
        layout.addWidget(self.why)
        self.reset = button(t("mind_reset"), flat=True)
        self.reset.clicked.connect(self.reset_mind)
        layout.addWidget(self.reset)
        self.habits_on = QCheckBox(t("habits_on"))
        self.habits_on.setChecked(main.store.preference("habits_on", "1") == "1")
        self.habits_on.toggled.connect(lambda on: self.switch("habits_on", on))
        layout.addWidget(self.habits_on)
        self.habit_rows = QVBoxLayout()
        layout.addLayout(self.habit_rows)
        self.clear = button(t("habits_clear"), flat=True)
        self.clear.clicked.connect(self.clear_habits)
        layout.addWidget(self.clear)
        layout.addStretch()
        for item in (self.reset, self.clear):
            item.setAutoDefault(False)
        self.deletes = []
        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        style_titlebar(self, self.main.colors)

    def switch(self, name: str, on: bool):
        self.main.store.set_preference(name, str(int(on)))
        self.main.refresh_feeling()
        self.refresh()

    def reset_mind(self):
        self.main.mind.reset()
        self.main.refresh_feeling()
        self.refresh()

    def clear_habits(self):
        self.main.habits.clear()
        self.refresh()

    def forget(self, name: str):
        self.main.habits.forget(name)
        self.refresh()

    def refresh(self):
        t, mind = self.t, self.main.mind
        on = self.mind_on.isChecked()
        feeling = mind.feel(datetime.now())
        self.mood.setText(t("mind_now", mood=t("mood_" + feeling.mood)) if on else t("mind_off"))
        for name, meter in self.meters.items():
            meter.setValue(round(getattr(feeling, name) * 100) if on else 0)
        reasons = [f"{when}  {why}" for when, why in reversed(mind.reasons)]
        self.why.setText("\n".join(reasons) if reasons and on else t("mind_no_reason"))
        while self.habit_rows.count():
            item = self.habit_rows.takeAt(0).widget()
            item.hide()
            item.deleteLater()
        self.deletes = []
        rows = self.main.habits.rows()
        for name, hour, days in rows:
            line = QWidget()
            row = QHBoxLayout(line)
            row.setContentsMargins(0, 0, 0, 0)
            text = label(t("habit_row", name=name, hour=f"{hour:02d}:00", days=days))
            text.setWordWrap(True)
            row.addWidget(text, 1)
            delete = button(t("memory_delete"), flat=True)
            delete.setAutoDefault(False)
            delete.clicked.connect(lambda _=False, name=name: self.forget(name))
            row.addWidget(delete)
            self.habit_rows.addWidget(line)
            self.deletes.append(delete)
        if not rows:
            self.habit_rows.addWidget(label(t("habits_none"), muted=True))
        self.clear.setEnabled(bool(rows))
