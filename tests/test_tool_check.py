import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from PySide6.QtWidgets import QApplication

from fairy import tool_check
from fairy.core import Failure, FairyError, Profile, Provider
from fairy.providers import ChatProvider
from tests import test_desktop as desktop

until = desktop.until


class ToolCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_the_model_check_says_what_is_wrong(self):
        window = self.window()
        window.profile = Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny")
        api = ChatProvider(window.profile, "")
        for answer, state, words in (
            (AsyncMock(return_value=[window.profile.model]), tool_check.OK, window.profile.model),
            (AsyncMock(return_value=["another"]), tool_check.WARN, "ไม่พบ"),
            (AsyncMock(side_effect=FairyError(Failure.UNAVAILABLE)), tool_check.WARN, "ติดต่อ"),
        ):
            with patch.object(api, "models", answer):
                check = asyncio.run(tool_check.model_check(api))
            self.assertEqual(check.state, state)
            self.assertIn(words, check.detail)

    def test_switched_off_tools_are_off_and_one_broken_check_hides_none(self):
        window = self.window()
        self.store.set_preference("desktop_control", "0")
        self.store.set_preference("web_mode", "offline")
        with (
            patch.object(window.camera, "refresh_cameras", return_value=[]),
            patch.object(tool_check, "microphone", side_effect=OSError("no device")),
        ):
            found = {check.name: check for check in tool_check.local_checks(window)}
        self.assertEqual(len(found), 10)
        self.assertEqual(found["ควบคุมหน้าจอ"].state, tool_check.OFF)
        self.assertEqual(found["ค้นเว็บ"].state, tool_check.OFF)
        self.assertEqual(found["ไมโครโฟน"].state, tool_check.WARN)
        self.assertIn("OSError", found["ไมโครโฟน"].detail)

    def test_the_window_lists_problems_first_and_changes_nothing(self):
        window = self.window()
        window.profile = Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny")
        before = self.store.preference("desktop_control")
        checks = [
            tool_check.Check("ก", tool_check.OK, "ดี"),
            tool_check.Check("ข", tool_check.WARN, "เสีย", "ซ่อม"),
        ]
        with (
            patch.object(tool_check, "local_checks", return_value=checks),
            patch.object(ChatProvider, "models", AsyncMock(return_value=[window.profile.model])),
        ):
            dialog = tool_check.ToolCheckDialog(window)
            self.addCleanup(dialog.close)
            until(lambda: dialog.worker is None)
        shown = [
            dialog.rows.itemAt(i).widget().accessibleName()
            for i in range(dialog.rows.count())
            if dialog.rows.itemAt(i).widget()
        ]
        self.assertTrue(shown[0].startswith("ข ต้องแก้"))
        self.assertTrue(shown[1].startswith("โมเดลแชต ใช้ได้"))
        self.assertEqual(dialog.summary.text(), "ต้องแก้ 1 อย่าง")
        self.assertEqual(self.store.preference("desktop_control"), before)
        self.assertIn("toolcheck", window.nav)


if __name__ == "__main__":
    unittest.main()
