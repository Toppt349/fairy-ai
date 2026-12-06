"""Pointing at things on the screen, inside the app (finding and drawing are faked; no real window is read)."""

import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy import ar_screen
from fairy.ar_screen import Target
from fairy.screen_ask import WindowTarget
from tests import test_desktop as desktop
from tests import test_mind_app

OTHER = WindowTarget(5, 4242, "Notepad - notes.txt")
SAVE = Target(100, 80, 80, 30, "Save", "button")


class PointingInTheApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model
    ready = test_mind_app.InTheApp.ready
    say = test_mind_app.InTheApp.say

    @staticmethod
    def settle(window):
        desktop.until(lambda: not window.capturing)
        desktop.until(lambda: window.worker is None)

    def point(self, text, controls=(SAVE,), windows=(OTHER,), allow=True):
        window = self.ready()
        patches = [
            patch("fairy.window.screen_ask.window_targets", return_value=list(windows)),
            patch("fairy.ar_screen.scan_window", return_value=list(controls)),
            patch("fairy.window.screen_ocr.available_languages", return_value=[]),
        ]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        with patch.object(window, "confirm", return_value=allow) as ask:
            self.say(window, text)
            self.settle(window)
        return window, ask, self.store.messages(window.conversation)[-1].content

    def test_first_use_asks_and_a_yes_draws_a_ring_and_is_remembered(self):
        window, ask, answer = self.point("ชี้ปุ่ม Save")
        ask.assert_called_once()
        self.assertEqual(self.store.preference("ar_screen_on", "0"), "1")
        self.assertEqual(len(window.ar_overlays), 1)
        self.assertEqual(window.ar_overlays[0].targets[0].name, "Save")
        self.assertIn("Save", answer)
        with patch.object(window, "confirm", side_effect=AssertionError("asked twice")):
            self.say(window, "ชี้ Save")
            self.settle(window)
        self.assertEqual(len(window.ar_overlays), 1)
        window.clear_ar()

    def test_a_no_draws_nothing(self):
        window, _, answer = self.point("ชี้ปุ่ม Save", allow=False)
        self.assertEqual(window.ar_overlays, [])
        self.assertEqual(answer, window.t("ar_refused"))
        self.assertEqual(self.store.preference("ar_screen_on", "0"), "0")

    def test_not_found_says_so_and_draws_nothing(self):
        window, _, answer = self.point("ชี้ปุ่มส่งออก")
        self.assertEqual(window.ar_overlays, [])
        self.assertIn("ส่งออก", answer)
        self.assertIn("Notepad", answer)

    def test_only_fairy_open_or_a_secret_window_is_not_read(self):
        window, _, answer = self.point("ชี้ปุ่ม Save", windows=[WindowTarget(1, 1, "Fairy AI")])
        self.assertEqual(answer, window.t("ar_no_window"))
        window, _, answer = self.point("ชี้ปุ่ม Save", windows=[WindowTarget(2, 9, "Bank - รหัสผ่าน")])
        self.assertEqual(answer, window.t("ar_secret"))

    def test_clear_and_off(self):
        window, _, _ = self.point("ชี้ปุ่ม Save")
        self.say(window, "เลิกชี้")
        self.app.processEvents()
        self.assertEqual(window.ar_overlays, [])
        self.say(window, "ปิดการชี้หน้าจอ")
        self.assertEqual(self.store.preference("ar_screen_on", "0"), "0")

    def test_scaled_screen_points_are_converted_before_drawing(self):
        window = self.ready()
        with patch("fairy.window.physical_to_logical", lambda x, y: (x / 2, y / 2)):
            text = window.draw_ar([Target(200, 160, 160, 60, "Save", "button")], "Save")
        overlay = window.ar_overlays[0]
        self.assertEqual((overlay.targets[0].x, overlay.targets[0].w), (100, 80))
        self.assertIn("Save", text)
        window.clear_ar()


class OverlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_ignores_input_and_closes_by_itself(self):
        from PySide6.QtCore import QRect, Qt

        overlay = ar_screen.Overlay(QRect(0, 0, 400, 300), [SAVE], motion=False, seconds=1)
        self.assertTrue(overlay.windowFlags() & Qt.WindowType.WindowTransparentForInput)
        overlay.show()
        self.assertTrue(overlay.ender.isActive())
        self.assertFalse(overlay.pulse.isActive())  # reduced motion: no pulsing
        self.assertEqual(overlay.ender.interval(), 1000)
        overlay.close()


if __name__ == "__main__":
    unittest.main()
