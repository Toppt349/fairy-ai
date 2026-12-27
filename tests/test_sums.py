"""Arithmetic in the chat is worked out by the program, never by the model."""

import asyncio
import unittest
from datetime import date, datetime

from fairy import sums
from fairy.core import Message
from fairy.schedule import request
from fairy.worker import ChatWorker


class Working(unittest.TestCase):
    def test_plain_expressions_need_no_model(self):
        for asked, answer in (
            ("3487 คูณ 269 ได้เท่าไหร่", "938,003"),
            ("(45.5+12.25)×8−120÷3.2 เท่ากับเท่าไหร่", "424.50"),
            ("15% ของ 2,400", "360"),
            ("สองร้อยห้าสิบ คูณ 4", "1,000"),
            ("รากที่สองของ 625", "25"),
            ("หมื่นสอง หาร 5", "2,400"),
            ("๑๒ x ๓", "36"),
        ):
            self.assertTrue(sums.direct(asked).endswith(f"= {answer}"), (asked, sums.direct(asked)))

    def test_dates_phone_numbers_and_talk_are_no_sums(self):
        for text in ("25/12/2026", "081-234-5678", "สวัสดี", "iPhone 17 ราคาเท่าไหร่", "1/0", "9**9**9"):
            self.assertEqual(sums.direct(text), "", text)

    def test_only_arithmetic_is_worked_out(self):
        for text in ("__import__('os')", "(1).real", "open('x')", "[1,2]", "x", "9**99999", "'a'*99", "1/0", "days(1, 2)"):
            with self.assertRaises(sums.CannotWork, msg=text):
                sums.work(text)

    def test_figures_reads_numbers_as_people_say_them(self):
        for said, digits in (
            ("สองหมื่นแปด", "28000"), ("พันห้า", "1500"), ("สองร้อยห้า", "205"), ("ร้อยเอ็ด", "101"), ("3หมื่น5", "35000"),
            ("1.5 ล้าน", "1500000"), ("สองล้าน", "2000000"), ("5k", "5000"), ("30 kg", "30 kg"), ("สามหมื่นห้าพันห้าร้อย", "35500"),
        ):  # fmt: skip
            self.assertEqual(sums.figures(said), digits)

    def test_which_messages_are_sums(self):
        for text in (
            "ซื้อเสื้อ 3 ตัว ตัวละ 250 ลด 15% จ่ายเท่าไหร่",
            "หนัก 72 กิโล สูง 175 BMI เท่าไหร่",
            "อีกกี่วันจะถึงวันที่ 14 กุมภาพันธ์",
        ):
            self.assertTrue(sums.wanted(text), text)
        for text in (
            "iPhone 17 Pro 256 ราคาตอนนี้เท่าไหร่",
            "500 ดอลลาร์กับ 300 ยูโร เป็นกี่บาท",  # The rate is not given
            "ควรนอนวันละกี่ชั่วโมง",
            "ขอสูตร 3 อย่างจากไข่ 2 ฟอง",
        ):
            self.assertFalse(sums.wanted(text), text)

    def test_a_long_text_to_sum_up_is_no_sum(self):
        text = "ครัวเรือนเข้าร่วม 1,840 หลัง จาก 4,600 หลัง ขยะลดจาก 31 ตัน เหลือ 22 ตัน ใช้งบ 640,000 บาท " * 5
        self.assertFalse(sums.wanted("สรุปให้หน่อย\n" + text))
        self.assertFalse(sums.wanted(text + "\nช่วยสรุปให้หน่อย"))
        self.assertTrue(sums.wanted("สรุปว่าซื้อ 3 ชิ้น ชิ้นละ 45 จ่ายกี่บาท"))

    def test_the_steps_a_model_wrote_are_worked_out_or_all_refused(self):
        found = sums.results("total = 3*250  # ราคารวม (บาท)\nanswer = total*(1-15/100)  # หลังลด (บาท)")
        self.assertEqual([number for _, number, _ in found], ["750", "637.50"])
        self.assertIn("637.50", sums.note(found))
        self.assertEqual(sums.results("NONE"), [])
        self.assertEqual(sums.results("a = 3\nb = c*2"), [])  # One bad line spoils the rest
        self.assertEqual(sums.work('days("2026-12-25", "2027-02-14")'), 51)
        self.assertEqual(sums.work('minutes("22:00", "06:30")'), 510)

    def test_a_change_to_the_sum_before_is_understood(self):
        earlier = ["ซื้อ 3 ตัว ตัวละ 250 บาท ลด 15% จ่ายเท่าไหร่"]
        self.assertIn("250", sums.about("แล้วถ้าลด 20% ล่ะ", earlier))
        self.assertEqual(sums.about("ขอบคุณนะ", earlier), "")


