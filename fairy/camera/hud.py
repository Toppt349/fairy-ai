"""The hand-control heads-up display follows the cursor across Windows monitors.

It only paints what the controller really knows (the live hand skeleton, the fingertip ring where the cursor goes, the
pinch closing, the click confirmation, the drag tether and a short gesture label) and only while hand control is on. It
repaints a small region around what moves, at 30 pictures a second at most, so it costs almost nothing; with reduced
motion the springs jump instead of swinging.
"""

import time
from math import exp, pi

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget

from ..spring import Spring
from .geometry import hand_size

CYAN = QColor(61, 224, 255)
DIM = QColor(143, 163, 184)
WARN = QColor(255, 196, 87)
BONES = (
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 4),
    (0, 5),
    (5, 6),
    (6, 7),
    (7, 8),
    (5, 9),
    (9, 10),
    (10, 11),
    (11, 12),
    (9, 13),
    (13, 14),
    (14, 15),
    (15, 16),
    (13, 17),
    (17, 18),
    (18, 19),
    (19, 20),
    (0, 17),
)
TIPS = (4, 8, 12, 16, 20)
FRAME = 1 / 60
SKELETON_SIZE = 85  # Pixels: the small hand drawn at the cursor


class HandHud(QWidget):
    def __init__(self, main, hands):
        super().__init__()
        self.main, self.hands = main, hands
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
        self.setObjectName("handHud")
        self.ring = Spring(260, 20)  # Radius of the fingertip ring, grows as the pinch closes
        self.pulse = Spring(120, 9)  # The expanding confirmation ring after a click
        self.fade = Spring(180, 26)  # The whole display fades in and out
        self.spin = 0.0
        self.prompt_was = False
        self.shown_view = None  # The hand's landmarks as drawn: they glide to the newest ones
        self.shown_cursor = None
        self.projected_cursor = None
        self.last_state = ""
        self.press_at = None  # Where a drag began, for the tether
        self.dirty = QRect()
        self.clock = time.monotonic()
        self.timer = QTimer(self, interval=int(FRAME * 1000))
        self.timer.timeout.connect(self.tick)
        hands.changed.connect(self.sync)
        self.sync()

    # -- showing and hiding -----------------------------------------------------------------------

    def motion(self) -> bool:
        return bool(getattr(self.main, "motion_enabled", True))

    def sync(self) -> None:
        if self.hands.enabled and self.hands.inspection is None and self.hands.hud_on():
            if not self.isVisible():
                self.sync_screen(self.hands.controller.cursor)
                self.clock = time.monotonic()
                self.fade.snap(0.0)
                self.show()
            self.fade.target = 1.0
            self.timer.start()
        else:
            self.fade.target = 0.0
            if not self.motion():
                self.fade.snap(0.0)
            if self.fade.value <= 0.01 or not self.timer.isActive():
                self.timer.stop()
                self.hide()
            else:
                self.timer.start()

    def tick(self) -> None:
        now = time.monotonic()
        seconds = min(0.1, now - self.clock)
        self.clock = now
        controller = self.hands.controller
        self.glide_view(seconds)
        self.sync_screen(self.shown_cursor or controller.cursor)
        state = controller.state
        if state != self.last_state:
            if state == "click":
                self.pulse.value, self.pulse.target = 0.0, 1.0
                self.pulse.velocity = 4.0
                if not self.motion():
                    self.pulse.snap(0.0)
            elif state == "drag":
                self.press_at = controller.cursor
            if state != "drag":
                self.press_at = None
            self.last_state = state
        # The ring is wide when open and tightens onto the fingertip as the pinch closes.
        self.ring.target = 34.0 - 16.0 * controller.pinch_amount
        if self.pulse.target and self.pulse.value > 0.9:
            self.pulse.target = 0.0
        if self.motion():
            for spring in (self.ring, self.pulse, self.fade):
                spring.advance(seconds)
        else:
            for spring in (self.ring, self.pulse, self.fade):
                spring.snap(spring.target)
        self.spin = (self.spin + seconds * 1.6) % (2 * pi)
        if not self.hands.enabled and self.fade.value <= 0.01:
            self.timer.stop()
            self.hide()
            return
        area = self.bounds()
        if self.hands.prompt or self.prompt_was:
            self.update()  # The instruction pill is far from the cursor
            self.prompt_was = bool(self.hands.prompt)
        else:
            self.update(area.united(self.dirty) if not self.dirty.isNull() else area)
        self.dirty = area

    # -- geometry ---------------------------------------------------------------------------------

    def glide_view(self, seconds: float) -> None:
        """The pictures come 10-60 times a second; the drawing follows them smoothly at the screen's own pace."""
        view = self.hands.view
        share = 1.0 - exp(-seconds / 0.035) if self.motion() else 1.0
        if not view:
            self.shown_view = None
        elif self.shown_view is None or len(self.shown_view) != len(view):
            self.shown_view = [tuple(p) for p in view]
        else:
            self.shown_view = [
                (a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share)
                for a, b in zip(self.shown_view, view, strict=True)
            ]
        self.shown_cursor = self.hands.shown or self.hands.controller.cursor

    def locate(self, x, y):
        display, px, py = self.hands.desktop.point(x, y)
        if display is not None:
            screens = QApplication.screens()
            screen = next(
                (s for s in screens if s.name().casefold() == display.device.casefold()), None
            )
            if screen is None:
                screen = next(
                    (
                        s
                        for s in screens
                        if (s.geometry().x(), s.geometry().y()) == (display.left, display.top)
                    ),
                    None,
                )
            if screen is not None:
                rect, ratio = screen.geometry(), screen.devicePixelRatio()
                return screen, QPointF(
                    rect.x() + (px - display.left) / ratio, rect.y() + (py - display.top) / ratio
                )
        screen = QApplication.primaryScreen()
        if screen is None:
            return None, QPointF()
        rect = screen.geometry()
        return screen, QPointF(rect.x() + x * rect.width(), rect.y() + y * rect.height())

    def sync_screen(self, position) -> None:
        screen, point = self.locate(*position)
        self.projected_cursor = position, point
        if screen is not None and self.geometry() != screen.geometry():
            self.setGeometry(screen.geometry())
            self.dirty = QRect()
            self.update()

    def to_screen(self, x: float, y: float) -> QPointF:
        if self.projected_cursor is not None and self.projected_cursor[0] == (x, y):
            point = self.projected_cursor[1]
        else:
            _, point = self.locate(x, y)
        return point - QPointF(self.x(), self.y())

    def skeleton(self):
        """A small copy of the hand drawn around the selected aiming point, or None."""
        points = self.shown_view
        if not points:
            return None
        size = max(1e-4, hand_size(points))
        scale = (
            SKELETON_SIZE / size
        )  # The hand is drawn about this many pixels across, wherever it is
        tip, centre = (
            self.hands.controller.aim_point(points),
            self.to_screen(*(self.shown_cursor or self.hands.controller.cursor)),
        )
        return [
            QPointF(centre.x() + (x - tip[0]) * scale, centre.y() + (y - tip[1]) * scale)
            for x, y in points
        ]

    def bounds(self) -> QRect:
        centre = self.to_screen(*(self.shown_cursor or self.hands.controller.cursor))
        left, top, right, bottom = centre.x(), centre.y(), centre.x(), centre.y()
        bones = self.skeleton()
        if bones:
            left, right = min(left, *(p.x() for p in bones)), max(right, *(p.x() for p in bones))
            top, bottom = min(top, *(p.y() for p in bones)), max(bottom, *(p.y() for p in bones))
        pad = 110
        return QRect(
            int(left - pad),
            int(top - pad),
            int(right - left + 2 * pad),
            int(bottom - top + 2 * pad),
        )

    # -- drawing ----------------------------------------------------------------------------------

    def paintEvent(self, event) -> None:
        opacity = max(0.0, min(1.0, self.fade.value))
        if opacity <= 0.01:
            return
        controller = self.hands.controller
        paused = controller.paused
        colour = QColor(DIM if paused else CYAN)
        if self.hands.dry_run and not paused:
            colour = QColor(WARN)  # Rehearsal: a different colour, nothing is really moving
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setClipRect(event.rect())
        painter.setOpacity(opacity)
        bones = self.skeleton()
        if bones:
            self.draw_skeleton(painter, bones, colour, paused)
        centre = self.to_screen(*(self.shown_cursor or controller.cursor))
        if not paused and controller.state != "lost":
            self.draw_cursor(painter, centre, colour, controller)
        self.draw_label(painter, centre, colour, controller)
        self.draw_prompt(painter, colour)
        painter.end()

    def draw_skeleton(self, painter, bones, colour, paused) -> None:
        line = QColor(colour)
        line.setAlpha(70 if paused else 120)
        painter.setPen(QPen(line, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for a, b in BONES:
            painter.drawLine(bones[a], bones[b])
        painter.setPen(Qt.PenStyle.NoPen)
        for index, point in enumerate(bones):
            tip = index in TIPS
            glow = QColor(colour)
            glow.setAlpha(40 if tip else 22)
            radius = 9.0 if tip else 3.2
            painter.setBrush(glow)
            painter.drawEllipse(point, radius, radius)
            core = QColor(colour)
            core.setAlpha(230 if tip else 150)
            painter.setBrush(core)
            painter.drawEllipse(point, 2.4 if tip else 1.6, 2.4 if tip else 1.6)

    def draw_cursor(self, painter, centre, colour, controller) -> None:
        radius = self.ring.value
        # Tracking ring: three arcs that turn slowly; steady while a button is held.
        painter.setBrush(Qt.BrushStyle.NoBrush)
        ring = QColor(colour)
        ring.setAlpha(210)
        painter.setPen(QPen(ring, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        turn = 0.0 if controller.held else self.spin
        box = QRectF(centre.x() - radius, centre.y() - radius, 2 * radius, 2 * radius)
        for k in range(3):
            start = int(((turn + k * 2 * pi / 3) * 180 / pi) * 16)
            painter.drawArc(box, -start, 70 * 16)
        glow = QColor(colour)
        glow.setAlpha(60)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(centre, radius * 0.45, radius * 0.45)
        dot = QColor(colour)
        dot.setAlpha(255)
        painter.setBrush(dot)
        painter.drawEllipse(centre, 3.2, 3.2)
        # The click confirmation: one ring that opens and fades.
        if 0.0 < self.pulse.value < 1.0:
            confirm = QColor(colour)
            confirm.setAlpha(int(200 * (1 - self.pulse.value)))
            painter.setPen(QPen(confirm, 2.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            wide = 22 + 46 * self.pulse.value
            painter.drawEllipse(centre, wide, wide)
        # Dragging: a tether from where the button went down.
        if controller.held and self.press_at is not None:
            start = self.to_screen(*self.press_at)
            tether = QColor(colour)
            tether.setAlpha(150)
            pen = QPen(tether, 1.6, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawLine(start, centre)
            painter.setBrush(tether)
            painter.drawEllipse(start, 4, 4)

    def draw_label(self, painter, centre, colour, controller) -> None:
        text = controller.label
        if not text:
            return
        if self.hands.dry_run:
            text = "ซ้อม · " + text
        font = QFont(painter.font())
        font.setPointSizeF(10.5)
        painter.setFont(font)
        width = painter.fontMetrics().horizontalAdvance(text) + 22
        box = QRectF(centre.x() + 30, centre.y() - 40, width, 26)
        box.moveRight(min(box.right(), self.width() - 8))
        box.moveTop(max(8.0, box.top()))
        back = QColor(8, 22, 32, 190)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(back)
        painter.drawRoundedRect(box, 13, 13)
        edge = QColor(colour)
        edge.setAlpha(170)
        painter.setPen(QPen(edge, 1.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(box, 13, 13)
        painter.setPen(QColor(235, 250, 255))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

    def draw_prompt(self, painter, colour) -> None:
        """The guided check's instruction, a pill at the top middle of the screen."""
        text = self.hands.prompt
        if not text:
            return
        font = QFont(painter.font())
        font.setPointSizeF(13)
        painter.setFont(font)
        width = painter.fontMetrics().horizontalAdvance(text) + 40
        box = QRectF((self.width() - width) / 2, 70, width, 38)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(8, 22, 32, 215))
        painter.drawRoundedRect(box, 19, 19)
        painter.setPen(QPen(colour, 1.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(box, 19, 19)
        painter.setPen(QColor(235, 250, 255))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

    def close_hud(self) -> None:
        self.timer.stop()
        self.hide()
