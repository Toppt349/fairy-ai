"""Geometry and local evidence shared by Drive providers. No input injection."""

import asyncio
import math
import re
from io import BytesIO

from PIL import Image, ImageChops

from .. import ocr_elements
from ..agent import SECRET, Element
from .core.act.mapping import Mapping

INTERACTIVE_ROLES = {
    "button",
    "edit",
    "menu item",
    "hyperlink",
    "link",
    "tab item",
    "check box",
    "combo box",
    "radio button",
    "list item",
}


def bounded_hits(elements, xy):
    return hits((e for e in elements if e.bounds and e.role in INTERACTIVE_ROLES), xy)


def hits(items, xy):
    """Use half-open physical rectangles. Never enlarge a small button into a neighbour."""
    x, y = xy
    result = []
    for item in items:
        if item.bounds:
            left, top, right, bottom = item.bounds
            if not (left <= x < right and top <= y < bottom):
                continue
            # Avoid pulling a caret, a large list row or a canvas to its centre.
            if (
                item.role
                not in {
                    "button",
                    "menu item",
                    "tab item",
                    "hyperlink",
                    "link",
                    "radio button",
                    "check box",
                }
                or right - left > 480
                or bottom - top > 160
            ):
                if max(abs(x - item.x), abs(y - item.y)) > 4:
                    continue
        elif max(abs(x - item.x), abs(y - item.y)) > 4:
            continue
        result.append(item)
    return result


def closeup(x, y, width, height, frame, items):
    """Only spend an extra vision request on a downscaled, ungrounded click."""
    if (
        not frame.display
        or frame.display.width_pt <= frame.width
        or not (0 <= x < width and 0 <= y < height)
    ):
        return None
    px, py = int(x * frame.width / width), int(y * frame.height / height)
    xy = tuple(math.floor(v) for v in Mapping.for_frame(frame).to_global(px, py))
    if hits(items, xy):
        return None
    return dict(
        action="zoom",
        x=max(0, min(750, round(x * 1000 / width) - 125)),
        y=max(0, min(750, round(y * 1000 / height) - 125)),
        w=250,
        h=250,
    )


def changed_pixels(before, after, by=32):
    """How many pixels of two JPEG pictures differ by so many shades of 256; all of them when the size does."""
    if before == after:
        return 0
    with Image.open(BytesIO(before)) as first, Image.open(BytesIO(after)) as last:
        if first.size != last.size:
            return last.width * last.height
        diff = ImageChops.difference(first.convert("RGB"), last.convert("RGB"))
        return sum(diff.convert("L").histogram()[by:])


def same_patch(before, after, xy):
    """Ignore changes far from a click, such as a ticking taskbar clock."""
    if before.display != after.display or before.meta.get("foreground") != after.meta.get(
        "foreground"
    ):
        return False
    pos = Mapping.for_frame(before).to_shot(*xy)
    if pos is None or (before.width, before.height) != (after.width, after.height):
        return False
    if before.jpeg == after.jpeg:
        return True
    x, y = pos
    region = max(0, x - 32), max(0, y - 22), min(before.width, x + 33), min(before.height, y + 23)
    with Image.open(BytesIO(before.jpeg)) as first, Image.open(BytesIO(after.jpeg)) as last:
        diff = ImageChops.difference(
            first.crop(region).convert("RGB"), last.crop(region).convert("RGB")
        )
        return sum(diff.convert("L").histogram()[32:]) < 20


def language_of(text):
    return "th-TH" if re.search("[ก-๙]", text) else "en-US"


def readable(text):
    """Windows on this PC can read the writing of these words. Thai mostly needs a language pack."""
    try:
        from winrt.windows.globalization import Language
        from winrt.windows.media.ocr import OcrEngine

        return OcrEngine.is_language_supported(Language(language_of(text)))
    except (ImportError, OSError):
        return False


async def label_spots(image, label):
    """The middle, in pixels of the picture, of every line that is only this label, but for a sign or two around it."""
    data = BytesIO()
    image.convert("RGB").save(data, "BMP")
    try:
        async with asyncio.timeout(2):
            boxes = await ocr_elements.read_png_boxes(data.getvalue(), language_of(label))
    except Exception:  # noqa: BLE001 - no text reader: the picture goes to the pointing model
        return []
    wanted = re.sub(r"[\W_]", "", label.casefold())
    return [
        (box.x + box.width // 2, box.y + box.height // 2)
        for box in boxes if re.sub(r"[\W_]", "", box.text.casefold()) == wanted and wanted
    ]


async def ocr_hints(frame, goal, normalized):
    """WinRT BitmapDecoder accepts JPEG. Only echo labels already in the user's request."""
    if not ocr_elements.available():
        return []
    words = await ocr_elements.scan_png_elements(
        frame.jpeg, element_cls=Element, language=language_of(goal), limit=48, timeout_s=0.65
    )
    rows = []
    for word in words:
        if (
            word.name.casefold() not in goal.casefold()
            or SECRET.search(word.name)
            or not (0 <= word.x < frame.width and 0 <= word.y < frame.height)
        ):
            continue
        x, y = word.x, word.y
        if normalized:
            x, y = round(x * 1000 / frame.width), round(y * 1000 / frame.height)
        rows.append(f"OCR only {word.name!r} @({x},{y})")
    return rows[:8]
