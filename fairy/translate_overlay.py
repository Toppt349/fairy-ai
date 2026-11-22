"""Draw a translation over the original text on the screen.

A window the size of the screen, transparent to the mouse, is laid over the screen picture that was
translated. For each line of text it fills the line's box with the colour of its surroundings, which
hides the original words, and writes the translation in the same place in the colour of the old ink.
A small bar offers "original" (show what was underneath for a moment) and "close". The picture is
a snapshot: if the page scrolls or changes, the overlay no longer matches, so close it.
"""

from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

FONT = "IBM Plex Sans Thai"
MIN_FONT = 9
SPREAD = 1.4  # A translation may run this much wider than its original if nothing is in the way
SECONDS = 180  # The overlay closes itself after this long


@dataclass
class Box:
    """One translated line: where it is (screen pixels), its words, and the colours around it."""

    x: int
    y: int
    width: int
    height: int
    text: str
    background: QColor
    ink: QColor

    @property
    def rect(self) -> QRect:
        return QRect(self.x, self.y, self.width, self.height)


def image_array(image: QImage) -> np.ndarray:
    """The picture as an array of (height, width, 4) bytes in blue, green, red, alpha order."""
    image = image.convertToFormat(QImage.Format.Format_ARGB32)
    pointer = image.constBits()
    flat = np.frombuffer(pointer, np.uint8, image.height() * image.bytesPerLine())
    # A copy: the array must not point into the picture's memory once the picture is gone.
    return np.array(flat.reshape(image.height(), image.bytesPerLine() // 4, 4)[:, : image.width()])


def sample_colors(pixels: np.ndarray, x: int, y: int, width: int, height: int):
    """(background, ink) for the text box: the colour just outside it, and the colour of its letters."""
    rows, columns = pixels.shape[:2]
    left, top = max(0, x), max(0, y)
    right, bottom = min(columns, x + width), min(rows, y + height)
    band = 3
    outside = []
    for strip in (
        pixels[max(0, top - band) : top, left:right],
        pixels[bottom : min(rows, bottom + band), left:right],
        pixels[top:bottom, max(0, left - band) : left],
        pixels[top:bottom, right : min(columns, right + band)],
    ):
        if strip.size:
            outside.append(strip.reshape(-1, 4))
    inside = pixels[top:bottom, left:right].reshape(-1, 4)
    if not inside.size:
        return QColor("#ffffff"), QColor("#111111")
    source = np.concatenate(outside) if outside else inside
    blue, green, red = (int(np.median(source[:, channel])) for channel in range(3))
    background = QColor(red, green, blue)
    colours = inside[:, :3].astype(int)
    distance = np.abs(colours - np.array([blue, green, red])).sum(axis=1)
    far = distance > 120
    if far.sum() >= 3:
        # The letters: the average of the pixels furthest from the background colour.
        picked = colours[np.argsort(distance)[-max(3, int(far.sum() * 0.3)) :]]
        mean = picked.mean(axis=0)
        ink = QColor(int(mean[2]), int(mean[1]), int(mean[0]))
    else:
        ink = QColor("#111111") if background.lightness() > 128 else QColor("#f2f2f2")
    # Never write in a colour that cannot be read on the background.
    if abs(ink.lightness() - background.lightness()) < 70:
        ink = QColor("#111111") if background.lightness() > 128 else QColor("#f5f5f5")
    return background, ink


def fit(text: str, width: int, height: int):
    """(font, lines): the largest font in which the text fits the space, wrapped to two lines if needed."""
    size = max(MIN_FONT, round(height * 0.88))
    while True:
        font = QFont(FONT)
        font.setPixelSize(size)
        metrics = QFontMetrics(font)
        if metrics.horizontalAdvance(text) <= width:
            return font, [text]
        if size <= MIN_FONT:
            break
        size -= 1
    font.setPixelSize(MIN_FONT)
    metrics = QFontMetrics(font)
    if height >= 2 * metrics.height() - 2:
        words, first = text.split(" "), ""
        for count in range(len(words), 0, -1):
            first = " ".join(words[:count])
            if metrics.horizontalAdvance(first) <= width:
                break
        rest = text[len(first) :].strip()
        return font, [first, metrics.elidedText(rest, Qt.TextElideMode.ElideRight, width)]
    return font, [metrics.elidedText(text, Qt.TextElideMode.ElideRight, width)]


def boxes_for(image: QImage, items, scale: float = 1.0) -> list[Box]:
    """Overlay boxes for (line, translation) pairs. `line` has x, y, width, height in picture pixels."""
    pixels = image_array(image)
    out = []
    for line, text in items:
        background, ink = sample_colors(pixels, line.x, line.y, line.width, line.height)
        out.append(
            Box(
                round(line.x / scale),
                round(line.y / scale),
                max(1, round(line.width / scale)),
                max(1, round(line.height / scale)),
                text,
                background,
                ink,
            )
        )
    return out


class Overlay(QWidget):
    """The window laid over the screen. It lets every click and key through to what is underneath."""

    def __init__(self, geometry: QRect, boxes: list[Box]):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setGeometry(geometry)
        self.boxes = boxes
        self.areas = [self.area(box) for box in boxes]

    def area(self, box: Box) -> QRect:
        """The space a box's translation may use: wider than the original only if nothing is beside it."""
        wanted = QRect(box.x, box.y, int(box.width * SPREAD), box.height)
        wanted.setRight(min(wanted.right(), self.width() - 4))
        for other in self.boxes:
            if (
                other is not box
                and wanted.intersects(other.rect)
                and other.x >= box.x + box.width * 0.5
            ):
                wanted.setRight(max(box.x + box.width, other.x - 4))
        return wanted

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        for box, area in zip(self.boxes, self.areas, strict=True):
            font, lines = fit(box.text, area.width() - 4, box.height)
            # Cover only what is needed: the old text's box, or the new words if they run longer.
            needed = max(box.width, QFontMetrics(font).horizontalAdvance(lines[0]) + 6)
            cover = QRect(area.x(), area.y(), min(area.width(), needed), area.height()).adjusted(
                -2, -2, 2, 2
            )
            painter.fillRect(cover, box.background)
            painter.setFont(font)
            painter.setPen(box.ink)
            height = QFontMetrics(font).height()
            top = area.y() + max(0, (box.height - height * len(lines)) // 2)
            for index, text in enumerate(lines):
                painter.drawText(
                    area.x() + 2, top + index * height + QFontMetrics(font).ascent(), text
                )
        painter.end()


class Bar(QWidget):
    """A small bar at the top of the screen: show the original for a moment, or close the translation."""

    def __init__(self, translation, colors, strings):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setObjectName("translateBar")
        self.setStyleSheet(
            f"#translateBar {{ background: {colors.surface}; border: 1px solid {colors.accent}; border-radius: 16px; }}"
            f"QPushButton {{ color: {colors.text}; background: transparent; border: 0; padding: 6px 14px;"
            f" border-radius: 12px; font-family: '{FONT}'; font-size: 13px; }}"
            f"QPushButton:hover {{ background: {colors.hover}; }}"
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(2)
        self.original = QPushButton(strings("translate_original"))
        self.original.setCheckable(True)
        self.original.toggled.connect(translation.show_original)
        self.close_button = QPushButton(strings("translate_close"))
        self.close_button.clicked.connect(translation.close)
        layout.addWidget(self.original)
        layout.addWidget(self.close_button)


class Translation:
    """The overlay and its bar, shown together and closed together."""

    def __init__(self, geometry: QRect, boxes: list[Box], colors, strings):
        self.overlay = Overlay(geometry, boxes)
        self.bar = Bar(self, colors, strings)
        self.timer = QTimer(singleShot=True, interval=SECONDS * 1000)
        self.timer.timeout.connect(self.close)
        self.finished = lambda: None
        self.geometry = geometry

    def show(self):
        self.overlay.show()
        self.bar.adjustSize()
        self.bar.move(self.geometry.center().x() - self.bar.width() // 2, self.geometry.top() + 14)
        self.bar.show()
        self.bar.raise_()
        self.timer.start()

    def show_original(self, on: bool):
        self.overlay.setVisible(not on)

    def close(self):
        self.timer.stop()
        self.overlay.close()
        self.bar.close()
        self.overlay.deleteLater()
        self.bar.deleteLater()
        self.finished()
