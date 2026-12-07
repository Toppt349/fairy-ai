import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from fairy import ar_screen
from fairy.camera import holo
from fairy.camera.objects import ObjectInfo, thai_name
from tests import test_desktop as desktop
from tests import test_mind_app

SIZE = (1000.0, 600.0)


def hand(x, y, pinching):
    points = [(x, y, 0.0)] * 21
    return NS(points=points, pinching=pinching, stable=None)


class EaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_hand_points_of_two_numbers_glide_without_an_error(self):
        view = holo.HoloView.__new__(holo.HoloView)  # only the easing is under test
        view.panels, view.pointer, view.pointer_now = [], None, None
        view.hand_now = [[(0.0, 0.0)] * 21]
        view.hand_goal = [[(1.0, 1.0)] * 21]
        view.update = lambda: None
        holo.HoloView.tick(view, 0.5)
        self.assertEqual(view.hand_now[0][0], (0.5, 0.5))


class GrabTests(unittest.TestCase):
    def setUp(self):
        self.panels = [holo.Panel("a", "A", 0.2, 0.2), holo.Panel("b", "B", 0.8, 0.5)]
        self.grab = holo.Grabber()

    def test_a_pinch_on_a_card_carries_it_and_release_drops_it(self):
        a = self.panels[0]
        self.grab.step(200, 120, True, self.panels, SIZE)
        self.assertIs(self.grab.panel, a)
        self.grab.step(500, 300, True, self.panels, SIZE)
        self.assertAlmostEqual(a.cx, 0.5)
        self.assertAlmostEqual(a.cy, 0.5)
        self.grab.step(900, 500, False, self.panels, SIZE)
        self.assertIsNone(self.grab.panel)
        self.assertAlmostEqual(a.cx, 0.5)  # stays where it was dropped

    def test_a_pinch_on_nothing_takes_nothing_and_the_card_keeps_its_grip_offset(self):
        self.assertIsNone(self.grab.step(500, 100, True, self.panels, SIZE))
        a = self.panels[0]
        self.grab.step(250, 140, True, self.panels, SIZE)  # 50 right / 20 below the centre
        self.grab.step(450, 340, True, self.panels, SIZE)
        self.assertAlmostEqual(a.cx * 1000, 400)
        self.assertAlmostEqual(a.cy * 600, 320)

    def test_a_card_cannot_be_carried_off_the_window_and_comes_to_the_front(self):
        self.grab.step(200, 120, True, self.panels, SIZE)
        self.grab.step(5000, 5000, True, self.panels, SIZE)
        self.assertEqual(
            (self.panels[-1].key, self.panels[-1].cx, self.panels[-1].cy), ("a", 1.0, 1.0)
        )

    def test_a_pinch_that_keeps_closed_over_another_card_does_not_steal_it(self):
        self.grab.step(200, 120, True, self.panels, SIZE)
        self.grab.step(800, 300, True, self.panels, SIZE)  # passes over card b while carrying a
        self.assertEqual(self.grab.panel.key, "a")

    def test_the_pinch_point_is_between_thumb_and_index(self):
        points = [(0, 0, 0)] * 21
        points[4], points[8] = (0.2, 0.4, 0), (0.4, 0.6, 0)
        self.assertEqual(holo.fingertip(NS(points=points)), (0.30000000000000004, 0.5))


class WordsTests(unittest.TestCase):
    def test_commands(self):
        self.assertEqual(ar_screen.command("เปิดโหมดโฮโลแกรม"), ("holo", ""))
        self.assertEqual(ar_screen.command("ขอโฮโลแกรมหน่อย"), ("holo", ""))
        self.assertEqual(ar_screen.command("hologram mode"), ("holo", ""))
        self.assertIsNone(ar_screen.command("โฮโลแกรมคืออะไร"))


class InTheApp_(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model
    ready = test_mind_app.InTheApp.ready
    say = test_mind_app.InTheApp.say

    def test_a_camera_that_does_not_open_says_so(self):
        window = self.ready()
        with patch.object(window.camera, "open", return_value=False) as opened:
            self.say(window, "เปิดโหมดโฮโลแกรม")
        opened.assert_called()
        self.assertIsNone(window.holo)
        self.assertEqual(
            self.store.messages(window.conversation)[-1].content, window.t("holo_failed")
        )

    def test_a_camera_that_is_only_starting_still_opens_the_hologram(self):
        window = self.ready()
        camera = window.camera
        self.assertFalse(camera.active)

        def starting(source):  # the real open() returns at once; "live" comes later from the worker
            camera.state = "opening"
            return True

        with (
            patch.object(camera, "open", side_effect=starting),
            patch.object(camera.vision, "missing_for", return_value=[]),
            patch.object(camera.vision, "set_layer"),
            patch.object(
                holo.HoloView, "showFullScreen", lambda self: self.resize(1000, 600) or self.show()
            ),
        ):
            self.assertTrue(window.open_holo())
            self.assertIsNotNone(window.holo)
            window.holo.close()

    def test_a_live_camera_opens_it_a_pinch_moves_a_card_and_closing_gives_back_what_it_switched_on(
        self,
    ):
        window = self.ready()
        camera = window.camera
        camera.state = "live"
        image = QImage(640, 480, QImage.Format.Format_RGB32)
        image.fill(QColor("#334455"))
        switched = []
        with (
            patch.object(camera.vision, "missing_for", return_value=[]),
            patch.object(camera.vision, "set_layer", side_effect=lambda *a: switched.append(a[:2])),
            patch.object(
                holo.HoloView, "showFullScreen", lambda self: self.resize(1000, 600) or self.show()
            ),
        ):
            self.assertTrue(window.open_holo())
            view = window.holo
            view.image = image
            thing = ObjectInfo(1, "cup", thai_name("cup"), 0.9, (0.2, 0.5, 0.4, 0.8), 9, True)
            view.on_result(NS(hands=[], objects=[thing]))
            view.fill_panels()
            self.assertTrue(any("ถ้วย" in line for p in view.panels for line in p.lines))
            view.grab()  # paints with a cup and no hand
            card = view.panels[0]
            before = (card.cx, card.cy)
            x, y = card.cx, card.cy  # mirrored view: the same normalized place is the same pixel
            view.on_result(NS(hands=[hand(x, y, True)], objects=[thing]))
            view.on_result(NS(hands=[hand(0.6, 0.6, True)], objects=[thing]))
            view.on_result(NS(hands=[hand(0.6, 0.6, False)], objects=[thing]))
            self.assertNotEqual((card.cx, card.cy), before)
            view.grab()  # paints with a hand
            view.close()
        self.assertEqual(
            sorted(switched),
            [("hands", False), ("hands", True), ("objects", False), ("objects", True)],
        )
        camera.state = "closed"


if __name__ == "__main__":
    unittest.main()
