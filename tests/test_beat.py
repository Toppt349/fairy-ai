"""Finding the beat of the music from how loud the player is, 30 times a second."""

import math
import unittest
from random import Random

from fairy.beat import BeatListener, BeatTracker

RATE = 33.0


def play(tracker, level_at, seconds, start=0.0):
    hits, t = [], start
    while t < start + seconds:
        if tracker.feed(level_at(t), t):
            hits.append(t)
        t += 1 / RATE
    return hits


def drum(period):
    return lambda t: 0.25 + 0.65 * math.exp(-((t % period) * 14))


class BeatTests(unittest.TestCase):
    def test_finds_the_tempo_of_a_steady_beat(self):
        for period in (0.5, 0.667, 0.4):
            tracker = BeatTracker()
            play(tracker, drum(period), 12)
            self.assertIsNotNone(tracker.period)
            self.assertAlmostEqual(tracker.period, period, delta=0.06)

    def test_each_hit_counts_once(self):
        tracker = BeatTracker()
        hits = play(tracker, drum(0.5), 10)
        self.assertEqual(tracker.onsets, len(hits))
        self.assertTrue(17 <= len(hits) <= 21)

    def test_a_steady_loud_sound_has_no_beat(self):
        tracker = BeatTracker()
        self.assertEqual(play(tracker, lambda t: 0.6, 10), [])
        self.assertIsNone(tracker.period)

    def test_silence_forgets_the_tempo(self):
        tracker = BeatTracker()
        play(tracker, drum(0.5), 10)
        play(tracker, lambda t: 0.0, 5, start=10)
        self.assertIsNone(tracker.period)

    def test_noise_gives_no_confident_tempo_or_a_sane_one(self):
        rng = Random(4)
        tracker = BeatTracker()
        play(tracker, lambda t: 0.3 + 0.1 * rng.random(), 15)
        self.assertTrue(tracker.period is None or 0.3 <= tracker.period <= 1.2)

    def test_the_listener_feeds_the_tracker_from_the_players_meter(self):
        seen = []
        listener = BeatListener(lambda: "spotify.exe", peak=lambda app, sessions=None: seen.append(app) or 0.0)
        listener.step(0.0)
        self.assertEqual(seen, ["spotify.exe"])
        listener = BeatListener(lambda: "", peak=lambda app, sessions=None: seen.append("never") or 0.0)
        listener.step(0.0)
        self.assertNotIn("never", seen)


if __name__ == "__main__":
    unittest.main()
