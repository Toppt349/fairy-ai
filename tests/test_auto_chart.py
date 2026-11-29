"""A chart the user asked for is drawn from real numbers even when the model does not send one."""

import asyncio
import json
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy.auto_chart import build
from fairy.charts import parse_chart
from fairy.core import Message, Profile, Provider
from fairy.providers import ChatProvider
from fairy.research import CitationStripper, clean_web_answer
from fairy.worker import ChatWorker
from tests import test_desktop as desktop

ASK = "ทำกราฟยอดขาย ม.ค. 120 ก.พ. 150 มี.ค. 90 ให้หน่อย"
TABLE = """ยอดขายค่ะ

| เดือน | ยอดขาย | หมายเหตุ |
|---|---|---|
| ม.ค. | 1,200 บาท | ปกติ |
| **ก.พ.** | 1,500 บาท | ดี |
"""


def chart(block):
    assert block.startswith("```chart\n") and block.endswith("\n```"), block
    return parse_chart(block[len("```chart\n") : -4])


class FromTheUsersNumbers(unittest.TestCase):
    def test_labels_and_numbers_in_the_question_make_the_chart(self):
        drawn = chart(build(ASK, "ได้เลยค่ะ"))
        self.assertEqual(drawn.kind, "bar")
        self.assertEqual(drawn.labels, ["ม.ค.", "ก.พ.", "มี.ค."])
        self.assertEqual(drawn.series[0][1], [120, 150, 90])

    def test_the_forms_people_type(self):
        for prompt, labels, values in (
            ("กราฟ ส้ม=3, กล้วย=5, มะม่วง=2", ["ส้ม", "กล้วย", "มะม่วง"], [3, 5, 2]),
            ("make a bar chart: apple 1,200, banana 950", ["apple", "banana"], [1200, 950]),
            (
                "กราฟวงกลม\nอาหาร: 40%\nเดินทาง: 35%\nอื่นๆ: 25%",
                ["อาหาร", "เดินทาง", "อื่นๆ"],
                [40, 35, 25],
            ),
            ("ขอแผนภูมิ จันทร์ 5 บาท และ อังคาร 8 บาท", ["จันทร์", "อังคาร"], [5, 8]),
        ):
            with self.subTest(prompt):
                drawn = chart(build(prompt, "ค่ะ"))
                self.assertEqual((drawn.labels, drawn.series[0][1]), (labels, values))

    def test_the_kind_follows_the_words(self):
        for words, kind in (("กราฟเส้น", "line"), ("กราฟวงกลม", "pie"), ("กราฟโดนัท", "donut")):
            self.assertEqual(chart(build(words + " ก 1 ข 2", "ค่ะ")).kind, kind)

    def test_numbers_that_are_not_a_list_of_data_make_nothing(self):
        for prompt in (
            "ทำกราฟ 5 หน้า",
            "ทำกราฟประชากรไทยปี 2020 ถึง 2025",
            "กราฟเปรียบเทียบ iPhone 15 กับ iPhone 16",
            "กราฟยอดขาย ม.ค. 120",
            "กราฟอุณหภูมิ ในช่วง 10 ปี ย้อนหลัง 3 ประเทศ",
        ):
            with self.subTest(prompt):
                self.assertEqual(build(prompt, "ขอตัวเลขด้วยค่ะ"), "")

    def test_nothing_is_drawn_unless_a_chart_was_asked_for(self):
        self.assertEqual(build("ยอดขาย ม.ค. 120 ก.พ. 150", TABLE), "")

    def test_a_chart_the_model_already_sent_is_left_alone(self):
        sent = '```chart\n{"type":"bar","labels":["ก"],"values":[1]}\n```'
        self.assertEqual(build(ASK, sent), "")

    def test_a_broken_chart_from_the_model_is_replaced(self):
        self.assertTrue(build(ASK, "```chart\n{type: bar,\n```"))


