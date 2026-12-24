"""Unit tests for fairy.briefing (local Daily Briefing)."""

import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from fairy import briefing
from fairy.schedule import Job
from fairy.storage import Storage


class BriefingTests(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.TemporaryDirectory()
        self.addCleanup(self.base.cleanup)
        self.store = Storage(Path(self.base.name) / "f.sqlite3")
        self.addCleanup(self.store.close)

    def test_detects_thai_and_english_briefing_requests(self):
        for yes in ("สรุปวันนี้", "ช่วยสรุปประจำวันหน่อย", "วันนี้มีอะไรบ้าง", "daily briefing", "today's briefing"):
            self.assertTrue(briefing.wants_briefing(yes), yes)
        for no in ("สรุปบทความนี้ให้หน่อย", "วันนี้อากาศเป็นไง", ""):
            self.assertFalse(briefing.wants_briefing(no), no)

    def test_builds_local_briefing_with_schedule_events_notes_and_diary(self):
        now = datetime(2026, 12, 16, 9, 0)  # Wednesday (weekday=2)
        self.store.add_job(Job("remind", "ประชุมทีม", 10, 30, weekday=2), now)
        self.store.add_job(Job("remind", "วันศุกร์เท่านั้น", 14, 0, weekday=4), now)
        self.store.set_project_note(r"D:\work\fairy-ai", "ทดสอบ MCP และ /compact")
        self.store.add_memory("เป้าหมายปีนี้คือปล่อย Fairy 1.0", "user", "goals", 4)
        self.store.add_activity("chat", "")
        fake_inner = SimpleNamespace(
            events=[
                {"said": "พรีเซนต์งานเย็นนี้", "due": "2026-12-16", "asked": False},
                {"said": "สอบวันพรุ่งนี้", "due": "2026-12-17", "asked": False},
                {"said": "อีกสองสัปดาห์", "due": "2026-12-30", "asked": False},
            ]
        )

        text_th = briefing.build(self.store, inner=fake_inner, now=now, language="th")
        self.assertIn("สรุปประจำวัน", text_th)
        self.assertIn("10:30", text_th)
        self.assertIn("ประชุมทีม", text_th)
        self.assertNotIn("วันศุกร์เท่านั้น", text_th)
        self.assertIn("พรีเซนต์งานเย็นนี้", text_th)
        self.assertIn("สอบวันพรุ่งนี้", text_th)
        self.assertNotIn("อีกสองสัปดาห์", text_th)
        self.assertIn("fairy-ai", text_th)
        self.assertIn("ทดสอบ MCP และ /compact", text_th)
        self.assertIn("คือปล่อย Fairy 1.0", text_th)  # "ปีนี้" is saved as the real year

        text_en = briefing.build(self.store, inner=fake_inner, now=now, language="en")
        self.assertIn("Daily Briefing", text_en)
        self.assertIn("Today:", text_en)


if __name__ == "__main__":
    unittest.main()
