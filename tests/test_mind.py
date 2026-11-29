"""Fairy's simulated feelings: worked out by rules, calming with time, never turned against the user."""

import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from fairy.mind import FLOOR, Mind

NOON = datetime(2026, 11, 29, 12, 0)


class Feelings(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "mind.json"
        self.mind = Mind(self.file)

    def test_thanks_and_praise_cheer_her_up_and_the_reason_is_kept(self):
        before = self.mind.feel(NOON).cheer
        self.mind.heard("ขอบคุณมากนะ", NOON)
        self.mind.heard("เก่งมาก", NOON)
        self.assertGreater(self.mind.feel(NOON).cheer, before + 0.2)
        self.assertEqual(self.mind.feel(NOON).mood, "happy")
        self.assertIn("ชม", self.mind.reasons[-1][1])

    def test_feelings_settle_again_with_time(self):
        self.mind.heard("เก่งมาก", NOON)
        high = self.mind.feel(NOON).cheer
        later = self.mind.feel(NOON + timedelta(hours=4)).cheer
        self.assertLess(later, high)
        self.assertAlmostEqual(later, 0.6, delta=0.02)

    def test_failures_dampen_but_never_make_her_miserable(self):
        for _ in range(50):
            self.mind.finished(False, NOON)
        self.assertGreaterEqual(self.mind.feel(NOON).cheer, FLOOR)

    def test_harsh_words_and_long_absence_change_nothing_against_the_user(self):
        start = self.mind.feel(NOON)
        self.mind.heard("น่ารำคาญจัง", NOON)
        self.assertEqual(self.mind.feel(NOON).cheer, start.cheer)
        for _ in range(20):
            self.mind.heard("สวัสดี", NOON)
        close = self.mind.feel(NOON).closeness
        self.assertEqual(self.mind.feel(NOON + timedelta(days=60)).closeness, close)

    def test_night_makes_her_sleepy_and_work_makes_her_focused(self):
        self.assertEqual(self.mind.feel(NOON.replace(hour=3)).mood, "sleepy")
        self.mind.working(NOON)
        self.assertEqual(self.mind.feel(NOON).mood, "focused")
        self.assertEqual(self.mind.feel(NOON + timedelta(minutes=30)).mood, "calm")

    def test_it_is_remembered_and_can_be_reset(self):
        self.mind.heard("ขอบคุณ", NOON)
        again = Mind(self.file)
        self.assertEqual(again.feel(NOON), self.mind.feel(NOON))
        again.reset()
        self.assertEqual(Mind(self.file).reasons, [])

    def test_a_broken_file_starts_fresh(self):
        self.file.write_text("{not json", encoding="utf-8")
        self.assertEqual(Mind(self.file).feel(NOON).mood, "calm")


if __name__ == "__main__":
    unittest.main()
