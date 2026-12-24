"""Unit and Qt offscreen tests for Command Palette (fairy/palette.py)."""

from __future__ import annotations

import unittest
from dataclasses import FrozenInstanceError

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from fairy.palette import CommandPalette, PaletteItem, filter_items


def _noop() -> None:
    pass


class PaletteFilterTests(unittest.TestCase):
    def setUp(self):
        self.items = [
            PaletteItem(
                category="หน้า",
                title="ตั้งค่า",
                subtitle="ปรับแต่งโมเดลและธีม",
                glyph="settings",
                handler=_noop,
                keywords="settings config preferences",
            ),
            PaletteItem(
                category="คำสั่ง",
                title="แชตใหม่",
                subtitle="เริ่มบทสนทนาใหม่",
                glyph="plus",
                handler=_noop,
                keywords="new chat conversation",
            ),
            PaletteItem(
                category="คำสั่ง",
                title="เปิดแชตล่าสุด",
                subtitle="กลับไปยังแชตเดิม",
                glyph="chat",
                handler=_noop,
                keywords="recent history",
            ),
            PaletteItem(
                category="เครื่องมือ",
                title="Daily Briefing",
                subtitle="สรุปประจำวันจากข้อมูลในเครื่อง",
                glyph="spark",
                handler=_noop,
                keywords="briefing summary morning",
            ),
        ]

    def test_palette_item_is_frozen_with_default_keywords(self):
        item = PaletteItem("cat", "title", "sub", "spark", _noop)
        self.assertEqual(item.keywords, "")
        with self.assertRaises(FrozenInstanceError):
            item.title = "other"  # type: ignore[misc]

    def test_empty_query_returns_all_in_order(self):
        self.assertEqual(filter_items(self.items, ""), self.items)
        self.assertEqual(filter_items(self.items, "   "), self.items)

    def test_prefix_matches_rank_before_midstring_matches(self):
        # "แชต" is a prefix of "แชตใหม่" and a mid-string match in "เปิดแชตล่าสุด"
        result = filter_items(self.items, "แชต")
        self.assertEqual([i.title for i in result], ["แชตใหม่", "เปิดแชตล่าสุด"])

    def test_case_insensitive_and_keyword_matching(self):
        result = filter_items(self.items, "DAILY")
        self.assertEqual([i.title for i in result], ["Daily Briefing"])

        result_kw = filter_items(self.items, "PREFERENCES")
        self.assertEqual([i.title for i in result_kw], ["ตั้งค่า"])

    def test_multi_token_matching_across_fields(self):
        result = filter_items(self.items, "คำสั่ง recent")
        self.assertEqual([i.title for i in result], ["เปิดแชตล่าสุด"])

    def test_no_match_returns_empty(self):
        self.assertEqual(filter_items(self.items, "zzz_no_such_item"), [])


class CommandPaletteUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def test_dialog_layout_placeholders_and_unknown_glyph_fallback(self):
        items = [
            PaletteItem("คำสั่ง", "แชตใหม่", "เริ่มใหม่", "plus", _noop),
            PaletteItem("คำสั่ง", "ทดสอบไอคอน", "สำรอง", "nonexistent_glyph", _noop),
        ]
        dlg_th = CommandPalette(None, items, language="th")
        self.addCleanup(dlg_th.close)
        self.assertTrue(dlg_th.isModal())
        self.assertGreaterEqual(dlg_th.minimumWidth(), 520)
        self.assertGreaterEqual(dlg_th.minimumHeight(), 420)
        self.assertEqual(
            dlg_th.search_input.placeholderText(), "ค้นหาคำสั่ง หน้า หรือแชต…"
        )
        self.assertEqual(dlg_th.results_list.count(), 2)
        self.assertFalse(dlg_th.results_list.item(1).icon().isNull())

        dlg_en = CommandPalette(None, items, language="en")
        self.addCleanup(dlg_en.close)
        self.assertEqual(
            dlg_en.search_input.placeholderText(), "Search commands, pages, or chats…"
        )

    def test_filtering_and_empty_state(self):
        items = [
            PaletteItem("Page", "Settings", "Preferences", "settings", _noop),
            PaletteItem("Tool", "Daily Briefing", "Summary", "spark", _noop),
        ]
        dlg = CommandPalette(None, items, language="en")
        dlg.show()
        self.addCleanup(dlg.close)
        QTest.qWait(20)

        dlg.search_input.setText("brief")
        QTest.qWait(20)
        self.assertEqual(dlg.results_list.count(), 1)
        self.assertTrue(dlg.results_list.isVisibleTo(dlg))
        self.assertFalse(dlg.empty_label.isVisibleTo(dlg))

        dlg.search_input.setText("zzz_missing")
        QTest.qWait(20)
        self.assertEqual(dlg.results_list.count(), 0)
        self.assertFalse(dlg.results_list.isVisibleTo(dlg))
        self.assertTrue(dlg.empty_label.isVisibleTo(dlg))

        dlg.search_input.clear()
        QTest.qWait(20)
        self.assertEqual(dlg.results_list.count(), 2)
        self.assertTrue(dlg.results_list.isVisibleTo(dlg))
        self.assertFalse(dlg.empty_label.isVisibleTo(dlg))

    def test_down_and_enter_executes_selected_item_and_accepts(self):
        called: list[str] = []
        items = [
            PaletteItem("Tool", "First", "One", "plus", lambda: called.append("first")),
            PaletteItem("Tool", "Second", "Two", "spark", lambda: called.append("second")),
            PaletteItem("Tool", "Third", "Three", "search", lambda: called.append("third")),
        ]
        dlg = CommandPalette(None, items, language="en")
        dlg.show()
        self.addCleanup(dlg.close)
        QTest.qWait(20)

        self.assertEqual(dlg.results_list.currentRow(), 0)
        QTest.keyClick(dlg.search_input, Qt.Key.Key_Down)
        QTest.qWait(10)
        self.assertEqual(dlg.results_list.currentRow(), 1)
        self.assertTrue(dlg.search_input.hasFocus())

        QTest.keyClick(dlg.search_input, Qt.Key.Key_Return)
        QTest.qWait(20)
        self.assertEqual(called, ["second"])
        self.assertEqual(dlg.result(), QDialog.DialogCode.Accepted)

    def test_escape_closes_dialog_without_executing(self):
        called: list[str] = []
        items = [
            PaletteItem("Tool", "First", "One", "plus", lambda: called.append("first")),
        ]
        dlg = CommandPalette(None, items, language="en")
        dlg.show()
        self.addCleanup(dlg.close)
        QTest.qWait(20)

        QTest.keyClick(dlg.search_input, Qt.Key.Key_Escape)
        QTest.qWait(20)
        self.assertEqual(called, [])
        self.assertEqual(dlg.result(), QDialog.DialogCode.Rejected)

    def test_click_triggers_item_once(self):
        called: list[str] = []
        items = [
            PaletteItem("Tool", "First", "One", "plus", lambda: called.append("first")),
            PaletteItem("Tool", "Second", "Two", "spark", lambda: called.append("second")),
        ]
        dlg = CommandPalette(None, items, language="en")
        dlg.show()
        self.addCleanup(dlg.close)
        QTest.qWait(20)

        row_item = dlg.results_list.item(1)
        dlg.results_list.itemClicked.emit(row_item)
        dlg.results_list.itemActivated.emit(row_item)
        self.assertEqual(called, ["second"])
        self.assertEqual(dlg.result(), QDialog.DialogCode.Accepted)


if __name__ == "__main__":
    unittest.main()
