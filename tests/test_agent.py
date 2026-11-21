import asyncio
import base64
import unittest
from contextlib import asynccontextmanager

from PySide6.QtWidgets import QApplication

from fairy import agent
from fairy.agent import Agent, parse_action, screen_state
from fairy.core import Failure, FairyError
from fairy.desktop_control import DesktopError

QApplication.instance() or QApplication([])  # Grid labels need Qt's font database

SNAPSHOT = """Visible Displays: 0:DISPLAY1 (0,0,1920,1080) primary

Focused Window:
Name                          Depth  Status     Width  Height  Handle
---------------------------  ------  -------  -------  ------  ------
Home - Google Chrome              5  Normal      1900    1000  120003

Opened Windows:
Name                          Depth  Status     Width  Height  Handle
---------------------------  ------  -------  -------  ------  ------
Home - Google Chrome              5  Normal      1900    1000  120003
Untitled - Notepad                9  Normal       900     620  120009

UI Tree:
    desktop
    ├── window "Home - Google Chrome"
    │   ├── (900,115) combo box "Search"  [action: select]  [value:"coffee"]
    │   ├── (1200,115) button "Search button"  [action: click]
    │   ├── (684,227) group "​"  [action: click]
    │   ├── (700,300) button "Delete history"  [action: click]
    │   ├── (700,340) edit "Password"  [action: type]
    └── window "Untitled - Notepad"
        └── (400,300) document "Text editor"  [focused]
"""


def content(text):
    return {"content": [{"type": "text", "text": text}], "isError": False}


class FakeDesktop:
    def __init__(self):
        self.calls = []
        self.tools = {}

    async def status(self, **kwargs):
        pass

    async def call(self, tool, **args):
        self.calls.append((tool, args))
        if tool == "Snapshot":
            return content(SNAPSHOT)
        return content("OK")

    def actions(self):
        return [call for call in self.calls if call[0] != "Snapshot"]


