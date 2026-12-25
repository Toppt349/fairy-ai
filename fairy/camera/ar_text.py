"""Text held up to the camera: find it, read it, and draw its translation over it.

The camera is watched until some words read the same twice, so nobody has to press a button at the right moment while
holding a box or a book up. That picture is then turned straight and cut to the text, and stays as a still: a webcam's
letters are small and shake too much to be read and translated again in every picture. It is not mirrored like the live
view, or the letters would be back to front. Everything here runs on this PC and nothing is saved.
"""

import asyncio
import math
import re
import time
from dataclasses import dataclass, replace

from PySide6.QtCore import QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import QFont, QFontMetricsF, QImage

from .. import screen_ocr, translating
from ..screen_translate import MAX_LINES, TranslateError, source_language
from ..thai_text import word_breaks
from ..translate_overlay import FONT
from .camera import opencv

SECONDS = 25  # Looks this long for readable text
PICTURES = 4  # Out of this many, the sharpest is read: a hand that holds something is never quite still
SAME = 0.5  # Two readings that share this much of their words are of a text that is held still
SPREAD = 1.8  # A single line's translation may run this much wider when nothing is beside it
SMALLEST = 13  # Pixels of the letters: a long translation gets more room rather than smaller letters than this
WRAP = int(Qt.TextFlag.TextWordWrap)  # Thai wraps at the invisible breaks of `word_breaks`


@dataclass(frozen=True)
class Block:
    """A sentence or a line on the picture, in picture pixels. `line` is the height of one of its lines."""

    text: str
    x: int
    y: int
    width: int
    height: int
    line: int


@dataclass(frozen=True)
class Seen:
    image: QImage
    blocks: list[Block]


