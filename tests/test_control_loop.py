"""The loop around each step: where a point lands, what stops it, going round in circles, and the pictures kept of a job."""

import json
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image

from fairy.displays import Display
from fairy.freefall import drive as d
from fairy.freefall import local_vlm, profiles, session, trace
from fairy.freefall.core.act.mapping import Mapping
from fairy.freefall.core.capture.gate import encode_jpeg, fit_size
from fairy.freefall.core.types import DisplayGeometry, Frame
from fairy.freefall.input import Monitor, in_corner
from fairy.providers import ChatProvider
from tests import test_desktop as desktop
from tests import test_freefall_brain as brain

LEFT, MAIN = Display("a", -2560, 0, 0, 1440, False), Display("b", 0, 0, 1920, 1080, True)


def picture(width=800, height=600, colour="black"):
    return encode_jpeg(Image.new("RGB", (width, height), colour))


class Points(unittest.TestCase):
    def test_a_point_from_the_picture_lands_in_its_control_on_every_scale_and_monitor(self):
        for scale in (1, 1.25, 1.5):
            for screen in (MAIN, LEFT):
                for edge in (768, 960, 1280):
                    size = fit_size(screen.width, screen.height, edge)
                    shot = Frame(b"", *size, 0, display=DisplayGeometry(0, screen.left, screen.top, screen.width, screen.height, 1))
                    mapping = Mapping.for_frame(shot)
                    # A button of 24 x 24 as the program counts, so larger on a scaled monitor; at the edges and in the middle
                    side = round(24 * scale)
                    for left in (screen.left, (screen.left + screen.right) // 2, screen.right - side):
                        for top in (screen.top, screen.bottom - side):
                            x, y = mapping.to_global(*mapping.to_shot(left + side // 2, top + side // 2))
                            self.assertTrue(left <= x < left + side and top <= y < top + side, (scale, screen, edge, left, top, x, y))
                            grid = [round(v * 1000 / n) for v, n in zip(mapping.to_shot(left + side // 2, top + side // 2), size)]
                            x, y = mapping.to_global(*(int(v / 1000 * n) for v, n in zip(grid, size)))  # As Holo says it
                            self.assertTrue(left <= x < left + side and top <= y < top + side, (scale, screen, edge, grid, x, y))

    def test_only_a_corner_with_nothing_behind_it_stops(self):
        screens = [LEFT, MAIN]
        for at in ((-2560, 0), (-2563, -4), (-2560, 1439), (1919, 0), (1919, 1079)):
            close = tuple(min(max(v, low), high) for v, low, high in zip(at, (-2560, 0), (1919, 1439)))
            self.assertTrue(in_corner(close, screens), at)
        for at in ((0, 0), (-1, 0), (900, 0), (0, 500), (1919, 500)):  # Between the monitors, and plain edges
            self.assertFalse(in_corner(at, screens), at)

    def test_pushing_the_mouse_into_a_corner_stops_when_moving_it_is_allowed(self):
        with patch("fairy.freefall.input.displays.list_displays", return_value=[MAIN]):
            monitor = Monitor(shared_mouse=True)
        monitor.handle("mouse_move", None, False, (500, 500))
        monitor.handle("mouse_move", None, True, (0, 0))  # Fairy's own
        self.assertFalse(monitor.stopped.is_set())
        monitor.handle("mouse_move", None, False, (0, 0))
        self.assertTrue(monitor.stopped.is_set())


class Replies(unittest.TestCase):
    def test_a_reply_that_is_not_one_known_action_is_refused(self):
        good = {"action": "click", "x": 500, "y": 500}
        self.assertEqual(local_vlm.command_line(json.dumps(good)).strip(), "click 500 500 left x1")
        for bad in ('{"action":"click","x":500', "click 500 500", "[]", json.dumps({**good, "x": 1001}), json.dumps({**good, "x": "5"}),
                    json.dumps({"action": "click", "x": 5}), json.dumps({"action": "format_disk"}), json.dumps({**good, "shell": "del"})):
            with self.assertRaises((ValueError, KeyError, TypeError), msg=bad):
                local_vlm.command_line(bad)

    def test_the_mode_in_real_time_says_that_it_is_not_there(self):
        self.assertEqual(profiles.profile(None), profiles.profile("ui_mode"))
        self.assertLess(profiles.profile("fast").settle, profiles.profile("turn_based_mode").settle)
        with self.assertRaises(NotImplementedError):
            profiles.profile("hybrid_realtime_mode")


class Circles(unittest.TestCase):
    def turns(self, *turns):
        """Each turn: (picture, action). The screen changes after every one of them."""
        loop = d.FairyBrain.__new__(d.FairyBrain)
        loop.visited, loop.feedback, loop.killswitch = d.deque(maxlen=12), [], Mock()
        loop._refused_turn = False
        loop.provider = SimpleNamespace(looked=None, warning="", rescue=Mock())
        for seen, action in turns:
            loop.provider.looked, loop._turn_actions = SimpleNamespace(jpeg=picture(colour=seen)), [action]
            loop._circling()
        return loop

    def test_opening_and_closing_the_same_panel_is_warned_of_and_then_stopped(self):
        panel = [("white", "click 1 1"), ("black", "click 2 2")]
        self.assertFalse(self.turns(*panel, panel[0]).feedback)
        warned = self.turns(*panel * 2)
        self.assertIn("circles", warned.feedback[0])
        warned.killswitch.trigger.assert_not_called()
        stopped = self.turns(*panel * 3)
        self.assertTrue(stopped.gave_up)
        stopped.killswitch.trigger.assert_called_once_with("Going round in circles")

    def test_another_answer_before_the_same_try_again_is_no_circle(self):
        turns = [turn for n in range(4) for turn in (("white", f"click {n} 1"), ("black", "click 9 9"))]
        self.assertFalse(self.turns(*turns).feedback)
        self.assertFalse(self.turns(*(((20 * n,) * 3, "click 9 9") for n in range(8))).feedback)  # "Next" on new pages


class Loop(unittest.TestCase):
    """Through the real window, with the made-up screen and model of test_freefall_brain."""

    setUpClass = classmethod(desktop.DesktopTests.setUpClass.__func__)
    window = brain.BrainTests.window

    def setUp(self):
        brain.BrainTests.setUp(self)
        self.folder = Path(self.db).parent / "steps-of-test"
        self.enterContext(patch.object(d.trace, "begin", lambda root: trace.Trace(self.folder) if root else None))

    def ask(self, goal):
        window = self.window()
        window.input.setPlainText(goal)
        window.send()
        desktop.until(lambda: window.worker is None, timeout=20)
        said = self.store.messages(window.conversation)[-1].content
        window.close()
        return said

    def rows(self):
        (job,) = self.folder.glob("20*")
        return job, [json.loads(line) for line in (job / "steps.jsonl").read_text(encoding="utf-8").splitlines()]

    def pressed(self):
        return [(e.x, e.y) for e in self.events if e.kind == "mouse_down"]

    def test_a_press_is_kept_with_its_red_circle_and_a_line_of_json(self):
        self.store.set_preference("drive_trace", "1")
        self.ask("Freefall: กดปุ่ม OK")
        self.assertEqual(self.pressed(), [(300, 205)])
        job, (row,) = self.rows()
        self.assertEqual((row["step"], row["coordinate"], row["coordinate_source"], row["error"]), (1, [300, 205], "uia", None))
        self.assertGreater(row["pixel_diff"], 400_000)  # Black, then white
        self.assertLessEqual({"goal", "subgoal", "action", "reason", "latency_ms", "warning", "stuck_flag"}, set(row))
        red, green, _ = Image.open(job / "01-before.jpg").convert("RGB").getpixel((300, 205))
        self.assertTrue(red > 180 > 90 > green)
        self.assertGreater(Image.open(job / "01-after.jpg").convert("L").getpixel((300, 205)), 240)

    def test_nothing_is_kept_unless_asked_for(self):
        self.ask("Freefall: กดปุ่ม OK")
        self.assertFalse(self.folder.exists())

    def test_a_secret_box_on_the_screen_keeps_the_pictures_away(self):
        self.store.set_preference("drive_trace", "1")
        session.uia.Internal.snapshot.return_value += '\n │ ├── (300,350) edit "Password"'
        self.ask("Freefall: กดปุ่ม OK")
        job, rows = self.rows()
        self.assertTrue(rows)
        self.assertEqual([p.name for p in job.iterdir()], ["steps.jsonl"])

    def test_a_dry_run_tells_the_whole_chain_with_pictures_and_touches_nothing(self):
        names = ["OK", "One", "Two", "Three", "Four"]
        session.uia.Internal.snapshot.return_value += "".join(f'\n │ ├── ({80 * n},400) button "{name}"' for n, name in enumerate(names[1:], 1))
        self.store.set_preference("drive_mode", "dry-run")
        said = self.ask("Freefall: " + " แล้ว".join(f"กด {name}" for name in names) + " แล้วกด Nowhere")
        self.assertFalse(self.events)
        self.assertFalse(self.calls)  # Named buttons need no model
        job, rows = self.rows()
        self.assertEqual([row["coordinate"] for row in rows], [[300, 205], [80, 400], [160, 400], [240, 400], [320, 400]])
        self.assertEqual([(row["subgoal"], len(row["completed_steps"])) for row in rows], [(f"กด {name}", n) for n, name in enumerate(names)])
        self.assertEqual(len(list(job.glob("*-before.jpg"))), 5)
        self.assertIn("Four", said)
        self.assertNotIn("done", said)
        self.assertIn("ยังหาไม่พบบนหน้าจอนี้: กด Nowhere", said)
        self.assertIn(str(job), said)

    def test_a_dry_run_splits_the_chain_for_an_online_model_too(self):
        self.store.set_preference("drive_mode", "dry-run")
        session.uia.Internal.snapshot.return_value += '\n │ ├── (80,400) button "One"'
        init = d.Planner.__init__

        def online(planner, *args):
            init(planner, *args)
            planner.plan, planner.planned = [], False  # As for a model that is not on this PC

        with patch.object(d.Planner, "__init__", online):
            self.ask("Freefall: กด OK แล้วกด One")
        self.assertEqual([row["coordinate"] for row in self.rows()[1]], [[300, 205], [80, 400]])

    def test_a_broken_reply_is_told_to_the_model_and_asked_for_again(self):
        self.store.set_preference("drive_json", "json")
        asked = []

        async def stream(provider, messages, *, system=None, action_json=False):
            if system.startswith("Verify"):
                yield "YES"
                return
            asked.append(messages[0].content)
            yield ('{"action":"click","x":' if len(asked) == 1 else '{"action":"click","x":375,"y":342}' if len(asked) == 2 else
                   '{"action":"done","summary":"ok"}')

        with patch.object(ChatProvider, "stream", stream):
            self.ask("Freefall: click the round thing")
        self.assertIn("not one valid JSON object", asked[1])
        self.assertEqual(self.pressed(), [(300, 205)])

    def test_without_the_names_from_windows_it_aims_from_the_picture(self):
        self.store.set_preference("drive_marks", "0")
        self.store.set_preference("drive_trace", "1")
        self.instruction = "click 310 210"
        self.ask("Freefall: กดปุ่ม OK")
        self.assertEqual(self.pressed(), [(310, 210)])
        self.assertEqual(self.rows()[1][0]["coordinate_source"], "pixel")

    def test_a_risky_button_is_not_pressed_from_the_picture_either(self):
        session.uia.Internal.snapshot = AsyncMock(return_value=session.uia.Internal.snapshot.return_value.replace('"OK"', '"Delete all"'))
        for marks in ("1", "0"):
            self.store.set_preference("drive_marks", marks)
            self.calls.clear()
            self.ask("Freefall: click the round thing")
            self.assertFalse(self.events, marks)

    def test_the_users_hand_and_the_step_limit_stop_it(self):
        stopped = session.Monitor.return_value.stopped.is_set
        stopped.side_effect = lambda: bool(self.pressed())  # The user moves the mouse right after the first press
        self.instruction = "click 300 205\nclick 100 500"
        self.ask("Freefall: click the round thing")
        self.assertEqual(len(self.pressed()), 1)
        stopped.side_effect = None
        self.events.clear()
        self.calls.clear()
        with patch.object(d, "MAX_STEPS", 0):
            self.ask("Freefall: กดปุ่ม OK")
        self.assertFalse(self.events)


class Kept(unittest.TestCase):
    def test_only_the_last_jobs_stay(self):
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "my own notes").mkdir()
            jobs = []
            for _ in range(trace.KEEP + 3):
                job = trace.Trace(folder)
                self.assertFalse(job.folder.exists())  # Nothing pressed yet
                job.write("steps.jsonl", b"{}")
                jobs.append(job.folder)
            left = sorted(p.name for p in Path(folder).glob("20*"))
            self.assertEqual(left, sorted(p.name for p in jobs)[-trace.KEEP:])
            self.assertTrue((Path(folder) / "my own notes").exists())

    def test_the_circle_is_at_the_real_place_on_a_second_monitor(self):
        shot = Frame(picture(1280, 720), 1280, 720, 0, display=DisplayGeometry(0, -2560, 0, 2560, 1440, 1))
        image = Image.open(BytesIO(trace.marked(shot, (-1280, 720), (-1380, 700, -1180, 740)))).convert("RGB")
        self.assertGreater(image.getpixel((640, 360))[0], 180)
        self.assertGreater(image.getpixel((590, 360))[0], 150)  # The control's left side


if __name__ == "__main__":
    unittest.main()
