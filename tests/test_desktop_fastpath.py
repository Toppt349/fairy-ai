"""Tests for deterministic 0-model-call keyboard shortcut fast-paths."""

import unittest
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, Mock, patch

from fairy.apps import App
from fairy.desktop_control import Command, DesktopError, command, execute
from fairy.routing import Context, route

APPS = (
    App("Google Chrome", "Chrome"),
    App("Notepad", "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"),
)

CHROME_SNAPSHOT = """Focused Window:
Name                          Depth  Status     Width  Height  Handle
---------------------------  ------  -------  -------  ------  ------
Example - Google Chrome           5  Normal      1200     800  54321

Opened Windows:

UI Tree:
    desktop
    └── window "Example - Google Chrome"
        └── (600,400) document "Example" [focused]
"""


def _content(text):
    return {"content": [{"type": "text", "text": text}], "isError": False}


class ShortcutParsingTests(unittest.TestCase):
    def test_thai_and_english_standalone_shortcuts(self):
        cases = (
            ("เปิดแท็บใหม่", "ctrl+t"),
            ("แฟรี่ช่วยเปิดแท็บใหม่ให้หน่อยครับ", "ctrl+t"),
            ("new tab", "ctrl+t"),
            ("open a new tab please.", "ctrl+t"),
            ("ปิดแท็บ", "ctrl+w"),
            ("ปิดแท็บนี้หน่อย", "ctrl+w"),
            ("กดคีย์ ctrl+w", "ctrl+w"),  # Refused as risky, though "ปิดแท็บนี้" was done
            ("กด Ctrl + T หน่อย", "ctrl+t"),
            ("close tab", "ctrl+w"),
            ("close this tab", "ctrl+w"),
            ("รีเฟรช", "f5"),
            ("รีเฟรชหน้าเว็บให้หน่อยค่ะ", "f5"),
            ("refresh", "f5"),
            ("reload", "f5"),
            ("reload the page", "f5"),
            ("ย้อนกลับหน้าเว็บ", "alt+left"),
            ("go back", "alt+left"),
            ("ไปข้างหน้า", "alt+right"),
            ("ไปข้างหน้าหน่อย", "alt+right"),
            ("ไปข้างหน้านะ", "alt+right"),
            ("go forward", "alt+right"),
            ("คัดลอก", "ctrl+c"),
            ("copy", "ctrl+c"),
            ("วาง", "ctrl+v"),
            ("paste", "ctrl+v"),
            ("ย้อนกลับการพิมพ์", "ctrl+z"),
            ("undo", "ctrl+z"),
        )
        for text, keys in cases:
            with self.subTest(text=text):
                plan = command(text, APPS)
                self.assertEqual(plan, Command("shortcut", keys))
                self.assertFalse(plan.opens_app)

    def test_a_window_is_made_small_or_large_by_windows_not_by_a_button(self):
        spotify, chrome = App("Spotify", "Spotify.exe"), APPS[0]
        apps = (*APPS, spotify, App("Photos", "photos!App"), App("Word", "WINWORD.EXE"), App("Paint", "mspaint"))
        for text, state, app in (
            ("กดย่อจอ Spotify ลง", "minimized", spotify),  # 2026-12-24: pressed Home and More options instead
            ("แฟรี่ช่วยย่อ Spotify ลงให้หน่อยครับ", "minimized", spotify),
            ("พับหน้าจอสปอติฟาย", "minimized", spotify),
            ("minimize the Spotify window please", "minimized", spotify),
            ("ขยายหน้าต่าง Chrome ให้เต็มจอ", "maximized", chrome),
            ("maximize Chrome", "maximized", chrome),
            ("ย่อจอลง", "minimized", None),
            ("ย่อหน้าต่าง", "minimized", None),
            ("ย่อหน้าต่างนี้หน่อย", "minimized", None),
            ("minimize window", "minimized", None),
            ("ขยายหน้าต่าง", "maximized", None),
            ("ขยายหน้าต่างให้เต็มจอ", "maximized", None),
            ("maximize window", "maximized", None),
        ):
            with self.subTest(text=text):
                plan = command(text, apps)
                self.assertEqual(plan, Command("window", app.name if app else "", state))
                self.assertEqual(plan.app_id, app.app_id if app else "")
                self.assertFalse(plan.opens_app or plan.uses_browser)  # Needs the control permission; works offline
        for text in (
            "ย่อหน้าใน Word",  # A paragraph
            "ย่อรูปภาพ",
            "ย่อรูปใน Paint",
            "ขยายจอ",  # Of a video, most likely
            "ย่อหน้าต่างทั้งหมด",
            "ย่อ Spotify แล้วกดเล่น",
            "ย่อ Spotify ยังไง",
            "minimize the cost",
            "minimize window?",
        ):
            with self.subTest(text=text):
                plan = command(text, apps)
                self.assertTrue(plan is None or plan.action != "window", f"{text!r} -> {plan!r}")

    def test_more_steps_sentences_fall_through(self):
        agent_cases = (
            "เปิดแท็บใหม่แล้วไปที่ google.com",
            "ปิดแท็บแล้วเปิด Notepad",
            "รีเฟรชแล้วคลิกปุ่มส่ง",
            "ย่อหน้าต่างแล้วเปิด Chrome",
        )
        for text in agent_cases:
            with self.subTest(text=text):
                plan = command(text, APPS)
                self.assertEqual(plan, Command("agent", text))

        other_multistep = (
            "คัดลอกแล้ววางใน Notepad",
            "new tab and then open Notepad",
            "refresh and click submit",
            "copy and paste into Notepad",
        )
        for text in other_multistep:
            with self.subTest(text=text):
                plan = command(text, APPS)
                self.assertTrue(plan is None or plan.action != "shortcut", f"{text!r} -> {plan!r}")

    def test_questions_and_normal_chat_are_not_stolen(self):
        cases = (
            "เปิดแท็บใหม่ยังไง",
            "คัดลอกคืออะไร",
            "ทำไมต้องรีเฟรช",
            "how do I refresh?",
            "what is undo?",
            "copy?",
            "undo?",
            "refresh?",
            "copy that",
            "วางแผนเที่ยวเชียงใหม่",
            "วางใจได้เลยนะ",
            "ไปข้างหน้าด้วยกันนะ",
            "refresh my memory",
            "ปิดหน้าต่างนี้",
            "ย้อนกลับ",
        )
        for text in cases:
            with self.subTest(text=text):
                plan = command(text, APPS)
                self.assertTrue(plan is None or plan.action != "shortcut", f"{text!r} -> {plan!r}")

    def test_shortcut_requires_desktop_control_permission_in_router(self):
        allowed = route("เปิดแท็บใหม่", Context(apps=APPS, screen_control_on=True))
        self.assertEqual((allowed.kind, allowed.detail), ("desktop", "shortcut"))

        blocked = route("เปิดแท็บใหม่", Context(apps=APPS, screen_control_on=False))
        self.assertEqual(blocked.kind, "chat")


