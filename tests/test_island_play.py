import unittest
from unittest.mock import patch

from PySide6.QtCore import QPointF
from PySide6.QtGui import QEnterEvent
from PySide6.QtTest import QTest

from fairy import island as island_module
from tests import test_desktop as desktop

until = desktop.until


class FakeMeter:
    available = True

    def __init__(self, *levels):
        self.levels = list(levels)

    def peak(self):
        return self.levels.pop(0) if len(self.levels) > 1 else self.levels[0]

    def close(self):
        pass


class Play(unittest.TestCase):
    """The island's playful behaviour, with the window harness of the desktop tests."""

    setUpClass = desktop.DesktopTests.setUpClass
    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def playing(self, window, on=True):
        track = type("Track", (), {"line": lambda self: "เพลงทดสอบ"})()
        window.playing_track = lambda: track if on else None

    def test_island_sways_with_the_music_only_while_it_plays_and_the_eye_bounces_on_beats(self):
        window = self.window()
        island = window.island
        window.motion_enabled = True
        island.meter = FakeMeter(0.0, 0.7, 0.2, 0.0)
        self.playing(window)
        island.sync()
        self.assertTrue(island.beat_timer.isActive())
        island.read_beat()  # Silence
        self.assertEqual(island.beat.target, 0.0)
        before = island.eye.pop.velocity
        island.read_beat()  # A loud jump: a beat
        self.assertGreater(island.beat.target, 0.6)
        self.assertGreater(island.eye.pop.velocity, before)
        island.beat.snap(island.beat.target)
        island.place(island.phase)
        wide = island.width()
        island.beat.snap(0)
        island.place(island.phase)
        self.assertGreater(wide, island.width())  # The pill swells with the loudness
        self.assertFalse(island.grab().isNull())  # And paints with its glow
        # The music stops: the reading stops and the pill relaxes.
        self.playing(window, False)
        island.sync()
        self.assertFalse(island.beat_timer.isActive())
        self.assertEqual(island.beat.target, 0.0)
        # Reduced motion: it never starts.
        self.playing(window)
        window.motion_enabled = False
        island.sync()
        self.assertFalse(island.beat_timer.isActive())
        # No meter (Windows offered none): it does not start either.
        window.motion_enabled = True
        island.meter = type("NoMeter", (), {"available": False, "peak": lambda self: None})()
        island.sync()
        self.assertFalse(island.beat_timer.isActive())

    def test_island_stretches_along_a_fast_drag_and_wobbles_back(self):
        window = self.window()
        island = window.island
        window.motion_enabled = True
        island.expand(False)
        island.place(0)
        rest = (island.width(), island.height())
        island.pull_on_drag(QPointF(100, 100))
        QTest.qWait(20)
        island.pull_on_drag(QPointF(260, 100))  # 160 px in about 20 ms: fast, sideways
        self.assertGreater(island.stretch.target, 0.5)
        self.assertGreater(abs(island.stretch_dir[0]), 0.9)
        island.stretch.snap(island.stretch.target)
        island.place(0)
        self.assertGreater(island.width(), rest[0] + 10)  # Longer along the drag
        self.assertLess(island.height(), rest[1])  # And thinner across it
        until(lambda: island.stretch.target == 0.0)  # It lets go when the pointer slows
        island.stretch.snap(0)
        island.place(0)
        self.assertEqual((island.width(), island.height()), rest)
        # Reduced motion: no stretch at all.
        window.motion_enabled = False
        island.stretch_from = None
        island.pull_on_drag(QPointF(100, 100))
        island.pull_on_drag(QPointF(300, 100))
        self.assertEqual(island.stretch.target, 0.0)

    def test_island_gets_drowsy_only_when_nothing_is_going_on_and_wakes_at_once(self):
        window = self.window()
        island = window.island
        window.motion_enabled = True
        island.expand(False)
        with patch.object(island, "idle_seconds", return_value=10):
            island.check_drowsy()
        self.assertEqual(island.drowsy.target, 0.0)  # The user is around
        with patch.object(island, "idle_seconds", return_value=island_module.DROWSY_AFTER + 5):
            island.check_drowsy()
            self.assertEqual(island.drowsy.target, 1.0)
            self.assertGreater(island.eye.lid.target, 0.5)  # The eyelid is lowered
            island.drowsy.snap(1.0)
            island.place(0)
            smaller = island.width()
            # Not while Fairy is working, listening, showing the camera, or open.
            for blocker in ("worker", "voice", "camera", "open"):
                island.set_drowsy(True)
                if blocker == "worker":
                    window.worker = object()
                elif blocker == "voice":
                    window.voice.state = "listening"
                elif blocker == "camera":
                    window.camera.state = "live"
                else:
                    island.expanded = True
                island.check_drowsy()
                self.assertEqual(island.drowsy.target, 0.0, blocker)
                window.worker = None
                window.voice.state = "off"
                window.camera.state = "closed"
                island.expanded = False
            island.set_drowsy(True)
        island.drowsy.snap(0)
        island.place(0)
        self.assertGreater(island.width(), smaller)
        # The pointer arriving wakes it with a startled bounce.
        island.set_drowsy(True)
        before = island.eye.pop.velocity
        point = QPointF(5, 5)
        island.enterEvent(QEnterEvent(point, point, point))
        self.assertEqual(island.drowsy.target, 0.0)
        self.assertEqual(island.eye.lid.target, 0.0)
        self.assertGreater(island.eye.pop.velocity, before)
        # Reduced motion: it never looks sleepy.
        window.motion_enabled = False
        with patch.object(island, "idle_seconds", return_value=9999):
            island.check_drowsy()
        self.assertEqual(island.drowsy.target, 0.0)

    def test_the_eye_looks_where_things_happen_and_squints_while_thinking(self):
        window = self.window()
        island = window.island
        eye = island.eye
        window.motion_enabled = True
        eye.tracking = False
        eye.glance(5, -5, 0.05)  # Out of range values are held to the eye's limits
        self.assertEqual((eye.gaze_x.target, eye.gaze_y.target), (1.0, -1.0))
        until(lambda: eye.gaze_x.target == 0.0 and eye.gaze_y.target == 0.0)  # Back to centre
        eye.tracking = True  # Following the pointer: events do not pull the eye away
        eye.gaze_x.target = 0.3
        eye.glance(1, 1, 0.05)
        self.assertEqual(eye.gaze_x.target, 0.3)
        eye.tracking = False
        island.say_notice("จำแล้ว")  # A glance down at the new words
        self.assertGreater(eye.gaze_y.target, 0.5)
        eye.end_glance()
        window.camera.state = "live"  # The small camera appears at the side: look at it
        island.camera_live()
        self.assertNotEqual(eye.gaze_x.target, 0.0)
        window.camera.state = "closed"
        island.camera_live()
        eye.end_glance()
        # Thinking: a slight squint; done: open again.
        window.worker = object()
        island.state = "waiting"
        island.eye_follows_state()
        self.assertGreater(eye.lid.target, 0.1)
        window.worker = None
        island.state = "idle"
        island.eye_follows_state()
        self.assertEqual(eye.lid.target, 0.0)
        # Reduced motion: the eyelid never moves.
        window.motion_enabled = False
        eye.set_lid(0.7)
        self.assertEqual(eye.lid.value, 0.0)
        self.assertFalse(eye.grab().isNull())


if __name__ == "__main__":
    unittest.main()
