"""Liquid glass: the shared painting of a glass card and the water-drop motions.

Everything is plain QPainter on the app's own background (no live blur of what lies behind a widget). Motion runs on
the app's springs, only while something is moving, and jumps straight to the end when motion is reduced.
"""

from time import monotonic

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from .appearance import glass_stops
from .spring import Spring


def tint(color: str, alpha: float) -> QColor:
    result = QColor(color)
    result.setAlphaF(max(0.0, min(1.0, alpha)))
    return result


def light_theme(colors) -> bool:
    return QColor(colors.shell).lightness() > 128


def paint_glass(painter, rect: QRectF, colors, radius: float, lift: float = 0.0, focus=False):
    """A pane in the chosen finish: clear glass is a bright rim around almost nothing, frosted glass a soft solid
    tint with a shadow, and "off" a plain card."""
    light = light_theme(colors)
    shape = QPainterPath()
    shape.addRoundedRect(rect, radius, radius)
    painter.setPen(Qt.PenStyle.NoPen)
    if colors.finish == "frosted":  # A shadow under clear glass would show through it and dirty it
        for step in (3, 2, 1):
            painter.setBrush(tint("#000000", (0.025 if light else 0.07) * (1 + lift) / step))
            painter.drawRoundedRect(rect.adjusted(-step, step, step, step * 2), radius, radius)
    body = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    for stop, (colour, amount) in zip((0.0, 0.45, 1.0), glass_stops(colors), strict=True):
        body.setColorAt(stop, tint(colour, amount))
    painter.fillPath(shape, body)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if colors.finish == "off":
        painter.fillPath(shape, tint(colors.accent, 0.08 * lift))
        painter.setPen(QPen(QColor(colors.accent if lift > 0.5 else colors.line), 1))
    else:
        if lift:
            painter.fillPath(shape, tint("#ffffff", 0.04 * lift))
        clear = colors.finish == "clear"
        rim = QLinearGradient(rect.topLeft(), rect.bottomRight())
        rim.setColorAt(0, tint("#ffffff", 0.95 if light else (0.55 if clear else 0.22)))
        rim.setColorAt(0.35, tint(colors.line, 0.55))
        rim.setColorAt(0.75, tint("#ffffff", 0.14 if clear else 0.06))
        rim.setColorAt(1, tint(colors.accent, 0.30 + 0.4 * lift))
        painter.setPen(QPen(rim, 1.2))
    painter.drawPath(shape)
    if focus:
        painter.setPen(QPen(QColor(colors.accent), 2))
        painter.drawPath(shape)


def paint_ripple(painter, rect: QRectF, colors, radius: float, centre: QPointF, progress: float):
    """The ring a drop leaves where the card was pressed; `progress` runs 0..1."""
    if not 0.0 < progress < 1.0:
        return
    clip = QPainterPath()
    clip.addRoundedRect(rect, radius, radius)
    painter.save()
    painter.setClipPath(clip)
    reach = 12 + progress * max(rect.width(), rect.height()) * 0.9
    ring = QRadialGradient(centre, reach)
    fade = 1.0 - progress
    ring.setColorAt(0.0, tint(colors.accent, 0.0))
    ring.setColorAt(0.72, tint(colors.accent, 0.10 * fade))
    ring.setColorAt(0.9, tint("#ffffff", 0.34 * fade))
    ring.setColorAt(1.0, tint(colors.accent, 0.0))
    painter.fillRect(rect, ring)
    painter.restore()


