"""The special-day effects: drawn with QPainter (no image files), in a click-through layer under the Island.

`paint(painter, width, height, t, kind)` gives the same picture for the same moment, so it can be tested.
"""

import os
from datetime import date, datetime
from math import cos, pi, sin
from random import Random

from PySide6.QtCore import QElapsedTimer, QObject, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from . import holidays

SECONDS = 4.5
WIDTH, HEIGHT = 560, 320


def glow(painter, x, y, radius, color, alpha=110):
    light = QRadialGradient(QPointF(x, y), radius)
    inner, outer = QColor(color), QColor(color)
    inner.setAlpha(alpha)
    outer.setAlpha(0)
    light.setColorAt(0, inner)
    light.setColorAt(1, outer)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(light)
    painter.drawEllipse(QPointF(x, y), radius, radius)


def fill(painter, color):
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))


def heart_path(size: float) -> QPainterPath:
    path = QPainterPath(QPointF(0, size * 0.9))
    path.cubicTo(-size * 1.3, size * 0.1, -size * 0.8, -size * 0.9, 0, -size * 0.3)
    path.cubicTo(size * 0.8, -size * 0.9, size * 1.3, size * 0.1, 0, size * 0.9)
    return path


# One thing of each kind, drawn around (0, 0); `s` is its size, `i` picks its colour, `t` moves its parts.
def draw_heart(painter, s, i, t):
    glow(painter, 0, 0, s * 2, "#ff5d8f", 70)
    fill(painter, ("#ff5d8f", "#ff8fb1", "#ff3d6e")[i % 3])
    painter.drawPath(heart_path(s))
    fill(painter, "#ffd5e2")
    painter.drawEllipse(QPointF(-s * 0.45, -s * 0.2), s * 0.18, s * 0.14)


def draw_balloon(painter, s, i, t):
    color = QColor(("#ff6e7c", "#ffd54a", "#62e6ff", "#a68bfa", "#7ce38b")[i % 5])
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(255, 255, 255, 150), 1))
    string = QPainterPath(QPointF(0, s))
    string.cubicTo(s * 0.5 * sin(t * 3 + i), s * 1.6, -s * 0.5 * sin(t * 3 + i), s * 2.2, 0, s * 2.8)
    painter.drawPath(string)
    fill(painter, color)
    painter.drawEllipse(QRectF(-s * 0.8, -s, s * 1.6, s * 2))
    painter.drawEllipse(QPointF(0, s * 1.05), s * 0.14, s * 0.12)
    fill(painter, color.lighter(165))
    painter.drawEllipse(QRectF(-s * 0.48, -s * 0.66, s * 0.36, s * 0.6))


def draw_lantern(painter, s, i, t):
    glow(painter, 0, 0, s * 2.4, "#ff6a3d", 90)
    fill(painter, "#e0262f")
    painter.drawEllipse(QRectF(-s, -s * 0.8, 2 * s, 1.6 * s))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor("#ffcf5c"), 1))
    for part in (0.35, 0.72):
        painter.drawEllipse(QRectF(-s * part, -s * 0.8, 2 * s * part, 1.6 * s))
    fill(painter, "#ffcf5c")
    painter.drawRoundedRect(QRectF(-s * 0.5, -s * 1.02, s, s * 0.28), 2, 2)
    painter.drawRoundedRect(QRectF(-s * 0.5, s * 0.74, s, s * 0.28), 2, 2)
    painter.setPen(QPen(QColor("#ffcf5c"), 1.4))
    painter.drawLine(QPointF(0, s), QPointF(s * 0.2 * sin(t * 4 + i), s * 1.7))


def draw_drop(painter, s, i, t):
    path = QPainterPath(QPointF(0, -s * 1.5))
    path.cubicTo(s * 0.4, -s * 0.7, s, -s * 0.1, s, s * 0.4)
    path.arcTo(QRectF(-s, -s * 0.6, 2 * s, 2 * s), 0, -180)
    path.cubicTo(-s, -s * 0.1, -s * 0.4, -s * 0.7, 0, -s * 1.5)
    fill(painter, ("#62d6ff", "#8be4ff", "#3fb8f5")[i % 3])
    painter.drawPath(path)
    fill(painter, "#e8fbff")
    painter.drawEllipse(QPointF(-s * 0.4, s * 0.35), s * 0.2, s * 0.32)


def draw_jasmine(painter, s, i, t):
    glow(painter, 0, 0, s * 1.8, "#ffffff", 50)
    painter.setPen(QPen(QColor("#cfd8c4"), 0.8))
    painter.setBrush(QColor("#fffdf4"))
    for petal in range(5):
        painter.save()
        painter.rotate(72 * petal)
        painter.drawEllipse(QRectF(-s * 0.34, -s * 1.15, s * 0.68, s * 1.1))
        painter.restore()
    fill(painter, "#ffd54a")
    painter.drawEllipse(QPointF(0, 0), s * 0.26, s * 0.26)


