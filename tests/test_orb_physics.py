"""The floating eye: it drifts, bounces softly off the screen's edges, glides when thrown, and never falls."""

import math
import unittest
from random import Random

from fairy.orb_physics import OrbBody

AREA = (0, 0, 1920, 1080)
STEP = 1 / 60


def body(seed=1, **kw):
    return OrbBody(960, 540, rng=Random(seed), **kw)


def run(orb, seconds, area=AREA, dt=STEP):
    seen = []
    for _ in range(round(seconds / dt)):
        seen.append((orb.step(dt, area), orb.x, orb.y, orb.vx, orb.vy))
    return seen


class FloatTests(unittest.TestCase):
    def test_drifting_never_goes_faster_than_cruise(self):
        orb = body()
        for _, _, _, vx, vy in run(orb, 120):
            self.assertLessEqual(math.hypot(vx, vy), orb.cruise + 1e-6)

    def test_there_is_no_gravity(self):
        mean = []
        for seed in range(5):
            orb = body(seed)
            speeds = [vy for *_, vy in run(orb, 300)]
            mean.append(sum(speeds) / len(speeds))
        self.assertLess(abs(sum(mean) / len(mean)), 0.25 * 40.0)

    def test_it_roams_the_screen(self):
        orb = body(3)
        cells = {(int(x // 240), int(y // 180)) for _, x, y, *_ in run(orb, 300)}
        self.assertGreaterEqual(len(cells), 12)  # a quarter of an 8 x 6 grid

    def test_it_stays_inside_the_screen_even_when_thrown_hard(self):
        for seed, (vx, vy) in enumerate(((4000, 0), (-4000, 300), (0, 4000), (0, -4000), (3000, 3000))):
            orb = body(seed)
            orb.throw(vx, vy)
            for _, x, y, *_ in run(orb, 20):
                half = orb.size / 2
                self.assertTrue(half - 1e-6 <= x <= 1920 - half + 1e-6)
                self.assertTrue(half - 1e-6 <= y <= 1080 - half + 1e-6)

    def test_a_throw_glides_and_settles_back_to_a_drift(self):
        orb = body()
        orb.throw(900, 0)
        run(orb, 6)
        self.assertLessEqual(math.hypot(orb.vx, orb.vy), orb.cruise * 1.05)

    def test_a_bounce_is_soft_and_reported(self):
        orb = OrbBody(1860, 540, rng=Random(2))
        orb.throw(500, 0)
        seen = run(orb, 2)
        hit = next(i for i, row in enumerate(seen) if row[0] == "wall")
        self.assertLess(seen[hit][3], 0)  # Turned back
        self.assertLess(abs(seen[hit][3]), 500 * 0.7)  # And slower

    def test_a_held_eye_does_not_move(self):
        orb = body()
        orb.held = True
        orb.throw(0, 0)
        before = (orb.x, orb.y)
        run(orb, 2)
        self.assertEqual((orb.x, orb.y), before)

    def test_a_long_frame_is_stable(self):
        orb = body()
        orb.throw(3000, -2000)
        for _, x, y, vx, vy in run(orb, 30, dt=0.5):
            self.assertFalse(math.isnan(x + y + vx + vy))
            self.assertTrue(0 <= x <= 1920 and 0 <= y <= 1080)


if __name__ == "__main__":
    unittest.main()
