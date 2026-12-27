"""Small talk gets a short answer even from a model that writes essays; real questions are left whole."""

import asyncio
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy.brevity import Brake, full_hint, limit_for, sum_up_hint, takes_thought, thinks_first
from fairy.core import Message, Profile, Provider
from fairy.persona import Persona, without_recital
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


class ThinkingAndSummingUp(unittest.TestCase):
    def test_conditions_choices_causes_and_puzzles_take_thought(self):
        for text in (
            "แอนสูงกว่าบี บีสูงกว่าซี ใครเตี้ยที่สุด",
            "ควรซื้อบ้านหรือเช่าดีถ้าเงินเดือน 30,000",
            "ช่วยเปรียบเทียบข้อดีข้อเสียของรถไฟฟ้ากับรถน้ำมัน",
            "ไฟห้องน้ำดับ แต่ห้องอื่นติด น่าจะเป็นที่อะไร",
            "should I rent or buy a flat this year?",
            "ประชุมเก้าโมงครึ่ง เดินทาง 40 นาที ควรออกจากบ้านตอนไหน",
            "กล่องแดงอยู่บนสุด กล่องดำอยู่ใต้กล่องขาว กล่องฟ้าอยู่ล่างสุด กล่องที่สองสีอะไร",
        ):
            self.assertTrue(takes_thought(text), text)

    def test_talk_writing_and_summaries_are_answered_at_once(self):
        for text in ("สวัสดี วันนี้เป็นไงบ้าง", "ขอบคุณนะ", "เปิดเพลงให้หน่อย", "เขียนกลอนวันเกิดให้เพื่อนหน่อยนะ", "สรุปบทความนี้ให้หน่อย ถ้ายาวควรตัดอะไรดี"):
            self.assertFalse(takes_thought(text), text)

    def test_asking_for_thought_counts_however_short(self):
        for text in ("คิดดี ๆ นะ", "คิดก่อนตอบ", "think carefully"):
            self.assertTrue(thinks_first(text) and takes_thought(text), text)

    def test_how_to_sum_up_is_told_only_when_that_is_asked(self):
        for text in ("สรุปให้หน่อย", "ช่วยย่อให้หน่อย", "จับประเด็นสำคัญ", "summarize this"):
            self.assertTrue(sum_up_hint(text), text)
        for text in ("สรุปว่าไปไหนดี", "สวัสดี", "สรุปกำไรเท่าไหร่"):
            self.assertEqual(sum_up_hint(text), "", text)
        self.assertIn("3 ข้อพอดี", sum_up_hint("สรุปเป็น 3 ข้อสั้น ๆ\n" + "ข่าวยาว " * 40))
        self.assertIn("ไม่เกิน 6 ข้อ", sum_up_hint("สรุปข่าวนี้\n" + "ก " * 60 + "มี 9 ข้อ " + "ข " * 60))


class Recital(unittest.TestCase):
    said = "เปิดร้านวันที่ 12 ค่ะ\n\nFairy เป็น AI ผู้ช่วยระดับสูงที่วิเคราะห์ตามหลักฐานค่ะ\n\nตอบเสร็จแล้วค่ะ"

    def test_a_line_that_only_describes_fairy_is_left_out(self):
        self.assertEqual(without_recital(self.said, "สรุปให้หน่อย"), "เปิดร้านวันที่ 12 ค่ะ\n\nตอบเสร็จแล้วค่ะ")
        self.assertEqual(without_recital("เก้าโมงค่ะ\n\nน้ำเสียง: รายงานผลค่ะ\n\nFairy วิเคราะห์จากข้อมูลที่ให้มาค่ะ", "สรุป"), "เก้าโมงค่ะ")
        self.assertEqual(without_recital("ได้ค่ะ\n\nFairy เป็นแบบจำลองภาษาขนาดใหญ่ที่ตอบตามหลักฐานค่ะ", "ทำไงดี"), "ได้ค่ะ")

    def test_it_stays_where_it_is_the_answer(self):
        self.assertEqual(without_recital(self.said, "เธอคือใคร"), self.said)
        self.assertEqual(without_recital("Fairy เป็น AI บน Windows ค่ะ", "อะไรนะ"), "Fairy เป็น AI บน Windows ค่ะ")
        for line in ("Fairy วิเคราะห์แล้วค่ะ", "Fairy วิเคราะห์ว่าข้อมูลที่ให้มาผิดค่ะ", "Fairy สรุปยอดที่ให้มาได้ 40 บาทค่ะ"):
            self.assertIn(line, without_recital("ดีค่ะ\n" + line, "ดีไหม"))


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
