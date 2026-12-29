"""Driving controls through UI Automation patterns, with a stand-in for the Windows library (nothing is touched)."""

import asyncio
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fairy.desktop_errors import ControlError
from fairy.uia import Internal, _Cached, listed_name


class Pattern:
    def __init__(self, log, kind, **fields):
        self.log, self.kind = log, kind
        self.__dict__.update(fields)

    def Invoke(self):
        self.log.append(("invoke", self.owner))

    def Select(self):
        self.IsSelected = True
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
        self.HasKeyboardFocus = True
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
    def test_automation_id_rechecks_tree_and_caches_only_success(self):
        from types import SimpleNamespace

        button = Control(self.log, "OK", patterns=("invoke",))
        button.ProcessId = 7
        button.ControlTypeName = "ButtonControl"
        button.AutomationId = "confirmButton"
        button.BoundingRectangle = SimpleNamespace(left=0, top=0, right=20, bottom=20)
        children = [button]
        root = SimpleNamespace(ProcessId=7, NativeWindowHandle=11, GetChildren=lambda: children)
        api = Automation()
        api.GetForegroundControl = lambda: root
        api.ControlFromPoint = lambda *_: self.fail("must use UIA identity")
        reader = Internal(api)

        def attempt():
            return run(reader.invoke_exact("OK",10,10,7,lambda: None,
                automation_id="confirmButton",hwnd=11,bounds=(0,0,20,20)))

        self.assertTrue(attempt())
        self.assertEqual(len(reader._paths), 1)
        self.assertTrue(attempt())
        children.append(button)
        self.assertIsNone(attempt())
        children.pop()
        button.AutomationId = "different"
        self.assertIsNone(attempt())
        button.AutomationId = "confirmButton"
        button.IsEnabled = False
        self.assertIsNone(attempt())
        button.IsEnabled = True
        root.NativeWindowHandle = 99
        self.assertIsNone(attempt())
        self.assertEqual(self.log, [("invoke", "OK")] * 2)

    def setUp(self):
        self.log = []

    def internal(self, control):
        return Internal(Automation(control))

    def test_a_button_is_invoked_without_the_mouse(self):
        button = Control(self.log, "Send", patterns=("invoke",))
        self.assertEqual(run(self.internal(button).click("Send", 10, 10)), "invoke")
        self.assertEqual(self.log, [("invoke", "Send")])

    def test_a_long_or_quoted_name_is_the_same_in_the_list_and_at_the_press(self):
        cut_at_a_space = "Cyberpunk Edgerunners official music video with lyrics and a " + "very long end"
        self.assertEqual(cut_at_a_space[59:61], "a ")
        for name in (cut_at_a_space, "x" * 59 + " tail", 'She said "stay" at your house', "\u200b" + "ก" * 70):
            for aid in ("video-title", ""):
                with self.subTest(name=name, aid=aid):
                    link = Control(self.log, name, patterns=("invoke",))
                    link.ProcessId, link.ControlTypeName, link.AutomationId = 7, "HyperlinkControl", aid
                    link.GetChildren = lambda: []
                    link.BoundingRectangle = SimpleNamespace(left=0, top=0, right=20, bottom=20)
                    api = Automation(link)
                    root = SimpleNamespace(ProcessId=7, NativeWindowHandle=11, GetChildren=lambda link=link: [link])
                    api.GetForegroundControl = lambda root=root: root
                    listed = listed_name(name)
                    self.assertEqual(listed, listed_name(listed))
                    self.assertTrue(run(Internal(api).invoke_exact(listed, 10, 10, 7, lambda: None, role="hyperlink", automation_id=aid, hwnd=11, bounds=(0, 0, 20, 20))))

    def test_the_mouse_is_left_to_press_where_only_the_controls_own_face_is(self):
        def attempt(role, name, box):
            top = Control(self.log, name, patterns=("invoke",))
            top.ProcessId, top.ControlTypeName = 7, role
            top.BoundingRectangle = SimpleNamespace(**dict(zip(("left", "top", "right", "bottom"), box)))
            page = Control(self.log, "Page")
            page.ProcessId, page.ControlTypeName = 7, "DocumentControl"
            page.BoundingRectangle = SimpleNamespace(left=0, top=0, right=900, bottom=900)
            top.GetParentControl, page.GetParentControl = lambda: page, lambda: None
            return run(self.internal(top).invoke_exact("Clip", 50, 50, 7, lambda: None, role="hyperlink", hwnd=11, bounds=(10, 10, 90, 90)))

        self.assertIs(attempt("ImageControl", "", (10, 10, 90, 90)), False)  # A picture inside the link: the mouse may press
        self.assertIsNone(attempt("ButtonControl", "Delete", (40, 40, 60, 60)))  # Something else to press lies there
        self.assertIsNone(attempt("PaneControl", "Cookies", (0, 0, 400, 400)))  # A box over it
        self.assertEqual(self.log, [])

    def test_exact_invoke_rejects_foreign_process_or_renamed_button(self):
        button = Control(self.log, "OK", patterns=("invoke",))
        button.ProcessId = 7
        button.ControlTypeName = "ButtonControl"
        internal = self.internal(button)
        self.assertFalse(run(internal.invoke_exact("O", 1, 1, 7, lambda: None)))
        self.assertFalse(run(internal.invoke_exact("OK", 1, 1, 8, lambda: None)))
        self.assertEqual(self.log, [])
        self.assertTrue(run(internal.invoke_exact("OK", 1, 1, 7, lambda: None)))
        self.assertEqual(self.log, [("invoke", "OK")])

    def test_a_control_behind_a_bare_frame_is_found_by_its_place(self):
        # Spotify: the point gives a nameless pane for every button, and several are called "Play"
        from types import SimpleNamespace
        from unittest.mock import patch

        def play(left):
            button = Control(self.log, "Play", patterns=("invoke",))
            button.ProcessId, button.ControlTypeName = 7, "ButtonControl"
            button.BoundingRectangle = SimpleNamespace(left=left, top=0, right=left + 20, bottom=20)
            button.GetChildren, button.live = lambda: [], lambda: button
            return button

        first, second = play(0), play(100)
        second.made["invoke"].owner = "second"
        frame = Control(self.log, "")
        frame.ProcessId, frame.ControlTypeName = 7, "PaneControl"
        api = Automation(frame)
        api.GetForegroundControl = lambda: SimpleNamespace(ProcessId=7, NativeWindowHandle=11)
        reader = Internal(api)

        def press(bounds):
            return run(reader.invoke_exact("Play", 110, 10, 7, lambda: None, hwnd=11, bounds=bounds))

        with patch.object(reader, "_tree", return_value=SimpleNamespace(GetChildren=lambda: [first, second])):
            self.assertIs(press((100, 0, 120, 20)), True)
            self.assertEqual(self.log, [("invoke", "second")])
            self.assertIs(press((300, 0, 320, 20)), False)  # Not there: the mouse may try
            cover = Control(self.log, "Delete", patterns=("invoke",))
            cover.ProcessId, cover.ControlTypeName = 7, "ButtonControl"
            api.found = cover
            self.assertIsNone(press((100, 0, 120, 20)))  # Something lies over it: stop
        self.assertEqual(len(self.log), 1)

    def test_a_button_of_a_store_app_belongs_to_the_window_around_it(self):
        # Calculator, Settings, Photos: the window is process 7 (the frame), its buttons are process 8 (the app)
        from types import SimpleNamespace
        from unittest.mock import patch

        button = Control(self.log, "Open Navigation", patterns=("invoke",))
        button.ProcessId, button.ControlTypeName, button.AutomationId = 8, "ButtonControl", "TogglePaneButton"
        button.BoundingRectangle = SimpleNamespace(left=0, top=0, right=20, bottom=20)
        button.GetChildren, button.live = lambda: [], lambda: button
        api = Automation(button)
        api.GetForegroundControl = lambda: SimpleNamespace(ProcessId=7, NativeWindowHandle=11)
        reader = Internal(api)

        def press(**known):
            return run(
                reader.invoke_exact("Open Navigation", 10, 10, 7, lambda: None, hwnd=11, bounds=(0, 0, 20, 20), **known)
            )

        with patch.object(reader, "_tree", return_value=SimpleNamespace(GetChildren=lambda: [button])):
            with patch("fairy.apps.window_pids", return_value={7}):  # Another program's button: never
                self.assertIsNone(press(automation_id="TogglePaneButton"))
                self.assertIsNone(press())
                self.assertFalse(reader.pressed)  # The run may go on: nothing was pressed
            self.assertEqual(self.log, [])
            with patch("fairy.apps.window_pids", return_value={7, 8}):
                self.assertIs(press(automation_id="TogglePaneButton"), True)
                self.assertIs(press(), True)
                self.assertTrue(reader.pressed)
        self.assertEqual(len(self.log), 2)

    def test_exact_invoke_uncertainty_does_not_report_not_attempted(self):
        button = Control(self.log, "OK", patterns=("invoke",))
        button.ProcessId = 7
        button.ControlTypeName = "ButtonControl"
        def failed():
            raise RuntimeError("COM failed after dispatch")
        button.made["invoke"].Invoke = failed
        reader = self.internal(button)
        self.assertIsNone(run(reader.invoke_exact("OK", 1, 1, 7, lambda: None)))
        self.assertTrue(reader.pressed)  # Uncertain: never press it again

    def hanging(self):
        """A button whose Invoke comes back only when its dialog is closed; returns (reader, the closing, COM starts and ends)."""
        closed, com = threading.Event(), []
        button = Control(self.log, "Save", patterns=("invoke",))
        button.ProcessId, button.ControlTypeName = 7, "ButtonControl"
        button.made["invoke"].Invoke = lambda: (self.log.append(("invoke", "Save")), closed.wait(20))
        api = Automation(button)

        class Com:
            def __enter__(self):
                com.append(("start", threading.current_thread().name))

            def __exit__(self, *error):
                com.append(("end", threading.current_thread().name))

        api.UIAutomationInitializerInThread = Com
        self.addCleanup(lambda: (closed.set(), Internal.pressing.join(5)))
        return Internal(api), closed, com

    def test_a_press_that_hangs_behind_its_dialog_holds_nothing_up(self):
        """The job, and then the whole worker, waited until the user had closed the dialog."""
        reader, closed, com = self.hanging()
        opened = []

        def check():
            if self.log:  # The dialog is in front now
                opened.append(1)
                raise ControlError("desktop_target")

        began = time.monotonic()
        self.assertIsNone(run(reader.invoke_exact("Save", 1, 1, 7, check)))
        self.assertLess(time.monotonic() - began, 1.5)
        self.assertTrue(reader.pressed and opened)
        # While it hangs there is no second call, not even by the next job: the mouse has to do it
        other = Internal(reader._automation)
        self.assertIs(run(other.invoke_exact("Save", 1, 1, 7, lambda: None)), False)
        self.assertIsNone(run(other.invoke_exact("Save", 1, 1, 7, lambda: None, role="check box", checked=True)))
        self.assertFalse(other.pressed)
        self.assertEqual(self.log, [("invoke", "Save")])
        self.assertEqual([kind for kind, _ in com], ["start"])
        closed.set()
        Internal.pressing.join(5)
        self.assertEqual([kind for kind, _ in com], ["start", "end"])
        self.assertEqual(len({name for _, name in com}), 1)  # On the thread that began it
        self.assertIs(run(other.invoke_exact("Save", 1, 1, 7, lambda: None)), True)

    def test_the_user_and_stop_come_through_while_a_press_hangs(self):
        reader, closed, _ = self.hanging()

        def taken():
            if self.log:
                raise ControlError("desktop_takeover")

        began = time.monotonic()
        with self.assertRaises(ControlError) as caught:
            run(reader.invoke_exact("Save", 1, 1, 7, taken))
        self.assertEqual(caught.exception.reason, "desktop_takeover")
        self.assertLess(time.monotonic() - began, 0.5)
        closed.set()
        Internal.pressing.join(5)
        closed.clear()

        async def stopped():
            task = asyncio.create_task(reader.invoke_exact("Save", 1, 1, 7, lambda: None))
            await asyncio.sleep(0.2)
            task.cancel()
            await task

        began = time.monotonic()
        with self.assertRaises(asyncio.CancelledError):
            run(stopped())
        self.assertLess(time.monotonic() - began, 0.7)

    def test_a_press_that_closes_the_window_is_still_confirmed(self):
        reader, closed, _ = self.hanging()
        closed.set()

        def check():
            if self.log:
                raise RuntimeError("the window is gone")

        self.assertIs(run(reader.invoke_exact("Save", 1, 1, 7, check)), True)

    def test_a_window_that_changes_before_the_press_leaves_it_unpressed(self):
        reader, _, _ = self.hanging()

        def check():
            raise ControlError("desktop_target")

        self.assertIsNone(run(reader.invoke_exact("Save", 1, 1, 7, check)))
        self.assertFalse(reader.pressed)
        self.assertFalse(self.log)

    def test_exact_control_uses_role_specific_action(self):
        for role, kind, pattern in (
            ("tab item", "TabItemControl", "select"),
            ("list item", "ListItemControl", "select"),
            ("radio button", "RadioButtonControl", "select"),
            ("check box", "CheckBoxControl", "toggle"),
            ("menu item", "MenuItemControl", "invoke"),
            ("hyperlink", "HyperlinkControl", "invoke"),
            ("edit", "EditControl", "focus"),
        ):
            with self.subTest(role=role):
                control = Control(self.log, "Target", patterns=(pattern,))
                control.ControlTypeName = kind
                control.ProcessId = 7
                control.HasKeyboardFocus = False
                reader = self.internal(control)
                self.assertFalse(run(reader.invoke_exact("Target", 1, 1, 7, lambda: None)))
                self.assertTrue(run(reader.invoke_exact("Target", 1, 1, 7, lambda: None, role=role)))
                self.assertEqual(self.log.pop(), (pattern, "Target"))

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

    def test_already_on_checkbox_is_not_toggled(self):
        box = Control(self.log, "Dark", patterns=("toggle",))
        box.ControlTypeName, box.ProcessId = "CheckBoxControl", 7
        box.made["toggle"].ToggleState = 1
        reader = self.internal(box)
        self.assertTrue(run(reader.invoke_exact("Dark", 1, 1, 7, lambda: None, role="check box", checked=True)))
        self.assertEqual(self.log, [])
        self.assertIsNone(run(reader.invoke_exact("Dark", 1, 1, 7, lambda: None, role="check box", checked=False)))
        self.assertEqual(self.log, [("toggle", "Dark")])

    def test_selection_without_state_change_stops_without_mouse_retry(self):
        tab = Control(self.log, "Settings", patterns=("select",))
        tab.ControlTypeName, tab.ProcessId = "TabItemControl", 7
        tab.made["select"].IsSelected = False
        tab.made["select"].Select = lambda: None
        result = run(self.internal(tab).invoke_exact("Settings", 1, 1, 7, lambda: None, role="tab item"))
        self.assertIsNone(result)

    def test_exact_invoke_rechecks_current_parent_row(self):
        row = Control(self.log, "April.xlsx")
        row.ProcessId, row.ControlTypeName = 7, "DataItemControl"
        button = Control(self.log, "Edit", patterns=("invoke",), parent=row)
        button.ProcessId, button.ControlTypeName = 7, "ButtonControl"
        reader = self.internal(button)
        self.assertIsNone(run(reader.invoke_exact("Edit", 1, 1, 7, lambda: None, row="May.xlsx")))
        self.assertTrue(run(reader.invoke_exact("Edit", 1, 1, 7, lambda: None, row="April.xlsx")))
        self.assertEqual(self.log, [("invoke", "Edit")])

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
        self.HasKeyboardFocus, self.IsEnabled = False, True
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

    @patch("fairy.apps.app_windows", dict)
    def test_a_page_chrome_has_not_listed_yet_is_read_again(self):
        toolbar = '├── (9,9) button "Reload"\n├── (50,50) document ""'
        page = toolbar + '\n├── (50,50) document "Recipes"\n├── (20,20) hyperlink "Soup"'
        for answers, expected, reads in (([toolbar, toolbar, page], page, 3), ([toolbar] * 9, toolbar, 4), ([page], page, 1)):
            reader, left = Internal(SimpleNamespace()), list(answers)
            with patch.object(reader, "_guarded", lambda work, left=left: left.pop(0)), patch("fairy.uia.asyncio.sleep", AsyncMock()):
                self.assertEqual(asyncio.run(reader.snapshot()), expected)
                self.assertEqual(len(answers) - len(left), reads)
                if expected == toolbar:  # Asked once, not at every look
                    asyncio.run(reader.snapshot())
                    self.assertEqual(len(answers) - len(left), reads + 1)

    def test_of_overlapping_controls_the_one_at_the_pixel_counts(self):
        Fake = SimpleNamespace

        def control(kind, name, box, parent=None):
            return Fake(ControlTypeName=kind, Name=name, BoundingRectangle=Fake(**dict(zip(("left", "top", "right", "bottom"), box, strict=True))),
                        GetParentControl=lambda: parent)

        back = Fake(role="button", name="Back", bounds=(0, 46, 40, 80))
        hidden = Fake(role="button", name="Extensions", bounds=(0, 40, 34, 74))
        shown = control("TextControl", "arrow", (10, 50, 30, 70), control("ButtonControl", "Back", (0, 46, 40, 80)))
        for at, number in ((shown, 2), (control("PaneControl", "", (0, 0, 9, 9)), None), (None, None)):
            reader = Internal(Fake(ControlFromPoint=lambda x, y, at=at: at))
            self.assertEqual(reader._on_top(19, 62, [hidden, back]), number)

    def test_a_button_that_is_switched_on_shows_it(self):
        tools = [Node("ButtonControl", "Pencil"), Node("ButtonControl", "Eraser"), Node("CheckBoxControl", "Rulers")]
        for tool, state in zip(tools, (0, 1, 1)):  # Windows' own numbers: 0 off, 1 on
            element = SimpleNamespace(CachedControlType=0, GetCachedPropertyValue={30086: state, 30036: False}.get)
            tool.ToggledOn = _Cached(SimpleNamespace(ControlTypeNames={}), element).ToggledOn
        self.assertIn(30086, _Cached.PROPERTIES)
        text = run(Internal(self.automation(Node("WindowControl", "Paint", (0, 0, 800, 600), tools))).snapshot())
        shown = {name: "[selected]" in line for line in text.splitlines() for name in ("Pencil", "Eraser", "Rulers") if f'"{name}"' in line}
        self.assertEqual(shown, {"Pencil": False, "Eraser": True, "Rulers": True})

    @patch("fairy.apps.app_windows", dict)
    def test_repeated_text_does_not_keep_out_the_heading_of_the_page(self):
        texts = [Node("TextControl", name, (0, i, 50, i + 9)) for i, name in enumerate(["HEX", "0", "DEC", "0"] * 5)]
        heading = Node("TextControl", "Programmer Calculator mode", (0, 90, 50, 99))
        window = Node("WindowControl", "Calculator", (0, 0, 800, 600), [*texts, heading])
        text = run(Internal(self.automation(window)).snapshot())
        self.assertEqual([text.count(f'text "{name}"') for name in ("HEX", "0", "Programmer Calculator mode")], [1, 1, 1])

    @patch("fairy.apps.app_windows", lambda: {7: ("Search - Chrome", ""), 8: ("Notepad", "")})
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

    def test_videos_on_a_page_are_counted_as_people_read_them(self):
        def link(name, address, *box):
            return SimpleNamespace(ControlTypeName="HyperlinkControl", Name=name, Address=address, BoundingRectangle=Rect(*box), GetChildren=list)

        def node(kind, box, *children):
            return SimpleNamespace(ControlTypeName=kind, Name="", BoundingRectangle=Rect(*box), GetChildren=lambda: children)

        watch = "https://www.youtube.com/watch?v="
        tree = node(
            "WindowControl", (0, 0, 800, 700),
            link("A bookmark", watch + "bookmark001", 10, 40, 90, 60),
            node(
                "DocumentControl", (0, 100, 800, 700),
                node("ComboBoxControl", (200, 110, 500, 140)),
                link("Scrolled away", watch + "scrolled001", 10, 105, 200, 135),
                node("GroupControl", (0, 150, 800, 700),
                    link("Third 5 minutes", watch + "third000001", 10, 500, 200, 520),
                    link("Second 9 minutes", watch + "second00001&pp=x", 300, 298, 500, 340),  # Two lines, beside a title of one
                    link("First 1 minute", watch + "first000001", 10, 300, 200, 320),
                    link("1:23", watch + "first000001", 10, 200, 200, 290),
                    link("2 seconds In this video you will learn everything there is", watch + "first000001&t=2s", 10, 350, 200, 370),
                    link("A short", "https://www.youtube.com/shorts/short000001", 10, 400, 200, 420),
                    link("Watch", watch + "advert00001", 10, 430, 90, 450),
                    link("Next (SHIFT+n)", watch + "next0000001", 10, 460, 90, 480),
                    link("The channel", "https://www.youtube.com/@channel", 10, 322, 200, 340),
                    link("Below the edge", watch + "below000001", 10, 690, 200, 730),
                ),
            ),
        )  # fmt: skip
        with patch("fairy.uia._Cached.read", return_value=tree):
            found = Internal(self.automation(None))._videos(7)
        self.assertEqual(found, [("First 1 minute", (10, 300, 200, 320)), ("Second 9 minutes", (300, 298, 500, 340)), ("Third 5 minutes", (10, 500, 200, 520))])

    @patch("fairy.apps.app_windows", dict)
    def test_a_greyed_out_button_is_not_offered(self):
        from fairy.agent import screen_state

        window = Node("WindowControl", "Calculator")
        grey, usable = Node("ButtonControl", "Open memory flyout"), Node("ButtonControl", "Memory store", (0, 50, 99, 90))
        grey.IsEnabled, usable.IsEnabled = False, True
        bulk = Node("WindowControl", "Calculator", children=[grey, usable])
        with patch("fairy.uia._Cached.read", return_value=bulk):
            text = run(Internal(self.automation(window)).snapshot())
        self.assertEqual([e.name for e in screen_state(text)[2]], ["Memory store"])

    def test_an_unreadable_window_means_ask_windows_mcp(self):
        empty = Node("WindowControl", "Game", children=[Node("PaneControl", "canvas")])
        self.assertIsNone(run(Internal(self.automation(empty)).snapshot()))
        self.assertIsNone(run(Internal(Automation(None)).snapshot()))  # No library call works
        nameless = Node("WindowControl", "", children=[Node("ButtonControl", "Go")])
        self.assertIsNone(run(Internal(self.automation(nameless)).snapshot()))

    def test_duplicate_buttons_keep_their_parent_row(self):
        from fairy.agent import screen_state

        labels = ["เมษายน.xlsx", "พฤษภาคม.xlsx"]
        rows = [Node("DataItemControl", name, children=[Node("ButtonControl", "แก้ไข")]) for name in labels]
        window = Node("WindowControl", "Files", children=rows)
        text = run(Internal(self.automation(window)).snapshot())
        self.assertEqual([e.row for e in screen_state(text)[2]], labels)

    def test_a_bulk_read_reaches_deep_and_late_controls_on_a_crowded_page(self):
        from unittest.mock import patch

        from fairy.agent import MAX_ELEMENTS, screen_state

        rows = [
            Node("DataItemControl", f"Row {n}", children=[Node("ButtonControl", f"Edit {n}", (0, n * 5, 40, n * 5 + 4))])
            for n in range(150)
        ]
        page = Node("GroupControl", "page", children=rows)
        for _ in range(30):  # As deep as an Electron page
            page = Node("GroupControl", "g", children=[page])
        window = Node("WindowControl", "Busy", children=[page])
        with patch.object(Internal, "_tree", lambda self, front: Node("WindowControl", "Busy", children=[page])):
            text = run(Internal(self.automation(window)).snapshot())
        elements = screen_state(text, "click Edit 140")[2]
        self.assertEqual(len(elements), MAX_ELEMENTS)
        self.assertIn(("Edit 140", "Row 140"), [(e.name, e.row) for e in elements])

    def test_a_walk_that_runs_out_of_time_keeps_what_it_read(self):
        groups = [Node("GroupControl", "g", children=[Node("ButtonControl", f"B{n}")]) for n in range(9)]
        internal = Internal(self.automation(Node("WindowControl", "Slow", children=groups)))
        ticks = iter(range(10_000))
        internal.clock = lambda: next(ticks) * 0.36
        text = run(internal.snapshot())
        self.assertIn("B0", text)
        self.assertNotIn("B8", text)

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
        internal.clock = lambda: next(ticks) * 2.0  # Every look at the clock costs two seconds
        self.assertIsNone(run(internal.snapshot()))
        self.assertIn("Big page", internal._slow)
        internal.clock = lambda: internal._slow["Big page"] - 0.1
        self.assertIsNone(run(internal.snapshot()))  # Skipped without walking the tree
        self.assertEqual(internal._misses["Big page"], 1)
        internal.clock = lambda: 10_000.0  # Long after the pause the window is read again
        self.assertIn("Go", run(internal.snapshot()))


    def test_one_slow_reading_does_not_blind_fairy_for_long(self):
        internal, pauses = Internal(self.automation(None)), []
        internal.clock = lambda: 100.0
        for _ in range(6):
            internal._missed("Song - Spotify")
            pauses.append(internal._slow["spotify"] - 100)
        self.assertEqual(pauses, [0.5, 2, 8, 32, 60, 60])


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
