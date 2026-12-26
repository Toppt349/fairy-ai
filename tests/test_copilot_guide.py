"""Regression tests for Skydive-style On-Screen Guide (point without clicking) & Mouse Takeover."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import copilot_guide, copilot_overlay, window_tools
from fairy.core import Profile, Provider
from fairy.credentials import Credentials
from fairy.storage import Storage
from fairy.window import MainWindow


class CopilotGuidePureTests(unittest.TestCase):
    def test_guide_target_detection_thai_and_english(self):
        self.assertEqual(copilot_guide.guide_target("ปุ่มบันทึกอยู่ตรงไหน"), "บันทึก")
        self.assertEqual(copilot_guide.guide_target("ชี้ช่องค้นหาให้หน่อย"), "ช่องค้นหา")
        self.assertEqual(copilot_guide.guide_target("ไฮไลต์เมนูตั้งค่าบนหน้าจอ"), "เมนูตั้งค่า")
        self.assertEqual(copilot_guide.guide_target("where is the save button?"), "save button")
        self.assertEqual(copilot_guide.guide_target("point to settings on screen"), "settings")
        self.assertEqual(copilot_guide.guide_target("highlight search box"), "search box")
        for non_guide in ("เปิด Notepad", "คลิกปุ่มบันทึก", "สวัสดี", "ช่วยสรุปไฟล์นี้"):
            self.assertEqual(copilot_guide.guide_target(non_guide), "", non_guide)

    def test_match_elements_uses_bilingual_synonyms_and_role_hints(self):
        elements = [
            copilot_guide.Element("File", "menu item", 40, 30, "Notepad"),
            copilot_guide.Element("Save", "button", 420, 90, "Notepad"),
            copilot_guide.Element("Search", "edit", 300, 60, "Notepad"),
            copilot_guide.Element("Settings", "button", 900, 50, "Notepad"),
        ]
        save_hits = copilot_guide.match_elements("ปุ่มบันทึก", elements)
        self.assertEqual(len(save_hits), 1)
        self.assertEqual(save_hits[0].name, "Save")

        search_hits = copilot_guide.match_elements("ช่องค้นหา", elements)
        self.assertEqual(len(search_hits), 1)
        self.assertEqual(search_hits[0].name, "Search")

        settings_hits = copilot_guide.match_elements("ตั้งค่า", elements)
        self.assertEqual(len(settings_hits), 1)
        self.assertEqual(settings_hits[0].name, "Settings")

    def test_mouse_takeover_guard_settle_jitter_and_trigger(self):
        guard = copilot_guide.MouseTakeoverGuard(threshold_px=55)
        guard.note_fairy_move(400, 300, now=10.0)

        # Within settle window (< 0.65s): must not trigger even if far
        self.assertFalse(guard.check_human_takeover((700, 600), now=10.20))
        # First sample after settle locks the resting anchor (even if mouse never moved to 400,300)
        self.assertFalse(guard.check_human_takeover((405, 305), now=10.75))
        # Tiny jitter (< 55px) from anchor: must not trigger
        self.assertFalse(guard.check_human_takeover((425, 320), now=10.90))
        # Intentional human movement (>= 55px from anchor): triggers immediately
        self.assertTrue(guard.check_human_takeover((520, 310), now=11.00))
        self.assertTrue(guard.triggered)

    def test_speed_command_detection_and_factors(self):
        for fast in ("เร่งหน่อย", "เร็วกว่านี้", "เร็วสุด", "ทำเร็ว ๆ", "speed up", "faster", "go faster"):
            self.assertEqual(copilot_guide.speed_command(fast), "fast", fast)
        for slow in ("ช้าลงหน่อย", "ค่อย ๆ ทำ", "slow down", "slower"):
            self.assertEqual(copilot_guide.speed_command(slow), "slow", slow)
        for normal in ("ความเร็วปกติ", "normal speed"):
            self.assertEqual(copilot_guide.speed_command(normal), "normal", normal)
        for other in ("เปิด Notepad", "เปลี่ยนเป็นเปิด Chrome", "สวัสดี"):
            self.assertEqual(copilot_guide.speed_command(other), "", other)
        self.assertLess(copilot_guide.speed_factor("fast"), copilot_guide.speed_factor("normal"))
        self.assertGreater(copilot_guide.speed_factor("slow"), copilot_guide.speed_factor("normal"))


class CopilotGuideWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def setUp(self):
        self.base = tempfile.TemporaryDirectory()
        self.addCleanup(self.base.cleanup)
        base = Path(self.base.name)
        self.store = Storage(base / "f.sqlite3")
        self.addCleanup(self.store.close)
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        self.store.set_preference("reply_sound", "0")
        self.store.set_preference("music_island", "0")
        self.store.set_preference("auto_title", "0")
        folder = patch.object(MainWindow, "code_data_dir", staticmethod(lambda: base / "code"))
        folder.start()
        self.addCleanup(folder.stop)
        self.window = MainWindow(self.store, Credentials(f"FairyAI-Guide-{uuid4()}"))
        self.window.show()
        self.addCleanup(self.window.close)
        QTest.qWait(30)

    def test_run_copilot_guide_highlights_element_without_clicking(self):
        fake_elements = [copilot_guide.Element("Save", "button", 320, 140, "Notepad")]
        with patch.object(copilot_guide, "scan_visible_elements", return_value=("Notepad", fake_elements)):
            reply = window_tools.run_copilot_guide(self.window, "ปุ่มบันทึก")
        self.assertIn("Save", reply)
        self.assertIn("ไม่ได้คลิกแทน", reply)
        self.assertIsNotNone(self.window.copilot_overlay)
        self.assertEqual(len(self.window.copilot_overlay.callouts), 1)
        self.assertEqual(self.window.copilot_overlay.callouts[0].kind, "guide")
        self.assertEqual(self.window.copilot_overlay.callouts[0].step, 1)
        self.window.copilot_overlay.clear()

    def test_a_thing_of_known_size_is_framed_in_logical_pixels(self):
        known = copilot_guide.Element("Save", "button", 300, 150, "Notepad", 120, 60)
        unknown = copilot_guide.Element("File", "menu item", 40, 30, "Notepad")
        first, second = copilot_guide.build_callouts([known, unknown], physical_to_logical=lambda x, y: (x / 1.5, y / 1.5))
        self.assertEqual((first.shape, first.x, first.y, first.width, first.height), ("box", 200, 100, 80, 40))
        self.assertEqual(second.shape, "ring")

    def test_shared_mouse_disables_ui_takeover_poll(self):
        self.store.set_preference("desktop_shared_mouse", "1")
        fake_worker = MagicMock()
        fake_worker.desktop = True
        self.window.worker = fake_worker
        try:
            with patch.object(self.window.takeover_guard, "check_human_takeover", return_value=True):
                self.window._check_mouse_takeover()
            fake_worker.cancel.assert_not_called()
        finally:
            self.window.worker = None

    def test_mouse_takeover_cancels_active_desktop_worker_and_clears_overlay(self):
        fake_worker = MagicMock()
        fake_worker.desktop = True
        self.window.worker = fake_worker
        self.window.copilot_overlay = copilot_overlay.CopilotOverlay(motion=False)
        self.addCleanup(self.window.copilot_overlay.shutdown)
        self.window.copilot_overlay.show_callouts([copilot_overlay.Callout(300, 300, "ตรงนี้")])

        self.window.takeover_guard.note_fairy_move(300, 300, now=1.0)
        # First poll after settle locks anchor at (300, 300); second poll sees user moved to (500, 300)
        with patch.object(copilot_guide, "current_cursor_pos", side_effect=[(300, 300), (500, 300)]):
            with patch("fairy.copilot_guide.time.monotonic", return_value=2.0):
                self.window._check_mouse_takeover()
                fake_worker.cancel.assert_not_called()
                self.window._check_mouse_takeover()

        fake_worker.cancel.assert_called_once()
        self.assertEqual(self.window.copilot_overlay.callouts, [])
        self.assertIn("คืนการควบคุม", self.window.status.text())
        self.window.worker = None

    def test_live_mid_task_speed_command_updates_pace_without_cancelling_worker(self):
        fake_worker = MagicMock()
        self.window.worker = fake_worker
        self.assertEqual(self.window.copilot_speed, "normal")
        self.assertEqual(self.window._copilot_pace(), 1.0)

        res = self.window.send(quick_prompt="เร่งหน่อย")
        self.assertTrue(res)
        fake_worker.cancel.assert_not_called()
        self.assertEqual(self.window.copilot_speed, "fast")
        self.assertEqual(self.window._copilot_pace(), 0.35)
        self.assertIn("เร็วสุด", self.window.status.text())

        res_slow = self.window.send(quick_prompt="ช้าลงหน่อย")
        self.assertTrue(res_slow)
        fake_worker.cancel.assert_not_called()
        self.assertEqual(self.window.copilot_speed, "slow")
        self.assertEqual(self.window._copilot_pace(), 1.6)
        self.window.worker = None

        # Cycle speed via Quick Tools / Palette helper
        self.assertEqual(window_tools.cycle_copilot_speed(self.window), "normal")
        items = window_tools.build_palette_items(self.window)
        self.assertTrue(any("ความเร็ว Co-Pilot" in it.title for it in items))

    def test_one_click_live_session_enables_all_and_restores_previous_prefs(self):
        self.store.set_preference("copilot_mode", "0")
        self.store.set_preference("voice_duplex", "0")
        self.store.set_preference("voice_tts", "0")
        self.store.set_preference("voice_auto", "0")
        self.assertFalse(window_tools.live_session_active(self.window))
        self.assertFalse(self.window.live_button.isChecked())

        with patch.object(self.window.voice, "start") as mock_start, patch.object(
            self.window.voice, "stop"
        ) as mock_stop:
            self.assertTrue(window_tools.toggle_live_session(self.window))
            self.assertTrue(window_tools.live_session_active(self.window))
            self.assertTrue(self.window.live_button.isChecked())
            self.assertIn("ผู้ช่วยสด", self.window.live_button.text())
            self.assertEqual(self.store.preference("copilot_mode"), "1")
            self.assertEqual(self.store.preference("voice_duplex"), "1")
            self.assertEqual(self.store.preference("voice_tts"), "1")  # The user asked for spoken answers here (2026-12-23)
            self.assertEqual(self.store.preference("voice_auto"), "1")
            mock_start.assert_called_once_with(True)

            items = window_tools.build_palette_items(self.window)
            self.assertTrue(any("1 คลิก" in it.title and "(เปิดอยู่)" in it.title for it in items))

            # Turning OFF restores previous preferences cleanly
            self.assertFalse(window_tools.toggle_live_session(self.window))
            self.assertFalse(window_tools.live_session_active(self.window))
            self.assertFalse(self.window.live_button.isChecked())
            self.assertEqual(self.store.preference("copilot_mode"), "0")
            self.assertEqual(self.store.preference("voice_duplex"), "0")
            self.assertEqual(self.store.preference("voice_tts"), "0")
            self.assertEqual(self.store.preference("voice_auto"), "0")
            mock_stop.assert_not_called()  # voice.process was None in test


if __name__ == "__main__":
    unittest.main()
