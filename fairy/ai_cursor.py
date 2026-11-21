"""Fairy's own pointer: a small glowing cursor that glides to each target and ripples on a click.

Windows has one system cursor, so the real pointer still jumps to each target while Fairy works.
This overlay is drawn on top, ignores the mouse and keyboard, and shows where Fairy is acting.
"""

import ctypes
import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication, QWidget

from .displays import list_displays
from .spring import Spring

SIZE = 168
TIP = QPointF(64, 64)  # The cursor's tip inside the overlay window
RIPPLE_SECONDS = 0.55
HIDE_AFTER = 1.6
FRAME = 16  # ms, about 60 fps while something is moving


def physical_to_logical(x, y, screens=None, displays=None):
    """Convert a Windows-MCP screen point (physical pixels) into Qt's logical coordinates.

    Qt reports monitors in device-independent pixels, so on a scaled monitor the same point has
    smaller numbers. Monitors are matched by size and left-to-right order.
    """
    screens = QApplication.screens() if screens is None else screens
    displays = list_displays() if displays is None else displays
    ordered = sorted(screens, key=lambda s: (s.geometry().x(), s.geometry().y()))
    for display, screen in zip(displays, ordered):
        if display.left <= x < display.right and display.top <= y < display.bottom:
            ratio = screen.devicePixelRatio() or 1.0
            geometry = screen.geometry()
            return (
                geometry.x() + (x - display.left) / ratio,
                geometry.y() + (y - display.top) / ratio,
            )
    return float(x), float(y)


def native_flags(window):
    """Make the window truly click-through and focus-free at the Win32 level."""
    try:
        user32 = ctypes.windll.user32
        hwnd = int(window.winId())
        style = user32.GetWindowLongW(hwnd, -20)
        # WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_LAYERED
        user32.SetWindowLongW(hwnd, -20, style | 0x20 | 0x08000000 | 0x80 | 0x80000)
    except (OSError, AttributeError):
        pass