class FakeModel:
    """Replies with canned text, one reply per turn, and records what it was shown."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.seen = []

    async def stream(self, messages, *, system=None):
        self.seen.append(([m.content for m in messages], system))
        yield self.replies.pop(0)


def drive(model, desktop=None):
    desktop = desktop or FakeDesktop()

    @asynccontextmanager
    async def connect():
        yield desktop

    return desktop, asyncio.run(Agent("do it", model, lambda _: None, connect=connect).run())


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control, agent.MAX_STEPS)
        agent.SETTLE = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(self.restore)

    def restore(self):
        agent.SETTLE, agent.initial_control, agent.MAX_STEPS = self.saved

    def test_reads_json_from_any_model_style(self):
        self.assertEqual(parse_action('{"do":"click","id":2}'), {"do": "click", "id": 2})
        self.assertEqual(
            parse_action('Sure!\n```json\n{"do": "type", "text": "a}b", "id": 1,}\n```'),
            {"do": "type", "text": "a}b", "id": 1},
        )
        self.assertEqual(parse_action('{"x":1} then {"do":"wait"}'), {"do": "wait"})
        self.assertIsNone(parse_action("I will click the button"))
        self.assertIsNone(parse_action('{"do": 3}'))

    def test_screen_state_numbers_only_front_window_elements(self):
        front, others, elements = screen_state(SNAPSHOT)
        self.assertEqual(front, "Home - Google Chrome")
        self.assertEqual(others, ["Home - Google Chrome", "Untitled - Notepad"])
        self.assertEqual(
            [(e.role, e.name, e.x, e.y) for e in elements][:2],
            [("combo box", "Search", 900, 115), ("button", "Search button", 1200, 115)],
        )
        self.assertNotIn("Text editor", [e.name for e in elements])
        self.assertEqual(elements[0].note, "coffee")

    def test_runs_checked_steps_and_reports_only_what_was_done(self):
        model = FakeModel(
            '{"do":"click","id":2}',
            '```json\n{"do":"type","id":1,"text":"lofi","enter":true}\n```',
            '{"do":"done","say":"ค้นหา lofi แล้ว"}',
        )
        desktop, (key, text) = drive(model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertIn("ค้นหา lofi แล้ว", text)
        self.assertIn("Home - Google Chrome", text)
        self.assertIn("คลิก “Search button”", text)
        self.assertIn("พิมพ์ “lofi”", text)
        self.assertEqual(
            desktop.actions(),
            [
                ("Click", {"loc": [1200, 115], "clicks": 1}),
                ("Type", {"text": "lofi", "loc": [900, 115], "press_enter": True}),
            ],
        )
        # Each turn sees a fresh screen; older screens are dropped from the history.
        last_turn, system = model.seen[-1]
        self.assertEqual(sum("Window in front:" in turn for turn in last_turn), 1)
        self.assertIn("ONE JSON", system)

    def test_cannot_claim_success_before_doing_anything(self):
        model = FakeModel('{"do":"done","say":"finished"}', '{"do":"stuck","say":"no idea"}')
        with self.assertRaises(DesktopError) as err:
            drive(model)
        self.assertEqual(err.exception.reason, "desktop_agent_stuck")
        self.assertIn("no idea", err.exception.value)

    def test_risky_clicks_and_secret_fields_stop_for_the_user(self):
        for reply in (
            '{"do":"click","id":3}',  # Delete history
            '{"do":"type","id":4,"text":"hunter2"}',  # Password field
            '{"do":"click","id":4}',
            '{"do":"key","keys":"Win + R"}',
        ):
            with self.subTest(reply):
                desktop = FakeDesktop()
                with self.assertRaises(DesktopError) as err:
                    drive(FakeModel(reply), desktop)
                self.assertEqual(err.exception.reason, "desktop_agent_risky")
                self.assertEqual(desktop.actions(), [])

    def test_bad_replies_repeats_and_step_limit_end_the_turn(self):
        with self.assertRaises(DesktopError) as err:
            drive(FakeModel("I would like to", "hmm", "ok"))
        self.assertEqual(err.exception.reason, "desktop_agent_bad_reply")
        with self.assertRaises(DesktopError) as err:
            drive(FakeModel(*['{"do":"scroll","dir":"down"}'] * 5))
        self.assertEqual(err.exception.reason, "desktop_agent_stuck")
        agent.MAX_STEPS = 2
        with self.assertRaises(DesktopError) as err:
            drive(FakeModel('{"do":"key","keys":"tab"}', '{"do":"key","keys":"enter"}'))
        self.assertEqual(err.exception.reason, "desktop_agent_limit")

    def test_points_drag_and_hover_stay_on_screen_and_off_risky_controls(self):
        desktop, (key, text) = drive(
            FakeModel(
                '{"do":"click","x":960,"y":540,"double":true}',
                '{"do":"drag","from":[300,400],"to":[700,400]}',
                '{"do":"hover","id":2}',
                '{"do":"click","x":5000,"y":10}',
                '{"do":"click"}',
                '{"do":"drag","from":[10,10],"to":[5000,10]}',
                '{"do":"done","say":"ok"}',
            )
        )
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(
            desktop.actions(),
            [
                ("Click", {"loc": [960, 540], "clicks": 2}),
                ("Move", {"from_loc": [300, 400], "loc": [700, 400], "drag": True}),
                ("Move", {"loc": [1200, 115]}),
            ],
        )
        self.assertIn("ลากเมาส์จาก", text)
        for reply in (
            '{"do":"click","x":705,"y":302}',
            '{"do":"drag","from":[690,345],"to":[900,900]}',
        ):
            with self.subTest(reply):
                desktop = FakeDesktop()
                with self.assertRaises(DesktopError) as err:
                    drive(FakeModel(reply), desktop)
                self.assertEqual(err.exception.reason, "desktop_agent_risky")
                self.assertEqual(desktop.actions(), [])

    def test_model_sees_screen_size_and_element_positions(self):
        model = FakeModel('{"do":"done","say":"x"}', '{"do":"stuck","say":"y"}')
        with self.assertRaises(DesktopError):
            drive(model)
        shown = model.seen[0][0][0]
        self.assertIn("Screen: x 0 to 1919, y 0 to 1079", shown)
        self.assertIn('2. button "Search button" @1200,115', shown)

    def test_unknown_ids_are_fed_back_and_urls_are_checked(self):
        desktop, (key, _) = drive(
            FakeModel(
                '{"do":"click","id":99}',
                '{"do":"open_url","url":"http://localhost:8000"}',
                '{"do":"key","keys":"ctrl+l"}',
                '{"do":"done","say":"ok"}',
            )
        )
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [("Shortcut", {"shortcut": "ctrl+l"})])


def png_result():
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QColor, QImage

    image = QImage(400, 100, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    data = base64.b64encode(bytes(buffer.data())).decode()
    return {"content": [{"type": "image", "mimeType": "image/png", "data": data}]}


class SeeingDesktop(FakeDesktop):
    async def call(self, tool, **args):
        if tool == "Screenshot":
            self.calls.append((tool, args))
            return png_result()
        return await super().call(tool, **args)


class NativeModel:
    """Answers through native tool calls; counts screenshots; may refuse them."""

    def __init__(self, *calls, sees=True):
        self.calls = list(calls)
        self.sees = sees
        self.tools_ok = None
        self.can_see = None
        self.images = []

    async def act(self, messages, *, system, schema, description):
        count = sum(len(m.images) for m in messages)
        self.images.append(count)
        if count and not self.sees:
            raise FairyError(Failure.UNAVAILABLE)
        self.tools_ok = True
        return self.calls.pop(0), ""


class VisionAndNativeToolTests(unittest.TestCase):
    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control)
        agent.SETTLE = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(lambda: setattr(agent, "SETTLE", self.saved[0]))
        self.addCleanup(lambda: setattr(agent, "initial_control", self.saved[1]))

    def test_native_tool_calls_drive_the_loop(self):
        model = NativeModel({"do": "click", "id": 2}, {"do": "done", "say": "เสร็จ"})
        desktop, (key, _) = drive(model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [("Click", {"loc": [1200, 115], "clicks": 1})])
        # Plenty of controls on screen, so no screenshot was taken or sent.
        self.assertEqual(model.images, [0, 0])
        self.assertNotIn("Screenshot", [c[0] for c in desktop.calls])

    def test_text_reply_with_json_is_used_when_the_model_skips_the_tool(self):
        class Chatty(NativeModel):
            async def act(self, messages, *, system, schema, description):
                self.tools_ok = False
                return None, 'Sure: {"do":"key","keys":"tab"}'

            async def stream(self, messages, *, system=None):
                yield '{"do":"done","say":"ok"}'

        model = Chatty()
        desktop, (key, _) = drive(model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [("Shortcut", {"shortcut": "tab"})])

    def test_screenshot_goes_to_the_model_when_asked_and_points_use_image_pixels(self):
        model = NativeModel(
            {"do": "look"},
            {"do": "click", "image": True, "x": 100, "y": 50, "double": True},
            {"do": "done", "say": "ok"},
        )
        desktop, (key, text) = drive(model, SeeingDesktop())
        self.assertEqual(key, "desktop_agent_done")
        # Turn 1: no picture. Turn 2: attached after "look". Turn 3: dropped again.
        self.assertEqual(model.images, [0, 1, 0])
        # 400 px wide image of a 1920 px wide screen: factor 4.8, origin 0,0.
        self.assertEqual(desktop.actions()[-1], ("Click", {"loc": [480, 240], "clicks": 2}))
        self.assertIn("Screenshot", [c[0] for c in desktop.calls])

    def test_sparse_screens_attach_a_screenshot_and_blind_models_retry_as_text(self):
        class Sparse(SeeingDesktop):
            async def call(self, tool, **args):
                result = await super().call(tool, **args)
                if tool == "Snapshot":
                    text = result["content"][0]["text"]
                    keep = text.partition("UI Tree:")[0] + "UI Tree:\n    desktop\n"
                    return content(keep)
                return result

        seeing = NativeModel({"do": "done", "say": "x"}, {"do": "stuck", "say": "y"})
        with self.assertRaises(DesktopError):
            drive(seeing, Sparse())
        self.assertEqual(seeing.images[0], 1)

        blind = NativeModel({"do": "key", "keys": "tab"}, {"do": "done", "say": "ok"}, sees=False)
        desktop, (key, _) = drive(blind, Sparse())
        self.assertEqual(key, "desktop_agent_done")
        self.assertIs(blind.can_see, False)
        # After the first refusal no more pictures are even taken.
        self.assertEqual(sum(c[0] == "Screenshot" for c in desktop.calls), 1)

    def test_image_points_without_a_screenshot_are_refused(self):
        model = NativeModel(
            {"do": "click", "image": True, "x": 1, "y": 1},
            {"do": "key", "keys": "tab"},
            {"do": "done"},
        )
        desktop, (key, _) = drive(model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [("Shortcut", {"shortcut": "tab"})])


class FailingDesktop(FakeDesktop):
    """Windows-MCP's Type tool refuses a call without a place to type."""

    async def call(self, tool, **args):
        if tool == "Type":
            self.calls.append((tool, args))
            raise DesktopError("desktop_tool_error", "Either loc or label must be provided.")
        return await super().call(tool, **args)


