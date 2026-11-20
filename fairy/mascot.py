"""Local user-provided mascot artwork shared by native surfaces."""

import os
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImageReader, QPixmap


@lru_cache(maxsize=1)
def eye_image() -> QPixmap:
    path = Path(os.environ.get("LOCALAPPDATA", "")) / "Fairy AI" / "fairy-eye.png"
    reader = QImageReader(str(path))
    size = reader.size()
    if not size.isValid():
        return QPixmap()
    reader.setScaledSize(size.scaled(400, 400, Qt.AspectRatioMode.KeepAspectRatio))
    return QPixmap.fromImage(reader.read())
