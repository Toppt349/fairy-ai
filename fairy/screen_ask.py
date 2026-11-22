"""Ask about what is on the screen: take a picture of it and keep it only until the answer is in.

The picture is written to a temporary file so the ordinary attachment path can read it, and the
file is deleted as soon as the question is answered, the chip is removed, or Fairy closes.
"""

import tempfile
import time
from pathlib import Path

from PySide6.QtGui import QCursor, QGuiApplication, QImage

FOLDER = Path(tempfile.gettempdir()) / "fairy-ai-screens"
PREFIX = "screen-"
MAX_AGE = 3600  # Pictures left behind by a crash are removed after an hour


def screen_under_cursor():
    """The screen the mouse is on (the one the user is looking at), else the main one."""
    return QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()


def grab(screen=None) -> QImage | None:
    screen = screen or screen_under_cursor()
    if screen is None:
        return None
    image = screen.grabWindow(0).toImage()
    return None if image.isNull() else image


def save(image: QImage) -> Path | None:
    """Write the picture as a JPEG in the temporary folder; None when it cannot be saved."""
    try:
        FOLDER.mkdir(parents=True, exist_ok=True)
        path = FOLDER / f"{PREFIX}{time.strftime('%H%M%S')}-{time.monotonic_ns() % 10**6}.jpg"
    except OSError:
        return None
    return (
        path
        if image.convertToFormat(QImage.Format.Format_RGB32).save(str(path), "JPEG", 88)
        else None
    )


def discard(path) -> None:
    try:
        Path(path).unlink(missing_ok=True)
    except OSError:
        pass


def sweep() -> None:
    """Delete old screen pictures that an earlier run did not get to remove."""
    try:
        for path in FOLDER.glob(PREFIX + "*.jpg"):
            if time.time() - path.stat().st_mtime > MAX_AGE:
                discard(path)
    except OSError:
        pass