class ToolErrorTests(unittest.TestCase):
    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control)
        agent.SETTLE = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(lambda: setattr(agent, "SETTLE", self.saved[0]))
        self.addCleanup(lambda: setattr(agent, "initial_control", self.saved[1]))

    def test_typing_without_a_target_is_not_sent_and_the_model_is_told(self):
        model = FakeModel(
            '{"do":"type","text":"lofi"}', '{"do":"type","id":1,"text":"lofi"}', '{"do":"done"}'
        )
        desktop, (key, _) = drive(model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [("Type", {"text": "lofi", "loc": [900, 115]})])
        self.assertIn("Give the id of the text box", model.seen[1][0][-2])

    def test_a_focused_box_is_the_default_typing_target(self):
        class Focused(FakeDesktop):
            async def call(self, tool, **args):
                result = await super().call(tool, **args)
                if tool == "Snapshot":
                    text = result["content"][0]["text"].replace(
                        '[value:"coffee"]', '[value:"coffee"] [focused]'
                    )
                    return content(text)
                return result

        desktop, _ = drive(FakeModel('{"do":"type","text":"x"}', '{"do":"done"}'), Focused())
        self.assertEqual(desktop.actions(), [("Type", {"text": "x", "loc": [900, 115]})])

    def test_tool_errors_go_back_to_the_model_and_three_stop_the_turn(self):
        model = FakeModel(
            '{"do":"type","id":1,"text":"a"}',
            '{"do":"type","id":1,"text":"b"}',
            '{"do":"type","id":1,"text":"c"}',
        )
        with self.assertRaises(DesktopError) as err:
            drive(model, FailingDesktop())
        self.assertEqual(err.exception.reason, "desktop_agent_stuck")
        self.assertIn("Either loc or label must be provided.", err.exception.value)
        self.assertIn("Failed: Either loc or label", model.seen[1][0][-2])


