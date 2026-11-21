"""Thai line-break opportunities from the ICU library that ships with Windows 10 1903+.

Qt on Windows has no Thai dictionary, so a Thai sentence without spaces wraps at any
character. Zero-width spaces at ICU word boundaries let Qt wrap between words instead.
Copying text removes them again.
"""

import ctypes
import re
import unicodedata
from functools import cache

ZWSP = "​"
THAI_RUN = re.compile(r"[ก-๎]{2,}")
LEADING_VOWELS = set("เแโใไ")
UBRK_WORD = 1
UBRK_DONE = -1


@cache
def _icu():
    try:
        icu = ctypes.WinDLL("icu.dll")
        icu.ubrk_open.restype = ctypes.c_void_p
        icu.ubrk_open.argtypes = (
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_void_p,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int),
        )
        icu.ubrk_next.argtypes = (ctypes.c_void_p,)
        icu.ubrk_next.restype = ctypes.c_int32
        icu.ubrk_close.argtypes = (ctypes.c_void_p,)
        return icu
    except (OSError, AttributeError):
        return None


def _boundaries(run):
    icu = _icu()
    if icu is None:
        return ()
    # Keep the UTF-16 buffer alive for the whole iterator lifetime.
    buffer = ctypes.create_unicode_buffer(run)
    status = ctypes.c_int(0)
    iterator = icu.ubrk_open(UBRK_WORD, b"th", buffer, len(run), ctypes.byref(status))
    if not iterator or status.value > 0:
        return ()
    cuts = []
    try:
        while (cut := icu.ubrk_next(iterator)) != UBRK_DONE:
            if 0 < cut < len(run):
                cuts.append(cut)
    finally:
        icu.ubrk_close(iterator)
    return cuts


def _safe(run, cut):
    following = run[cut]
    return (
        unicodedata.category(following) not in ("Mn", "Mc")
        and following not in "ะาำๅๆ"
        and run[cut - 1] not in LEADING_VOWELS
    )


def word_breaks(text: str) -> str:
    """Insert zero-width spaces between Thai words; other text is unchanged."""
    if not text or _icu() is None:
        return text

    def split(match):
        run = match.group()
        pieces, start = [], 0
        for cut in _boundaries(run):
            if _safe(run, cut):
                pieces.append(run[start:cut])
                start = cut
        pieces.append(run[start:])
        return ZWSP.join(pieces)

    return THAI_RUN.sub(split, text)


def plain(text: str) -> str:
    return text.replace(ZWSP, "")
