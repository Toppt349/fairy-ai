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