def draw_petal(painter, s, i, t):
    path = QPainterPath(QPointF(0, -s))
    path.cubicTo(s, -s * 0.4, s * 0.6, s * 0.7, 0, s)
    path.cubicTo(-s * 0.6, s * 0.7, -s, -s * 0.4, 0, -s)
    fill(painter, ("#ffd23f", "#ffb627", "#ffe27a", "#ff9f1c")[i % 4])
    painter.drawPath(path)
    painter.setPen(QPen(QColor(255, 255, 255, 130), 0.8))
    painter.drawLine(QPointF(0, -s * 0.6), QPointF(0, s * 0.6))


def draw_snow(painter, s, i, t):
    glow(painter, 0, 0, s * 1.8, "#bfe4ff", 80)
    painter.setPen(QPen(QColor("#f4fbff"), max(1.0, s * 0.16), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for _ in range(6):
        painter.drawLine(QPointF(0, 0), QPointF(0, -s))
        painter.drawLine(QPointF(0, -s * 0.55), QPointF(s * 0.3, -s * 0.85))
        painter.drawLine(QPointF(0, -s * 0.55), QPointF(-s * 0.3, -s * 0.85))
        painter.rotate(60)


def draw_bat(painter, s, i, t):
    flap = 0.45 * sin(t * 14 + i * 2)
    path = QPainterPath(QPointF(0, -s * 0.35))
    for side in (1, -1):
        path.moveTo(0, -s * 0.3)
        path.quadTo(side * s * 0.9, -s * (0.9 + flap), side * s * 1.9, -s * flap)
        path.quadTo(side * s * 1.4, 0, side * s * 1.2, s * 0.35)
        path.quadTo(side * s * 0.8, 0, side * s * 0.55, s * 0.45)
        path.quadTo(side * s * 0.35, s * 0.1, 0, s * 0.5)
    painter.setPen(QPen(QColor("#ff8a2a"), 1))
    painter.setBrush(QColor("#4a2a78"))
    painter.drawPath(path)
    painter.drawEllipse(QPointF(0, 0), s * 0.38, s * 0.45)
    fill(painter, "#ffb14d")
    for side in (1, -1):
        painter.drawEllipse(QPointF(side * s * 0.15, -s * 0.08), s * 0.09, s * 0.09)


def draw_krathong(painter, s, i, t):
    glow(painter, 0, -s * 0.9, s * 2.2, "#ffbf47", 150)
    for petal in range(7):  # Banana-leaf points around the float
        x = -s * 1.2 + petal * s * 0.4
        leaf = QPainterPath(QPointF(x - s * 0.28, 0))
        leaf.lineTo(x, -s * (0.55 + 0.15 * (petal % 2 == 0)))
        leaf.lineTo(x + s * 0.28, 0)
        fill(painter, "#2f9e5b" if petal % 2 == 0 else "#43b96f")
        painter.drawPath(leaf)
    fill(painter, "#1f7a44")
    painter.drawChord(QRectF(-s * 1.45, -s * 0.55, s * 2.9, s * 1.1), 180 * 16, 180 * 16)
    for petal, x in enumerate((-0.7, -0.25, 0.25, 0.7)):
        fill(painter, "#ff8fb1" if petal % 2 == 0 else "#ffd54a")
        painter.drawEllipse(QPointF(x * s, -s * 0.12), s * 0.22, s * 0.17)
    fill(painter, "#fff1c9")
    painter.drawRect(QRectF(-s * 0.07, -s * 1.05, s * 0.14, s * 0.85))
    flame = QPainterPath(QPointF(0, -s * 1.6 - s * 0.08 * sin(t * 17 + i)))
    flame.quadTo(s * 0.28, -s * 1.15, 0, -s * 1.05)
    flame.quadTo(-s * 0.28, -s * 1.15, flame.elementAt(0).x, flame.elementAt(0).y)
    fill(painter, "#ffb327")
    painter.drawPath(flame)


def draw_confetti(painter, s, i, t):
    fill(painter, ("#ff6e7c", "#ffd54a", "#62e6ff", "#a68bfa", "#7ce38b", "#ff9f1c")[i % 6])
    painter.scale(1.0, 0.25 + 0.75 * abs(cos(t * 5 + i)))  # Turning over as it falls
    painter.drawRoundedRect(QRectF(-s * 0.55, -s, s * 1.1, s * 2), 1.5, 1.5)


def draw_spark(painter, s, i, t):
    color = ("#ffd54a", "#62e6ff", "#ff6ec7", "#7ce38b", "#ff8a4c")[i % 5]
    glow(painter, 0, 0, s * 2.2, color, 130)
    fill(painter, "#ffffff")
    painter.drawEllipse(QPointF(0, 0), s * 0.4, s * 0.4)


THINGS = {
    "hearts": draw_heart,
    "balloons": draw_balloon,
    "lanterns": draw_lantern,
    "water": draw_drop,
    "jasmine": draw_jasmine,
    "petals": draw_petal,
    "snow": draw_snow,
    "bats": draw_bat,
    "krathong": draw_krathong,
    "confetti": draw_confetti,
    "fireworks": draw_spark,
}

# How each kind moves: (how many, size from, size to, way)
MOTION = {
    "hearts": (26, 5, 11, "rise"),
    "balloons": (13, 11, 17, "rise"),
    "lanterns": (10, 9, 15, "rise"),
    "water": (46, 3, 7, "fall"),
    "jasmine": (30, 6, 11, "drift"),
    "petals": (44, 5, 10, "drift"),
    "snow": (48, 4, 10, "drift"),
    "confetti": (80, 3, 6, "drift"),
    "bats": (11, 7, 13, "fly"),
    "krathong": (5, 14, 20, "float"),
    "fireworks": (6, 2, 3, "burst"),
}


def put(painter, x, y, s, i, t, kind, turn=0.0, alpha=1.0):
    if alpha <= 0:
        return
    painter.save()
    painter.translate(x, y)
    painter.rotate(turn)
    painter.setOpacity(painter.opacity() * min(1.0, alpha))
    THINGS[kind](painter, s, i, t)
    painter.restore()


def paint(painter: QPainter, width: float, height: float, t: float, kind: str) -> None:
    """The effect `kind` at `t` seconds, filling width x height; the Island is at the top middle."""
    count, small, big, way = MOTION[kind]
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setOpacity(min(1.0, t / 0.35) * max(0.0, min(1.0, (SECONDS - t) / 0.9)))
    for i in range(count):
        luck = Random(f"{kind}-{i}")  # The same every time
        s = luck.uniform(small, big)
        x0, delay, speed, phase = luck.random(), luck.random(), luck.uniform(0.75, 1.25), luck.uniform(0, 2 * pi)
        x = width * (0.05 + 0.9 * x0)
        if way == "rise":
            age = t - delay * 1.6
            y = height + 3 * s - age * speed * height / 2.7
            put(painter, x + 14 * sin(t * 2 + phase), y, s, i, t, kind, 8 * sin(t * 2.4 + phase), age * 4)
        elif way == "fall":
            age = t - delay * 2.6
            y = -2 * s + age * speed * height * (0.35 + 0.45 * max(0.0, age))
            put(painter, x, y, s, i, t, kind, 0, age * 6)
            splash = age - 1.05 / speed
            if 0 < splash < 0.35:  # A ring where it lands
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(QColor(139, 228, 255, round(200 * (1 - splash / 0.35))), 1.2))
                painter.drawEllipse(QPointF(x, height - 10), 4 + 44 * splash, 1 + 12 * splash)
        elif way == "drift":
            age = t - delay * 2.2
            y = -2 * s + age * speed * height / 3.4
            turn = (age * 90 + phase * 57) * (1 if i % 2 else -1)
            put(painter, x + 22 * sin(t * 1.7 + phase), y, s, i, t, kind, turn, age * 5)
        elif way == "fly":
            age = t - delay * 1.8
            ahead = -4 * s + age * speed * width / 2.6
            y = height * (0.12 + 0.62 * luck.random()) + 22 * sin(t * 4 + phase)
            put(painter, ahead if i % 2 else width - ahead, y, s, i, t, kind, 0, age * 5)
        elif way == "float":
            x = width * (i + 0.5) / count + (t - 2) * 16
            y = height - 40 - 22 * (i % 2) + 4 * sin(t * 2.2 + phase)
            painter.setPen(QPen(QColor(120, 190, 255, 90), 1.2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(QRectF(x - 2.1 * s, y - 4, 4.2 * s, 14), 200 * 16, 140 * 16)
            put(painter, x, y, s, i, t, kind, 3 * sin(t * 2 + phase), (t - delay * 0.8) * 2)
        else:  # burst
            age = t - i * 0.52
            if age < 0:
                continue
            cx = width * (0.14 + 0.72 * ((i * 0.381 + 0.1) % 1))
            cy = height * (0.22 + 0.36 * luck.random())
            fade = 1 - age / 1.6
            reach = 82 * (1 - (1 - min(1.0, age / 1.1)) ** 3)
            for ray in range(20):
                angle = ray * pi / 10 + phase
                far = reach * (1.0 if ray % 2 else 0.68)
                px, py = cx + cos(angle) * far, cy + sin(angle) * far + 30 * age * age
                tail = QColor(("#ffd54a", "#62e6ff", "#ff6ec7", "#7ce38b", "#ff8a4c")[i % 5])
                tail.setAlphaF(max(0.0, min(1.0, fade)))
                painter.setPen(QPen(tail, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                painter.drawLine(QPointF(cx + cos(angle) * far * 0.62, cy + sin(angle) * far * 0.62 + 30 * age * age),
                                 QPointF(px, py))
                put(painter, px, py, s, i, t, kind, 0, fade)
    painter.restore()


class Layer(QWidget):
    """A see-through window that only shows the effect: the mouse goes through it to what is underneath."""

    def __init__(self):
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(WIDTH, HEIGHT)
        self.kind = None
        self.clock = QElapsedTimer()
        self.timer = QTimer(self, interval=28)
        self.timer.timeout.connect(self.advance)

    def play(self, kind: str, island: QWidget) -> None:
        self.kind = kind
        middle = island.geometry().center().x()
        self.move(middle - WIDTH // 2, island.geometry().top())
        self.clock.start()
        self.timer.start()
        self.show()
        island.raise_()  # The effect comes out from behind the Island

    def advance(self) -> None:
        if self.clock.elapsed() / 1000 >= SECONDS:
            self.stop()
        self.update()

    def stop(self) -> None:
        self.timer.stop()
        self.hide()

    def paintEvent(self, event):
        if self.kind and self.timer.isActive():
            paint(QPainter(self), self.width(), self.height(), self.clock.elapsed() / 1000, self.kind)


class Badge(QWidget):
    """The day's small mark at the corner of the eye. The eye artwork itself is not touched."""

    def __init__(self, island):
        super().__init__(island)
        self.kind = ""
        self.setFixedSize(18, 18)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hide()

    def show_kind(self, kind: str) -> None:
        self.kind = kind
        self.setVisible(bool(kind))
        self.raise_()
        self.update()

    def paintEvent(self, event):
        if not self.kind:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(9, 9)
        size = {"balloons": 5.0, "lanterns": 5.5, "bats": 4.2, "krathong": 5.0, "water": 4.6, "fireworks": 3.2}
        if self.kind == "krathong":
            painter.translate(0, 4)
        THINGS[self.kind](painter, size.get(self.kind, 6.5), 1, 0.3)


class Celebrations(QObject):
    """Decides when to celebrate: the greeting and the effect once a day, the badge all that day."""

    def __init__(self, window):
        super().__init__(window)
        self.window, self.layer = window, None
        self.badge = window.island.badge = Badge(window.island)
        self.timer = QTimer(self, interval=60_000)  # Midnight, or the Island coming back after a full screen
        self.timer.timeout.connect(self.check)

    def start(self) -> None:
        self.timer.start()
        QTimer.singleShot(6000, self, self.check)  # After the opening

    def today(self, when: date) -> list[holidays.Day]:
        store = self.window.store
        first = store.preference("first_use")
        if not first:
            try:  # When the chats file was made is the best record of the first day
                born = os.path.getctime(store.folder / "fairy.sqlite3")
                first = datetime.fromtimestamp(born).date().isoformat()
            except (OSError, ValueError):
                first = when.isoformat()
            store.set_preference("first_use", first)
        return holidays.days_on(
            when, store.preference("birthday"), store.preference("own_days"), first
        )

    def check(self, when: date | None = None) -> None:
        when = when or date.today()
        store = self.window.store
        days = self.today(when) if store.preference("holidays_on", "1") == "1" else []
        effect = next((day.effect for day in days if day.effect), "")
        self.badge.show_kind(effect)
        if days and store.preference("holiday_shown") != when.isoformat() and self.window.island.isVisible():
            store.set_preference("holiday_shown", when.isoformat())
            self.celebrate(days)

    def celebrate(self, days: list[holidays.Day]) -> None:
        island = self.window.island
        english = self.window.t.language == "en"
        island.say_notice(" · ".join(day.en if english else day.th for day in days), 6000)
        effect = next((day.effect for day in days if day.effect), "")
        if effect and self.window.motion_enabled and island.isVisible():
            if self.layer is None:
                self.layer = Layer()
            self.layer.play(effect, island)

    def close(self) -> None:
        self.timer.stop()
        if self.layer is not None:
            self.layer.stop()
            self.layer.deleteLater()
            self.layer = None
