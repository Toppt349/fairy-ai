"""The floating eye window: it follows its setting, floats inside its screen, can be thrown, and steps aside for full-screen apps."""

import unittest
from types import SimpleNamespace

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy.orb import Orb


def fake_main(**prefs):
    values = {"orb": "1", **prefs}
    return SimpleNamespace(
        worker=None,
        motion_enabled=True,
        quality="Balanced",
        colors=SimpleNamespace(danger="red", accent="cyan"),
        playing_track=lambda: None,
        store=SimpleNamespace(preference=lambda name, default="": values.get(name, default)),
        winId=lambda: 0,
        showNormal=lambda: None,
        keep_on_screen=lambda: None,
        raise_=lambda: None,
        activateWindow=lambda: None,
    )


class OrbTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def build(self, covered=False, **prefs):
        main = fake_main(**prefs)
        state = {"covered": covered, "now": 100.0}
        orb = Orb(main, clock=lambda: state["now"], covered=lambda: state["covered"])
        self.addCleanup(orb.shutdown)
        return main, orb, state

    def advance(self, orb, state, seconds, step=1 / 30):
        for _ in range(round(seconds / step)):
            state["now"] += step
            orb.tick()

    def test_it_follows_its_setting(self):
        _, orb, _ = self.build(orb="0")
        orb.refresh()
        self.assertFalse(orb.isVisible())
        main, orb, _ = self.build(orb="1")
        orb.refresh()
        self.assertTrue(orb.isVisible())
        main.motion_enabled = False
        orb.refresh()
        self.assertFalse(orb.isVisible())
        self.assertFalse(orb.frames.isActive())

    def test_it_floats_and_stays_inside_its_screen(self):
        _, orb, state = self.build()
        orb.refresh()
        start = orb.pos()
        area = orb.area_rect()
        self.advance(orb, state, 20)
        self.assertNotEqual(orb.pos(), start)
        self.assertTrue(area[0] <= orb.x() and orb.x() + orb.width() <= area[2])
        self.assertTrue(area[1] <= orb.y() and orb.y() + orb.height() <= area[3])

    def test_dragging_and_letting_go_throws_it(self):
        _, orb, state = self.build()
        orb.refresh()
        centre = QPoint(orb.width() // 2, orb.height() // 2)
        QTest.mousePress(orb, Qt.MouseButton.LeftButton, pos=centre)
        self.assertTrue(orb.body.held)
        for i in range(1, 6):  # 400 px/s to the right over 80 ms
            state["now"] += 0.016
            QTest.mouseMove(orb, centre + QPoint(round(i * 6.4), 0))
        QTest.mouseRelease(orb, Qt.MouseButton.LeftButton, pos=centre + QPoint(32, 0))
        self.assertFalse(orb.body.held)
        self.assertGreater(orb.body.vx, 200)
        fast = orb.body.vx
        self.advance(orb, state, 3)
        self.assertLess(abs(orb.body.vx), fast)

    def test_only_her_disk_catches_the_pointer(self):
        _, orb, _ = self.build()
        self.assertTrue(orb.mask().contains(QPoint(orb.width() // 2, orb.height() // 2)))
        self.assertFalse(orb.mask().contains(QPoint(1, 1)))

    def test_she_moves_to_the_main_screen_when_hers_goes(self):
        _, orb, _ = self.build()
        orb.refresh()
        orb.home = SimpleNamespace(availableGeometry=lambda: QGuiApplication.primaryScreen().availableGeometry())
        orb.refresh()
        self.assertIs(orb.home, QGuiApplication.primaryScreen())

    def test_a_full_screen_app_hides_her_until_it_ends(self):
        _, orb, state = self.build()
        orb.refresh()
        self.assertTrue(orb.isVisible())
        state["covered"] = True
        orb.refresh()
        self.assertFalse(orb.isVisible())
        state["covered"] = False
        orb.refresh()
        self.assertTrue(orb.isVisible())

    def test_she_drifts_slower_while_asleep(self):
        _, orb, state = self.build()
        orb.refresh()
        orb.eye.acts.state = "asleep"
        self.advance(orb, state, 1)
        self.assertLess(orb.body.cruise, 40.0)

    def test_a_double_click_brings_fairy_forward(self):
        main, orb, _ = self.build()
        orb.refresh()
        seen = []
        main.showNormal = lambda: seen.append("show")
        QTest.mouseDClick(orb, Qt.MouseButton.LeftButton, pos=QPoint(orb.width() // 2, orb.height() // 2))
        self.assertIn("show", seen)
        _ = QPointF


if __name__ == "__main__":
    unittest.main()
