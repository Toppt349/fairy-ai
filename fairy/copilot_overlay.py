"""Fairy points at things on the screen: a frame of light around each and a black label with her eye beside it.

The window lets every click and key through. The helpers (`Callout`, `is_steer_request`) need no Qt.
"""

from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass

STEER_RE = re.compile(
    r"^(?:เปลี่ยน(?:เป็น|ไป(?:ทำ)?)|เอาใหม่|ไม่ต้องแล้ว|หยุดแล้ว|แทนที่ด้วย|"
    r"switch\s+to|change\s+to|instead|never\s*mind[,\s]*|stop\s+and\s+)\s*",
    re.I,
)
CANCEL_ONLY_RE = re.compile(
    r"^(?:ไม่ต้องแล้ว|หยุดแล้ว|ช่างมัน|ไม่เอาแล้ว|never\s*mind|cancel\s*(?:that|it)?)\s*(?:ครับ|ค่ะ|คะ|นะ)?[.!]*$",
    re.I,
)

@dataclass(frozen=True)
class Callout:
    """One on-screen visual pointer/badge in logical desktop coordinates."""

    x: int
    y: int
    label: str
    step: int = 0
    kind: str = "action"  # "action" | "guide" | "steer"
    shape: str = "ring"  # "ring" | "box" | "arrow"
    width: int = 0
    height: int = 0
    from_x: int | None = None
    from_y: int | None = None


def norm_to_screen(
    nx: float,
    ny: float,
    screen_w: int,
    screen_h: int,
    *,
    origin_x: int = 0,
    origin_y: int = 0,
) -> tuple[int, int]:
    """Convert normalized (0..1000) coordinates to clamped screen pixels."""
    cx = max(0.0, min(1000.0, float(nx)))
    cy = max(0.0, min(1000.0, float(ny)))
    px = origin_x + round((cx / 1000.0) * max(1, screen_w))
    py = origin_y + round((cy / 1000.0) * max(1, screen_h))
    return int(px), int(py)


def norm_callout(
    shape: str,
    nx: float,
    ny: float,
    label: str,
    *,
    screen_w: int,
    screen_h: int,
    nw: float = 0.0,
    nh: float = 0.0,
    from_nx: float | None = None,
    from_ny: float | None = None,
    origin_x: int = 0,
    origin_y: int = 0,
    step: int = 0,
    kind: str = "guide",
) -> Callout:
    """Build a Callout from normalized 0..1000 coordinates (safe clamping for untrusted AI output)."""
    clean_shape = shape if shape in ("ring", "box", "arrow") else "ring"
    x, y = norm_to_screen(nx, ny, screen_w, screen_h, origin_x=origin_x, origin_y=origin_y)
    w = round((max(0.0, min(1000.0, float(nw))) / 1000.0) * max(1, screen_w))
    h = round((max(0.0, min(1000.0, float(nh))) / 1000.0) * max(1, screen_h))
    if clean_shape == "box":
        w = max(44, w)
        h = max(28, h)
    fx = fy = None
    if from_nx is not None and from_ny is not None:
        fx, fy = norm_to_screen(from_nx, from_ny, screen_w, screen_h, origin_x=origin_x, origin_y=origin_y)
    return Callout(
        x=x,
        y=y,
        label=str(label or "")[:60],
        step=step,
        kind=kind,
        shape=clean_shape,
        width=w,
        height=h,
        from_x=fx,
        from_y=fy,
    )


def is_steer_request(text: str) -> bool:
    """True when the user explicitly asks to redirect a running task."""
    clean = " ".join((text or "").split())
    return bool(clean and len(clean) <= 300 and STEER_RE.match(clean))


def strip_steer_prefix(text: str) -> str:
    """Remove leading redirect words ('เปลี่ยนเป็น', 'เอาใหม่', 'instead') so the new command routes cleanly.

    Returns '' when the message is a cancel-only phrase ('ไม่ต้องแล้ว', 'never mind').
    """
    clean = " ".join((text or "").split())
    if not clean or CANCEL_ONLY_RE.match(clean):
        return ""
    stripped = STEER_RE.sub("", clean, count=1).lstrip(" ,:;-–—")
    return stripped or clean


