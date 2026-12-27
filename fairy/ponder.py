"""A model on this PC works a hard question out by itself first, and answers from that working.

Told to think with Fairy's whole character before it, gemma-4 spent its thoughts on tone and wording and hardly any on
the question. With only the question in front of it, it goes through the possible answers.
"""

import re
from contextlib import aclosing
from time import monotonic

from .brevity import takes_thought, thinks_first
from .core import Message

FAIRYS_NOTE = re.compile(r"\[[^\[\]]{40,}\]")  # "[The camera sees ... if unsure, say so]": not the user's words
LEVELS = ("low", "medium", "high", "xhigh")
SECONDS = 30
LONGEST = 5000  # Characters; past that it goes round in circles
SLOWEST = 35  # Characters a second. Below that (a game or another program has the card) nobody wants to wait for it
EARLIER = 4  # Messages before the question, for "which of the two is better"
SYSTEM = (
    "Work out the user's question. Do not write a reply to the user, only the working, at most 15 short lines.\n"
    "1. What the user wants to get done, and what must be there or true for that.\n"
    "2. Each fact or condition given, as the user states it, also when it differs from the real world.\n"
    "3. Go through every possible answer: imagine it is done, and say whether each condition holds.\n"
    "4. Check the winner against the question once more: read the exact words, names may already be in the question.\n"
    "Last line: ANSWER: and the answer in Thai."
)
NOTE = (
    "\n\n(โจทย์นี้คิดไว้แล้วข้างล่าง ให้ตอบตามผลนั้น บอกคำตอบในประโยคแรก ตามด้วยเหตุผลที่ตัดสินจริง ๆ สั้น ๆ "
    "อย่าพูดถึงบันทึกนี้\n{working})"
)


def wanted(prompt: str, effort: str, *, quick: bool = False) -> bool:
    """Whether to work this out first. Off means only when the user asks for thought; the Island is for quick answers."""
    prompt = FAIRYS_NOTE.sub(" ", prompt)
    if effort in LEVELS:
        return takes_thought(prompt)
    return thinks_first(prompt) or effort == "" and not quick and takes_thought(prompt)


async def work(provider, context: list[Message]) -> str:
    """The model's own working, or "" when it came to no answer."""
    written, began = "", 0.0
    turns = [Message(m.role, m.content) for m in context[-1 - EARLIER :]]
    async with aclosing(provider.stream(turns, system=SYSTEM)) as stream:
        async for piece in stream:
            written += piece
            began = began or monotonic()
            spent = monotonic() - began
            if len(written) > LONGEST or spent > 5 and len(written) < SLOWEST * spent:
                return ""
    return written.strip() if "ANSWER:" in written else ""


def note(working: str) -> str:
    return NOTE.format(working=working[-2500:])
