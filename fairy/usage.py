"""Token counting: what each model call cost, kept as numbers only (never the text).

Models report their own counts with the reply. When one does not, the count is estimated from the
length of the text and marked as an estimate, so real and guessed numbers are never mixed up.
"""

import math
from dataclasses import dataclass
from datetime import date, timedelta

KINDS = (
    "chat",
    "files",
    "control",
    "search",
    "translate",
    "code",
    "companion",
    "memory",
    "deck",
    "other",
)
IMAGE_TOKENS = 700  # A rough figure for one picture; only used when the server reports nothing
CHARS_PER_TOKEN = 3.0  # Thai and mixed text; English alone is nearer 4


@dataclass(frozen=True)
class Call:
    """One request to a model."""

    tokens_in: int
    tokens_out: int
    exact: bool
    seconds: float
    kind: str
    model: str
    local: bool

    @property
    def total(self) -> int:
        return self.tokens_in + self.tokens_out


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / CHARS_PER_TOKEN) if text else 0


def estimate_turns(turns: list[dict], system: str = "") -> int:
    """Estimate the tokens of a request body's messages."""
    total = estimate_tokens(system)
    for turn in turns:
        content = turn.get("content", "")
        if isinstance(content, str):
            total += estimate_tokens(content)
        else:
            for part in content:
                if part.get("type") == "text":
                    total += estimate_tokens(part.get("text", ""))
                else:
                    total += IMAGE_TOKENS
        total += IMAGE_TOKENS * len(turn.get("images", ()))
        total += 4  # Per-message framing
    return total


def count(value) -> int | None:
    """A token count out of a reply field, or None when it is missing or not a sane number."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return int(value) if 0 <= value < 1e9 else None


def reported(usage: object) -> tuple[int | None, int | None]:
    """Read (in, out) from an OpenAI-style or Claude-style usage object."""
    if not isinstance(usage, dict):
        return None, None
    first = count(usage.get("prompt_tokens", usage.get("input_tokens")))
    second = count(usage.get("completion_tokens", usage.get("output_tokens")))
    return first, second


def short(number: int) -> str:
    """12,345 as is, but 1.2M for millions, so a big number still fits a card."""
    if number >= 1_000_000:
        return f"{number / 1_000_000:.1f}M"
    return f"{number:,}"


def calls_usage(calls) -> tuple:
    """(tokens in, tokens out, seconds, exact) summed over a turn's calls, or () when none."""
    calls = list(calls)
    if not calls:
        return ()
    return (
        sum(call.tokens_in for call in calls),
        sum(call.tokens_out for call in calls),
        sum(call.seconds for call in calls),
        all(call.exact for call in calls),
    )


def period_bounds(days: int, today: date) -> tuple[str, str, str, str]:
    """(first, last, earlier first, earlier last) as YYYY-MM-DD for the last `days` days.

    The earlier pair is the same number of days just before, to compare with.
    """
    first = today - timedelta(days=days - 1)
    before_last = first - timedelta(days=1)
    before_first = before_last - timedelta(days=days - 1)
    return tuple(day.isoformat() for day in (first, today, before_first, before_last))


def fill_series(rows, keys) -> list[tuple]:
    """(key, in, out) for every key in order, with zeros where nothing was counted."""
    found = {row[0]: (row[1] or 0, row[2] or 0) for row in rows}
    return [(key, *found.get(key, (0, 0))) for key in keys]


def change_percent(now: int, before: int) -> int | None:
    """How much `now` differs from `before` in whole percent; None when there is nothing before."""
    if before <= 0:
        return None
    return round((now - before) * 100 / before)


def nice_ceiling(value: int) -> int:
    """The next round number (1, 2, 5, 10, 20, 50 ...) at or above value, for a chart's top."""
    if value <= 0:
        return 10
    scale = 10 ** (len(str(value)) - 1)
    for step in (1, 2, 5, 10):
        if value <= step * scale:
            return step * scale
    return 10 * scale
