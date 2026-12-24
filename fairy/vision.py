"""Screenshots for models that can see: a small JPEG with a labelled grid for pointing."""

import base64
import binascii
import re

MAX_WIDTH = 1280
QUALITY = 64
MAX_BYTES = 1_500_000
CELL = re.compile(r"^\s*([A-Za-z])\s*(\d{1,2})\s*$")


def grid_size(width, height):
    """Columns and rows of the pointing grid: roughly square cells."""
    columns = 10 if width >= 900 else 6
    return columns, max(2, round(columns * height / max(1, width)))


def cell_box(cell, width, height):
    """(left, top, right, bottom) in image pixels of a cell such as "C4", or None."""
    match = CELL.match(cell) if isinstance(cell, str) else None
    if not match:
        return None
    columns, rows = grid_size(width, height)
    column, row = ord(match[1].upper()) - 65, int(match[2]) - 1
    if not (0 <= column < columns and 0 <= row < rows):
        return None
    return (
        round(column * width / columns),
        round(row * height / rows),
        round((column + 1) * width / columns),
        round((row + 1) * height / rows),
    )


def draw_grid(image):
    """Thin lines with a small label in each cell's corner, readable on light and dark."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QPainter, QPen

    columns, rows = grid_size(image.width(), image.height())
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    cell_width, cell_height = image.width() / columns, image.height() / rows
    for pen in (QPen(QColor(0, 0, 0, 110), 3), QPen(QColor(255, 255, 255, 170), 1)):
        painter.setPen(pen)
        for column in range(1, columns):
            painter.drawLine(
                round(column * cell_width), 0, round(column * cell_width), image.height()
            )
        for row in range(1, rows):
            painter.drawLine(0, round(row * cell_height), image.width(), round(row * cell_height))
    font = QFont("Segoe UI")
    font.setPixelSize(max(11, min(18, round(cell_height / 7))))
    font.setBold(True)
    painter.setFont(font)
    for row in range(rows):
        for column in range(columns):
            name = f"{chr(65 + column)}{row + 1}"
            box = QRectF(column * cell_width + 3, row * cell_height + 2, 40, font.pixelSize() + 6)
            painter.setPen(QColor(0, 0, 0, 230))
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                painter.drawText(box.translated(dx, dy), Qt.AlignmentFlag.AlignLeft, name)
            painter.setPen(QColor(255, 235, 90, 255))
            painter.drawText(box, Qt.AlignmentFlag.AlignLeft, name)
    painter.end()


def draw_marks(image, marks, bounds):
    """Draw compact Set-of-Mark (SoM) numbered badges [1], [2]... at interactive control centers."""
    if not marks or not bounds:
        return
    left, top, right, bottom = bounds
    span_x = max(1, right - left)
    span_y = max(1, bottom - top)

    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    font = QFont("Segoe UI")
    font.setPixelSize(11)
    font.setBold(True)
    painter.setFont(font)

    placed: list[tuple[float, float]] = []
    w, h = image.width(), image.height()
    for number, x, y in marks[:35]:
        px = (x - left) * w / span_x
        py = (y - top) * h / span_y
        if not (0 <= px <= w and 0 <= py <= h):
            continue
        # Skip marks that would stack directly on top of an earlier badge
        if any(abs(px - ox) < 20 and abs(py - oy) < 16 for ox, oy in placed):
            continue
        placed.append((px, py))
        label = str(number)
        bw = 16 if len(label) == 1 else 22
        bh = 15
        bx = max(2.0, min(w - bw - 2.0, px - bw / 2))
        by = max(2.0, min(h - bh - 2.0, py - bh / 2))
        rect = QRectF(bx, by, bw, bh)
        painter.setPen(QPen(QColor(255, 255, 255, 240), 1.2))
        painter.setBrush(QBrush(QColor(215, 38, 56, 225)))
        painter.drawRoundedRect(rect, 3.5, 3.5)
        painter.setPen(QColor(255, 255, 255, 255))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)
    painter.end()


def draw_last_click(image, last_point, bounds):
    """Draw a high-contrast green target ring + crosshair showing where the previous click landed."""
    if not last_point or not bounds or len(last_point) < 2:
        return
    left, top, right, bottom = bounds
    span_x = max(1, right - left)
    span_y = max(1, bottom - top)
    w, h = image.width(), image.height()
    px = (last_point[0] - left) * w / span_x
    py = (last_point[1] - top) * h / span_y
    if not (0 <= px <= w and 0 <= py <= h):
        return

    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QPainter, QPen

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    center = QPointF(px, py)
    # Dark outer halo + bright green inner ring so it stands out on both light and dark UIs
    for pen in (QPen(QColor(0, 0, 0, 220), 4.5), QPen(QColor(0, 230, 118, 255), 2.5)):
        painter.setPen(pen)
        painter.drawEllipse(center, 11.0, 11.0)
        painter.drawLine(QPointF(px - 16, py), QPointF(px - 5, py))
        painter.drawLine(QPointF(px + 5, py), QPointF(px + 16, py))
        painter.drawLine(QPointF(px, py - 16), QPointF(px, py - 5))
        painter.drawLine(QPointF(px, py + 5), QPointF(px, py + 16))
    painter.end()


def screenshot_jpeg(result, *, grid=False, min_width=0, marks=(), bounds=None, last_point=None):
    """(jpeg bytes, width, height) from a Freefall Screenshot result, or None.

    grid draws the labelled pointing grid; marks draws Set-of-Mark [id] badges;
    last_point draws a green target ring at the previous click;
    min_width enlarges a small zoomed capture.
    """
    from PySide6.QtCore import QBuffer, QIODevice, Qt
    from PySide6.QtGui import QGuiApplication, QImage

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
            image = image.scaledToWidth(MAX_WIDTH, Qt.TransformationMode.SmoothTransformation)
        elif image.width() < min_width:
            image = image.scaledToWidth(min_width, Qt.TransformationMode.SmoothTransformation)
        if (grid or marks or last_point) and QGuiApplication.instance() is not None:  # Text needs the font database
            image = image.convertToFormat(QImage.Format.Format_RGB32)
            if grid:
                draw_grid(image)
            if marks and bounds:
                draw_marks(image, marks, bounds)
            if last_point and bounds:
                draw_last_click(image, last_point, bounds)
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "JPEG", QUALITY)
        data = bytes(buffer.data())
        return (data, image.width(), image.height()) if 0 < len(data) <= MAX_BYTES else None
    return None
