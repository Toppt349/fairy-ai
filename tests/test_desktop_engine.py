import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from fairy import desktop_control, desktop_engine


class DesktopEngineTests(unittest.TestCase):
    def test_settings_uri_fast_path_thai_and_english(self):
        self.assertEqual(
            desktop_engine.settings_uri("เปิด Windows Settings แล้วไปที่หมวด Display"),
            ("ms-settings:display", "Display"),
        )
        self.assertEqual(
            desktop_engine.settings_uri("เปิดการตั้งค่าไปที่การตั้งค่าส่วนบุคคล"),
            ("ms-settings:personalization", "Personalization"),
        )
        self.assertEqual(
            desktop_engine.settings_uri("Open Windows Settings and go to System"),
            ("ms-settings:system", "System"),
        )
        self.assertEqual(
            desktop_engine.settings_uri("เปิด Windows Settings"),
            ("ms-settings:home", "Settings"),
        )
        # Multi-app tasks must stay in Agent, NOT fast-path
        self.assertIsNone(
            desktop_engine.settings_uri(
                "Open Windows Settings, go to About, then open Notepad and write the RAM"
            )
        )
        self.assertIsNone(desktop_engine.settings_uri("เปิด Notepad พิมพ์สวัสดี"))
        # A page address must not swallow the steps after it
        self.assertIsNone(desktop_engine.settings_uri("เปิด Settings แล้วกด System แล้วกด Display แล้วกด Night light"))
        self.assertIsNone(desktop_engine.settings_uri("เปิด Settings แล้วหาว่าเครื่องนี้มีแรมเท่าไหร่"))
        self.assertEqual(desktop_engine.settings_uri("เปิด Settings แล้วกด Display")[1], "Display")

    def test_settings_uri_executes_whitelisted_scheme_only(self):
        opened = []
        plan = desktop_control.command("เปิด Windows Settings แล้วไปที่หมวด Display", [])
        self.assertIsNotNone(plan)
        self.assertEqual(plan.action, "settings_uri")
        self.assertEqual(plan.target, "ms-settings:display")
        with patch.object(desktop_control, "program_window", return_value=7), patch.object(desktop_control, "bring_front", AsyncMock()):
            key, value = asyncio.run(
                desktop_control.execute(plan, lambda *_: None, open_website=opened.append)
            )
        self.assertEqual(key, "desktop_opened_result")
        self.assertIn("Display", value)
        self.assertEqual(opened, ["ms-settings:display"])

        # Reject non-ms-settings scheme even if crafted manually
        bad = desktop_control.Command("settings_uri", "file:///C:/Windows/win.ini", "bad")
        with self.assertRaises(desktop_control.DesktopError):
            asyncio.run(desktop_control.execute(bad, lambda *_: None, open_website=opened.append))

    def test_task_checklist_splits_and_advances_subgoals(self):
        single = desktop_engine.TaskChecklist("เปิด Calculator")
        self.assertFalse(single.active)
        self.assertEqual(single.format_progress(), "")

        cl = desktop_engine.TaskChecklist(
            'เปิด Calculator คำนวณ 50 บวก 25 แล้วเปิด Notepad พิมพ์ว่า "75" จากนั้นเปลี่ยนคำว่า 75 เป็น 100'
        )
        self.assertTrue(cl.active)
        self.assertEqual(len(cl.items), 3)
        self.assertIn("[→] 1.", cl.format_progress())

        cl.note_action({"do": "open_app", "name": "Calculator"}, "Opened Calculator")
        self.assertTrue(cl.items[0].done)
        self.assertIn("[✓] 1.", cl.format_progress())
        self.assertIn("[→] 2.", cl.format_progress())

        # Skipped action must NOT mark a sub-goal done
        cl.note_action({"do": "type", "text": "75"}, "Skipped: not a text box")
        self.assertFalse(cl.items[1].done)

    def test_pixel_diff_detects_visual_change_and_rejects_mismatches(self):
        same = bytes([100] * 4000)
        changed = bytes([100] * 2000 + [200] * 2000)
        self.assertEqual(desktop_engine.pixel_diff(same, same), 0.0)
        self.assertGreater(desktop_engine.pixel_diff(same, changed), 10.0)
        self.assertEqual(desktop_engine.pixel_diff(b"", same), -1.0)
        self.assertEqual(desktop_engine.pixel_diff(b"abc", b"ab"), -1.0)

    def test_wait_for_foreground_returns_immediately_on_match(self):
        seq = iter(["Calculator", "Calculator", "Untitled - Notepad"])
        found = asyncio.run(
            desktop_engine.wait_for_foreground(
                "Notepad",
                "Calculator",
                timeout=1.0,
                poll=0.005,
                title_fn=lambda: next(seq, "Untitled - Notepad"),
            )
        )
        self.assertEqual(found, "Untitled - Notepad")


if __name__ == "__main__":
    unittest.main()
