"""Read the text on a screen picture and translate it line by line. The work runs off the Qt thread."""

from contextlib import aclosing

from PySide6.QtGui import QImage

from . import screen_ocr, translating
from .core import Message

MAX_LINES = 90  # Lines translated at most per screen


class TranslateError(Exception):
    """Why a screen could not be translated: ocr_parts, ocr_language, nothing or model."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def source_language(target: str) -> str:
    """The OCR language to read the screen in: English, unless English is what is being translated to."""
    languages = screen_ocr.available_languages()
    if target != "en":
        return "en-US" if "en-US" in languages or not languages else languages[0]
    others = [tag for tag in languages if not tag.startswith("en")]
    if not others:
        raise TranslateError("ocr_language")
    return others[0]


async def ask(
    provider, lines: list[str], target: str, start: int, system: str = translating.SYSTEM
) -> list[str | None]:
    reply = ""
    async with aclosing(
        provider.stream([Message("user", translating.request(lines, target, start))], system=system)
    ) as stream:
        async for part in stream:
            reply += part
            if len(reply) > 24_000:
                break
    return translating.parse(reply, len(lines), start)


async def run(provider, image: QImage, target: str, progress=None):
    """(lines worth translating, their translations or None) for a screen picture."""
    try:
        found = await screen_ocr.read_lines(image, source_language(target))
    except screen_ocr.OcrUnavailable as error:
        raise TranslateError(str(error)) from error
    lines = [line for line in found if translating.worth_translating(line.text, target)]
    lines = lines[:MAX_LINES]  # Top to bottom: a full screen is more than a small model can do well
    if not lines:
        raise TranslateError("nothing")
    return lines, await translate(provider, [line.text for line in lines], target, progress)


async def translate(
    provider, texts: list[str], target: str, progress=None, system: str = translating.SYSTEM
) -> list[str | None]:
    """The translation of each text, or None for one the model left out twice."""
    results: list[str | None] = [None] * len(texts)
    groups = translating.batches(texts)
    for done, (first, chunk) in enumerate(groups):
        if progress:
            progress(done, len(groups))
        for index, value in enumerate(await ask(provider, chunk, target, first, system)):
            results[first - 1 + index] = value
    # One more try for lines the model left out, in a small group of their own.
    missing = [index for index, value in enumerate(results) if value is None]
    if missing and len(missing) < len(texts):
        again = await ask(provider, [texts[i] for i in missing], target, 1, system)
        for index, value in zip(missing, again, strict=True):
            results[index] = value
    if progress:
        progress(len(groups), len(groups))
    return results
