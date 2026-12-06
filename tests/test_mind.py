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


class NatureAndWishes(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "mind.json"
        self.mind = Mind(self.file)

    def test_traits_start_in_the_middle_and_move_only_a_little(self):
        self.assertEqual(
            set(self.mind.traits), {"warmth", "playfulness", "curiosity", "directness"}
        )
        for _ in range(3000):
            self.mind.heard("เก่งมาก 555 ตรง ๆ อะไรนะ?", NOON)
        for value in self.mind.traits.values():
            self.assertLessEqual(value, 0.8)
            self.assertGreater(value, 0.5)
        self.mind.heard("เก่ง", NOON)
        self.assertLess(self.mind.traits["warmth"] - 0.8, 1e-9)

    def test_one_message_barely_changes_her_nature(self):
        self.mind.heard("ขอบคุณ ฮ่าๆ ตรง ๆ นะ?", NOON)
        for value in self.mind.traits.values():
            self.assertAlmostEqual(value, 0.5, delta=0.002)

    def test_a_warmer_nature_is_cheered_more_and_a_playful_one_jokes_more(self):
        cool = Mind(None)
        cool.traits["warmth"] = 0.2
        warm = Mind(None)
        warm.traits["warmth"] = 0.8
        cool.change(NOON, cheer=0.1)
        warm.change(NOON, cheer=0.1)
        self.assertLess(cool.cheer, warm.cheer)
        warm.traits["playfulness"], cool.traits["playfulness"] = 0.8, 0.2
        self.assertGreater(warm.playful_factor, cool.playful_factor)

    def test_the_wish_for_company_grows_with_absence_and_is_gone_after_a_message(self):
        self.assertEqual(self.mind.feel(NOON).social, 0.0)  # Nobody has talked to her yet
        self.mind.heard("สวัสดี", NOON)
        self.assertEqual(self.mind.feel(NOON).social, 0.0)
        five = self.mind.feel(NOON + timedelta(hours=5)).social
        self.assertAlmostEqual(five, 0.5, delta=0.01)
        self.assertEqual(self.mind.feel(NOON + timedelta(days=30)).social, 1.0)
        self.mind.heard("กลับมาแล้ว", NOON + timedelta(days=30))
        self.assertEqual(self.mind.feel(NOON + timedelta(days=30)).social, 0.0)

    def test_questions_make_her_curious_and_it_fades(self):
        self.mind.heard("ทำไมฟ้าสีฟ้า?", NOON)
        now = self.mind.feel(NOON).curious
        self.assertGreater(now, 0.0)
        self.assertLess(self.mind.feel(NOON + timedelta(hours=12)).curious, now / 3)

    def test_a_failed_job_raises_the_wish_to_help_and_a_success_lowers_it(self):
        self.mind.finished(False, NOON)
        self.assertGreater(self.mind.feel(NOON).helpful, 0.2)
        self.mind.finished(True, NOON)
        self.assertLess(self.mind.feel(NOON).helpful, 0.1)

    def test_she_speaks_up_only_when_a_wish_is_strong_quiet_and_not_too_soon(self):
        self.mind.heard("สวัสดี", NOON)
        later = NOON + timedelta(hours=8)
        self.assertEqual(self.mind.initiative(later, None), "social")
        self.assertIsNone(self.mind.initiative(later, later - timedelta(hours=1)))  # Spoke recently
        self.assertIsNone(self.mind.initiative(NOON + timedelta(minutes=5), None))  # User is here
        self.assertIsNone(self.mind.initiative(NOON + timedelta(hours=2), None))  # Wish too weak
        self.assertIsNone(Mind(None).initiative(later, None))  # Never talked: nothing to miss

    def test_the_mind_survives_a_restart_and_an_old_file_without_traits_loads(self):
        self.mind.heard("เก่งมาก ตรง ๆ", NOON)
        again = Mind(self.file)
        self.assertEqual(again.traits, self.mind.traits)
        self.assertEqual(again.heard_at, NOON)
        self.file.write_text(
            '{"cheer": 0.7, "focus": 0, "closeness": 0.3, "at": "", "reasons": []}',
            encoding="utf-8",
        )
        old = Mind(self.file)
        self.assertEqual(old.traits["warmth"], 0.5)
        self.assertEqual(old.closeness, 0.3)

    def test_reset_returns_the_nature_and_wishes_to_the_start(self):
        self.mind.heard("เก่งมาก ทำไม?", NOON)
        self.mind.reset()
        self.assertEqual(self.mind.traits["warmth"], 0.5)
        self.assertEqual(self.mind.feel(NOON).curious, 0.0)
        self.assertIsNone(self.mind.heard_at)


if __name__ == "__main__":
    unittest.main()
