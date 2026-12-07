import time
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from fairy import ar_screen
from fairy.camera import holo, holo_windows
from fairy.screen_ask import WindowTarget
from tests import test_desktop as desktop
from tests import test_mind_app

SIZE = (1000.0, 600.0)
CHROME = WindowTarget(11, 4001, "New Tab - Google Chrome")
NOTES = WindowTarget(12, 4002, "notes.txt - Notepad")


def card():
    return holo.WindowCard(
        "window", "Notes", 0.5, 0.5, w=452, h=300, target=NOTES, where=(100, 200, 1100, 800)
    )


class TapTests(unittest.TestCase):
    def test_a_short_pinch_that_did_not_travel_is_a_tap(self):
        panels = [card()]
        g = holo.Grabber()
        g.step(500, 300, True, panels, SIZE, now=10.0)
        g.step(503, 301, True, panels, SIZE, now=10.1)
        g.step(0, 0, False, panels, SIZE, now=10.2)
        self.assertIs(g.tap[0], panels[0])
        self.assertEqual(g.tap[1:], (503, 301))

    def test_a_carry_or_a_long_hold_is_not_a_tap(self):
        panels = [card()]
        g = holo.Grabber()
        g.step(500, 300, True, panels, SIZE, now=10.0)
        g.step(700, 300, True, panels, SIZE, now=10.1)
        g.step(0, 0, False, panels, SIZE, now=10.2)
        self.assertIsNone(g.tap)
        g.step(700, 300, True, panels, SIZE, now=11.0)
        g.step(0, 0, False, panels, SIZE, now=11.9)
        self.assertIsNone(g.tap)

    def test_a_card_maps_a_point_to_the_screen_and_scale_grows_the_content(self):
        c = card()
        box = c.content(SIZE)
        self.assertEqual(c.screen_point(SIZE, box.left(), box.top()), (100, 200))
        self.assertEqual(c.screen_point(SIZE, box.right(), box.bottom()), (1100, 800))
        self.assertIsNone(c.screen_point(SIZE, 1, 1))
        c.scale = 2.0
        self.assertGreater(c.content(SIZE).width(), box.width())
        self.assertEqual(holo.clamp_scale(9), 2.5)
        self.assertEqual(holo.clamp_scale(0.01), 0.4)


class FindTests(unittest.TestCase):
    def test_a_program_name_finds_its_window_and_others_are_not_guessed(self):
        self.assertIs(holo_windows.find_window("chrome", [NOTES, CHROME]), CHROME)
        self.assertIsNone(holo_windows.find_window("photoshop", [NOTES, CHROME]))

    def test_fairy_secret_and_taken_windows_are_skipped(self):
        windows = [WindowTarget(1, 1, "Fairy AI"), WindowTarget(2, 2, "Bank รหัสผ่าน"), CHROME]
        self.assertIs(holo_windows.find_window("", windows), CHROME)
        self.assertIsNone(holo_windows.find_window("", windows, skip={CHROME.handle}))

    def test_words(self):
        self.assertEqual(ar_screen.command("ดึง Chrome ขึ้นโฮโลแกรม"), ("holo_window", "Chrome"))
        self.assertEqual(
            ar_screen.command("เอา Notepad มาลอยในโฮโลแกรม"), ("holo_window", "Notepad")
        )
        self.assertEqual(ar_screen.command("float Chrome in hologram"), ("holo_window", "Chrome"))
        self.assertIsNone(ar_screen.command("ดึงเงินออกมา"))


class Control:
    def __init__(self, name, box, pressable=True):
        self.Name, self.box, self.pressable, self.log = name, box, pressable, []

    def GetInvokePattern(self):
        return NS(Invoke=lambda: self.log.append("invoke")) if self.pressable else None


def rows(*items):
    return [(c, *c.box) for c in items]


class PressTests(unittest.TestCase):
    def test_the_smallest_named_control_under_the_point_is_pressed(self):
        save = Control("Save", (10, 10, 90, 40))
        self.assertEqual(
            holo_windows.invoke_at(
                1, 50, 20, None, rows(Control("Toolbar", (0, 0, 400, 100), False), save)
            ),
            "ok",
        )
        self.assertEqual(save.log, ["invoke"])

    def test_risky_names_are_refused_and_nothing_is_pressed(self):
        for name in ("Delete", "Password"):
            button = Control(name, (0, 0, 80, 30))
            self.assertIn(
                holo_windows.invoke_at(1, 5, 5, None, rows(button)), ("risky", "none"), name
            )
            self.assertEqual(button.log, [], name)

    def test_nothing_there_or_nothing_pressable_says_none(self):
        self.assertEqual(
            holo_windows.invoke_at(1, 500, 500, None, rows(Control("Save", (0, 0, 80, 30)))), "none"
        )
        self.assertEqual(
            holo_windows.invoke_at(1, 5, 5, None, rows(Control("Label", (0, 0, 80, 30), False))),
            "none",
        )


