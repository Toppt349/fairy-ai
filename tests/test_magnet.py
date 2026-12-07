import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy.ar_screen import Target
from fairy.camera import magnet
from fairy.camera.handcontrol import Action
from fairy.camera.mouse import DesktopArea
from tests import test_desktop as desktop
from tests import test_mind_app

BUTTON = (100, 100, 180, 130)  # 80 x 30, centre (140, 115)


class SnapTests(unittest.TestCase):
    def test_a_point_near_a_button_goes_to_its_centre(self):
        m = magnet.Magnet()
        m.set_spots([BUTTON])
        self.assertEqual(m.snap(110, 105), (140, 115))
        self.assertEqual(m.snap(190, 140), (140, 115))  # within the catch margin

    def test_far_from_everything_is_untouched(self):
        m = magnet.Magnet()
        m.set_spots([BUTTON])
        self.assertEqual(m.snap(400, 400), (400, 400))
        self.assertEqual(m.snap(300, 115), (300, 115))

    def test_a_held_target_is_not_let_go_by_a_small_tremor_and_neighbours_do_not_steal(self):
        near = (186, 100, 266, 130)
        m = magnet.Magnet()
        m.set_spots([BUTTON, near])
        m.snap(150, 115)
        self.assertEqual(
            m.snap(193, 115), (140, 115)
        )  # inside `near`'s catch, but the first is held
        self.assertEqual(m.snap(260, 115), (226, 115))  # clearly out: the neighbour takes over

    def test_the_smallest_thing_under_the_hand_wins(self):
        inner = (120, 105, 160, 125)
        m = magnet.Magnet()
        m.set_spots([BUTTON, inner])
        self.assertEqual(m.snap(130, 110), (140, 115))
        self.assertIs(m.lock, inner)

    def test_a_wide_row_is_aligned_in_height_only(self):
        row = (0, 200, 600, 230)
        m = magnet.Magnet()
        m.set_spots([row])
        self.assertEqual(m.snap(333, 210), (333, 215))

    def test_unit_positions_follow_the_desktop(self):
        desk = DesktopArea()
        desk.left, desk.top, desk.width, desk.height = 0, 0, 1001, 501
        m = magnet.Magnet()
        m.set_spots([BUTTON])
        x, y = m.snap_unit(desk, 0.11, 0.21)  # pixel (110, 105)
        self.assertAlmostEqual(x * 1000, 140)
        self.assertAlmostEqual(y * 500, 115)
        self.assertEqual(magnet.Magnet().snap_unit(desk, 0.5, 0.5), (0.5, 0.5))

    def test_only_small_named_controls_are_spots(self):
        found = magnet.spots_from(
            [
                Target(0, 0, 80, 30, "Save", "button"),
                Target(0, 0, 80, 30, "x", "text"),
                Target(0, 0, 1900, 900, "Page", "list item"),
            ]
        )
        self.assertEqual(found, [(0, 0, 80, 30)])

    def test_words(self):
        self.assertTrue(magnet.command("เปิดแม่เหล็กมือ"))
        self.assertFalse(magnet.command("ปิดแม่เหล็ก"))
        self.assertTrue(magnet.command("turn on hand magnet"))
        self.assertIsNone(magnet.command("แม่เหล็กคืออะไร"))


class InTheApp_(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model
    ready = test_mind_app.InTheApp.ready
    say = test_mind_app.InTheApp.say

    def test_it_is_off_until_asked_and_the_command_switches_it(self):
        window = self.ready()
        hands = window.camera.hands
        self.assertFalse(hands.magnet_on)
        self.say(window, "เปิดแม่เหล็กมือ")
        self.assertTrue(hands.magnet_on)
        self.say(window, "ปิดแม่เหล็กมือ")
        self.assertFalse(hands.magnet_on)

    def test_actions_are_nudged_only_when_on_and_scrolls_are_left_alone(self):
        window = self.ready()
        hands = window.camera.hands
        hands.desktop.left, hands.desktop.top, hands.desktop.width, hands.desktop.height = (
            0,
            0,
            1001,
            501,
        )
        hands.magnet.set_spots([BUTTON])
        seen = []
        with (
            patch.object(hands.coordinator, "apply", side_effect=seen.append),
            patch.object(hands, "glide", False),
        ):
            hands.apply([Action("click", 0.11, 0.21)])  # off: untouched
            hands.store.set_preference("hand_magnet", "1")
            hands.apply([Action("click", 0.11, 0.21), Action("scroll", 0.11, 0.21, amount=1.0)])
        self.assertEqual((seen[0].x, seen[0].y), (0.11, 0.21))
        self.assertAlmostEqual(seen[1].x * 1000, 140)
        self.assertEqual((seen[2].x, seen[2].y), (0.11, 0.21))


if __name__ == "__main__":
    unittest.main()
