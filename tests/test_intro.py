import unittest
from types import SimpleNamespace
from unittest.mock import patch

import test_desktop
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QPixmap, QResizeEvent

from fairy import intro


class PathTests(unittest.TestCase):
    def test_the_path_has_no_jumps_and_ends_in_the_island(self):
        start = QPointF(683, 350)
        for home in (QPointF(30, 30), QPointF(600, 30), QPointF(1160, 30)):
            with self.subTest(home=home):
                self.check(start, home)

    def check(self, start, home):
        last, size = intro.pose(0, start, home)[:2]
        for ms in range(8, round(intro.LAND * 1000), 8):
            centre, now, *_ = intro.pose(ms / 1000, start, home)
            self.assertLess((centre - last).manhattanLength(), 80, ms)
            self.assertLess(abs(now - size), 12, ms)
            last, size = centre, now
        self.assertLess((last - home).manhattanLength(), 8)
        self.assertLess(abs(size - intro.SMALL), 2)


class IntroTests(test_desktop.DesktopTests):
    def opened(self):
        window = self.window()
        window.island.show()
        art = QPixmap(200, 200)
        art.fill(QColor("white"))
        patcher = patch("fairy.intro.eye_image", return_value=art)
        patcher.start()
        self.addCleanup(patcher.stop)
        return window

    def test_the_eye_lands_in_the_island_and_gives_it_back(self):
        window = self.opened()
        window.motion_enabled = True
        show = intro.play(window)
        show.timer.stop()
        self.assertTrue(window.island.eye.isHidden())
        with patch.object(show, "close") as closed:
            while not closed.called:
                show.clock.restart()
                show.now += 0.02
                show.grab()
                show.tick()
        show.close()
        self.assertEqual(show.hits, 2)
        self.assertFalse(window.island.eye.isHidden())
        window.refresh_language()  # The opening must not take a name the window uses itself
        window.resize(1000, 700)
        window.resizeEvent(QResizeEvent(window.size(), window.size()))

    def test_she_starts_mid_screen_and_the_window_reaches_the_island_on_any_side(self):
        window = self.opened()
        window.motion_enabled = True
        middle = window.island.screen().availableGeometry().center().x()
        for align in (0, 1, 2):
            window.island.align = align
            window.island.place(0)
            show = intro.Intro(window)
            self.assertAlmostEqual(show.x() + show.start.x(), middle, delta=2)
            self.assertTrue(show.rect().contains(show.home().toPoint()), align)
            show.close()

    def test_quitting_bursts_the_island_then_leaves_and_a_second_press_leaves_at_once(self):
        window = self.opened()
        window.motion_enabled = True
        left = []
        self.assertFalse(intro.goodbye(window, lambda: left.append(1)))  # Not the real app
        with patch("fairy.intro.effects.player", SimpleNamespace(play=lambda name: None)):
            self.assertTrue(intro.goodbye(window, lambda: left.append(1)))
            self.assertFalse(window.island.isVisible())
            show = window.burst
            show.timer.stop()
            while not left:
                show.clock.restart()
                show.now += 0.02
                show.grab()
                show.tick()
            self.assertFalse(intro.goodbye(window, lambda: left.append(1)))
        self.assertEqual(left, [1])

    def test_no_opening_when_motion_is_off(self):
        window = self.opened()
        window.motion_enabled = False
        window.island.eye.hide()  # As the app does before the Island first shows
        window.island.hide()
        window.island.show()
        self.assertTrue(window.island.eye.isHidden())
        self.assertIsNone(intro.play(window))
        self.assertFalse(window.island.eye.isHidden())


def load_tests(loader, _tests, _pattern):
    """Only this file's own tests: DesktopTests is here for its window, not to run again."""
    suite = loader.loadTestsFromTestCase(PathTests)
    for name in vars(IntroTests):
        if name.startswith("test_"):
            suite.addTest(IntroTests(name))
    return suite


if __name__ == "__main__":
    unittest.main()
