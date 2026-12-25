"""The big window's cross puts it away and leaves Fairy running with her Island."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from tests import test_desktop as desktop


class CloseToIslandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def cross(self, window):
        QTest.mouseClick(window.chrome[-1][0], Qt.MouseButton.LeftButton)

    def test_the_cross_hides_the_window_and_keeps_the_island_and_a_tray_icon(self):
        window = self.window()
        self.cross(window)
        self.assertFalse(window.isVisible())
        self.assertFalse(window.closing)
        self.assertTrue(window.island.isVisible())
        self.assertTrue(window.tray.isVisible())
        window.island.open_chat()
        self.assertTrue(window.isVisible())

    def test_the_island_shows_even_when_it_was_switched_off_and_goes_back_after(self):
        window = self.window()
        window.island_toggle.setChecked(False)
        self.cross(window)
        self.assertTrue(window.island.isVisible())
        self.assertEqual(self.store.preference("island"), "0")  # The choice is not changed
        window.island.open_chat()
        self.assertFalse(window.island.isVisible())

    def test_the_tray_panel_opens_the_chat_again_or_quits(self):
        window = self.window()
        self.cross(window)
        window.tray.panel.chat.click()
        self.assertTrue(window.isVisible())
        self.cross(window)
        with patch.object(QApplication, "exit") as leave:
            self.app.setQuitOnLastWindowClosed(False)  # As the running app does
            self.addCleanup(self.app.setQuitOnLastWindowClosed, True)
            window.tray.panel.quit.click()
        self.assertTrue(window.closing)
        self.assertFalse(window.tray.isVisible())
        self.assertFalse(window.island.isVisible())
        leave.assert_called_once()

    def test_the_window_opens_on_windows_10(self):
        old = SimpleNamespace(build=19045)  # Nothing asks for the window's handle there before the window does
        with patch("fairy.material.sys.getwindowsversion", return_value=old):
            window = self.window()
        self.assertIsNotNone(window.windowHandle())

    def test_the_cross_says_what_it_does(self):
        window = self.window()
        self.assertEqual(window.chrome[-1][0].toolTip(), window.t("close_hide"))


if __name__ == "__main__":
    unittest.main()
