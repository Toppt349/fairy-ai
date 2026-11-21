"""Screenshots for models that can see: shrink a PNG to a small JPEG."""

import base64
import binascii

MAX_WIDTH = 1920
QUALITY = 72
MAX_BYTES = 1_500_000


def screenshot_jpeg(result):
    """(jpeg bytes, width, height) from a Windows-MCP Screenshot result, or None."""
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QImage

    for block in result.get("content", ()):
        if block.get("type") != "image" or block.get("mimeType") not in {"image/png", "image/jpeg"}:
            continue
        try:
            raw = base64.b64decode(block.get("data", ""), validate=True)
        except (binascii.Error, TypeError):
            return None
        image = QImage.fromData(raw)
        if image.isNull():
            return None
        if image.width() > MAX_WIDTH:
            image = image.scaledToWidth(MAX_WIDTH)
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "JPEG", QUALITY)
        data = bytes(buffer.data())
        return (data, image.width(), image.height()) if 0 < len(data) <= MAX_BYTES else None
    return None
