"""Inline approve/deny confirmation bar inside FairyIsland."""

import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy.thai_text import plain
from tests import test_desktop as desktop


class IslandConfirmTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def ready_island(self):
        window = self.window()
        window.motion_enabled = False
        island = window.island
        island.show()
        island.expand(False)
        island.place(0.0)
        return island

    def test_idle_bar_is_hidden(self):
        island = self.ready_island()
        self.assertTrue(island.confirm_bar.isHidden())
        self.assertFalse(island.expanded)

    def test_approve_click_invokes_callback_once_and_hides_bar(self):
        island = self.ready_island()
        results = []
        island.ask_confirmation(
            "ลบไฟล์ temp.txt",
            approve_label="✓ อนุมัติ",
            deny_label="✕ ยกเลิก",
            risk_level="high",
            callback=results.append,
        )
        self.assertTrue(island.expanded)
        self.assertFalse(island.confirm_bar.isHidden())
        self.assertEqual(plain(island.confirm_label.text()), "ลบไฟล์ temp.txt")
        self.assertTrue(island.confirm_label.isVisibleTo(island))
        self.assertIn("ความเสี่ยงสูง", plain(island.kind.text()))
        self.assertEqual(island.approve_btn.property("tone"), "stop")  # Red, not the inviting blue
        self.assertEqual(island.approve_btn.text(), "✓ อนุมัติ")
        self.assertEqual(island.deny_btn.text(), "✕ ยกเลิก")

        # Auto-collapse must not close the island while confirmation is pending.
        island.collapse_if_outside()
        self.assertTrue(island.expanded)

        island.approve_btn.click()
        self.assertEqual(results, [True])
        self.assertTrue(island.confirm_bar.isHidden())

    def test_deny_click_invokes_callback_false_and_hides_bar(self):
        island = self.ready_island()
        results = []
        island.ask_confirmation("ลบ", risk_level="high")
        island.ask_confirmation("รันคำสั่ง PowerShell", risk_level="medium", callback=results.append)
        self.assertEqual(island.approve_btn.property("tone"), "accent")
        self.assertNotIn("ความเสี่ยงสูง", plain(island.kind.text()))
        self.assertTrue(island.expanded)
        self.assertFalse(island.confirm_bar.isHidden())

        island.deny_btn.click()
        self.assertEqual(results, [False])
        self.assertTrue(island.confirm_bar.isHidden())

    def test_escape_key_denies_and_collapses(self):
        island = self.ready_island()
        results = []
        island.ask_confirmation("เปิดหน้าต่างใหม่", risk_level="low", callback=results.append)
        self.assertTrue(island.expanded)
        self.assertFalse(island.confirm_bar.isHidden())

        QTest.keyClick(island, Qt.Key.Key_Escape)
        self.assertEqual(results, [False])
        self.assertTrue(island.confirm_bar.isHidden())
        self.assertFalse(island.expanded)

    def test_double_click_idempotency(self):
        island = self.ready_island()
        results = []
        island.ask_confirmation("ยืนยันการส่งข้อความ", callback=results.append)

        island.approve_btn.click()
        island.approve_btn.click()
        island.deny_btn.click()
        island.clear_confirmation()
        self.assertEqual(results, [True])
        self.assertTrue(island.confirm_bar.isHidden())

    def test_clear_confirmation_denies_pending_once(self):
        island = self.ready_island()
        results = []
        island.ask_confirmation("ติดตั้งแพ็กเกจ", callback=results.append)
        self.assertFalse(island.confirm_bar.isHidden())

        island.clear_confirmation()
        island.clear_confirmation()
        self.assertEqual(results, [False])
        self.assertTrue(island.confirm_bar.isHidden())

    def test_new_confirmation_denies_previous_unresolved_callback(self):
        island = self.ready_island()
        first = []
        second = []
        island.ask_confirmation("คำขอแรก", callback=first.append)
        island.ask_confirmation("คำขอสอง", callback=second.append)
        self.assertEqual(first, [False])
        self.assertEqual(second, [])
        self.assertEqual(plain(island.confirm_label.text()), "คำขอสอง")

        island.approve_btn.click()
        self.assertEqual(second, [True])
        self.assertTrue(island.confirm_bar.isHidden())


if __name__ == "__main__":
    unittest.main()
