"""A short plan shown before a long screen task starts, so the user can say no before anything is touched."""

import re
from contextlib import aclosing

from .core import Message
from .desktop_control import MORE_STEPS

SYSTEM = (
    "You plan computer tasks. Reply with ONLY 3 to 6 short numbered steps (one line each, in the same language as the "
    "task) that someone would do on screen to finish it. No introduction, no explanation."
)
MIN_STEPS, MAX_STEPS = 2, 6
ASK_SECONDS = 20


def wanted(goal: str) -> bool:
    """Only a goal with several parts is worth a preview; a single click or search is not."""
    return bool(MORE_STEPS.search(goal or ""))


def request(goal: str) -> str:
    return f"Task: {' '.join(goal.split())[:600]}\n\nSteps:"


def parse(text: str) -> list[str] | None:
    """The steps as plain lines, or None when the reply is not a usable plan (too few, too many, or no list)."""
    steps = []
    for line in (text or "").splitlines():
        line = re.sub(r"^\s*(?:\d{1,2}\s*[.)\]:-]|[-*•])\s*", "", line).strip(" *`")
        if line:
            steps.append(line[:140])
    return steps if MIN_STEPS <= len(steps) <= MAX_STEPS else None


async def make(provider, goal: str) -> list[str] | None:
    import asyncio

    reply = ""
    try:
        async with (
            asyncio.timeout(ASK_SECONDS),
            aclosing(provider.stream([Message("user", request(goal))], system=SYSTEM)) as stream,
        ):
            async for part in stream:
                reply += part
                if len(reply) > 1500:
                    break
    except (TimeoutError, OSError):
        return None
    return parse(reply)