class ShortcutExecutionTests(unittest.IsolatedAsyncioTestCase):
    async def test_execute_sends_shortcut_on_verified_browser(self):
        history, progress = [], []

        class Desktop:
            target = 123
            check = Mock()

            async def status(self):
                history.append(("status", {}))

            async def call(self, tool, **args):
                history.append((tool, args))
                if tool == "Snapshot":
                    return _content(CHROME_SNAPSHOT)
                return _content("OK")

        @asynccontextmanager
        async def connect():
            yield Desktop()

        plan = command("เปิดแท็บใหม่", APPS)
        with (
            patch("fairy.apps.foreground", return_value=123),
            patch("fairy.apps.window_pid", return_value=42),
            patch("fairy.apps.process_path", return_value="chrome.exe"),
        ):
            result = await execute(plan, progress.append, connect=connect)
        self.assertEqual(result[0], "desktop_shortcut_sent")
        self.assertIn("ctrl+t", result[1])
        self.assertIn(("Shortcut", {"shortcut": "ctrl+t"}), history)
        self.assertIn("desktop_acting", progress)

    async def test_a_window_plan_needs_no_session_and_says_only_what_windows_confirms(self):
        connect, found = Mock(side_effect=AssertionError("no session")), Mock(return_value=7)
        plan = Command("window", "Spotify", "minimized", app_id="Spotify.exe")
        with (
            patch("fairy.desktop_control.program_window", found),
            patch("fairy.desktop_control.front_window", return_value=9),
            patch("fairy.desktop_control.window_title", return_value="Song"),
            patch("fairy.desktop_control.set_window", AsyncMock(return_value=True)) as change,
        ):
            self.assertEqual(
                await execute(plan, Mock(), connect=connect), ("desktop_window_minimized", "Spotify")
            )
            change.assert_awaited_once_with(7, "minimized")
            self.assertEqual(
                await execute(Command("window", "", "maximized"), Mock(), connect=connect),
                ("desktop_window_maximized", "Song"),
            )
            change.assert_awaited_with(9, "maximized")
            change.return_value = False
            with self.assertRaises(DesktopError) as err:
                await execute(plan, Mock(), connect=connect)
            self.assertEqual(err.exception.reason, "desktop_unverified")
            found.return_value, change.return_value = None, True
            with self.assertRaises(DesktopError) as err:
                await execute(plan, Mock(), connect=connect)
            self.assertEqual(err.exception.reason, "desktop_no_window")

    async def test_execute_respects_takeover_block(self):
        class Desktop:
            status = AsyncMock(side_effect=DesktopError("desktop_takeover"))
            call = AsyncMock()

        desktop = Desktop()

        @asynccontextmanager
        async def connect():
            yield desktop

        with self.assertRaises(DesktopError) as err:
            await execute(command("refresh", APPS), lambda _: None, connect=connect)
        self.assertEqual(err.exception.reason, "desktop_takeover")
        desktop.call.assert_not_called()


if __name__ == "__main__":
    unittest.main()
