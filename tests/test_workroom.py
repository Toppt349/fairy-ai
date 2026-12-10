"""Fairy's room: it shows what she really did, writes the diary and hands out stickers."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from fairy.credentials import Credentials
from fairy.storage import Storage
from fairy.window import MainWindow


class WorkroomTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.store = Storage(Path(self.folder.name) / "fairy.sqlite3")
        for name, value in (("reply_sound", "0"), ("wake_sound", "0"), ("music_island", "0"), ("auto_title", "0")):
            self.store.set_preference(name, value)  # Silent, and nothing read from the PC
        self.addCleanup(self.store.close)
        self.vault = Credentials(f"FairyAI-Test-{uuid4()}")

    def window(self):
        window = MainWindow(self.store, self.vault)
        window.show()
        self.addCleanup(window.close)
        QTest.qWait(30)
        return window

    def test_a_turn_with_a_search_and_an_answer_is_written_once_each(self):
        window = self.window()
        island = window.island
        for state in ("waiting", "web_search", "web_read", "web_search", "streaming", "complete"):
            island.set_state(state)
        counts = self.store.activity_counts()
        self.assertEqual((counts.get("search"), counts.get("chat")), (1, 1))
        # A second turn counts again
        for state in ("web_search", "complete"):
            island.set_state(state)
        counts = self.store.activity_counts()
        self.assertEqual((counts.get("search"), counts.get("chat")), (2, 2))
        self.assertEqual({key for key, _ in self.store.stickers()} - {"night_owl"}, {"first_chat", "first_search"})  # Night owl depends on the clock

    def test_a_song_is_written_once(self):
        from fairy.media_session import Track

        window = self.window()
        song = Track("spotify.exe", "Blue", "Someone", True)
        window.track_changed(song)
        window.track_changed(song)
        self.assertEqual(self.store.activity_counts().get("music"), 1)
        window.track_changed(Track("spotify.exe", "Blue", "Someone", False))
        self.assertEqual(self.store.activity_counts().get("music"), 1)

    def test_the_room_shows_the_notes_the_diary_and_the_shelf(self):
        window = self.window()
        window.note_activity("chat")
        window.note_activity("music", "Blue - Someone")
        window.open_workroom()
        room = window.workroom
        self.addCleanup(room.close)
        lines = [room.now.item(i).text() for i in range(room.now.count())]
        self.assertTrue(any("Blue - Someone" in line for line in lines))
        self.assertIn("1", room.page.toPlainText())  # Today's entry counts the chat
        from fairy.diary import STICKERS

        self.assertEqual(room.shelf.count(), len(STICKERS))
        names = [room.shelf.item(i).text() for i in range(room.shelf.count())]
        self.assertIn(names.count("???"), (len(STICKERS) - 1, len(STICKERS) - 2))  # "First chat", and at night the owl

    def test_it_can_be_cleared_after_asking(self):
        window = self.window()
        window.note_activity("chat")
        window.open_workroom()
        room = window.workroom
        self.addCleanup(room.close)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            room.ask_clear()
        self.assertEqual(self.store.activity_counts().get("chat"), 1)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            room.ask_clear()
        self.assertEqual(self.store.activity_counts(), {})
        self.assertEqual(self.store.stickers(), [])

    def test_the_room_opens_from_the_memory_page_and_the_orb_menu(self):
        window = self.window()
        self.assertTrue(window.memory_page.room_button.text())
        window.orb.menu().actions()[1].trigger()
        self.assertIsNotNone(window.workroom)
        self.addCleanup(window.workroom.close)
        self.assertTrue(window.workroom.isVisible())


if __name__ == "__main__":
    unittest.main()
