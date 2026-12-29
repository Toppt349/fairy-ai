"""The cloud helper: asked only when the local model is stuck, in words only, and never believed against a clear NO."""

import math
import os
import re
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from fairy import control_model
from fairy.agent import Element
from fairy.core import Failure, FairyError, Profile, Provider
from fairy.freefall import drive, helper, local_vlm, session
from fairy.freefall.steps import direct
from fairy.providers import ChatProvider
from tests import test_desktop as desktop
from tests import test_freefall_brain as brain

MARKS = {
    1: Element(1, 1, "button", "Open Navigation", note="secret value", near="private text beside it"),
    2: Element(2, 2, "check box", "Dark"),
    3: Element(3, 3, "button", "Account a.b@example.com 0812345678"),
    4: Element(4, 4, "list item", "Chat with mother"),
    5: Element(5, 5, "tab item", "Bank page"),
    6: Element(6, 6, "edit", "letter to the doctor"),
    7: Element(7, 7, "hyperlink", "Your order"),
}


class Cloud:
    """Stands in for the cloud model and keeps what it was sent."""

    profile = SimpleNamespace(model="cloud-model")
    calls = ()

    def __init__(self, *replies):
        self.replies, self.asked = list(replies), []

    async def stream(self, messages, *, system=None):
        self.asked.append(messages)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        yield reply


class ReplyTests(unittest.IsolatedAsyncioTestCase):
    def test_only_the_command_lines_at_the_end_count(self):
        number, steps = helper.read('It is in the menu.\ntarget "Scientific"\nclick E1', MARKS)
        self.assertEqual(number, 1)
        self.assertEqual(
            [(s.kind, s.target, s.value) for s in steps],
            [("click", "Open Navigation", "open navigation"), ("click", "Scientific", "scientific")],
        )
        number, steps = helper.read('type "a b"\npress enter', MARKS)
        self.assertEqual((number, [(s.kind, s.value) for s in steps]), (None, [("type", "a b"), ("press", "return")]))

    def test_a_target_already_on_screen_is_matched_here_and_not_by_the_cloud(self):
        for reply in ('target "Chat with"\nclick E1', 'target "chat with mother"\nunknown'):
            number, steps = helper.read(reply, MARKS)
            self.assertEqual((number, len(steps)), (4, 1), reply)
        self.assertIsNone(helper.read('target "Chat"\nunknown', {**MARKS, 8: Element(8, 8, "list item", "Chat with father")}))

    def test_a_name_the_cloud_saw_and_passed_over_is_not_its_target(self):
        marks = {1: Element(1, 1, "button", "Open Navigation"), 2: Element(2, 2, "button", "Scientific notation")}
        number, steps = helper.read('target "Scientific"\nclick E1', marks)
        self.assertEqual((number, [step.target for step in steps]), (1, ["Open Navigation", "Scientific"]))
        menu = {**marks, 3: Element(3, 3, "list item", "Scientific Calculator")}
        self.assertEqual((direct(steps[1], marks), direct(steps[1], menu)), (None, "click E3"))

    def test_done_needs_a_control_that_shows_it(self):
        self.assertEqual(helper.read("done E2", MARKS), (None, []))
        self.assertEqual(helper.read("done E0", MARKS, "Dark"), (None, []))
        for reply in ("done", 'done "Dark"', "done E0", "done E9", "click E9", "click E4", "unknown", "", "open notepad", "I clicked it."):
            self.assertIsNone(helper.read(reply, MARKS), reply)

    async def test_only_names_leave_the_computer(self):
        cloud = Cloud("unknown")
        done = ["click button 'Menu' row='May.xlsx'", "click list item 'Chat with father'", "click 58 397"]
        await helper.ask(cloud, "โหมดวิทยาศาสตร์", done, MARKS)
        (message,) = cloud.asked[0]
        self.assertFalse(message.images)
        for word in ("โหมดวิทยาศาสตร์", "Open Navigation", "Dark", "click button 'Menu'; click list item; click 58 397"):
            self.assertIn(word, message.content)
        for word in ("secret", "private", "example.com", "0812345678", "mother", "father", "Bank", "doctor", "order", "May"):
            self.assertNotIn(word, message.content)

    def test_how_sure_the_local_model_was_of_its_control(self):
        def words(*parts):
            return [(text, math.log(chance)) for text, chance in parts]

        start = ('{"action":"', 0.9), ("click", 0.8)
        for parts, sure in (
            ((*start, ('","element":', 1), ("1", 0.5), ("7", 0.5), ("}", 1)), 0.25),
            ((*start, ('","x":', 1), ("6", 0.5), ("9", 0.1), (',"y":', 1), ("3", 0.4), ("19", 0.1), ("}", 1)), 0.2),
            ((*start, ('","element":{"text":"3 x","x":', 1), ("900", 0.5), (',"y":68}}', 1)), 0.5),
        ):
            self.assertAlmostEqual(local_vlm.sureness(words(*parts)), sure)
        self.assertIsNone(local_vlm.sureness(words(('{"action":"done","summary":"7"}', 0.1))))
        self.assertIsNone(local_vlm.sureness(()))

    def test_off_until_chosen_and_when_the_key_is_gone(self):
        prefs, keys = {}, SimpleNamespace(read=lambda profile: "key")
        store = SimpleNamespace(
            preference=lambda name, default="": prefs.get(name, default),
            profile=lambda p: Profile(p, "https://api.groq.com/openai/v1", "m" if p is Provider.GROQ else ""),
        )
        self.assertIsNone(control_model.helper(store, keys))
        self.assertEqual([value for value, _ in control_model.helpers(store)], [Provider.GROQ.value])
        prefs[control_model.HELPER] = Provider.GROQ.value
        self.assertIsInstance(control_model.helper(store, keys), ChatProvider)
        self.assertIsNone(control_model.helper(store, SimpleNamespace(read=lambda profile: "")))


    def test_the_local_helper_is_the_one_chosen_or_the_smallest_gemma(self):
        prefs, here = {}, ["gemma-4-E2B", "Holo-3.1-4B", "gemma-4-E4B"]
        store = SimpleNamespace(preference=lambda name, default="": prefs.get(name, default))
        library = SimpleNamespace(
            models=lambda: [SimpleNamespace(name=name) for name in here], find=lambda name: name if name in here else None,
        )
        self.assertEqual([value for value, _ in control_model.guides(library)], ["gemma-4-E2B", "gemma-4-E4B"])  # Holo reads Thai badly
        with patch("fairy.freefall.picker.installed", return_value="gemma-4-E2B"):
            for chosen, used in (("", "gemma-4-E2B"), ("gemma-4-E4B", "gemma-4-E4B"), ("deleted since", "gemma-4-E2B")):
                prefs[control_model.GUIDE] = chosen
                self.assertEqual(control_model.guide(store, library), used)


