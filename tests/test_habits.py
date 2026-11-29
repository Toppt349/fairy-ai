"""Habits: which apps are asked for at which hour, kept as counts, offered only after a clear pattern."""

import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from fairy.habits import Habits

DAY = datetime(2026, 11, 20, 9, 10)


class Offering(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "habits.json"
        self.habits = Habits(self.file)

    def use(self, app, days, hour=9):
        for day in days:
            self.habits.note(app, (DAY + timedelta(days=day)).replace(hour=hour))

    def test_three_different_days_at_the_same_hour_make_an_offer(self):
        self.use("Google Chrome", (0, 1))
        self.assertIsNone(self.habits.offer(DAY + timedelta(days=3)))
        self.use("Google Chrome", (2,))
        self.assertEqual(self.habits.offer(DAY + timedelta(days=3)), "Google Chrome")

    def test_many_times_in_one_day_are_not_a_habit(self):
        for _ in range(10):
            self.use("Notepad", (0,))
        self.assertIsNone(self.habits.offer(DAY + timedelta(days=1)))

    def test_not_at_another_hour_and_not_when_already_opened_today(self):
        self.use("Google Chrome", (0, 1, 2))
        self.assertIsNone(self.habits.offer((DAY + timedelta(days=3)).replace(hour=15)))
        self.use("Google Chrome", (3,))
        self.assertIsNone(self.habits.offer(DAY + timedelta(days=3)))

    def test_offered_once_a_day_and_dropped_after_two_refusals(self):
        self.use("Google Chrome", (0, 1, 2))
        self.assertEqual(self.habits.offer(DAY + timedelta(days=3)), "Google Chrome")
        self.assertIsNone(self.habits.offer(DAY + timedelta(days=3)))
        self.habits.refuse("Google Chrome")
        self.assertEqual(self.habits.offer(DAY + timedelta(days=4)), "Google Chrome")
        self.habits.refuse("Google Chrome")
        self.assertIsNone(self.habits.offer(DAY + timedelta(days=5)))

    def test_old_days_are_forgotten(self):
        self.use("Google Chrome", (0, 1, 2))
        self.assertIsNone(self.habits.offer(DAY + timedelta(days=40)))

    def test_only_app_names_hours_and_dates_are_kept_and_all_can_be_deleted(self):
        self.use("Google Chrome", (0,))
        self.use("Notepad", (1,), hour=20)
        saved = json.loads(self.file.read_text(encoding="utf-8"))
        self.assertEqual(saved["apps"]["Google Chrome"], {"9": ["2026-11-20"]})
        self.assertEqual([row[0] for row in self.habits.rows()], ["Google Chrome", "Notepad"])
        self.habits.forget("Notepad")
        self.assertEqual([row[0] for row in Habits(self.file).rows()], ["Google Chrome"])
        self.habits.clear()
        self.assertEqual(Habits(self.file).rows(), [])

    def test_a_broken_file_starts_fresh(self):
        self.file.write_text("[1,2", encoding="utf-8")
        self.assertEqual(Habits(self.file).rows(), [])


if __name__ == "__main__":
    unittest.main()
