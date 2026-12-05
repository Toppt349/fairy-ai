"""Optional: turn the [n] marks of a web answer into links to the real sources (default off, see `clean_web_answer`).

Only numbers that name a source Fairy actually found become links; anything else is dropped, and links the model
wrote itself are removed as before, so a made-up address never reaches the screen.
"""

import re

from .research import BARE_LINK, CODE_BLOCK, MARKDOWN_LINK

MARK = re.compile(r"\s?\[(\d{1,2}(?:\s*[,–-]\s*\d{1,2})*)\](?!\()")
SPAN = 20  # A range such as [1–99] must not become a hundred links


def numbers(inner: str) -> list[int]:
    found = []
    for part in re.split(r"\s*,\s*", inner):
        if m := re.fullmatch(r"(\d{1,2})\s*[–-]\s*(\d{1,2})", part):
            low, high = int(m[1]), int(m[2])
            found.extend(range(low, min(high, low + SPAN) + 1))
        else:
            found.extend(int(n) for n in re.findall(r"\d{1,2}", part))
    return found


def attach(answer: str, sources) -> str:
    """`sources` is a list of (title, url); [n] is the n-th (counted from 1). The result keeps code blocks untouched."""
    urls = [url for _, url in sources]

    def link(match):
        kept = [
            f"[{n}]({urls[n - 1]})" for n in dict.fromkeys(numbers(match[1])) if 1 <= n <= len(urls)
        ]
        return " " + " ".join(kept) if kept else ""

    pieces = CODE_BLOCK.split(answer)
    for at in range(0, len(pieces), 2):
        words = BARE_LINK.sub("", MARKDOWN_LINK.sub(r"\1", pieces[at]))
        pieces[at] = re.sub(
            r" +([.,!?。])", r"\1", re.sub(r"[ \t]{2,}", " ", MARK.sub(link, words))
        )
    return "".join(pieces).strip()
