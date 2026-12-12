"""Small animations for the Dynamic Island: 2.5D blocks for thinking and working, sound bars for music.

Everything is drawn with QPainter as isometric blocks (a lit top, a lighter left side, a darker right side,
and a soft shadow on the "floor") so the shapes read as solid and have depth, with no image files and no
3D library (the bars take their colours from the song's cover). `t` is time in seconds; the same `t` always draws the same picture, so a still frame is easy to
test, and reduced motion simply draws one fixed `t`.
"""

from math import cos, pi, sin

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

DX = 0.866  # Isometric: a unit edge goes 0.866 across and 0.5 down
DY = 0.5


def shade(color: QColor, factor: float, alpha: int = 255) -> QColor:
    """The colour lighter (factor > 1) or darker (factor < 1), keeping its hue."""
    result = QColor(color)
    h, s, v, _ = result.getHsvF()
    v = min(1.0, v * factor)
    if factor > 1:
        s = max(0.0, s * (1 - (factor - 1) * 0.6))
    result.setHsvF(max(h, 0.0), min(1.0, s), v, 1.0)
    result.setAlpha(alpha)
    return result


def shadow(painter: QPainter, x: float, floor: float, edge: float, lift: float) -> None:
    """A soft oval on the floor; the higher the block, the smaller and fainter it is."""
    strength = max(0.0, 1.0 - lift / (edge * 3.2))
    painter.setPen(Qt.PenStyle.NoPen)
    ink = QColor(0, 0, 0, round(70 * strength))
    painter.setBrush(ink)
    rx, ry = edge * DX * (0.7 + 0.5 * strength), edge * DY * (0.7 + 0.5 * strength)
    painter.drawEllipse(QRectF(x - rx, floor + edge * DY - ry * 0.6, 2 * rx, 2 * ry))


def block(
    painter: QPainter,
    x: float,
    floor: float,
    edge: float,
    height: float,
    color: QColor,
    lift: float = 0,
) -> None:
    """One isometric block standing on (x, floor) with the given height, `lift` above the floor."""
    dx, dy = edge * DX, edge * DY
    base = floor - lift
    top = base - height
    top_face = QPainterPath()
    top_face.moveTo(x, top - dy)
    top_face.lineTo(x + dx, top)
    top_face.lineTo(x, top + dy)
    top_face.lineTo(x - dx, top)
    top_face.closeSubpath()
    left = QPainterPath()
    left.moveTo(x - dx, top)
    left.lineTo(x, top + dy)
    left.lineTo(x, base + dy)
    left.lineTo(x - dx, base)
    left.closeSubpath()
    right = QPainterPath()
    right.moveTo(x + dx, top)
    right.lineTo(x, top + dy)
    right.lineTo(x, base + dy)
    right.lineTo(x + dx, base)
    right.closeSubpath()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(shade(color, 0.74))
    painter.drawPath(left)
    painter.setBrush(shade(color, 0.52))
    painter.drawPath(right)
    painter.setBrush(shade(color, 1.18))
    painter.drawPath(top_face)
    edge_light = QColor(255, 255, 255, 70)
    painter.setPen(QPen(edge_light, 0.6))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(top_face)


def wave(t: float, phase: float) -> float:
    """0..1, smooth, eases at both ends."""
    return 0.5 - 0.5 * cos(t * 2 * pi + phase)


def paint_thinking(painter: QPainter, rect: QRectF, t: float, colors) -> None:
    """Three blocks that rise and fall one after another, like a thought passing through."""
    edge = 6.2
    floor = rect.bottom() - 9
    tones = (QColor(colors.accent), QColor(colors.violet), QColor(colors.accent))
    stand = []
    for index in range(3):
        x = rect.center().x() + (index - 1) * edge * DX * 1.9
        raised = wave(t / 1.5, -index * 1.15)
        stand.append((x, 6.5 * raised, 4.5 + 4.5 * raised, tones[index]))
    for x, lift, _, _ in stand:  # Shadows first, so no block is covered by another block's shadow
        shadow(painter, x, floor, edge, lift)
    for x, lift, height, tone in stand:
        block(painter, x, floor, edge, height, tone, lift)


def paint_working(painter: QPainter, rect: QRectF, t: float, colors) -> None:
    """A 2 by 2 floor of blocks that lift in turn around the square, like a loader that is busy."""
    edge, gap = 5.3, 1.16
    centre = QPointF(rect.center().x(), rect.bottom() - 15)
    cells = ((0, 0), (1, 0), (1, 1), (0, 1))  # The order the lift travels in
    cycle = (t / 1.6) % 1.0 * 4
    tones = (QColor(colors.accent), QColor(colors.violet))
    stand = []
    for slot in sorted(range(4), key=lambda s: cells[s][0] + cells[s][1]):  # Far blocks first
        i, j = cells[slot]
        x = centre.x() + (i - j) * edge * DX * gap
        floor = centre.y() + (i + j - 1) * edge * DY * gap
        distance = (cycle - slot) % 4
        raised = max(0.0, 1.0 - min(distance, 4 - distance) / 1.25)
        raised = raised * raised * (3 - 2 * raised)
        stand.append((x, floor, 5.0 * raised, tones[(i + j) % 2]))
    for x, floor, lift, _ in stand:
        shadow(painter, x, floor, edge, lift)
    for x, floor, lift, tone in stand:
        block(painter, x, floor, edge, 3.4, tone, lift)


def cover_tones(cover: QImage | None, colors, count: int) -> list[QColor]:
    """One colour per bar, left to right across the cover; the theme's two colours without a picture."""
    if cover is None or cover.isNull():
        return [QColor(colors.accent if i % 2 == 0 else colors.violet) for i in range(count)]
    strip = cover.scaled(
        count, 1, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
    )
    tones = []
    for i in range(count):
        h, s, v, _ = strip.pixelColor(i, 0).getHsvF()
        tones.append(QColor.fromHsvF(max(h, 0.0), s, max(v, 0.75)))  # A dark cover still shows
    return tones


def paint_music(
    painter: QPainter, rect: QRectF, t: float, colors, cover: QImage | None = None, levels: list[float] | None = None
) -> None:
    """Five sound bars coloured from the song's cover. `levels` (0..1 each, bass to treble) are what plays now;
    without them they dance to an unseen beat."""
    width, gap, count = 4.0, 3.0, 5
    left = rect.center().x() - (count * width + (count - 1) * gap) / 2
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    for index, tone in enumerate(cover_tones(cover, colors, count)):
        beat = (
            0.5 * sin(t * 6.1 + index * 1.7)
            + 0.3 * sin(t * 9.7 + index * 0.9 + 1.3)
            + 0.2 * sin(t * 3.3 + index * 2.4)
        )
        height = 6 + 18 * (0.5 + 0.5 * beat) if levels is None else 3 + 23 * levels[index]
        painter.setBrush(tone)
        bar = QRectF(left + index * (width + gap), rect.center().y() - height / 2, width, height)
        painter.drawRoundedRect(bar, width / 2, width / 2)
    painter.restore()


MODES = {"thinking": paint_thinking, "working": paint_working, "music": paint_music}
