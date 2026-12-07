"""Driving controls through UI Automation patterns, with a stand-in for the Windows library (nothing is touched)."""

import asyncio
import unittest

from fairy.uia import Internal


class Pattern:
    def __init__(self, log, kind, **fields):
        self.log, self.kind = log, kind
        self.__dict__.update(fields)

    def Invoke(self):
        self.log.append(("invoke", self.owner))

    def Select(self):
        self.log.append(("select", self.owner))

    def Toggle(self):
        self.log.append(("toggle", self.owner))

    def SetValue(self, text):
        self.log.append(("set", self.owner, text))
        if not self.ignores:
            self.Value = text


class Control:
    def __init__(self, log, name, *, patterns=(), value="", read_only=False, password=False, ignores=False,
                 parent=None, enabled=True, offscreen=False):  # fmt: skip
        self.log, self.Name, self.parent = log, name, parent
        self.IsPassword, self.IsEnabled, self.IsOffscreen = password, enabled, offscreen
        self.made = {}
        for kind in patterns:
            pattern = Pattern(
                log, kind, owner=name, Value=value, IsReadOnly=read_only, ignores=ignores
            )
            self.made[kind] = pattern

    def GetParentControl(self):
        return self.parent

    def SetFocus(self):
        self.log.append(("focus", self.Name))

    def GetInvokePattern(self):
        return self.made.get("invoke")

    def GetSelectionItemPattern(self):
        return self.made.get("select")

    def GetTogglePattern(self):
        return self.made.get("toggle")

    def GetValuePattern(self):
        return self.made.get("value")


class Automation:
    def __init__(self, found=None):
        self.found = found

    def ControlFromPoint(self, x, y):
        return self.found

    class UIAutomationInitializerInThread:
        def __enter__(self):
            return self

        def __exit__(self, *error):
            return False


def run(coroutine):
    return asyncio.run(coroutine)


class Click(unittest.TestCase):
    def setUp(self):
        self.log = []

    def internal(self, control):
        return Internal(Automation(control))

    def test_a_button_is_invoked_without_the_mouse(self):
        button = Control(self.log, "Send", patterns=("invoke",))
        self.assertEqual(run(self.internal(button).click("Send", 10, 10)), "invoke")
        self.assertEqual(self.log, [("invoke", "Send")])

    def test_tabs_lists_and_checkboxes(self):
        self.assertEqual(
            run(
                self.internal(Control(self.log, "Tab 2", patterns=("select",))).click("Tab 2", 1, 1)
            ),
            "select",
        )
        self.assertEqual(
            run(self.internal(Control(self.log, "Dark", patterns=("toggle",))).click("Dark", 1, 1)),
            "toggle",
        )
        self.assertEqual([entry[0] for entry in self.log], ["select", "toggle"])

    def test_the_name_must_match_and_a_parent_may_stand_for_its_label(self):
        button = Control(self.log, "Send", patterns=("invoke",))
        label = Control(self.log, "Send", parent=button)  # The text inside a button
        inner = Control(self.log, "", parent=label)
        self.assertEqual(run(self.internal(inner).click("Send", 1, 1)), "invoke")
        other = Control(self.log, "Delete", patterns=("invoke",))
        self.assertIsNone(run(self.internal(other).click("Send", 1, 1)))
        self.assertEqual(self.log, [("invoke", "Send")])  # The other control was not touched

    def test_nothing_that_cannot_be_driven_is_driven(self):
        for control in (
            None,
            Control(self.log, "Canvas"),
            Control(self.log, "Send", patterns=("invoke",), enabled=False),
            Control(self.log, "Send", patterns=("invoke",), offscreen=True),
        ):
            self.assertIsNone(run(self.internal(control).click("Send", 1, 1)))
        self.assertEqual(self.log, [])

    def test_a_typed_control_with_only_some_getters_still_works(self):
        # Real ButtonControl objects have no GetSelectionItemPattern at all
        button = Control(self.log, "Five", patterns=("invoke",))
        del Control.GetSelectionItemPattern
        try:
            self.assertEqual(run(self.internal(button).click("Five", 1, 1)), "invoke")
            plain = Control(self.log, "Group")
            self.assertIsNone(run(self.internal(plain).click("Group", 1, 1)))
        finally:
            Control.GetSelectionItemPattern = lambda self: self.made.get("select")

    def test_no_library_means_the_mouse_is_used(self):
        class Missing(Internal):
            def library(self):
                return None

        self.assertIsNone(run(Missing().click("Send", 1, 1)))


