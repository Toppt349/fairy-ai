"""Regression tests for UX polish: Quick Tools (+) button, Settings live search, distinct sidebar icons."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import icons, nav_order
from fairy.core import Profile, Provider
from fairy.credentials import Credentials
from fairy.settings import Settings
from fairy.storage import Storage
from fairy.window import MainWindow


class UxPolishTests(unittest.TestCase):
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
        self.window = MainWindow(self.store, Credentials(f"FairyAI-UX-{uuid4()}"))
        self.window.show()
        self.addCleanup(self.window.close)
        QTest.qWait(30)

    def test_sidebar_routes_have_distinct_icons_for_formerly_duplicate_pages(self):
        self.assertEqual(len({nav_order.ICONS[k] for k in ("teach", "minecraft", "activity", "bench", "toolcheck")}), 5)
        for glyph in nav_order.ICONS.values():
            pm = icons.icon(glyph, self.window.colors.muted, 18, 1.0).pixmap(18, 18)
            self.assertFalse(pm.isNull(), glyph)

    def test_composer_quick_tools_button_and_prefill(self):
        self.assertTrue(self.window.tools_btn.isVisible())
        self.assertTrue(bool(self.window.tools_btn.accessibleName()))
        self.window.prefill_prompt("วาดรูป ")
        self.assertEqual(self.window.input.toPlainText(), "วาดรูป ")
        self.assertIsNone(self.window.worker)  # Prefill never auto-sends

    def test_settings_live_search_filters_and_restores_sections(self):
        dialog = Settings(self.window, self.store, self.window.credentials, Provider.LM_STUDIO, self.window.t)
        dialog.show()
        self.addCleanup(dialog.close)
        QTest.qWait(30)

        dialog.search_input.setText("วาดรูป")
        QTest.qWait(20)
        self.assertTrue(dialog.index_buttons["tools"].isVisibleTo(dialog))
        self.assertFalse(dialog.index_buttons["general"].isVisibleTo(dialog))
        self.assertEqual(dialog.current, "tools")
        self.assertTrue(dialog.cards["imagegen"].isVisibleTo(dialog))
        self.assertFalse(dialog.cards["decks"].isVisibleTo(dialog))
        self.assertFalse(dialog.search_empty.isVisibleTo(dialog))

        # Words that carry invisible break marks are found, also in a card that was folded.
        dialog.search_input.setText("ฉลองวันพิเศษ")
        self.assertEqual(dialog.current, "look")
        self.assertTrue(dialog.holidays_on.isVisibleTo(dialog))
        # The name of a section shows all of it.
        dialog.search_input.setText(self.window.t("settings_devices"))
        self.assertTrue(dialog.cards["home"].isVisibleTo(dialog))

        dialog.search_input.setText("zzzz_nonexistent_setting_xyz")
        QTest.qWait(20)
        self.assertTrue(dialog.search_empty.isVisibleTo(dialog))
        self.assertFalse(any(b.isVisibleTo(dialog) for b in dialog.index_buttons.values()))

        dialog.search_input.clear()
        QTest.qWait(20)
        self.assertFalse(dialog.search_empty.isVisibleTo(dialog))
        self.assertTrue(all(b.isVisibleTo(dialog) for b in dialog.index_buttons.values()))


if __name__ == "__main__":
    unittest.main()
