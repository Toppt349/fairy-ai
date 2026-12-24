"""The Island's media page: lyric timing, the page switch, and that the lyrics service is only asked when allowed."""

import unittest
from math import hypot
from time import sleep
from unittest import mock

from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication

from fairy.island_music import clock, lyric_at, parse_lrc
from fairy.media_session import Track
from tests import test_desktop as desktop

LRC = "[ar:x]\n[00:01.50] one\n[00:05.00]two\n[00:09.00]\n[00:12.5][00:20.0] again\n"


class LyricTests(unittest.TestCase):
    def test_parse_keeps_order_and_repeated_stamps(self):
        lines = parse_lrc(LRC)
        self.assertEqual([s for s, _ in lines], [1.5, 5.0, 9.0, 12.5, 20.0])
        self.assertEqual(lines[3][1], lines[4][1])

    def test_the_line_is_the_last_one_that_started(self):
        lines = parse_lrc(LRC)
        self.assertEqual(lyric_at(lines, 0.5), "")
        self.assertEqual(lyric_at(lines, 6.0), "two")
        self.assertEqual(lyric_at(lines, 10.0), "")  # A pause
        self.assertEqual(lyric_at(lines, 99), "again")

    def test_the_next_line_is_the_next_one_with_words(self):
        from fairy.island_music import lyric_next

        lines = parse_lrc(LRC)
        self.assertEqual(lyric_next(lines, 2.0), "two")
        self.assertEqual(lyric_next(lines, 6.0), "again")  # Skips the pause
        self.assertEqual(lyric_next(lines, 99), "")

    def test_clock_and_junk(self):
        self.assertEqual(clock(65.9), "1:05")
        self.assertEqual(parse_lrc("no stamps here"), [])
        self.assertEqual(parse_lrc(None), [])

    def test_position_moves_on_only_while_playing(self):
        song = Track("Spotify", "t", "a", False, 10.0, 100.0, read_at=0.0)
        self.assertEqual(song.now(), 10.0)
        self.assertEqual(Track("S", "t", "a", True, 99.0, 100.0, read_at=0.0).now(), 100.0)

    def test_position_does_not_make_a_new_song(self):
        self.assertEqual(Track("S", "t", "a", True, 1.0), Track("S", "t", "a", True, 50.0))


class StateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def opened(self):
        window = self.window()
        window.music_on = True
        window.track = Track("Spotify", "Song", "Singer", True, 30.0, 200.0)
        return window, window.island.music

    def test_there_is_no_music_page_inside_the_island_any_more(self):
        window, state = self.opened()
        self.assertFalse(hasattr(window.island, "show_page"))

    def test_buttons_press_the_media_keys(self):
        window, state = self.opened()
        with mock.patch("fairy.island_music.sysfast.press_media") as press:
            for name in ("next", "playpause", "previous"):
                state.press(name)
            self.assertEqual(
                sorted(c.args[0] for c in press.call_args_list), ["next", "playpause", "previous"]
            )

    def test_lyrics_are_not_asked_for_unless_allowed(self):
        window, page = self.opened()
        asked = []
        page.lyrics.fetch = lambda *a: asked.append(a) or []
        window.store.set_preference("music_lyrics", "0")
        page.prefs_at = -10.0
        page.refresh()
        self.assertEqual(asked, [])
        window.store.set_preference("music_lyrics", "1")
        page.prefs_at = -10.0
        page.refresh()
        for _ in range(50):
            if asked:
                break
            self.app.processEvents()
            sleep(0.02)
        self.assertEqual(asked, [("Song", "Singer", 200.0)])

    def test_the_island_never_shows_the_lyric_only_the_song(self):
        window, page = self.opened()
        island = window.island
        island.show()
        page.lyrics.key = ("Song", "Singer")
        page.lyrics.lines = [(0.0, "first words"), (500.0, "later")]
        page.refresh()
        island.sync()
        self.assertNotIn("first words", island.status_text)
        self.assertNotIn("first words", island.summary.toolTip())
        # The pill keeps the name; the sound bars show the music and pointing at it names the song
        self.assertIn("Song", island.summary.toolTip())

    def test_the_music_chip_switches_the_box_on_and_off(self):
        window, page = self.opened()
        window.motion_enabled = False
        island = window.island
        island.show()
        island.expand(True)
        island.place(1.0)
        island.sync()
        self.assertTrue(island.q_music.isChecked())
        card = window.music_card
        page.prefs_at = 0.0
        card.check()
        self.assertTrue(card.isVisible())
        island.q_music.click()
        self.assertEqual(window.store.preference("music_card"), "0")
        self.assertFalse(island.q_music.isChecked())
        self.assertFalse(card.isVisible())
        island.q_music.click()
        self.assertEqual(window.store.preference("music_card"), "1")
        self.assertTrue(card.isVisible())


class CollapseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def opened(self):
        island = self.window().island
        island.show()
        island.expand(True)
        island.settle_motion()
        return island

    def test_an_empty_focused_prompt_does_not_pin_it_open_for_ever(self):
        from fairy import island as module

        island = self.opened()
        island.entry.setFocus()
        with (
            mock.patch.object(type(island), "hit", return_value=False),
            mock.patch.object(type(island), "isActiveWindow", return_value=True),
            mock.patch.object(module.QApplication, "focusWidget", return_value=island.entry),
        ):
            island.idle_since = module.monotonic()
            island.collapse_if_outside()
            self.assertTrue(island.expanded)  # Just left: a short grace to start typing
            island.idle_since = module.monotonic() - module.FOCUS_GRACE - 1
            island.collapse_if_outside()
            self.assertFalse(island.expanded)

    def test_a_half_written_message_keeps_it_open(self):
        from fairy import island as module

        island = self.opened()
        island.entry.setText("hello")
        island.idle_since = 0.0
        with (
            mock.patch.object(type(island), "hit", return_value=False),
            mock.patch.object(type(island), "isActiveWindow", return_value=True),
            mock.patch.object(module.QApplication, "focusWidget", return_value=island.entry),
        ):
            island.collapse_if_outside()
        self.assertTrue(island.expanded)

    def test_the_pointer_on_the_stop_bubble_does_not_open_the_island(self):
        from PySide6.QtCore import QPoint, QPointF

        island = self.window().island
        island.show()
        island.bud_radius = 15
        island.bud_center = QPointF(150, 22)
        island.bud_button.show()
        spot = island.mapToGlobal(QPoint(150, 22))
        self.assertTrue(island.over_bud(spot))
        self.assertFalse(island.over_bud(island.mapToGlobal(QPoint(10, 22))))
        island.bud_button.hide()
        self.assertFalse(island.over_bud(spot))


class CardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_words_spring_in_one_after_another(self):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QImage, QPainter

        card = self.window().music_card

        def ink(elapsed, left=0, right=330):
            image = QImage(330, 162, QImage.Format.Format_ARGB32)
            image.fill(0)
            painter = QPainter(image)
            card.pop_line(painter, "hello big world", QRectF(14, 20, 290, 34), elapsed, 3.0)
            painter.end()
            return sum(
                image.pixelColor(x, y).alpha()
                for x in range(left, right, 2)
                for y in range(0, 162, 2)
            )

        early, late = ink(0.4), ink(4.0)
        self.assertGreater(late, early)  # More words have popped in
        # The first word is lit while the last is still only a faint outline
        self.assertGreater(ink(0.5, 0, 165), 0)
        self.assertGreater(ink(4.0, 165, 330), ink(0.5, 165, 330) * 1.5)

    def test_a_long_line_gets_two_rows_and_keeps_every_word(self):
        card = self.window().music_card
        short, rows = card.layout("สั้น ๆ", 332)
        self.assertFalse(rows)
        words = "ต่อให้คืนนี้ไม่มีแสงดาวส่องลงมาที่เราสองคนก็จะเดินไปด้วยกันจนถึงเช้า"
        items, rows = card.layout(words, 332)
        from fairy.island_music import split_words

        self.assertTrue(rows)
        self.assertEqual(len(items), len(split_words(words)))
        self.assertEqual(len({centre.y() > 0 for _path, centre, _share in items}), 2)
        for path, _centre, _share in items:
            self.assertLessEqual(abs(path.boundingRect().center().x()), 166)

    def test_the_box_takes_the_colours_of_the_picture_and_is_lower_without_lyrics(self):
        from PySide6.QtCore import QBuffer, QIODevice
        from PySide6.QtGui import QColor, QImage

        from fairy.island_view import INK

        window = self.window()
        window.motion_enabled = False
        card = window.music_card
        self.assertEqual(card.tones[0], QColor(INK.accent))
        image = QImage(20, 20, QImage.Format.Format_RGB32)
        image.fill(QColor("#A00000"))
        data = QBuffer()
        data.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(data, "PNG")
        card.set_cover(("Song", "Singer"), bytes(data.data()))
        self.assertGreater(card.tones[0].red(), card.tones[0].blue())
        self.assertGreater(card.tones[0].lightness(), 120)  # Light enough for a dark sign on it
        card.set_cover(("Song", "Singer"), b"")  # Paused: Windows is not asked for the picture
        self.assertIsNotNone(card.cover)
        card.set_cover(("Other", "Singer"), b"")
        self.assertIsNone(card.cover)
        card.page.lyrics.lines = []
        card.fit_lyrics()
        low = card.height()
        card.page.lyrics.lines = [(0.0, "one")]
        card.fit_lyrics()
        self.assertEqual(card.height() - low, 34)

    def test_a_pause_keeps_the_lyrics(self):
        window = self.window()
        window.music_on = True
        state = window.island.music
        state.lyrics.fetch = lambda *_: [(0.0, "one")]
        window.track = Track("Spotify", "Song", "Singer", True, 30.0, 200.0)
        state.refresh()
        desktop.until(lambda: state.lyrics.lines)
        self.assertFalse(state.lyrics.busy)
        window.track = Track("Spotify", "Song", "Singer", False, 30.0, 200.0)
        state.refresh()
        self.assertTrue(state.lyrics.lines)
        window.track = None
        state.refresh()
        self.assertFalse(state.lyrics.lines)

    def test_the_words_of_a_line_are_timed_across_it(self):
        from fairy.island_music import line_timing, split_words

        lines = [(10.0, "one two three"), (20.0, "next")]
        self.assertEqual(line_timing(lines, 5.0)[0], "")
        words, elapsed, span = line_timing(lines, 12.0)
        self.assertEqual((words, elapsed), ("one two three", 2.0))
        self.assertAlmostEqual(span, 13 * 0.085 + 0.5)  # 13 characters
        self.assertLessEqual(
            line_timing([(0.0, "x" * 80), (4.0, "n")], 1.0)[2], 4.0 * 0.85
        )  # Never past the next line
        self.assertEqual(line_timing(lines, 30.0)[0], "next")
        self.assertEqual("".join(split_words("one two  three")), "one two  three")
        self.assertEqual([w.strip() for w in split_words("one two")], ["one", "two"])

    def test_the_box_pops_up_beside_the_island_when_music_plays_and_goes_when_it_stops(self):
        window = self.window()
        window.motion_enabled = False
        window.music_on = True
        window.track = Track("Spotify", "Song", "Singer", True, 30.0, 200.0)
        island, card = window.island, window.music_card
        island.show()
        card.page.prefs_at = 0.0
        card.check()
        self.assertTrue(card.isVisible())
        rect = island.frameGeometry()
        from fairy.music_card import PAD

        left, right, top = (
            card.x() + PAD,
            card.x() + card.width() - PAD,
            card.y() + PAD,
        )  # The box, without its margin
        beside = left >= rect.right() or right <= rect.left()
        self.assertTrue(beside or top >= rect.bottom())  # Never on top of the island
        window.track = Track("Spotify", "Song", "Singer", False, 30.0, 200.0)
        card.check()
        self.assertTrue(card.isVisible())  # A short linger so a pause does not make it flicker
        card.quiet_since -= 60
        card.check()
        self.assertFalse(card.isVisible())

    def test_it_stays_away_when_switched_off(self):
        window = self.window()
        window.motion_enabled = False
        window.music_on = True
        window.track = Track("Spotify", "Song", "Singer", True, 30.0, 200.0)
        window.island.show()
        window.store.set_preference("music_card", "0")
        window.music_card.page.prefs_at = -10.0
        window.music_card.page.refresh()
        window.music_card.check()
        self.assertFalse(window.music_card.isVisible())

    def test_the_wheel_nudges_the_lyrics_and_remembers_it(self):
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QWheelEvent

        window = self.window()
        card = window.music_card
        card.page.offset = 0.0

        def wheel(delta):
            card.wheelEvent(
                QWheelEvent(
                    QPointF(50, 50),
                    QPointF(50, 50),
                    QPoint(0, 0),
                    QPoint(0, delta),
                    Qt.MouseButton.NoButton,
                    Qt.KeyboardModifier.NoModifier,
                    Qt.ScrollPhase.NoScrollPhase,
                    False,
                )
            )

        wheel(240)  # Two notches up: lyrics earlier
        self.assertAlmostEqual(card.page.offset, 0.10)
        self.assertEqual(window.store.preference("music_lyrics_offset"), "100")
        wheel(-120 * 100)
        self.assertAlmostEqual(card.page.offset, -1.5)  # Kept within 1.5 s

    def test_the_box_can_be_dragged_away_and_double_click_brings_it_back(self):
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QMouseEvent

        window = self.window()
        window.motion_enabled = False
        window.music_on = True
        window.track = Track("S", "t", "a", True, 1.0, 100.0)
        window.island.show()
        card = window.music_card
        card.page.prefs_at = 0.0
        card.check()
        beside = card.pos()

        def send(kind, at):
            event = QMouseEvent(
                kind,
                QPointF(at),
                QPointF(at),
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
            {
                QMouseEvent.Type.MouseButtonPress: card.mousePressEvent,
                QMouseEvent.Type.MouseMove: card.mouseMoveEvent,
                QMouseEvent.Type.MouseButtonRelease: card.mouseReleaseEvent,
                QMouseEvent.Type.MouseButtonDblClick: card.mouseDoubleClickEvent,
            }[kind](event)

        start = card.mapToGlobal(QPoint(150, 100))
        send(QMouseEvent.Type.MouseButtonPress, start)
        send(QMouseEvent.Type.MouseMove, start + QPoint(-120, 60))
        send(QMouseEvent.Type.MouseButtonRelease, start + QPoint(-120, 60))
        self.assertNotEqual(card.pos(), beside)
        self.assertIsNotNone(card.free)
        self.assertTrue(window.store.preference("music_card_pos"))
        card.follow()  # The island moving does not pull it back
        self.assertEqual((card.x(), card.y()), card.free)
        send(QMouseEvent.Type.MouseButtonDblClick, QPoint(150, 100))
        self.assertIsNone(card.free)
        self.assertEqual(card.pos(), beside)
        self.assertEqual(window.store.preference("music_card_pos"), "")

    def test_the_box_folds_to_a_round_button_and_opens_again(self):
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QMouseEvent

        from fairy.music_card import PAD

        window = self.window()
        window.motion_enabled = False
        card = window.music_card
        open_width = card.width()

        def click(at):
            event = QMouseEvent(
                QMouseEvent.Type.MouseButtonPress,
                at,
                at,
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
            card.mousePressEvent(event)

        click(card.fold_rect().center() + QPointF(PAD, PAD))
        self.assertTrue(card.folded)
        self.assertLess(card.width(), open_width // 3 + 2 * PAD)
        self.assertEqual(window.store.preference("music_card_mini"), "1")
        click(QPointF(20, 20))
        card.mouseReleaseEvent(None)  # A click on the folded button opens it on release
        self.assertFalse(card.folded)
        self.assertEqual(card.width(), open_width)
        self.assertEqual(window.store.preference("music_card_mini"), "0")

    def test_a_fast_drag_trails_like_a_drop_and_settles_with_a_small_wobble(self):
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QMouseEvent

        window = self.window()
        window.motion_enabled = True
        window.music_on = True
        window.track = Track("S", "t", "a", True, 1.0, 100.0)
        window.island.show()
        card = window.music_card
        card.page.prefs_at = 0.0
        card.check()
        card.glide.stop()
        card.slide = 1.0
        card.follow()

        def send(kind, at):
            event = QMouseEvent(
                kind,
                QPointF(at),
                QPointF(at),
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
            {
                QMouseEvent.Type.MouseButtonPress: card.mousePressEvent,
                QMouseEvent.Type.MouseMove: card.mouseMoveEvent,
                QMouseEvent.Type.MouseButtonRelease: card.mouseReleaseEvent,
            }[kind](event)

        start = card.mapToGlobal(QPoint(150, 100))
        far = start + QPoint(-200, 0)
        send(QMouseEvent.Type.MouseButtonPress, start)
        send(QMouseEvent.Type.MouseMove, far)
        self.assertTrue(card.liquid)
        self.assertGreater(
            card.x(), card.target[0]
        )  # It has not arrived yet: it trails behind the pointer
        send(QMouseEvent.Type.MouseButtonRelease, far)
        lowest, speeds = card.x(), []
        for _ in range(400):
            if not card.liquid:
                break
            card.liquid_step(0.016)
            lowest = min(lowest, card.x())
            speeds.append(hypot(*card.vel))
        self.assertFalse(card.liquid)
        self.assertEqual(card.x(), round(card.target[0]))
        self.assertGreater(max(speeds), 400)  # It really moved fast, so it stretched
        self.assertLess(lowest, card.target[0])  # A little overshoot, then back: the wobble


class WindowDragTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_the_window_trails_the_pointer_and_settles_on_it(self):
        from PySide6.QtCore import QPoint

        from fairy.liquid_drag import LiquidMover

        window = self.window()
        window.move(200, 200)
        mover = LiquidMover(window)
        mover.begin(QPoint(300, 210))
        mover.drag(QPoint(500, 310))
        mover.step(0.016)
        self.assertEqual(
            (window.x(), window.y()), (400, 300)
        )  # The real window is already under the pointer...
        self.assertEqual(window.windowOpacity(), 0.0)  # ...unseen, while its picture is on the way
        ghost = mover.ghost
        self.assertTrue(ghost.isVisible())
        self.assertTrue(200 < ghost.x() + 90 < 400)
        mover.end()
        for _ in range(900):
            if not mover.timer.isActive():
                break
            mover.step(0.016)
        self.assertFalse(mover.timer.isActive())
        self.assertFalse(ghost.isVisible())
        self.assertEqual(window.windowOpacity(), 1.0)
        self.assertEqual((window.x(), window.y()), (400, 300))

    def test_the_title_bar_uses_the_system_move_when_the_setting_is_off_or_maximized(self):
        from fairy.widgets import TitleBar

        window = self.window()
        window.motion_enabled = True
        bar = TitleBar(window)
        self.assertIsNotNone(bar.liquid())
        window.store.set_preference("liquid_window", "0")
        self.assertIsNone(bar.liquid())
        window.store.set_preference("liquid_window", "1")
        window.motion_enabled = False
        self.assertIsNone(bar.liquid())


class ControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_times_can_be_typed_in_several_ways(self):
        from fairy.island_music import parse_time

        for text, seconds in (
            ("1:30", 90),
            ("90", 90),
            ("1m30", 90),
            ("90s", 90),
            ("1:02:03", 3723),
            ("0:05", 5),
        ):
            self.assertEqual(parse_time(text), seconds, text)
        for bad in ("", "abc", "-5", "1:2:3:4", "1:-5"):
            self.assertIsNone(parse_time(bad), bad)

    def opened(self):
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QMouseEvent

        from fairy.music_card import PAD

        window = self.window()
        window.motion_enabled = False
        window.music_on = True
        window.media.newest = None
        window.track = Track("Spotify", "Song", "Singer", True, 30.0, 200.0)
        card = window.music_card

        def mouse(kind, point):
            at = QPointF(point) + QPointF(PAD, PAD)
            event = QMouseEvent(
                kind,
                at,
                at,
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
            {
                QMouseEvent.Type.MouseButtonPress: card.mousePressEvent,
                QMouseEvent.Type.MouseMove: card.mouseMoveEvent,
                QMouseEvent.Type.MouseButtonRelease: card.mouseReleaseEvent,
            }[kind](event)

        return window, card, mouse

    def test_the_volume_slider_sets_the_players_own_volume(self):
        from PySide6.QtGui import QMouseEvent

        window, card, mouse = self.opened()
        card.volume_open = 1.0
        rail = card.volume_rect().adjusted(6, 0, -6, 0)
        y = rail.center().y()
        with mock.patch("fairy.island_music.threading.Thread") as thread:
            mouse(QMouseEvent.Type.MouseButtonPress, QPointF(rail.left() + rail.width() * 0.25, y))
            self.assertAlmostEqual(card.page.level, 0.25, places=2)
            mouse(QMouseEvent.Type.MouseMove, QPointF(rail.left() + rail.width() * 0.8, y))
            self.assertAlmostEqual(card.page.level, 0.8, places=2)
            mouse(QMouseEvent.Type.MouseButtonRelease, QPointF(rail.right(), y))
            self.assertTrue(thread.called)
        with mock.patch("fairy.island_music.sysfast.set_app_volume") as setter:
            card.page.wanted_level = 0.8
            card.page.run_volume("Spotify")
            setter.assert_called_once_with("Spotify", 80)

    def test_the_slider_folds_back_to_the_speaker_when_unused(self):
        window, card, mouse = self.opened()
        card.volume_open = 1.0
        card.volume_until = 0.0
        card.hover = None
        for _ in range(80):
            card.glide_volume()
        self.assertEqual(card.volume_open, 0.0)
        card.hover = "volume"
        for _ in range(80):
            card.glide_volume()
        self.assertEqual(card.volume_open, 1.0)

    def test_the_speaker_icon_mutes_and_restores(self):
        from PySide6.QtGui import QMouseEvent

        window, card, mouse = self.opened()
        card.page.level = 0.7
        with mock.patch("fairy.island_music.threading.Thread"):
            mouse(QMouseEvent.Type.MouseButtonPress, card.volume_icon_rect().center())
            mouse(QMouseEvent.Type.MouseButtonRelease, card.volume_icon_rect().center())
            self.assertEqual(card.page.level, 0.0)
            mouse(QMouseEvent.Type.MouseButtonPress, card.volume_icon_rect().center())
            self.assertAlmostEqual(card.page.level, 0.7)

    def test_clicking_the_progress_line_jumps_to_that_minute(self):
        from PySide6.QtGui import QMouseEvent

        window, card, mouse = self.opened()
        rail = card.rail_rect()
        with mock.patch("fairy.island_music.threading.Thread") as thread:
            mouse(QMouseEvent.Type.MouseButtonPress, rail.center())
            self.assertAlmostEqual(card.scrub, 0.5, places=2)
            mouse(QMouseEvent.Type.MouseMove, rail.center() + QPointF(rail.width() / 4, 0))
            self.assertAlmostEqual(card.scrub, 0.75, places=2)
            mouse(QMouseEvent.Type.MouseButtonRelease, rail.center() + QPointF(rail.width() / 4, 0))
            self.assertIsNone(card.scrub)
            args = thread.call_args.kwargs["args"]
        self.assertEqual(args[0], "Spotify")
        self.assertAlmostEqual(args[1], 150.0, places=0)  # 75 % of 200 s
        self.assertAlmostEqual(window.media.newest.position, 150.0, places=0)  # Shown at once

    def test_typing_a_time_seeks_there_and_a_bad_one_says_so(self):
        window, card, mouse = self.opened()
        with (
            mock.patch("fairy.music_card.QInputDialog.getText", return_value=("2:05", True)),
            mock.patch("fairy.island_music.threading.Thread") as thread,
        ):
            card.ask_time()
            self.assertEqual(thread.call_args.kwargs["args"], ("Spotify", 125.0))
        with (
            mock.patch("fairy.music_card.QInputDialog.getText", return_value=("nonsense", True)),
            mock.patch("fairy.island_music.threading.Thread") as thread,
        ):
            card.ask_time()
            thread.assert_not_called()
        self.assertTrue(card.toast_text)

    def test_a_seek_past_the_end_stays_inside_the_song(self):
        window, card, mouse = self.opened()
        with mock.patch("fairy.island_music.threading.Thread") as thread:
            card.page.seek(9999)
        self.assertEqual(thread.call_args.kwargs["args"], ("Spotify", 200.0))


if __name__ == "__main__":
    unittest.main()