class InTheApp_(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model
    ready = test_mind_app.InTheApp.ready

    def view(self, window):
        window.camera.state = "live"
        patches = [
            patch.object(window.camera.vision, "missing_for", return_value=[]),
            patch.object(window.camera.vision, "set_layer"),
            patch.object(
                holo.HoloView, "showFullScreen", lambda self: self.resize(1000, 600) or self.show()
            ),
            patch("fairy.screen_ask.window_targets", return_value=[NOTES, CHROME]),
            patch.object(holo.ShotWorker, "run", lambda self: None),  # No real window is painted
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.assertTrue(window.open_holo())
        return window.holo

    def test_consent_then_a_card_then_a_picture_then_a_tap_presses_and_the_cross_closes(self):
        window = self.ready()
        view = self.view(window)
        with patch.object(window, "confirm", return_value=False):
            self.assertFalse(view.add_window("chrome"))
        self.assertEqual(view.cards(), [])
        with patch.object(window, "confirm", return_value=True):
            self.assertTrue(view.add_window("chrome"))
        self.assertEqual(self.store.preference("holo_windows_on", "0"), "1")
        c = view.cards()[0]
        self.assertIs(c.target, CHROME)
        image = QImage(800, 400, QImage.Format.Format_RGB32)
        image.fill(QColor("#223344"))
        view.on_shot(c, c.worker, image, (0, 0, 800, 400))
        self.assertAlmostEqual(c.h, (452 - 12) * 0.5 + 38)
        view.grab()
        pressed = []

        def fake_worker(handle, x, y):
            pressed.append((handle, x, y))
            return NS(done=NS(connect=lambda f: None))

        with (
            patch.object(holo, "InvokeWorker", fake_worker),
            patch.object(holo, "run_worker", lambda w: None),
        ):
            box = c.content(view.size_pair())
            view.on_tap(c, box.center().x(), box.center().y())
        self.assertEqual(pressed, [(CHROME.handle, 400.0, 200.0)])
        centre = c.close_box(view.size_pair()).center()
        view.on_tap(c, centre.x(), centre.y())
        self.assertEqual(view.cards(), [])
        view.close()

    def test_two_pinching_hands_scale_the_carried_card_and_it_is_clamped(self):
        window = self.ready()
        view = self.view(window)
        with patch.object(window, "confirm", return_value=True):
            view.add_window("chrome")
        c = view.cards()[0]

        def hand(x, y):
            return NS(points=[(x, y, 0.0)] * 21, pinching=True, stable=None)

        view.on_result(NS(hands=[hand(0.45, 0.55), hand(0.55, 0.55)], objects=[]))
        self.assertIs(view.grabber.panel, c)
        view.on_result(NS(hands=[hand(0.35, 0.55), hand(0.65, 0.55)], objects=[]))
        self.assertAlmostEqual(c.scale, 2.5)  # three times as far apart, clamped
        view.on_result(NS(hands=[hand(0.499, 0.55), hand(0.501, 0.55)], objects=[]))
        self.assertGreaterEqual(c.scale, holo.MIN_SCALE)
        view.close()

    def test_a_window_that_is_gone_leaves_its_card_for_a_moment_then_it_goes(self):
        window = self.ready()
        view = self.view(window)
        with patch.object(window, "confirm", return_value=True):
            view.add_window("chrome")
        c = view.cards()[0]
        view.on_shot(c, c.worker, None, None)
        self.assertIsNotNone(c.gone_since)
        view.refresh_windows()
        self.assertEqual(len(view.cards()), 1)
        c.gone_since = time.monotonic() - holo_windows.GONE_SECONDS - 1
        view.refresh_windows()
        self.assertEqual(view.cards(), [])
        view.close()

    def test_at_most_four_cards_and_a_late_picture_after_closing_is_ignored(self):
        window = self.ready()
        view = self.view(window)
        windows = [WindowTarget(100 + n, 900 + n, f"App {n} window") for n in range(6)]
        with (
            patch.object(window, "confirm", return_value=True),
            patch("fairy.screen_ask.window_targets", return_value=windows),
        ):
            added = [view.add_window(f"App {n}") for n in range(6)]
        self.assertEqual(added.count(True), holo_windows.MAX_CARDS)
        c = view.cards()[0]
        worker = c.worker
        view.close()
        view.on_shot(
            c, worker, QImage(10, 10, QImage.Format.Format_RGB32), (0, 0, 10, 10)
        )  # No error after close


if __name__ == "__main__":
    unittest.main()
