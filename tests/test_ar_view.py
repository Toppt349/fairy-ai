import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy.camera.ar_view import anchor, pick_object
from fairy.camera.objects import ObjectInfo, thai_name
from tests import test_desktop as desktop
from tests import test_mind_app


def thing(label, box=(0.2, 0.3, 0.4, 0.5), score=0.8, track=1):
    return ObjectInfo(track, label, thai_name(label), score, box, 5, True)


class PickTests(unittest.TestCase):
    def test_thai_and_english_names(self):
        cup, person = thing("cup", track=1), thing("person", track=2)
        self.assertIs(pick_object("แก้ว", [person, cup]), cup)
        self.assertIs(pick_object("the cup", [person, cup]), cup)
        self.assertIs(pick_object("คน", [person, cup]), person)

    def test_a_longer_phrase_naming_a_kind_works(self):
        self.assertIsNotNone(pick_object("ขวดน้ำ", [thing("bottle")]))

    def test_nothing_named_or_not_in_view_is_none(self):
        self.assertIsNone(pick_object("แก้ว", [thing("person")]))
        self.assertIsNone(pick_object("", [thing("cup")]))
        self.assertIsNone(pick_object("ก", [thing("cup")]))
        self.assertIsNone(pick_object("cup", []))

    def test_the_surest_one_wins(self):
        weak, strong = thing("cup", score=0.5, track=1), thing("cup", score=0.9, track=2)
        self.assertIs(pick_object("cup", [weak, strong]), strong)


class AnchorTests(unittest.TestCase):
    def test_box_lands_on_the_shown_picture(self):
        box = anchor((0.25, 0.25, 0.5, 0.75), True, (10, 20, 400, 200))
        self.assertEqual((box.left(), box.top(), box.width(), box.height()), (110, 70, 100, 100))

    def test_a_picture_that_is_not_mirrored_is_flipped(self):
        box = anchor((0.25, 0.25, 0.5, 0.75), False, (0, 0, 400, 200))
        self.assertEqual((box.left(), box.right()), (200, 300))


class InTheApp_(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model
    ready = test_mind_app.InTheApp.ready
    say = test_mind_app.InTheApp.say

    def test_the_command_opens_the_view_and_a_closed_camera_is_said_plainly(self):
        window = self.ready()
        with patch.object(window.camera, "open", return_value=False) as opened:
            self.say(window, "ชี้แก้วในกล้อง")
        view = window.ar_view
        self.assertIsNotNone(view)
        opened.assert_called()  # asked through the camera's own question
        self.assertIn("กล้อง", view.status.text())
        self.assertEqual(view.search.text(), "แก้ว")
        view.close()

    def test_found_and_not_found_captions_and_painting_do_not_crash(self):
        window = self.ready()
        window.open_ar_view()
        view = window.ar_view
        view.query = "แก้ว"
        view.objects = [thing("cup")]
        self.assertIn("แก้ว", view.say_target())
        view.objects = [thing("person")]
        self.assertIn("ไม่เห็น", view.say_target())
        view.on_result(NS(objects=[thing("cup")]))
        self.assertIn("เห็น", view.caption)
        view.grab()  # paints with the camera closed
        view.close()


if __name__ == "__main__":
    unittest.main()