def paint_drop_glass(painter, shape: QPainterPath, rect: QRectF, colors, glow: float = 0.0):
    """What makes a filled shape read as a drop of water: light on top, light gathered below, a wet rim."""
    if colors.finish == "off":
        return
    light = light_theme(colors)
    gleam = 0.0 if colors.finish == "frosted" else (0.45 if light else 0.07)
    gloss = QLinearGradient(rect.topLeft(), QPointF(rect.left(), rect.top() + rect.height() * 0.4))
    gloss.setColorAt(0, tint("#ffffff", gleam + 0.06 * glow))
    gloss.setColorAt(1, tint("#ffffff", 0.0))
    painter.fillPath(shape, gloss)
    pool = QRadialGradient(
        QPointF(rect.center().x(), rect.bottom() + 6), max(40.0, rect.width() * 0.42)
    )
    pool.setColorAt(0, tint(colors.accent, 0.08 + 0.12 * glow))
    pool.setColorAt(1, tint(colors.accent, 0.0))
    painter.fillPath(shape, pool)
    painter.save()
    painter.setClipPath(shape)
    rim = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    rim.setColorAt(0, tint("#ffffff", 0.9 if light else 0.5))
    rim.setColorAt(0.45, tint("#ffffff", 0.04))
    rim.setColorAt(1, tint(colors.accent, 0.25))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(rim, 3.0))  # Half of it is clipped away: a thin line just inside the edge
    painter.drawPath(shape)
    painter.restore()


class Flow(QTimer):
    """Advances some springs about 60 times a second until all rest, then stops."""

    def __init__(self, owner, springs, painted):
        super().__init__(owner)
        self.owner, self.springs, self.painted = owner, springs, painted
        self.last = 0.0
        self.setInterval(16)
        self.timeout.connect(self.step)

    def go(self):
        if not getattr(self.owner.window(), "motion_enabled", True) or not self.owner.isVisible():
            for spring in self.springs:
                spring.snap(spring.target)
            self.stop()
            self.painted()
        elif not self.isActive():
            self.last = monotonic()
            self.start()

    def step(self):
        now = monotonic()
        seconds, self.last = min(0.05, now - self.last), now
        for spring in self.springs:
            spring.advance(seconds)
        if all(spring.settled for spring in self.springs):
            self.stop()
        self.painted()


class NavDrop(QWidget):
    """The drop of water behind the open page's entry: it stretches towards a new entry and pulls itself in."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.target: QWidget | None = None
        self.top, self.bottom = Spring(260, 24), Spring(260, 24)
        self.flow = Flow(self, (self.top, self.bottom), self.update)
        parent.installEventFilter(self)

    def follow(self, button) -> None:
        if self.target is not None:
            self.target.removeEventFilter(self)
        self.target = button
        button.installEventFilter(self)
        self.place()

    def place(self) -> None:
        parent = self.parentWidget()
        self.setGeometry(parent.rect())
        self.lower()
        button = self.target
        if button is None or not button.isVisibleTo(parent):
            self.hide()
            return
        first = self.isHidden()
        self.show()
        y = button.mapTo(parent, button.rect().topLeft()).y()
        down = y > self.top.target
        # The side that leads is quicker than the side that trails: that is the stretch.
        if y != self.top.target:  # A second look at the same place must not turn the drop around
            self.top.stiffness, self.bottom.stiffness = (190, 420) if down else (420, 190)
        self.top.target, self.bottom.target = float(y), float(y + button.height())
        if first:
            self.top.snap(self.top.target)
            self.bottom.snap(self.bottom.target)
            self.update()
        else:
            self.flow.go()

    def eventFilter(self, watched, event):
        if event.type() in (
            QEvent.Type.Move,
            QEvent.Type.Resize,
            QEvent.Type.Show,
            QEvent.Type.Hide,
        ):
            QTimer.singleShot(0, self.place)
        return False

    def paintEvent(self, event):
        if self.target is None:
            return
        parent = self.parentWidget()
        left = self.target.mapTo(parent, self.target.rect().topLeft()).x()
        height = max(8.0, self.bottom.value - self.top.value)
        pinch = min(7.0, max(0.0, height - self.target.height()) * 0.16)  # Longer means thinner
        rect = QRectF(left + pinch, self.top.value, self.target.width() - 2 * pinch, height)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_glass(
            painter, rect.adjusted(0.5, 0.5, -0.5, -0.5), self.window().colors, 14, lift=0.8
        )
