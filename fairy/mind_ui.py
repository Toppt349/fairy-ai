"""What Fairy "feels" and what she has noticed about the user's habits: see it, switch it off, delete it."""

from datetime import date, datetime

from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QRadialGradient
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from .inner import LESSONS
from .material import style_titlebar
from .widgets import ClickToggle, Toggle, button, icon_badge, label, scroll_body

METERS = ("energy", "cheer", "closeness", "focus")
WISHES = ("social", "curious", "helpful")
TRAIT_METERS = ("warmth", "playfulness", "curiosity", "directness")
MOOD_COLORS = {"calm": "#5fb4ff", "happy": "#ffb84d", "sleepy": "#9a8cff", "focused": "#4fd1a5"}


class MoodDot(QWidget):
    """A soft glowing ball in the colour of the mood: the first thing to look at."""

    def __init__(self):
        super().__init__()
        self.color, self.on = QColor(MOOD_COLORS["calm"]), True
        self.setFixedSize(QSize(64, 64))

    def show_mood(self, mood: str, on: bool) -> None:
        self.color, self.on = QColor(MOOD_COLORS.get(mood, MOOD_COLORS["calm"])), on
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        centre = QPointF(self.width() / 2, self.height() / 2)
        tone = QColor(self.color if self.on else QColor("#8a8f9c"))
        halo = QRadialGradient(centre, 32)
        glow = QColor(tone)
        glow.setAlpha(90 if self.on else 30)
        halo.setColorAt(0.5, glow)
        glow.setAlpha(0)
        halo.setColorAt(1.0, glow)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(centre, 32, 32)
        ball = QRadialGradient(QPointF(centre.x() - 6, centre.y() - 7), 24)
        ball.setColorAt(0.0, tone.lighter(150))
        ball.setColorAt(1.0, tone if self.on else tone.darker(130))
        painter.setBrush(ball)
        painter.drawEllipse(centre, 18, 18)


