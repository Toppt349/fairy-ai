"""The Island's pixel-hologram shimmer: drawn only while Fairy works or under the pointer, calm in the middle, never idle, off in Eco/off/motion off."""

import unittest
from unittest.mock import patch

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath
from PySide6.QtWidgets import QApplication

from fairy import island_pixels
from tests import test_desktop as desktop

RECT = QRectF(0, 0, 200, 40)
INK = QColor("#5de0ff")


def alpha_total(image, left=0, right=None):
    right = image.width() if right is None else right
    return sum(
        image.pixelColor(x, y).alpha() for x in range(left, right) for y in range(image.height())
    )


class DrawingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def drawn(self, seconds, level, setting="medium"):
        image = QImage(200, 40, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        shape = QPainterPath()
        shape.addRoundedRect(RECT, 12, 12)
        painter = QPainter(image)
        island_pixels.paint(painter, shape, RECT, INK, seconds, level, setting)
        painter.end()
        return image

    def test_it_draws_inside_the_outline_and_fades_with_level_and_setting(self):
        full = self.drawn(1.0, 1.0)
        self.assertGreater(alpha_total(full), 0)
        self.assertEqual(full.pixelColor(0, 0).alpha(), 0)  # The rounded corner stays clear
        self.assertEqual(alpha_total(self.drawn(1.0, 0.0)), 0)
        self.assertEqual(alpha_total(self.drawn(1.0, 1.0, "off")), 0)
        light, medium, heavy = (
            alpha_total(self.drawn(1.0, 1.0, s)) for s in ("light", "medium", "full")
        )
        self.assertLess(light, medium)
        self.assertLess(medium, heavy)

    def test_the_middle_is_calmer_than_the_ends(self):
        image = self.drawn(
            1.0, 1.0
        )  # Seconds 1.0: the sweep is not yet across the capsule's middle
        ends = alpha_total(image, 12, 52) + alpha_total(image, 148, 188)
        middle = alpha_total(image, 80, 120) * 2
        self.assertGreater(ends, middle * 1.5)

    def test_a_sweep_of_light_crosses_and_then_rests(self):
        self.assertEqual(island_pixels.sweep_at(island_pixels.SWEEP_EVERY * 0.99), -1.0)
        crossing = [island_pixels.sweep_at(t / 10) for t in range(0, 30)]
        self.assertTrue(any(0 <= x <= 1 for x in crossing))
        self.assertAlmostEqual(
            island_pixels.sweep_at(5.0), island_pixels.sweep_at(5.0 + island_pixels.SWEEP_EVERY)
        )

    def test_a_glitch_is_short_rare_and_repeats_exactly(self):
        every = island_pixels.GLITCH_EVERY
        self.assertTrue(island_pixels.glitches(RECT, every * 3 + 0.05))
        self.assertEqual(island_pixels.glitches(RECT, every * 3 + 1.0), [])
        self.assertEqual(
            island_pixels.glitches(RECT, every + 0.05), island_pixels.glitches(RECT, every + 0.05)
        )
        for block in island_pixels.glitches(RECT, every * 3 + 0.05):
            self.assertTrue(RECT.adjusted(0, 0, 40, 0).contains(block))


class InTheIslandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def island(self, motion=True):
        window = self.window()
        window.motion_enabled = motion
        island = window.island
        island.show()
        island.expand(False)
        return window, island

    def test_idle_shows_nothing_work_shows_it_and_off_eco_or_no_motion_never(self):
        window, island = self.island()
        self.assertEqual(island.holo_goal(), 0.0)
        with patch.object(window, "worker", object()):
            self.assertEqual(island.holo_goal(), 1.0)
            for _ in range(80):
                island.advance_holo()
            self.assertGreater(island.holo_level, 0.9)
            self.assertIsNotNone(island.grab())  # paints with the shimmer on
            window.island_holo = "off"
            self.assertEqual(island.holo_goal(), 0.0)
            window.island_holo = "medium"
            window.quality = "Eco"
            self.assertEqual(island.holo_goal(), 0.0)
            window.quality = "Balanced"
            window.motion_enabled = False
            self.assertEqual(island.holo_goal(), 0.0)
        for _ in range(120):
            island.advance_holo()
        self.assertEqual(island.holo_level, 0.0)  # It settles back to nothing when the work ends

    def test_an_open_island_steps_the_shimmer_back_so_the_reply_can_be_read(self):
        window, island = self.island()
        with patch.object(window, "worker", object()):
            compact = island.holo_goal()
            island.phase = 1.0
            self.assertLess(island.holo_goal(), compact / 2)

    def test_hiding_the_island_stops_the_timer_and_clears_the_level(self):
        _, island = self.island()
        island.holo_level = 0.8
        island.hide()
        self.assertFalse(island.holo_tick.isActive())
        self.assertEqual(island.holo_level, 0.0)

    def test_the_setting_is_read_when_settings_apply(self):
        window = self.window()
        self.assertEqual(window.island_holo, "medium")


if __name__ == "__main__":
    unittest.main()
