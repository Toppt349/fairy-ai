import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fairy import desktop_shortcuts as keys
from fairy.desktop_control import Command, DesktopError, command, shortcut_command
from fairy.freefall.drive import drive
from fairy.freefall.input import chord


class NavigationTests(unittest.IsolatedAsyncioTestCase):
    def test_routes(self):
        for text, key in (
            ("ช่วยเปิดแท็บที่เพิ่งปิดไปหน่อยครับ", "ctrl+shift+t"),
            ("ไปแท็บถัดไป", "ctrl+tab"),
            ("previous tab", "ctrl+shift+tab"),
            ("ไปที่แถบที่อยู่", "ctrl+l"),
            ("find in page", "ctrl+f"),
            ("บันทึกไฟล์นี้", "ctrl+s"),
            ("เปลี่ยนชื่อไฟล์ที่เลือก", "f2"),
            ("ไปโฟลเดอร์แม่", "alt+up"),
            ("snap window left", "win+left"),
            ("จัดหน้าต่างชิดขวา", "win+right"),
        ):
            with self.subTest(text=text):
                self.assertEqual(command(text, ()), Command("shortcut", key))
                self.assertTrue(chord(key))
        for text in ("เปิดแท็บใหม่ยังไง", "next tab?", "ไปแท็บถัดไปแล้วปิด", "save file and exit"):
            self.assertIsNone(shortcut_command(text))
        self.assertFalse(keys.NAVIGATION.intersection({"ctrl+w", "ctrl+v", "ctrl+s", "f2"}))

    async def asyncSetUp(self):
        self.session = SimpleNamespace(
            target=None, boxes=[], check=Mock(), status=AsyncMock(), call=AsyncMock()
        )

        @asynccontextmanager
        async def connect():
            yield self.session

        self.agent = SimpleNamespace(
            goal="ช่วยเปิดแท็บใหม่ครับ",
            connect=connect,
            notify=Mock(),
            point=Mock(),
            preview=None,
            displays=None,
            offline=False,
        )
        self.enterContext(patch("fairy.apps.foreground", return_value=17))
        self.enterContext(patch("fairy.apps.window_pid", return_value=8))
        self.enterContext(patch("fairy.apps.app_windows", return_value={}))  # Never the browser that is really open here
        self.path = self.enterContext(
            patch("fairy.apps.process_path", return_value=r"C:\Apps\Chrome.EXE")
        )

    async def test_drive_no_planner_or_mouse(self):
        self.assertEqual(await drive(self.agent), ("desktop_shortcut_sent", "ctrl+t"))
        self.session.call.assert_awaited_once_with("Shortcut", shortcut="ctrl+t")
        self.agent.point.assert_called_once_with("key", (0, 0))
        self.assertEqual(self.session.target, 17)

    async def test_blocked(self):
        for offline, target, path in (
            (True, None, "chrome.exe"),
            (False, 19, "chrome.exe"),
            (False, None, "notepad.exe"),
            (False, None, ""),
        ):
            self.agent.offline = offline
            self.session.target = target
            self.path.return_value = path
            with self.assertRaises(DesktopError):
                await drive(self.agent)
            self.session.call.assert_not_awaited()
