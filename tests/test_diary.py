"""What Fairy did today (kept on this PC), the diary written from it, and the stickers she earns."""

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from fairy import diary
from fairy.storage import Storage


def at(day: str, hour: int = 12) -> int:
    return int(datetime.fromisoformat(f"{day}T{hour:02d}:00:00").timestamp())


class DiaryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Storage(Path(folder.name) / "fairy.sqlite3")
        self.addCleanup(self.store.db.close)

    def test_activity_is_kept_newest_first_and_old_ones_go(self):
        self.store.add_activity("chat", "", now=at("2026-01-01"))
        self.store.add_activity("music", "A - B", now=at("2026-12-10"))
        rows = self.store.activities(since=0, limit=10)
        self.assertEqual([r[1] for r in rows], ["music"])  # January is more than 60 days older than the newest note
        self.assertEqual(rows[0][2], "A - B")

    def test_the_diary_counts_real_things_and_is_stable_for_a_finished_day(self):
        day = "2026-12-10"
        for kind, detail in (("chat", ""), ("chat", ""), ("search", ""), ("music", "Song One - X"), ("error", "")):
            self.store.add_activity(kind, detail, now=at(day))
        text = diary.entry(self.store, day, today="2026-12-11", language="en")
        self.assertIn("2 chats", text)
        self.assertIn("1 web search", text)
        self.assertIn("Song One - X", text)
        self.assertIn("1 error", text)
        self.assertEqual(diary.entry(self.store, day, today="2026-12-11", language="en"), text)
        self.store.add_activity("chat", "", now=at(day, 13))
        self.assertEqual(diary.entry(self.store, day, today="2026-12-11", language="en"), text)  # Written once

    def test_today_is_not_saved_until_it_is_over(self):
        today = "2026-12-11"
        self.store.add_activity("chat", "", now=at(today))
        first = diary.entry(self.store, today, today=today, language="th")
        self.store.add_activity("chat", "", now=at(today, 13))
        second = diary.entry(self.store, today, today=today, language="th")
        self.assertNotEqual(first, second)
        self.assertIsNone(self.store.diary_entry(today))

    def test_an_empty_day_says_so(self):
        self.assertIn("quiet", diary.entry(self.store, "2026-12-09", today="2026-12-11", language="en"))

    def test_thai_diary_is_thai(self):
        self.store.add_activity("chat", "", now=at("2026-12-10"))
        text = diary.entry(self.store, "2026-12-10", today="2026-12-11", language="th")
        self.assertRegex(text, r"[ก-๙]")

    def test_stickers_are_earned_once_from_real_counts(self):
        self.assertEqual(diary.earn(self.store), [])
        self.store.add_activity("chat", "", now=at("2026-12-10"))
        self.assertEqual(diary.earn(self.store), ["first_chat"])
        self.assertEqual(diary.earn(self.store), [])  # Not twice
        for _ in range(3):
            self.store.add_activity("search", "", now=at("2026-12-10"))
        self.assertIn("first_search", diary.earn(self.store))
        self.assertEqual({row[0] for row in self.store.stickers()}, {"first_chat", "first_search"})

    def test_a_late_night_earns_the_night_owl(self):
        self.store.add_activity("chat", "", now=at("2026-12-10", 2))
        self.assertIn("night_owl", diary.earn(self.store))

    def test_every_sticker_has_a_title_in_both_languages(self):
        for key, (color, th, en, hint_th, hint_en) in diary.STICKERS.items():
            self.assertTrue(color.startswith("#") and th and en and hint_th and hint_en, key)

    def test_clearing_forgets_activity_diary_and_stickers(self):
        self.store.add_activity("chat", "")
        diary.earn(self.store)
        self.store.clear_workroom()
        self.assertEqual(self.store.activities(since=0, limit=5), [])
        self.assertEqual(self.store.stickers(), [])


if __name__ == "__main__":
    unittest.main()
