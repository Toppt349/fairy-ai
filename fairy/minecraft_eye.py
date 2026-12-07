"""Hands the layers of the user's original eye to the Minecraft mod, which draws and animates them in the game.

The pictures stay on this computer, in the Fairy data folder; the mod reads them from there and nothing is copied into the mod.
"""

import json
from pathlib import Path

from .eye_motion import CENTER, GLINT, GLINT_RADIUS, IRIS_RADIUS, PUPIL_RADIUS, split_layers
from .mascot import eye_image
from .minecraft_mod import folder

NAMES = ("outer", "iris", "pupil", "glint", "glow")


def backed(outer, size: int):
    """The ring with a dark disc behind its hole, so the game world never shows through the eye (the layers are not exact)."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QPainter, QPixmap

    out = QPixmap(outer.size())
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(4, 20, 66))
    radius = (IRIS_RADIUS + 0.05) * size
    painter.drawEllipse(
        QPointF(CENTER[0] * outer.width(), CENTER[1] * outer.height()), radius, radius
    )
    painter.drawPixmap(0, 0, outer)
    painter.end()
    return out


def export(directory: Path | None = None, size: int = 104) -> bool:
    """Write the five layers (square, same size, registered on each other) and their measurements. False without the artwork."""
    from PySide6.QtCore import Qt

    source = eye_image()
    if source.isNull():
        return False
    layers = split_layers(source.scaledToWidth(size, Qt.TransformationMode.SmoothTransformation))
    layers = (backed(layers[0], size), *layers[1:])
    target = (directory or folder()) / "eye"
    target.mkdir(parents=True, exist_ok=True)
    for name, layer in zip(NAMES, layers, strict=True):
        if not layer.save(str(target / f"{name}.png"), "PNG"):
            return False
    measures = {"size": size, "center": CENTER, "glint": GLINT, "iris_radius": IRIS_RADIUS}
    measures.update(pupil_radius=PUPIL_RADIUS, glint_radius=GLINT_RADIUS)
    (target / "eye.json").write_text(json.dumps(measures), encoding="utf-8")
    return True
