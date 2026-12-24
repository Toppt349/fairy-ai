"""The open Island shows the one card the moment needs, and the closed one only what must be read."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy.core import Failure, FairyError
from fairy.island import REPLY_FRESH
from fairy.island_view import soft_rect
from fairy.providers import ChatProvider
from fairy.thai_text import plain
from tests import test_desktop as desktop


class IslandSceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model

    def opened(self):
        window = self.window()
        window.motion_enabled = False
        window.island.expand(True)
        return window, window.island

    def shown(self, island):
        parts = ("field", "tool_strip", "reply_card", "reply_row", "ask_bar", "confirm_bar", "wave", "trouble", "foot")
        return {name for name in parts if getattr(island, name).isVisibleTo(island)}

    def test_each_moment_has_its_own_card(self):
        self.chat_model()
        window, island = self.opened()
        self.assertEqual(self.shown(island), {"field", "tool_strip"})
        self.assertLess(island.tall.target, 150)  # The user found 229 too tall
        self.assertFalse(island.head.isVisibleTo(island))
        island.say_notice("จำไว้แล้ว")
        self.assertTrue(island.words.isVisibleTo(island))  # News still gets its line
        island.clear_notice()
        window.voice.island_draft = True
        window.voice.set_state("listening")
        island.sync()
        self.assertEqual(self.shown(island), {"wave"})
        window.voice.set_state("off")
        window.worker = SimpleNamespace(desktop=None, desktop_paused=False, cancel=Mock())
        self.addCleanup(setattr, window, "worker", None)
        island.sync()
        self.assertEqual((island.shown, self.shown(island)), ("think", set()))
        self.assertTrue(island.action.isVisibleTo(island))  # It can always be stopped
        window.worker.desktop = object()
        island.set_progress("กดปุ่มบันทึก", 3, 12)
        self.assertEqual(self.shown(island), {"foot"})
        self.assertEqual((island.progress.value(), island.progress.maximum()), (3, 12))
        self.assertTrue(island.pause.isVisibleTo(island) and island.action.isVisibleTo(island))
        window.worker = None
        island.clear_live()
        island.ask_confirmation("ลบไฟล์", callback=Mock())
        self.assertEqual(self.shown(island), {"confirm_bar"})
        island.clear_confirmation()
        self.assertEqual(self.shown(island), {"field", "tool_strip"})

    def test_a_failed_answer_says_why_and_can_be_tried_again(self):
        self.chat_model()
        window, island = self.opened()

        async def failed(provider, messages, **_):
            raise FairyError(Failure.PROTOCOL)
            yield

        with patch.object(ChatProvider, "stream", failed):
            self.assertTrue(window.send(quick_prompt="พรุ่งนี้ฝนจะตกไหม"))
            desktop.until(lambda: window.worker is None)
        self.assertEqual(island.shown, "error")
        self.assertTrue(island.expanded)
        self.assertEqual(plain(island.title.text()), window.status.text())
        with patch.object(window, "send", return_value=True) as send:
            island.retry.click()
        send.assert_called_once_with(quick_prompt="พรุ่งนี้ฝนจะตกไหม")
        island.expand(False)
        island.expand(True)
        self.assertEqual(island.shown, "ask")  # Read once, it does not come back

    def test_the_answer_waits_a_while_then_makes_room_but_is_never_taken_while_read(self):
        window, island = self.opened()
        island.begin_reply("ถาม")
        island.append_reply("ตอบ")
        island.finish_reply("complete", tail="")
        island.end_reply_peek()
        island.expand(False)
        island.expand(True)
        self.assertEqual(island.shown, "reply")
        island.reply_at -= REPLY_FRESH + 1
        island.sync()
        self.assertEqual(island.shown, "reply")  # Still open on it
        island.expand(False)
        island.expand(True)
        self.assertEqual(island.shown, "ask")
        island.last_answer.click()
        self.assertEqual(island.shown, "reply")
        island.again.click()
        self.assertEqual(island.shown, "ask")
        desktop.until(island.entry.hasFocus)

    def test_a_long_answer_is_first_shown_from_its_beginning(self):
        window = self.window()
        window.motion_enabled = False
        island = window.island
        island.begin_reply("ถาม")
        island.append_reply("บรรทัด\n\n" * 60)
        island.finish_reply("complete", tail="")
        island.expand(True)
        QTest.qWait(60)
        self.assertGreater(island.reply.verticalScrollBar().maximum(), 0)
        self.assertEqual(island.reply.verticalScrollBar().value(), 0)

    def test_a_press_on_the_closed_capsule_opens_it_ready_to_type(self):
        window, island = self.opened()
        window.motion_enabled = True
        island.expand(False)
        desktop.until(lambda: island.phase == 0)
        QTest.mouseClick(island.summary, Qt.MouseButton.LeftButton)
        self.assertTrue(island.expanded)
        desktop.until(island.entry.hasFocus)
        QTest.keyClicks(island.entry, "hello")
        self.assertEqual(island.entry.text(), "hello")
        self.assertTrue(island.send.isVisibleTo(island) and not island.mic.isVisibleTo(island))

    def test_the_soft_corner_stays_in_its_box_and_can_be_square_on_top(self):
        box = QRectF(10, 20, 400, 200)
        self.assertEqual(soft_rect(box, 38).boundingRect().toAlignedRect(), box.toAlignedRect())
        self.assertFalse(soft_rect(box, 38).contains(QPointF(12, 22)))
        self.assertTrue(soft_rect(box, 38, square_top=True).contains(QPointF(12, 22)))
        self.assertFalse(soft_rect(box, 38, square_top=True).contains(QPointF(12, 218)))


if __name__ == "__main__":
    unittest.main()
