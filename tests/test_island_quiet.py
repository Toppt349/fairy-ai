"""The Island stays small while the big chat is where the user can see it."""

import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from tests import test_desktop as desktop


class IslandQuietTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def ready(self):
        window = self.window()
        window.motion_enabled = False
        window.island.show()
        window.island.expand(False)
        return window

    def reply(self, window, typed_here=False):
        window.island.typed_here = typed_here
        window.island.begin_reply()
        window.island.append_reply("คำตอบ")
        window.island.finish_reply("complete", tail="")

    def test_chat_on_screen_follows_the_window(self):
        window = self.ready()
        self.assertTrue(window.chat_on_screen())
        window.showMinimized()
        self.assertFalse(window.chat_on_screen())
        window.showNormal()
        window.hide()
        self.assertFalse(window.chat_on_screen())

    def test_a_reply_does_not_open_the_island_over_the_big_chat(self):
        window = self.ready()
        self.reply(window)
        self.assertFalse(window.island.expanded)
        self.assertTrue(window.island.reply.toPlainText())  # Still there on hover

    def test_with_the_big_chat_hidden_the_island_shows_the_reply(self):
        window = self.ready()
        window.hide()
        window.island.show()
        self.reply(window)
        self.assertTrue(window.island.expanded)

    def test_a_question_typed_in_the_island_is_answered_there(self):
        window = self.ready()
        self.reply(window, typed_here=True)
        self.assertTrue(window.island.expanded)

    def test_waking_by_voice_with_the_big_chat_open_dictates_into_it(self):
        window = self.ready()
        window.voice.handle_event("wake", "")
        self.assertFalse(window.island.expanded)
        self.assertFalse(window.voice.island_draft)

    def test_waking_by_voice_with_the_big_chat_hidden_uses_the_island(self):
        window = self.ready()
        window.hide()
        window.island.show()
        with patch.object(window.voice, "write"):
            window.voice.handle_event("wake", "")
        self.assertTrue(window.island.expanded)
        self.assertTrue(window.voice.island_draft)


if __name__ == "__main__":
    unittest.main()
