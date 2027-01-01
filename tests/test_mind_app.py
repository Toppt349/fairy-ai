"""The simulated feelings and learned habits inside the app."""

import unittest
from datetime import datetime, timedelta
from random import Random
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QScrollArea

from fairy import character
from fairy.apps import App, Catalog
from fairy.desktop_control import Command, DesktopError
from fairy.eye_life import Life
from fairy.mind_ui import MindDialog
from tests import test_desktop as desktop

NOW = datetime(2026, 11, 29, 9, 30)


class EyeAndLines(unittest.TestCase):
    def blink(self, feeling):
        life = Life(Random(1))
        return min(life.step(i / 10, "idle", feeling=feeling).blink for i in range(60))

    def test_a_sleepy_eye_stays_half_closed(self):
        self.assertEqual(self.blink("calm"), 0.0)
        self.assertGreater(self.blink("sleepy"), 0.25)

    def test_a_focused_eye_wanders_less(self):
        def reach(feeling):
            life = Life(Random(2))
            return max(abs(life.step(i / 10, "idle", feeling=feeling).dx) for i in range(600))

        self.assertLess(reach("focused"), reach("calm"))

    def test_a_familiar_fairy_has_her_own_greeting_and_a_focused_one_adds_nothing(self):
        lines = character.load_lines(None)
        self.assertTrue(lines["greet_close"])
        close = character.pick("สวัสดี", "ค่ะ", "balanced", lines, Random(1), closeness=0.8)
        self.assertIn(close, [x.replace("{title}", "มาสเตอร์") for x in lines["greet_close"]])
        new = character.pick("สวัสดี", "ค่ะ", "balanced", lines, Random(1), closeness=0.1)
        self.assertIn(new, [x.replace("{title}", "มาสเตอร์") for x in lines["greet"]])
        self.assertEqual(
            character.pick("สวัสดี", "ค่ะ", "balanced", lines, Random(1), mood="focused"), ""
        )


class InTheApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model

    def ready(self, fail=False):
        self.chat_model()
        self.store.set_preference("desktop_control", "1")
        self.store.set_preference("memory_auto", "0")
        window = self.window()
        found = Catalog(lambda: (App("Google Chrome", "chrome"),))
        found.load()
        for target in ("fairy.desktop_control.installed", "fairy.window.installed_apps"):
            patcher = patch(target, found)
            patcher.start()
            self.addCleanup(patcher.stop)

        async def execute(plan, *args, **kwargs):
            if fail:
                raise DesktopError("desktop_missing", plan.target)
            return "desktop_opened_result", plan.target

        patcher = patch("fairy.worker.execute", execute)
        patcher.start()
        self.addCleanup(patcher.stop)
        return window

    def say(self, window, text):
        window.input.setPlainText(text)
        window.send()
        desktop.until(lambda: window.worker is None)

    def test_opening_an_app_is_counted_and_kind_words_are_felt(self):
        window = self.ready()
        window.select_input_mode(True)
        self.say(window, "เปิด Chrome")
        self.assertEqual([row[0] for row in window.habits.rows()], ["Google Chrome"])
        window.select_input_mode(False)
        before = window.mind.feel(datetime.now()).cheer
        self.say(window, "ขอบคุณนะ")
        self.assertGreater(window.mind.feel(datetime.now()).cheer, before)

    def test_only_user_words_guide_the_response_and_eye(self):
        window = self.ready()
        _, api, _, _ = window.prepare_chat("ยังใช้ไม่ได้", "offline", None)
        self.assertIn("ตรวจข้อทักท้วง", api.desktop_context)
        _, api, _, _ = window.prepare_chat("สรุปเอกสาร ยังใช้ไม่ได้", "offline", None, user_words="สรุปเอกสาร")
        self.assertNotIn("ตรวจข้อทักท้วง", api.desktop_context)
        with patch.object(window.island.eye, "react") as react:
            self.say(window, "เก่งมาก")
            react.assert_any_call("praise")
            react.reset_mock()
            self.say(window, "ไม่เก่งเลย")
            self.assertNotIn(("praise",), [call.args for call in react.call_args_list])

    def test_a_failed_opening_is_not_a_habit(self):
        window = self.ready(fail=True)
        window.select_input_mode(True)
        self.say(window, "เปิด Chrome")
        self.assertEqual(
            self.store.messages(window.conversation)[-1].content,
            window.t("desktop_missing", value="Google Chrome"),
        )
        self.assertEqual(window.habits.rows(), [])

    def test_with_the_switches_off_nothing_is_noted(self):
        self.store.set_preference("habits_on", "0")
        self.store.set_preference("mind_on", "0")
        window = self.ready()
        window.select_input_mode(True)
        self.say(window, "เปิด Chrome")
        window.select_input_mode(False)
        self.say(window, "ขอบคุณนะ")
        self.assertEqual(window.habits.rows(), [])
        self.assertEqual(window.mind.reasons, [])

    def habit(self, window):
        for days in (3, 2, 1):
            window.habits.note("Google Chrome", NOW - timedelta(days=days))

    @staticmethod
    def at_the_pc(idle=0.0):
        return patch.multiple(
            "fairy.companion",
            idle_seconds=lambda: idle,
            full_screen_app=lambda *_: False,
        )

    def test_fairy_offers_a_habit_and_yes_does_it(self):
        window = self.ready()
        self.habit(window)
        with self.at_the_pc():
            self.assertTrue(window.offer_habit(NOW))
        self.assertEqual(window.island.question.options, ("ใช่", "ไม่"))
        self.assertIn("Google Chrome", window.island.question.text)
        with patch("fairy.worker.ChatWorker.run_desktop", new=self.recording(opened := [])):
            window.answer_question("ใช่")
            desktop.until(lambda: window.worker is None)
        self.assertEqual(opened, [Command("launch", "Google Chrome")])
        self.assertEqual(self.store.aliases(), [])

    def test_no_is_counted_as_a_refusal(self):
        window = self.ready()
        self.habit(window)
        with self.at_the_pc():
            window.offer_habit(NOW)
        window.answer_question("ไม่")
        desktop.until(lambda: window.worker is None)
        self.assertEqual(window.habits.refused, {"Google Chrome": 1})

    def test_no_offer_while_the_user_is_away(self):
        window = self.ready()
        self.habit(window)
        with self.at_the_pc(idle=3600.0):
            self.assertFalse(window.offer_habit(NOW))
        self.assertIsNone(window.island.question)

    @staticmethod
    def recording(opened):
        async def run_desktop(worker, provider):
            opened.append(worker.desktop[0])
            worker.parts.append("ทำแล้ว")

        return run_desktop

    def test_the_page_shows_and_deletes(self):
        window = self.ready()
        self.habit(window)
        window.mind.heard("เก่งมาก", datetime.now())
        dialog = MindDialog(window)
        self.addCleanup(dialog.close)
        dialog.show()
        self.assertIn("คุณชม", dialog.why.text())
        self.assertEqual(len(dialog.deletes), 1)
        dialog.deletes[0].click()
        self.assertEqual(window.habits.rows(), [])
        dialog.reset.click()
        self.assertEqual(window.mind.reasons, [])
        dialog.mind_on.setChecked(False)
        self.assertEqual(self.store.preference("mind_on"), "0")


