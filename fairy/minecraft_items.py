"""Every item the running game has, by the names the game itself gives them, so any item can be asked for by name.

The mod sends the list when it connects. Voice typing drops tone marks and misspells, so names are compared loosely.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

CATALOG: dict[str, tuple[str, str]] = {}  # id -> (English, Thai)
_NAMES: list[tuple[str, str]] = []  # (loose name, id), longest first

MARKS = re.compile("[็-๎\\s_'()-]")  # tone marks, spaces and punctuation
FILLER = re.compile(
    r"ช่วย|เสก|เศษ|เสด|ขอ|ให้|หน่อย|ครับ|ค่ะ|นะ|ที่|ที|อัน|ชิ้น|ก้อน|เม็ด|กอง|สแต[กค]|สตั[กค]|หนึ่ง|สอง|สาม|สี่|ห้า|สิบ|\d+|give|me|please"
)


def loose(text: str) -> str:
    return MARKS.sub("", text.lower())


def learn(items) -> int:
    """Take the mod's list. Anything that is not an id with two names is skipped."""
    CATALOG.clear()
    if isinstance(items, dict):
        for item, names in items.items():
            if (
                re.fullmatch(r"[a-z0-9_]{2,60}", str(item))
                and isinstance(names, list)
                and len(names) == 2
                and all(isinstance(n, str) for n in names)
            ):
                CATALOG[item] = (names[0][:60], names[1][:60])
    _NAMES[:] = sorted(
        {
            (loose(name), item)
            for item, (english, thai) in CATALOG.items()
            for name in (thai, english, item)
            if len(loose(name)) >= 3
        },
        key=lambda row: (-len(row[0]), len(row[1]), row[1]),
    )
    return len(CATALOG)


def name(item: str) -> str | None:
    names = CATALOG.get(item)
    return (names[1] or names[0]) if names else None


def find(text: str) -> tuple[str, int] | None:
    """(item id, how many letters matched) for the longest item name said in the text."""
    said = loose(text)
    for wanted, item in _NAMES:
        if wanted in said:
            return item, len(wanted)
    return None


def guess(text: str) -> str | None:
    """The nearest item name to what is left after the asking words: for misheard or misspelt names."""
    rest = loose(FILLER.sub(" ", text.lower()))
    if len(rest) < 4:
        return None
    score, item = max(
        ((SequenceMatcher(None, rest, wanted).ratio(), item) for wanted, item in _NAMES),
        default=(0.0, None),
    )
    return item if score >= 0.78 else None
