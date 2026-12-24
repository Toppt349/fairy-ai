"""Skydive-style live screen callout overlay & mid-task steer helpers for Fairy Co-Pilot.

Draws click-through target rings, directional beacons, and short Thai/English action badges
directly over the screen so the user sees what Fairy is about to click or where to look.
Pure helpers (`Callout`, `is_steer_request`, `format_callout`) are Qt-free and testable anywhere.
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

ACTION_LABELS = {
    "click": ("กำลังคลิก", "Clicking"),
    "press": ("กำลังกด", "Pressing"),
    "move": ("กำลังเล็ง", "Aiming"),
    "type": ("กำลังพิมพ์", "Typing"),
    "drag": ("กำลังลาก", "Dragging"),
    "scroll": ("กำลังเลื่อน", "Scrolling"),
    "guide": ("ดูตรงนี้", "Look here"),
}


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


def format_callout(kind: str, detail: str = "", language: str = "th", step: int = 0) -> str:
    """Short human-readable badge text for a live on-screen action."""
    en = language == "en"
    clean = " ".join((detail or "").split())[:46]
    if clean:
        prefix = f"Step {step} · " if (step > 0 and en) else (f"ขั้นที่ {step} · " if step > 0 else "")
        return f"{prefix}{clean}"
    base = ACTION_LABELS.get(kind, ("Fairy", "Fairy"))[1 if en else 0]
    prefix = f"Step {step} · " if (step > 0 and en) else (f"ขั้นที่ {step} · " if step > 0 else "")
    return f"{prefix}{base}"


try:
    from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
    from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
    from PySide6.QtWidgets import QApplication, QWidget

    from .ai_cursor import native_flags, physical_to_logical
except ImportError:  # Allow Qt-free imports of pure helpers in minimal environments
    QWidget = object  # type: ignore[misc, assignment]


class CopilotOverlay(QWidget):
    """Click-through transparent overlay showing live Skydive-style action rings and callout badges."""

    AUTO_HIDE_MS = 2600
    FRAME_MS = 33

    def __init__(
        self,
        parent=None,
        *,
        accent: str = "#38BDF8",
        violet: str = "#A855F7",
        motion: bool = True,
    ) -> None:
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
        self.accent = QColor(accent)
        self.violet = QColor(violet)
        self.motion = motion
        self.callouts: list[Callout] = []
        self.hud_status: str = ""
        self.hud_mic_state: str = ""  # "" | "listening" | "hearing" | "heard"
        self.hud_heard: str = ""
        self.hud_level: float = 0.0
        self.started = time.monotonic()
        self.duration_s = self.AUTO_HIDE_MS / 1000.0
        self.origin = QPointF(0, 0)

        self.pulse = QTimer(self, interval=self.FRAME_MS)
        self.pulse.timeout.connect(self.update)
        self.ender = QTimer(self, singleShot=True, interval=self.AUTO_HIDE_MS)
        self.ender.timeout.connect(self.clear_callouts)

    def set_theme(self, accent: str, violet: str, motion: bool = True) -> None:
        self.accent = QColor(accent)
        self.violet = QColor(violet)
        self.motion = motion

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

    def show_action(
        self,
        x: int,
        y: int,
        label: str,
        *,
        physical: bool = True,
        kind: str = "action",
        duration_ms: int | None = None,
    ) -> None:
        """Show a single glowing target ring and callout badge at (x, y)."""
        lx, ly = physical_to_logical(x, y) if physical else (int(x), int(y))
        self.show_callouts(
            [Callout(lx, ly, label[:60], step=0, kind=kind)],
            duration_ms=duration_ms,
        )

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
        if not self.isVisible():
            self.show()
            native_flags(self)
        self.ender.start(ms)
        if self.motion and not self.pulse.isActive():
            self.pulse.start()
        self.update()

    def _has_hud(self) -> bool:
        return bool(self.hud_status or self.hud_mic_state or self.hud_heard)

    def set_hud(
        self,
        status: str | None = None,
        *,
        mic_state: str | None = None,
        heard: str | None = None,
        level: float | None = None,
    ) -> None:
        """Record HUD state without drawing a second top bar (Fairy Island renders the live status)."""
        if status is not None:
            self.hud_status = " ".join(status.split())[:64]
        if mic_state is not None:
            self.hud_mic_state = mic_state
        if heard is not None:
            self.hud_heard = " ".join(heard.split())[:52]
        if level is not None:
            self.hud_level = max(0.0, min(1.0, float(level)))

    def clear_hud(self) -> None:
        self.hud_status = ""
        self.hud_mic_state = ""
        self.hud_heard = ""
        self.hud_level = 0.0

    def clear_callouts(self) -> None:
        self.callouts.clear()
        self.ender.stop()
        self.pulse.stop()
        if self.isVisible():
            self.hide()

    def clear(self) -> None:
        self.callouts.clear()
        self.hud_status = ""
        self.hud_mic_state = ""
        self.hud_heard = ""
        self.hud_level = 0.0
        self.pulse.stop()
        self.ender.stop()
        if self.isVisible():
            self.hide()

    def shutdown(self) -> None:
        self.clear()
        self.close()

    def _paint_hud(self, painter: QPainter, phase: float) -> None:
        if not self._has_hud():
            return
        font = QFont(self.font())
        font.setFamilies(["IBM Plex Sans Thai", "Leelawadee UI", "Segoe UI", "Tahoma"])
        font.setPointSize(10)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        metrics = QFontMetrics(font)

        left_text = self.hud_status or "Co-Pilot"
        mic_active = bool(self.hud_mic_state or self.hud_heard)
        if self.hud_heard:
            right_text = self.hud_heard
        elif self.hud_mic_state == "hearing":
            right_text = "กำลังฟังคุณพูด…"
        elif self.hud_mic_state == "listening":
            right_text = "ไมค์เปิดฟังอยู่"
        else:
            right_text = ""

        left_w = metrics.horizontalAdvance(left_text)
        right_w = metrics.horizontalAdvance(right_text) if right_text else 0
        bars_w = 28 if mic_active else 0
        sep_w = 20 if (mic_active and left_text) else 0
        total_w = 26 + left_w + sep_w + bars_w + (right_w + 8 if right_w else 0) + 18
        total_w = max(180, min(self.width() - 40, total_w))
        pill_h = max(36, metrics.height() + 14)

        screen = QApplication.primaryScreen()
        geo = screen.geometry() if screen is not None else QRect(0, 0, self.width(), self.height())
        px = (geo.left() - self.origin.x()) + (geo.width() - total_w) / 2.0
        py = (geo.top() - self.origin.y()) + 64.0
        rect = QRectF(px, py, total_w, pill_h)

        # Dark frosted glass pill with accent or green mic border
        hearing = self.hud_mic_state in ("hearing", "heard") or self.hud_level >= 0.12
        border_col = QColor("#34D399") if hearing else QColor(self.accent)
        border_col.setAlpha(235)
        path = QPainterPath()
        path.addRoundedRect(rect, pill_h / 2.0, pill_h / 2.0)
        painter.fillPath(path, QColor(12, 16, 28, 240))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(border_col, 1.6))
        painter.drawPath(path)

        # Pulsing left status dot
        dot_x = rect.left() + 16.0
        dot_y = rect.center().y()
        dot_col = QColor(self.accent)
        dot_col.setAlpha(int(170 + phase * 85))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(dot_col)
        painter.drawEllipse(QPointF(dot_x, dot_y), 4.5, 4.5)

        # Left status text
        cur_x = dot_x + 11.0
        painter.setPen(QColor(242, 246, 255))
        painter.drawText(
            QRectF(cur_x, rect.top(), left_w + 4, pill_h),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            left_text,
        )
        cur_x += left_w

        # Right live mic equalizer bars + heard text
        if mic_active:
            cur_x += 10.0
            painter.setPen(QPen(QColor(255, 255, 255, 45), 1.0))
            painter.drawLine(QPointF(cur_x, rect.top() + 9), QPointF(cur_x, rect.bottom() - 9))
            cur_x += 10.0

            bar_col = QColor("#34D399") if hearing else QColor("#38BDF8")
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(bar_col)
            lvl = max(0.18 if self.hud_mic_state == "hearing" else 0.08, self.hud_level)
            for i in range(5):
                wave = 0.55 + 0.45 * math.sin(phase * 6.0 + i * 1.1)
                bh = max(4.0, min(pill_h - 14.0, (pill_h - 12.0) * lvl * (0.6 + 0.7 * wave)))
                bx = cur_x + i * 5.0
                by = rect.center().y() - bh / 2.0
                painter.drawRoundedRect(QRectF(bx, by, 3.0, bh), 1.5, 1.5)
            cur_x += bars_w

            if right_text:
                painter.setPen(QColor("#A7F3D0") if hearing else QColor(210, 224, 245))
                painter.drawText(
                    QRectF(cur_x + 4.0, rect.top(), rect.right() - cur_x - 14.0, pill_h),
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                    right_text,
                )

    def paintEvent(self, event) -> None:
        if not self.callouts:
            return
        elapsed = max(0.0, time.monotonic() - self.started)
        fade_in = min(1.0, elapsed / 0.14) if self.motion else 1.0
        remaining = max(0.0, self.duration_s - elapsed)
        fade_out = min(1.0, remaining / 0.35) if (self.motion and self.duration_s > 0.6) else 1.0
        master_alpha = max(0.0, min(1.0, fade_in * fade_out))
        if master_alpha <= 0.01:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(master_alpha)
        phase = 0.5 + 0.5 * math.sin(elapsed * 5.0) if self.motion else 0.6
        font = QFont("IBM Plex Sans Thai", 10)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        metrics = QFontMetrics(font)
        placed_badges: list[QRectF] = []

        for item in self.callouts:
            cx = item.x - self.origin.x()
            cy = item.y - self.origin.y()
            center = QPointF(cx, cy)

            # Shape rendering: glowing target ring, highlight box, or directional arrow
            ring_color = self.violet if item.kind == "guide" else self.accent
            if item.shape == "box" and item.width > 0 and item.height > 0:
                box_rect = QRectF(
                    cx - item.width / 2.0,
                    cy - item.height / 2.0,
                    float(item.width),
                    float(item.height),
                )
                fill = QColor(ring_color)
                fill.setAlpha(int(26 + phase * 18))
                outer = QColor(ring_color)
                outer.setAlpha(72)
                inner = QColor(ring_color)
                inner.setAlpha(235)
                painter.setPen(QPen(outer, 5.0))
                painter.setBrush(fill)
                painter.drawRoundedRect(box_rect, 10.0, 10.0)
                painter.setPen(QPen(inner, 2.2))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(box_rect, 10.0, 10.0)
            elif item.shape == "arrow":
                # Directional arrow from (from_x, from_y) or default diagonal toward (cx, cy)
                if item.from_x is not None and item.from_y is not None:
                    tail = QPointF(item.from_x - self.origin.x(), item.from_y - self.origin.y())
                else:
                    tail = QPointF(cx + 34.0 + phase * 4.0, cy - 34.0 - phase * 4.0)
                glow = QColor(ring_color)
                glow.setAlpha(75)
                painter.setPen(QPen(glow, 6.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                painter.drawLine(tail, center)
                crisp = QColor(ring_color)
                crisp.setAlpha(240)
                painter.setPen(QPen(crisp, 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                painter.drawLine(tail, center)
                angle = math.atan2(cy - tail.y(), cx - tail.x())
                head_len = 14.0
                spread = 0.45
                p1 = QPointF(cx - head_len * math.cos(angle - spread), cy - head_len * math.sin(angle - spread))
                p2 = QPointF(cx - head_len * math.cos(angle + spread), cy - head_len * math.sin(angle + spread))
                head = QPainterPath()
                head.moveTo(center)
                head.lineTo(p1)
                head.lineTo(p2)
                head.closeSubpath()
                painter.fillPath(head, crisp)
            else:
                for radius, width, alpha in (
                    (26.0 + phase * 4.0, 5.0, 48),
                    (19.0 + phase * 2.0, 2.4, 220),
                ):
                    tone = QColor(ring_color)
                    tone.setAlpha(alpha)
                    painter.setPen(QPen(tone, width))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawEllipse(center, radius, radius)

                dot = QColor(ring_color)
                dot.setAlpha(245)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(dot)
                painter.drawEllipse(center, 3.8, 3.8)

            # Callout badge pill with anti-overlap placement
            text = f"{item.step}. {item.label}" if item.step > 0 else item.label
            if not text:
                continue
            tw = metrics.horizontalAdvance(text)
            th = metrics.height()
            pad_x, pad_y = 13, 6
            bw, bh = tw + pad_x * 2, th + pad_y * 2
            bx = cx + 26
            by = cy - bh - 12
            if bx + bw > self.width() - 12:
                bx = max(12.0, cx - bw - 26)
            if by < 12:
                by = min(self.height() - bh - 12.0, cy + 26)
            pill = QRectF(bx, by, bw, bh)
            for _ in range(4):
                if not any(pill.intersects(prev.adjusted(-4, -4, 4, 4)) for prev in placed_badges):
                    break
                pill.translate(0, bh + 8)
                if pill.bottom() > self.height() - 12:
                    pill.moveTop(max(12.0, cy - bh - 14))
                    break
            placed_badges.append(pill)

            # Connector line from ring edge to badge
            conn = QColor(ring_color)
            conn.setAlpha(185)
            painter.setPen(QPen(conn, 1.6))
            painter.drawLine(center, pill.center())

            # Dark frosted pill background
            bg = QColor(14, 18, 30, 236)
            border = QColor(ring_color)
            border.setAlpha(225)
            path = QPainterPath()
            path.addRoundedRect(pill, 10, 10)
            painter.fillPath(path, bg)
            painter.setPen(QPen(border, 1.4))
            painter.drawPath(path)

            # Badge text
            painter.setPen(QColor(242, 246, 255))
            painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, text)