def sharpness(frame) -> float:
    cv2 = opencv()
    return cv2.Laplacian(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()


def enlarge(frame):
    """Twice the size and a little sharper: Windows then reads letters half as high, and most of a soft picture."""
    cv2 = opencv()
    if frame.shape[1] < 2000:
        frame = cv2.resize(frame, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    return cv2.addWeighted(frame, 2.5, cv2.GaussianBlur(frame, (0, 0), 3), -1.5, 0)


def turned(frame, angle: float):
    """The picture turned `angle` degrees against the clock, with room for its corners."""
    cv2 = opencv()
    height, width = frame.shape[:2]
    cos, sin = abs(math.cos(math.radians(angle))), abs(math.sin(math.radians(angle)))
    size = (round(width * cos + height * sin), round(height * cos + width * sin))
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1.0)
    matrix[:, 2] += ((size[0] - width) / 2, (size[1] - height) / 2)
    return cv2.warpAffine(frame, matrix, size, borderMode=cv2.BORDER_REPLICATE)


def to_image(frame) -> QImage:
    height, width = frame.shape[:2]
    return QImage(frame.tobytes(), width, height, 3 * width, QImage.Format.Format_BGR888).copy()


def words(lines) -> set[str]:
    found = re.findall(r"[^\W\d_]+", " ".join(line.text for line in lines).casefold())
    return {word for word in found if len(word) > 2 or not word.isascii()}


def steady(before: set[str], now: set[str]) -> bool:
    return bool(now) and len(before & now) >= SAME * max(len(before), len(now))


async def read(picture, language: str, target: str):
    """(lines worth translating, how far the text is turned) for an enlarged picture."""
    lines, angle = await screen_ocr.recognize(to_image(picture), language)
    return [line for line in lines if translating.worth_translating(line.text, target)], angle


async def find(camera, target: str) -> Seen:
    """The first text that reads the same twice; when time is up, the most that could be read.
    Raises TranslateError when there was nothing, or Windows cannot read the language."""
    language = source_language(target)
    end = time.monotonic() + SECONDS
    before = best = (set(), None, [], 0.0)  # (its words, the picture, its lines, how far it is turned)
    try:
        while time.monotonic() < end:
            frames = []
            for _ in range(PICTURES):
                if (frame := camera.latest_frame(1.0)) is not None:
                    frames.append(frame)
                await asyncio.sleep(0.07)
            if not frames:
                continue  # Still opening
            picture = enlarge(max(frames, key=sharpness))
            lines, angle = await read(picture, language, target)
            now = (words(lines), picture, lines, angle)
            if steady(before[0], now[0]):
                best = max(before, now, key=lambda shot: len(shot[0]))
                break
            best = max(best, now, key=lambda shot: len(shot[0]))
            before = now
        found, picture, lines, angle = best
        if not found:
            raise TranslateError("nothing")
        if abs(angle) > 1:
            straight = turned(picture, angle)
            again, _ = await read(straight, language, target)
            if again:
                picture, lines = straight, again
    except screen_ocr.OcrUnavailable as error:
        raise TranslateError(str(error)) from error
    return cut(to_image(picture), sentences(lines[:MAX_LINES]))


def runs_on(above, below) -> bool:
    """Whether a line carries on the sentence of the line over it."""
    tall = max(above.height, below.height)
    gap = below.y - above.y - above.height
    shared = min(above.x + above.width, below.x + below.width) - max(above.x, below.x)
    return (
        (below.text[:1].islower() or above.text[-1:] in ",-&")
        and min(above.height, below.height) > 0.5 * tall
        and -0.5 * tall < gap < 1.1 * tall
        and shared > 0.5 * min(above.width, below.width)
    )


def sentences(lines) -> list[Block]:
    """The lines, with those of one sentence joined: half a sentence cannot be translated well."""
    groups = []
    for line in sorted(lines, key=lambda line: line.y):
        for group in reversed(groups):
            if runs_on(group[-1], line):
                group.append(line)
                break
        else:
            groups.append([line])
    blocks = []
    for group in groups:
        text = group[0].text
        for line in group[1:]:
            split = text.endswith("-") and line.text[:1].islower()
            text = text[:-1] + line.text if split else f"{text} {line.text}"
        x, y = min(line.x for line in group), min(line.y for line in group)
        right = max(line.x + line.width for line in group)
        bottom = max(line.y + line.height for line in group)
        blocks.append(
            Block(text, x, y, right - x, bottom - y, max(line.height for line in group))
        )
    return blocks


def cut(image: QImage, blocks: list[Block]) -> Seen:
    """The part of the picture that holds the text, so that small print fills the window."""
    space = 2 * max(block.line for block in blocks)
    box = QRectF()
    for block in blocks:
        box = box.united(QRectF(block.x, block.y, block.width, block.height))
    box.adjust(-space, -space, space, space)
    wide = max(0.0, image.width() * 0.3 - box.width()) / 2  # One word alone keeps its surroundings
    high = max(0.0, image.height() * 0.3 - box.height()) / 2
    box = box.adjusted(-wide, -high, wide, high).intersected(QRectF(image.rect()))
    part = box.toRect()
    return Seen(
        image.copy(part), [replace(b, x=b.x - part.x(), y=b.y - part.y()) for b in blocks]
    )


def lay(text: str, rect: QRectF, line: float) -> tuple[QFont, QRectF]:
    """(font, the space the words take): the largest letters with which the text fits over the original."""
    font = QFont(FONT)
    size = max(SMALLEST, round(line * 0.88))
    while True:
        font.setPixelSize(size)
        taken = QFontMetricsF(font).boundingRect(
            QRectF(rect.x(), rect.y(), rect.width(), 100_000), WRAP, text
        )
        if size <= SMALLEST or taken.height() <= rect.height() + 0.5 * line:
            return font, taken
        size -= 1


def room(block: Block, blocks, width: int) -> int:
    """How wide a translation may be: more than the original only for a single line with nothing beside it."""
    if block.height > 1.5 * block.line:
        return block.width
    right = min(width, block.x + block.width * SPREAD)
    for other in blocks:
        beside = other.y < block.y + block.height and block.y < other.y + other.height
        if beside and other.x > block.x:
            right = min(right, other.x - 0.3 * block.line)
    return max(block.width, round(right - block.x))


def draw(painter, area, image: QImage, written) -> None:
    """The still in the middle of `area`, with each translation of `written` over its original text."""
    scale = min(area.width() / image.width(), area.height() / image.height())
    shown = QRectF(0, 0, image.width() * scale, image.height() * scale)
    shown.moveCenter(QPointF(area.width() / 2, area.height() / 2))
    painter.drawImage(shown, image)
    painter.setClipRect(shown)
    placed, blocks = [], [block for block, _ in written]
    for block, box in written:
        corner = QPointF(block.x, block.y) * scale + shown.topLeft()
        rect = QRectF(corner, QSizeF(block.width, block.height) * scale)
        wide = QRectF(corner, QSizeF(room(block, blocks, image.width()), block.height) * scale)
        text = word_breaks(box.text)
        font, taken = lay(text, wide, block.line * scale)
        taken.moveTop(max(shown.top(), rect.center().y() - taken.height() / 2))
        placed.append((rect.united(taken).adjusted(-4, -2, 4, 2), taken, font, box, text))
    painter.setPen(Qt.PenStyle.NoPen)
    for cover, _, _, box, _ in placed:  # Every cover first, or one could hide the words of the text over it
        painter.setBrush(box.background)
        painter.drawRoundedRect(cover, 4, 4)
    for _, taken, font, box, text in placed:
        painter.setFont(font)
        painter.setPen(box.ink)
        painter.drawText(taken, WRAP, text)
