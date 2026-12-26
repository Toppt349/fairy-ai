"""The hand-control heads-up display follows the cursor across Windows monitors, in the colours of Fairy's own pointer.

It only paints what the controller really knows (the live hand skeleton, the fingertip ring where the cursor goes, the
pinch closing, the click confirmation, the drag tether and a short gesture label) and only while hand control is on. It
repaints a small region around what moves, at 30 pictures a second at most, so it costs almost nothing; with reduced
motion the springs jump instead of swinging.
"""

import time
from math import exp, pi

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QApplication, QWidget

from ..island_view import INK, WARN, letters, shell
from ..spring import Spring
from .geometry import hand_size

DARK = QColor(10, 16, 32, 105)  # Under every line, so that it shows on a white page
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
        if self.press_at is not None:
            start = self.to_screen(*self.press_at)
            left, right = min(left, start.x()), max(right, start.x())
            top, bottom = min(top, start.y()), max(bottom, start.y())
        pad = 110
        area = QRect(
            int(left - pad),
            int(top - pad),
            int(right - left + 2 * pad),
            int(bottom - top + 2 * pad),
        )
        return area.united(self.label_box(centre).toAlignedRect().adjusted(-2, -2, 2, 2))

    # -- drawing ----------------------------------------------------------------------------------

    def tone(self) -> QColor:
        controller = self.hands.controller
        if controller.paused or controller.state == "lost":
            return QColor(INK.muted)
        if self.hands.dry_run:
            return QColor(WARN)  # Rehearsal: a different colour, nothing is really moving
        return QColor(INK.violet if controller.state == "drag" else INK.accent)

    def paintEvent(self, event) -> None:
        opacity = max(0.0, min(1.0, self.fade.value))
        if opacity <= 0.01:
            return
        controller = self.hands.controller
        paused = controller.paused
        colour = self.tone()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setClipRect(event.rect())
        bones = self.skeleton()
        if bones:
            painter.setOpacity(opacity * (0.55 if paused else 0.92))
            self.draw_skeleton(painter, bones, colour)
        painter.setOpacity(opacity)
        centre = self.to_screen(*(self.shown_cursor or controller.cursor))
        if not paused and controller.state != "lost":
            self.draw_cursor(painter, centre, colour, controller)
        self.draw_label(painter, centre, colour, controller)
        self.draw_prompt(painter)
        painter.end()

    @staticmethod
    def line(painter, path, brush, width) -> None:
        """A line of light with a dark edge."""
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for ink, wide in ((QBrush(DARK), width + 2.6), (QBrush(brush), width)):
            painter.setPen(
                QPen(ink, wide, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            )
            painter.drawPath(path)

    def draw_skeleton(self, painter, bones, colour) -> None:
        light = QLinearGradient(bones[8], bones[0])  # From the fingertip to the wrist, like the pointer
        light.setColorAt(0.0, colour)
        light.setColorAt(1.0, QColor(INK.violet) if colour == QColor(INK.accent) else colour)
        path = QPainterPath()
        for a, b in BONES:
            path.moveTo(bones[a])
            path.lineTo(bones[b])
        self.line(painter, path, light, 2.8)
        painter.setPen(QPen(QBrush(light), 2.4))
        painter.setBrush(QColor(INK.text))
        for index in TIPS:
            painter.drawEllipse(bones[index], 4.6, 4.6)

    def draw_cursor(self, painter, centre, colour, controller) -> None:
        radius = self.ring.value
        # Dragging: a tether from where the button went down.
        if controller.held and self.press_at is not None:
            start = self.to_screen(*self.press_at)
            painter.setPen(QPen(DARK, 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(start, centre)
            painter.setPen(QPen(colour, 2.8, Qt.PenStyle.DotLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(start, centre)
            painter.setPen(QPen(DARK, 1.6))
            painter.setBrush(colour)
            painter.drawEllipse(start, 5.5, 5.5)
        # Tracking ring: three arcs that turn slowly; whole while a button is held.
        turn = self.spin * 180 / pi
        box = QRectF(centre.x() - radius, centre.y() - radius, 2 * radius, 2 * radius)
        ring = QPainterPath()
        if controller.held or controller.state in ("click", "right"):
            ring.addEllipse(box)
        else:
            for k in range(3):
                ring.arcMoveTo(box, -(turn + k * 120))
                ring.arcTo(box, -(turn + k * 120), 70)
        self.line(painter, ring, colour, 2.6)
        painter.setPen(QPen(DARK, 1.2))
        painter.setBrush(colour)
        painter.drawEllipse(centre, 3.4, 3.4)
        # The click confirmation: one ring that opens and fades.
        if 0.0 < self.pulse.value < 1.0:
            confirm = QColor(colour)
            confirm.setAlpha(int(220 * (1 - self.pulse.value)))
            painter.setPen(QPen(confirm, 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            wide = 22 + 46 * self.pulse.value
            painter.drawEllipse(centre, wide, wide)

    def label_text(self) -> str:
        text = self.hands.controller.label
        return f"ซ้อม · {text}" if text and self.hands.dry_run else text

    def label_box(self, centre) -> QRectF:
        text = self.label_text()
        if not text:
            return QRectF()
        width = QFontMetricsF(letters(13)).horizontalAdvance(text) + 49
        box = QRectF(centre.x() + 34, centre.y() - 48, width, 30)
        box.moveRight(min(box.right(), self.width() - 8))
        box.moveTop(max(8.0, box.top()))
        return box

    def draw_label(self, painter, centre, colour, controller) -> None:
        """What the hand does, with its sign. No eye here: it is the user who acts, not Fairy."""
        text = self.label_text()
        if not text:
            return
        box = self.label_box(centre)
        shell(painter, box)
        painter.save()
        painter.translate(box.left() + 20, box.center().y())
        painter.setPen(
            QPen(colour, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        self.draw_sign(painter, "pause" if controller.paused else controller.state, colour)
        painter.restore()
        painter.setFont(letters(13))
        painter.setPen(QColor(INK.text))
        painter.drawText(box.adjusted(35, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, text)

    @staticmethod
    def draw_sign(painter, state, colour) -> None:
        """About 14 by 14 around the origin."""
        if state == "pause":
            for x in (-3, 3):
                painter.drawLine(QPointF(x, -5), QPointF(x, 5))
        elif state in ("click", "right"):  # A mouse with the pressed button
            body = QPainterPath()
            body.addRoundedRect(QRectF(-5, -7.5, 10, 15), 5, 5)
            painter.save()
            painter.setClipPath(body)
            painter.fillRect(QRectF(0 if state == "right" else -5, -8, 5, 7), colour)
            painter.restore()
            painter.drawPath(body)
        elif state == "drag":
            for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                tip = QPointF(7 * x, 7 * y)
                painter.drawLine(QPointF(), tip)
                for side in (1, -1):
                    painter.drawLine(tip, tip - QPointF(2.4 * x + 2.4 * y * side, 2.4 * y + 2.4 * x * side))
        elif state == "scroll":
            for y in (-1, 1):
                painter.drawPolyline([QPointF(-4, 2.5 * y), QPointF(0, 6.5 * y), QPointF(4, 2.5 * y)])
        elif state == "zoom":
            painter.drawEllipse(QPointF(-1.5, -1.5), 4.8, 4.8)
            painter.drawLine(QPointF(2.2, 2.2), QPointF(6, 6))
        else:
            painter.drawEllipse(QPointF(), 6, 6)
            painter.setBrush(colour)
            painter.drawEllipse(QPointF(), 1, 1)

    def draw_prompt(self, painter) -> None:
        """The guided check's instruction, a pill at the top middle of the screen."""
        text = self.hands.prompt
        if not text:
            return
        font = letters(16)
        width = QFontMetricsF(font).horizontalAdvance(text) + 44
        box = QRectF((self.width() - width) / 2, 70, width, 42)
        shell(painter, box)
        painter.setFont(font)
        painter.setPen(QColor(INK.text))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

    def close_hud(self) -> None:
        self.timer.stop()
        self.hide()
