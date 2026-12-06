"""A pixel-hologram shimmer for the Dynamic Island's header: lit pixels that are brightest at the capsule's ends, twinkle slowly, and are
swept by one soft light now and then, with a rare glitch. The middle (where the words are) stays calm.

Drawn over the island's glass, clipped to its outline, and only over the header strip the caller passes: a few hundred small squares a frame.
"""

from math import exp, pi, sin

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter

CELL = 4  # One hologram pixel, in logical pixels
SWEEP_EVERY = 4.2  # Seconds from one sweep of light to the next
SWEEP_SPEED = 0.42  # Capsule widths per second
GLITCH_EVERY = 7.0  # Seconds between glitches
GLITCH_FOR = 0.12
INTENSITY = {
    "light": 0.5,
    "medium": 0.85,
    "full": 1.25,
}  # The setting's choices; anything else draws nothing


def cell_phase(column: int, row: int) -> float:
    """A fixed pseudo-random 0..1 for a cell: where it is in its twinkle. No random state, so a frame is repeatable."""
    return ((column * 73856093) ^ (row * 19349663)) % 1000 / 1000


def sweep_at(seconds: float) -> float:
    """Where the sweeping light is across the capsule (0 left .. 1 right), or -1 while it rests."""
    into = seconds % SWEEP_EVERY
    position = -0.25 + into * SWEEP_SPEED
    return position if position < 1.25 else -1.0


def glitches(rect: QRectF, seconds: float) -> list[QRectF]:
    """Two thin offset blocks for a moment every few seconds; none the rest of the time. Repeats exactly."""
    turn, into = divmod(seconds, GLITCH_EVERY)
    if into > GLITCH_FOR:
        return []
    seed = int(turn)
    blocks = []
    for index in range(2):
        top = rect.top() + ((seed * 37 + index * 53) % max(1, int(rect.height() // CELL))) * CELL
        left = rect.left() + ((seed * 29 + index * 71) % max(1, int(rect.width() * 0.7)))
        blocks.append(QRectF(left, top, 14 + (seed * 11 + index * 19) % 26, CELL))
    return blocks


def paint(
    painter: QPainter,
    shape,
    area: QRectF,
    ink: QColor,
    seconds: float,
    level: float,
    setting: str = "medium",
) -> None:
    """Draw the shimmer over `area` (inside `shape`) at strength `level` (0..1) in the chosen setting."""
    strength = level * INTENSITY.get(setting, 0.0)
    if strength <= 0.01 or area.width() < CELL or area.height() < CELL:
        return
    painter.save()
    painter.setClipPath(shape)
    painter.setClipRect(area, Qt.ClipOperation.IntersectClip)
    painter.setPen(Qt.PenStyle.NoPen)
    columns, rows = int(area.width() // CELL), int(area.height() // CELL)
    sweep = sweep_at(seconds)
    colour = QColor(ink)
    for row in range(rows):
        for column in range(columns):
            if (column * 7 + row * 13) % 5 == 0:  # A broken pattern, like a projected screen
                continue
            across = (column + 0.5) / columns
            ends = abs(2 * across - 1)
            weight = 0.12 + 0.88 * ends**1.6  # Calm in the middle, lit at the ends
            twinkle = 0.7 + 0.3 * sin(seconds * 1.5 + cell_phase(column, row) * 2 * pi)
            light = 0.55 * exp(-(((across - sweep) / 0.09) ** 2)) if sweep >= 0 else 0.0
            alpha = round(
                255 * min(1.0, strength * (0.2 * weight * twinkle + light * (0.4 + 0.6 * weight)))
            )
            if alpha < 3:
                continue
            colour.setAlpha(alpha)
            painter.fillRect(
                QRectF(
                    area.left() + column * CELL + 1, area.top() + row * CELL + 1, CELL - 2, CELL - 2
                ),
                colour,
            )
    flash = QColor(ink)
    flash.setAlpha(round(150 * min(1.0, strength)))
    for block in glitches(area, seconds):
        painter.fillRect(block, flash)
    painter.restore()