class FromTheAnswer(unittest.TestCase):
    def test_a_table_in_the_answer_is_drawn_and_marked_unchecked(self):
        drawn = chart(build("ขอกราฟยอดขาย", TABLE))
        self.assertEqual(drawn.labels, ["ม.ค.", "ก.พ."])
        self.assertEqual(drawn.series, [("ยอดขาย", [1200, 1500])])
        self.assertEqual(drawn.unit, "บาท")
        self.assertIn("ยังไม่ได้ตรวจ", drawn.title)

    def test_a_list_in_the_answer_is_drawn(self):
        reply = "ได้ค่ะ\n- **ไทย**: 71 ล้านคน\n- เวียดนาม: 100 ล้านคน\n"
        drawn = chart(build("กราฟประชากร", reply))
        self.assertEqual((drawn.labels, drawn.series[0][1]), (["ไทย", "เวียดนาม"], [71, 100]))

    def test_columns_in_other_units_are_not_mixed_in(self):
        reply = "|รุ่น|ราคา|คะแนน|\n|-|-|-|\n|ก|100 บาท|4 ดาว|\n|ข|200 บาท|5 ดาว|"
        self.assertEqual(chart(build("กราฟราคา", reply)).series, [("ราคา", [100, 200])])

    def test_words_ranges_and_a_question_back_make_nothing(self):
        for reply in (
            "|ก|ข|\n|-|-|\n|x|ดี|\n|y|แย่|",
            "|ก|ข|\n|-|-|\n|x|10-20|\n|y|30-40|",
            "- ข้อ 1: เปิดแอป\n- ข้อ 2: ล็อกอิน",
            "ASK: ขอตัวเลขอะไรบ้างคะ\n- ยอดขาย: 1\n- กำไร: 2",
        ):
            with self.subTest(reply):
                self.assertEqual(build("ขอกราฟ", reply), "")

    def test_the_block_survives_the_cleaning_of_web_answers(self):
        block = build("กราฟ ก 1 ข 2", "ค่ะ")
        cleaned = clean_web_answer("ข้อมูล [1]\n\n" + block)
        body = cleaned[cleaned.index("```chart\n") + 9 : cleaned.rindex("```")]
        self.assertEqual(json.loads(body)["series"][0]["values"], [1, 2])


class WebAnswers(unittest.TestCase):
    def test_a_models_own_chart_in_a_web_answer_keeps_its_numbers(self):
        sent = (
            'ราคา [1]\n\n```chart\n{"type":"bar","labels":["ก","ข"],"values":[10,20]}\n```\nสรุป [2]'
        )
        for size in (1, 3, 7, len(sent)):
            stripper = CitationStripper()
            shown = "".join(stripper.feed(sent[i : i + size]) for i in range(0, len(sent), size))
            shown = clean_web_answer(shown + stripper.flush())
            self.assertIn('"values":[10,20]', shown, size)
            self.assertNotIn("[1]", shown)
            self.assertNotIn("[2]", shown)


class WorkerAndWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_the_chart_follows_the_answer_on_screen_and_in_the_record(self):
        class Model:
            calls = []

            async def stream(self, messages, system=None):
                yield "ได้ค่ะ"

        worker = ChatWorker(Model(), [Message("user", ASK)])
        worker.chart = lambda reply: build(ASK, reply)
        shown = []
        worker.delta.connect(shown.append)
        asyncio.run(worker.operation)
        self.assertIn("```chart", worker.answer())
        self.assertEqual("".join(shown), worker.answer())

    def test_asking_in_the_chat_saves_a_chart_even_when_the_model_sends_words(self):
        async def reply(provider, messages, **options):
            yield "ได้ค่ะ"

        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234", "m"), "th", "dark"
        )
        for name, value in (
            ("web_mode", "offline"),
            ("memory_auto", "0"),
            ("desktop_control", "0"),
        ):
            self.store.set_preference(name, value)
        window = self.window()
        with patch.object(ChatProvider, "stream", new=reply):
            window.input.setPlainText(ASK)
            window.send()
            desktop.until(lambda: window.worker is None)
        saved = self.store.messages(window.conversation)[-1].content
        self.assertIn('"values": [120, 150, 90]', saved)


if __name__ == "__main__":
    unittest.main()
