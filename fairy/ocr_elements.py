"""Qt-free Windows OCR fallback elements for non-UIA windows (canvas, Electron, games, custom UIs).

When UI Automation / Freefall finds fewer than 3 clickable controls on a window, this helper
reads visible text lines + bounding boxes from a local screenshot using Windows' built-in WinRT
OCR (100% offline, no network) and converts them into clickable `Element` items.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass


@dataclass(frozen=True)
class OcrBox:
    """One recognized text line and its bounding box in image pixels."""

    text: str
    x: int
    y: int
    width: int
    height: int


def available() -> bool:
    """True when Windows WinRT OCR bindings are installed."""
    try:
        from winrt.windows.media.ocr import OcrEngine  # noqa: F401
    except ImportError:
        return False
    return True


def lines_to_elements(
    lines: list[OcrBox],
    *,
    element_cls,
    existing=(),
    limit: int = 24,
    offset: tuple[int, int] = (0, 0),
):
    """Convert OCR text boxes into deduplicated clickable `Element(x, y, 'ocr', text)` items."""
    ox, oy = offset
    out = []
    seen: list[tuple[int, int]] = [(int(e.x), int(e.y)) for e in existing]
    for box in lines:
        text = " ".join((box.text or "").split())[:48]
        if len(text) < 2 or box.width <= 0 or box.height <= 0:
            continue
        cx = int(ox + box.x + box.width // 2)
        cy = int(oy + box.y + box.height // 2)
        if any(abs(cx - sx) <= 24 and abs(cy - sy) <= 24 for sx, sy in seen):
            continue
        seen.append((cx, cy))
        out.append(element_cls(cx, cy, "ocr", text))
        if len(out) >= limit:
            break
    return out


async def read_png_boxes(png: bytes, language: str = "en-US") -> list[OcrBox]:
    """Decode PNG bytes with Windows WinRT OCR (Qt-free, offline) and return bounding boxes."""
    if not png:
        return []
    try:
        from winrt.windows.globalization import Language
        from winrt.windows.graphics.imaging import BitmapDecoder
        from winrt.windows.media.ocr import OcrEngine
        from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream
    except ImportError:
        return []

    engine = None
    for tag in (language, "en-US", "th-TH"):
        try:
            lang = Language(tag)
            if OcrEngine.is_language_supported(lang):
                engine = OcrEngine.try_create_from_language(lang)
                if engine is not None:
                    break
        except Exception:  # noqa: BLE001
            continue
    if engine is None:
        engine = OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        return []

    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream)
    writer.write_bytes(png)
    await writer.store_async()
    await writer.flush_async()
    writer.detach_stream()
    stream.seek(0)
    decoder = await BitmapDecoder.create_async(stream)
    bitmap = await decoder.get_software_bitmap_async()
    result = await engine.recognize_async(bitmap)
    boxes: list[OcrBox] = []
    for line in result.lines:
        words = list(line.words)
        if not words:
            continue
        left = min(w.bounding_rect.x for w in words)
        top = min(w.bounding_rect.y for w in words)
        right = max(w.bounding_rect.x + w.bounding_rect.width for w in words)
        bottom = max(w.bounding_rect.y + w.bounding_rect.height for w in words)
        text = (line.text or "").strip()
        if text:
            boxes.append(OcrBox(text, round(left), round(top), round(right - left), round(bottom - top)))
    return boxes


async def scan_png_elements(
    png: bytes,
    *,
    element_cls,
    existing=(),
    language: str = "en-US",
    limit: int = 24,
    offset: tuple[int, int] = (0, 0),
    timeout_s: float = 1.2,
):
    """Run bounded local OCR on `png` and return synthetic `ocr` Elements (never raises)."""
    if not png:
        return []
    try:
        async with asyncio.timeout(timeout_s):
            boxes = await read_png_boxes(png, language=language)
        return lines_to_elements(
            boxes, element_cls=element_cls, existing=existing, limit=limit, offset=offset
        )
    except Exception:  # noqa: BLE001
        return []
