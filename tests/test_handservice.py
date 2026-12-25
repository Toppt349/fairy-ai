import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication

from fairy import routing
from fairy.camera import handcontrol as hc
from fairy.camera.mouse import DesktopArea, DryRunMouse
from fairy.displays import Display
from tests import test_desktop as desktop
from tests.test_handcontrol import POINT, shape, swipe_hand

PALM = ("index", "middle", "ring", "pinky")


class Hotkey:
    """Stands in for the global key so a test never takes it from the user's machine."""

    spec = ""

    def register(self, spec):
        self.spec = spec
        return True

    def unregister(self):
        self.spec = ""


class Service(unittest.TestCase):
    """Hand control as the window runs it, with a pretend camera and a mouse that only remembers."""

    @classmethod
    def setUpClass(cls):
        # Not DesktopTests.setUpClass: setting the style again while the desktop suite's windows still exist
        # hangs when both run in one process.
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def armed(self):
        window = self.window()
        camera, hands = window.camera, window.camera.hands
        camera.state = "live"
        camera.vision.missing_for = lambda layer: []
        self.mouse = DryRunMouse()
        hands.mouse_factory = lambda dry: self.mouse
        hands.hotkey = Hotkey()
        hands.glide = False  # Moves go straight to the mouse here; the glide has its own test
        self.notes = []
        hands.note.connect(self.notes.append)
        self.assertTrue(hands.enable("ทดสอบ"))
        return window, hands

    def feed(self, hands, shapes, seconds):
        for _ in range(round(seconds * 30)):
            analysis = SimpleNamespace(stamp=time.monotonic(), hands=shapes)
            hands.on_result(analysis)

    def steady(self, hands):
        """Pictures 1/30 s apart on a made-up clock, so a test runs fast and the timing rules stay real."""
        clock = [1000.0]
        real = hands.controller.update

        def update(found, now):
            clock[0] += 1 / 30
            return real(found, clock[0])

        hands.controller.update = update

    def test_speeds_are_reckoned_from_when_the_picture_was_taken(self):
        _window, hands = self.armed()
        times = []
        hands.controller.update = lambda found, now: times.append(now) or []
        taken = time.monotonic() - 0.08
        hands.on_result(SimpleNamespace(stamp=taken, hands=[shape(POINT)]))
        self.assertEqual(times, [taken])

    def test_it_will_not_start_without_a_live_camera_and_says_why(self):
        window = self.window()
        hands = window.camera.hands
        notes = []
        hands.note.connect(notes.append)
        window.camera.state = "closed"
        self.assertFalse(hands.enable())
        self.assertFalse(hands.enabled)
        self.assertTrue(notes and "กล้อง" in notes[-1])

    def test_hud_uses_second_monitor_logical_coordinates_at_different_dpi(self):
        window = self.window()
        hands, hud = window.camera.hands, window.hand_hud
        primary = Display("main", 0, 0, 1920, 1080, True)
        secondary = Display("right", 1920, 0, 3840, 1080, False)
        hands.desktop = DesktopArea([primary, secondary])
        right = SimpleNamespace(
            name=lambda: "right",
            geometry=lambda: QRect(1920, 0, 1536, 864),
            devicePixelRatio=lambda: 1.25,
        )
        with patch.object(QApplication, "screens", return_value=[right]):
            screen, location = hud.locate(2880 / 3839, 540 / 1079)
        self.assertIs(screen, right)
        self.assertEqual((location.x(), location.y()), (2688, 432))

    def test_monitor_disconnect_pauses_and_releases_a_held_drag(self):
        _, hands = self.armed()
        hands.desktop = DesktopArea(
            [Display("main", 0, 0, 1920, 1080, True), Display("right", 1920, 0, 3840, 1080, False)]
        )
        self.steady(hands)
        hands.resume()
        self.feed(hands, [shape(POINT, pinch="index")], 0.7)
        self.assertTrue(hands.controller.held)
        self.assertTrue(self.mouse.left_down)
        with patch.object(
            DesktopArea, "current", return_value=DesktopArea(hands.desktop.displays[:1])
        ):
            hands.refresh_desktop()
        self.assertTrue(hands.controller.paused)
        self.assertFalse(self.mouse.left_down)
        self.assertEqual(len(hands.desktop.displays), 1)

    def test_click_mode_selection_is_saved_and_used_in_the_rehearsal(self):
        window, hands = self.armed()
        self.steady(hands)
        self.feed(hands, [shape(PALM)], 1.0)
        self.feed(hands, [shape(POINT, pinch="index")], 0.6)
        self.assertTrue(hands.controller.held)
        window.nav["vision"].click()
        page = window.vision_page
        select = page.hand_maps["left_click"]
        self.assertEqual(select.currentData(), "pinch")
        self.assertEqual(select.count(), 5)
        select.setCurrentIndex(select.findData("offhand"))
        select.activated.emit(select.currentIndex())
        self.assertEqual(hands.settings().action_for("left_click"), "offhand")
        self.assertEqual(window.camera.vision.profile, "control2")
        self.assertTrue(hands.controller.paused)
        self.assertFalse(hands.controller.held)
        self.assertFalse(page.hand_maps["two_hands"].isEnabled())
        self.assertIn("ซูม", page.hand_click_guide.text())
        hands.resume()
        point = shape(POINT)
        other = shape(POINT, at=(0.72, 0.4), label="Left")
        pinch = shape(POINT, at=(0.72, 0.4), label="Left", pinch="index")
        self.feed(hands, [point, other], 0.3)
        self.feed(hands, [pinch, point], 0.5)
        self.assertEqual([a.kind for a in self.mouse.log if a.kind == "click"], ["click"])
        hands.start_trial()
        self.assertIn(("click", hc.CLICK_GUIDE_TH["offhand"]), hands.trial.steps)
        self.assertNotIn("double", [key for key, _ in hands.trial.steps])
        hands.set_mapping("left_click", "bend")
        self.assertEqual(window.camera.vision.profile, "control")

    def test_dwell_click_at_15_fps_with_zoom_saved_and_missing_frames(self):
        window, hands = self.armed()
        hands.set_mapping("two_hands", "zoom")
        self.assertEqual(window.camera.vision.profile, "control2")

        hands.set_mapping("left_click", "dwell")
        self.assertEqual(window.camera.vision.profile, "control")
        hands.resume()
        controller = hands.controller
        seeded = controller.update
        clock = iter(1000 + frame / 15 for frame in range(45))
        controller.update = lambda found, _: seeded(found, next(clock))
        self.mouse.log.clear()
        for frame in range(32):
            noise = 0.006 if frame % 2 else -0.006
            found = [] if frame % 5 == 4 else [shape(POINT, at=(0.50 + noise, 0.40))]
            hands.on_result(SimpleNamespace(stamp=time.monotonic(), hands=found))
        self.assertEqual([a.kind for a in self.mouse.log if a.kind == "click"], ["click"])
        self.assertEqual(controller.settings.action_for("two_hands"), "zoom")
        hands.set_mapping("left_click", "pinch")
        self.assertEqual(window.camera.vision.profile, "control2")

    def test_side_swipe_setting_updates_the_trial_and_scrolls_at_15_fps(self):
        window, hands = self.armed()
        window.nav["vision"].click()
        select = window.vision_page.hand_maps["two_fingers"]
        self.assertEqual(select.currentData(), "scroll")
        select.setCurrentIndex(select.findData("side_swipe"))
        select.activated.emit(select.currentIndex())
        self.assertEqual(hands.settings().action_for("two_fingers"), "side_swipe")
        self.assertEqual(window.camera.vision.profile, "control")
        hands.start_trial()
        self.assertIn(("scroll", hc.SIDE_SWIPE_TH), hands.trial.steps)
        rehearsal = hands.coordinator.mouse
        rehearsal.record = True
        hands.resume()
        controller = hands.controller
        update = controller.update
        clock = iter(1000 + frame / 15 for frame in range(12))
        controller.update = lambda found, _: update(found, next(clock))
        for height in (0.50, 0.47, 0.44, 0.41, 0.39):
            hands.on_result(
                SimpleNamespace(stamp=time.monotonic(), hands=[swipe_hand((0.5, height))])
            )
        self.assertEqual(
            [a.amount for a in rehearsal.log if a.kind == "scroll"], [hc.SWIPE_NOTCHES]
        )
        self.assertFalse(any(a.kind == "scroll" for a in self.mouse.log))

    def test_dwell_double_click_reaches_the_mouse_and_guided_rehearsal(self):
        _, hands = self.armed()
        hands.set_mapping("left_click", "dwell")
        hands.start_trial()
        rehearsal = hands.coordinator.mouse
        rehearsal.record = True
        while hands.trial.current[0] != "double":
            hands.trial.advance(time.monotonic(), True)
        hands.resume()
        controller = hands.controller
        update = controller.update
        clock = iter(1000 + frame / 15 for frame in range(20))
        controller.update = lambda found, _: update(found, next(clock))
        point = [shape(POINT)]
        pinch = [shape(POINT, pinch="pinky")]
        for found in [point] * 6 + [pinch, []] + [pinch] * 5:
            hands.on_result(SimpleNamespace(stamp=time.monotonic(), hands=found))
        self.assertEqual([a.kind for a in rehearsal.log if "click" in a.kind], ["double_click"])
        self.assertFalse(any("click" in a.kind for a in self.mouse.log))
        self.assertEqual(hands.stats["double"], 1)
        self.assertEqual(hands.trial.current[0], "drag")

    def test_aim_setting_is_saved_and_behavior_follows_selected_palm(self):
        window, hands = self.armed()
        window.nav["vision"].click()
        select = window.vision_page.hand_maps["aim_point"]
        self.assertEqual(select.currentData(), "index")
        select.setCurrentIndex(select.findData("palm"))
        select.activated.emit(select.currentIndex())
        self.assertEqual(hands.settings().action_for("aim_point"), "palm")
        self.assertTrue(hands.controller.paused)
        hands.resume()
        sample = shape(POINT)
        self.feed(hands, [sample], 0.1)
        wrist, base = sample.points[0], sample.points[9]
        x, y = ((a + b) / 2 for a, b in zip(wrist, base))
        self.assertEqual(hands.controller.cursor, hands.controller.raw_point((x, y)))

    def test_palm_aim_double_pinch_delivers_two_clicks_at_one_position_at_15_fps(self):
        _, hands = self.armed()
        hands.set_mapping("aim_point", "palm")
        hands.set_mapping("two_hands", "zoom")
        hands.resume()
        other = shape(PALM, at=(0.74, 0.4), label="Left")
        controller = hands.controller
        update = controller.update
        clock = iter(1000 + frame / 15 for frame in range(32))
        controller.update = lambda found, _: update(found, next(clock))
        for x, pinch, frames in (
            (0.50, None, 6),
            (0.50, "index", 2),
            (0.51, None, 4),
            (0.51, "index", 2),
            (0.51, None, 3),
        ):
            found = [shape(POINT, at=(x, 0.4), pinch=pinch), other]
            for _ in range(frames):
                hands.on_result(SimpleNamespace(stamp=time.monotonic(), hands=found))
        clicks = [a for a in self.mouse.log if a.kind == "click"]
        self.assertEqual([a.count for a in clicks], [1, 2])
        self.assertEqual((clicks[0].x, clicks[0].y), (clicks[1].x, clicks[1].y))
        self.assertEqual(hands.stats["double"], 1)

    def test_it_starts_paused_dry_by_default_and_asks_for_the_quick_profile(self):
        window, hands = self.armed()
        self.assertTrue(hands.enabled)
        self.assertTrue(hands.controller.paused)
        self.assertFalse(
            hands.dry_run
        )  # It controls the real mouse once the user switched it on (still starts paused)
        self.assertEqual(hands.coordinator.owner, "hand")
        self.assertEqual(window.camera.vision.profile, "control")
        self.assertEqual(hands.hotkey.spec, "Ctrl+Alt+H")
        self.feed(hands, [shape(POINT)], 0.5)
        self.assertEqual(self.mouse.log, [])  # Paused: the pointing hand moves nothing
        hands.disable()
        self.assertNotEqual(window.camera.vision.profile, "control")
        self.assertEqual(hands.hotkey.spec, "")

    def test_a_palm_starts_it_and_the_hand_clicks_through_the_coordinator(self):
        window, hands = self.armed()
        self.steady(hands)
        self.feed(hands, [shape(PALM)], 1.0)
        self.assertFalse(hands.controller.paused)
        self.mouse.log.clear()
        self.feed(hands, [shape(POINT, at=(0.5, 0.4))], 0.6)
        self.assertTrue(any(a.kind == "move" for a in self.mouse.log))
        self.mouse.log.clear()
        self.feed(hands, [shape(POINT, pinch="index")], 0.2)
        self.feed(hands, [shape(POINT)], 0.2)
        self.assertEqual([a.kind for a in self.mouse.log if a.kind == "click"], ["click"])
        self.assertTrue(all(t >= 0 for t in (hands.worst_step, hands.step_time)))
        self.assertGreater(hands.steps, 10)

    def test_a_held_button_is_let_go_when_the_camera_goes_away(self):
        window, hands = self.armed()
        self.steady(hands)
        self.feed(hands, [shape(PALM)], 1.0)
        self.feed(hands, [shape(POINT, pinch="index")], hc.HOLD_TO_DRAG + 0.3)
        self.assertTrue(self.mouse.left_down)
        window.camera.set_state("closed")  # The camera was unplugged
        self.assertFalse(self.mouse.left_down)
        self.assertFalse(hands.enabled)
        self.assertEqual(hands.coordinator.owner, "none")

    def test_drag_setting_changes_release_the_mouse_and_require_resume(self):
        _, hands = self.armed()
        self.steady(hands)
        pinch = shape(POINT, pinch="index")
        changes = [
            ("steadiness", lambda: hands.set_smooth(0.9)),
            ("pinch ease", lambda: hands.set_pinch_ease(0.8)),
        ]
        if "drag" in hc.MAPPING_CHOICES:
            changes.append(("disable drag", lambda: hands.set_mapping("drag", "off")))
        for setting, change in changes:
            with self.subTest(setting=setting):
                hands.set_mapping("drag", "on")
                self.feed(hands, [shape(PALM)], 1.0)
                self.feed(hands, [pinch], hc.HOLD_TO_DRAG + 0.3)
                self.assertTrue(self.mouse.left_down)
                self.mouse.log.clear()

                change()

                self.assertFalse(self.mouse.left_down)
                self.assertTrue(hands.controller.paused)
                self.assertEqual([a.kind for a in self.mouse.log], ["up", "pause"])
                self.feed(hands, [pinch], hc.HOLD_TO_DRAG + 0.3)
                self.feed(hands, [shape(POINT)], 0.2)
                self.assertEqual([a.kind for a in self.mouse.log], ["up", "pause"])

    def test_drag_releases_once_if_camera_results_stop_arriving(self):
        _, hands = self.armed()
        hands.resume()
        controller = hands.controller
        pressed = [shape((), pinch="index")]
        since = time.monotonic() - hc.HOLD_TO_DRAG - 0.05
        hands.apply(controller.update(pressed, since))
        now = time.monotonic()
        hands.on_result(SimpleNamespace(stamp=now, hands=pressed))
        self.assertTrue(self.mouse.left_down)
        self.mouse.log.clear()
        elapsed = hc.LOST_AFTER + 0.02
        hands.last_hands_at -= elapsed
        controller.last_seen -= elapsed
        hands.glide_step()
        hands.glide_step()
        self.assertEqual([a.kind for a in self.mouse.log], ["up", "lost"])
        self.assertFalse(self.mouse.left_down)

    def test_curled_middle_contact_reaches_palm_aim_mouse_at_15_fps(self):
        _, hands = self.armed()
        hands.set_mapping("aim_point", "palm")
        hands.set_mapping("fist", "none")
        hands.set_pinch_ease(1.25)
        hands.resume()
        controller = hands.controller
        update = controller.update
        clock = iter(1000 + frame / 15 for frame in range(24))
        controller.update = lambda found, _: update(found, next(clock))
        relaxed, contact = [shape(())], [shape((), pinch="middle")]
        for found in [relaxed] * 5 + [contact] * 12 + [relaxed] * 3:
            hands.on_result(SimpleNamespace(stamp=time.monotonic(), hands=found))
        self.assertEqual(
            [a.kind for a in self.mouse.log if a.kind in ("right", "click", "down")], ["right"]
        )

    def test_ring_click_and_fist_drag_controls_reach_the_mouse_at_15_fps(self):
        window, hands = self.armed()
        window.nav["vision"].click()
        page = window.vision_page
        for key, value in (("pinch_middle", "ring_right"), ("drag", "fist")):
            select = page.hand_maps[key]
            select.setCurrentIndex(select.findData(value))
            select.activated.emit(select.currentIndex())
            self.assertEqual(hands.settings().action_for(key), value)
        self.assertFalse(page.hand_maps["fist"].isEnabled())
        hands.start_trial()
        steps = dict(hands.trial.steps)
        rehearsal = hands.coordinator.mouse
        rehearsal.record = True
        self.assertIn("นิ้วนาง", steps["right"])
        self.assertIn("กำมือ", steps["drag"])
        self.assertNotIn("pause", steps)
        hands.resume()
        controller = hands.controller
        update = controller.update
        clock = iter(1000 + frame / 15 for frame in range(30))
        controller.update = lambda found, _: update(found, next(clock))
        for pose, count in (
            (shape(POINT), 4),
            (shape((), pinch="ring"), 4),
            (shape(POINT), 3),
            (shape(()), 6),
            (shape((), at=(0.56, 0.4)), 3),
            (shape(POINT), 4),
        ):
            for _ in range(count):
                hands.on_result(SimpleNamespace(stamp=time.monotonic(), hands=[pose]))
        self.assertEqual(
            [a.kind for a in rehearsal.log if a.kind in ("right", "click", "down", "up")],
            ["right", "down", "up"],
        )
        self.assertFalse(any(a.kind in ("right", "click", "down") for a in self.mouse.log))

    def test_the_emergency_stop_releases_and_switches_everything_off(self):
        window, hands = self.armed()
        self.steady(hands)
        self.feed(hands, [shape(PALM)], 1.0)
        self.feed(hands, [shape(POINT, pinch="index")], hc.HOLD_TO_DRAG + 0.3)
        self.assertTrue(self.mouse.left_down)
        hands.emergency_stop()
        self.assertFalse(self.mouse.left_down)
        self.assertFalse(hands.enabled)
        self.assertEqual(hands.coordinator.owner, "none")
        self.assertEqual(hands.hotkey.spec, "")
        before = len(self.mouse.log)
        self.feed(hands, [shape(POINT)], 0.3)
        self.assertEqual(len(self.mouse.log), before)  # Nothing acts after the stop

    def test_windows_mcp_and_the_hand_never_hold_the_mouse_together(self):
        window, hands = self.armed()
        self.steady(hands)
        self.feed(hands, [shape(PALM)], 1.0)
        self.feed(hands, [shape(POINT, pinch="index")], hc.HOLD_TO_DRAG + 0.3)
        self.assertTrue(self.mouse.left_down)
        hands.mcp_begin()  # Fairy's own screen control starts
        self.assertFalse(self.mouse.left_down)
        self.assertTrue(hands.controller.paused)
        self.assertEqual(hands.coordinator.owner, "mcp")
        self.mouse.log.clear()
        self.feed(
            hands, [shape(PALM)], 1.0
        )  # An open palm cannot take the mouse back from Windows-MCP
        self.feed(hands, [shape(POINT)], 0.3)
        self.assertEqual([a for a in self.mouse.log if a.kind == "move"], [])
        hands.mcp_end()
        self.assertEqual(hands.coordinator.owner, "none")
        self.assertTrue(hands.controller.paused)  # It does not jump back by itself
        self.feed(hands, [shape(PALM)], 1.0)  # Only the user's open palm brings it back
        self.assertFalse(hands.controller.paused)
        self.assertEqual(hands.coordinator.owner, "hand")

    def test_the_window_hands_the_mouse_over_while_a_screen_task_runs(self):
        window, hands = self.armed()
        window.worker = SimpleNamespace(desktop=object(), desktop_paused=False)
        hands.mcp_begin()
        self.assertEqual(hands.coordinator.owner, "mcp")
        window.worker = None
        window.request_finished()
        self.assertEqual(hands.coordinator.owner, "none")

    def test_sensitivity_zone_mapping_and_dry_run_are_remembered(self):
        window, hands = self.armed()
        self.assertEqual(hands.adjust_sensitivity(0.5), 1.5)
        self.assertEqual(hands.controller.settings.sensitivity, 1.5)
        hands.set_mapping("pinch", "right")
        self.assertEqual(hands.controller.settings.action_for("pinch"), "right")
        hands.set_mapping("pinch", "bogus")  # Not one of the choices: ignored
        self.assertEqual(hands.controller.settings.action_for("pinch"), "right")
        self.assertEqual(self.window().store.preference("hand_sensitivity"), "1.5")
        hands.set_dry_run(True)
        self.assertTrue(hands.dry_run)
        self.assertTrue(hands.controller.paused)  # Changing the mode pauses first

    def test_the_sliders_set_the_movement_sensitivity_and_the_steadiness(self):
        window, hands = self.armed()
        page = window.vision_page
        page.fill_hands()
        self.assertEqual(page.hand_sensitivity.value(), 100)  # The standard distance
        page.hand_sensitivity.setValue(
            50
        )  # The user drags to half the distance: the cursor goes twice as far
        self.assertEqual(hands.controller.settings.sensitivity, 2.0)
        self.assertEqual(window.store.preference("hand_sensitivity"), "2.0")
        self.assertIn("50%", page.hand_sensitivity_value.text())
        page.hand_smooth.setValue(100)
        settings = hands.controller.settings
        self.assertEqual(settings.smooth, 1.0)
        quick, steady = hc.ControlSettings(smooth=0.0), hc.ControlSettings(smooth=1.0)
        self.assertGreater(quick.cutoff(), steady.cutoff())  # Quick follows more
        self.assertLess(quick.dead_zone(), steady.dead_zone())
        self.assertLess(quick.glide(), steady.glide())
        self.assertEqual(page.hand_smooth_value.text(), "นิ่ง")
        window.run_hand_command("faster")  # The voice command moves the slider too
        page.fill_hands()
        self.assertEqual(page.hand_sensitivity.value(), 44)  # 100 / 2.25

    def test_calibration_fits_the_zone_to_the_reach_of_the_hand(self):
        window, hands = self.armed()
        hands.calibrate()
        self.assertTrue(hands.calibrating_until)
        for step in range(40):
            point = (0.2 + 0.6 * (step / 39), 0.2 + 0.4 * (step / 39))
            hands.on_result(SimpleNamespace(stamp=time.monotonic(), hands=[shape(POINT, at=point)]))
        hands.calibrating_until = time.monotonic() - 1
        hands.on_result(SimpleNamespace(stamp=time.monotonic(), hands=[shape(POINT)]))
        x0, y0, x1, y1 = hands.controller.settings.zone
        self.assertAlmostEqual(x0, 0.18, delta=0.03)
        self.assertAlmostEqual(x1, 0.82, delta=0.03)
        hands.reset_zone()
        self.assertEqual(hands.controller.settings.zone, hc.ControlSettings().zone)

    def test_voice_and_chat_commands(self):
        cases = {
            "Fairy เปิดโหมดควบคุมด้วยมือ": "on",
            "เปิดโหมดควบคุมด้วยมือ": "on",
            "Fairy ปิดโหมดควบคุมมือ": "off",
            "Fairy เพิ่มความไวเมาส์": "faster",
            "ลดความไวเมาส์": "slower",
            "Fairy หยุดควบคุมหน้าจอ": "stop_screen",
            "ควบคุมด้วยมือ": "on",
            "Fairy โหมดควบคุมมือ": "on",
            "ใช้มือควบคุม": "on",
            "ควบคุมหน้าจอ": "",
            "เปิดกล้อง": "",
            "เปิด Notepad แล้วพิมพ์สวัสดี": "",
        }
        for text, expected in cases.items():
            self.assertEqual(routing.hand_command(text), expected, text)
        window, hands = self.armed()
        self.assertIn("1.25", window.run_hand_command("faster"))
        self.assertIn("1 เท่า", window.run_hand_command("slower"))
        self.assertIn("ปิดโหมดควบคุมด้วยมือแล้ว", window.run_hand_command("stop_screen"))
        self.assertFalse(hands.enabled)
        self.assertIn("ต้องเปิด", window.run_hand_command("faster"))
        # Switching on by voice only arms it, paused.
        self.assertIn("หยุดชั่วคราว", window.run_hand_command("on"))
        self.assertTrue(hands.controller.paused)

    def test_the_cursor_glides_toward_the_newest_position_and_stops_there(self):
        window, hands = self.armed()
        hands.glide = True
        self.steady(hands)
        self.feed(hands, [shape(PALM)], 1.0)
        self.mouse.log.clear()
        hands.shown = hands.target = None  # (the open palm already moved it)
        self.feed(hands, [shape(POINT, at=(0.4, 0.4))], 0.4)
        before = len(self.mouse.log)
        self.assertGreaterEqual(before, 1)  # The first position goes out at once
        self.feed(hands, [shape(POINT, at=(0.6, 0.5))], 0.3)
        target = hands.target
        self.assertIsNotNone(target)
        sent = [(a.x, a.y) for a in self.mouse.log if a.kind == "move"]
        initial_distance = abs(hands.shown[0] - target[0])
        hands.glide_clock = 2000.0
        for tick in range(1, 21):
            with patch(
                "fairy.camera.handservice.time.monotonic", return_value=2000.0 + tick * 0.012
            ):
                hands.glide_step()
        last = [(a.x, a.y) for a in self.mouse.log if a.kind == "move"][-1]
        self.assertAlmostEqual(last[0], target[0], delta=0.002)
        self.assertIsNone(hands.target)
        steps = [a for a in self.mouse.log if a.kind == "move"][len(sent) :]
        self.assertGreater(len(steps), 1)  # It moves immediately and eases in, without teleporting.
        self.assertLess(abs(steps[0].x - target[0]), initial_distance)
        self.assertGreater(abs(steps[0].x - target[0]), 0.0)
        # A click ends the glide where the click is.
        hands.target = (0.9, 0.9)
        hands.apply([hc.Action("click", 0.2, 0.2)])
        self.assertIsNone(hands.target)

    def test_a_missed_picture_or_two_does_not_stall_the_hand_but_a_real_loss_still_counts(self):
        window, hands = self.armed()
        self.steady(hands)
        self.feed(hands, [shape(PALM)], 1.0)
        self.feed(hands, [shape(POINT, at=(0.5, 0.4))], 0.5)
        hands.on_result(
            SimpleNamespace(stamp=time.monotonic(), hands=[])
        )  # The detector missed one picture
        self.assertEqual(hands.view, shape(POINT, at=(0.5, 0.4)).points)  # Still drawn where it was
        self.assertNotEqual(hands.controller.state, "lost")
        hands.last_hands_at -= 1.0  # Now it has been gone for long
        for _ in range(15):
            hands.on_result(SimpleNamespace(stamp=time.monotonic(), hands=[]))
        self.assertEqual(hands.controller.state, "lost")
        self.assertIsNone(hands.view)

    def test_the_guided_check_follows_the_real_actions_and_saves_its_result(self):
        import json
        import tempfile
        from pathlib import Path

        window, hands = self.armed()
        with tempfile.TemporaryDirectory() as folder:
            window.camera.folder = Path(folder)
            hands.start_trial()
            self.assertTrue(hands.controller.paused)  # The first step is the open palm
            self.assertIn("1/9", hands.prompt)
            act = hc.Action
            seen = []
            hands.prompt_changed.connect(seen.append)
            for action in (
                act("resume"),
                *[act("move", 0.1 + 0.02 * i, 0.5) for i in range(20)],
                act("click", 0.3, 0.5, count=1),
                act("click", 0.3, 0.5, count=2),
                act("down", 0.3, 0.5),
                act("up", 0.4, 0.5),
            ):
                hands.count(action)
            hands.trial_progress()
            self.assertIn("7/9", hands.prompt)  # Through the double click, press and drop
            hands.count(act("click", 0.5, 0.5))  # A click nobody asked for now
            self.assertEqual(hands.trial.stray, 1)
            hands.trial.step_started -= 99  # The right click never happens: skipped after a while
            hands.trial.tick(hands.trial.step_started + 100)
            hands.count(act("scroll", 0.5, 0.5, amount=1.0))
            hands.count(act("pause"))
            hands.trial_progress()
            self.assertIsNone(hands.trial)
            self.assertEqual(hands.prompt, "")
            record = json.loads(
                (Path(folder) / "hand_trials.jsonl").read_text("utf-8").splitlines()[-1]
            )
            outcomes = {r["step"]: r["ok"] for r in record["steps"]}
            self.assertTrue(outcomes["click"] and outcomes["double"] and outcomes["scroll"])
            self.assertFalse(outcomes["right"])
            self.assertEqual(record["stray_clicks"], 1)
            self.assertTrue(record["dry_run"])

    def test_live_inspection_reads_hand_metrics_without_enabling_real_mouse_or_saving_layers(self):
        window = self.window()
        page = window.vision_page
        camera, hands = window.camera, window.camera.hands
        window.nav["vision"].click()
        self.assertFalse(page.inspect_button.isEnabled())
        camera.state = "live"
        camera.vision.missing_for = lambda layer: []
        page.on_state("live")
        hands.hotkey = Hotkey()
        with patch.object(hands, "mouse_factory", side_effect=AssertionError("live adapter")):
            page.inspect_button.click()
        self.assertIsInstance(hands.coordinator.mouse, DryRunMouse)
        self.assertFalse(hands.dry_run)
        self.assertEqual(hands.store.preference("vision_hands", "0"), "0")
        hand = shape(POINT, pinch="ring")
        hand.world_points = tuple((x, y, 0.0) for x, y in hand.points)
        self.feed(hands, [hand], 0.1)
        hands.count(hc.Action("right"))
        hands.glide_step()
        self.assertIn("กำลังตามมือ", page.inspect_status.text())
        self.assertIn("ท่าล่าสุด คลิกขวา", page.inspect_status.text())
        self.assertIn("มุมฝ่ามือประมาณ 0°", page.inspect_orientation.text())
        self.assertIn("นาง 0.", page.inspect_metrics.text())
        window.t.language = "en"
        page.fill_inspection()
        self.assertIn("Ring", page.inspect_metrics.text())
        self.assertIn("Last action Right click", page.inspect_status.text())

        page.inspect_button.click()
        self.assertIsNone(hands.inspection)
        self.assertTrue(page.inspect_card.isHidden())
        self.assertFalse(hands.enabled)
        self.assertNotIn("hands", camera.vision.layers())

    def test_inspection_releases_a_live_drag_and_keeps_output_simulated_until_stop(self):
        _, hands = self.armed()
        hands.resume()
        self.steady(hands)
        self.feed(hands, [shape(POINT)], 0.5)
        self.feed(hands, [shape(POINT, pinch="index")], hc.HOLD_TO_DRAG + 0.4)
        self.assertTrue(self.mouse.left_down)
        self.mouse.log.clear()

        self.assertTrue(hands.start_inspection())
        self.assertFalse(self.mouse.left_down)
        self.assertEqual([action.kind for action in self.mouse.log], ["up", "pause"])
        rehearsal = hands.coordinator.mouse
        hands.set_dry_run(False)
        self.assertIs(hands.coordinator.mouse, rehearsal)
        hands.apply([hc.Action("move", 0.5, 0.6), hc.Action("right")])
        self.assertEqual([action.kind for action in self.mouse.log], ["up", "pause"])
        self.assertEqual(rehearsal.log, [])
        hands.on_camera("closed")
        self.assertFalse(hands.enabled)
        self.assertIsNone(hands.inspection)
        self.assertFalse(hands.dry_run)

    def test_island_can_start_when_automatic_palm_resume_is_disabled(self):
        window, hands = self.armed()
        hands.set_mapping("palm", "none")
        hands.set_mapping("aim_point", "palm")
        hands.set_mapping("drag", "fist")
        hands.set_mapping("two_hands", "zoom")
        self.steady(hands)
        self.feed(hands, [shape(PALM)], 1.0)
        self.assertTrue(hands.controller.paused)
        self.assertIn("กดเริ่มต่อ", window.vision_page.hand_status.text())
        self.assertNotIn("แบมือค้าง", window.vision_page.hand_status.text())
        window.island.q_hand.click()
        self.assertFalse(hands.controller.paused)
        self.feed(hands, [shape(PALM, at=(0.56, 0.4))], 0.25)
        self.assertTrue(any(action.kind == "move" for action in self.mouse.log))
        window.island.q_hand.click()
        self.assertFalse(hands.enabled)

    def test_the_island_chip_the_hud_and_the_page_follow_it(self):
        window, hands = self.armed()
        island = window.island
        island.clear_notice()  # The note about the camera speed is gone
        self.assertTrue(island.q_hand.isChecked())
        self.assertIn("มือ", island.status_text)
        hands.resume()
        window.hand_hud.sync()
        self.assertTrue(window.hand_hud.isVisible())
        window.hand_hud.fade.snap(1.0)
        hands.view = shape(POINT).points
        self.assertFalse(window.hand_hud.grab().isNull())
        window.hand_hud.glide_view(0.1)  # What the display timer does each tick
        self.assertIsNotNone(window.hand_hud.skeleton())
        window.vision_page.fill_hands()
        self.assertTrue(window.vision_page.hand_toggle.isChecked())
        self.assertTrue(window.vision_page.hand_pause.isEnabled())
        window.toggle_hand_control()  # On the island, the same chip is the stop
        self.assertFalse(hands.enabled)
        window.hand_hud.sync()
        window.hand_hud.fade.snap(0.0)
        window.hand_hud.sync()
        self.assertFalse(window.hand_hud.isVisible())
        island.sync()
        self.assertFalse(island.q_hand.isChecked())


if __name__ == "__main__":
    unittest.main()
