"""The Usage page: how many tokens Fairy has used today, all models together."""

from datetime import date, timedelta

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QBoxLayout,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QScrollArea,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from .appearance import MOTION
from .icons import icon
from .usage import change_percent, fill_series, nice_ceiling, period_bounds, short
from .widgets import Toggle, button, label

RANGES = (("usage_today", 1), ("usage_7", 7), ("usage_30", 30))
KIND_COLORS = {
    "chat": None,  # The accent colour
    "files": "violet",
    "control": "#F2A33A",
    "search": "#2FBF8A",
    "translate": "#5AA9F5",
    "code": "#E0709B",
    "companion": "#F5B454",
    "memory": "#A68BFA",
    "deck": "#5AA9F5",
    "other": "muted",
}


def fade(color, alpha) -> QColor:
    """A palette colour at the given opacity (QColor cannot read the CSS rgba() text)."""
    shade = QColor(color)
    shade.setAlphaF(alpha)
    return shade


def tone(colors, name) -> QColor:
    """A palette colour by field name, a literal #rrggbb, or the accent for None."""
    if name is None:
        return QColor(colors.accent)
    return QColor(getattr(colors, name, name))


class BarChart(QWidget):
    """Stacked bars: tokens in at the bottom, tokens out on top, one slot per hour or day."""

    LEFT, RIGHT, TOP, BOTTOM = 46, 8, 10, 26

    def __init__(self, main):
        super().__init__()
        self.main = main
        self.rows: list[tuple] = []  # (label, tokens in, tokens out, tooltip)
        self.ticks: set[int] = set()
        self.top = 10
        self.grow = 1.0
        self.hover = -1
        self.setMinimumHeight(190)
        self.setMouseTracking(True)
        self.animation = QVariantAnimation(self, duration=MOTION["slow"] + 200)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.setStartValue(0.0)
        self.animation.setEndValue(1.0)
        self.animation.valueChanged.connect(self.grew)

    def grew(self, value):
        self.grow = float(value)
        self.update()

    def set_rows(self, rows, ticks, *, animate):
        self.rows, self.ticks = rows, set(ticks)
        self.top = nice_ceiling(max((r[1] + r[2] for r in rows), default=0))
        self.hover = -1
        total_in, total_out = sum(r[1] for r in rows), sum(r[2] for r in rows)
        self.setAccessibleDescription(
            f"{self.main.t('usage_in')} {total_in:,} · {self.main.t('usage_out')} {total_out:,}"
        )
        self.animation.stop()
        if animate and self.main.motion_enabled:
            self.grow = 0.0
            self.animation.start()
        else:
            self.grow = 1.0
        self.update()

    def plot(self) -> QRectF:
        return QRectF(
            self.LEFT,
            self.TOP,
            max(1, self.width() - self.LEFT - self.RIGHT),
            max(1, self.height() - self.TOP - self.BOTTOM),
        )

    def slot_at(self, x):
        area = self.plot()
        if not self.rows or not area.left() <= x <= area.right():
            return -1
        return min(len(self.rows) - 1, int((x - area.left()) / area.width() * len(self.rows)))

    def mouseMoveEvent(self, event):
        index = self.slot_at(event.position().x())
        if index != self.hover:
            self.hover = index
            self.update()
        if index >= 0:
            QToolTip.showText(event.globalPosition().toPoint(), self.rows[index][3], self)
        else:
            QToolTip.hideText()

    def leaveEvent(self, event):
        self.hover = -1
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        colors = self.main.colors
        area = self.plot()
        small = QFont(self.font())
        small.setPixelSize(11)
        p.setFont(small)
        for step in range(3):  # Zero, half and full scale
            y = area.bottom() - area.height() * step / 2
            p.setPen(QPen(fade(colors.line, 0.55 if step else 0.95), 1))
            p.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            p.setPen(QColor(colors.muted))
            p.drawText(
                QRectF(0, y - 9, self.LEFT - 8, 18),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                short(self.top * step // 2),
            )
        count = len(self.rows)
        if not count:
            return
        slot = area.width() / count
        width = max(3.0, min(30.0, slot * 0.62))
        first, second = QColor(colors.accent), QColor(colors.violet)
        for index, (name, tokens_in, tokens_out, _) in enumerate(self.rows):
            x = area.left() + slot * index + (slot - width) / 2
            if index == self.hover:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(fade(colors.accent, 0.09))
                p.drawRoundedRect(
                    QRectF(area.left() + slot * index, area.top(), slot, area.height()), 8, 8
                )
            if index in self.ticks:
                p.setPen(QColor(colors.muted))
                p.drawText(
                    QRectF(x - slot, area.bottom() + 5, width + 2 * slot, 18),
                    Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                    name,
                )
            # Each bar rises a little after the one before it.
            local = min(1.0, max(0.0, self.grow * 1.5 - 0.5 * index / max(count, 1)))
            full = (tokens_in + tokens_out) / self.top * area.height()
            height = full * local
            if full <= 0:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(fade(colors.line, 0.9))
                p.drawRoundedRect(QRectF(x + width / 2 - 1.5, area.bottom() - 3, 3, 3), 1.5, 1.5)
                continue
            height = max(height, min(full, 4.0) * local)
            bar = QRectF(x, area.bottom() - height, width, height)
            shape = QPainterPath()
            shape.addRoundedRect(bar, min(5.0, width / 2), min(5.0, width / 2))
            p.setClipPath(shape)
            share = tokens_in / (tokens_in + tokens_out)
            split = bar.bottom() - bar.height() * share
            gradient = QLinearGradient(0, bar.bottom(), 0, bar.top())
            gradient.setColorAt(0, first)
            gradient.setColorAt(1, first.lighter(125))
            p.fillRect(QRectF(x, split, width, bar.bottom() - split), gradient)
            top_part = QLinearGradient(0, split, 0, bar.top())
            top_part.setColorAt(0, second)
            top_part.setColorAt(1, second.lighter(130))
            p.fillRect(QRectF(x, bar.top(), width, split - bar.top()), top_part)
            p.setClipping(False)


class Dot(QWidget):
    """A small round colour key for the chart's legend."""

    def __init__(self, main, name):
        super().__init__()
        self.main, self.name = main, name
        self.setFixedSize(10, 10)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(tone(self.main.colors, self.name))
        p.drawEllipse(QRectF(0.5, 0.5, 9, 9))


class ShareRow(QWidget):
    """A name, its tokens and share, and a thin bar showing the share."""

    def __init__(self, main, name, caption, tokens, share, color):
        super().__init__()
        self.main, self.share, self.color, self.grow = main, share, color, 1.0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        line = QHBoxLayout()
        line.setSpacing(8)
        title = label(name, strong=True)
        title.setToolTip(name)
        line.addWidget(title, 1)
        if caption:
            line.addWidget(label(caption, chipLabel=True))
        value = label(f"{short(tokens)} · {share:.0%}", strong=True)
        line.addWidget(value)
        layout.addLayout(line)
        self.bar = QWidget()
        self.bar.setFixedHeight(8)
        self.bar.paintEvent = self.paint_bar
        layout.addWidget(self.bar)
        self.setAccessibleName(f"{name}: {tokens:,} ({share:.0%})")

    def paint_bar(self, event):
        p = QPainter(self.bar)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        colors = self.main.colors
        box = QRectF(self.bar.rect())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fade(colors.line, 0.75))
        p.drawRoundedRect(box, 4, 4)
        fill = max(box.height(), box.width() * self.share * self.grow)
        gradient = QLinearGradient(0, 0, fill, 0)
        gradient.setColorAt(0, self.color)
        gradient.setColorAt(1, self.color.lighter(130))
        p.setBrush(gradient)
        p.drawRoundedRect(QRectF(box.left(), box.top(), fill, box.height()), 4, 4)

    def set_grow(self, value):
        self.grow = value
        self.bar.update()


