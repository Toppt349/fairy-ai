"""Original line icons drawn from paths so they stay sharp at every scale."""

from functools import lru_cache
from math import cos, pi, sin

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

STROKE = 1.6


def _path(name):
    """Return (stroke path, fill path) on a 20×20 grid."""
    s, f = QPainterPath(), QPainterPath()
    if name == "home":
        s.moveTo(3.5, 9.5)
        s.lineTo(10, 3.8)
        s.lineTo(16.5, 9.5)
        s.addRoundedRect(QRectF(5.5, 8.6, 9, 7.6), 1.6, 1.6)
        s.moveTo(8.6, 16.2)
        s.lineTo(8.6, 12.4)
        s.lineTo(11.4, 12.4)
        s.lineTo(11.4, 16.2)
    elif name == "back":
        s.moveTo(12, 4.8)
        s.lineTo(6.8, 10)
        s.lineTo(12, 15.2)
    elif name == "chat":
        s.addRoundedRect(QRectF(3, 4, 14, 10), 4, 4)
        s.moveTo(6.5, 14)
        s.lineTo(5.6, 17)
        s.lineTo(9.4, 14)
        f.addEllipse(QPointF(7, 9), 0.9, 0.9)
        f.addEllipse(QPointF(10, 9), 0.9, 0.9)
        f.addEllipse(QPointF(13, 9), 0.9, 0.9)
    elif name == "folder":
        s.moveTo(3.5, 6.2)
        s.cubicTo(3.5, 5.3, 4.1, 4.8, 5, 4.8)
        s.lineTo(8, 4.8)
        s.lineTo(9.6, 6.4)
        s.lineTo(15, 6.4)
        s.cubicTo(15.9, 6.4, 16.5, 7, 16.5, 7.9)
        s.lineTo(16.5, 14)
        s.cubicTo(16.5, 14.9, 15.9, 15.4, 15, 15.4)
        s.lineTo(5, 15.4)
        s.cubicTo(4.1, 15.4, 3.5, 14.9, 3.5, 14)
        s.closeSubpath()
    elif name == "file":
        s.moveTo(6, 3.6)
        s.lineTo(11.4, 3.6)
        s.lineTo(14.6, 6.8)
        s.lineTo(14.6, 16.4)
        s.lineTo(6, 16.4)
        s.closeSubpath()
        s.moveTo(11.4, 3.6)
        s.lineTo(11.4, 6.8)
        s.lineTo(14.6, 6.8)
    elif name == "branch":
        s.addEllipse(QPointF(6.5, 5), 1.7, 1.7)
        s.addEllipse(QPointF(6.5, 15), 1.7, 1.7)
        s.addEllipse(QPointF(13.5, 7), 1.7, 1.7)
        s.moveTo(6.5, 6.7)
        s.lineTo(6.5, 13.3)
        s.moveTo(13.5, 8.7)
        s.cubicTo(13.5, 11.5, 6.5, 10.5, 6.5, 13.3)
    elif name == "plus":
        s.moveTo(10, 4.5)
        s.lineTo(10, 15.5)
        s.moveTo(4.5, 10)
        s.lineTo(15.5, 10)
    elif name == "dots":
        for x in (4.5, 10, 15.5):
            s.addEllipse(QPointF(x, 10), 0.8, 0.8)
    elif name == "more":
        for x, y in ((4.5, 4.5), (11.5, 4.5), (4.5, 11.5), (11.5, 11.5)):
            s.addRoundedRect(QRectF(x, y, 4, 4), 1.2, 1.2)
    elif name == "search":
        s.addEllipse(QPointF(8.8, 8.8), 4.6, 4.6)
        s.moveTo(12.2, 12.2)
        s.lineTo(16, 16)
    elif name == "models":
        s.addRoundedRect(QRectF(5.5, 5.5, 9, 9), 2, 2)
        s.addRoundedRect(QRectF(8.2, 8.2, 3.6, 3.6), 0.8, 0.8)
        for k in (7.8, 12.2):
            for a, b in (((k, 2.8), (k, 5.5)), ((k, 14.5), (k, 17.2))):
                s.moveTo(*a)
                s.lineTo(*b)
            for a, b in (((2.8, k), (5.5, k)), ((14.5, k), (17.2, k))):
                s.moveTo(*a)
                s.lineTo(*b)
    elif name == "desktop":
        s.addRoundedRect(QRectF(2.8, 3.8, 14.4, 9.6), 1.8, 1.8)
        s.moveTo(7.5, 16.4)
        s.lineTo(12.5, 16.4)
        s.moveTo(10, 13.4)
        s.lineTo(10, 16.4)
        f.moveTo(9, 6.4)
        f.lineTo(13.6, 9.2)
        f.lineTo(11.4, 9.7)
        f.lineTo(10.3, 11.8)
        f.closeSubpath()
    elif name == "web":
        s.addEllipse(QPointF(10, 10), 6.8, 6.8)
        s.addEllipse(QRectF(7, 3.2, 6, 13.6))
        s.moveTo(3.4, 10)
        s.lineTo(16.6, 10)
    elif name == "voice":
        s.addRoundedRect(QRectF(7.4, 2.8, 5.2, 9), 2.6, 2.6)
        s.arcMoveTo(QRectF(4.5, 5, 11, 10), 180)
        s.arcTo(QRectF(4.5, 5, 11, 10), 180, 180)
        s.moveTo(10, 15)
        s.lineTo(10, 17.4)
    elif name == "island":
        s.addRoundedRect(QRectF(3, 6.5, 14, 7), 3.5, 3.5)
        f.addEllipse(QPointF(6.6, 10), 1.6, 1.6)
        s.moveTo(9.6, 10)
        s.lineTo(14, 10)
    elif name == "hardware":
        s.arcMoveTo(QRectF(3, 4.5, 14, 14), 200)
        s.arcTo(QRectF(3, 4.5, 14, 14), 200, -220)
        s.moveTo(10, 11.5)
        s.lineTo(13.2, 8.2)
        f.addEllipse(QPointF(10, 11.5), 1.3, 1.3)
    elif name == "listen":
        for radius in (3.5, 6.5, 9.5):
            wave = QRectF(4.5 - radius, 10 - radius, 2 * radius, 2 * radius)
            s.arcMoveTo(wave, -42)
            s.arcTo(wave, -42, 84)
        f.addEllipse(QPointF(4.5, 10), 1.4, 1.4)
    elif name == "hand":
        # A hand with a pointing finger: the palm, and the finger and thumb drawn as strokes.
        s.addRoundedRect(QRectF(5.6, 9.6, 8.8, 7.4), 3, 3)
        s.moveTo(8, 9.8)
        s.lineTo(8, 3.8)
        s.moveTo(11, 9.8)
        s.lineTo(11, 6.6)
        s.moveTo(14, 10.4)
        s.lineTo(14, 8.2)
        s.moveTo(5.8, 12)
        s.lineTo(3.6, 9.6)
    elif name == "memory":
        s.addRoundedRect(QRectF(4, 3.5, 12, 13), 2.5, 2.5)
        s.moveTo(7.2, 8)
        s.lineTo(12.8, 8)
        s.moveTo(7.2, 11)
        s.lineTo(11, 11)
    elif name == "camera":
        s.addRoundedRect(QRectF(3, 6, 14, 10), 2.6, 2.6)
        s.moveTo(7, 6)
        s.lineTo(8.2, 4)
        s.lineTo(11.8, 4)
        s.lineTo(13, 6)
        s.addEllipse(QPointF(10, 11), 2.8, 2.8)
    elif name == "edit":
        s.moveTo(4, 16)
        s.lineTo(4.8, 12.4)
        s.lineTo(12.6, 4.6)
        s.lineTo(15.4, 7.4)
        s.lineTo(7.6, 15.2)
        s.closeSubpath()
        s.moveTo(11, 6.2)
        s.lineTo(13.8, 9)
    elif name == "usage":
        s.moveTo(4.5, 16)
        s.lineTo(4.5, 11)
        s.moveTo(10, 16)
        s.lineTo(10, 4.5)
        s.moveTo(15.5, 16)
        s.lineTo(15.5, 8)
    elif name == "activity":
        s.moveTo(2.8, 10.5)
        s.lineTo(6.2, 10.5)
        s.lineTo(8.2, 5.2)
        s.lineTo(11.6, 15)
        s.lineTo(13.6, 10.5)
        s.lineTo(17.2, 10.5)
    elif name == "settings":
        teeth = QPainterPath()
        for step in range(16):
            angle = step * pi / 8
            radius = 7 if step % 2 == 0 else 5.4
            point = QPointF(10 + radius * cos(angle), 10 + radius * sin(angle))
            if step == 0:
                teeth.moveTo(point)
            else:
                teeth.lineTo(point)
        teeth.closeSubpath()
        s.addPath(teeth)
        s.addEllipse(QPointF(10, 10), 2.3, 2.3)
    elif name == "collapse":
        s.moveTo(12, 5.5)
        s.lineTo(7.5, 10)
        s.lineTo(12, 14.5)
        s.addRoundedRect(QRectF(3, 3, 14, 14), 3, 3)
    elif name == "expand":
        s.moveTo(8, 5.5)
        s.lineTo(12.5, 10)
        s.lineTo(8, 14.5)
        s.addRoundedRect(QRectF(3, 3, 14, 14), 3, 3)
    elif name == "attach":
        s.moveTo(13.2, 6.4)
        s.lineTo(7.6, 12)
        s.cubicTo(6.4, 13.2, 7.6, 14.9, 8.8, 13.7)
        s.lineTo(14.6, 7.9)
        s.cubicTo(16.4, 6.1, 13.9, 3.4, 12, 5.2)
        s.lineTo(5.8, 11.4)
        s.cubicTo(3.2, 14, 6.9, 17.8, 9.6, 15.2)
        s.lineTo(14.8, 10)
    elif name == "send":
        s.moveTo(10, 15.5)
        s.lineTo(10, 4.8)
        s.moveTo(5.6, 9.2)
        s.lineTo(10, 4.8)
        s.lineTo(14.4, 9.2)
    elif name == "stop":
        f.addRoundedRect(QRectF(6, 6, 8, 8), 2, 2)
    elif name == "pause":
        f.addRoundedRect(QRectF(6, 5.5, 2.8, 9), 1, 1)
        f.addRoundedRect(QRectF(11.2, 5.5, 2.8, 9), 1, 1)
    elif name == "play":
        f.moveTo(7, 5)
        f.lineTo(15, 10)
        f.lineTo(7, 15)
        f.closeSubpath()
    elif name in ("next", "previous"):
        sign = 1 if name == "next" else -1
        mid = 10 - sign * 1.2
        f.moveTo(mid - sign * 3.4, 5.2)
        f.lineTo(mid + sign * 3.6, 10)
        f.lineTo(mid - sign * 3.4, 14.8)
        f.closeSubpath()
        f.addRoundedRect(QRectF(mid + sign * 4.4 - (0 if sign > 0 else 1.6), 5, 1.6, 10), 0.8, 0.8)
    elif name in ("volume", "mute"):
        s.moveTo(4, 8)
        s.lineTo(7.4, 8)
        s.lineTo(11, 4.8)
        s.lineTo(11, 15.2)
        s.lineTo(7.4, 12)
        s.lineTo(4, 12)
        s.closeSubpath()
        if name == "volume":
            s.arcMoveTo(QRectF(8.4, 6.4, 6, 7.2), -60)
            s.arcTo(QRectF(8.4, 6.4, 6, 7.2), -60, 120)
            s.arcMoveTo(QRectF(7.2, 4.4, 9.6, 11.2), -55)
            s.arcTo(QRectF(7.2, 4.4, 9.6, 11.2), -55, 110)
        else:
            s.moveTo(13.4, 7.8)
            s.lineTo(17.2, 12.2)
            s.moveTo(17.2, 7.8)
            s.lineTo(13.4, 12.2)
    elif name == "music":
        s.moveTo(8, 14.4)
        s.lineTo(8, 5.2)
        s.lineTo(15, 3.8)
        s.lineTo(15, 12.8)
        f.addEllipse(QPointF(6.2, 14.6), 2.2, 1.8)
        f.addEllipse(QPointF(13.2, 13), 2.2, 1.8)
    elif name == "copy":
        s.addRoundedRect(QRectF(7, 7, 9, 9.5), 2, 2)
        s.moveTo(13, 4.6)
        s.lineTo(13, 4.2)
        s.cubicTo(13, 3.6, 12.6, 3.4, 12, 3.4)
        s.lineTo(5.4, 3.4)
        s.cubicTo(4.6, 3.4, 4, 4, 4, 4.8)
        s.lineTo(4, 12)
        s.cubicTo(4, 12.6, 4.3, 13, 4.8, 13)
    elif name == "trash":
        s.moveTo(4, 6)
        s.lineTo(16, 6)
        s.moveTo(8, 6)
        s.lineTo(8.6, 3.8)
        s.lineTo(11.4, 3.8)
        s.lineTo(12, 6)
        s.moveTo(5.6, 6)
        s.lineTo(6.6, 16.2)
        s.lineTo(13.4, 16.2)
        s.lineTo(14.4, 6)
    elif name == "spark":
        f.moveTo(10, 3)
        f.cubicTo(10.6, 7.6, 12.4, 9.4, 17, 10)
        f.cubicTo(12.4, 10.6, 10.6, 12.4, 10, 17)
        f.cubicTo(9.4, 12.4, 7.6, 10.6, 3, 10)
        f.cubicTo(7.6, 9.4, 9.4, 7.6, 10, 3)
    elif name == "theme":
        s.addEllipse(QPointF(10, 10), 6.6, 6.6)
        f.moveTo(10, 3.4)
        f.arcTo(QRectF(3.4, 3.4, 13.2, 13.2), 90, 180)
        f.closeSubpath()
    elif name == "persona":
        s.addEllipse(QPointF(10, 10), 7, 7)
        s.moveTo(7, 11.8)
        s.cubicTo(8.4, 13.6, 11.6, 13.6, 13, 11.8)
        f.addEllipse(QPointF(7.6, 8.4), 1, 1)
        f.addEllipse(QPointF(12.4, 8.4), 1, 1)
    elif name == "refresh":
        s.arcMoveTo(QRectF(4, 4, 12, 12), 40)
        s.arcTo(QRectF(4, 4, 12, 12), 40, 290)
        s.moveTo(14.8, 3.6)
        s.lineTo(14.6, 7.4)
        s.lineTo(10.9, 6.8)
    elif name == "check":
        s.moveTo(5, 10.4)
        s.lineTo(8.6, 14)
        s.lineTo(15.2, 6.4)
    elif name == "teach":
        # Open book with a bookmark line: distinct from Memory and Activity.
        s.moveTo(10, 5.2)
        s.cubicTo(8.2, 4.2, 5.2, 4.2, 3.6, 5.2)
        s.lineTo(3.6, 15.2)
        s.cubicTo(5.2, 14.2, 8.2, 14.2, 10, 15.2)
        s.cubicTo(11.8, 14.2, 14.8, 14.2, 16.4, 15.2)
        s.lineTo(16.4, 5.2)
        s.cubicTo(14.8, 4.2, 11.8, 4.2, 10, 5.2)
        s.moveTo(10, 5.2)
        s.lineTo(10, 15.2)
    elif name == "cube":
        # Isometric block for Minecraft.
        s.moveTo(10, 3.2)
        s.lineTo(16, 6.6)
        s.lineTo(16, 13.4)
        s.lineTo(10, 16.8)
        s.lineTo(4, 13.4)
        s.lineTo(4, 6.6)
        s.closeSubpath()
        s.moveTo(4, 6.6)
        s.lineTo(10, 10)
        s.lineTo(16, 6.6)
        s.moveTo(10, 10)
        s.lineTo(10, 16.8)
    elif name == "bench":
        # Target / benchmark ring.
        s.addEllipse(QPointF(10, 10), 6.6, 6.6)
        s.addEllipse(QPointF(10, 10), 3.4, 3.4)
        f.addEllipse(QPointF(10, 10), 1.2, 1.2)
    elif name == "wrench":
        # Shield with check for tool diagnostics.
        s.moveTo(10, 3.2)
        s.lineTo(15.8, 5.6)
        s.lineTo(15.8, 10.2)
        s.cubicTo(15.8, 13.6, 13.2, 15.8, 10, 17)
        s.cubicTo(6.8, 15.8, 4.2, 13.6, 4.2, 10.2)
        s.lineTo(4.2, 5.6)
        s.closeSubpath()
        s.moveTo(7.4, 10.2)
        s.lineTo(9.2, 12)
        s.lineTo(12.8, 8.2)
    elif name in ("minimize", "maximize", "close"):
        if name == "minimize":
            s.moveTo(5.5, 10.5)
            s.lineTo(14.5, 10.5)
        elif name == "maximize":
            s.addRoundedRect(QRectF(5.5, 5.5, 9, 9), 1.8, 1.8)
        else:
            s.moveTo(6, 6)
            s.lineTo(14, 14)
            s.moveTo(14, 6)
            s.lineTo(6, 14)
    else:
        raise KeyError(name)
    return s, f


@lru_cache(maxsize=256)
def pixmap(name: str, color: str, size: int = 20, dpr: float = 1.0) -> QPixmap:
    pix = QPixmap(round(size * dpr), round(size * dpr))
    pix.setDevicePixelRatio(dpr)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 20, size / 20)
    stroke, fill = _path(name)
    pen = QPen(QColor(color), STROKE, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(stroke)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    painter.drawPath(fill)
    painter.end()
    return pix


def icon(name: str, color: str, size: int = 20, dpr: float = 1.0) -> QIcon:
    return QIcon(pixmap(name, color, size, dpr))
