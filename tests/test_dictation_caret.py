"""Speaking into the chat box: the words land where the cursor is, nothing is sent, and the next phrase continues from there."""

import unittest
from unittest.mock import Mock, patch

from PySide6.QtGui import QTextCursor

from tests.test_workroom import WorkroomTests


class DictationTests(unittest.TestCase):
    setUpClass = classmethod(WorkroomTests.setUpClass.__func__)
    setUp = WorkroomTests.setUp
    window = WorkroomTests.window

    def voice(self):
        window = self.window()
        voice = window.voice
        voice.process, voice.armed = Mock(), False
        self.addCleanup(setattr, voice, "process", None)
        patcher = patch.object(voice, "write")
        patcher.start()
        self.addCleanup(patcher.stop)
        voice.island_draft = False
        voice.target = None
        return window, voice

    @staticmethod
    def put_cursor(box, position):
        cursor = box.textCursor()
        cursor.setPosition(position)
        box.setTextCursor(cursor)

    def phrase(self, voice, text):
        voice.handle_event("begin", "")
        voice.handle_event("partial", text[:2])
        voice.handle_event("final", text)

    def test_words_are_inserted_at_the_cursor_not_at_the_end(self):
        window, voice = self.voice()
        window.input.setPlainText("สวัสดี ตอนเช้า")
        self.put_cursor(window.input, len("สวัสดี"))
        self.phrase(voice, "ทุกคน")
        self.assertEqual(window.input.toPlainText(), "สวัสดี ทุกคน ตอนเช้า")
        self.assertEqual(window.input.textCursor().position(), len("สวัสดี ทุกคน"))

    def test_the_next_phrase_continues_from_where_the_last_one_ended_and_nothing_is_sent(self):
        window, voice = self.voice()
        with patch.object(window, "send") as send:
            self.phrase(voice, "ช่วยสรุป")
            self.phrase(voice, "บทความนี้")
            self.assertEqual(window.input.toPlainText(), "ช่วยสรุป บทความนี้")
            self.put_cursor(window.input, 0)  # The user clicks at the start and speaks again
            self.phrase(voice, "ได้โปรด")
        self.assertEqual(window.input.toPlainText(), "ได้โปรด ช่วยสรุป บทความนี้")
        send.assert_not_called()
        self.assertIsNone(window.worker)

    def test_a_cancelled_phrase_puts_the_text_and_cursor_back(self):
        window, voice = self.voice()
        window.input.setPlainText("abc def")
        self.put_cursor(window.input, 3)
        voice.handle_event("begin", "")
        voice.handle_event("partial", "xyz")
        self.assertEqual(window.input.toPlainText(), "abc xyz def")
        voice.cancel_draft()
        self.assertEqual(window.input.toPlainText(), "abc def")
        self.assertEqual(window.input.textCursor().position(), 3)

    def test_spaces_are_not_doubled_and_empty_speech_changes_nothing(self):
        window, voice = self.voice()
        window.input.setPlainText("a b")
        self.put_cursor(window.input, 2)  # Right after the space
        self.phrase(voice, "x")
        self.assertEqual(window.input.toPlainText(), "a x b")
        self.phrase(voice, "")
        self.assertEqual(window.input.toPlainText(), "a x b")
        window.input.moveCursor(QTextCursor.MoveOperation.End)

    def test_the_code_page_box_works_the_same_way(self):
        window, voice = self.voice()
        page = window.code_page
        voice.target = page.dictation
        page.input.setPlainText("fix the bug in")
        self.put_cursor(page.input, len("fix the bug"))
        self.phrase(voice, "quickly")
        self.assertEqual(page.input.toPlainText(), "fix the bug quickly in")


if __name__ == "__main__":
    unittest.main()
