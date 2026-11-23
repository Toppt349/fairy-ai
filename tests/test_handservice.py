import time
import unittest
from types import SimpleNamespace

from PySide6.QtWidgets import QApplication

from fairy import routing
from fairy.camera import handcontrol as hc
from fairy.camera.mouse import DryRunMouse
from tests import test_desktop as desktop
from tests.test_handcontrol import POINT, shape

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

    def test_it_will_not_start_without_a_live_camera_and_says_why(self):
        window = self.window()
        hands = window.camera.hands
        notes = []
        hands.note.connect(notes.append)
        window.camera.state = "closed"
        self.assertFalse(hands.enable())
        self.assertFalse(hands.enabled)
        self.assertTrue(notes and "กล้อง" in notes[-1])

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
        for _ in range(200):  # The timer's steps, run by hand
            hands.glide_clock -= 0.012
            hands.glide_step()
        last = [(a.x, a.y) for a in self.mouse.log if a.kind == "move"][-1]
        self.assertAlmostEqual(last[0], target[0], delta=0.002)
        self.assertIsNone(hands.target)
        steps = [a for a in self.mouse.log if a.kind == "move"][len(sent) :]
        self.assertGreater(len(steps), 5)  # It went there in many small steps, not one jump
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
            self.assertFalse(record["dry_run"])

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