class Type(unittest.TestCase):
    def setUp(self):
        self.log = []

    def internal(self, control):
        return Internal(Automation(control))

    def box(self, **options):
        return Control(self.log, "Query", patterns=("value",), **options)

    def test_thai_text_is_set_in_one_step_and_checked(self):
        self.assertEqual(
            run(self.internal(self.box()).type("Query", 1, 1, "สวัสดี Fairy", clear=True)), "value"
        )
        self.assertIn(("set", "Query", "สวัสดี Fairy"), self.log)
        self.assertIn(("focus", "Query"), self.log)

    def test_without_clear_the_text_is_added_to_what_is_there(self):
        box = self.box(value="ab")
        self.assertEqual(run(self.internal(box).type("Query", 1, 1, "cd", clear=False)), "value")
        self.assertIn(("set", "Query", "abcd"), self.log)

    def test_a_password_box_a_read_only_box_and_an_ignored_value_fall_back(self):
        for box in (self.box(password=True), self.box(read_only=True), self.box(ignores=True)):
            self.assertIsNone(run(self.internal(box).type("Query", 1, 1, "x", clear=True)))
        passwords = [entry for entry in self.log if entry[0] == "set" and entry[2] == "x"]
        self.assertEqual(
            len(passwords), 1
        )  # Only the box that ignored it was tried, and not the password box

    def test_a_box_without_a_value_pattern_falls_back(self):
        self.assertIsNone(
            run(
                self.internal(Control(self.log, "Query", patterns=("invoke",))).type(
                    "Query", 1, 1, "x", clear=True
                )
            )
        )


class Rect:
    def __init__(self, left, top, right, bottom):
        self.left, self.top, self.right, self.bottom = left, top, right, bottom


class Node:
    """A tree node standing in for a UI Automation control."""

    def __init__(
        self,
        kind,
        name,
        box=(0, 0, 100, 40),
        children=(),
        value=None,
        selected=None,
        offscreen=False,
    ):
        self.ControlTypeName, self.Name, self.BoundingRectangle = kind, name, Rect(*box)
        self.IsOffscreen, self.children, self.NativeWindowHandle = offscreen, list(children), 7
        self.HasKeyboardFocus = False
        if value is not None:
            self.GetValuePattern = lambda: type("V", (), {"Value": value})()
        if selected is not None:
            self.GetSelectionItemPattern = lambda: type("S", (), {"IsSelected": selected})()

    def GetChildren(self):
        return self.children


class Scan(unittest.TestCase):
    def automation(self, front):
        root = Node("PaneControl", "desktop", children=[front, Node("WindowControl", "Notepad")])

        class Fake(Automation):
            def GetForegroundControl(self):
                return front

            def GetRootControl(self):
                return root

        return Fake()

    def test_the_front_window_becomes_a_windows_mcp_style_snapshot(self):
        from fairy.agent import parse_bounds, screen_state

        window = Node(
            "WindowControl", "Search - Chrome", (0, 0, 800, 600),
            [
                Node("GroupControl", "panel", children=[
                    Node("ButtonControl", "Go", (10, 10, 50, 30), children=[Node("TextControl", "Go face")]),
                    Node("EditControl", 'Query "x"', (60, 10, 260, 30), value="coffee"),
                    Node("TabItemControl", "Home", (300, 10, 360, 30), selected=True),
                    Node("ButtonControl", "Hidden", offscreen=True),
                    Node("TextControl", "Display is 1,000", (0, 50, 100, 70)),
                    Node("TextControl", "", (0, 80, 20, 100)),  # An icon font glyph, not a word
                ]),
            ],
        )  # fmt: skip
        text = run(Internal(self.automation(window)).snapshot())
        front, others, elements = screen_state(text)
        self.assertEqual(front, "Search - Chrome")
        self.assertIn("Notepad", others)
        self.assertEqual(
            [(e.role, e.name, e.x, e.y, e.note, e.selected) for e in elements],
            [
                ("button", "Go", 30, 20, "", False),
                ("edit", "Query 'x'", 160, 20, "coffee", False),
                ("tab item", "Home", 330, 20, "", True),
                (
                    "text",
                    "Display is 1,000",
                    50,
                    60,
                    "",
                    False,
                ),  # What a window shows is readable too
            ],
        )
        self.assertTrue(parse_bounds(text))

    def test_an_unreadable_window_means_ask_windows_mcp(self):
        empty = Node("WindowControl", "Game", children=[Node("PaneControl", "canvas")])
        self.assertIsNone(run(Internal(self.automation(empty)).snapshot()))
        self.assertIsNone(run(Internal(Automation(None)).snapshot()))  # No library call works
        nameless = Node("WindowControl", "", children=[Node("ButtonControl", "Go")])
        self.assertIsNone(run(Internal(self.automation(nameless)).snapshot()))

    def test_a_slow_window_is_given_up_on_and_not_tried_again_at_once(self):
        window = Node(
            "WindowControl",
            "Big page",
            children=[
                Node("GroupControl", "g", children=[Node("ButtonControl", "Go", (0, 0, 10, 10))])
            ],
        )
        internal = Internal(self.automation(window))
        ticks = iter(range(1000))
        internal.clock = lambda: next(ticks) * 0.5  # Every look at the clock costs half a second
        self.assertIsNone(run(internal.snapshot()))
        self.assertIn("Big page", internal._slow)
        self.assertIsNone(run(internal.snapshot()))  # Skipped without walking the tree
        internal.clock = lambda: 10_000.0  # Long after the pause the window is read again
        self.assertIn("Go", run(internal.snapshot()))


