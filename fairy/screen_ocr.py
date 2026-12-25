"""Read the text on a screen picture, with where each line is, using the OCR built into Windows.

Windows' own recogniser runs on the PC with no network and no model download. It reads the
languages that Windows has an OCR pack for (English is usually there; others can be added in
Windows Settings under Language). Nothing here talks to the internet.
"""

import asyncio
from dataclasses import dataclass

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage


@dataclass(frozen=True)
class Line:
    """One line of text on the screen picture and the box it sits in, in picture pixels."""

    text: str
    x: int
    y: int
    width: int
    height: int


class OcrUnavailable(Exception):
    """Windows has no OCR for this language (or the OCR parts are not installed)."""


def available_languages() -> list[str]:
    try:
        from winrt.windows.media.ocr import OcrEngine
    except ImportError:
        return []
    return [language.language_tag for language in OcrEngine.available_recognizer_languages]


def make_engine(language: str):
    from winrt.windows.globalization import Language
    from winrt.windows.media.ocr import OcrEngine

    if OcrEngine.is_language_supported(Language(language)):
        return OcrEngine.try_create_from_language(Language(language))
    return None


def picture_bytes(image: QImage) -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "BMP")  # Packing it as a PNG took ten times as long as reading the text
    return bytes(buffer.data())


async def read_lines(image: QImage, language: str = "en-US") -> list[Line]:
    """The lines of text in an image, top to bottom. Raises OcrUnavailable when Windows cannot read it."""
    return (await recognize(image, language))[0]


async def recognize(image: QImage, language: str = "en-US") -> tuple[list[Line], float]:
    """(lines, how far the text is turned clockwise in degrees). The boxes are those of the text turned straight."""
    try:
        from winrt.windows.graphics.imaging import BitmapDecoder
        from winrt.windows.media.ocr import OcrEngine
        from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream
    except ImportError as error:
        raise OcrUnavailable("ocr_parts") from error
    engine = make_engine(language)
    if engine is None:
        raise OcrUnavailable("ocr_language")
    if max(image.width(), image.height()) > OcrEngine.max_image_dimension:
        scale = OcrEngine.max_image_dimension / max(image.width(), image.height())
        image = image.scaled(round(image.width() * scale), round(image.height() * scale))
    else:
        scale = 1.0
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream)
    writer.write_bytes(picture_bytes(image))
    await writer.store_async()
    await writer.flush_async()
    writer.detach_stream()
    stream.seek(0)
    decoder = await BitmapDecoder.create_async(stream)
    bitmap = await decoder.get_software_bitmap_async()
    result = await engine.recognize_async(bitmap)
    lines = []
    for line in result.lines:
        words = list(line.words)
        if not words:
            continue
        left = min(word.bounding_rect.x for word in words)
        top = min(word.bounding_rect.y for word in words)
        right = max(word.bounding_rect.x + word.bounding_rect.width for word in words)
        bottom = max(word.bounding_rect.y + word.bounding_rect.height for word in words)
        text = line.text.strip()
        if text:
            lines.append(
                Line(
                    text,
                    round(left / scale),
                    round(top / scale),
                    round((right - left) / scale),
                    round((bottom - top) / scale),
                )
            )
    return lines, result.text_angle or 0.0


def read(image: QImage, language: str = "en-US") -> list[Line]:
    """read_lines for code that is not async."""
    return asyncio.run(read_lines(image, language))
