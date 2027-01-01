import asyncio
import threading
import unittest
from contextlib import aclosing
from types import SimpleNamespace

from fairy.code_speed import CodingStream, attachments, compact
from fairy.code_tools import WorkspaceError
from fairy.core import Message, Provider


class SpeedTests(unittest.IsolatedAsyncioTestCase):
    async def test_attached_files_run_concurrently_in_selection_order(self):
        gate = threading.Barrier(3, timeout=4)

        def read(name):
            gate.wait()
            if name == ".env":
                raise WorkspaceError("secret")
            return name

        values = await attachments(SimpleNamespace(read=read), ["b", ".env", "a"], True)
        self.assertEqual(values, ["b", None, "a"])

    async def test_cancel_restores_engine_priority(self):
        started = asyncio.Event()
        priority = []

        async def stream(*args, **options):
            started.set()
            await asyncio.sleep(60)
            yield ""

        api = SimpleNamespace(
            profile=SimpleNamespace(provider=Provider.FAIRY),
            local_engine=SimpleNamespace(hurry=priority.append),
            calls=[],
            stream=stream,
        )
        provider = CodingStream(api, "turbo", self.fail)
        async with aclosing(provider.stream([], system="")) as parts:
            task = asyncio.create_task(anext(parts))
            await started.wait()
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertEqual(priority, [True, False])

    def test_compact_keeps_task_reads_and_recent_results_intact(self):
        messages = [Message("user", "goal")]
        for action in ("search", "read", "list", "search"):
            messages.append(Message("assistant", '{"do":"' + action + '"}'))
            messages.append(Message("user", "Result:" + "x" * 5000))
        trimmed = compact(messages, 900)
        self.assertLess(len(trimmed[2].content), 1000)
        self.assertEqual(trimmed[:2], messages[:2])
        self.assertEqual(trimmed[3:], messages[3:])
        self.assertGreater(len(messages[2].content), 5000)
