"""The simulated feelings and learned habits inside the app."""

import unittest
from datetime import datetime, timedelta
from random import Random
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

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
        self.assertIn(close, lines["greet_close"])
        new = character.pick("สวัสดี", "ค่ะ", "balanced", lines, Random(1), closeness=0.1)
        self.assertIn(new, lines["greet"])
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
        self.say(window, "เปิด Chrome")
        self.assertEqual([row[0] for row in window.habits.rows()], ["Google Chrome"])
        before = window.mind.feel(datetime.now()).cheer
        self.say(window, "ขอบคุณนะ")
        self.assertGreater(window.mind.feel(datetime.now()).cheer, before)

    def test_a_failed_opening_is_not_a_habit(self):
        window = self.ready(fail=True)
        self.say(window, "เปิด Chrome")
        self.assertEqual(window.habits.rows(), [])

    def test_with_the_switches_off_nothing_is_noted(self):
        self.store.set_preference("habits_on", "0")
        self.store.set_preference("mind_on", "0")
        window = self.ready()
        self.say(window, "เปิด Chrome")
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


if __name__ == "__main__":
    unittest.main()