class Observing(unittest.TestCase):
    """Agent.observe takes the fast UI Automation reading when it can, and Windows-MCP otherwise."""

    def agent(self, text, indices=()):
        from types import SimpleNamespace

        class Internal:
            async def snapshot(self):
                return text

        return SimpleNamespace(internal=Internal(), indices=list(indices), fast_reads=0)

    def test_the_fast_reading_skips_windows_mcp(self):
        from fairy.agent import Agent

        class Mcp:
            async def call(self, *args, **kwargs):
                raise AssertionError("Windows-MCP should not be asked")

        agent = self.agent("fast reading")
        self.assertEqual(run(Agent.observe(agent, Mcp())), "fast reading")
        self.assertEqual(agent.fast_reads, 1)

    def test_nothing_readable_or_a_display_limit_goes_to_windows_mcp(self):
        from fairy.agent import Agent

        asked = []

        class Mcp:
            async def call(self, tool, **kwargs):
                asked.append(tool)
                return {"content": [{"type": "text", "text": "from windows-mcp"}]}

        for agent in (self.agent(None), self.agent("fast", indices=[1])):
            asked.clear()
            agent.snapshot_arguments = lambda: {}
            self.assertEqual(run(Agent.observe(agent, Mcp())), "from windows-mcp")
            self.assertEqual(asked, ["Snapshot"])
            self.assertEqual(agent.fast_reads, 0)


class Batch(unittest.TestCase):
    """Several clicks in one step: kept only while each is pressed without the mouse."""

    def agent(self, outcomes):
        from fairy.agent import Agent, Element

        calls = []

        class Fake(Agent):
            async def run_step(self, mcp, step, elements, front):
                calls.append(step["id"])
                return outcomes[step["id"] - 1]

        agent = Fake("goal", None, lambda *_: None, internal=object())
        elements = [
            Element(10 * n, 10, "button", name) for n, name in enumerate("1 2 5 =".split(), 1)
        ]
        return agent, elements, calls

    def act(self, agent, elements, ids):
        return run(agent.act(None, {"do": "click", "ids": ids}, elements, "Calculator"))

    def test_all_pressed_without_the_mouse(self):
        agent, elements, calls = self.agent(
            [f"Clicked {n} (without the mouse: invoke)" for n in "125="]
        )
        self.assertEqual(
            self.act(agent, elements, [1, 2, 3, 3, 4]),
            "Clicked “1”, “2”, “5”, “5”, “=” (without the mouse: batch of 5)",
        )
        self.assertEqual(calls, [1, 2, 3, 3, 4])

    def test_it_stops_at_the_first_click_that_needed_the_mouse_or_was_skipped(self):
        agent, elements, calls = self.agent(
            [
                "Clicked 1 (without the mouse: invoke)",
                "Clicked 2",
                "Clicked 5 (without the mouse: invoke)",
                "x",
            ]
        )
        text = self.act(agent, elements, [1, 2, 3])
        self.assertTrue(text.startswith("Clicked 1 of 3: “1”. Stopped at id 2"), text)
        self.assertEqual(calls, [1, 2])  # The third was never tried
        agent, elements, calls = self.agent(
            ["Skipped: this control is outside the allowed screen."]
        )
        self.assertTrue(self.act(agent, elements, [1, 2]).startswith("Stopped at id 1: Skipped"))

    def test_bad_lists_are_refused_without_clicking(self):
        agent, elements, calls = self.agent(["Clicked"])
        for ids in ([1], [], list(range(1, 20)), [1, True], [1, "2"]):
            self.assertIn("one id per click", self.act(agent, elements, ids))
        self.assertEqual(calls, [])

    def test_controls_can_be_named_and_a_missing_or_double_name_clicks_nothing(self):
        agent, elements, calls = self.agent(
            [f"Clicked {n} (without the mouse: invoke)" for n in "125="]
        )
        done = run(
            agent.act(None, {"do": "click", "names": ["1", "5", "5", "="]}, elements, "Calculator")
        )
        self.assertIn("batch of 4", done)
        self.assertEqual(calls, [1, 3, 3, 4])
        calls.clear()
        agent.internal = object()
        for names in (["1", "9"], ["1", "1x"]):
            self.assertIn(
                "control is named",
                run(agent.act(None, {"do": "click", "names": names}, elements, "Calculator")),
            )
        elements.append(elements[0])  # Two controls with one name cannot be told apart
        self.assertIn(
            "Several",
            run(agent.act(None, {"do": "click", "names": ["1", "2"]}, elements, "Calculator")),
        )
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
