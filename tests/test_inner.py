"""What goes on between chats: following up, her own tastes, and learning from a complaint."""

import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

from fairy.inner import Inner, event_in
from fairy.mind_ui import MindDialog
from tests import test_desktop as desktop
from tests import test_phone_app as app

MONDAY = date(2026, 12, 14)
NOON = datetime(2026, 12, 14, 12)


class Rules(unittest.TestCase):
    def inner(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return Inner(Path(folder.name) / "inner.json")

    def test_only_something_coming_is_kept(self):
        for text, days in (("พรุ่งนี้ฉันมีสอบ", 1), ("สัปดาห์หน้ามีสัมภาษณ์งาน", 7), ("วันศุกร์มีนัดหมอ", 4),
                           ("I have an exam tomorrow", 1), ("เย็นนี้ต้องพรีเซนต์", 0)):
            with self.subTest(text):
                self.assertEqual(event_in(text, MONDAY), MONDAY + timedelta(days=days))
        for text in ("พรุ่งนี้สอบกี่โมง?", "เตือนฉันพรุ่งนี้เรื่องสอบ", "พรุ่งนี้ช่วยตรวจสอบโค้ดให้ที",
                     "ฉันถนัดพรุ่งนี้", "มีสอบ", "พรุ่งนี้สอบ password คือ 1234"):
            with self.subTest(text):
                self.assertIsNone(event_in(text, MONDAY))

    def test_she_asks_once_from_the_day_and_keeps_it_across_restarts(self):
        inner = self.inner()
        inner.heard("พรุ่งนี้ฉันมีสอบ", NOON)
        self.assertEqual(inner.note("สวัสดี", NOON), "")
        later = NOON + timedelta(days=2)
        self.assertIn("พรุ่งนี้ฉันมีสอบ", inner.note("สวัสดี", later))
        self.assertEqual(inner.note("สวัสดี", later, events=False), "")  # Not for this model
        inner.note("สวัสดี", later)
        inner.heard("สวัสดี", later)  # Sent: the question was put
        self.assertEqual(inner.note("อีกที", later), "")
        again = Inner(inner.file)
        self.assertEqual((again.tastes(), again.events), (inner.tastes(), inner.events))

    def test_a_complaint_changes_later_days_and_wears_off(self):
        inner = self.inner()
        inner.heard("ตอบยาวไปนะ", NOON)
        self.assertEqual(inner.lessons(MONDAY), [])  # Today's talk already has it
        self.assertIn("กระชับ", inner.note("สวัสดี", NOON + timedelta(days=1)))
        self.assertEqual(inner.lessons(MONDAY + timedelta(days=8)), [])

    def test_tastes_are_told_only_when_she_is_asked(self):
        inner = self.inner()
        note = inner.note("เธอชอบสีอะไร", NOON)
        self.assertIn(inner.tastes()[0][1], note)
        self.assertIn("จำลอง", note)
        self.assertEqual(inner.note("ฉันชอบสีอะไร", NOON), "")


class InTheApp(app.Base):
    def send(self, window, words):
        window.send(quick_prompt=words)
        desktop.until(lambda: window.worker is None)
        return self.asked[-1][1]

    def test_the_model_is_told_and_the_window_shows_and_forgets(self):
        window = self.ready()
        self.send(window, "พรุ่งนี้ฉันมีสอบ")
        window.inner.events[0]["due"] = date.today().isoformat()
        self.assertIn("พรุ่งนี้ฉันมีสอบ", self.send(window, "ช่วยแนะนำหน่อย"))
        self.assertTrue(window.inner.events[0]["asked"])
        dialog = MindDialog(window)
        self.addCleanup(dialog.close)
        dialog.event_deletes[0].click()
        self.assertEqual(window.inner.events, [])

    def test_switched_off_nothing_is_kept_or_said(self):
        window = self.ready()
        self.store.set_preference("inner_on", "0")
        self.assertNotIn("จำลอง", self.send(window, "เธอชอบอะไร"))
        self.send(window, "พรุ่งนี้ฉันมีสอบ")
        self.assertEqual(window.inner.events, [])


if __name__ == "__main__":
    unittest.main()
