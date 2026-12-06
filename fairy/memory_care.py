"""How strong a memory is, and which memories say the same thing. Pure maths; nothing is deleted here.

Strength only dims a memory in the brain picture. Duplicates are shown to the user, who decides.
"""

import re
import time

from .memory import similar

HALF_LIFE_DAYS = 90.0  # A memory that is never used fades by half over this time
SAME = 0.6  # Likeness at which two memories count as the same
TIDY = re.compile(
    r"^\s*(?:ช่วย)?(?:จัดระเบียบ|จัดการ|ทำความสะอาด|เก็บกวาด)\s*(?:ความจำ|เมมโมรี่)(?:\s*หน่อย|\s*ให้ด้วย|\s*นะ)?\s*$"
    r"|^\s*tidy (?:up )?(?:my )?memor(?:y|ies)\s*$",
    re.I,
)


def command(text: str) -> bool:
    return bool(TIDY.match(text or ""))


def strength(item, now: float | None = None) -> float:
    """0..1 from importance, how lately it was saved or used, and how often it was used."""
    now = time.time() if now is None else now
    age_days = max(0.0, (now - max(item.at, item.last_used)) / 86400)
    recency = 0.5 ** (age_days / HALF_LIFE_DAYS)
    value = 0.45 * item.importance / 5 + 0.4 * recency + min(0.15, 0.03 * item.uses)
    return max(0.0, min(1.0, value))


def duplicates(items) -> list[tuple[object, object]]:
    """(keep, drop) pairs: of two memories that say the same, the one more important, used and recent is kept."""
    rows = sorted(items, key=lambda m: (m.importance, m.uses, m.at, m.id), reverse=True)
    dropped: set[int] = set()
    pairs = []
    for i, keep in enumerate(rows):
        if keep.id in dropped:
            continue
        low = keep.text.casefold()
        for other in rows[i + 1 :]:
            if other.id in dropped:
                continue
            text = other.text.casefold()
            if low in text or text in low or similar(low, text) >= SAME:
                dropped.add(other.id)
                pairs.append((keep, other))
    return pairs