class Hero(QWidget):
    """The big card: the number of the day on a plain card, or on a quiet gradient when glass is chosen."""

    def __init__(self, main):
        super().__init__()
        self.main = main
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        colors = self.main.colors
        bounds = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        clip = QPainterPath()
        if colors.finish == "off":
            clip.addRoundedRect(bounds, 16, 16)
            p.fillPath(clip, QColor(colors.surface))
            p.setPen(QPen(QColor(colors.line), 1))
            p.drawPath(clip)
            return
        clip.addRoundedRect(bounds, 22, 22)
        p.setClipPath(clip)
        base = QLinearGradient(0, bounds.bottom(), bounds.right(), 0)
        base.setColorAt(0, QColor(colors.hero_start))
        base.setColorAt(1, QColor(colors.hero_end))
        p.fillRect(bounds, base)
        glow = QLinearGradient(bounds.width() * 0.4, bounds.bottom(), bounds.right(), 0)
        glow.setColorAt(0, QColor(135, 123, 251, 0))
        glow.setColorAt(0.5, QColor(135, 123, 251, 26))
        glow.setColorAt(1, QColor(73, 214, 249, 58))
        p.fillRect(bounds, glow)
        p.setPen(QPen(QColor(colors.accent), 2))
        p.drawLine(QPointF(28, 1), QPointF(min(128, bounds.width() * 0.2), 1))
        p.setClipping(False)
        p.setPen(QPen(QColor(colors.line), 1))
        p.drawPath(clip)