try:
    from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
    from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
    from PySide6.QtWidgets import QApplication, QWidget

    from .ai_cursor import native_flags
    from .island_view import INK, letters, rim_brush, shell
    from .mascot import eye_image
except ImportError:  # Allow Qt-free imports of pure helpers in minimal environments
    QWidget = object  # type: ignore[misc, assignment]


class CopilotOverlay(QWidget):
    """The frames and labels, over the whole desktop, for a few seconds."""

    AUTO_HIDE_MS = 2600
    FRAME_MS = 33
    HEIGHT = 34  # Of a label

    def __init__(self, *, motion: bool = True) -> None:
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
        self.motion = motion
        self.callouts: list[Callout] = []
        self.labels: list[QRectF] = []
        self.started = time.monotonic()
        self.duration_s = self.AUTO_HIDE_MS / 1000.0
        self.origin = QPointF(0, 0)
        self.eye = None

        self.pulse = QTimer(self, interval=self.FRAME_MS)
        self.pulse.timeout.connect(self.update)
        self.ender = QTimer(self, singleShot=True, interval=self.AUTO_HIDE_MS)
        self.ender.timeout.connect(self.clear)

    def _fit_virtual_desktop(self) -> None:
        screens = QApplication.screens()
        if not screens:
            return
        bounds = QRect()
        for screen in screens:
            bounds = bounds.united(screen.geometry())
        if bounds.isValid():
            self.setGeometry(bounds)
            self.origin = QPointF(bounds.left(), bounds.top())

    def show_callouts(self, items: list[Callout], *, duration_ms: int | None = None) -> None:
        """Show one or more numbered/labeled callouts across the desktop."""
        if not items:
            self.clear()
            return
        self.callouts = list(items)[:6]
        self.started = time.monotonic()
        ms = duration_ms if duration_ms is not None else self.AUTO_HIDE_MS
        self.duration_s = max(0.3, ms / 1000.0)
        self._fit_virtual_desktop()
        self.labels = self.place_labels()
        if not self.isVisible():
            self.show()
            native_flags(self)
        self.ender.start(ms)
        if self.motion and not self.pulse.isActive():
            self.pulse.start()
        self.update()

    def clear(self) -> None:
        self.callouts.clear()
        self.labels.clear()
        self.pulse.stop()
        self.ender.stop()
        if self.isVisible():
            self.hide()

    def shutdown(self) -> None:
        self.clear()
        self.close()

    # --- where things go -------------------------------------------------------------------

    def target(self, item: Callout) -> QRectF:
        """What is framed: the thing itself with a little air, or a circle where only its place is known."""
        centre = QPointF(item.x, item.y) - self.origin
        if item.shape == "box" and item.width > 0 and item.height > 0:
            wide, high = item.width / 2 + 7, item.height / 2 + 6
        else:
            wide = high = 8 if item.shape == "arrow" else 25
        return QRectF(centre.x() - wide, centre.y() - high, 2 * wide, 2 * high)

    def tail(self, item: Callout) -> QPointF:
        """Where an arrow starts."""
        if item.from_x is not None and item.from_y is not None:
            return QPointF(item.from_x, item.from_y) - self.origin
        return QPointF(item.x, item.y) - self.origin + QPointF(70, -56)

    def screen_of(self, centre: QPointF) -> QRectF:
        screen = QApplication.screenAt((centre + self.origin).toPoint()) or QApplication.primaryScreen()
        return QRectF(screen.geometry()).translated(-self.origin).adjusted(8, 8, -8, -8)

    def place_labels(self) -> list[QRectF]:
        """Beside its target, on the first side with room where it covers no target and no other label."""
        targets = [self.target(item) for item in self.callouts]
        places: list[QRectF] = []
        for item, aim in zip(self.callouts, targets, strict=True):
            if not (item.label or item.step):
                places.append(QRectF())
                continue
            width = 46 + (26 if item.step else 0) + QFontMetricsF(letters(14)).horizontalAdvance(item.label)
            if item.shape == "arrow":
                tail = self.tail(item)
                aim = QRectF(tail.x() - 4, tail.y() - 4, 8, 8)
            room = self.screen_of(aim.center())
            middle = max(room.top(), min(room.bottom() - self.HEIGHT, aim.center().y() - self.HEIGHT / 2))
            over = max(room.left(), min(room.right() - width, aim.center().x() - width / 2))
            sides = [
                QRectF(x, y, width, self.HEIGHT)
                for x, y in (
                    (aim.right() + 13, middle),
                    (aim.left() - 13 - width, middle),
                    (over, aim.bottom() + 11),
                    (over, aim.top() - 11 - self.HEIGHT),
                )
            ]
            taken = [t.adjusted(-3, -3, 3, 3) for t in [*targets, *places] if not t.isNull()]
            free = [s for s in sides if room.contains(s) and not any(s.intersects(t) for t in taken)]
            place = next(iter(free), sides[2])
            place.moveLeft(max(room.left(), min(room.right() - width, place.left())))
            place.moveTop(max(room.top(), min(room.bottom() - self.HEIGHT, place.top())))
            places.append(place)
        return places

    # --- drawing -----------------------------------------------------------------------------

    def paintEvent(self, event) -> None:
        if not self.callouts:
            return
        elapsed = max(0.0, time.monotonic() - self.started)
        arrive = min(1.0, elapsed / 0.32) if self.motion else 1.0
        remaining = max(0.0, self.duration_s - elapsed)
        leave = min(1.0, remaining / 0.35) if (self.motion and self.duration_s > 0.6) else 1.0
        if min(arrive, leave) <= 0.01:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setOpacity(min(1.0, arrive * 2) * leave)
        out = 14 * (1 - arrive) ** 3  # The light closes in on its target
        degrees = -elapsed * 72 % 360 if self.motion else 40
        for item in self.callouts:
            aim = self.target(item)
            path = QPainterPath()
            if item.shape == "arrow":
                tip, tail = aim.center(), self.tail(item)
                angle = math.atan2(tip.y() - tail.y(), tip.x() - tail.x())
                path.moveTo(tail)
                path.lineTo(tip)
                for spread in (0.55, -0.55):
                    path.moveTo(tip)
                    path.lineTo(tip - 17 * QPointF(math.cos(angle + spread), math.sin(angle + spread)))
                light = rim_brush(QRectF(tail, tip).normalized(), QColor(INK.accent), QColor(INK.violet), 1.0, 0)
            else:
                aim = aim.adjusted(-out, -out, out, out)
                corner = 13 if item.shape == "box" else aim.width() / 2
                path.addRoundedRect(aim, corner, corner)
                light = rim_brush(aim, QColor(INK.accent), QColor(INK.violet), 1.0, degrees)
            glow = QColor(INK.accent)
            for color, alpha, width in ((glow, 34, 13), (glow, 60, 8), (QColor(10, 16, 32), 90, 5.2)):
                ink = QColor(color)
                ink.setAlpha(alpha)
                self.stroke(painter, path, ink, width)
            self.stroke(painter, path, light, 2.8)
        for item, place in zip(self.callouts, self.labels, strict=True):
            if not place.isNull():
                self.draw_label(painter, item, place)

    @staticmethod
    def stroke(painter, path, brush, width) -> None:
        painter.strokePath(
            path,
            QPen(QBrush(brush), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin),
        )

    def draw_label(self, painter, item: Callout, place: QRectF) -> None:
        shell(painter, place)
        ratio = self.devicePixelRatioF()
        if self.eye is None or self.eye.devicePixelRatio() != ratio:
            self.eye = eye_image().scaledToHeight(round(26 * ratio), Qt.TransformationMode.SmoothTransformation)
            self.eye.setDevicePixelRatio(ratio)
        size = self.eye.deviceIndependentSize()
        middle = place.center().y()
        painter.drawPixmap(QPointF(place.left() + 18 - size.width() / 2, middle - size.height() / 2), self.eye)
        left = place.left() + 37
        if item.step:
            badge = QRectF(left, middle - 9, 18, 18)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(INK.accent))
            painter.drawEllipse(badge)
            painter.setPen(QColor(INK.ink))
            painter.setFont(letters(12, QFont.Weight.DemiBold))
            painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, str(item.step))
            left += 26
        painter.setPen(QColor(INK.text))
        painter.setFont(letters(14))
        painter.drawText(
            QRectF(left, place.top(), place.right() - left, place.height()), Qt.AlignmentFlag.AlignVCenter, item.label
        )
