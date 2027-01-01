"""Local user-provided mascot artwork shared by native surfaces."""

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QIcon, QImageReader, QPainter, QPixmap

from . import paths

# The builder's own picture, packed by tools/build_installer.py so another PC shows the same eye. Never in Git.
SHIPPED = Path(__file__).resolve().parent.parent / "fairy-eye.png"


@lru_cache(maxsize=1)
def eye_image() -> QPixmap:
    for path in (paths.data_dir() / "fairy-eye.png", SHIPPED, SHIPPED.parent / "site" / "eye.webp"):
        reader = QImageReader(str(path))
        size = reader.size()
        if size.isValid():
            reader.setScaledSize(size.scaled(400, 400, Qt.AspectRatioMode.KeepAspectRatio))
            return QPixmap.fromImage(reader.read())
    return own_eye()


def own_eye(size: int = 400) -> QPixmap:
    """Fairy's own drawn eye, for a PC that has no picture of the user's. Same places as `eye_motion` expects."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    center = QPointF(0.491 * size, 0.492 * size)
    for radius, color in (
        (0.485, "#2a6f95"), (0.455, "#0b2a91"), (0.435, "#1246d8"), (0.270, "#f4fbff"),
        (0.215, "#2aa8ff"), (0.093, "#05122e"),
    ):  # fmt: skip
        p.setBrush(QColor(color))
        p.drawEllipse(center, radius * size, radius * size)
    p.setBrush(QColor("white"))
    p.drawEllipse(QPointF(0.577 * size, 0.614 * size), 0.065 * size, 0.065 * size)
    p.end()
    return pix


def app_icon() -> QIcon:
    return QIcon(eye_image())