TWO_DISPLAYS = SNAPSHOT.replace(
    "Visible Displays: 0:DISPLAY1 (0,0,1920,1080) primary",
    "Visible Displays: 0:\\\\.\\DISPLAY1 (1920,0,3840,1080); "
    "1:\\\\.\\DISPLAY2 (0,0,1920,1080) primary",
)


class TwoMonitors(FakeDesktop):
    async def call(self, tool, **args):
        if tool == "Snapshot":
            self.calls.append((tool, args))
            return content(TWO_DISPLAYS)
        return await super().call(tool, **args)


class DisplayAndPointerTests(unittest.TestCase):
    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control, agent.GLIDE)
        agent.SETTLE = 0
        agent.GLIDE = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(self.restore)

    def restore(self):
        agent.SETTLE, agent.initial_control, agent.GLIDE = self.saved

    def run_agent(self, model, desktop, **options):
        @asynccontextmanager
        async def connect():
            yield desktop

        agent_run = Agent("go", model, lambda _: None, connect=connect, **options)
        return asyncio.run(agent_run.run())

    def test_listed_displays_are_parsed_with_their_names(self):
        self.assertEqual(
            agent.parse_displays(TWO_DISPLAYS),
            [
                (0, "\\\\.\\DISPLAY1", (1920, 0, 3840, 1080)),
                (1, "\\\\.\\DISPLAY2", (0, 0, 1920, 1080)),
            ],
        )

    def test_only_the_allowed_display_is_seen_and_clicked(self):
        desktop = TwoMonitors()
        model = FakeModel(
            '{"do":"click","x":2500,"y":300}',
            '{"do":"click","x":500,"y":300}',
            '{"do":"done","say":"ok"}',
        )
        key, _ = self.run_agent(model, desktop, displays=frozenset({"\\\\.\\DISPLAY2"}))
        self.assertEqual(key, "desktop_agent_done")
        snapshots = [args for tool, args in desktop.calls if tool == "Snapshot"]
        # One probe without the control tree, then every real look is limited to display 1.
        self.assertNotIn("display", snapshots[0])
        self.assertTrue(all(args["display"] == [1] for args in snapshots[1:]))
        # The click on the other monitor was refused; the one on the allowed monitor was sent.
        self.assertEqual(desktop.actions(), [("Click", {"loc": [500, 300], "clicks": 1})])

    def test_a_missing_display_stops_before_any_action(self):
        desktop = TwoMonitors()
        with self.assertRaises(DesktopError) as err:
            self.run_agent(FakeModel(), desktop, displays=frozenset({"\\\\.\\DISPLAY9"}))
        self.assertEqual(err.exception.reason, "desktop_agent_no_display")
        self.assertEqual(desktop.actions(), [])

    def test_the_ai_pointer_glides_then_clicks_and_hides_at_the_end(self):
        events = []
        model = FakeModel(
            '{"do":"click","id":2}',
            '{"do":"drag","from":[300,400],"to":[700,400]}',
            '{"do":"type","id":1,"text":"x"}',
            '{"do":"done","say":"ok"}',
        )
        self.run_agent(model, FakeDesktop(), cursor=lambda *event: events.append(event))
        self.assertEqual(
            events,
            [
                ("glide", 1200, 115),
                ("click", 1200, 115),
                ("glide", 300, 400),
                ("press", 300, 400),
                ("glide", 700, 400),
                ("release", 700, 400),
                ("glide", 900, 115),
                ("click", 900, 115),
                ("hide", 0, 0),
            ],
        )

    def test_without_a_pointer_nothing_waits_or_draws(self):
        desktop = FakeDesktop()
        self.run_agent(FakeModel('{"do":"click","id":2}', '{"do":"done"}'), desktop)
        self.assertEqual(desktop.actions(), [("Click", {"loc": [1200, 115], "clicks": 1})])


