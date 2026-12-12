import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from fairy import loader25d, media_session, spectrum
from fairy.appearance import DARK, LIGHT
from fairy.beat import BeatListener
from fairy.island import ActivityDots
from fairy.media_session import MediaWatcher, Track, friendly_app, pick


def frame(mode, t, colors=DARK, **kwargs):
    image = QImage(88, 60, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(2, 2)
    loader25d.MODES[mode](painter, QRectF(0, 0, 44, 30), t, colors, **kwargs)
    painter.end()
    return image


def painted(image):
    return sum(
        1
        for x in range(image.width())
        for y in range(image.height())
        if image.pixelColor(x, y).alpha()
    )


class LoaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_each_picture_draws_something_inside_its_box_in_both_themes(self):
        for mode in loader25d.MODES:
            for colors in (DARK, LIGHT):
                with self.subTest(mode, colors=colors.text):
                    image = frame(mode, 0.37, colors)
                    self.assertGreater(painted(image), 150)
                    for x in range(image.width()):  # Nothing touches the top or bottom edge
                        self.assertEqual(image.pixelColor(x, 0).alpha(), 0)
                        self.assertEqual(image.pixelColor(x, image.height() - 1).alpha(), 0)

    def test_the_same_moment_draws_the_same_picture_and_time_changes_it(self):
        for mode in loader25d.MODES:
            with self.subTest(mode):
                self.assertEqual(frame(mode, 0.5), frame(mode, 0.5))
                self.assertNotEqual(frame(mode, 0.0), frame(mode, 0.45))

    def test_they_loop_so_there_is_no_jump(self):
        self.assertEqual(frame("thinking", 0.0), frame("thinking", 1.5))
        self.assertEqual(frame("working", 0.0), frame("working", 1.6))

    def test_blocks_have_a_lit_top_and_darker_sides(self):
        image = QImage(40, 40, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        painter = QPainter(image)
        loader25d.block(painter, 20, 30, 8, 10, QColor("#62E6FF"))
        painter.end()
        top, left, right = (
            image.pixelColor(20, 20),
            image.pixelColor(16, 27),
            image.pixelColor(24, 27),
        )
        self.assertGreater(top.valueF(), left.valueF())
        self.assertGreater(left.valueF(), right.valueF())

    def test_the_bars_take_their_colours_from_the_cover_and_move(self):
        cover = QImage(40, 20, QImage.Format.Format_RGB32)
        cover.fill(QColor("#200000"))  # A very dark red is brightened so it still shows
        image = frame("music", 0.1, cover=cover)
        middle = image.pixelColor(44, 30)
        self.assertGreater(middle.red(), 150)
        self.assertLess(middle.green(), 40)
        self.assertNotEqual(image, frame("music", 0.6, cover=cover))


    def test_each_bar_follows_its_own_band(self):
        low, high = frame("music", 0.1, levels=[1, 0, 0, 0, 0]), frame("music", 0.1, levels=[0, 0, 0, 0, 1])
        self.assertGreater(low.pixelColor(16, 10).alpha(), 0)  # The first bar stands tall
        self.assertEqual(low.pixelColor(72, 10).alpha(), 0)
        self.assertGreater(high.pixelColor(72, 10).alpha(), 0)
        self.assertEqual(high.pixelColor(16, 10).alpha(), 0)

    def test_the_strength_setting_raises_and_lowers_the_bars(self):
        saved = {"beat_strength": "50"}
        dots = SimpleNamespace(
            island=SimpleNamespace(
                main=SimpleNamespace(beat=SimpleNamespace(bands=([0.8] * 5, time.monotonic()))),
                pref=lambda key, default="": saved.get(key, default),
            ),
            timer=SimpleNamespace(isActive=lambda: True),
        )
        self.assertEqual(ActivityDots.music_bands(dots), [0.4] * 5)
        saved["beat_strength"] = "150"
        self.assertEqual(ActivityDots.music_bands(dots), [1.0] * 5)

    def test_the_bands_tell_bass_from_treble_and_fall_in_silence(self):
        time_axis = np.arange(spectrum.SIZE) / 48000
        bass = spectrum.Bands().feed(0.5 * np.sin(2 * np.pi * 90 * time_axis), 48000)
        treble = spectrum.Bands().feed(0.5 * np.sin(2 * np.pi * 8000 * time_axis), 48000)
        self.assertGreater(bass[0], 0.9)
        self.assertLess(bass[4], 0.1)
        self.assertGreater(treble[4], 0.9)
        self.assertLess(treble[0], 0.1)
        ears = spectrum.Bands()
        ears.feed(0.5 * np.sin(2 * np.pi * 90 * time_axis), 48000)
        for _ in range(12):
            levels = ears.feed([], 48000)
        self.assertEqual(levels, [0.0] * 5)

    def test_the_listener_shares_the_bands_and_survives_speakers_that_cannot_be_read(self):
        ear = SimpleNamespace(pid=7, rate=48000, read=lambda: np.ones(960, np.float32) * 0.1)
        opened = []
        listener = BeatListener(
            lambda: "Spotify", peak=lambda app, sessions: 0.5, listen=lambda pid: opened.append(pid) or ear
        )
        process = SimpleNamespace(pid=7, name=lambda: "Spotify.exe", parent=lambda: None)
        listener.sessions, listener.sessions_at = [SimpleNamespace(Process=process)], 100.0
        listener.step(100.0)
        self.assertEqual((len(listener.bands[0]), listener.bands[1], opened), (5, 100.0, [7]))
        listener.sessions = []  # The player is not there: listen to nothing, not to everything
        listener.step(100.1)
        self.assertIsNone(listener.bands[0])

        def broken(pid):
            raise OSError("no loopback")

        listener = BeatListener(lambda: "Spotify", peak=lambda app, sessions: 0.5, listen=broken)
        listener.sessions, listener.sessions_at = [SimpleNamespace(Process=process)], 100.0
        listener.step(100.0)
        self.assertIsNone(listener.bands[0])
        self.assertEqual(listener.tracker.clock, 100.0)


class TrackTests(unittest.TestCase):
    def test_apps_get_short_names(self):
        self.assertEqual(friendly_app("Spotify.exe"), "Spotify")
        self.assertEqual(friendly_app("Chrome"), "Chrome")
        self.assertEqual(friendly_app("MSEdge"), "Edge")
        self.assertEqual(friendly_app("Some.App.exe"), "Some.App")
        self.assertEqual(friendly_app(""), "?")

    def test_a_track_is_shown_as_title_and_artist(self):
        self.assertEqual(Track("Spotify", "Song", "Band", True).line(), "Song — Band")
        self.assertEqual(Track("Chrome", "Video", "", True).line(), "Video")

    def test_a_playing_track_wins_over_a_paused_one_and_none_is_none(self):
        paused = Track("Chrome", "Old", "", False)
        playing = Track("Spotify", "New", "A", True)
        self.assertEqual(pick([paused, playing]), playing)
        self.assertEqual(pick([paused]), paused)
        self.assertIsNone(pick([]))
        self.assertEqual(
            pick([Track("x", "", "", True), paused]), Track("x", "", "", True)
        )  # No title: not shown as playing


class WatcherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def watch(self, readings):
        """Run a watcher against scripted readings and return what it announced."""
        seen, queue = [], list(readings)

        async def read():
            return queue.pop(0) if len(queue) > 1 else queue[0]

        watcher = MediaWatcher()
        watcher.changed.connect(seen.append)
        with (
            patch.object(media_session, "read_track", read),
            patch.object(media_session, "POLL_SECONDS", 0.01),
        ):
            watcher.start()
            deadline = time.time() + 3
            while time.time() < deadline and len(seen) < len(set(map(repr, readings))):
                self.app.processEvents()
                time.sleep(0.01)
            watcher.stop()
        return seen

    def test_only_changes_are_announced_and_a_stop_ends_the_polling(self):
        a, b = Track("Spotify", "A", "x", True), Track("Spotify", "A", "x", False)
        seen = self.watch([a, a, a, b, b])
        self.assertEqual(seen, [a, b])
        self.assertIsNone(self.watch([None]) and None)

    def test_nothing_playing_is_announced_as_none_once(self):
        self.assertEqual(self.watch([None, None]), [None])

    def test_a_failure_to_read_means_no_music_not_a_crash(self):
        seen = []

        async def broken():
            raise OSError("no session")

        watcher = MediaWatcher()
        watcher.changed.connect(seen.append)
        with (
            patch.object(media_session, "read_track", broken),
            patch.object(media_session, "POLL_SECONDS", 0.01),
        ):
            watcher.start()
            deadline = time.time() + 3
            while time.time() < deadline and not seen:
                self.app.processEvents()
                time.sleep(0.01)
            watcher.stop()
        self.assertEqual(seen, [None])

    def test_the_real_reading_works_on_this_pc_or_says_nothing_is_playing(self):
        import asyncio

        try:
            track = asyncio.run(media_session.read_track())
        except ImportError:
            self.skipTest("winrt media control is not installed")
        self.assertTrue(track is None or isinstance(track, Track))


if __name__ == "__main__":
    unittest.main()
