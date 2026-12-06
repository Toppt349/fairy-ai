"""Small talk gets a short answer even from a model that writes essays; real questions are left whole."""

import asyncio
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy.brevity import Brake, full_hint, limit_for
from fairy.core import Message, Profile, Provider
from fairy.persona import Persona
from fairy.providers import ChatProvider
from fairy.worker import ChatWorker
from tests import test_desktop as desktop

ESSAY = "สวัสดีค่ะ ยินดีที่ได้คุยด้วยนะคะ " + "วันนี้ Fairy มีเรื่องจะเล่าให้ฟังอีกยาวมากเลยค่ะ " * 40


class Limits(unittest.TestCase):
    def test_small_talk_gets_the_tight_limit(self):
        for text in (
            "สวัสดี",
            "ดีครับ",
            "ขอบคุณนะ",
            "กินข้าวยัง",
            "ทำอะไรอยู่",
            "เหนื่อยจัง",
            "ง่วงแล้ว",
            "โอเค",
            "ฝันดี",
            "hello",
            "thanks!",
            "เก่งมากเลย",
        ):
            with self.subTest(text):
                self.assertEqual(limit_for(text, "adaptive"), 200)

    def test_asking_for_content_is_never_cut(self):
        for text in (
            "อธิบายเรื่องหลุมดำหน่อย",
            "ทำไมท้องฟ้าสีฟ้า",
            "ขอสูตรไข่เจียว",
            "เขียนอีเมลลางาน",
            "ช่วยสรุปให้หน่อย",
            "สวัสดี ช่วยบอกวิธีติดตั้ง Python ทีละขั้นหน่อย",
            "เล่านิทานให้ฟังหน่อย",
            "how does a battery work",
            "list three ideas",
            "ขอบคุณ แล้วช่วยแปลประโยคนี้ด้วย",
            "เหนื่อยจัง ควรทำยังไงดี",
        ):
            with self.subTest(text):
                self.assertEqual(limit_for(text, "adaptive"), 0)

    def test_the_short_setting_also_bounds_other_short_questions(self):
        self.assertEqual(limit_for("เมืองหลวงของญี่ปุ่นคือเมืองอะไร", "short"), 500)
        self.assertEqual(limit_for("เมืองหลวงของญี่ปุ่นคือเมืองอะไร", "adaptive"), 0)
        self.assertEqual(limit_for("อธิบายเรื่องหลุมดำ", "short"), 0)

    def test_the_detailed_setting_switches_it_off(self):
        self.assertEqual(limit_for("สวัสดี", "detailed"), 0)


class InFull(unittest.TestCase):
    def test_asking_for_an_explanation_reminds_the_model_to_be_complete(self):
        for text in ("อธิบายเรื่องหลุมดำ", "ขอแบบละเอียด", "เล่ายาวๆ", "explain batteries", "สอนทีละขั้น"):
            self.assertIn("ละเอียด", full_hint(text), text)
        for text in ("สวัสดี", "เมืองหลวงของญี่ปุ่น", "ขอบคุณ"):
            self.assertEqual(full_hint(text), "", text)

    def test_the_short_setting_still_allows_long_explanations(self):
        self.assertIn("ละเอียดครบถ้วน", Persona(detail="short").instructions())
        for detail in (
            "short",
            "adaptive",
            "detailed",
        ):  # Fairy answers that way without announcing it
            self.assertIn("ห้ามบอกว่าจะตอบสั้น", Persona(detail=detail).instructions())


class Cutting(unittest.TestCase):
    def feed(self, text, limit=200, size=7):
        brake, out = Brake(limit), ""
        for at in range(0, len(text), size):
            piece, stop = brake.take(text[at : at + size])
            out += piece
            if stop:
                return out, True
        return out, False

    def test_it_stops_at_the_end_of_a_sentence(self):
        out, stopped = self.feed(ESSAY)
        self.assertTrue(stopped)
        self.assertLess(len(out), 400)
        self.assertGreaterEqual(len(out), 100)
        self.assertTrue(out.rstrip().endswith(("ค่ะ", "คะ", ".", "!", "?")), out[-30:])

    def test_without_any_ending_it_stops_at_a_space_and_says_there_was_more(self):
        out, stopped = self.feed("คำ " * 400)
        self.assertTrue(stopped)
        self.assertLessEqual(len(out), 402)
        self.assertTrue(out.endswith("…"))

    def test_a_short_answer_is_untouched(self):
        self.assertEqual(self.feed("สวัสดีค่ะ มาสเตอร์"), ("สวัสดีค่ะ มาสเตอร์", False))

    def test_code_is_never_cut(self):
        text = "```python\n" + "print(1)\n" * 80 + "```"
        self.assertEqual(self.feed(text), (text, False))


class InTheApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_the_worker_stops_asking_the_model_once_it_has_enough(self):
        sent = []

        class Model:
            calls = []

            async def stream(self, messages, system=None):
                for at in range(0, len(ESSAY), 10):
                    sent.append(1)
                    yield ESSAY[at : at + 10]

        worker = ChatWorker(Model(), [Message("user", "สวัสดี")])
        worker.limit = 200
        asyncio.run(worker.operation)
        self.assertLess(len(worker.answer()), 400)
        self.assertLess(len(sent), len(ESSAY) // 10)

    def test_a_greeting_in_the_chat_is_answered_briefly(self):
        async def reply(provider, messages, **options):
            await asyncio.sleep(0)
            for at in range(0, len(ESSAY), 12):
                yield ESSAY[at : at + 12]

        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234", "m"), "th", "dark"
        )
        for name, value in (("web_mode", "offline"), ("memory_auto", "0")):
            self.store.set_preference(name, value)
        self.store.set_preference("persona_detail", "adaptive")
        window = self.window()
        with patch.object(ChatProvider, "stream", reply):
            window.input.setPlainText("สวัสดี")
            window.send()
            desktop.until(lambda: window.worker is None)
        saved = self.store.messages(window.conversation)[-1]
        self.assertEqual(saved.status, "complete")
        self.assertLess(len(saved.content), 400)
        with patch.object(ChatProvider, "stream", reply):
            window.input.setPlainText("อธิบายเรื่องวันนี้อย่างละเอียด")
            window.send()
            desktop.until(lambda: window.worker is None)
        messages = self.store.messages(window.conversation)
        self.assertGreater(len(messages[-1].content), len(ESSAY) - 10)
        self.assertEqual(messages[-2].content, "อธิบายเรื่องวันนี้อย่างละเอียด")


if __name__ == "__main__":
    unittest.main()