class StuckTests(unittest.TestCase):
    """Through the real window, worker and control loop; the screen, the input and both models are stand-ins."""

    setUpClass = classmethod(desktop.DesktopTests.setUpClass.__func__)
    window = brain.BrainTests.window

    def setUp(self):
        brain.BrainTests.setUp(self)
        self.lines, self.verdict = ["click 300 205"], "YES"
        self.front = self.enterContext(patch.object(drive.apps, "window_pid", return_value=4242))

        async def stream(provider, messages, *, system=None):
            if system.startswith("Verify"):
                yield self.verdict
            else:
                yield (self.lines.pop(0) if self.lines else 'done "complete"') + "\n"

        self.enterContext(patch.object(ChatProvider, "stream", stream))

    def run_with(self, cloud, prompt="Freefall: เปลี่ยนเป็นโหมดวิทยาศาสตร์", mode="auto"):
        self.store.set_preference("web_mode", mode)
        with patch.object(control_model, "helper", return_value=cloud):
            window = self.window()
            window.input.setPlainText(prompt)
            window.send()
            desktop.until(lambda: window.worker is None)
        for messages in cloud.asked:
            self.assertFalse(any(m.images for m in messages))
        return self.store.messages(window.conversation)[-1].content

    def clicks(self):
        return [(e.x, e.y) for e in self.events if e.kind == "mouse_down"]

    def test_a_run_that_goes_well_asks_nobody(self):
        cloud = Cloud()
        self.run_with(cloud)
        self.assertEqual((self.clicks(), cloud.asked), ([(300, 205)], []))

    def test_no_usable_command_twice_then_the_helper_finds_the_button(self):
        self.lines = ["I am thinking about it.", "Still thinking.", 'done "complete"']
        cloud = Cloud("click E1")
        answer = self.run_with(cloud)
        self.assertEqual((self.clicks(), len(cloud.asked)), ([(300, 205)], 1))
        self.assertIn("cloud-model", answer)

    def picks(self, chance, reply='{"action":"click","element":1}'):
        """The local model answers as Fairy's own engine does: JSON, and how likely each word was."""
        self.store.set_preference("drive_json", "json")

        async def stream(provider, messages, *, system=None, action_json=False):
            provider.tokens = []
            if system.startswith("Verify"):
                yield "YES"
            elif self.events:
                yield '{"action":"done","summary":"complete"}'
            else:
                head, digits, tail = re.fullmatch(r"(.*?:)(\d.*\d|\d)(\D*)", reply).groups()
                provider.tokens = [(head, 0.0), (digits, math.log(chance)), (tail, 0.0)]
                yield reply

        self.enterContext(patch.object(ChatProvider, "stream", stream))

    def test_a_guess_is_not_clicked_but_asked_about_first(self):
        session.uia.Internal.snapshot.return_value += '\n │ ├── (300,350) button "Save"'
        self.picks(0.2)
        cloud = Cloud("click E2")
        self.run_with(cloud)
        self.assertEqual((self.clicks(), len(cloud.asked)), ([(300, 350)], 1))

    def test_a_guess_with_nobody_to_ask_is_not_clicked_either(self):
        for cloud, why in ((Cloud(FairyError(Failure.RATE_LIMIT)), "ครบโควตา"), (Cloud(FairyError(Failure.AUTH)), "API key"), (Cloud("unknown"), "ไม่แน่ใจ")):
            self.picks(0.2)
            answer = self.run_with(cloud)
            self.assertIn("ไม่แน่ใจ", answer)
            self.assertIn(why, answer)
            self.assertEqual((self.clicks(), len(cloud.asked)), ([], 1))

    def test_a_sure_choice_is_clicked_and_a_point_is_weighed_like_one(self):
        point, listed = '{"action":"click","x":500,"y":500}', session.uia.Internal.snapshot.return_value
        for reply, chance, screen, clicks, asked in (
            ('{"action":"click","element":1}', 0.9, listed, 1, 0),
            (point, 0.9, listed, 1, 0),
            (point, 0.2, listed, 0, 1),
            (point, 0.2, listed.partition("\n │")[0], 1, 0),  # A game or a drawing: no list to choose from
        ):
            self.events.clear()
            session.uia.Internal.snapshot.return_value = screen
            self.picks(chance, reply)
            self.run_with(cloud := Cloud("unknown"))
            self.assertEqual((len(self.clicks()), len(cloud.asked)), (clicks, asked), (reply, chance))

    def test_an_uncertain_check_is_settled_by_a_control_that_shows_it(self):
        self.verdict = "UNKNOWN"
        cloud = Cloud("done E1")
        self.assertIn("complete", self.run_with(cloud))
        self.assertEqual(len(cloud.asked), 1)

    def mode_menu(self):
        """OK opens a menu; its entry closes it and changes the heading, as in Calculator."""
        begin = session.uia.Internal.snapshot.return_value
        menu = begin + '\n │ ├── (100,400) list item "Scientific Calculator"'
        after = begin + '\n │ ├── (90,40) text "Scientific Calculator mode"'

        async def scan():
            return (begin, menu, after)[min(2, sum(e.kind == "mouse_down" for e in self.events))]

        session.uia.Internal.snapshot.side_effect = scan
        drive.grab.side_effect = lambda _: Image.new("RGB", (800, 600), (len(self.events) * 40 % 256,) * 3)

    def test_what_windows_shows_settles_it_before_the_picture_model_is_asked(self):
        self.mode_menu()
        self.lines, self.verdict = ["I am thinking.", "Still thinking."], "NO"
        cloud = Cloud('target "Scientific"\nclick E1', "done E0")
        answer = self.run_with(cloud)
        self.assertEqual((self.clicks(), len(cloud.asked)), ([(300, 205), (100, 400)], 2))
        self.assertTrue(answer.endswith("\n\nเปลี่ยนเป็นโหมดวิทยาศาสตร์"), answer)
        self.assertIn('Reached: "Scientific"', cloud.asked[1][0].content)
        self.assertNotIn("Scientific Calculator", cloud.asked[1][0].content)  # Its real name stays here

    def test_a_target_counts_as_reached_only_when_windows_shows_it(self):
        with patch.object(drive, "provider_sees", return_value=False):
            planner = drive.Planner(SimpleNamespace(goal="โหมดมืด", provider=None), None)
        planner.aim, planner.done = "Dark", ["click list item 'Dark theme'"]
        entry, other = '(1,1) list item "Dark theme"', '(1,1) list item "Light theme" [selected]'
        for screen, reached in (
            (entry + " [selected]", "Dark"),
            (entry, ""),  # Still there and not chosen
            (entry + '\n(2,2) text "Dark theme"', ""),  # Its own label
            ('(2,2) text "Dark theme is on"', "Dark"),
            ('(2,2) text "Dark themes"', ""),
            (other, ""),
        ):
            planner.screen = screen
            self.assertEqual(planner.reached(), reached, screen)
        planner.done.append("click button 'Close'")
        planner.screen = entry + " [selected]"
        self.assertEqual(planner.reached(), "")  # Something else was pressed since

    def test_a_clear_no_is_not_overruled(self):
        self.verdict = "NO"
        answer = self.run_with(Cloud("done E1"))
        self.assertNotIn("complete", answer)

    def test_a_step_that_keeps_failing_is_told_as_stuck_and_not_as_interrupted(self):
        self.lines = ["click 300 205"] * 8
        answer = self.run_with(Cloud("click E1", "click E1", "click E1"))
        self.assertIn("ทำต่อไม่ได้", answer)
        self.assertIn("ขั้นตอนที่", answer)

    def test_the_names_in_fairys_own_window_are_never_sent(self):
        self.verdict, self.front.return_value = "UNKNOWN", os.getpid()
        cloud = Cloud("done E1")
        self.run_with(cloud)
        self.assertEqual(cloud.asked, [])

    def test_offline_asks_nobody(self):
        self.verdict = "UNKNOWN"
        cloud = Cloud("done E1")
        self.run_with(cloud, mode="offline")
        self.assertEqual(cloud.asked, [])

    def test_a_request_with_a_password_and_a_failing_cloud_end_as_before(self):
        self.verdict = "UNKNOWN"
        cloud = Cloud("done E1")
        self.run_with(cloud, prompt="Freefall: เปลี่ยนรหัสผ่าน")
        self.assertEqual(cloud.asked, [])
        self.lines = ["click 300 205"]
        failing = Cloud(FairyError(Failure.RATE_LIMIT))
        self.assertNotIn("complete", self.run_with(failing))
        self.assertEqual(len(failing.asked), 1)

    def test_the_window_is_not_closed_unasked_and_the_helper_takes_over(self):
        session.uia.Internal.snapshot.return_value += '\n │ ├── (780,10) button "Close Demo" [bounds=760,0,800,20]'
        self.lines = ["click 780 10", 'done "complete"']
        cloud = Cloud("click E1")
        with patch.object(drive, "frame_button", lambda item, hwnd: item.name == "Close Demo"):
            self.run_with(cloud)
        self.assertEqual((self.clicks(), len(cloud.asked)), ([(300, 205)], 1))
        self.assertNotIn("Close Demo", cloud.asked[0][0].content)