class MindDialog(QDialog):
    def __init__(self, main):
        super().__init__(main)
        self.main, self.t, self.colors = main, main.t, main.colors
        t = self.t
        self.setWindowTitle(t("mind_title"))
        self.setObjectName("voiceOptions")  # Borrows the themed check box of that dialog's style
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        area, body = scroll_body(self, 600, 760)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(area, 1)
        self.layout_ = QVBoxLayout(body)
        layout = self.layout_
        layout.setContentsMargins(22, 20, 22, 16)
        layout.setSpacing(14)

        # The first card: the mood now, with the main switch
        hero, hero_body = self.card()
        top = QHBoxLayout()
        top.setSpacing(16)
        self.dot = MoodDot()
        top.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignVCenter)
        words = QVBoxLayout()
        words.setSpacing(3)
        self.mood = label("", heading=True)
        self.mood.setStyleSheet(
            f"font-size: 22px; font-weight: 700; color: {main.colors.text}; background: transparent;"
        )
        words.addWidget(self.mood)
        self.mood_note = label("", muted=True)
        self.mood_note.setWordWrap(True)
        words.addWidget(self.mood_note)
        top.addLayout(words, 1)
        hero_body.addLayout(top)
        self.mind_on = self.switch_row(hero_body, t("mind_on"), "mind_on", "1")
        self.simulated = label(t("mind_subtitle"), note=True)
        self.simulated.setWordWrap(True)
        hero_body.addWidget(self.simulated)
        layout.addWidget(hero)

        feelings, box = self.card("activity", t("mind_feelings"))
        self.meters = self.meter_rows(box, METERS, "mind_")
        layout.addWidget(feelings)

        wishes, box = self.card("spark", t("mind_wishes"), t("mind_wishes_note"))
        self.meters.update(self.meter_rows(box, WISHES, "mind_"))
        self.initiative = self.switch_row(box, t("initiative_on"), "initiative_on", "0")
        layout.addWidget(wishes)

        nature, box = self.card("persona", t("mind_nature"), t("mind_traits"))
        self.trait_meters = self.meter_rows(box, TRAIT_METERS, "trait_")
        layout.addWidget(nature)

        noticed, box = self.card("chat", t("mind_noticed"))
        self.why = label("", muted=True)
        self.why.setWordWrap(True)
        box.addWidget(self.why)
        layout.addWidget(noticed)

        between, box = self.card("chat", t("inner_title"), t("inner_note"))
        self.inner_on = self.switch_row(box, t("inner_on"), "inner_on", "1")
        self.tastes = label("", muted=True)
        self.tastes.setWordWrap(True)
        box.addWidget(self.tastes)
        self.lessons = label("", muted=True)
        self.lessons.setWordWrap(True)
        box.addWidget(self.lessons)
        self.event_rows = QVBoxLayout()
        self.event_rows.setSpacing(6)
        box.addLayout(self.event_rows)
        layout.addWidget(between)

        habits, box = self.card("memory", t("habits_title"))
        self.habits_on = self.switch_row(box, t("habits_on"), "habits_on", "1")
        self.habit_rows = QVBoxLayout()
        self.habit_rows.setSpacing(6)
        box.addLayout(self.habit_rows)
        layout.addWidget(habits)

        # Both buttons that throw something away sit together at the end
        footer = QHBoxLayout()
        self.clear = button(t("habits_clear"), flat=True)
        self.clear.clicked.connect(self.clear_habits)
        self.reset = button(t("mind_reset"), flat=True)
        self.reset.clicked.connect(self.reset_mind)
        footer.addWidget(self.reset)
        footer.addWidget(self.clear)
        footer.addStretch()
        layout.addLayout(footer)
        layout.addStretch()
        for item in (self.reset, self.clear):
            item.setAutoDefault(False)
        self.deletes = []
        self.refresh()

    def card(self, glyph: str = "", title: str = "", note: str = ""):
        """A glass card like the ones in Settings; returns it and the layout to fill."""
        card = QWidget()
        card.setObjectName("settingsCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        body = QVBoxLayout(card)
        body.setContentsMargins(20, 16, 20, 18)
        body.setSpacing(10)
        if title:
            head = QHBoxLayout()
            head.setSpacing(10)
            head.addWidget(icon_badge(glyph, self.main.colors, self.main.devicePixelRatioF(), 30))
            head.addWidget(label(title, cardTitle=True), 1)
            body.addLayout(head)
        if note:
            text = label(note, note=True)
            text.setWordWrap(True)
            body.addWidget(text)
        return card, body

    def switch_row(self, layout, text: str, preference: str, default: str) -> Toggle:
        """A switch with text that wraps, since a long sentence on the box itself would run off the window."""
        row = QHBoxLayout()
        row.setSpacing(10)
        box = Toggle("")
        box.setChecked(self.main.store.preference(preference, default) == "1")
        box.setAccessibleName(text)
        box.toggled.connect(lambda on: self.switch(preference, on))
        words = label(text, strong=True)
        words.setWordWrap(True)
        ClickToggle(words, box.toggle)
        row.addWidget(box, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(words, 1)
        layout.addLayout(row)
        return box

    def meter_rows(self, layout, names, prefix: str) -> dict:
        """One row per name: the words, a bar and its percent; the dict maps a name to (bar, percent label)."""
        found = {}
        for name in names:
            row = QHBoxLayout()
            row.setSpacing(12)
            title = label(self.t(prefix + name), strong=True)
            title.setMinimumWidth(120)
            meter = QProgressBar()
            meter.setRange(0, 100)
            meter.setTextVisible(False)
            meter.setAccessibleName(self.t(prefix + name))
            percent = label("", muted=True)
            percent.setMinimumWidth(40)
            percent.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(title)
            row.addWidget(meter, 1)
            row.addWidget(percent)
            layout.addLayout(row)
            found[name] = Meter(meter, percent)
        return found

    def showEvent(self, event):
        super().showEvent(event)
        style_titlebar(self, self.main.colors)

    def switch(self, name: str, on: bool):
        self.main.store.set_preference(name, str(int(on)))
        self.main.refresh_feeling()
        self.refresh()

    def reset_mind(self):
        self.main.mind.reset()
        self.main.inner.reset()
        self.main.refresh_feeling()
        self.refresh()

    def forget_event(self, said: str):
        self.main.inner.forget(said)
        self.refresh()

    def refresh_inner(self, on: bool):
        t, inner = self.t, self.main.inner
        self.inner_on.setEnabled(on)
        self.tastes.setText("\n".join(f"{name}: {value}" for name, value in inner.tastes()))
        said = [LESSONS[name][1] for name in inner.lessons(date.today())]
        self.lessons.setText(t("inner_lessons", lessons=" · ".join(said)) if said else t("inner_no_lessons"))
        while self.event_rows.count():
            item = self.event_rows.takeAt(0).widget()
            item.hide()
            item.deleteLater()
        self.event_deletes = []
        for event in inner.events:
            line = QWidget()
            row = QHBoxLayout(line)
            row.setContentsMargins(0, 0, 0, 0)
            state = t("inner_asked") if event["asked"] else event["due"]
            text = label(f"{event['said']}  ({state})")
            text.setWordWrap(True)
            row.addWidget(text, 1)
            delete = button(t("memory_delete"), flat=True)
            delete.setAutoDefault(False)
            delete.clicked.connect(lambda _=False, words=event["said"]: self.forget_event(words))
            row.addWidget(delete)
            self.event_rows.addWidget(line)
            self.event_deletes.append(delete)
        if not inner.events:
            self.event_rows.addWidget(label(t("inner_nothing"), muted=True))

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
        self.dot.show_mood(feeling.mood, on)
        self.initiative.setEnabled(on)  # Nothing is said on her own while the feelings are off
        self.refresh_inner(on)
        self.mood.setText(t("mind_now", mood=t("mood_" + feeling.mood)) if on else t("mind_off"))
        self.mood_note.setText(t("mood_note_" + feeling.mood) if on else t("mind_off_note"))
        for name, meter in self.meters.items():
            meter.show(getattr(feeling, name) if on else None)
        for name, meter in self.trait_meters.items():
            meter.show(mind.traits[name] if on else None)
        reasons = [f"{when}   {why}" for when, why in reversed(mind.reasons)]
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
            delete.setToolTip(t("habit_forget_tip", name=name))
            delete.clicked.connect(lambda _=False, name=name: self.forget(name))
            row.addWidget(delete)
            self.habit_rows.addWidget(line)
            self.deletes.append(delete)
        if not rows:
            self.habit_rows.addWidget(label(t("habits_none"), muted=True))
        self.clear.setEnabled(bool(rows))


class Meter:
    """A bar with its percent; shows 0 and a dash while the feelings are off."""

    def __init__(self, bar: QProgressBar, percent):
        self.bar, self.percent = bar, percent

    def show(self, value: float | None) -> None:
        self.bar.setValue(0 if value is None else round(value * 100))
        self.bar.setEnabled(value is not None)
        self.percent.setText("–" if value is None else f"{round(value * 100)}%")