class Profile:
    def __init__(self, local):
        self.local = local


class Model:
    def __init__(self, reply, local=True):
        self.reply, self.profile, self.asked = reply, Profile(local), []

    async def stream(self, messages, *, system=None):
        self.asked.append((system, messages[-1].content))
        yield self.reply


class InTheChat(unittest.TestCase):
    def work_out(self, model, prompt):
        context = [Message("user", prompt)]
        worker = ChatWorker(model, context)
        self.addCleanup(worker.operation.close)
        worker.question, worker.research = prompt, ("engine",)
        return worker, asyncio.run(worker.work_out(model, context))

    def test_the_result_stands_beside_the_question_and_the_web_is_left_alone(self):
        model = Model("answer = 3*250*(1-15/100)  # ต้องจ่าย (บาท)")
        worker, context = self.work_out(model, "ซื้อเสื้อ 3 ตัว ตัวละ 250 ลด 15% จ่ายเท่าไหร่")
        self.assertIn("637.50", context[-1].content)
        self.assertIsNone(worker.research)
        self.assertEqual(model.asked[0][0], sums.SYSTEM)

    def test_an_online_model_is_not_asked_an_extra_time(self):
        model = Model("answer = 1", local=False)
        worker, context = self.work_out(model, "ซื้อเสื้อ 3 ตัว ตัวละ 250 ลด 15% จ่ายเท่าไหร่")
        self.assertEqual((model.asked, len(context[-1].content)), ([], len(worker.question)))
        worker, context = self.work_out(model, "3487 คูณ 269")  # The program needs nobody for this one
        self.assertIn("938,003", context[-1].content)
        self.assertEqual(model.asked, [])


class Reminders(unittest.TestCase):
    NOW = datetime(2026, 12, 25, 1, 30)  # A Friday

    def at(self, text):
        job = request(text, self.NOW)
        return job and job.once_at

    def test_a_named_day_or_date_is_that_day(self):
        self.assertEqual(self.at("เตือนวันที่ 5 มกราคม 9 โมง จ่ายค่าเทอม"), datetime(2027, 1, 5, 9))
        self.assertEqual(self.at("เตือน 5 ม.ค. 2570 บ่าย 2 ประชุม"), datetime(2027, 1, 5, 14))
        self.assertEqual(self.at("เตือนวันอาทิตย์นี้ 2 ทุ่ม ดูบอล"), datetime(2026, 12, 27, 20))
        self.assertEqual(self.at("เตือนวันศุกร์ 9 โมงเช้า ส่งงาน"), datetime(2026, 12, 25, 9))
        self.assertIsNone(self.at("เตือน 31 ก.พ. 9 โมง จ่ายบิล"))

    def test_a_corrected_time_is_the_second_one(self):
        self.assertEqual(self.at("เตือนพุธหน้าสิบโมง เออไม่ใช่ บ่ายโมง ไปหาหมอฟัน"), datetime(2026, 12, 30, 13))
        self.assertEqual(self.at("เตือนพรุ่งนี้ 8 โมง เอ้ย 9 โมง ออกกำลัง"), datetime(2026, 12, 26, 9))

    def test_refreshing_a_memory_is_no_reminder(self):
        self.assertIsNone(request("เตือนความจำหน่อยว่ามีอะไรบ้าง: พุธหน้าหมอฟันสิบโมง", self.NOW))


class Dates(unittest.TestCase):
    def test_days_are_whole_days(self):
        self.assertEqual(sums.days("2026-12-25", "2026-12-26"), 1)
        self.assertEqual(sums.days(str(date(1998, 3, 9)), "2026-12-25"), 10518)


if __name__ == "__main__":
    unittest.main()
