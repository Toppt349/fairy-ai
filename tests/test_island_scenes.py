"""The open Island shows the one card the moment needs, and the closed one only what must be read."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import shiboken6
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QFont, QFontMetrics, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidgetItem

from fairy import window_live, window_tools
from fairy.core import Failure, FairyError
from fairy.island import AURA, REPLY_FRESH, REPLY_MAX_HEIGHT
from fairy.island_view import Answer, soft_rect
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
        parts = ("field", "tool_strip", "reply_card", "sound", "ask_bar", "confirm_bar", "wave", "trouble", "stop_hint")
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
        self.assertTrue(island.halt.isVisibleTo(island))  # It can always be stopped
        self.assertLess(island.tall.target, 90)
        island.halt.click()
        window.worker.cancel.assert_called_once()
        window.worker.desktop = object()
        island.set_progress("กดปุ่มบันทึก", 3, 12)
        self.assertEqual(self.shown(island), {"stop_hint"})
        self.assertEqual((island.progress.value(), island.progress.maximum()), (3, 12))
        self.assertTrue(island.pause.isVisibleTo(island) and island.action.isVisibleTo(island))
        window.worker = None
        island.clear_live()
        island.ask_confirmation("ลบไฟล์", callback=Mock())
        self.assertEqual(self.shown(island), {"confirm_bar"})
        island.clear_confirmation()
        self.assertEqual(self.shown(island), {"field", "tool_strip"})

    def test_the_next_question_is_written_under_the_answer(self):
        self.chat_model()
        window, island = self.opened()
        island.begin_reply("ถาม")
        island.append_reply("ตอบ")
        island.finish_reply("complete", tail="")
        island.read_on()
        self.assertEqual(self.shown(island), {"reply_card", "field", "sound"})
        self.assertEqual(island.entry.placeholderText(), window.t("island_ask_more"))
        island.entry.setText("แล้วอีกข้อ")
        island.sync()
        self.assertEqual(island.shown, "reply")  # Writing does not take the answer away
        with patch.object(window, "send", return_value=True) as send:
            island.send.click()
        send.assert_called_once_with(quick_prompt="แล้วอีกข้อ")
        self.assertEqual(island.entry.text(), "")
        island.again.click()  # On to the switches, which an answer has no room for
        self.assertEqual(self.shown(island), {"field", "tool_strip"})

    def test_four_switches_and_the_rest_behind_more(self):
        self.chat_model()
        window, island = self.opened()
        seen = lambda: [chip for chip in island.tool_buttons if chip.isVisibleTo(island)]  # noqa: E731
        first = [island.q_mic, island.q_speech, island.q_control, island.q_more]
        self.assertEqual(seen(), first)
        low = island.tall.target
        island.q_more.click()
        self.assertEqual(seen(), [*first, island.q_web, island.q_hand, island.q_live])
        self.assertGreater(island.tall.target, low)
        QTest.qWait(50)  # Laid out and shown, as for a user
        island.q_more.click()
        self.assertEqual((seen(), island.tall.target), (first, low))  # As small as before
        island.q_more.click()
        island.expand(False)
        island.expand(True)
        self.assertEqual(seen(), first)  # Closed again the next time
        hands = SimpleNamespace(
            enabled=True, controller=SimpleNamespace(paused=False, label="ชี้"), island_can_resume=lambda: False
        )
        with patch.object(island, "hand_control", return_value=hands):
            island.sync()
            self.assertIn(island.q_hand, seen())  # What stops the hand is never behind another press
            island.details.layout().activate()
            self.assertEqual(island.q_hand.y(), island.q_mic.y())
        island.sync()
        self.assertEqual(seen(), first)

    def live_ready(self):
        self.chat_model()
        self.store.set_preference("desktop_control", "1")
        window, island = self.opened()
        self.enterContext(patch.object(window.voice, "start"))  # No microphone and no model
        self.enterContext(patch.object(window_live, "warm_models"))
        return window, island

    def test_the_live_assistant_starts_behind_more_and_its_stop_is_always_in_view(self):
        window, island = self.live_ready()
        island.q_more.click()
        QTest.qWait(30)
        spot = island.q_live.mapTo(island, island.q_live.rect().center())
        QTest.mouseClick(island.q_live, Qt.MouseButton.LeftButton)
        self.assertTrue(window_tools.live_session_active(window))
        self.assertTrue(window.control_only)
        window.voice.start.assert_called_once_with(True)
        QTest.qWait(30)
        under = island.childAt(spot)  # The notice moved the card: another switch can be there now
        for kind in (QEvent.Type.MouseButtonDblClick, QEvent.Type.MouseButtonRelease):
            at = QPointF(under.rect().center())
            QApplication.sendEvent(
                under,
                QMouseEvent(kind, at, at, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier),
            )
        self.assertIs(under, island.q_control)
        self.assertEqual(self.store.preference("desktop_control"), "1")  # A double-click must not forbid the control
        island.expand(False)
        island.expand(True)
        self.assertFalse(island.more_on)
        self.assertTrue(island.q_mic.isVisibleTo(island) and island.q_mic.isChecked())
        self.assertEqual(island.q_mic.text(), window.t("tray_live_switch"))
        self.assertEqual(island.q_mic.accessibleName(), window.t("island_q_live_stop"))
        self.assertTrue(island.q_input.isVisibleTo(island))
        for expected in (True, False):
            island.q_input.click()
            self.assertEqual(window._live_mic_muted, expected)
            self.assertTrue(window_tools.live_session_active(window))
        island.q_mic.click()
        self.assertFalse(window_tools.live_session_active(window) or window.control_only)
        self.assertEqual(island.q_mic.text(), window.t("island_n_mic"))
        self.assertFalse(island.q_mic.isChecked())
        self.assertFalse(island.q_live.isVisibleTo(island))
        island.q_more.click()
        self.assertTrue(island.q_live.isVisibleTo(island))  # Back in its place, off
        self.assertFalse(island.q_live.isChecked())

    def test_live_mic_focus_does_not_pin_island_after_pointer_leaves(self):
        window, island = self.live_ready()
        window._live_session_active = True
        self.addCleanup(setattr, window, "_live_session_active", False)
        window.voice.island_draft = True
        window.voice.state = "listening"
        with (
            patch("fairy.island.QCursor.pos", return_value=QPoint(-30000, -30000)),
            patch.object(type(island), "isActiveWindow", return_value=True),
            patch.object(QApplication, "focusWidget", return_value=island.q_input),
        ):
            island.expand(True)
            self.assertTrue(island.collapse_timer.isActive())
            desktop.until(lambda: not island.expanded)
        self.assertTrue(window._live_session_active)

    def test_every_switch_has_room_for_its_name_with_hand_music_and_live_on(self):
        window, island = self.live_ready()
        window.music_on = True
        hands = SimpleNamespace(
            enabled=True, controller=SimpleNamespace(paused=False, label="ชี้"), island_can_resume=lambda: False
        )
        font = QFont(island.q_mic.font())
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.Medium)
        need = QFontMetrics(font).horizontalAdvance
        with patch.object(island, "hand_control", return_value=hands):
            island.toggle_more()
            for live, count in ((False, 9), (True, 9)):
                if live:
                    window_tools.toggle_live_session(window)
                    self.addCleanup(window_tools.toggle_live_session, window)
                for scale in (90, 100, 125):
                    with self.subTest(live=live, scale=scale):
                        self.store.set_preference("island_scale", str(scale))
                        island.configure()
                        island.sync()
                        QApplication.processEvents()
                        chips = [chip for chip in island.tool_buttons if chip.isVisibleTo(island)]
                        self.assertEqual(len(chips), count)
                        for chip in chips:
                            self.assertLessEqual(need(chip.text()), chip.width(), chip.text())
                            self.assertTrue(island.rect().contains(QRect(chip.mapTo(island, QPoint()), chip.size())))

    def test_the_closed_island_shows_that_gemini_live_hears(self):
        """The microphone and the screen leave the PC then, and `voice` is off: only the eye was to be seen."""
        window, island = self.opened()
        island.expand(False)
        self.assertEqual(island.face_picture, "")
        window.gemini_live_worker = Mock()
        self.addCleanup(setattr, window, "gemini_live_worker", None)
        island.sync()
        self.assertEqual((island.face_words, island.face_picture), ("", "listening"))
        self.assertEqual(island.aura_for(window.voice).name(), AURA["listening"].lower())
        self.assertIn(window.t("mic_listening"), island.summary.accessibleName())
        window.motion_enabled = True
        with patch.object(island, "idle_seconds", return_value=9999.0):
            island.check_drowsy()
            self.assertEqual(island.drowsy.target, 0.0)  # It does not doze while it listens
        window.motion_enabled = False
        window.gemini_live_worker = None
        island.sync()
        self.assertEqual(island.face_picture, "")

    def test_the_hands_button_changes_rows_without_leaving_deleted_items_behind(self):
        """PySide kept the button's old place after Qt had deleted it; a new thread at that address crashed Fairy."""
        _, island = self.opened()
        kept = lambda: sum(type(w) is QWidgetItem for w in shiboken6.getAllValidWrappers())  # noqa: E731
        hands = SimpleNamespace(
            enabled=False, controller=SimpleNamespace(paused=False, label="ชี้"), island_can_resume=lambda: False
        )
        with patch.object(island, "hand_control", return_value=hands):
            island.sync()
            before = kept()
            for _ in range(40):
                hands.enabled = not hands.enabled
                island.sync()
        self.assertEqual(kept(), before)

    def test_short_answers_stand_side_by_side_and_long_ones_do_not(self):
        window, island = self.opened()
        for options, rows in (
            (("Spotify", "YouTube", "ไฟล์ในเครื่อง"), 1),
            (("Google Chrome", "Microsoft Edge", "Firefox", "เปิดทุกตัว"), 2),
            (("เปิดโฟลเดอร์ดาวน์โหลดแล้วเรียงไฟล์ตามวันที่แก้ไขล่าสุด", "ยกเลิก"), 2),
        ):
            with self.subTest(options=options):
                island.show_question(SimpleNamespace(text="อันไหนคะ", note="", options=options))
                island.grab()  # Lays it out
                chips = island.ask_bar.findChildren(Answer)
                self.assertEqual([chip.toolTip() for chip in chips], list(options))
                self.assertEqual(island.ask_bar.layout().count(), rows)
                for number, chip in enumerate(chips, 1):
                    if chip.short:
                        self.assertGreaterEqual(chip.width(), Answer.need(number, options[number - 1]))
                island.clear_question()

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

    def test_an_answer_written_while_closed_is_opened_at_its_full_height(self):
        window = self.window()
        window.motion_enabled = False
        island = window.island
        island.begin_reply("ถาม")
        island.append_reply("คำ " * 400)
        island.finish_reply("complete", tail="")
        self.assertFalse(island.expanded)  # The big chat is in view
        island.expand(True)
        self.assertEqual(island.reply.height(), REPLY_MAX_HEIGHT)  # Was one line high the first time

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

    def test_long_question_note_stays_compact_and_strips_markdown(self):
        window, island = self.opened()
        long_note = (
            "รายงานการค้นหา: ข้อมูลล่าสุดเกี่ยวกับรถบินได้\n\n"
            + "* **Tesla Roadster (รุ่น Rocket):** มีการติดตั้ง Cold-Gas Thrusters เพื่อให้ลอยตัวได้จริงในการทดสอบ\n"
            + "* **การผลิตเป้าหมาย:** บริษัทตั้งเป้าผลิตรถรุ่นนี้ในปี 2028\n"
            + "* **สถานะปัจจุบัน:** ยังไม่มีการส่งมอบที่ยืนยันได้ " * 5
        )
        island.show_question(
            SimpleNamespace(
                text="ต้องการให้ค้นหาข้อมูลเพิ่มเติมเกี่ยวกับข้อจำกัดทางกฎหมายหรือไม่",
                note=long_note,
                options=["ตรวจสอบข้อจำกัดทางกฎหมาย", "เปรียบเทียบเทคโนโลยี eVTOL", "ค้นหาใบรับรอง FAA"],
            )
        )
        island.grab()
        shown_note = island.words.text()
        self.assertNotIn("**", shown_note)
        self.assertLess(len(shown_note), len(long_note))
        self.assertLess(island.height(), 460)


if __name__ == "__main__":
    unittest.main()
