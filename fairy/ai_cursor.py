"""Fairy's own pointer: a glowing arrow with her eye flying behind it, and a motion for everything she does.

Windows has one system cursor, so the real pointer still jumps to each target while Fairy works. Its white arrow lands
exactly on the white heart of this one. The overlay ignores the mouse and keyboard and is left out of screen captures,
so what moves here is never taken for a change of the page Fairy works on.
"""

import ctypes
import math
import time

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication, QWidget

from .displays import list_displays
from .island_view import EDGE, INK, letters, shell
from .mascot import eye_image
from .spring import Spring

SIZE = 260
SPAN = 540  # Wider than high: words may stand beside the eye
TIP = QPointF(SPAN / 2, SIZE / 2)  # The cursor's tip inside the overlay window
WORDS = 118  # The longest words beside the eye
ACCENT, VIOLET = QColor(INK.accent), QColor(INK.violet)
RIPPLE_SECONDS = 0.62
DUST_SECONDS = 0.7
LEAST_SHOWN = 0.75  # Seconds an action's sign stays at least, so a quick one is seen
HIDE_AFTER = 1.6
FRAME, RESTING = 16, 66  # ms: about 60 fps while something moves, 15 while Fairy only thinks between two steps
# How a press looks: its rings as (colour, seconds later, width)
RINGS = {
    "click": ((ACCENT, 0.0, 3.4), (VIOLET, 0.1, 2.2)),
    "right": ((VIOLET, 0.0, 3.4), (VIOLET, 0.1, 2.2)),
    "double": ((ACCENT, 0.0, 3.4), (ACCENT, 0.17, 3.4), (VIOLET, 0.25, 2.2)),
    "release": ((ACCENT, 0.0, 2.6),),
}
HELD = ("type", "key", "press")  # Shown until "rest" or "release" says that it is over
WAYS = {"scroll_up": -90, "scroll_down": 90, "scroll_left": 180, "scroll_right": 0}
ARROW = ((0, 0), (0, 16.6), (4.2, 12.7), (7.1, 19.6), (9.8, 18.4), (7, 11.7), (12.4, 11.4))