class AimingAndBatchTests(unittest.TestCase):
    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control, agent.GLIDE, agent.SUBSTEP)
        agent.SETTLE = agent.GLIDE = agent.SUBSTEP = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(self.restore)

    def restore(self):
        agent.SETTLE, agent.initial_control, agent.GLIDE, agent.SUBSTEP = self.saved

    def test_grid_cells_map_to_image_boxes_and_bad_cells_are_refused(self):
        from fairy.vision import cell_box, grid_size

        self.assertEqual(grid_size(1920, 1080), (10, 6))
        self.assertEqual(grid_size(400, 100), (6, 2))
        self.assertEqual(cell_box("A1", 1920, 1080), (0, 0, 192, 180))
        self.assertEqual(cell_box(" j6 ", 1920, 1080), (1728, 900, 1920, 1080))
        for bad in ("K1", "A7", "A0", "AA", "", None, 3):
            self.assertIsNone(cell_box(bad, 1920, 1080), bad)

    def test_screenshot_gets_a_grid_and_small_captures_are_enlarged(self):
        from PySide6.QtGui import QImage

        from fairy.vision import screenshot_jpeg

        plain, width, height = screenshot_jpeg(png_result())
        gridded, _, _ = screenshot_jpeg(png_result(), grid=True)
        self.assertNotEqual(plain, gridded)
        data, width, height = screenshot_jpeg(png_result(), grid=True, min_width=640)
        self.assertEqual((width, height), (640, 160))
        self.assertEqual(QImage.fromData(data).width(), 640)

    def test_a_grid_cell_becomes_a_screen_click(self):
        model = NativeModel(
            {"do": "look"}, {"do": "click", "cell": "C1"}, {"do": "done", "say": "ok"}
        )
        desktop, (key, text) = drive(model, SeeingDesktop())
        self.assertEqual(key, "desktop_agent_done")
        # A 6 x 2 grid over a 400 px image of a 1920 px screen: C1 is centred at (166.5, 25).
        self.assertEqual(desktop.actions()[-1], ("Click", {"loc": [799, 120], "clicks": 1}))
        self.assertIn("ช่อง C1", text)

    def test_zoom_captures_a_region_and_aiming_inside_it_maps_back(self):
        model = NativeModel(
            {"do": "look"},
            {"do": "zoom", "cell": "C1"},
            {"do": "click", "cell": "A1"},
            {"do": "done", "say": "ok"},
        )
        desktop, _ = drive(model, SeeingDesktop())
        shots = [args for tool, args in desktop.calls if tool == "Screenshot"]
        self.assertNotIn("region", shots[0])
        # C1 grown by 15%, clamped to the screen: 590,0 to 1008,276.
        self.assertEqual(shots[1]["region"], [590, 0, 1008, 276])
        # The zoomed picture is enlarged to 640 px, so each image pixel is 418/640 screen pixels.
        x = round(590 + (0 + 106.5 / 2 + 0) * 418 / 640 * 1)
        self.assertEqual(model.images, [0, 1, 1, 0])
        click = desktop.actions()[-1]
        self.assertEqual(click[0], "Click")
        self.assertAlmostEqual(click[1]["loc"][0], 625, delta=2)
        self.assertAlmostEqual(click[1]["loc"][1], 26, delta=2)
        del x

    def test_zoom_without_a_screenshot_or_on_a_bad_cell_is_explained(self):
        model = FakeModel('{"do":"zoom","cell":"A1"}', '{"do":"stuck","say":"x"}')
        with self.assertRaises(DesktopError):
            drive(model)
        self.assertIn("Cannot zoom", model.seen[1][0][-2])

    def test_a_batch_runs_several_steps_and_looks_at_the_screen_once(self):
        model = FakeModel(
            '{"do":"batch","steps":[{"do":"click","id":1},{"do":"type","text":"lofi","enter":true},'
            '{"do":"key","keys":"tab"}]}',
            '{"do":"done","say":"ok"}',
        )
        desktop, (key, text) = drive(model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(
            desktop.actions(),
            [
                ("Click", {"loc": [900, 115], "clicks": 1}),
                ("Type", {"text": "lofi", "loc": [900, 115], "press_enter": True}),
                ("Shortcut", {"shortcut": "tab"}),
            ],
        )
        self.assertEqual(sum(tool == "Snapshot" for tool, _ in desktop.calls), 2)
        self.assertEqual(text.count("คลิก"), 1)
        self.assertIn("พิมพ์ “lofi”", text)
        self.assertIn("กดปุ่ม tab", text)

    def test_only_the_first_batch_step_may_point_and_risky_steps_still_stop(self):
        model = FakeModel(
            '{"do":"batch","steps":[{"do":"click","id":1},{"do":"click","id":2}]}',
            '{"do":"batch","steps":[{"do":"key","keys":"tab"},{"do":"scroll","id":1}]}',
            '{"do":"done","say":"ok"}',
        )
        desktop, _ = drive(model)
        self.assertEqual(
            desktop.actions(),
            [("Click", {"loc": [900, 115], "clicks": 1}), ("Shortcut", {"shortcut": "tab"})],
        )
        self.assertIn("only the first step may", model.seen[1][0][-2])
        self.assertIn("only the first step may", model.seen[2][0][-2])
        risky = FakeModel('{"do":"batch","steps":[{"do":"click","id":3}]}')
        guarded = FakeDesktop()
        with self.assertRaises(DesktopError) as err:
            drive(risky, guarded)
        self.assertEqual(err.exception.reason, "desktop_agent_risky")
        self.assertEqual(guarded.actions(), [])

    def test_batch_size_and_shape_are_bounded_and_the_tool_schema_lists_the_new_actions(self):
        steps = ",".join(['{"do":"key","keys":"tab"}'] * 7)
        model = FakeModel('{"do":"batch","steps":[' + steps + "]}", '{"do":"stuck","say":"x"}')
        desktop = FakeDesktop()
        with self.assertRaises(DesktopError):
            drive(model, desktop)
        self.assertEqual(desktop.actions(), [])
        self.assertIn("Rejected", model.seen[1][0][-2])
        properties = agent.ACT_SCHEMA["properties"]
        self.assertTrue({"batch", "zoom"} <= set(properties["do"]["enum"]))
        self.assertTrue({"cell", "from_cell", "to_cell", "steps"} <= set(properties))


if __name__ == "__main__":
    unittest.main()
