"""How far the Island sits from the top edge of the screen is a setting; 0 puts it on the edge with square top corners."""

import unittest

from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication

from fairy.island import TOP_GAP, TOP_GAP_MAX
from tests import test_desktop as desktop


class IslandGapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def placed(self, gap):
        window = self.window()
        window.store.set_preference("island_gap", str(gap))
        island = window.island
        island.configure()
        island.show()
        island.expand(False)
        island.place(0)
        area = (island.screen() or self.app.primaryScreen()).availableGeometry()
        return island, area

    def test_the_gap_is_where_the_island_sits(self):
        for gap in (0, 8, 20, TOP_GAP_MAX):
            with self.subTest(gap=gap):
                island, area = self.placed(gap)
                self.assertEqual(island.y() - area.top(), gap)

    def test_the_default_is_what_it_always_was(self):
        window = self.window()
        window.island.configure()
        self.assertEqual(window.island.gap, TOP_GAP)
        self.assertEqual(TOP_GAP, 8)

    def test_a_bad_or_huge_value_is_kept_in_range(self):
        island, area = self.placed(500)
        self.assertEqual(island.gap, TOP_GAP_MAX)
        window = self.window()
        window.store.set_preference("island_gap", "abc")
        window.island.configure()
        self.assertEqual(window.island.gap, TOP_GAP)
        island, area = self.placed(-5)
        self.assertEqual(island.gap, 0)

    def test_flush_makes_the_top_corners_square_and_a_gap_keeps_them_round(self):
        corner = QPointF(1.5, 1.5)  # Just inside the very top left of the pill
        island, area = self.placed(0)
        self.assertTrue(island.flush)
        self.assertTrue(island.outline().contains(island.pill.topLeft() + corner))
        island, area = self.placed(8)
        self.assertFalse(island.flush)
        self.assertFalse(island.outline().contains(island.pill.topLeft() + corner))

    def test_pressing_a_flush_island_does_not_lift_it_off_the_edge(self):
        island, area = self.placed(0)
        island.squish.snap(1)
        island.place(0)
        self.assertEqual(island.y(), area.top())


if __name__ == "__main__":
    unittest.main()
