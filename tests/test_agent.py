import asyncio
import unittest
from contextlib import asynccontextmanager

from fairy import agent
from fairy.agent import Agent, parse_action, screen_state
from fairy.desktop_control import DesktopError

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


if __name__ == "__main__":
    unittest.main()
