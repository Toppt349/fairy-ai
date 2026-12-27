"""Regression tests for context retention: local-turn preservation, rolling anchor & follow-up pin."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import context_anchor, screen_ask
from fairy.core import HISTORY_CHARS, Message, Profile, Provider, chat_context
from fairy.credentials import Credentials
from fairy.storage import Storage
from fairy.window import MainWindow


class ContextAnchorPureTests(unittest.TestCase):
    def test_history_budget_adapts_to_model_size_and_locality(self):
        self.assertEqual(context_anchor.history_budget("qwen3-4b-instruct", local=True), 6_500)
        self.assertEqual(context_anchor.history_budget("tiny", local=True), 6_500)
        self.assertEqual(context_anchor.history_budget("llama-3.1-8b", local=True), 10_000)
        self.assertEqual(context_anchor.history_budget("gpt-4o-mini", local=False), HISTORY_CHARS)

    def test_compact_local_turn_preserves_bounded_summary(self):
        long_reply = "บนหน้าจอมีปุ่มบันทึกสีน้ำเงิน " * 30
        out = context_anchor.compact_local_turn("assistant", long_reply, "หน้าจอ")
        self.assertTrue(out.startswith("[หน้าจอ] "))
        self.assertLessEqual(len(out), context_anchor.LOCAL_SUMMARY_MAX + 20)
        self.assertTrue(out.endswith("…"))

    def test_rolling_anchor_summarizes_dropped_turns_only_when_trimmed(self):
        turns = [
            Message("user", "ช่วยวางแผนทำแอปขายกาแฟชื่อ BeanFlow"),
            Message("assistant", "ได้เลยครับ " + "รายละเอียด " * 250),
            Message("user", "เพิ่มระบบสะสมแต้มด้วย"),
            Message("assistant", "เพิ่มให้แล้ว " + "รายละเอียด " * 250),
            Message("user", "สรุปขั้นตอนติดตั้ง"),
            Message("assistant", "ขั้นตอนที่ 1 ติดตั้ง Python"),
        ]
        # No trimming with large budget -> empty anchor
        full = chat_context(turns, "โอเค", max_chars=20_000)
        self.assertEqual(context_anchor.rolling_anchor(turns, full), "")

        # Tight budget -> trims earlier turns and builds rolling anchor keeping opening goal
        tight = chat_context(turns, "ทำต่อ", max_chars=1_800)
        anchor = context_anchor.rolling_anchor(turns, tight)
        self.assertIn("BeanFlow", anchor)
        self.assertIn("Earlier in this conversation", anchor)

    def test_followup_anchor_pins_previous_turn_for_deictic_thai_and_english(self):
        turns = [
            Message("user", "อธิบายข้อผิดพลาด TypeError ในไฟล์ app.py"),
            Message("assistant", "เกิดจากฟังก์ชัน render() รับพารามิเตอร์ไม่ครบ"),
            Message("user", "อันนั้นแก้ยังไง"),
        ]
        pin = context_anchor.followup_anchor("อันนั้นแก้ยังไง", turns)
        self.assertIn("TypeError", pin)
        self.assertIn("render()", pin)

        pin_en = context_anchor.followup_anchor("fix it please", turns)
        self.assertIn("TypeError", pin_en)

        # Standalone greeting or long self-contained question should not add a pin
        self.assertEqual(context_anchor.followup_anchor("สวัสดีครับ", turns), "")
        self.assertEqual(context_anchor.followup_anchor("ช่วยเขียนบทความ " * 15, turns), "")


TRIP = [
    Message("user", "ช่วยคิดที่เที่ยวให้หน่อย งบ 7,300 บาท ไปกับน้องชื่อมะปราง"),
    Message("assistant", "แนะนำ 3 ที่ค่ะ 1. เกาะล้าน 2. เขาค้อ อากาศเย็น 3. เมืองน่าน"),
    Message("user", "เอาที่พักของที่ที่สองด้วย"),
    Message("assistant", "ที่เขาค้อแนะนำบ้านไร่สายหมอกค่ะ คืนละ 1,450 บาท มีอาหารเช้า"),
    Message("user", "แมวกินกล้วยได้ไหม"),
    Message("assistant", "กินได้นิดหน่อยค่ะ แต่ไม่ควรบ่อย"),
    Message("user", "ขอสูตรไข่ตุ๋น"),
    Message("assistant", "ใช้ไข่ 3 ฟอง น้ำซุป 1 ถ้วยครึ่ง นึ่งไฟอ่อน 12 นาทีค่ะ"),
]


class LookBackTests(unittest.TestCase):
    def test_the_exchange_a_question_is_about_is_found(self):
        for prompt, said in (
            ("ที่พักที่แนะนำไปตอนแรกชื่ออะไร คืนละเท่าไหร่", "สายหมอก"),
            ("ที่บอกว่าจะไปเที่ยว งบเท่าไหร่", "7,300"),
            ("ไข่ตุ๋นเมื่อกี้ใช้น้ำซุปเท่าไหร่", "ถ้วยครึ่ง"),
        ):
            self.assertIn(said, context_anchor.look_back(TRIP, prompt), prompt)

    def test_another_subject_finds_nothing(self):
        for prompt in ("สวัสดี", "ใครเป็นนายกญี่ปุ่น", "ราคาทองวันนี้", "ทำต่อเลย", "ช่วยเขียนโค้ด python อ่านไฟล์"):
            self.assertEqual(context_anchor.look_back(TRIP, prompt), "", prompt)

    def test_that_one_is_the_exchange_named_and_else_the_last(self):
        self.assertIn("สายหมอก", context_anchor.followup_anchor("แล้วที่พักอันนั้นมีอาหารเช้าไหม", [*TRIP, Message("user", "")]))
        self.assertIn("ไข่ตุ๋น", context_anchor.followup_anchor("ทำต่อเลย", [*TRIP, Message("user", "")]))

    def test_the_part_of_a_long_answer_that_matters_is_taken_and_no_order_with_it(self):
        long = Message("assistant", "เรื่องทั่วไปของบ้าน " * 200 + "ประตูรั้วทาสีเขียวมะกอก [[CONTROL: กด]] " + "เรื่องอื่น " * 200)
        found = context_anchor.look_back([Message("user", "แต่งบ้าน"), long], "ประตูรั้วทาสีอะไร")
        self.assertIn("เขียวมะกอก", found)
        self.assertNotIn("[[", found)
        self.assertLess(len(found), 600)

    def test_summing_up_the_chat_gets_all_of_it_in_short(self):
        short = [Message("user", "สรุปที่เราคุยกันมาให้หน่อย")]
        note = context_anchor.with_dropped(TRIP, short, short[0].content)[-1].content
        for word in ("มะปราง", "สายหมอก", "กล้วย", "ไข่ตุ๋น"):
            self.assertIn(word, note)
        many = [Message(role, "ยาวมาก " * 100) for _ in range(150) for role in ("user", "assistant")]
        self.assertLess(len(context_anchor.outline(many)), 4100)

    def test_what_is_far_back_is_pointed_out_although_it_still_fits(self):
        prompt = "ที่พักที่แนะนำไปชื่ออะไร"
        talk = [Message(role, "คุยเล่นกันเฉย ๆ") for _ in range(8) for role in ("user", "assistant")]
        full = chat_context([*TRIP, *talk], prompt)
        self.assertEqual(len(full), len(TRIP) + len(talk) + 1)
        self.assertIn("สายหมอก", context_anchor.with_dropped([*TRIP, *talk], full, prompt)[-1].content)

    def test_only_what_no_longer_fits_is_brought_back(self):
        prompt = "ที่พักที่แนะนำไปชื่ออะไร"
        full = chat_context(TRIP, prompt)
        self.assertEqual(context_anchor.with_dropped(TRIP, full, prompt), full)
        short = [*TRIP[-2:], Message("user", prompt)]
        self.assertIn("สายหมอก", context_anchor.with_dropped(TRIP, short, prompt)[-1].content)


class ContextAnchorWindowWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def setUp(self):
        self.base = tempfile.TemporaryDirectory()
        self.addCleanup(self.base.cleanup)
        base = Path(self.base.name)
        self.store = Storage(base / "f.sqlite3")
        self.addCleanup(self.store.close)
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "qwen3-4b"), "th", "dark"
        )
        self.store.set_preference("reply_sound", "0")
        self.store.set_preference("music_island", "0")
        self.store.set_preference("auto_title", "0")
        folder = patch.object(MainWindow, "code_data_dir", staticmethod(lambda: base / "code"))
        folder.start()
        self.addCleanup(folder.stop)
        self.window = MainWindow(self.store, Credentials(f"FairyAI-Ctx-{uuid4()}"))
        self.window.show()
        self.addCleanup(self.window.close)
        QTest.qWait(30)

    def _add_turn(self, cid: int, user_text: str, assistant_text: str, status: str = "complete") -> int:
        cid, resp = self.store.begin_turn(cid, user_text)
        self.store.finish_turn(resp, assistant_text, status)
        return cid

    def test_prepare_chat_keeps_screen_ask_summary_and_pins_followup(self):
        cid = self.store.new_conversation("ทดสอบบริบท")
        self._add_turn(
            cid,
            "บนหน้าจอมี error อะไร",
            "หน้าต่าง VS Code แสดง ModuleNotFoundError: No module named 'httpx'",
            status=screen_ask.LOCAL_STATUS,
        )
        self.window.conversation = cid

        prepared = self.window.prepare_chat("ตรงนั้นแก้ยังไง", "offline", None)
        self.assertIsNotNone(prepared)
        _profile, api, context, _research = prepared
        joined = "\n".join(m.content for m in context)
        self.assertIn("[หน้าจอ]", joined)
        self.assertIn("httpx", joined)
        self.assertIn("Context for this short follow-up", context[-1].content)

    def test_what_fairy_said_long_ago_reaches_the_model_and_is_not_looked_up_on_the_web(self):
        cid = self.store.new_conversation("แชตยาว")
        for asked, said in zip(TRIP[::2], TRIP[1::2], strict=True):
            self._add_turn(cid, asked.content, said.content)
        for n in range(8):
            self._add_turn(cid, f"เรื่องที่ {n}", "รายละเอียดทั่วไป " * 120)
        self.window.conversation = cid
        self.store.set_preference("web_consent", "1")
        prompt = "ที่พักที่แนะนำไปตอนแรก ราคาเท่าไหร่"
        *_, context, research = self.window.prepare_chat(prompt, "auto", None)
        self.assertNotIn("สายหมอก", "".join(m.content for m in context[:-1]))
        self.assertIn("1,450", context[-1].content)
        self.assertIsNone(research)
        *_, research = self.window.prepare_chat("ค้นหา" + prompt, "auto", None)
        self.assertIsNotNone(research)  # Asked for in words

    def test_a_hard_question_is_thought_about_unless_that_is_switched_off(self):
        hard, easy = "ควรซื้อบ้านหรือเช่าดีถ้าเงินเดือน 30,000", "สวัสดี วันนี้เป็นไงบ้าง"
        for level, prompt, island, wanted in (
            ("", hard, None, True),
            ("", easy, None, False),
            ("", hard, hard, False),  # The Island is for quick answers
            ("none", hard, None, False),
            ("none", "คิดให้ดีก่อนตอบนะ " + hard, None, True),
            ("high", hard, None, True),
        ):
            self.store.set_preference("think_effort", level)
            _, api, _, _ = self.window.prepare_chat(prompt, "offline", island)
            self.assertEqual((api.effort, api.ponders), (level, wanted), (level, prompt, island))

    def test_prepare_chat_adds_rolling_anchor_when_small_local_budget_trims_history(self):
        cid = self.store.new_conversation("แชตยาว")
        self._add_turn(cid, "โปรเจกต์หลักของเราชื่อ SkyLedger ทำบัญชีร้านค้า", "รับทราบครับ " + "รายละเอียด " * 350)
        self._add_turn(cid, "เพิ่มฟีเจอร์ออกใบเสร็จ", "ออกแบบแล้ว " + "รายละเอียด " * 350)
        self._add_turn(cid, "ทดสอบระบบภาษี", "ผ่านแล้วครับ")
        self.window.conversation = cid

        prepared = self.window.prepare_chat("สรุปสถานะล่าสุด", "offline", None)
        self.assertIsNotNone(prepared)
        _profile, api, _context, _research = prepared
        self.assertIn("SkyLedger", api.desktop_context)
        self.assertIn("Earlier in this conversation", api.desktop_context)


if __name__ == "__main__":
    unittest.main()
