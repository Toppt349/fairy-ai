import time
import unittest
from unittest.mock import patch

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from fairy import loader25d, media_session
from fairy.appearance import DARK, LIGHT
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

    def test_the_cd_shows_the_cover_in_the_middle_and_turns(self):
        cover = QImage(40, 20, QImage.Format.Format_RGB32)
        cover.fill(QColor("#ff0000"))
        image = frame("music", 0.0, cover=cover)
        self.assertEqual(image.pixelColor(44, 48).red(), 255)  # On the disc, below the hole
        self.assertLess(image.pixelColor(44, 30).red(), 40)  # The hole itself
        self.assertEqual(frame("music", 0.0, cover=cover), frame("music", 4.0, cover=cover))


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