def physical_to_logical(x, y, screens=None, displays=None):
    """Convert a Freefall screen point (physical pixels) into Qt's logical coordinates.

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


def unseen(window) -> bool:
    """Leave the window out of every screen capture (WDA_EXCLUDEFROMCAPTURE). False where Windows cannot."""
    try:
        return bool(ctypes.windll.user32.SetWindowDisplayAffinity(ctypes.c_void_p(int(window.winId())), 0x11))
    except (OSError, AttributeError):
        return False


def tone(color, alpha):
    result = QColor(color)
    result.setAlphaF(max(0.0, min(1.0, alpha)))
    return result


def polygon(points):
    path = QPainterPath(QPointF(*points[0]))
    for point in points[1:]:
        path.lineTo(*point)
    path.closeSubpath()
    return path


class AICursor(QWidget):
    def __init__(self, *, motion=True):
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
        self.resize(SPAN, SIZE)
        self.motion = motion
        self.unseen = unseen(self)
        self.x = Spring(stiffness=520, damping=34)
        self.y = Spring(stiffness=520, damping=34)
        self.eye_x = Spring(stiffness=170, damping=17)  # The eye flies after the arrow and swings a little
        self.eye_y = Spring(stiffness=170, damping=17)
        self.squish = Spring(stiffness=700, damping=22, value=1.0, target=1.0)
        self.grow = Spring(stiffness=420, damping=24)  # 0 away, 1 here
        self.wide = Spring(stiffness=380, damping=27)  # 1 while the capsule shows an action
        self.long = Spring(stiffness=380, damping=27, tolerance=0.05)  # How wide the words beside the eye are
        self.drop = Spring(stiffness=380, damping=27, value=36.0, target=36.0)  # The capsule, under the tip
        self.springs = (
            self.x, self.y, self.eye_x, self.eye_y, self.squish, self.grow, self.wide, self.long, self.drop
        )
        self.words, self.count = "", ""
        self.edge = math.inf  # The right edge of the screen it is on
        self.eye = None
        self.trail = []  # recent positions, for the ribbon of light
        self.dust = []  # (x, y, started, number)
        self.dropped = 0
        self.ripples = []  # (kind, x, y, started)
        self.waiting = []  # (kind, x, y, asked): presses drawn once the arrow has arrived
        self.act, self.act_at, self.act_until = "", 0.0, 0.0
        self.pressed_at = None  # Where a drag began
        self.placed = self.leaving = False
        self.now = time.perf_counter()
        self.timer = QTimer(self)
        self.timer.setInterval(FRAME)
        self.timer.timeout.connect(self.tick)
        self.idle = QTimer(self)
        self.idle.setSingleShot(True)
        self.idle.timeout.connect(self.leave)

    # --- events from the agent -------------------------------------------------------------

    def handle(self, kind, x, y):
        """One thing Fairy does. x and y are physical pixels; 0, 0 means where the pointer is already."""
        if kind == "hide":
            self.finish_act()
            self.idle.start(int(HIDE_AFTER * 1000))
            return
        if kind == "rest":
            self.finish_act()
            return
        if kind in WAYS and not self.unseen:
            return  # Captures would see it move, and the check whether the page scrolled compares two of them
        self.idle.stop()
        self.leaving = False
        now = time.perf_counter()
        if x or y:
            place = physical_to_logical(x, y)
        elif self.placed:
            place = self.x.target, self.y.target
        else:
            place = QCursor.pos().toTuple()
        self.glide(*place)
        self.grow.target = 1.0
        if kind == "uia_click":  # Pressed without the mouse; it looks the same
            kind = "click"
        if kind in RINGS:
            self.waiting.append((kind, *place, now))
        if kind == "release":
            self.finish_act()
        elif kind != "glide":
            if kind != self.act:
                self.act, self.act_at = kind, now
            self.act_until = math.inf if kind in HELD else now + LEAST_SHOWN
        if kind == "press":
            self.pressed_at = place
            self.squish.target = 0.8
        self.start()

    def say(self, text, step=0, total=0):
        """A few words beside the eye on what Fairy does now, and the number of the step; "" takes them away."""
        text = " ".join(text.split())
        if not self.unseen:
            text = ""  # A capture would show them to the model as a part of the page
        if text:
            self.words = QFontMetricsF(letters(13)).elidedText(text, Qt.TextElideMode.ElideRight, WORDS)
            self.count = f"{step}/{total}" if step and total else ""
            self.long.target = QFontMetricsF(letters(13)).horizontalAdvance(self.words) + 14
            if self.count:
                self.long.target += QFontMetricsF(letters(12)).horizontalAdvance(self.count) + 7
        else:
            self.long.target = 0.0
        if self.isVisible():
            self.start()

    def finish_act(self):
        """The action is over: its sign goes, but not before it could be seen."""
        self.act_until = min(self.act_until, max(self.act_at + LEAST_SHOWN, time.perf_counter()))
        if self.pressed_at:
            self.pressed_at = None
            self.squish.target = 1.0

    def glide(self, lx, ly):
        if not self.placed:
            # First appearance: grow where it will act instead of flying across the screen.
            for spring, value in ((self.x, lx), (self.y, ly), (self.eye_x, lx), (self.eye_y, ly)):
                spring.snap(value)
            self.placed = True
        self.x.target = self.eye_x.target = lx
        self.y.target = self.eye_y.target = ly
        screen = QApplication.screenAt(QPoint(round(lx), round(ly))) or QApplication.primaryScreen()
        self.edge = screen.geometry().right()
        self.drop.target = -38.0 if ly + 54 > screen.geometry().bottom() else 36.0  # Above, at the taskbar

    def start(self):
        if not self.isVisible():
            self.move_to_cursor()
            self.show()
            native_flags(self)
        if not self.timer.isActive():
            self.now = time.perf_counter()
        self.timer.start(FRAME)

    def leave(self):
        """Shrink away, or go at once without motion."""
        if not self.motion or not self.isVisible():
            self.hide_now()
            return
        self.leaving = True
        self.grow.target = 0.0
        self.start()

    def hide_now(self):
        self.timer.stop()
        self.hide()
        self.placed = self.leaving = False
        self.trail.clear()
        self.dust.clear()
        self.ripples.clear()
        self.waiting.clear()
        self.act, self.act_until, self.pressed_at = "", 0.0, None
        self.squish.snap(1.0)
        self.grow.snap(0.0)
        self.wide.snap(0.0)

    # --- animation -------------------------------------------------------------------------

    def move_to_cursor(self):
        self.move(round(self.x.value - TIP.x()), round(self.y.value - TIP.y()))

    def tick(self, now=None):
        now = time.perf_counter() if now is None else now
        seconds = min(0.05, now - self.now)
        self.now = now
        if self.act and now >= self.act_until:
            self.act = ""
        self.wide.target = 1.0 if self.act else 0.0
        for spring in self.springs:
            spring.advance(seconds) if self.motion else spring.snap(spring.target)
        near = math.hypot(self.x.value - self.x.target, self.y.value - self.y.target) < 5
        for press in self.waiting[:]:
            if near or now - press[3] > 0.35:
                self.waiting.remove(press)
                self.ripples.append((*press[:3], now))
                if self.motion and not self.pressed_at:
                    self.squish.velocity = -9.0  # A quick dip, and the spring brings it back
        self.ripples = [r for r in self.ripples if now - r[3] < RIPPLE_SECONDS]
        if self.motion:
            self.leave_light(now)
        if self.leaving and self.grow.value < 0.03:
            self.hide_now()
            return
        self.move_to_cursor()
        self.update()
        busy = (
            self.act
            or self.waiting
            or self.ripples
            or self.dust
            or len(set(self.trail)) > 1
            or not all(s.settled for s in self.springs)
        )
        if busy:
            self.timer.setInterval(FRAME)
        elif self.motion and self.unseen:
            self.timer.setInterval(RESTING)  # A slow light around the eye: Fairy is still at work
        else:
            self.timer.stop()  # Captures see it, so it must not move while Fairy waits for the page to be still

    def leave_light(self, now):
        """The ribbon behind the arrow and the grains of fairy dust that fall from it."""
        here = self.x.value, self.y.value
        if self.trail:
            last = self.trail[-1]
            for index in range(min(3, int(math.dist(here, last) / 14))):  # More grains the faster it flies
                self.dropped += 1
                k = (index + 1) / 3
                self.dust.append((last[0] + (here[0] - last[0]) * k, last[1] + (here[1] - last[1]) * k, now, self.dropped))
        self.trail.append(here)
        del self.trail[:-13]
        self.dust = [d for d in self.dust if now - d[2] < DUST_SECONDS]

    # --- drawing ---------------------------------------------------------------------------

    def local(self, x, y):
        return QPointF(x - self.x.value + TIP.x(), y - self.y.value + TIP.y())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setPen(Qt.PenStyle.NoPen)
        self.draw_light(painter)
        if self.pressed_at:
            self.draw_hold(painter)
        for kind, x, y, started in self.ripples:
            self.draw_press(painter, kind, self.local(x, y), self.now - started)
        grown = max(0.0, self.grow.value) if self.motion else 1.0
        if self.act in WAYS:
            self.draw_scroll(painter, WAYS[self.act], grown)
        self.draw_eye(painter, grown)
        painter.save()
        painter.translate(TIP)
        size = grown * self.squish.value
        painter.scale(size, size)
        if self.motion:
            painter.rotate(max(-13.0, min(13.0, self.x.velocity / 110)))  # It leans into the way it flies
        self.draw_arrow(painter)
        painter.restore()

    def draw_light(self, painter):
        points = [self.local(*p) for index, p in enumerate(self.trail) if p != self.trail[index - 1]]
        left, right = [], []
        for index in range(1, len(points)):
            step = points[index] - points[index - 1]
            half = 5.5 * index / len(points) / (math.hypot(step.x(), step.y()) or 1)
            side = QPointF(-step.y() * half, step.x() * half)
            left.append((points[index] + side).toTuple())
            right.append((points[index] - side).toTuple())
        if left:
            light = QRadialGradient(TIP, SIZE / 2 - 6)  # Gone before the edge of this small window
            light.setColorAt(0.0, tone(ACCENT, 0.7))
            light.setColorAt(0.5, tone(VIOLET, 0.34))
            light.setColorAt(1.0, tone(VIOLET, 0.0))
            painter.setBrush(light)
            painter.drawPath(polygon([points[0].toTuple(), *left, *reversed(right)]))
        for x, y, born, number in self.dust:
            age = (self.now - born) / DUST_SECONDS
            side = 7 * math.sin(number * 2.4)
            grain = self.local(x + side * (1 + age), y + 12 + side / 2 + 22 * age * age)
            self.draw_star(painter, grain, (4.6 if number % 3 else 6.4) * (1 - age), VIOLET if number % 2 else ACCENT, 1 - age)

    @staticmethod
    def draw_star(painter, centre, radius, color, alpha):
        if radius <= 0:
            return
        points = []
        for index in range(8):
            reach = radius if index % 2 == 0 else radius * 0.3
            points.append((centre.x() + reach * math.sin(index * math.pi / 4), centre.y() - reach * math.cos(index * math.pi / 4)))
        painter.setBrush(tone(color, alpha))
        painter.drawPath(polygon(points))

    def draw_press(self, painter, kind, centre, age):
        if not self.motion:  # One quiet ring that stays for the same time
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(tone(RINGS[kind][0][0], 0.9), 3))
            painter.drawEllipse(centre, 24, 24)
            if kind == "double":
                painter.drawEllipse(centre, 31, 31)
            painter.setPen(Qt.PenStyle.NoPen)
            return
        progress = min(1.0, age / RIPPLE_SECONDS)
        flash = QRadialGradient(centre, 30)
        flash.setColorAt(0.0, tone(RINGS[kind][0][0], 0.55 * (1 - progress) ** 2))
        flash.setColorAt(1.0, tone(RINGS[kind][0][0], 0.0))
        painter.setBrush(flash)
        painter.drawEllipse(centre, 30, 30)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for color, later, width in RINGS[kind]:
            step = (age - later) / (RIPPLE_SECONDS - later)
            if not 0 < step < 1:
                continue
            out = 1 - (1 - step) ** 3
            radius = 7 + (24 if kind == "release" else 40) * out
            painter.setPen(QPen(tone("#0A1020", 0.22 * (1 - step)), width + 3))  # Keeps it visible on a white page
            painter.drawEllipse(centre, radius, radius)
            painter.setPen(QPen(tone(color, 0.95 * (1 - step)), width * (1 - 0.4 * step)))
            painter.drawEllipse(centre, radius, radius)
        painter.setPen(Qt.PenStyle.NoPen)
        if kind != "release":
            out = 1 - (1 - progress) ** 3
            for number in range(7):
                angle = number * math.tau / 7 + 0.35
                far = 12 + 36 * out
                place = QPointF(centre.x() + math.cos(angle) * far, centre.y() + math.sin(angle) * far)
                self.draw_star(painter, place, 6 * (1 - progress), VIOLET if number % 2 else ACCENT, 1 - progress)

    def draw_hold(self, painter):
        """While something is dragged: a line of light from where it was taken, and a ring that holds it."""
        begin = self.local(*self.pressed_at)
        line = QRadialGradient(TIP, SIZE / 2 - 6)  # It fades before the edge of this small window
        line.setColorAt(0.0, tone(ACCENT, 0.9))
        line.setColorAt(1.0, tone(VIOLET, 0.0))
        pen = QPen(QBrush(line), 3.2, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap)
        pen.setDashOffset(self.now * 14 % 6 if self.motion else 0)
        painter.setPen(pen)
        painter.drawLine(begin, TIP)
        painter.setBrush(tone(ACCENT, 0.12))
        beat = 1.6 * math.sin(self.now * 7) if self.motion else 0
        painter.setPen(QPen(tone(ACCENT, 0.9), 2.4))
        painter.drawEllipse(TIP, 19 + beat, 19 + beat)
        painter.setPen(Qt.PenStyle.NoPen)

    def draw_scroll(self, painter, degrees, grown):
        """A small black track beside the arrow with three marks running the way the page is turned."""
        painter.save()
        painter.setOpacity(max(0.0, min(1.0, self.wide.value)))
        painter.translate(TIP + (QPointF(-34, 10) if degrees in (90, -90) else QPointF(8, -34)))
        painter.scale(grown, grown)
        painter.rotate(degrees)
        painter.setBrush(tone(INK.shell, 0.86))
        painter.setPen(QPen(EDGE, 1))
        painter.drawRoundedRect(QRectF(-31, -13, 62, 26), 13, 13)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        flow = (self.now - self.act_at) * 1.9 % 1 if self.motion else 0.5
        for index in range(3):
            along = (index + flow) / 3
            light = min(1.0, 1.7 * math.sin(math.pi * along))
            x = -23 + 46 * along
            pen = QPen(tone(ACCENT if index % 2 == 0 else VIOLET, light), 3.2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.drawPolyline([QPointF(x - 3, -5.5), QPointF(x + 2.6, 0), QPointF(x - 3, 5.5)])
        painter.restore()
        painter.setPen(Qt.PenStyle.NoPen)

    def draw_arrow(self, painter):
        glow = QRadialGradient(QPointF(5, 9), 34)
        glow.setColorAt(0.0, tone(ACCENT, 0.42))
        glow.setColorAt(0.55, tone(VIOLET, 0.14))
        glow.setColorAt(1.0, tone(VIOLET, 0.0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(QPointF(5, 9), 34, 34)
        arrow = polygon(ARROW)
        light = QLinearGradient(-3, -3, 12, 22)
        light.setColorAt(0.0, ACCENT)
        light.setColorAt(1.0, VIOLET)
        for brush, width in ((QBrush(tone("#0A1020", 0.5)), 12.5), (QBrush(light), 10.0)):
            pen = QPen(brush, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            painter.strokePath(arrow, pen)
        heart = QPen(QColor("#FFFFFF"), 1.6)
        heart.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(heart)
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawPath(arrow)
        painter.setPen(Qt.PenStyle.NoPen)

    def draw_eye(self, painter, grown):
        """A small Island with Fairy's own eye, flying behind the arrow. It opens for the sign of what she does."""
        lag = QPointF(self.eye_x.value - self.x.value, self.eye_y.value - self.y.value)
        far = math.hypot(lag.x(), lag.y())
        if far > 46:
            lag *= 46 / far
        wide = max(0.0, self.wide.value)
        painter.save()
        sign = 27 * wide
        body = QRectF(-14, -14, 28 + sign + max(0.0, self.long.value), 28)
        inside = min(0.0, self.edge - 6 - (self.x.value + 33 + body.right()))  # Never past the edge of the screen
        painter.translate(TIP + QPointF(33 + inside, self.drop.value) + lag)
        painter.scale(grown, grown)
        shell(painter, body)
        if self.eye is None or self.eye.devicePixelRatio() != self.devicePixelRatioF():
            ratio = self.devicePixelRatioF()
            self.eye = eye_image().scaledToHeight(round(23 * ratio), Qt.TransformationMode.SmoothTransformation)
            self.eye.setDevicePixelRatio(ratio)
        size = self.eye.deviceIndependentSize()
        painter.drawPixmap(QPointF(-size.width() / 2, -size.height() / 2), self.eye)
        if self.motion and not self.act:  # Fairy looks or thinks: a light runs around the eye
            pen = QPen(tone(ACCENT, 0.95), 2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawArc(QRectF(-13, -13, 26, 26), round(-self.now * 200 % 360 * 16), 80 * 16)
        if self.long.target and self.long.value > 0.6 * self.long.target:
            painter.setOpacity(min(1.0, (self.long.value / self.long.target - 0.6) / 0.35))
            painter.setFont(letters(13))
            painter.setPen(QColor(INK.text))
            place = QRectF(17 + sign, -14, body.right() - 17 - sign, 28)
            painter.drawText(place, Qt.AlignmentFlag.AlignVCenter, self.words)
            place.setRight(body.right() - 11)
            painter.setFont(letters(12, QFont.Weight.Normal))
            painter.setPen(QColor(INK.muted))
            painter.drawText(place, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, self.count)
        if self.act and wide > 0.3:
            painter.setOpacity(min(1.0, (wide - 0.3) / 0.5))
            painter.translate(25, 0)
            self.draw_sign(painter)
        painter.restore()

    def draw_sign(self, painter):
        """What Fairy does now, about 16 by 16 around the origin."""
        age = self.now - self.act_at if self.motion else 0.3
        line = QPen(QColor(INK.text), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(line)
        if self.act == "type":  # Letters that hop, then the text cursor
            painter.setPen(Qt.PenStyle.NoPen)
            for index in range(3):
                hop = max(0.0, math.sin(age * 9 - index * 0.9))
                painter.setBrush(tone(ACCENT if index != 1 else VIOLET, 0.55 + 0.45 * hop))
                painter.drawEllipse(QPointF(-7 + index * 5.6, 2 - 4 * hop), 2, 2)
            painter.setBrush(tone(INK.text, 1.0 if age % 0.9 < 0.55 else 0.2))
            painter.drawRoundedRect(QRectF(7.4, -6, 1.8, 12), 0.9, 0.9)
        elif self.act == "key":  # A keyboard with one key alight
            painter.drawRoundedRect(QRectF(-10, -7, 20, 14), 3.6, 3.6)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(INK.text))
            for x in (-6, -2, 2, 6):
                painter.drawEllipse(QPointF(x, -2.6), 1.1, 1.1)
            lit = 0.6 + 0.4 * math.cos(age * 9)
            painter.setBrush(tone(ACCENT, lit))
            painter.drawRoundedRect(QRectF(-5, 1.2, 10, 3), 1.5, 1.5)
        elif self.act == "press":  # A grip
            painter.setPen(Qt.PenStyle.NoPen)
            for index in range(6):
                painter.setBrush(ACCENT if (index + int(age * 6)) % 3 else VIOLET)
                painter.drawEllipse(QPointF(-3.4 + index % 2 * 6.8, -6 + index // 2 * 6), 2, 2)
        else:  # A mouse: the button that is pressed, or its wheel
            shell = QPainterPath()
            shell.addRoundedRect(QRectF(-6, -9, 12, 18), 6, 6)
            if self.act in WAYS:
                run = (age * 1.9 % 1 - 0.5) * 6 if self.motion else 0
                painter.setPen(QPen(ACCENT, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                along = QPointF(math.cos(math.radians(WAYS[self.act])), math.sin(math.radians(WAYS[self.act]))) * run
                painter.drawLine(QPointF(0, -4) + along, QPointF(0, -1) + along)
            else:
                blink = 1.0 if self.act != "double" or age % 0.24 < 0.14 or age > 0.48 else 0.15
                painter.save()
                painter.setClipPath(shell)
                painter.fillRect(QRectF(0 if self.act == "right" else -6, -9, 6, 8), tone(VIOLET if self.act == "right" else ACCENT, blink))
                painter.restore()
                painter.drawLine(QPointF(0, -9), QPointF(0, -1))
            painter.setPen(line)
            painter.drawPath(shell)