class AICursor(QWidget):
    def __init__(self, parent=None, *, accent="#7C9CFF", violet="#B28CFF"):
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.resize(SIZE, SIZE)
        self.accent, self.violet = QColor(accent), QColor(violet)
        self.x = Spring(stiffness=520, damping=34)
        self.y = Spring(stiffness=520, damping=34)
        self.squish = Spring(stiffness=700, damping=22, value=1.0, target=1.0)
        self.trail = []  # recent positions for a short comet tail
        self.ripples = []  # (x, y, started)
        self.pressed = False
        self.placed = False
        self.last_event = 0.0
        self.last_tick = time.perf_counter()
        self.timer = QTimer(self)
        self.timer.setInterval(FRAME)
        self.timer.timeout.connect(self.tick)
        self.idle = QTimer(self)
        self.idle.setSingleShot(True)
        self.idle.timeout.connect(self.hide_now)

    def colors(self, accent, violet):
        self.accent, self.violet = QColor(accent), QColor(violet)

    # --- events from the agent -------------------------------------------------------------

    def handle(self, kind, x, y):
        if kind == "hide":
            self.idle.start(int(HIDE_AFTER * 1000))
            return
        self.idle.stop()
        lx, ly = physical_to_logical(x, y)
        if kind == "glide" or not self.placed:
            self.glide(lx, ly)
        if kind == "click":
            self.glide(lx, ly)
            self.ripples.append((lx, ly, time.perf_counter()))
            self.squish.target = 0.78
            QTimer.singleShot(90, self.release_squish)
        elif kind == "press":
            self.pressed = True
            self.squish.target = 0.78
        elif kind == "release":
            self.pressed = False
            self.ripples.append((lx, ly, time.perf_counter()))
            self.squish.target = 1.0
        self.start()

    def release_squish(self):
        if not self.pressed:
            self.squish.target = 1.0

    def glide(self, lx, ly):
        if not self.placed:
            # First appearance: fade in where it will act instead of flying across the screen.
            self.x.snap(lx)
            self.y.snap(ly)
            self.placed = True
        self.x.target, self.y.target = lx, ly

    def start(self):
        if not self.isVisible():
            self.move_to_cursor()
            self.show()
            native_flags(self)
        self.last_tick = time.perf_counter()
        if not self.timer.isActive():
            self.timer.start()

    def hide_now(self):
        self.timer.stop()
        self.hide()
        self.placed = False
        self.trail.clear()
        self.ripples.clear()
        self.pressed = False
        self.squish.snap(1.0)

    # --- animation -------------------------------------------------------------------------

    def move_to_cursor(self):
        self.move(round(self.x.value - TIP.x()), round(self.y.value - TIP.y()))

    def tick(self):
        now = time.perf_counter()
        seconds = min(0.05, now - self.last_tick)
        self.last_tick = now
        for spring in (self.x, self.y, self.squish):
            spring.advance(seconds)
        self.trail.append((self.x.value, self.y.value))
        del self.trail[:-9]
        self.ripples = [r for r in self.ripples if now - r[2] < RIPPLE_SECONDS]
        self.move_to_cursor()
        self.update()
        moving = not (self.x.settled and self.y.settled and self.squish.settled)
        if not moving and not self.ripples and len(set(self.trail)) <= 1:
            self.timer.stop()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        now = time.perf_counter()
        origin = QPointF(self.x.value, self.y.value)

        def local(point):
            return QPointF(point[0] - self.x.value + TIP.x(), point[1] - self.y.value + TIP.y())

        # Comet tail: fading dots behind the tip while it travels.
        for index, point in enumerate(self.trail[:-1]):
            fade = (index + 1) / len(self.trail)
            color = QColor(self.accent)
            color.setAlphaF(0.22 * fade)
            painter.setBrush(QBrush(color))
            painter.setPen(Qt.PenStyle.NoPen)
            radius = 2 + 4 * fade
            painter.drawEllipse(local(point), radius, radius)

        # Click ripples: two expanding rings and a few sparks.
        for rx, ry, started in self.ripples:
            progress = min(1.0, (now - started) / RIPPLE_SECONDS)
            centre = QPointF(rx - origin.x() + TIP.x(), ry - origin.y() + TIP.y())
            ease = 1 - (1 - progress) ** 3
            for lag, width in ((0.0, 3.0), (0.18, 2.0)):
                step = max(0.0, min(1.0, (progress - lag) / (1 - lag)))
                if step <= 0:
                    continue
                color = QColor(self.accent if lag == 0 else self.violet)
                color.setAlphaF(0.85 * (1 - step))
                painter.setPen(QPen(color, width * (1 - 0.5 * step)))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                radius = 8 + 46 * (1 - (1 - step) ** 3)
                painter.drawEllipse(centre, radius, radius)
            spark = QColor(255, 255, 255)
            spark.setAlphaF(0.9 * (1 - progress))
            painter.setBrush(QBrush(spark))
            painter.setPen(Qt.PenStyle.NoPen)
            for number in range(6):
                angle = number * math.tau / 6 + 0.4
                distance = 14 + 30 * ease
                dot = QPointF(
                    centre.x() + math.cos(angle) * distance, centre.y() + math.sin(angle) * distance
                )
                painter.drawEllipse(dot, 2.2 * (1 - progress), 2.2 * (1 - progress))

        painter.save()
        painter.translate(TIP)
        painter.scale(self.squish.value, self.squish.value)
        self.draw_pointer(painter)
        painter.restore()
        self.draw_badge(painter)

    def draw_pointer(self, painter):
        # Soft glow under the arrow.
        glow = QRadialGradient(QPointF(6, 10), 30)
        glow.setColorAt(0.0, QColor(self.accent.red(), self.accent.green(), self.accent.blue(), 90))
        glow.setColorAt(1.0, QColor(self.accent.red(), self.accent.green(), self.accent.blue(), 0))
        painter.setBrush(QBrush(glow))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(6, 10), 30, 30)
        # A rounded arrow with its tip at the origin.
        arrow = QPainterPath()
        arrow.moveTo(0, 0)
        arrow.lineTo(0, 24)
        arrow.lineTo(6.2, 18.2)
        arrow.lineTo(10.6, 28.6)
        arrow.lineTo(14.6, 26.9)
        arrow.lineTo(10.4, 16.8)
        arrow.lineTo(18.6, 16.4)
        arrow.closeSubpath()
        fill = QLinearGradient(0, 0, 18, 28)
        fill.setColorAt(0.0, self.accent.lighter(125))
        fill.setColorAt(1.0, self.violet)
        painter.setBrush(QBrush(fill))
        painter.setPen(
            QPen(
                QColor(255, 255, 255, 235),
                1.9,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.drawPath(arrow)

    def draw_badge(self, painter):
        """A small "AI" tag next to the pointer, so it is never mistaken for the user's cursor."""
        rect = QRectF(TIP.x() + 20, TIP.y() + 22, 26, 16)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(20, 24, 38, 215)))
        painter.drawRoundedRect(rect, 8, 8)
        painter.setPen(QPen(QColor(255, 255, 255, 240)))
        font = QFont("IBM Plex Sans Thai")
        font.setPixelSize(10)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "AI")
