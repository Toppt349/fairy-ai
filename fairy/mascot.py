"""Local user-provided mascot artwork shared by native surfaces."""

import os
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QImageReader, QPixmap


@lru_cache(maxsize=1)
def eye_image() -> QPixmap:
    path = Path(os.environ.get("LOCALAPPDATA", "")) / "Fairy AI" / "fairy-eye.png"
    reader = QImageReader(str(path))
    size = reader.size()
    if not size.isValid():
        return QPixmap()
    reader.setScaledSize(size.scaled(400, 400, Qt.AspectRatioMode.KeepAspectRatio))
    return QPixmap.fromImage(reader.read())


def app_icon() -> QIcon:
    """The user's eye picture; on a PC without one, Fairy's own icon: the tray must never be blank."""
    if eye_image().isNull():
        return QIcon(str(Path(__file__).parent / "assets" / "phone-512.png"))
    return QIcon(eye_image())