class WindowTests(unittest.TestCase):
    def test_which_buttons_close_or_hide_the_window(self):
        def rect(hwnd, ref):
            ref._obj.left, ref._obj.top, ref._obj.right, ref._obj.bottom = 40, 32, 376, 573
            return 1

        def button(name, *bounds):
            return Element(0, 0, "button", name, bounds=bounds)

        with patch.object(drive.ctypes, "windll", SimpleNamespace(user32=SimpleNamespace(GetWindowRect=rect))):
            for name, left in (("Close Calculator", 322), ("ปิด", 322), ("Minimize Calculator", 230), ("ย่อหน้าต่าง", 230)):
                self.assertTrue(drive.frame_button(button(name, left, 33, left + 46, 65), 7), name)
            self.assertFalse(drive.frame_button(button("Close Navigation", 52, 71, 92, 107), 7))
            self.assertFalse(drive.frame_button(button("เปิด", 322, 33, 368, 65), 7))

    def test_the_same_click_twice_is_no_progress(self):
        with patch.object(drive, "provider_sees", return_value=False):
            planner = drive.Planner(SimpleNamespace(goal="เปิดโหมดมืด", provider=None), None)
        lines = ("click 179 82 left x1\n", "click 183 80 left x1\n", "click 500 80 left x1\n", 'type "a"\n', 'type "a"\n', "scroll 1 1 0 5\n", "scroll 1 1 0 5\n")
        self.assertEqual([planner.again(line) for line in lines], [False, True, False, False, True, False, False])

    def test_stops_when_the_window_is_gone_and_another_program_is_in_front(self):
        pids = {1: 10, 2: 20, 3: 10, 4: os.getpid()}
        with patch.object(drive.apps, "window_pid", lambda hwnd: pids.get(hwnd, 0)), patch.object(
            drive, "provider_sees", return_value=False
        ):
            cases = ("เปิดโหมดมืด", 2, True), ("เปิดโหมดมืด", 3, False), ("ปิดโปรแกรม", 2, False), ("เปิดโหมดมืด", 4, True)
            for goal, front, lost in cases:
                planner = drive.Planner(SimpleNamespace(goal=goal, provider=None), SimpleNamespace(target=1))
                planner.worked_in = 1, 10
                self.assertFalse(planner.lost_window(), goal)  # Still there
                pid = pids.pop(1)
                planner.session.target = front
                self.assertEqual(planner.lost_window(), lost, (goal, front))
                pids[1] = pid


if __name__ == "__main__":
    unittest.main()
