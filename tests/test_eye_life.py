"""The small movements that make the eye look alive: glances, blinks, breathing and each state's habit."""

import unittest
from random import Random
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from fairy.eye_life import Life
from fairy.eye_motion import AnimatedEye, eye_layers, island_layers, sized_layers

STEP = 1 / 30


def run(life, seconds, mode="idle", level=0.0, start=0.0):
    poses, now = [], start
    while now < start + seconds:
        poses.append(life.step(now, mode, level))
        now += STEP
    return poses


def blink_starts(poses):
    return [i * STEP for i in range(1, len(poses)) if poses[i].blink > 0 and not poses[i - 1].blink]


class LifeTests(unittest.TestCase):
    def test_idle_blinks_at_uneven_times_and_opens_again(self):
        poses = run(Life(Random(7)), 90)
        starts = blink_starts(poses)
        self.assertGreater(len(starts), 12)
        gaps = {round(b - a, 1) for a, b in zip(starts, starts[1:], strict=False)}
        self.assertGreater(len(gaps), 6)
        self.assertTrue(any(gap < 0.6 for gap in gaps))  # Now and then two in a row
        self.assertGreater(max(p.blink for p in poses), 0.9)
        self.assertLess(sum(p.blink > 0 for p in poses) / len(poses), 0.12)

    def test_idle_glances_around_and_stays_in_bounds(self):
        poses = run(Life(Random(3)), 60)
        places = {(round(p.dx, 1), round(p.dy, 1)) for p in poses}
        self.assertGreater(len(places), 8)
        self.assertTrue(all(abs(p.dx) <= 1 and abs(p.dy) <= 1 for p in poses))
        # Quick glances with rests between them: most frames hardly move.
        still = sum(abs(b.dx - a.dx) < 0.01 for a, b in zip(poses, poses[1:], strict=False))
        self.assertGreater(still / len(poses), 0.6)

    def test_breathing_rises_and_falls_gently(self):
        breath = [p.breath for p in run(Life(Random(1)), 12)]
        self.assertGreater(max(breath), 0.7)
        self.assertLess(min(breath), -0.7)

    def test_no_jumps_between_frames(self):
        life = Life(Random(5))
        poses = run(life, 8) + run(life, 6, "thinking", start=8) + run(life, 6, start=14)
        for a, b in zip(poses, poses[1:], strict=False):
            self.assertLess(abs((b.orbit - a.orbit + 180) % 360 - 180), 20)
            self.assertLess(abs(b.turn - a.turn), 2)
            self.assertLess(abs(b.pulse - a.pulse), 0.6)

    def test_thinking_circles_then_settles_back(self):
        life = Life(Random(2))
        thinking = run(life, 5, "thinking")
        self.assertGreater(len({round(p.orbit / 45) for p in thinking}), 5)
        after = run(life, 4, start=5)
        self.assertAlmostEqual((after[-1].orbit + 180) % 360 - 180, 0, delta=1)

    def test_listening_follows_the_voice_and_speaking_pulses(self):
        quiet = run(Life(Random(4)), 2, "listening", 0.0)[-1].pulse
        loud = run(Life(Random(4)), 2, "listening", 1.0)[-1].pulse
        self.assertGreater(loud, quiet + 0.5)
        speaking = [p.pulse for p in run(Life(Random(4)), 3, "speaking")]
        self.assertGreater(max(speaking) - min(speaking), 0.4)

    def test_a_long_pause_does_not_replay_missed_blinks(self):
        life = Life(Random(6))
        run(life, 3)
        poses = run(life, 1, start=600)
        self.assertLessEqual(len(blink_starts(poses)), 2)


class LivingEyeTests(unittest.TestCase):
    def test_the_eye_moves_by_itself_and_stops_when_motion_is_off(self):
        app = QApplication.instance() or QApplication([])
        art = QPixmap(200, 200)
        art.fill(QColor("transparent"))
        painter = QPainter(art)
        painter.setBrush(QColor("blue"))
        painter.drawEllipse(10, 10, 180, 180)
        painter.setBrush(QColor("white"))
        painter.drawEllipse(70, 70, 60, 60)
        painter.end()
        main = SimpleNamespace(
            worker=None,
            motion_enabled=True,
            quality="Balanced",
            colors=SimpleNamespace(danger="red", accent="cyan"),
        )
        parent = QWidget()
        eye = AnimatedEye(parent, main)
        eye.resize(200, 200)
        caches = (eye_layers, island_layers, sized_layers)
        with patch("fairy.eye_motion.eye_image", return_value=art):
            for cache in caches:
                cache.cache_clear()
            try:
                parent.show()
                app.processEvents()
                self.assertTrue(eye.alive.isActive())
                seen = []
                for _ in range(6):
                    QTest.qWait(120)
                    seen.append(eye.grab().toImage())
                self.assertTrue(any(image != seen[0] for image in seen))
                main.motion_enabled = False
                eye.schedule()
                self.assertFalse(eye.alive.isActive())
                self.assertEqual(eye.grab().toImage(), eye.grab().toImage())
                main.motion_enabled = True
                eye.schedule()
                eye.hide()
                self.assertFalse(eye.alive.isActive())
            finally:
                parent.close()
                for cache in caches:
                    cache.cache_clear()


if __name__ == "__main__":
    unittest.main()
