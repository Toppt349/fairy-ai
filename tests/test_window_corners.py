"""The main window has rounded corners (it is frameless and translucent), square only when maximised or full screen."""

import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy.window import WINDOW_RADIUS
from tests import test_desktop as desktop


class WindowCornerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def shot(self, window):
        window.resize(1000, 640)
        window.show()
        self.app.processEvents()
        return window.grab().toImage()

    def test_the_four_corners_are_clear_and_the_middle_is_not(self):
        image = self.shot(self.window())
        w, h = image.width() - 1, image.height() - 1
        for x, y in ((0, 0), (w, 0), (0, h), (w, h)):
            self.assertEqual(image.pixelColor(x, y).alpha(), 0, (x, y))
        self.assertGreater(image.pixelColor(w // 2, h // 2).alpha(), 200)
        # Straight along the edge, past the curve, the glass edge is drawn
        self.assertGreater(image.pixelColor(w // 2, 0).alpha(), 40)
        self.assertGreater(image.pixelColor(WINDOW_RADIUS + 6, WINDOW_RADIUS + 6).alpha(), 200)

    def test_a_maximised_window_has_square_corners(self):
        window = self.window()
        with patch.object(type(window), "isMaximized", lambda self: True):
            image = self.shot(window)
        self.assertGreater(image.pixelColor(0, 0).alpha(), 40)


if __name__ == "__main__":
    unittest.main()