class NatureInTheApp(unittest.TestCase):
    """The nature, wishes and memory care as the window uses them."""

    setUpClass = InTheApp.setUpClass
    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model
    ready = InTheApp.ready
    say = InTheApp.say
    at_the_pc = staticmethod(InTheApp.at_the_pc)

    def lonely(self, window):
        window.mind.heard("สวัสดี", NOW - timedelta(hours=9))

    def test_she_never_starts_a_message_unless_the_user_switched_it_on(self):
        window = self.ready()
        self.lonely(window)
        with self.at_the_pc():
            self.assertIsNone(window.offer_nudge(NOW))
        self.assertEqual(window.island.notice, "")

    def test_with_it_on_a_lonely_fairy_says_one_short_line_and_then_waits(self):
        self.store.set_preference("initiative_on", "1")
        window = self.ready()
        self.lonely(window)
        with self.at_the_pc():
            self.assertEqual(window.offer_nudge(NOW), "social")
            self.assertTrue(window.island.notice)
            self.assertIsNone(window.offer_nudge(NOW + timedelta(hours=1)))

    def test_she_stays_quiet_while_the_user_is_typing_or_away_or_the_mind_is_off(self):
        self.store.set_preference("initiative_on", "1")
        window = self.ready()
        self.lonely(window)
        window.input.setPlainText("กำลังพิมพ์อยู่")
        with self.at_the_pc():
            self.assertIsNone(window.offer_nudge(NOW))
        window.input.clear()
        with self.at_the_pc(idle=3600.0):
            self.assertIsNone(window.offer_nudge(NOW))
        self.store.set_preference("mind_on", "0")
        with self.at_the_pc():
            self.assertIsNone(window.offer_nudge(NOW))

    def test_the_tone_note_reaches_the_model_only_while_the_mind_is_on(self):
        window = self.ready()
        window.mind.closeness = 0.9
        self.assertIn("สนิท", window.mind_note())
        self.store.set_preference("mind_on", "0")
        self.assertEqual(window.mind_note(), "")

    def test_the_voice_is_a_little_slower_at_night_and_untouched_when_the_mind_is_off(self):
        window = self.ready()
        with (
            patch.dict("fairy.mind_style.PACE", {"sleepy": 0.95}),  # The shared setUp turns the pace off
            patch("fairy.window.datetime") as clock,
        ):
            clock.now.return_value = NOW.replace(hour=3)
            self.assertLess(window.mood_pace(1.0), 1.0)
        self.store.set_preference("mind_on", "0")
        self.assertEqual(window.mood_pace(1.0), 1.0)

    def test_the_page_shows_wishes_and_nature_and_the_switch_is_off_by_default(self):
        window = self.ready()
        dialog = MindDialog(window)
        self.addCleanup(dialog.close)
        dialog.show()
        self.assertEqual(
            set(dialog.meters),
            {"energy", "cheer", "closeness", "focus", "social", "curious", "helpful"},
        )
        self.assertEqual(
            set(dialog.trait_meters), {"warmth", "playfulness", "curiosity", "directness"}
        )
        self.assertEqual(dialog.trait_meters["warmth"].bar.value(), 50)
        self.assertFalse(dialog.initiative.isChecked())
        dialog.initiative.setChecked(True)
        self.assertEqual(self.store.preference("initiative_on"), "1")

    def test_the_page_shows_percent_dims_when_off_and_fits_without_sideways_scrolling(self):
        window = self.ready()
        dialog = MindDialog(window)
        self.addCleanup(dialog.close)
        dialog.show()
        self.assertTrue(dialog.meters["energy"].percent.text().endswith("%"))
        self.assertTrue(dialog.initiative.isEnabled())
        dialog.mind_on.setChecked(False)
        self.assertEqual(dialog.meters["energy"].percent.text(), "–")
        self.assertFalse(dialog.initiative.isEnabled())
        self.assertEqual(dialog.dot.on, False)
        area = dialog.findChild(QScrollArea)
        self.assertEqual(area.horizontalScrollBar().maximum(), 0)

    def test_tidying_memories_deletes_the_weaker_repeat_only_after_a_yes(self):
        window = self.ready()
        self.store.add_memory("ชอบกาแฟดำไม่ใส่น้ำตาล", importance=2)
        self.store.add_memory("ชอบกาแฟดำไม่ใส่น้ำตาลเลย", importance=4)
        self.store.add_memory("แมวชื่อมะลิ")
        with patch.object(window, "confirm", return_value=False):
            self.assertEqual(window.tidy_memories(), window.t("tidy_declined"))
        self.assertEqual(len(self.store.memory_items()), 3)
        with patch.object(window, "confirm", return_value=True):
            self.assertIn("1", window.tidy_memories())
        left = [m.text for m in self.store.memory_items()]
        self.assertEqual(sorted(left), ["ชอบกาแฟดำไม่ใส่น้ำตาลเลย", "แมวชื่อมะลิ"])
        self.assertEqual(window.tidy_memories(), window.t("tidy_none"))

    def test_the_tidy_command_works_from_the_chat(self):
        window = self.ready()
        self.store.add_memory("ชอบกาแฟดำไม่ใส่น้ำตาล", importance=2)
        self.store.add_memory("ชอบกาแฟดำไม่ใส่น้ำตาลเลย", importance=4)
        with patch.object(window, "confirm", return_value=True):
            self.say(window, "จัดระเบียบความจำ")
        self.assertEqual(len(self.store.memory_items()), 1)


if __name__ == "__main__":
    unittest.main()
