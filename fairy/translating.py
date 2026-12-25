"""Translate what is on the screen, drawn over the original text.

This module holds the parts that need no window: recognising the request ("แปลหน้านี้เป็นไทย",
"translate this page to Thai"), choosing which recognised lines are worth translating, asking a model
for the translations in a format that small models keep, and reading the answer back line by line.
"""

import re

from . import tolerant

TONES = str.maketrans("", "", "่้๊๋")
LANGUAGES = {
    "th": ("Thai", "ภาษาไทย", ("ไทย", "thai")),
    "en": ("English", "English", ("อังกฤษ", "english", "อิ้ง", "ภาษาอังกฤษ")),
    "ja": ("Japanese", "ภาษาญี่ปุ่น", ("ญี่ปุ่น", "japanese")),
    "zh": ("Chinese", "ภาษาจีน", ("จีน", "chinese", "mandarin")),
    "ko": ("Korean", "ภาษาเกาหลี", ("เกาหลี", "korean")),
    "fr": ("French", "ภาษาฝรั่งเศส", ("ฝรั่งเศส", "french")),
    "de": ("German", "ภาษาเยอรมัน", ("เยอรมัน", "german")),
    "es": ("Spanish", "ภาษาสเปน", ("สเปน", "spanish")),
}
THING = "หน้านี้|หน้าจอนี้|หน้าจอ|จอนี้|จอ|ทั้งหน้า|ทั้งจอ|เว็บนี้|เว็บไซต์นี้|เพจนี้|ข้อความบนจอ|ข้อความทั้งหน้า|ข้อความในหน้านี้"
RULES = [
    re.compile(rf"แปล(?:ภาษา)?(?:ทั้ง)?(?:{THING.translate(TONES)})"),
    re.compile(rf"แปล(?:{THING.translate(TONES)})"),
    re.compile(
        r"\btranslate\s+(?:this|the|my|that|whole|entire)?\s*(?:whole |entire )?"
        r"(?:page|screen|window|website|web page|site|text on (?:the |my )?screen)\b",
        re.I,
    ),
]
MAX_LENGTH = 100


def wants_translation(text: str) -> str | None:
    """The language code to translate the screen into, or None when the message is no such request."""
    if not text or len(text) > MAX_LENGTH:
        return None
    seen = tolerant.clean(text).casefold().translate(TONES)
    if not any(rule.search(seen) for rule in RULES):
        return None
    return target_language(text)


def target_language(text: str) -> str:
    """The language the words ask to translate into; Thai when they name none."""
    seen = tolerant.clean(text).casefold().translate(TONES)
    for code, (_, _, names) in LANGUAGES.items():
        for name in names:
            if re.search(
                rf"(?:เป็น|to|into|ให้เป็น|เปน)\s*(?:ภาษา)?\s*{re.escape(name.translate(TONES))}", seen
            ):
                return code
    return "th"


def worth_translating(text: str, target: str) -> bool:
    """False for numbers, symbols, links, very short fragments and text already in the target script."""
    letters = [c for c in text if c.isalpha()]
    if len(letters) < 2 or re.fullmatch(r"[\W\d_]+", text):
        return False
    if re.match(r"(?:https?://|www\.)\S+$|[\w.-]+@[\w.-]+\.\w+$", text.strip()):
        return False
    thai = sum("฀" <= c <= "๿" for c in letters)
    if target == "th" and thai >= len(letters) * 0.5:
        return False
    if target == "en" and all(c.isascii() for c in letters):
        return False
    return True


SYSTEM = (
    "You translate text that was read from a computer screen. Each input line is numbered like `3<TAB>text`. "
    "Reply with exactly the same numbers, one line each, like `3<TAB>translated text`, and nothing else. "
    "Keep it short, natural and in the style of an app or website. Keep names of products, people, "
    "code, file names, numbers and units as they are. Never merge, split, skip or add lines."
)

CAMERA_SYSTEM = (
    "You translate text that a camera read from a real thing, such as a package, a sign, a menu or a book. "
    "Each input line is numbered like `3<TAB>text`. "
    "Reply with exactly the same numbers, one line each, like `3<TAB>translated text`, and nothing else. "
    "The reading can hold small mistakes: translate what was most likely printed. Keep it natural and about as "
    "short as the original. Keep names of products and people, numbers and units as they are. "
    "Never merge, split, skip or add lines."
)


def request(lines: list[str], target: str, start: int = 1) -> str:
    """The text to send for a batch of lines, numbered from `start`."""
    name = LANGUAGES[target][0]
    body = "\n".join(f"{start + index}\t{line}" for index, line in enumerate(lines))
    return f"Translate these lines into {name}.\n\n{body}"


def parse(reply: str, count: int, start: int = 1) -> list[str | None]:
    """The translations by line, with None for any line the model left out or mangled."""
    found: dict[int, str] = {}
    for row in reply.splitlines():
        # A small model writes the "<TAB>" of the instructions as it stands there
        match = re.match(r"\s*(\d{1,4})\s*(?:<TAB>|[\t:.)\]|-]+)\s*(.+?)\s*$", row)
        if match:
            found.setdefault(int(match.group(1)), match.group(2))
    return [found.get(start + index) for index in range(count)]


def batches(
    lines: list[str], size: int = 18, characters: int = 1800
) -> list[tuple[int, list[str]]]:
    """(first number, lines) groups small enough for a small model to answer line by line."""
    out, current, used, first = [], [], 0, 1
    for index, line in enumerate(lines, 1):
        if current and (len(current) >= size or used + len(line) > characters):
            out.append((first, current))
            current, used, first = [], 0, index
        current.append(line)
        used += len(line) + 6
    if current:
        out.append((first, current))
    return out


def done_text(strings, count: int, target: str) -> str:
    """What Fairy says in the chat after the overlay is up."""
    return strings("translate_done", n=count, language=LANGUAGES[target][1])
