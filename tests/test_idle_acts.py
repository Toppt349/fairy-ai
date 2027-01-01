"""Fairy's own time on the closed Island: the scenes, when they begin, and everything that must end them."""

import unittest
from math import cos, sin
from random import Random
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QPoint, QPointF
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from fairy.core import Provider
from fairy.eye_life import Pose
from fairy.idle_acts import HEIGHT, PARADE, SCENES, WIDTH, Chase, Frame, Whims, play, time_of_day
from fairy.settings import Settings
from tests import test_desktop


class SceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_every_scene_begins_and_ends_with_the_resting_island(self):
        rest = Frame.at_rest(Pose(), 0.0)
        for name, (seconds, _) in SCENES.items():
            with self.subTest(name):
                first, last = play(name, 0.0, rest), play(name, seconds, rest)
                self.assertEqual((round(first.w), round(first.h)), (WIDTH, HEIGHT))
                self.assertEqual((round(last.w), round(last.h)), (WIDTH, HEIGHT))
                for frame in (first, last):
                    self.assertLess(abs(frame.eye_x) + abs(frame.eye_y) + abs(frame.x) + abs(frame.y), 0.6)
                    self.assertTrue(frame.glint)  # Her own glint is back in the eye

    def test_every_scene_moves_and_never_jumps(self):
        rest = Frame.at_rest(Pose(), 0.0)
        for name, (seconds, _) in SCENES.items():
            with self.subTest(name):
                frames = [play(name, i / 60, rest) for i in range(round(seconds * 60))]
                self.assertGreater(len({(round(f.eye_x, 1), round(f.eye_y, 1), round(f.w), round(f.lid, 1)) for f in frames}), 12)
                for before, after in zip(frames, frames[1:]):
                    hidden = before.eye_y > 32 and after.eye_y > 32  # Below the edge she may change corners
                    if not hidden:
                        self.assertLess(abs(after.eye_x - before.eye_x), 9)
                    self.assertLess(abs(after.eye_y - before.eye_y), 9)
                    self.assertLess(abs(after.w - before.w), 14)

    def test_a_scene_that_is_left_fades_into_her_everyday_look(self):
        rest = Frame.at_rest(Pose(dx=0.4), 0.0)
        moment = play("visitor", 4.7, rest)
        half, none = moment.toward(rest, 0.5), moment.toward(rest, 0.0)
        self.assertAlmostEqual(half.eye_x, moment.eye_x / 2)
        self.assertEqual((none.w, none.eye_x, none.lx, none.lid), (rest.w, 0.0, 0.4, 0.0))

    def test_what_a_scene_draws_is_the_same_for_the_same_moment(self):
        def drawn(name, t):
            image = QImage(180, 60, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(QColor("black"))
            painter = QPainter(image)
            painter.translate(90, 20)
            frame = play(name, t, Frame.at_rest(Pose(), 0.0))
            for draw in (frame.under, frame.over):
                if draw is not None:
                    draw(painter)
            painter.end()
            return image

        empty = drawn("dizzy", 3.2)
        for name, t in (("juggle", 2.0), ("roll", 2.5), ("visitor", 3.0), ("dizzy", 0.8), ("peek", 5.9),
                        ("sleepy", 9.0), ("day", 3.0), ("dusk", 3.0), ("night", 2.4), ("welcome", 0.9)):  # fmt: skip
            with self.subTest(name):
                self.assertEqual(drawn(name, t), drawn(name, t))
                self.assertNotEqual(drawn(name, t), empty)

    def test_the_parade_shows_every_scene(self):
        self.assertEqual({*PARADE, "snooze"}, set(SCENES))


class WhimTests(unittest.TestCase):
    def ask(self, whims, now, away=10.0, hour=12, sleep_after=300.0, feeling="calm"):
        return whims.choose(now, away, hour, sleep_after, feeling)

    def test_nothing_begins_while_the_hands_are_busy_or_right_after_the_start(self):
        whims = Whims(Random(1))
        self.assertEqual({self.ask(whims, t, away=0.5) for t in range(0, 3000)}, {""})
        self.assertEqual(self.ask(Whims(Random(1)), 0.0), "")

    def test_scenes_are_rare_and_never_the_same_twice_in_a_row(self):
        whims = Whims(Random(2))
        seen = [(t, name) for t in range(0, 6 * 3600) if (name := self.ask(whims, t))]
        self.assertEqual(seen[0][1], "day")  # First a look at the time of day
        played = [name for _, name in seen[1:]]
        self.assertTrue({"juggle", "peek", "roll", "visitor"} <= set(played))
        self.assertLessEqual(played.count("visitor"), 4)
        self.assertGreater(min(b[0] - a[0] for a, b in zip(seen, seen[1:])), 50)
        usual = [name for name in played if name != "visitor"]
        self.assertTrue(all(a != b for a, b in zip(usual, usual[1:])))

    def test_she_falls_asleep_once_snores_now_and_then_and_is_glad_when_you_are_back(self):
        whims = Whims(Random(3))
        for t in range(0, 30):
            self.ask(whims, t, away=1.0)
        self.assertEqual(self.ask(whims, 400, away=291), "sleepy")
        away = [name for t in range(401, 1400) if (name := self.ask(whims, t, away=t - 100))]
        self.assertEqual(set(away), {"snooze"})
        self.assertLessEqual(len(away), 9)
        self.assertEqual(self.ask(whims, 1400, away=0.1), "welcome")
        self.assertEqual(self.ask(whims, 1401, away=0.1), "")

    def test_with_sleep_off_she_never_dozes(self):
        whims = Whims(Random(4))
        names = {self.ask(whims, t, away=9999, sleep_after=None) for t in range(0, 7200)}
        self.assertFalse(names & {"sleepy", "snooze", "welcome"})

    def test_the_sky_comes_once_when_the_part_of_the_day_changes(self):
        self.assertEqual([time_of_day(h) for h in (5, 6, 16, 17, 18, 19, 0)],
                         ["night", "day", "day", "dusk", "dusk", "night", "night"])  # fmt: skip
        whims = Whims(Random(5))
        self.ask(whims, 0)
        self.assertEqual(self.ask(whims, 30, hour=16), "day")
        self.assertEqual(self.ask(whims, 31, hour=16), "")
        self.assertEqual(self.ask(whims, 32, hour=17), "dusk")

    def test_going_round_and_round_makes_her_dizzy_and_ordinary_moves_do_not(self):
        def circle(turns_a_second):
            chase = Chase()
            return [i for i in range(100) if chase.step(
                i * 0.06, 500 + 90 * cos(i * 0.06 * turns_a_second * 6.283), 400 + 90 * sin(i * 0.06 * turns_a_second * 6.283)
            )]  # fmt: skip

        self.assertTrue(circle(2.0))
        self.assertGreater(circle(2.0)[0], 15)  # Not at the first round
        self.assertFalse(circle(0.3))
        chase, luck = Chase(), Random(6)
        self.assertFalse(any(chase.step(i * 0.06, luck.uniform(0, 1900), luck.uniform(0, 1000)) for i in range(2000)))
        shaken = Chase()
        self.assertFalse(any(shaken.step(i * 0.06, 500 + 80 * (i % 2), 400) for i in range(200)))
        still = Chase()
        still.step(1.0, 5, 5)
        self.assertEqual(still.moved, float("-inf"))


class StageTests(unittest.TestCase):
    setUpClass = classmethod(test_desktop.DesktopTests.setUpClass.__func__)
    setUp = test_desktop.DesktopTests.setUp
    window = test_desktop.DesktopTests.window
    chat_model = test_desktop.DesktopTests.chat_model

    def island(self):
        """A closed Island with nothing to tell; its clocks are stopped, the test moves the time."""
        window = self.window()
        window.motion_enabled = True
        island = window.island
        island.expand(False)
        island.settle_motion()
        for timer in (island.stage.poller, island.eye.alive, island.magnet, island.holo_tick, island.watch):
            timer.stop()
        island.stage.chase = Chase()  # On a busy PC the poller had already seen the real pointer
        self.assertTrue(island.stage.free())
        return window, island, island.stage

    def run_for(self, stage, seconds):
        for _ in range(round(seconds / 0.02)):
            if not stage.name:
                return
            with patch.object(stage, "clock", SimpleNamespace(restart=lambda: 20, start=lambda: None)):
                stage.advance()

    def test_a_scene_takes_the_eye_and_the_room_it_needs_and_gives_both_back(self):
        _, island, stage = self.island()
        size, spot = (island.width(), island.height()), island.pos()
        stage.play("visitor")
        self.assertTrue(island.eye.staged)
        self.run_for(stage, 4.7)
        self.assertGreater(island.width(), 150)
        self.assertGreater(island.height(), 45)
        self.assertLess(stage.eye_at().x(), island.width() / 2 - 30)
        self.assertTrue(island.mask().contains(stage.eye_at().toPoint()))
        self.assertFalse(island.grab().isNull())
        self.run_for(stage, 20)
        self.assertEqual((stage.name, island.eye.staged, stage.ticker.isActive()), ("", False, False))
        self.assertEqual(((island.width(), island.height()), island.pos()), (size, spot))

    def test_the_middle_of_the_scene_stays_put_while_the_capsule_grows(self):
        _, island, stage = self.island()
        stage.play("day")
        middles = set()
        for _ in range(40):
            self.run_for(stage, 0.02)
            middles.add((island.x() + stage.origin.x(), island.y() + stage.origin.y()))
        self.assertEqual(len(middles), 1)

    def test_whatever_needs_the_island_ends_the_scene(self):
        window, island, stage = self.island()

        def worker():
            window.worker = object()
            return lambda: setattr(window, "worker", None)

        def notice():
            island.say_notice("จำแล้ว")
            return island.clear_notice

        def pointer():
            island.glow.target = 1.0
            return lambda: island.glow.snap(0.0)

        def opened():
            island.expand(True)

            def back():
                island.expand(False)
                island.settle_motion()

            return back

        def motion():
            window.motion_enabled = False
            return lambda: setattr(window, "motion_enabled", True)

        def listening():
            before, window.voice.state = window.voice.state, "listening"
            return lambda: setattr(window.voice, "state", before)

        for happens in (worker, notice, pointer, opened, motion, listening):
            with self.subTest(happens.__name__):
                stage.play("juggle", asked_for=True)
                self.run_for(stage, 1.0)
                self.assertEqual(stage.level, 1.0)
                back = happens()
                stage.poll()
                self.assertTrue(stage.leaving)
                self.run_for(stage, 0.4)
                self.assertEqual(stage.name, "")
                self.assertFalse(stage.show_next())  # Nor can one begin now
                back()

    def test_typing_ends_a_scene_but_the_pointer_does_not(self):
        _, island, stage = self.island()
        stage.play("juggle")
        self.run_for(stage, 1.0)
        spots = iter((QPoint(300, 300), QPoint(360, 330)))
        with patch.object(island, "idle_seconds", return_value=0.0):
            with patch("fairy.idle_stage.QCursor.pos", side_effect=lambda: next(spots)):
                stage.poll()
                stage.leaving = False  # Where the pointer was before is not known at the first look
                stage.poll()
                self.assertFalse(stage.leaving)
            stage.chase.moved = -100.0
            with patch("fairy.idle_stage.QCursor.pos", return_value=QPoint(360, 330)):
                stage.poll()
        self.assertTrue(stage.leaving)

    def test_a_scene_the_user_asked_for_plays_on_and_the_next_press_shows_the_next(self):
        _, island, stage = self.island()
        self.assertTrue(stage.show_next())
        self.assertEqual(stage.name, PARADE[0])
        with patch.object(island, "idle_seconds", return_value=0.0):
            stage.poll()
        self.assertFalse(stage.leaving)
        self.assertTrue(stage.show_next())
        self.assertEqual(stage.name, PARADE[1])

    def test_she_looks_towards_the_pointer_and_back_when_it_rests(self):
        _, island, stage = self.island()
        eye = island.eye
        spots = [QPoint(20, 500), QPoint(60, 500), QPoint(60, 500)]
        with patch("fairy.idle_stage.QCursor.pos", side_effect=lambda: spots[0]):
            stage.poll()
            self.assertFalse(eye.following)  # It has not moved yet
            spots.pop(0)
            stage.poll()
            self.assertTrue(eye.following)
            self.assertLess(eye.gaze_x.target, -0.1)
            self.assertGreater(eye.gaze_y.target, 0.5)
            self.assertLess(island.lean_x.target, 0)
            stage.chase.moved -= 5
            stage.poll()
        self.assertFalse(eye.following)
        self.assertEqual((eye.gaze_x.target, island.lean_x.target), (0.0, 0.0))

    def test_the_switch_stops_it_all(self):
        _, island, stage = self.island()
        self.store.set_preference("island_play", "0")
        stage.play("roll")
        self.run_for(stage, 0.5)
        stage.poll()
        self.assertTrue(stage.leaving)

    def test_the_settings_have_the_switch_and_show_a_scene(self):
        self.chat_model()
        window, island, stage = self.island()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        self.assertTrue(dialog.island_play.isChecked())
        with patch("fairy.settings.QDesktopServices.openUrl", return_value=True) as launch:
            dialog.eye_gallery.click()
            url = launch.call_args.args[0]
            self.assertTrue(url.isLocalFile())
            self.assertTrue(url.toLocalFile().endswith("/site/motion.html"))
        dialog.island_play_show.click()
        self.assertEqual(stage.name, PARADE[0])
        self.assertEqual(dialog.status.text(), window.t("island_play_shown"))
        window.worker = object()
        dialog.island_play_show.click()
        self.assertEqual(dialog.status.text(), window.t("island_play_busy"))
        window.worker = None
        dialog.island_play.setChecked(False)
        self.assertEqual(dialog.finish(), "")
        self.assertEqual(self.store.preference("island_play"), "0")

    def test_hiding_the_island_ends_it_at_once(self):
        _, island, stage = self.island()
        stage.play("peek")
        self.run_for(stage, 1.0)
        island.hide()
        self.assertEqual((stage.name, stage.poller.isActive(), island.eye.staged), ("", False, False))

    def test_the_eye_can_be_drawn_anywhere_with_its_own_pose(self):
        _, island, _ = self.island()

        def drawn(**changes):
            image = QImage(60, 60, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(0)
            painter = QPainter(image)
            painter.translate(QPointF(10, 10))
            frame = Frame.at_rest(Pose(), 0.0)
            for name, value in changes.items():
                setattr(frame, name, value)
            island.eye.draw(painter, 40, 40, frame.pose(), frame.body())
            painter.end()
            return image

        plain = drawn()
        for changes in ({"glint": False}, {"smile": 1.0}, {"lid": 0.9}, {"turn": 1.5}, {"lx": 1.0}, {"sx": 0.7}):
            self.assertNotEqual(drawn(**changes), plain, changes)


if __name__ == "__main__":
    unittest.main()