class UsagePage(QScrollArea):
    """Tokens used, all models together, with a chart and breakdowns."""

    def __init__(self, main):
        super().__init__()
        self.main = main
        self.days = 1
        self.shown = 0
        self.rows: list[ShareRow] = []
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)
        body = QWidget()
        body.setObjectName("usageBody")
        body.setStyleSheet("#usageBody { background: transparent; }")
        self.setStyleSheet("QScrollArea { background: transparent; }")
        self.setWidget(body)
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 8, 8)
        column.setSpacing(14)

        self.hero = hero = Hero(main)
        hero.setMinimumHeight(150)
        inner = QVBoxLayout(hero)
        inner.setContentsMargins(30, 18, 26, 18)
        inner.setSpacing(4)
        top = QHBoxLayout()
        self.eyebrow = label("", eyebrow=True)
        top.addWidget(self.eyebrow, 1)
        self.group = QButtonGroup(self)
        self.segments = []
        for index, (key, days) in enumerate(RANGES):
            item = button("", segment=True)
            item.setCheckable(True)
            item.setChecked(days == self.days)
            item.clicked.connect(lambda checked=False, value=days: self.choose(value))
            self.group.addButton(item, index)
            self.segments.append((item, key))
            top.addWidget(item)
        inner.addLayout(top)
        self.big = label("0", bigNumber=True)
        inner.addWidget(self.big)
        self.detail = label("", muted=True)
        inner.addWidget(self.detail)
        self.change = label("", deltaChip=True)
        inner.addWidget(self.change, 0, Qt.AlignmentFlag.AlignLeft)
        column.addWidget(hero)

        self.empty = empty = QWidget()
        empty.setObjectName("settingsCard")
        empty.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        gap = QVBoxLayout(empty)
        gap.setContentsMargins(24, 30, 24, 30)
        gap.setSpacing(6)
        self.empty_icon = label("")
        self.empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_title = label("", cardTitle=True)
        self.empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_body = label("", note=True)
        self.empty_body.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_body.setWordWrap(True)
        for item in (self.empty_icon, self.empty_title, self.empty_body):
            gap.addWidget(item)
        column.addWidget(empty)

        self.chart_card = card = self.card("usage")
        head = QHBoxLayout()
        self.chart_title = label("", cardTitle=True)
        head.addWidget(self.chart_title, 1)
        self.legend_in = label("", note=True)
        self.legend_out = label("", note=True)
        for name, text in (("accent", self.legend_in), ("violet", self.legend_out)):
            head.addWidget(Dot(main, name), 0, Qt.AlignmentFlag.AlignVCenter)
            head.addWidget(text)
            head.addSpacing(8)
        card.layout().addLayout(head)
        self.chart = BarChart(main)
        card.layout().addWidget(self.chart)
        column.addWidget(card)

        self.split = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.split.setSpacing(14)
        self.models_card = self.card("models")
        self.models_title = label("", cardTitle=True)
        self.models_box = QVBoxLayout()
        self.models_box.setSpacing(12)
        self.models_card.layout().addWidget(self.models_title)
        self.models_card.layout().addLayout(self.models_box)
        self.models_card.layout().addStretch(1)
        self.kinds_card = self.card("activity")
        self.kinds_title = label("", cardTitle=True)
        self.kinds_box = QVBoxLayout()
        self.kinds_box.setSpacing(12)
        self.kinds_card.layout().addWidget(self.kinds_title)
        self.kinds_card.layout().addLayout(self.kinds_box)
        self.kinds_card.layout().addStretch(1)
        self.split.addWidget(self.models_card, 1)
        self.split.addWidget(self.kinds_card, 1)
        self.split_host = QWidget()
        self.split_host.setLayout(self.split)
        self.split.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self.split_host)

        foot = QHBoxLayout()
        foot.setSpacing(12)
        self.note = label("", muted=True)
        self.note.setWordWrap(True)
        foot.addWidget(self.note, 1)
        self.show_line = Toggle("")
        self.show_line.setChecked(main.store.preference("usage_line", "1") == "1")
        self.show_line.toggled.connect(self.set_line)
        foot.addWidget(self.show_line)
        self.clear = button("", flat=True)
        self.clear.clicked.connect(self.ask_clear)
        foot.addWidget(self.clear)
        column.addLayout(foot)
        column.addStretch(1)

        self.count = QVariantAnimation(self, duration=700)
        self.count.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.count.valueChanged.connect(lambda value: self.big.setText(f"{int(value):,}"))
        self.sweep = QVariantAnimation(self, duration=MOTION["slow"] + 200)
        self.sweep.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.sweep.setStartValue(0.0)
        self.sweep.setEndValue(1.0)
        self.sweep.valueChanged.connect(lambda value: [r.set_grow(float(value)) for r in self.rows])
        self.retranslate()

    def card(self, glyph):
        card = QWidget()
        card.setObjectName("settingsCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 16, 20, 18)
        layout.setSpacing(12)
        card.glyph = glyph
        return card

    def resizeEvent(self, event):
        super().resizeEvent(event)
        narrow = event.size().width() < 760
        self.split.setDirection(
            QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        )

    def set_line(self, on):
        self.main.store.set_preference("usage_line", "1" if on else "0")

    def ask_clear(self):
        main = self.main
        if main.confirm(
            main.t("usage_clear_title"), main.t("usage_clear_body"), main.t("usage_clear")
        ):
            main.store.clear_usage()
            self.refresh()

    def choose(self, days):
        if days != self.days:
            self.days = days
            for item, (_, value) in zip((i for i, _ in self.segments), RANGES, strict=True):
                item.setChecked(value == days)
            self.refresh()

    def retranslate(self):
        t = self.main.t
        for item, key in self.segments:
            item.setText(t(key))
        self.legend_in.setText(t("usage_in"))
        self.legend_out.setText(t("usage_out"))
        self.models_title.setText(t("usage_by_model"))
        self.kinds_title.setText(t("usage_by_kind"))
        self.show_line.setText(t("usage_show_line"))
        self.show_line.setAccessibleName(t("usage_show_line"))
        self.clear.setText(t("usage_clear"))
        self.empty_title.setText(t("usage_empty_title"))
        self.empty_body.setText(t("usage_empty_body"))
        self.refresh(animate=False)

    def recolor(self):
        colors = self.main.colors
        self.empty_icon.setPixmap(
            icon("usage", colors.accent, 34, self.devicePixelRatioF()).pixmap(QSize(34, 34))
        )
        self.update()

    def refresh(self, animate=True):
        main, t, store = self.main, self.main.t, self.main.store
        self.recolor()
        today = date.today()
        first, last, before_first, before_last = period_bounds(self.days, today)
        totals = store.usage_totals(first, last)
        total = totals["tokens_in"] + totals["tokens_out"]
        earlier = store.usage_totals(before_first, before_last)
        name = t(RANGES[[d for _, d in RANGES].index(self.days)][0])
        self.eyebrow.setText(f"{t('usage_total')} · {name}")
        has_data = totals["calls"] > 0
        self.chart_card.setVisible(has_data)
        self.split_host.setVisible(has_data)
        self.empty.setVisible(not has_data)
        self.note.setText(self.footnote(totals) if has_data else t("usage_private"))
        minutes = totals["seconds"]
        spent = (
            f"{minutes / 60:.1f} {t('usage_min')}"
            if minutes >= 90
            else f"{minutes:.0f} {t('usage_sec')}"
        )
        self.detail.setText(
            t(
                "usage_detail",
                i=f"{totals['tokens_in']:,}",
                o=f"{totals['tokens_out']:,}",
                n=f"{totals['calls']:,}",
                s=spent,
            )
            if has_data
            else t("usage_none_yet")
        )
        percent = change_percent(total, earlier["tokens_in"] + earlier["tokens_out"])
        against = t("usage_vs_yesterday" if self.days == 1 else "usage_vs_before")
        if percent is None or not has_data:
            self.change.setVisible(False)
        else:
            sign = "+" if percent > 0 else "−" if percent < 0 else "±"
            self.change.setText(f"{sign}{abs(percent)}% {against}")
            self.change.setVisible(True)
        self.count.stop()
        if animate and main.motion_enabled and total:
            self.count.setStartValue(0)
            self.count.setEndValue(total)
            self.count.start()
        else:
            self.big.setText(f"{total:,}")
        self.big.setAccessibleName(f"{t('usage_total')}: {total:,}")
        if not has_data:
            return
        self.draw_chart(first, last, today, animate)
        self.draw_breakdowns(first, last, total, animate)

    def draw_chart(self, first, last, today, animate):
        t, store = self.main.t, self.main.store
        if self.days == 1:
            data = fill_series(store.usage_series(first, last, hourly=True), range(24))
            rows = [
                (str(hour), a, b, t("usage_tip_hour", h=f"{hour:02d}", i=f"{a:,}", o=f"{b:,}"))
                for hour, a, b in data
            ]
            ticks = range(0, 24, 3)
            self.chart_title.setText(t("usage_by_hour"))
        else:
            days = [(today - timedelta(days=n)).isoformat() for n in range(self.days - 1, -1, -1)]
            data = fill_series(store.usage_series(first, last), days)
            rows = [
                (
                    f"{day[8:]}/{day[5:7]}",
                    a,
                    b,
                    t("usage_tip_day", d=f"{day[8:]}/{day[5:7]}", i=f"{a:,}", o=f"{b:,}"),
                )
                for day, a, b in data
            ]
            ticks = range(0, len(rows), 1 if self.days <= 7 else 5)
            self.chart_title.setText(t("usage_by_day"))
        self.chart.set_rows(rows, ticks, animate=animate)

    def draw_breakdowns(self, first, last, total, animate):
        t, store, colors = self.main.t, self.main.store, self.main.colors
        for box in (self.models_box, self.kinds_box):
            while box.count():
                widget = box.takeAt(0).widget()
                if widget is not None:
                    # Hide it at once: a widget only waiting to be deleted is still painted.
                    widget.hide()
                    widget.setParent(None)
                    widget.deleteLater()
        self.rows = []
        for model, local, tokens_in, tokens_out, calls in store.usage_models(first, last)[:6]:
            tokens = tokens_in + tokens_out
            row = ShareRow(
                self.main,
                model or t("unconfigured"),
                t("local" if local else "cloud"),
                tokens,
                tokens / total if total else 0,
                tone(colors, None),
            )
            self.models_box.addWidget(row)
            self.rows.append(row)
        for kind, tokens_in, tokens_out, calls in store.usage_kinds(first, last):
            tokens = tokens_in + tokens_out
            try:
                kind_label = t("usage_kind_" + kind)
            except KeyError:
                kind_label = t("usage_kind_other")
            row = ShareRow(
                self.main,
                kind_label,
                "",
                tokens,
                tokens / total if total else 0,
                tone(colors, KIND_COLORS.get(kind, "muted")),
            )
            self.kinds_box.addWidget(row)
            self.rows.append(row)
        self.sweep.stop()
        if animate and self.main.motion_enabled:
            for row in self.rows:
                row.set_grow(0.0)
            self.sweep.start()

    def footnote(self, totals):
        exact = round(100 * totals["exact"] / totals["calls"])
        return self.main.t("usage_note", p=exact)
