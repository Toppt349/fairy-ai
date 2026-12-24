"""A mistyped command is guessed, asked back, and only done after a yes."""

import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy import deck_agent, desktop_control, guess, persona
from fairy.apps import App, Catalog
from fairy.desktop_control import Command
from tests import test_desktop as desktop

APPS = (
    App("Google Chrome", "chrome"),
    App("Notepad", "notepad"),
    App("Calculator", "calc"),
    App("Discord", "discord"),
)


def catalog():
    found = Catalog(lambda: APPS)
    found.load()
    return found


class Reading(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(desktop_control, "installed", catalog())
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_near_misses_name_one_command(self):
        for typed, phrase in (
            ("เปิดดครม", "เปิด Google Chrome"),
            ("เปิดโคม", "เปิด Google Chrome"),
            ("เปิดยทูป", "เปิด YouTube"),
            ("เปิดยูป", "เปิด YouTube"),
            ("ปิตโครม", "ปิด Google Chrome"),
            ("บิดโครม", "ปิด Google Chrome"),
            ("ปิโครม", "ปิด Google Chrome"),
            ("ปิตโครมให้หน่อย", "ปิด Google Chrome"),
        ):
            with self.subTest(typed):
                found = guess.read(typed, APPS)
                self.assertIsNotNone(found)
                self.assertEqual((found.heard, found.phrase), (typed, phrase))
                self.assertIn(phrase, found.question)

    def test_ordinary_talk_and_clear_commands_are_left_alone(self):
        for text in (
            "ผิดครับ",
            "ปิดงบประจำปียังไง",
            "เปิดใจคุยกันหน่อย",
            "บิดผ้าให้แห้ง",
            "เปิดคอม",
            "สวัสดี",
            "เปิดโครม",
            "ปิด Chrome",
            "โครมคืออะไร",
            "ช่วยอธิบายว่าเปิดโคมลอยอันตรายไหม",
        ):
            with self.subTest(text):
                self.assertIsNone(guess.read(text, APPS))

    def test_missing_letters_in_chart_and_slide_words_are_accepted(self):
        for text in ("ทำกาฟยอดขาย", "ขอกร๊าฟหน่อย"):
            self.assertTrue(persona.CHART_WORDS.search(text), text)
        for text in ("ทำสไลเรื่องแมว", "ทำสไลดเรื่องแมว", "สร้างสไลท์ 5 หน้า เรื่องแมว"):
            self.assertTrue(deck_agent.wants_deck(text), text)
        self.assertEqual(deck_agent.brief_of("ทำสไลเรื่องแมว").topic, "แมว")
        self.assertFalse(persona.CHART_WORDS.search("กาแฟแก้วนี้"))
        self.assertFalse(deck_agent.wants_deck("ทำสไลเดอร์ในเว็บ"))


class AskingInTheChat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model

    def run_turns(self, *turns):
        self.chat_model()
        self.store.set_preference("desktop_control", "1")
        self.store.set_preference("memory_auto", "0")
        window = self.window()
        window.select_input_mode(True)  # Chat mode gives no orders, so there is no slip to ask about
        opened = []

        async def execute(plan, *args, **kwargs):
            opened.append(plan)
            return "desktop_done", "", None

        installed = catalog()
        for target in ("fairy.desktop_control.installed", "fairy.window.installed_apps"):
            patcher = patch(target, installed)
            patcher.start()
            self.addCleanup(patcher.stop)
        with patch("fairy.window.ChatWorker.run_desktop", new=self.recording(opened)):
            for turn in turns:
                window.input.setPlainText(turn)
                window.send()
                desktop.until(lambda: window.worker is None)
        return window, opened

    @staticmethod
    def recording(opened):
        async def run_desktop(worker, provider):
            opened.append(worker.desktop[0])
            worker.parts.append("ทำแล้ว")

        return run_desktop

    def test_it_asks_first_and_does_nothing_yet(self):
        window, opened = self.run_turns("เปิดดครม")
        self.assertEqual(opened, [])
        self.assertEqual(window.island.question.options, ("ใช่", "ไม่"))
        self.assertIn("เปิด Google Chrome", window.island.question.text)

    def test_yes_does_it_and_remembers_the_words(self):
        window, opened = self.run_turns("เปิดดครม", "ใช่")
        self.assertEqual(opened, [Command("launch", "Google Chrome")])
        self.assertEqual(
            [row[1:3] for row in self.store.aliases()], [("เปิดดครม", "เปิด Google Chrome")]
        )

    def test_no_does_nothing_and_remembers_nothing(self):
        window, opened = self.run_turns("เปิดดครม", "ไม่")
        self.assertEqual(opened, [])
        self.assertEqual(self.store.aliases(), [])
        self.assertEqual(
            self.store.messages(window.conversation)[-1].content, window.t("guess_declined")
        )


if __name__ == "__main__":
    unittest.main()
