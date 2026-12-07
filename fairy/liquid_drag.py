"""Dragging a window by hand so it moves like a drop of water.

A real window cannot be bent, so while it is dragged a picture of it (the "ghost") is shown in its place and the
real window waits, unseen, under the pointer. The ghost follows on a soft spring: it trails the pointer, stretches
along the way it is moving, thins across it, and settles with a small wobble when let go; then the real window
is shown again. (The Dynamic Island and the music box have their own, with the same feel.)

Dragging with the system's own move gives Windows' edge snapping; this does not, so it is only used on a normal
(not maximized) window and can be switched off in Settings ("liquid_window").
"""

import math
from time import monotonic

from PySide6.QtCore import QObject, QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QPainter, QTransform
from PySide6.QtWidgets import QApplication, QWidget

STIFF = 420.0
DAMP = 38.0  # Close to critical damping: quick to catch the pointer, with a hint of overshoot
FOLLOW = 60.0  # How fast the aim point chases the pointer (per second): hides the steps of the mouse reports
SHAPE = 12.0  # How fast the stretch follows the motion (per second)
MARGIN = 90  # Room around the picture for it to stretch into
STRETCH = 1 / 7000.0  # Extra length per pixel/second of speed...
MOST = 0.08  # ...up to this much


class Ghost(QWidget):
    """A see-through, click-through picture of the window that can be stretched."""

    def __init__(self):
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.picture = None
        self.velocity = (0.0, 0.0)
        self.fraction = (
            0.0,
            0.0,
        )  # The part of a pixel the picture is shifted by, so it moves in steps smaller than a pixel
        self.shown = (
            0.0  # The stretch on screen, eased toward the one the speed asks for so it never jumps
        )

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt name)
        if self.picture is None:
            return
        speed = math.hypot(*self.velocity)
        self.shown += (min(MOST, speed * STRETCH) - self.shown) * 0.25
        stretch = self.shown
        angle = math.degrees(math.atan2(self.velocity[1], self.velocity[0])) if speed > 1 else 0.0
        centre = QPointF(self.width() / 2, self.height() / 2)
        move = (
            QTransform()
            .translate(centre.x(), centre.y())
            .rotate(angle)
            .scale(1 + stretch, 1 - stretch * 0.6)
            .rotate(-angle)
            .translate(-centre.x(), -centre.y())
        )
        painter = QPainter(self)
        painter.setRenderHint(
            QPainter.RenderHint.SmoothPixmapTransform, stretch > 0.004
        )  # Plain copy when not stretched: cheaper
        painter.setTransform(move)
        painter.translate(*self.fraction)
        painter.drawPixmap(MARGIN, MARGIN, self.picture)


class LiquidMover(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.ghost = None
        self.grab = QPoint()  # Where in the window the pointer holds it
        self.active = False
        self.target = (0.0, 0.0)
        self.pos = (0.0, 0.0)
        self.vel = (0.0, 0.0)
        self.aim = (
            0.0,
            0.0,
        )  # The pointer, smoothed: the spring chases this, so a sudden turn is a curve, not a corner
        self.shape_vel = (0.0, 0.0)  # The motion the stretch is drawn from, smoothed the same way
        self.timer = QTimer(
            self, interval=8
        )  # About 120 a second: the move is as smooth as the screen can show
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.last = 0.0
        self.picture = None

    def begin(self, pointer: QPoint) -> None:
        self.grab = pointer - self.window.frameGeometry().topLeft()
        self.pos = (float(self.window.x()), float(self.window.y()))
        self.target = self.aim = self.pos
        self.vel = self.shape_vel = (0.0, 0.0)
        self.active = True
        self.covered = False
        self.picture = self.window.grab()  # Taken now, so the first move does not stall on it

    def cover(self) -> None:
        """Swap the window for its picture (only once it really starts to move)."""
        self.covered = True
        if self.ghost is None:
            self.ghost = Ghost()
        self.ghost.picture, self.ghost.shown = self.picture, 0.0
        self.ghost.resize(self.window.width() + 2 * MARGIN, self.window.height() + 2 * MARGIN)
        self.place(self.pos)
        self.ghost.show()
        self.ghost.repaint()  # Painted before the window goes, so nothing flashes
        self.window.setWindowOpacity(0.0)

    def place(self, pos) -> None:
        whole = (math.floor(pos[0]), math.floor(pos[1]))
        self.ghost.fraction = (pos[0] - whole[0], pos[1] - whole[1])
        self.ghost.move(whole[0] - MARGIN, whole[1] - MARGIN)

    def uncover(self) -> None:
        self.covered = False
        self.window.setWindowOpacity(
            1.0
        )  # Both are on screen for a moment, identical, so nothing flashes
        if self.ghost is not None:
            self.ghost.hide()

    def drag(self, pointer: QPoint) -> None:
        if not self.active:
            return
        goal = pointer - self.grab
        screen = QApplication.screenAt(pointer) or QApplication.primaryScreen()
        top = screen.availableGeometry().top()
        self.target = (
            float(goal.x()),
            float(max(top, goal.y())),
        )  # The title bar always stays reachable
        if not self.covered and math.dist(self.target, self.pos) > 3:
            self.cover()
        if self.covered:
            self.window.move(
                round(self.target[0]), round(self.target[1])
            )  # Unseen, under the pointer
        if not self.timer.isActive():
            self.last = monotonic()
            self.timer.start()

    def tick(self) -> None:
        """Advance by the time really passed, in steps of at most 8 ms so a slow frame cannot make the spring jump."""
        now = monotonic()
        left, self.last = min(0.05, now - self.last), now
        while left > 1e-4 and self.timer.isActive():
            self.step(min(left, 0.008))
            left -= 0.008

    def end(self) -> None:
        self.active = False  # The ghost carries on until it has settled

    def step(self, dt: float) -> None:
        (tx, ty), (px, py), (vx, vy) = self.target, self.pos, self.vel
        ease = 1 - math.exp(-FOLLOW * dt)
        ax, ay = self.aim
        ax, ay = ax + (tx - ax) * ease, ay + (ty - ay) * ease
        self.aim = (ax, ay)
        vx += (STIFF * (ax - px) - DAMP * vx) * dt
        vy += (STIFF * (ay - py) - DAMP * vy) * dt
        px, py = px + vx * dt, py + vy * dt
        self.vel = (vx, vy)
        calm = abs(tx - px) < 0.4 and abs(ty - py) < 0.4 and abs(vx) + abs(vy) < 8
        if not self.active and calm:
            px, py = tx, ty
            self.vel = self.shape_vel = (0.0, 0.0)
            self.timer.stop()
            self.pos = (px, py)
            self.window.move(round(px), round(py))
            self.uncover()
            return
        self.pos = (px, py)
        ease = 1 - math.exp(-SHAPE * dt)
        sx, sy = self.shape_vel
        self.shape_vel = (sx + (vx - sx) * ease, sy + (vy - sy) * ease)
        if self.covered and self.ghost is not None:
            self.ghost.velocity = self.shape_vel
            self.place(self.pos)
            self.ghost.update()
        elif not self.covered:
            self.window.move(round(px), round(py))
