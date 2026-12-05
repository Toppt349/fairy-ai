"""A short name for a new chat, written by the model once the first reply is in (like ChatGPT and Gemini do).

Until then, and whenever the model cannot be reached, the chat keeps the first question as its name.
"""

import re
from contextlib import aclosing

from .core import Message

SYSTEM = (
    "You name chats. Reply with ONLY a short title for the conversation: 2 to 6 words, in the same language as the user's "
    "message, no quotes, no full stop, no emoji, no prefix like 'Title:'."
)
MAX_CHARS = 40
ASK_SECONDS = 25


def request(prompt: str, reply: str) -> str:
    """What the model is shown: the question and the start of the answer, cut short."""
    return f"User: {' '.join(prompt.split())[:400]}\n\nAssistant: {' '.join(reply.split())[:400]}\n\nTitle:"


def clean(text: str) -> str | None:
    """The title from the model's words, or None when it is not usable (empty, a sentence, or a refusal to name)."""
    for line in (text or "").strip().splitlines():
        line = line.strip().strip("\"'“”‘’`*#").strip()
        line = re.sub(r"^(?:title|ชื่อ(?:แชท|บทสนทนา|หัวข้อ)?|หัวข้อ)\s*[:：\-]\s*", "", line, flags=re.I)
        line = line.strip("\"'“”‘’`*#").strip().rstrip(".。")
        if line:
            return line[:MAX_CHARS].rstrip() if len(line) >= 2 else None
    return None


async def make(provider, prompt: str, reply: str) -> str | None:
    import asyncio

    parts = ""
    try:
        async with (
            asyncio.timeout(ASK_SECONDS),
            aclosing(
                provider.stream([Message("user", request(prompt, reply))], system=SYSTEM)
            ) as stream,
        ):
            async for part in stream:
                parts += part
                if len(parts) > 300:
                    break
    except TimeoutError:
        return None
    return clean(parts)
