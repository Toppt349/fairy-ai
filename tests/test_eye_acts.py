"""The eye's bigger moments: dozing off, waking, a glitch on an error, swaying to music and squashing on landing."""

import unittest

from fairy.eye_acts import Acts, Body

STEP = 1 / 30


def run(acts, seconds, start=0.0, idle=0.0, playing=False, busy=False, idle_grows=False):
    bodies, now = [], start
    while now < start + seconds:
        bodies.append(acts.step(now, idle + (now - start if idle_grows else 0.0), playing, busy))
        now += STEP
    return bodies


class SleepTests(unittest.TestCase):
    def test_stays_awake_while_busy_or_recently_used(self):
        acts = Acts(sleep_after=300)
        run(acts, 5, idle=279)  # 20 s before sleep she starts to nod off
        self.assertEqual(acts.state, "awake")
        acts = Acts(sleep_after=300)
        run(acts, 5, idle=9999, busy=True)
        self.assertEqual(acts.state, "awake")

    def test_falls_asleep_then_wakes_on_activity(self):
        acts = Acts(sleep_after=300)
        bodies = run(acts, 40, idle=301)
        self.assertEqual(acts.state, "asleep")
        self.assertGreaterEqual(bodies[-1].lid, 0.8)
        woken = run(acts, 1.5, start=40, idle=0)
        self.assertEqual(acts.state, "awake")
        lids = [b.lid for b in woken]
        self.assertTrue(all(b <= a + 1e-9 for a, b in zip(lids, lids[1:], strict=False)))
        self.assertLess(lids[-1], 0.02)

    def test_drowsy_just_before_sleep(self):
        acts = Acts(sleep_after=300)
        run(acts, 5, idle=285)
        self.assertEqual(acts.state, "drowsy")

    def test_waking_has_a_small_pop(self):
        acts = Acts(sleep_after=300)
        run(acts, 40, idle=301)
        woken = run(acts, 1.0, start=40, idle=0)
        self.assertTrue(any(b.squash[1] > 1.03 for b in woken))

    def test_a_long_gap_is_one_ordinary_frame(self):
        acts = Acts(sleep_after=300)
        before = acts.step(0.0, 0.0, False, False)
        after = acts.step(3600.0, 3600.0, False, False)
        self.assertLess(abs(after.lid - before.lid), 0.2)


class MomentsTests(unittest.TestCase):
    def test_glitch_after_an_error_is_short_and_never_flashes_fast(self):
        acts = Acts()
        run(acts, 1.0)
        acts.poke("error", 1.0)
        values = [b.glitch for b in run(acts, 2.0, start=1.0)]
        lit = [i * STEP for i, v in enumerate(values) if v > 0]
        self.assertTrue(0.3 <= (lit[-1] - lit[0]) <= 0.7)
        self.assertEqual(values[-1], 0.0)
        rises = [i for i in range(1, len(values)) if values[i - 1] < 0.5 <= values[i]]
        self.assertLessEqual(len(rises), 3)

    def test_music_sways_gently_and_stops_when_it_stops(self):
        acts = Acts()
        bodies = run(acts, 10, playing=True)
        self.assertTrue(all(abs(b.tilt) <= 6.001 for b in bodies))
        swings = [b.sway for b in bodies]
        crossings = sum(1 for a, b in zip(swings, swings[1:], strict=False) if a * b < 0)
        self.assertGreaterEqual(crossings, 4)
        after = run(acts, 6, start=10, playing=False)
        self.assertEqual(after[-1], Body())

    def test_the_sway_follows_the_tempo_of_the_music(self):
        def swings(tempo):
            acts = Acts()
            run_tempo = []
            now = 0.0
            while now < 20:
                run_tempo.append(acts.step(now, 0.0, True, False, tempo).sway)
                now += STEP
            late = run_tempo[-300:]  # The last 10 s
            return sum(1 for a, b in zip(late, late[1:], strict=False) if a < 0 <= b)

        slow, fast = swings(1.2), swings(0.5)  # Sway period 2.4 s against 1.0 s
        self.assertGreater(fast, slow * 1.8)

    def test_a_beat_gives_a_small_bounce(self):
        acts = Acts()
        run(acts, 0.5, playing=True)
        acts.poke("beat", 0.5)
        bounce = run(acts, 0.2, start=0.5, playing=True)
        self.assertGreater(max(b.squash[1] for b in bounce), 1.01)
        self.assertLess(max(b.squash[1] for b in bounce), 1.15)

    def test_landing_squashes_then_settles(self):
        acts = Acts()
        run(acts, 0.5)
        acts.poke("land", 0.5)
        early = run(acts, 0.1, start=0.5)
        self.assertLess(min(b.squash[1] for b in early), 0.9)
        late = run(acts, 1.2, start=0.6)
        self.assertAlmostEqual(late[-1].squash[1], 1.0, delta=0.01)

    def test_at_rest_it_is_exactly_the_resting_body(self):
        self.assertTrue(Body().rest)
        self.assertEqual(run(Acts(), 3)[-1], Body())


if __name__ == "__main__":
    unittest.main()
