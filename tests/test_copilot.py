"""Regression tests for Fairy Live Co-Pilot overlay and mid-task steering."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import copilot_overlay, window_tools
from fairy.core import Profile, Provider
from fairy.credentials import Credentials
from fairy.storage import Storage
from fairy.window import MainWindow


class CopilotPureTests(unittest.TestCase):
    def test_steer_request_detection_in_thai_and_english(self):
        for yes in (
            "เปลี่ยนเป็นเปิด Notepad",
            "เปลี่ยนไปทำอย่างอื่น",
            "เอาใหม่ เปิด Spotify",
            "ไม่ต้องแล้ว ปิดเลย",
            "switch to Chrome",
            "instead open Calculator",
            "change to dark mode",
        ):
            self.assertTrue(copilot_overlay.is_steer_request(yes), yes)
        for no in ("สวัสดี", "ช่วยสรุปไฟล์นี้", "เปิดยูทูป", ""):
            self.assertFalse(copilot_overlay.is_steer_request(no), no)

    def test_strip_steer_prefix_and_cancel_only(self):
        self.assertEqual(copilot_overlay.strip_steer_prefix("เปลี่ยนเป็นเปิด Notepad"), "เปิด Notepad")
        self.assertEqual(copilot_overlay.strip_steer_prefix("เอาใหม่ เปิด Spotify"), "เปิด Spotify")
        self.assertEqual(copilot_overlay.strip_steer_prefix("switch to Chrome"), "Chrome")
        self.assertEqual(copilot_overlay.strip_steer_prefix("instead, open Calculator"), "open Calculator")
        self.assertEqual(copilot_overlay.strip_steer_prefix("เปิดเครื่องคิดเลขแทน"), "เปิดเครื่องคิดเลขแทน")
        for cancel_phrase in ("ไม่ต้องแล้ว", "ไม่ต้องแล้วครับ", "หยุดแล้ว", "never mind", "cancel it"):
            self.assertEqual(copilot_overlay.strip_steer_prefix(cancel_phrase), "", cancel_phrase)

    def test_callout_label_formatting(self):
        self.assertEqual(copilot_overlay.format_callout("click", "Save", "th"), "Save")
        self.assertEqual(copilot_overlay.format_callout("click", "Save", "th", step=2), "ขั้นที่ 2 · Save")
        self.assertEqual(copilot_overlay.format_callout("type", "hello", "en", step=1), "Step 1 · hello")
        self.assertEqual(copilot_overlay.format_callout("move", "", "th"), "กำลังเล็ง")
        self.assertEqual(copilot_overlay.format_callout("move", "", "en", step=3), "Step 3 · Aiming")


class CopilotOverlayAndWiringTests(unittest.TestCase):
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
        self.window = MainWindow(self.store, Credentials(f"FairyAI-Copilot-{uuid4()}"))
        self.window.show()
        self.addCleanup(self.window.close)
        QTest.qWait(30)

    def test_overlay_is_click_through_and_shows_numbered_callouts(self):
        overlay = copilot_overlay.CopilotOverlay(motion=False)
        self.addCleanup(overlay.shutdown)
        flags = overlay.windowFlags()
        self.assertTrue(bool(flags & Qt.WindowType.WindowTransparentForInput))
        self.assertTrue(bool(flags & Qt.WindowType.WindowDoesNotAcceptFocus))

        overlay.show_callouts(
            [
                copilot_overlay.Callout(120, 140, "กดตรงนี้", step=1, kind="guide"),
                copilot_overlay.Callout(260, 200, "แล้วพิมพ์ชื่อ", step=2, kind="guide"),
            ],
            duration_ms=5000,
        )
        QTest.qWait(20)
        self.assertTrue(overlay.isVisible())
        self.assertEqual(len(overlay.callouts), 2)
        overlay.clear()
        self.assertFalse(overlay.isVisible())
        self.assertEqual(overlay.callouts, [])

    def test_toggle_copilot_and_mid_task_steering(self):
        self.assertFalse(window_tools.copilot_enabled(self.window))
        self.assertTrue(window_tools.toggle_copilot(self.window))
        self.assertTrue(window_tools.copilot_enabled(self.window))

        items = window_tools.build_palette_items(self.window)
        self.assertTrue(any("Co-Pilot" in it.title and "(เปิด)" in it.title for it in items))

        # Simulate a running worker and steer mid-task
        fake_worker = MagicMock()
        self.window.worker = fake_worker
        res = self.window.send(quick_prompt="เปิดเครื่องคิดเลขแทน")
        self.assertTrue(res)
        fake_worker.cancel.assert_called_once()
        self.assertEqual(self.window.pending_steer, "เปิดเครื่องคิดเลขแทน")

        # Turn off Co-Pilot: ordinary message while busy is ignored (backward compatible)
        self.window.pending_steer = None
        window_tools.toggle_copilot(self.window)
        fake_worker.reset_mock()
        res_off = self.window.send(quick_prompt="คำถามทั่วไป")
        self.assertIsNone(res_off)
        fake_worker.cancel.assert_not_called()

        # Explicit steer phrase still works even with Co-Pilot off and strips redirect prefix
        res_steer = self.window.send(quick_prompt="เปลี่ยนเป็นเปิด Notepad")
        self.assertTrue(res_steer)
        fake_worker.cancel.assert_called_once()
        self.assertEqual(self.window.pending_steer, "เปิด Notepad")

        # Cancel-only steer cancels without re-sending
        fake_worker.reset_mock()
        self.window.pending_steer = None
        res_cancel = self.window.send(quick_prompt="ไม่ต้องแล้วครับ")
        self.assertTrue(res_cancel)
        fake_worker.cancel.assert_called_once()
        self.assertIsNone(self.window.pending_steer)
        self.window.worker = None
        self.window.pending_steer = None

    def test_submit_button_stays_enabled_for_mid_task_steering_in_copilot_mode(self):
        fake_worker = MagicMock()
        self.window.worker = fake_worker
        self.window.input.setPlainText("เปิด Notepad แทน")

        # Co-Pilot OFF -> submit disabled while busy
        self.store.set_preference("copilot_mode", "0")
        self.window.refresh_controls()
        self.assertFalse(self.window.submit.isEnabled())

        # Co-Pilot ON -> submit enabled while busy so user can click to steer
        self.store.set_preference("copilot_mode", "1")
        self.window.refresh_controls()
        self.assertTrue(self.window.submit.isEnabled())

        self.window.worker = None
        self.window.input.clear()

    def test_copilot_progress_feeds_live_step_badge_into_overlay(self):
        self.store.set_preference("copilot_mode", "1")
        self.window._on_copilot_progress('คลิก "Save"', 2, 40)
        self.assertEqual(self.window.copilot_step_label, 'คลิก "Save"')
        self.assertEqual(self.window.copilot_step_num, 2)

        self.window.copilot_overlay = copilot_overlay.CopilotOverlay(motion=False)
        self.addCleanup(self.window.copilot_overlay.shutdown)
        self.window._on_copilot_cursor("click", 200, 220)
        self.assertEqual(len(self.window.copilot_overlay.callouts), 1)
        self.assertEqual(self.window.copilot_overlay.callouts[0].label, 'ขั้นที่ 2 · คลิก "Save"')
        self.window.copilot_overlay.clear()

    def test_live_hud_shows_busy_mic_hearing_partial_and_level(self):
        self.store.set_preference("copilot_mode", "1")
        self.store.set_preference("voice_duplex", "1")
        fake_worker = MagicMock()
        self.window.worker = fake_worker

        self.window.voice.handle_event("begin", "")
        self.assertTrue(self.window.island.mic_hearing)
        self.assertIn("กำลังฟังคุณพูด", self.window.island.status_text)

        self.window.voice.handle_event("level", 0.65)
        self.assertAlmostEqual(self.window.island.activity_dots.level, 0.65, places=2)

        self.window.voice.handle_event("partial", "เปลี่ยนเป็นเปิด")
        self.assertIn("เปลี่ยนเป็นเปิด", self.window.island.heard_live)
        self.assertIn("เปลี่ยนเป็นเปิด", self.window.island.status_text)

        self.window.island.clear_live_voice()
        self.window.worker = None


if __name__ == "__main__":
    unittest.main()
