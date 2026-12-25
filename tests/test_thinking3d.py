"""The 3D pictures of the thinking Island: every one draws, and the user can change it in two places."""

import unittest
from types import SimpleNamespace

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QTest

from fairy import thinking3d
from fairy.core import Message, Provider
from fairy.island_view import INK
from fairy.settings import Settings
from tests import test_desktop


def frame(key, t):
    image = QImage(88, 60, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    painter.scale(2, 2)
    thinking3d.paint(painter, QRectF(0, 0, 44, 30), t, INK, key)
    painter.end()
    return image


class Thinking3dTests(unittest.TestCase):
    setUpClass = classmethod(test_desktop.DesktopTests.setUpClass.__func__)
    setUp = test_desktop.DesktopTests.setUp
    window = test_desktop.DesktopTests.window
    chat_model = test_desktop.DesktopTests.chat_model

    def test_every_picture_moves_and_stays_inside_its_box(self):
        self.assertEqual(len(thinking3d.SHAPES), 20)
        for key in thinking3d.KEYS:
            with self.subTest(key):
                self.assertEqual(frame(key, 1.3), frame(key, 1.3))
                self.assertNotEqual(frame(key, 1.3), frame(key, 1.7))
                for t in (
                    0,
                    0.4,
                    1.3,
                    3.5,
                    4000.2,
                ):  # Also from the first moment, and in a long wait
                    image = frame(key, t)
                    solid = [
                        (x, y)
                        for x in range(88)
                        for y in range(60)
                        if image.pixelColor(x, y).alpha() > 60
                    ]
                    self.assertGreater(len(solid), 40, t)
                    self.assertFalse([q for q in solid if q[0] in (0, 87) or q[1] in (0, 59)], t)

    def test_an_unknown_choice_is_the_first_one_and_the_last_leads_back_to_it(self):
        self.assertEqual(thinking3d.known("?"), thinking3d.DEFAULT)
        self.assertEqual(thinking3d.after(thinking3d.KEYS[-1]), thinking3d.KEYS[0])

    def test_a_tile_in_settings_changes_the_island(self):
        self.chat_model()
        window = self.window()
        window.open_settings(section="thinking")
        page = window.settings_page
        self.assertEqual(page.shapes.current(), thinking3d.DEFAULT)
        page.shapes.tiles["saturn"].click()
        test_desktop.until(lambda: self.store.preference("thinking_shape") == "saturn")
        self.assertIn(window.t("shape_saturn"), page.status.text())
        window.island.set_state("waiting")
        self.assertEqual(window.island.activity_dots.shape, "saturn")
        page.reset_appearance()
        self.assertEqual(page.shapes.current(), thinking3d.DEFAULT)

    def test_a_click_on_the_open_thinking_card_shows_the_next_one(self):
        self.chat_model()
        window = self.window()
        island, dots = window.island, window.island.activity_dots
        through = Qt.WidgetAttribute.WA_TransparentForMouseEvents
        dots.sync(True, mode="thinking")
        self.assertTrue(dots.testAttribute(through))  # Closed: the capsule itself is pressed
        window.worker = SimpleNamespace(desktop=None, desktop_paused=False, pending=None)
        self.addCleanup(setattr, window, "worker", None)
        island.begin_reply("พรุ่งนี้ฝนจะตกไหม")
        island.set_state("waiting")
        island.expand(True)
        island.settle_motion()
        self.assertFalse(dots.testAttribute(through))
        self.assertIs(island.childAt(dots.geometry().center()), dots)  # Nothing lies over it
        window.worker = None
        window.open_settings(section="thinking")
        QTest.mouseClick(dots, Qt.MouseButton.LeftButton, pos=QPoint(20, 15))
        following = thinking3d.after(thinking3d.DEFAULT)
        self.assertEqual(dots.shape, following)
        self.assertEqual(self.store.preference("thinking_shape"), following)
        self.assertEqual(window.settings_page.shapes.current(), following)
        self.assertIn(window.t("shape_" + following), dots.toolTip())
        dots.sync(True, mode="steps")
        self.assertTrue(dots.testAttribute(through))

    def test_the_chosen_picture_stays_from_thinking_through_answering_and_screen_control(self):
        self.chat_model()
        self.store.set_preference("thinking_shape", "saturn")
        window = self.window()
        window.motion_enabled = False
        island, dots = window.island, window.island.activity_dots
        reply = window.add_message(Message("assistant", "", "active"))
        window.show_typing(reply)
        self.assertEqual(reply.typing.shape, "saturn")  # In the chat as well
        island.set_state("waiting")
        thinking = dots.grab().toImage()
        self.addCleanup(setattr, window, "worker", None)
        window.worker = SimpleNamespace(desktop=None, desktop_paused=False, pending=None)
        island.set_state("streaming")
        self.assertEqual(dots.grab().toImage(), thinking)
        window.worker = SimpleNamespace(desktop=(None,), desktop_paused=False, pending=None)
        island.set_state("desktop_acting")
        island.set_progress("คลิก", 2, 5)
        self.assertEqual((island.face_words, dots.grab().toImage()), ("2/5", thinking))
        self.store.set_preference("thinking_shape", "atom")  # Changed in the settings while she works
        island.sync()
        self.assertEqual(dots.shape, "atom")
        self.assertNotEqual(dots.grab().toImage(), thinking)

    def test_only_the_chosen_tile_moves_and_nothing_when_motion_is_off(self):
        self.chat_model()
        window = self.window()
        page = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        shapes = page.shapes
        shapes.timer.start()
        still, moving = shapes.tiles["atom"], shapes.tiles[thinking3d.DEFAULT]
        self.assertEqual(shapes.seconds(still), thinking3d.STILL)
        test_desktop.until(lambda: shapes.seconds(moving) > thinking3d.STILL)
        shapes.timer.stop()
        self.assertEqual(shapes.seconds(moving), thinking3d.STILL)


if __name__ == "__main__":
    unittest.main()
