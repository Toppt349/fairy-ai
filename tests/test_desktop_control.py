import asyncio
import unittest
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock

from fairy.desktop_control import (
    MCP,
    Command,
    DesktopError,
    command,
    execute,
    focused_window,
    target_coordinate,
)

SNAPSHOT = """Focused Window:
Name                          Depth  Status     Width  Height  Handle
---------------------------  ------  -------  -------  ------  ------
Untitled - Notepad                5  Normal       900     620  120003

Opened Windows:

UI Tree:
    desktop
    ├── window "Untitled - Notepad"
    │   ├── (400,300) document "Text editor"  [focused]
    │   ├── (120,132) menu item "View"  [action: click]
    └── window "Unrelated"
        └── (70,42) menu item "View" [action: click]
"""


def content(text):
    return {"content": [{"type": "text", "text": text}], "isError": False}


class DesktopControlTests(unittest.IsolatedAsyncioTestCase):
    def test_route_is_deterministic_and_targets_are_bounded(self):
        self.assertEqual(
            command("Fairy เปิด Notepad แล้วพิมพ์สวัสดีมาสเตอร์"),
            Command("launch", "Notepad", "สวัสดีมาสเตอร์"),
        )
        self.assertEqual(command("open Chrome"), Command("launch", "Google Chrome"))
        self.assertEqual(command("แฟรี่ช่วยเปิดแอปโน๊ตแพดให้หน่อยครับ"), Command("launch", "Notepad"))
        self.assertEqual(command("เปิดโครมได้ไหม?"), Command("launch", "Google Chrome"))
        self.assertEqual(command("คลิกปุ่มลบ"), Command("unsupported"))
        self.assertEqual(
            command("open Notepad and type notes"), Command("launch", "Notepad", "notes")
        )
        self.assertIsNone(command("How can I open an app?"))
        self.assertIsNone(command("Translate the word click"))
        self.assertEqual(focused_window(SNAPSHOT), "Untitled - Notepad")
        self.assertEqual(target_coordinate(SNAPSHOT, {"view"}), [120, 132])

    async def test_notepad_multistep_bypasses_model_and_verifies(self):
        history = []

        class Desktop:
            async def status(self):
                history.append(("health", {}))

            async def call(self, tool, **args):
                history.append((tool, args))
                if tool == "Snapshot":
                    return content(SNAPSHOT)
                if tool == "WaitFor":
                    return content("WaitFor condition satisfied")
                return content("Notepad launched" if tool == "App" else "OK")

        @asynccontextmanager
        async def connect():
            yield Desktop()

        progress = []
        outcome = await execute(
            command("เปิด Notepad แล้วพิมพ์สวัสดีมาสเตอร์"), progress.append, connect=connect
        )
        self.assertEqual(outcome, ("desktop_type_result", "Notepad"))
        self.assertIn(("Type", {"text": "สวัสดีมาสเตอร์", "loc": [400, 300]}), history)
        self.assertEqual(history[0][0], "health")
        self.assertIn("desktop_verifying", progress)

    async def test_changed_schema_and_user_takeover_block_actions(self):
        mcp = MCP(None)
        mcp.tools["Type"] = {"properties": {"text": {"type": "string"}}, "required": ["text"]}
        mcp.send = AsyncMock()
        with self.assertRaises(DesktopError) as err:
            await mcp.call("Type", text="hello", loc=[1, 2])
        self.assertEqual(err.exception.reason, "desktop_capability")
        mcp.send.assert_not_called()

        mcp.status = AsyncMock(side_effect=DesktopError("desktop_takeover"))
        mcp.call = AsyncMock()

        @asynccontextmanager
        async def connect():
            yield mcp

        with self.assertRaises(DesktopError):
            await execute(command("open Chrome"), lambda _: None, connect=connect)
        mcp.call.assert_not_called()

    async def test_resume_rechecks_that_target_is_unchanged(self):
        changed = SNAPSHOT.replace("Untitled - Notepad", "Other - Notepad")
        mcp = MCP(None)
        mcp.status = AsyncMock()
        mcp.call = AsyncMock(side_effect=[content(SNAPSHOT), content(changed)])

        @asynccontextmanager
        async def connect():
            yield mcp

        async def resumed(session):
            self.assertIs(session, mcp)
            return True

        with self.assertRaises(DesktopError) as err:
            await execute(command("คลิกปุ่ม View"), lambda _: None, connect=connect, pause=resumed)
        self.assertEqual(err.exception.reason, "desktop_resume_check")
        self.assertEqual(
            [call.args[0] for call in mcp.call.await_args_list], ["Snapshot", "Snapshot"]
        )

    async def test_cancel_leaves_lease_context_and_does_not_send_action(self):
        entered, closed = asyncio.Event(), asyncio.Event()

        class Desktop:
            async def status(self, **kwargs):
                entered.set()
                await asyncio.Event().wait()

            call = AsyncMock()

        desktop = Desktop()

        @asynccontextmanager
        async def connect():
            try:
                yield desktop
            finally:
                closed.set()

        task = asyncio.create_task(execute(command("open Chrome"), lambda _: None, connect=connect))
        await asyncio.wait_for(entered.wait(), 1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(closed.is_set())
        desktop.call.assert_not_called()

    async def test_launch_respects_mcp_policy_and_needs_no_keyboard_or_snapshot(self):
        mcp = MCP(None)
        responses = [
            {"structuredContent": {"enabled": True, "state": "user", "policy": "relaxed"}},
            content("Notepad launched."),
            {"structuredContent": {"enabled": True, "state": "user", "policy": "strict"}},
        ]
        mcp.call = AsyncMock(side_effect=responses)

        @asynccontextmanager
        async def connect():
            yield mcp

        self.assertEqual(
            await execute(command("เปิด Notepad"), lambda _: None, connect=connect),
            ("desktop_opened_result", "Notepad"),
        )
        with self.assertRaises(DesktopError) as err:
            await execute(command("เปิด Notepad"), lambda _: None, connect=connect)
        self.assertEqual(err.exception.reason, "desktop_takeover")
        self.assertEqual(
            [call.args[0] for call in mcp.call.await_args_list],
            ["ControlStatus", "App", "ControlStatus"],
        )
