"""Regression tests for fairy.features (live self-awareness of Fairy's capabilities)."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import brevity, features, research, window_tools
from fairy.core import Profile, Provider
from fairy.credentials import Credentials
from fairy.desktop_control import model_capabilities
from fairy.storage import Storage
from fairy.window import MainWindow


class FeaturesDetectionTests(unittest.TestCase):
    def test_recognises_thai_and_english_questions_about_fairy_features(self):
        yes_cases = (
            "มีฟีเจอร์อะไรบ้าง",
            "เธอมีฟีเจอร์อะไรบ้าง",
            "Fairy มีฟีเจอร์ใหม่ล่าสุดอะไรบ้างคะ",
            "ทำอะไรได้บ้าง",
            "คุณทำอะไรได้บ้างครับ",
            "ความสามารถของเธอคืออะไร",
            "AI ตัวนี้มีฟีเจอร์อะไรบ้าง",
            "what features do you have?",
            "What can you do?",
            "list all your features",
        )
        for text in yes_cases:
            self.assertTrue(features.asks_about_features(text), text)

    def test_ignores_questions_about_other_products_or_general_chat(self):
        no_cases = (
            "iPhone 17 มีฟีเจอร์อะไรบ้าง",
            "Windows 11 มีฟีเจอร์ใหม่อะไรบ้าง",
            "Python ทำอะไรได้บ้าง",
            "ช่วยเขียนโค้ดฟีเจอร์ล็อกอิน",
            "สวัสดีครับ",
            "",
        )
        for text in no_cases:
            self.assertFalse(features.asks_about_features(text), text)

    def test_brevity_and_web_research_never_truncate_or_search_feature_questions(self):
        self.assertEqual(brevity.limit_for("มีฟีเจอร์อะไรบ้าง", "short"), 0)
        self.assertEqual(brevity.limit_for("what can you do?", "short"), 0)
        self.assertEqual(research.decide("มีฟีเจอร์ใหม่ล่าสุดอะไรบ้าง", "auto"), "skip")
        self.assertEqual(research.decide("ความสามารถของเธอคืออะไร", "auto"), "skip")
        self.assertEqual(research.decide("what features do you have?", "auto"), "skip")

    def test_model_capabilities_mentions_newer_assistants(self):
        text = model_capabilities(control=True, launch=True, marker=True)
        for needle in ("Live Canvas", "Daily Briefing", "Command Palette", "MCP"):
            self.assertIn(needle, text)


class FeaturesGuideAndWindowTests(unittest.TestCase):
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
        self.store.set_preference("reply_sound", "0")
        self.store.set_preference("music_island", "0")
        self.store.set_preference("auto_title", "0")

    def test_guide_reflects_live_settings_in_thai_and_english(self):
        self.store.set_preference("desktop_control", "1")
        self.store.set_preference("browser_on", "1")
        self.store.set_preference("imagegen_backend", "comfyui")
        th = features.guide_markdown(self.store, "th")
        self.assertIn("ฟีเจอร์ทั้งหมดของ Fairy AI", th)
        self.assertIn("ควบคุมหน้าจอทีละขั้น** (`เปิดอยู่`)", th)
        self.assertIn("เบราว์เซอร์ในตัวของ Fairy** (`เปิดอยู่`)", th)
        self.assertIn("วาดรูปด้วย AI** (`เปิดอยู่`)", th)
        self.assertIn("Fairy Live Canvas", th)
        self.assertIn("Ctrl+K", th)

        en = features.guide_markdown(self.store, "en")
        self.assertIn("What Fairy AI can do", en)
        self.assertIn("Step-by-step screen control** (`ON`)", en)
        self.assertIn("MCP Servers", en)

        self.assertEqual(features.context_note("สวัสดี", self.store, "th"), "")
        note = features.context_note("เธอมีฟีเจอร์อะไรบ้าง", self.store, "th")
        self.assertIn("Fairy Live Canvas", note)

    def test_unconfigured_window_answers_feature_question_locally(self):
        base = Path(self.base.name)
        folder = patch.object(MainWindow, "code_data_dir", staticmethod(lambda: base / "code"))
        folder.start()
        self.addCleanup(folder.stop)
        window = MainWindow(self.store, Credentials(f"FairyAI-Feat-{uuid4()}"))
        window.show()
        self.addCleanup(window.close)
        QTest.qWait(30)

        # No model configured: asking about features answers locally instead of opening Settings
        with patch.object(window, "open_settings") as opened:
            window.send(quick_prompt="มีฟีเจอร์อะไรบ้าง")
            for _ in range(100):  # Up to 3 s: how long the worker takes depends on the PC
                QTest.qWait(30)
                if window.worker is None:
                    break
            opened.assert_not_called()
        msgs = self.store.messages(window.conversation)
        self.assertTrue(any("ฟีเจอร์ทั้งหมดของ Fairy AI" in m.content for m in msgs))

        # Also exposed in Command Palette
        items = window_tools.build_palette_items(window)
        self.assertTrue(any(item.title == window.t("tool_features") for item in items))


if __name__ == "__main__":
    unittest.main()
