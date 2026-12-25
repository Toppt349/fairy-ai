"""An answer opens the Island as a small card, and a job on the screen hardly opens it at all."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QEnterEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import window_live
from fairy.thai_text import plain
from tests import test_desktop as desktop

LONG = "พักสายตาทุกยี่สิบนาทีแล้วมองออกไปไกล ๆ นอกหน้าต่างค่ะ " * 30


class IslandBriefTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def ready(self, live=False, mute=False):
        window = self.window()
        window.motion_enabled = False
        window._live_session_active = window.control_only = live
        self.addCleanup(setattr, window, "_live_session_active", False)
        self.store.set_preference("live_mute", "1" if mute else "0")
        window.island.show()
        window.island.typed_here = True
        return window, window.island

    def job(self, window):
        window.worker = SimpleNamespace(desktop=object(), desktop_paused=False, cancel=Mock())
        self.addCleanup(setattr, window, "worker", None)
        window.island.set_state("desktop_acting")
        window.island.set_progress("กดปุ่ม “เล่น” ในหน้าต่าง Spotify แล้วเลือกเพลงแรกในรายการ", 3, 12)

    def answer(self, island, text=LONG):
        island.begin_reply("ถาม")
        island.append_reply(text)
        island.finish_reply("complete", tail="")

    def test_a_long_answer_opens_small_and_a_press_shows_all_of_it(self):
        _, island = self.ready()
        self.answer(island)
        self.assertTrue(island.expanded)
        self.assertLess(island.tall.target, 110)
        self.assertTrue(plain(island.words.text()).startswith("พักสายตา"))
        self.assertTrue(island.words.text().endswith("…"))
        self.assertFalse(
            island.reply_card.isVisibleTo(island) or island.reply_row.isVisibleTo(island)
        )
        self.assertTrue(island.reply_timer.isActive())
        QTest.mouseClick(island.words, Qt.MouseButton.LeftButton)
        self.assertTrue(
            island.reply_card.isVisibleTo(island) and island.reply_row.isVisibleTo(island)
        )
        self.assertGreater(island.tall.target, 200)
        self.assertLess(island.tall.target, 300)
        self.assertGreater(island.reply.verticalScrollBar().maximum(), 0)
        self.assertFalse(island.reply_peek)  # It closes when the pointer leaves

    def test_a_short_answer_is_shown_whole_without_its_marks(self):
        _, island = self.ready()
        island.begin_reply("ถาม")
        island.append_reply("**ได้** 4 ค่ะ")
        self.assertEqual(plain(island.words.text()), "ได้ 4 ค่ะ")

    def test_an_answer_does_not_shrink_the_card_the_user_has_open(self):
        window, island = self.ready()
        island.begin_reply("ถาม")
        window.worker = SimpleNamespace(desktop=None, desktop_paused=False, cancel=Mock())
        self.addCleanup(setattr, window, "worker", None)
        island.expand(True)
        island.append_reply(LONG)
        self.assertTrue(island.reply_card.isVisibleTo(island))

    def test_a_job_shows_only_that_it_is_running(self):
        window, island = self.ready(live=True)
        self.job(window)
        island.set_live_voice("hearing", heard="ได้ยินว่า: เปลี่ยนเป็นเปิดเพลงอื่นแทนได้ไหม")
        self.assertEqual((island.face_words, island.face_picture), ("3/12", "working"))
        island.append_reply(LONG)
        self.assertFalse(island.expanded)
        window.worker = None
        island.set_state("idle")
        self.assertEqual(
            (island.face_words, island.face_picture), ("", "listening")
        )  # Nor between two orders

    def test_the_end_of_a_job_opens_small_only_when_nobody_says_it(self):
        for live, mute, opens in ((False, False, True), (True, False, False), (True, True, True)):
            with self.subTest(live=live, mute=mute):
                window, island = self.ready(live, mute)
                island.begin_reply("ถาม")
                self.job(window)
                island.append_reply(LONG)
                island.finish_reply("complete", tail="")
                window.worker = None
                island.set_state("complete")
                self.assertEqual(island.expanded, opens)
                if opens:
                    self.assertLess(island.tall.target, 110)
                island.expand(True)
                self.assertTrue(island.reply_card.isVisibleTo(island))  # Always there to read

    def test_what_the_cloud_voice_said_is_not_written_over_the_screen_as_well(self):
        window, island = self.ready(live=True)
        with patch.object(island, "say_notice") as notice:
            window._gemini_live_buf = ["เปิดเพลงให้แล้วค่ะ"]
            window_live.on_gemini_live_turn_done(window)
            notice.assert_not_called()
            window.control_only = False  # Talking, not working on the screen
            window._gemini_live_buf = ["สวัสดีค่ะ"]
            window_live.on_gemini_live_turn_done(window)
            notice.assert_called_once()

    def test_the_pointer_opens_the_small_card_after_a_moment_not_in_passing(self):
        _, island = self.ready()
        self.answer(island)
        with patch.object(island, "hit", return_value=True):
            QApplication.sendEvent(island, QEnterEvent(QPointF(9, 9), QPointF(9, 9), QPointF(9, 9)))
            self.assertTrue(island.brief)
            desktop.until(lambda: not island.brief)
            self.assertTrue(island.reply_card.isVisibleTo(island))
            island.collapse_if_outside()
            self.assertTrue(island.expanded)
        island.collapse_if_outside()
        self.assertFalse(island.expanded)


if __name__ == "__main__":
    unittest.main()
