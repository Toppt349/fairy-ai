"""Regression tests for Fairy Live Canvas, Drop-to-Island Magic, and Ctrl+K Command Palette wiring."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from PySide6.QtGui import QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from fairy import canvas, drop_magic, strings, window_tools
from fairy.attachments import Attachment
from fairy.core import Profile, Provider
from fairy.credentials import Credentials
from fairy.palette import CommandPalette
from fairy.storage import Storage
from fairy.window import MainWindow


class WowWiringTests(unittest.TestCase):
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
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        self.store.set_preference("reply_sound", "0")
        self.store.set_preference("music_island", "0")
        self.store.set_preference("auto_title", "0")
        folder = patch.object(MainWindow, "code_data_dir", staticmethod(lambda: base / "code"))
        folder.start()
        self.addCleanup(folder.stop)
        self.window = MainWindow(self.store, Credentials(f"FairyAI-WOW-{uuid4()}"))
        self.window.show()
        self.addCleanup(self.window.close)
        QTest.qWait(30)

    def test_strings_have_thai_and_english_entries(self):
        required = (
            "palette_open",
            "palette_hint",
            "canvas_open",
            "canvas_none",
            "tool_palette",
            "tool_canvas",
        )
        for key in required:
            self.assertIn(key, strings.STRINGS)
            th, en = strings.STRINGS[key]
            self.assertTrue(th.strip(), key)
            self.assertTrue(en.strip(), key)

    def test_ctrl_k_and_palette_item_building(self):
        self.assertEqual(self.window.palette_shortcut.key(), QKeySequence("Ctrl+K"))
        for i in range(18):
            self.store.new_conversation(f"Recent Chat {i}")

        items = window_tools.build_palette_items(self.window)
        # All sidebar routes present
        route_subtitles = {item.subtitle for item in items}
        for route in self.window.nav:
            self.assertIn(route, route_subtitles)

        # Quick tools present
        titles = {item.title for item in items}
        self.assertIn(self.window.t("settings_short"), titles)
        self.assertIn(self.window.t("tool_briefing"), titles)
        self.assertIn(self.window.t("tool_mcp"), titles)
        self.assertIn(self.window.t("tool_canvas"), titles)
        self.assertIn(self.window.t("attach"), titles)
        self.assertIn(self.window.t("tool_screen"), titles)

        # Recent conversations capped at 15
        recent_items = [item for item in items if item.category in ("แชตล่าสุด", "Recent Chats")]
        self.assertEqual(len(recent_items), 15)

        # Executing a recent conversation item switches to it
        recent_items[0].handler()
        self.assertIsNotNone(self.window.conversation)

        # open_palette opens CommandPalette with built items
        with patch.object(CommandPalette, "exec", return_value=0) as mock_exec:
            dialog = self.window.open_palette()
            mock_exec.assert_called_once()
            self.assertIsInstance(dialog, CommandPalette)
            self.assertEqual(len(dialog._all_items), len(items))
            dialog.close()

    def test_drop_magic_bar_shows_tailored_chips_and_hides_when_cleared(self):
        self.assertFalse(self.window.drop_magic_bar.isVisibleTo(self.window))

        # Attach a Python file -> code suggestions
        py_path = Path(self.base.name) / "app.py"
        py_path.write_text("print('hi')\n", encoding="utf-8")
        self.window.attachments = [
            Attachment(name="app.py", text="print('hi')\n", secret=False, path=str(py_path))
        ]
        self.window.refresh_attachments()
        QTest.qWait(20)

        self.assertTrue(self.window.drop_magic_bar.isVisibleTo(self.window))
        chips = self.window.drop_magic_bar.findChildren(QPushButton)
        expected_code = drop_magic.suggest_actions([py_path], self.window.t.language)
        self.assertEqual([c.text() for c in chips], [a.label for a in expected_code])

        # Clicking a chip prefills the prompt and NEVER auto-sends
        chips[0].click()
        self.assertEqual(self.window.input.toPlainText(), expected_code[0].prompt)
        self.assertIsNone(self.window.worker)

        # Attach a PDF file -> document suggestions
        pdf_path = Path(self.base.name) / "report.pdf"
        self.window.attachments = [
            Attachment(name="report.pdf", text="", secret=False, path=str(pdf_path), kind="pdf")
        ]
        self.window.refresh_attachments()
        QTest.qWait(20)

        self.assertTrue(self.window.drop_magic_bar.isVisibleTo(self.window))
        chips = [c for c in self.window.drop_magic_bar.findChildren(QPushButton) if c.isVisible()]
        expected_doc = drop_magic.suggest_actions([pdf_path], self.window.t.language)
        self.assertEqual([c.text() for c in chips], [a.label for a in expected_doc])

        # Clear attachments -> drop_magic_bar hides
        self.window.attachments = []
        self.window.refresh_attachments()
        QTest.qWait(20)
        self.assertFalse(self.window.drop_magic_bar.isVisibleTo(self.window))

    def test_open_last_canvas_extracts_html_artifact_or_shows_notice(self):
        # Empty / no conversation -> shows canvas_none notice
        self.window.conversation = None
        result = self.window.open_canvas()
        self.assertIsNone(result)
        self.assertEqual(self.window.status.text(), self.window.t("canvas_none"))

        # Latest assistant message with an HTML code block -> opens CanvasDialog
        conv_id, msg_id = self.store.begin_turn(None, "Make a card")
        html_reply = (
            "Here is your preview:\n"
            "```html\n"
            "<!DOCTYPE html><html><head><title>Demo Card</title></head>"
            "<body><h1>Hello Fairy Canvas</h1></body></html>\n"
            "```\n"
        )
        self.store.finish_turn(msg_id, html_reply, "complete")
        self.window.conversation = conv_id

        with patch.object(canvas.CanvasDialog, "exec", return_value=0) as mock_exec:
            dialog = self.window.open_canvas()
            mock_exec.assert_called_once()
            self.assertIsInstance(dialog, canvas.CanvasDialog)
            self.assertEqual(dialog.artifact.kind, "html")
            self.assertEqual(dialog.artifact.title, "Demo Card")
            dialog.shutdown()
            dialog.close()


if __name__ == "__main__":
    unittest.main()
