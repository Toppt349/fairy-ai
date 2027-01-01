"""Coding throughput controls. Never change model identity or reasoning effort."""

import asyncio
import json
import time
from contextlib import aclosing, nullcontext
from dataclasses import replace

from .code_tools import WorkspaceError
from .core import Provider
from .local_llm import hurried
from .usage import CHARS_PER_TOKEN

SPEEDS = ("standard", "fast", "turbo")


async def attachments(workspace, paths, parallel):
    """Read a bounded list after consent, preserving order and per-file errors."""

    async def read(path):
        try:
            return await asyncio.to_thread(workspace.read, path)
        except WorkspaceError:
            return None

    if parallel:
        return await asyncio.gather(*(read(name) for name in paths))
    return [await read(name) for name in paths]


def compact(messages, limit):
    """Trim old listings and search hits. Preserve the task, reads, edits and recent results."""
    kept = list(messages)
    for index in range(2, len(kept) - 4, 2):
        message = kept[index]
        if len(message.content) <= limit or not message.content.startswith("Result:"):
            continue
        try:
            action = json.loads(kept[index - 1].content)
        except ValueError:
            continue
        if isinstance(action, dict) and action.get("do") in ("search", "list"):
            kept[index] = replace(
                message,
                content=message.content[:limit]
                + "\n[Older results shortened. Search again if needed.]",
            )
    return kept


class CodingStream:
    def __init__(self, api, speed, announce):
        self.api, self.speed, self.announce = api, speed, announce
        self.api.code_speed = speed

    async def stream(self, messages, *, system):
        api = self.api
        engine = api.local_engine if api.profile.provider is Provider.FAIRY else None
        boost = self.speed != "standard"
        if boost:
            messages = compact(messages, 900 if self.speed == "turbo" else 1800)
            system += (
                "\nKeep tool JSON compact. Omit optional thoughts on routine actions. "
                "Use targeted line ranges. Preserve all requested implementation and verification."
            )
        previous = len(api.calls)
        started = last = time.monotonic()
        written = 0
        with hurried(engine) if boost and engine is not None else nullcontext():
            async with aclosing(api.stream(messages, system=system)) as stream:
                async for part in stream:
                    written += len(part)
                    now = time.monotonic()
                    if written and now - last >= 0.75:
                        last = now
                        self.announce(
                            dict(
                                type="stream_rate",
                                tokens=written / CHARS_PER_TOKEN,
                                seconds=now - started,
                            )
                        )
                    yield part
        if len(api.calls) > previous:
            call = api.calls[-1]
            self.announce(
                dict(
                    type="throughput",
                    tokens=call.tokens_out,
                    seconds=call.seconds,
                    exact=call.exact,
                    draft=bool(getattr(engine, "draft_active", False)),
                )
            )
