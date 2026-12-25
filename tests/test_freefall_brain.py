"""Exercise the actual chat -> worker -> Freefall loop without capturing or posting input."""

import unittest
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image

from fairy.desktop_control import command, first_launch
from fairy.displays import Display
from fairy.freefall import drive as d
from fairy.freefall import session
from fairy.providers import ChatProvider
from tests import test_desktop as desktop


class BrainTests(unittest.TestCase):
    setUpClass = classmethod(desktop.DesktopTests.setUpClass.__func__)
    def window(self):
        window = desktop.DesktopTests.window(self)
        window.freefall_btn.click()
        return window

    def setUp(self):
        desktop.DesktopTests.setUp(self)
        desktop.DesktopTests.chat_model(self)
        self.store.set_preference("web_mode", "offline")
        self.store.set_preference("desktop_control", "1")
        self.events = []
        self.calls = []
        self.enterContext(patch.object(self.vault, "read", return_value=""))
        self.enterContext(
            patch.object(
                d.displays, "list_displays", return_value=[Display("demo", 0, 0, 800, 600, True)]
            )
        )
        self.enterContext(
            patch.object(
                d,
                "grab",
                side_effect=lambda _: Image.new(
                    "RGB", (800, 600), "white" if self.events else "black"
                ),
            )
        )
        self.enterContext(patch.object(d.apps, "foreground", return_value=123))
        self.hit_test = self.enterContext(patch.object(d, "point_hits_window", return_value=True))
        self.enterContext(
            patch(
                "fairy.freefall.core.safety.acting.lock_path",
                return_value=self.db.with_suffix(".lock"),
            )
        )
        self.enterContext(
            patch.object(
                session,
                "WindowsBackend",
                return_value=Mock(post=self.events.append, max_type_chars=1000),
            )
        )
        self.enterContext(
            patch.object(session, "Monitor")
        ).return_value.stopped.is_set.return_value = False
        self.enterContext(
            patch.object(
                session.uia.Internal,
                "snapshot",
                AsyncMock(
                    return_value='Focused Window:\nDemo  0  Normal  800  600  123\nOpened Windows:\nUI Tree:\n ├── window "Demo"\n │ ├── (300,205) button "OK"'
                ),
            )
        )
        self.enterContext(patch.object(d, "ctypes")).windll.user32.GetAsyncKeyState.return_value = 0

        self.instruction = "click 300 205"

        async def stream(provider, messages, *, system=None):
            self.calls.append(system[:15])
            if system.startswith("Verify"):
                yield "YES"
            elif len(self.calls) == 1:
                yield self.instruction[:3]
                yield self.instruction[3:] + "\n"
            else:
                yield 'done "complete"\n'

        self.enterContext(patch.object(ChatProvider, "stream", stream))

    def test_numbered_element_click_reaches_native_target(self):
        self.instruction = "click E1"
        window = self.window()
        window.input.setPlainText("Freefall: click OK")
        window.send()
        desktop.until(lambda: window.worker is None)
        posted = [e for e in self.events if e.kind == "mouse_down"]
        self.assertEqual(len(posted), 1)
        self.assertEqual((posted[0].x, posted[0].y), (300, 205))

    def test_thai_named_button_uses_windows_center_before_model_estimate(self):
        self.instruction = 'done "complete"'
        window = self.window()
        window.input.setPlainText("Freefall: กดปุ่ม OK")
        window.send()
        desktop.until(lambda: window.worker is None)
        clicks = [(e.x, e.y) for e in self.events if e.kind == "mouse_down"]
        self.assertEqual(clicks, [(300, 205)])

    def test_a_chain_runs_each_named_step_once_and_is_then_checked(self):
        session.uia.Internal.snapshot.return_value += '\n │ ├── (300,350) button "Save"'
        d.grab.side_effect = lambda _: Image.new("RGB", (800, 600), (len(self.events) * 40 % 256,) * 3)
        window = self.window()
        window.input.setPlainText("Freefall: กดปุ่ม OK แล้วกด Save")
        window.send()
        desktop.until(lambda: window.worker is None)
        clicks = [(e.x, e.y) for e in self.events if e.kind == "mouse_down"]
        self.assertEqual(clicks, [(300, 205), (300, 350)])
        self.assertTrue(self.calls and all(c.startswith("Verify") for c in self.calls), self.calls)

    def test_thai_duplicate_named_button_does_not_guess(self):
        snapshot = session.uia.Internal.snapshot
        snapshot.return_value += '\n │ ├── (300,350) button "OK"'
        window = self.window()
        window.input.setPlainText("Freefall: กดปุ่ม OK")
        window.send()
        desktop.until(lambda: window.worker is None)
        self.assertFalse(self.events)

    def test_second_monitor_delivers_exact_rechecked_button_center(self):
        screens = [Display("a", 0, 0, 1920, 1080, True), Display("b", 1920, 0, 3840, 1080, False)]
        d.displays.list_displays.return_value = screens
        d.grab.side_effect = lambda boxes: Image.new(
            "RGB", (1920, 1080), "white" if self.events else "black"
        )
        snapshot = session.uia.Internal.snapshot
        first = snapshot.return_value.replace("(300,205)", "(2651,407)")
        snapshot.side_effect = [first] + [first.replace("(2651,407)", "(2653,408)")] * 15
        self.instruction = "click E1"
        self.store.set_preference("drive_edge", "1280")
        window = self.window()
        with patch.object(d, "focused_boxes", return_value=[(1920, 0, 3840, 1080)]):
            window.input.setPlainText("Freefall: click OK")
            window.send()
            desktop.until(lambda: window.worker is None)
        self.assertEqual([(e.x, e.y) for e in self.events], [(2653, 408)] * 3)
        self.assertTrue(all(call.args[0] == [(1920, 0, 3840, 1080)] for call in d.grab.call_args_list))

    def test_click_near_button_edge_prefers_native_then_verified_center(self):
        self.instruction = "click 254 198"
        snapshot = session.uia.Internal.snapshot
        snapshot.return_value += " [bounds=250,190,350,220]"
        window = self.window()
        with (
            patch.object(d.apps, "window_pid", return_value=17),
            patch.object(session.uia.Internal, "invoke_exact", AsyncMock(return_value=False)) as use,
        ):
            window.input.setPlainText("Freefall: click OK")
            window.send()
            desktop.until(lambda: window.worker is None)
            self.assertEqual(use.await_args.args[:4], ("OK", 300, 205, 17))
        clicks = [(e.x, e.y) for e in self.events if e.kind == "mouse_down"]
        self.assertEqual(clicks, [(300, 205)])

    def test_click_near_overlapping_edges_aborts(self):
        self.instruction = "click 254 198"
        snapshot = session.uia.Internal.snapshot
        snapshot.return_value += (
            ' [bounds=250,190,350,220]\n │ ├── (235,205) button "Other" [bounds=210,190,260,220]'
        )
        window = self.window()
        window.input.setPlainText("Freefall: click OK")
        window.send()
        desktop.until(lambda: window.worker is None)
        self.assertFalse(self.events)

    def overlapped(self, top):
        """A button with a hidden one over it, as Chrome reports its toolbar."""
        snapshot = session.uia.Internal.snapshot
        snapshot.return_value += ' [bounds=250,190,350,220]\n │ ├── (305,206) button "Hidden" [bounds=255,186,355,226]'
        shown = AsyncMock(side_effect=lambda x, y, items: next((i for i in items if i.name == top), None))
        press = AsyncMock(side_effect=lambda *a, **k: self.events.append(Mock(kind="native")) or True)
        window = self.window()
        with (
            patch.object(d.apps, "window_pid", return_value=17), patch.object(session.uia.Internal, "on_top", shown),
            patch.object(session.uia.Internal, "invoke_exact", press),
        ):
            window.input.setPlainText("Freefall: กดปุ่ม OK")
            window.send()
            desktop.until(lambda: window.worker is None)
        return [call.args[0] for call in press.await_args_list], self.store.messages(window.conversation)[-1].content

    def test_a_hidden_control_over_the_button_does_not_stop_the_press(self):
        self.assertEqual(self.overlapped("OK")[0], ["OK"])

    def test_a_button_that_is_itself_hidden_is_not_pressed_and_the_reason_is_told(self):
        self.instruction = "wait 100"
        pressed, answer = self.overlapped("Hidden")
        self.assertNotIn("OK", pressed)
        self.assertFalse(pressed)
        self.assertNotIn("โมเดลไม่ได้ส่งคำสั่ง", answer)

    def test_after_the_one_press_asked_for_nothing_else_is_pressed(self):
        """Pause was pressed, the model could not tell from the picture, and two other places were clicked after it."""
        self.store.set_preference("drive_speed", "deliberate")
        asked = []

        async def stream(provider, messages, *, system=None):
            asked.append(system)
            yield "NO" if system.startswith("Verify") else "click 100 100\n"

        window = self.window()
        with patch.object(ChatProvider, "stream", stream):
            window.input.setPlainText("Freefall: กดปุ่ม OK")
            window.send()
            desktop.until(lambda: window.worker is None)
        self.assertEqual([(e.x, e.y) for e in self.events if e.kind == "mouse_down"], [(300, 205)])
        self.assertEqual(len(asked), 1)  # The final check, and nobody was asked what to press next
        self.assertTrue(asked[0].startswith("Verify the requested"))
        self.assertIn("ดูจากหน้าจอไม่ออก", self.store.messages(window.conversation)[-1].content)

    def test_a_press_without_a_visible_change_is_told_and_ends_there_too(self):
        """On a slow PC the screen answered after more than 1.5 s, and another place was clicked meanwhile."""
        d.grab.side_effect = lambda _: Image.new("RGB", (800, 600), "white")
        self.test_after_the_one_press_asked_for_nothing_else_is_pressed()
        said = self.store.messages(self.store.conversations()[0].id)[-1].content
        self.assertIn("ยังไม่เห็นหน้าจอเปลี่ยน", said)

    def test_a_new_window_title_after_the_press_needs_no_model(self):
        """Chrome had opened the page, the model said NO, and the order waiting behind it was dropped."""
        snapshot = session.uia.Internal.snapshot
        plain = snapshot.return_value
        snapshot.side_effect = lambda *a, **k: plain.replace("Demo", "Next page") if self.events else plain
        window = self.window()
        window.input.setPlainText("Freefall: กดปุ่ม OK")
        window.send()
        desktop.until(lambda: window.worker is None)
        self.assertEqual(sum(e.kind == "mouse_down" for e in self.events), 1)
        self.assertFalse(self.calls)
        self.assertNotIn("ดูจากหน้าจอไม่ออก", self.store.messages(window.conversation)[-1].content)

    def test_a_link_that_opened_its_page_ends_the_job(self):
        """The page was open after a second. Fairy looked for the link there, pressed the tab, and said she could not go on."""
        snapshot = session.uia.Internal.snapshot
        page = snapshot.return_value.replace('button "OK"', 'hyperlink "ข่าววันนี้: ฝนตกหนัก"')
        opened = snapshot.return_value.replace("Demo", "ข่าววันนี้").replace('button "OK"', 'tab item "ข่าววันนี้"')
        snapshot.side_effect = lambda *a, **k: opened if self.events else page
        for goal in ("กดลิงก์ ข่าววันนี้", "เปิดลิงก์ข่าววันนี้"):
            self.events.clear()
            asked = []

            async def stream(provider, messages, *, system=None, asked=asked):
                asked.append(system)
                yield "NO" if system.startswith("Verify") else "click E1\n"

            window = self.window()
            with patch.object(ChatProvider, "stream", stream):
                window.input.setPlainText("Freefall: " + goal)
                window.send()
                desktop.until(lambda: window.worker is None)
            self.assertEqual(sum(e.kind == "mouse_down" for e in self.events), 1, goal)
            self.assertEqual(len(asked), 1, goal)  # Which link; that the page opened is Windows' own word
            answer = self.store.messages(window.conversation)[-1].content
            self.assertNotIn("ดูจากหน้าจอไม่ออก", answer)
            self.assertNotIn("ทำต่อไม่ได้", answer)

    def test_the_last_step_of_a_chain_that_windows_confirms_does_not_wait_for_the_model(self):
        """The page was open after a second, and the user waited 13 more for a model that was still loading."""
        self.store.set_preference("drive_speed", "deliberate")
        snapshot = session.uia.Internal.snapshot
        plain = snapshot.return_value + '\n │ ├── (300,350) button "Save"'

        def presses():
            return sum(e.kind == "mouse_down" for e in self.events)

        snapshot.side_effect = lambda *a, **k: plain.replace("Demo", "Saved") if presses() == 2 else plain
        d.grab.side_effect = lambda _: Image.new("RGB", (800, 600), (len(self.events) * 40 % 256,) * 3)
        window = self.window()
        window.input.setPlainText("Freefall: กดปุ่ม OK แล้วกด Save")
        window.send()
        desktop.until(lambda: window.worker is None)
        self.assertEqual((presses(), len(self.calls)), (2, 1))  # Only the first step was looked at

    def test_moved_named_control_is_not_clicked(self):
        self.instruction = "click E1"
        window = self.window()
        original = session.uia.Internal.snapshot.return_value
        moved = original.replace("(300,205)", "(500,400)")
        session.uia.Internal.snapshot.side_effect = [original, moved] + [moved] * 10
        window.input.setPlainText("Freefall: click OK")
        window.send()
        desktop.until(lambda: window.worker is None)
        self.assertFalse(self.events)

    def test_unmarked_click_requires_a_matching_fresh_patch(self):
        self.instruction = "click 400 300"
        window = self.window()
        with patch.object(d, "patch_matches", return_value=False) as review:
            window.input.setPlainText("Freefall: click center")
            window.send()
            desktop.until(lambda: window.worker is None)
            review.assert_called_once()
        self.assertFalse(self.events)

    def test_foreign_window_appears_between_hover_and_press(self):
        self.hit_test.side_effect = lambda *_: not any(e.kind == "mouse_move" for e in self.events)
        window = self.window()
        window.input.setPlainText("Freefall: click OK")
        window.send()
        desktop.until(lambda: window.worker is None)
        self.assertTrue(any(e.kind == "mouse_move" for e in self.events))
        self.assertFalse(any(e.kind == "mouse_down" for e in self.events))

    def test_new_overlapping_button_blocks_click(self):
        self.instruction = "click E1"
        window = self.window()
        original = session.uia.Internal.snapshot.return_value
        overlap = original + '\n │ ├── (302,205) button "Cancel"'
        session.uia.Internal.snapshot.side_effect = [original] + [overlap] * 12
        window.input.setPlainText("Freefall: click OK")
        window.send()
        desktop.until(lambda: window.worker is None)
        self.assertFalse(self.events)
        session.uia.Internal.snapshot.assert_awaited()

    def test_requested_filename_blocks_wrong_row_and_row_swap(self):
        snapshot = session.uia.Internal.snapshot
        two = snapshot.return_value.replace('button "OK"', 'button "Edit" [row=April.xlsx]')
        two += '\n │ ├── (300,350) button "Edit" [row=May.xlsx]'
        for mark, fresh, expected in (
            (1, two, 0),
            (2, two.replace("May.xlsx", "June.xlsx"), 0),
            (2, two, 1),
        ):
            with self.subTest(mark=mark, expected=expected):
                self.calls.clear()
                self.events.clear()
                snapshot.side_effect = [two] + [fresh] * 16
                self.instruction = f"click E{mark}"
                window = self.window()
                window.input.setPlainText("Freefall: กด Edit ของไฟล์ May.xlsx")
                window.send()
                desktop.until(lambda: window.worker is None)
                self.assertEqual(sum(e.kind == "mouse_down" for e in self.events), expected)

    def test_a_step_the_model_cannot_confirm_does_not_end_the_job(self):
        """It ended after the first press of three, though that press had worked."""
        self.store.set_preference("drive_speed", "deliberate")
        calls = []

        async def stream(provider, messages, *, system=None):
            calls.append(system)
            if system.startswith("Verify the individual"):
                yield "UNKNOWN"
            else:
                yield "YES"

        session.uia.Internal.snapshot.return_value += '\n │ ├── (300,350) button "Save"'
        d.grab.side_effect = lambda _: Image.new("RGB", (800, 600), (len(self.events) * 40 % 256,) * 3)
        window = self.window()
        with patch.object(ChatProvider, "stream", stream):
            window.input.setPlainText("Freefall: กดปุ่ม OK แล้วกด Save")
            window.send()
            desktop.until(lambda: window.worker is None)
        clicks = [(e.x, e.y) for e in self.events if e.kind == "mouse_down"]
        self.assertEqual(clicks, [(300, 205), (300, 350)])
        self.assertEqual(sum(c.startswith("Verify the individual") for c in calls), 2)

    def test_a_pause_while_the_user_speaks_does_not_end_the_job(self):
        """The user went on talking just before the press, and the whole job was dropped."""
        from fairy.worker import ChatWorker

        paused = []

        async def pause(worker, session):
            paused.append(1)
            return len(paused) == 1

        window = self.window()
        with patch.object(ChatWorker, "pause_desktop_step", pause):
            window.input.setPlainText("Freefall: กดปุ่ม OK")
            window.send()
            desktop.until(lambda: window.worker is None)
        self.assertTrue(any(e.kind == "mouse_down" for e in self.events), self.store.messages(window.conversation)[-1].content)

    def test_text_windows_shows_in_its_box_needs_no_model(self):
        """It was typed, but the model could not tell from the picture and the user was told it had failed."""
        self.store.set_preference("drive_speed", "deliberate")
        session.uia.Internal.snapshot.return_value += '\n │ ├── (300,350) document "Text editor" [focused]'
        asked = []

        async def stream(provider, messages, *, system=None):
            asked.append(system)
            yield "UNKNOWN"

        async def times(reader, text):
            return int(bool(self.events))

        window = self.window()
        with patch.object(ChatProvider, "stream", stream), patch.object(session.uia.Internal, "times_typed", times):
            window.input.setPlainText('Freefall: พิมพ์ "สวัสดี โลก"')
            window.send()
            desktop.until(lambda: window.worker is None)
        self.assertEqual("".join(e.text for e in self.events if getattr(e, "text", None)), "สวัสดี โลก", (self.store.messages(window.conversation)[-1].content, self.events, asked))
        self.assertFalse(asked)
        self.assertNotIn("ดูจากหน้าจอไม่ออก", self.store.messages(window.conversation)[-1].content)

    def test_what_windows_shows_as_switched_on_outranks_a_model_that_cannot_tell(self):
        """Paint's eraser was chosen, but the model saw no difference in the picture and the job was called failed."""
        self.store.set_preference("drive_speed", "deliberate")
        snapshot, asked = session.uia.Internal.snapshot, []
        plain = snapshot.return_value

        def shown(*args, **kwargs):
            pressed = self.works and any(e.kind == "mouse_down" for e in self.events)
            return plain.replace('button "OK"', 'button "OK" [selected]') if pressed else plain

        async def stream(provider, messages, *, system=None):
            asked.append(system)
            yield "UNKNOWN"

        snapshot.side_effect = shown
        for self.works in (True, False):
            self.events.clear()
            asked.clear()
            window = self.window()
            with patch.object(ChatProvider, "stream", stream):
                window.input.setPlainText("Freefall: กด “OK”")
                window.send()
                desktop.until(lambda: window.worker is None)
            self.assertEqual(sum(e.kind == "mouse_down" for e in self.events), 1)
            self.assertEqual(bool(asked), not self.works)
            answer = self.store.messages(window.conversation)[-1].content
            self.assertEqual("ดูจากหน้าจอไม่ออก" in answer, not self.works, answer)

    def test_button_executes_and_verifies(self):
        window = self.window()
        window.input.setPlainText("click OK")
        window.send()
        desktop.until(lambda: window.worker is None, timeout=15)
        kinds = [e.kind for e in self.events]
        self.assertIn(
            "mouse_down",
            kinds,
            (
                self.calls,
                window.status.text(),
                [m.content for m in self.store.messages(window.conversation)],
            ),
        )
        self.assertEqual(kinds.count("mouse_up"), 1)
        self.assertTrue(any(c.startswith("Verify") for c in self.calls))

    def test_live_calculator_uses_verified_native_lane(self):
        from fairy.window_tools import toggle_live_session

        window = self.window()
        toggle_live_session(window, start_mic=False)
        with (
            patch.object(d.calculator, "foreground_calculator", return_value=123),
            patch.object(d.calculator, "execute", AsyncMock(return_value=200)) as calculate,
        ):
            window.voice.handle_event("final", "กด 25 คูณ 8 เท่ากับ")
            desktop.until(lambda: window.worker is None)
            calculate.assert_awaited_once()
        self.assertFalse(self.calls or self.events)
        self.assertIn("200", self.store.messages(window.conversation)[-1].content)

    def test_arithmetic_opens_calculator_when_other_window_is_active(self):
        from fairy.apps import App
        from fairy.window_tools import toggle_live_session

        window = self.window()
        toggle_live_session(window, start_mic=False)
        calc = App("Calculator", "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App")
        with (
            patch.object(d.apps.installed, "get", return_value=[calc]),
            patch.object(d.calculator, "foreground_calculator", side_effect=[None, 123]),
            patch.object(
                d, "open_app", AsyncMock(return_value=("desktop_opened_result", "Calculator"))
            ) as opened,
            patch.object(d.calculator, "execute", AsyncMock(return_value=13)),
        ):
            window.voice.handle_event("final", "กด 8 บวก 5 เท่ากับ")
            desktop.until(lambda: window.worker is None)
            opened.assert_awaited_once()
        self.assertFalse(self.calls or self.events)

    def test_an_app_opened_while_the_order_was_being_said_is_not_started_again(self):
        from threading import Event, Timer

        from fairy.apps import App
        from fairy.window_tools import toggle_live_session

        window = self.window()
        toggle_live_session(window, start_mic=False)
        calc = App("Calculator", "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App")
        windows, begun = {}, Event()

        def start(app, url=None):
            begun.set()
            Timer(0.5, windows.update, ({123: ("Calculator", r"C:\\Windows\\CalculatorApp.exe")},)).start()

        with (
            patch.object(d.apps.installed, "get", return_value=[calc]),
            patch.object(d.apps, "app_windows", side_effect=lambda: dict(windows)),
            patch.object(d.apps, "start", side_effect=start) as started,
            patch.object(d.calculator, "foreground_calculator", side_effect=lambda: 123 if windows else None),
            patch.object(d.calculator, "execute", AsyncMock(return_value=200)) as calculate,
        ):
            window.voice.handle_event("begin", "")
            window.voice.handle_event("partial", "เปิดเครื่องคิดเลขแล้วกด")
            self.assertTrue(begun.wait(2))  # Before the order is finished
            self.assertIsNone(window.worker)
            window.voice.handle_event("final", "เปิดเครื่องคิดเลขแล้วกด 25 คูณ 8")
            desktop.until(lambda: window.worker is None)
            started.assert_called_once()
            calculate.assert_awaited_once()
        self.assertIn("200", self.store.messages(window.conversation)[-1].content)

    def test_compound_thai_launch_identifies_app_before_typing(self):
        from fairy.apps import App

        calc = App("Calculator", "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App")
        for goal in ("เปิดเครื่องคิดเลขแล้วกด 8 บวก 5", "open calculator and then click 8"):
            self.assertEqual(first_launch(goal, [calc]).app_id, calc.app_id)

    def test_a_missing_app_is_told_and_nothing_is_done_in_the_window_in_front(self):
        from fairy.apps import App

        calc = App("Calculator", "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App")
        # Not called an app, it may be a page of the program in front, such as the calendar of a mail program
        self.assertIsNone(first_launch("เปิดปฏิทิน แล้วกดปุ่ม OK", [calc]))
        with (
            patch.object(d.apps.installed, "get", return_value=[calc]),
            patch.object(d.apps.installed, "retry_missing", return_value=(None, [])),
        ):
            window = self.window()
            window.input.setPlainText("Freefall: เปิดแอปนาฬิกา แล้วกดปุ่ม OK")
            window.send()
            desktop.until(lambda: window.worker is None)
        self.assertFalse(self.calls or self.events)
        self.assertIn("หาแอป “นาฬิกา” ไม่เจอ", self.store.messages(window.conversation)[-1].content)

    def test_simple_open_uses_windows_launcher_not_chat_model(self):
        from fairy.apps import App
        from fairy.window_tools import toggle_live_session

        calculator = App("Calculator", "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App")
        for entry in ("voice", "button", "prefix"):
            window = self.window()
            self.calls.clear()
            with (
                patch.object(d.apps.installed, "get", return_value=[calculator]),
                patch.object(
                    d.apps,
                    "app_windows",
                    return_value={123: ("Calculator", r"C:\Windows\CalculatorApp.exe")},
                ),
                patch.object(d.apps, "start") as start,
            ):
                if entry == "voice":
                    toggle_live_session(window, start_mic=False)
                    window.voice.handle_event("final", "เปิดเครื่องคิดเลข")
                elif entry == "button":
                    window.input.setPlainText("เปิดเครื่องคิดเลข")
                    window.start_freefall()
                else:
                    window.input.setPlainText("Freefall: เปิดเครื่องคิดเลข")
                    window.send()
                desktop.until(lambda: window.worker is None)
                start.assert_not_called()  # It is open already: shown again, not started twice
                self.assertFalse(self.calls or self.events)
            window.close()

    def test_live_navigation_uses_keyboard_without_vision(self):
        from fairy.window_tools import toggle_live_session

        window = self.window()
        self.assertTrue(toggle_live_session(window, start_mic=False))
        with patch.object(d, "grab") as capture:
            window.voice.handle_event("final", "จัดหน้าต่างชิดซ้าย")
            desktop.until(lambda: window.worker is None, timeout=15)
            capture.assert_not_called()
        self.assertFalse(self.calls)
        self.assertEqual(
            [(e.kind, e.key) for e in self.events],
            [("key_down", "cmd"), ("key_down", "left"), ("key_up", "left"), ("key_up", "cmd")],
        )

    def test_live_session_routes_transcribed_action(self):
        from fairy.window_tools import toggle_live_session

        window = self.window()
        self.assertTrue(toggle_live_session(window, start_mic=False))
        window.input.setPlainText("existing unsent draft")
        window.voice.handle_event("final", "click OK")
        desktop.until(lambda: window.worker is None, timeout=15)
        self.assertEqual(sum(e.kind == "mouse_down" for e in self.events), 1)
        self.assertTrue(any(c.startswith("Verify") for c in self.calls))
        self.assertEqual(window.input.toPlainText(), "existing unsent draft")

    def test_mismatched_capture_is_not_sent_to_model(self):
        window = self.window()
        original = d.Screen.grab

        def stale(screen, display, edge):
            image = original(screen, display, edge)
            image.info["foreground"] = 999
            return image

        with patch.object(d.Screen, "grab", stale):
            window.input.setPlainText("Freefall: click OK")
            window.send()
            desktop.until(lambda: window.worker is None, timeout=15)
        self.assertFalse(self.calls)
        self.assertFalse(self.events)

    def test_stale_foreground_frame_cannot_click(self):
        window = self.window()
        original = d.Screen.grab

        def stale(screen, display, edge):
            image = original(screen, display, edge)
            image.info["foreground"] = 999
            return image

        with patch.object(d.Screen, "grab", stale):
            window.input.setPlainText("Freefall: click OK")
            window.send()
            desktop.until(lambda: window.worker is None, timeout=15)
        self.assertFalse(self.events)

    def test_voice_options_show_live_endpoint_setting(self):
        from fairy.voice_ui import VoiceOptions
        from fairy.widgets import Toggle

        window = self.window()
        dialog = VoiceOptions(window.voice)
        try:
            for width, height in [(1366, 768), (1920, 1080)]:
                window.resize(width, height)
                dialog.show()
                desktop.QTest.qWait(25)
                matches = [
                    w
                    for w in dialog.findChildren(Toggle)
                    if w.accessibleName() == window.t("voice_fast_endpoint")
                ]
                self.assertEqual(len(matches), 1)
                self.assertTrue(matches[0].isChecked())
        finally:
            dialog.close()

    def test_preview_modes_never_post_input(self):
        for mode in ("guide", "dry-run"):
            self.store.set_preference("drive_mode", mode)
            self.calls.clear()
            window = self.window()
            window.input.setPlainText("Freefall: click OK")
            window.send()
            desktop.until(lambda: window.worker is None)
            self.assertFalse(self.events)
            self.assertIn(
                window.t("drive_preview_result", value="").strip(),
                self.store.messages(window.conversation)[-1].content,
            )
            window.close()

    def test_local_json_reaches_executor(self):
        self.store.set_preference("drive_json", "json")

        async def stream(provider, messages, *, system=None, action_json=False):
            self.calls.append(system)
            if system.startswith("Verify"):
                yield "YES"
            elif len(self.calls) == 1:
                self.assertTrue(action_json)
                self.assertLessEqual(len(messages[0].images), 1)
                yield '{"action":"click",'
                yield '"x":375,"y":342}'
            else:
                yield '{"action":"done","summary":"OK"}'

        window = self.window()
        with patch.object(ChatProvider, "stream", stream):
            window.input.setPlainText("Freefall: click OK")
            window.send()
            desktop.until(lambda: window.worker is None)
        posted = [e for e in self.events if e.kind == "mouse_down"]
        self.assertEqual(len(posted), 1)
        self.assertAlmostEqual(posted[0].x, 300, delta=2)

    def test_local_zoom_click_maps_back_to_original_control(self):
        self.store.set_preference("drive_json", "json")
        from io import BytesIO

        sizes = []

        async def stream(provider, messages, *, system=None, action_json=False):
            if system.startswith("Verify"):
                yield "YES"
                return
            with Image.open(BytesIO(messages[0].images[0])) as image:
                sizes.append(image.size)
            if len(sizes) == 1:
                yield '{"action":"zoom","x":250,"y":250,"w":250,"h":200}'
            elif len(sizes) == 2:
                yield '{"action":"click","x":500,"y":460}'
            else:
                yield '{"action":"done","summary":"OK"}'

        window = self.window()
        with patch.object(ChatProvider, "stream", stream):
            window.input.setPlainText("Freefall: click OK")
            window.send()
            desktop.until(lambda: window.worker is None, timeout=15)
        self.assertEqual(sizes[:2], [(800, 600), (400, 240)])  # The 200x120 crop, enlarged
        clicks = [e for e in self.events if e.kind == "mouse_down"]
        self.assertEqual(len(clicks), 1)
        self.assertAlmostEqual(clicks[0].x, 300, delta=1)
        self.assertAlmostEqual(clicks[0].y, 205, delta=1)

    def test_full_access_enter_no_dialog(self):
        self.instruction = "press enter"
        window = self.window()
        window.input.setPlainText("Freefall: press Enter")
        window.send()
        desktop.until(lambda: window.worker is None or window.approval_dialog is not None)
        self.assertIsNone(window.approval_dialog)
        self.assertTrue(any(e.kind == "key_down" and e.key == "return" for e in self.events))

    def test_full_access_typing_no_dialog(self):
        self.instruction = 'type "Fairy test"'
        window = self.window()
        window.input.setPlainText("Freefall: type Fairy test")
        window.send()
        desktop.until(lambda: window.worker is None or window.approval_dialog is not None)
        self.assertIsNone(window.approval_dialog)
        self.assertEqual("".join(e.text for e in self.events), "Fairy test")

    def test_full_access_risky_enter_stays_blocked(self):
        self.instruction = "press enter"
        window = self.window()
        window.input.setPlainText("Freefall: confirm payment")
        window.send()
        desktop.until(lambda: window.worker is None or window.approval_dialog is not None)
        self.assertIsNone(window.approval_dialog)
        self.assertFalse(self.events)

    def test_full_access_risky_close_stops_without_dialog(self):
        self.instruction = "press alt+f4"
        window = self.window()
        window.input.setPlainText("Freefall: close the editor")
        window.send()
        desktop.until(lambda: window.worker is None or window.approval_dialog is not None)
        self.assertIsNone(window.approval_dialog)
        self.assertFalse(self.events)

    def test_other_close_still_requires_approval(self):
        self.store.set_preference("desktop_prompt", "1")
        self.enterContext(patch.object(session, "confirm", return_value=True))
        self.instruction = "press alt+f4"
        window = self.window()
        window.input.setPlainText("Freefall: close the editor")
        window.send()
        desktop.until(lambda: window.approval_dialog is not None or window.worker is None)
        self.assertIsNotNone(window.approval_dialog)
        window.approval_dialog.reject()
        desktop.until(lambda: window.worker is None)
        self.assertFalse(self.events)

    def test_named_close_bypasses_model_and_keyboard(self):
        self.store.set_preference("desktop_prompt", "0")
        window = self.window()
        with (
            patch.object(d.normal_close, "matches_app", return_value=True),
            patch.object(d.normal_close, "post_close") as close,
            patch.object(d.normal_close, "window_exists", return_value=False),
        ):
            window.input.setPlainText("Freefall: close Notepad")
            window.send()
            desktop.until(lambda: window.worker is None)
            close.assert_called_once_with(123)
        self.assertFalse(self.calls or self.events)

    def test_shared_mouse_invokes_button_without_moving_pointer(self):
        self.store.set_preference("desktop_shared_mouse", "1")
        window = self.window()
        with (
            patch.object(session.Monitor.return_value, "shared_mouse", True),
            patch.object(d.apps, "window_pid", return_value=7),
            patch.object(
                session.uia.Internal, "invoke_exact", AsyncMock(return_value=True)
            ) as invoke,
        ):
            window.input.setPlainText("Freefall: click OK")
            window.send()
            desktop.until(lambda: window.worker is None)
            invoke.assert_awaited_once()
        self.assertFalse(self.events)

    def test_uncertain_uia_does_not_repeat_using_mouse(self):
        self.store.set_preference("desktop_shared_mouse", "1")
        window = self.window()
        with (
            patch.object(session.Monitor.return_value, "shared_mouse", True),
            patch.object(d.apps, "window_pid", return_value=7),
            patch.object(
                session.uia.Internal, "invoke_exact", AsyncMock(return_value=None)
            ) as invoke,
        ):
            window.input.setPlainText("Freefall: click OK")
            window.send()
            desktop.until(lambda: window.worker is None)
            invoke.assert_awaited_once()
        self.assertFalse(self.events)

    def test_shared_mouse_selects_verified_tab(self):
        self.store.set_preference("desktop_shared_mouse", "1")
        snapshot = session.uia.Internal.snapshot
        snapshot.return_value = snapshot.return_value.replace('button "OK"', 'tab item "Settings"')
        self.instruction = "click E1"
        window = self.window()
        with (
            patch.object(session.Monitor.return_value, "shared_mouse", True),
            patch.object(d.apps, "window_pid", return_value=7),
            patch.object(session.uia.Internal, "invoke_exact", AsyncMock(return_value=True)) as use,
        ):
            window.input.setPlainText("Freefall: click Settings")
            window.send()
            desktop.until(lambda: window.worker is None)
        use.assert_awaited_once()
        self.assertEqual(use.await_args.kwargs["role"], "tab item")
        self.assertFalse(self.events)

    def test_authorized_calculator_close(self):
        self.instruction = "press alt+f4"
        self.store.set_preference("desktop_prompt", "0")
        window = self.window()
        with patch.object(
            d.apps,
            "process_path",
            return_value=r"C:\Program Files\WindowsApps\Microsoft.WindowsCalculator_test\CalculatorApp.exe",
        ):
            window.input.setPlainText("Freefall: close calculator")
            window.send()
            desktop.until(lambda: window.worker is None or window.approval_dialog is not None)
            self.assertIsNone(window.approval_dialog)
        self.assertTrue(any(e.kind == "key_down" and e.key == "f4" for e in self.events))

    def test_prose_is_bounded(self):
        async def prose(provider, messages, *, system=None):
            self.calls.append(system[:15])
            yield "I will click the button."

        window = self.window()
        window.input.setPlainText("Freefall: click OK")
        with patch.object(ChatProvider, "stream", prose):
            window.send()
            desktop.until(lambda: window.worker is None)
        self.assertEqual(len(self.calls), 3)
        self.assertFalse(self.events)
        self.assertIn(
            window.t("freefall_no_action"), self.store.messages(window.conversation)[-1].content
        )

    def test_refuse_typing(self):
        self.typing(False)
        self.assertFalse(self.events)

    def test_allow_typing(self):
        self.typing(True)
        self.assertEqual("".join(e.text for e in self.events), "Fairy ไทย 123")

    def typing(self, approve):
        self.store.set_preference("desktop_prompt", "1")
        self.enterContext(patch.object(session, "confirm", return_value=True))
        self.instruction = 'type "Fairy ไทย 123"'
        window = self.window()
        window.input.setPlainText("คุมจอ: พิมพ์ Fairy ไทย 123")
        window.send()
        desktop.until(lambda: window.approval_dialog is not None or window.worker is None)
        dialog = window.approval_dialog
        self.assertIsNotNone(dialog, self.calls)
        dialog.accept() if approve else dialog.reject()
        desktop.until(lambda: window.worker is None)

    def test_prefix_and_disabled(self):
        for prefix in ("คุมจอ: ", "Freefall: ", "Control screen: "):
            self.assertEqual(command(prefix + "open Notepad").action, "agent")
        self.store.set_preference("desktop_control", "0")
        window = self.window()
        window.freefall_btn.click()
        self.assertTrue(window.control_only)
        self.assertEqual(window.prompt(), "")
        self.assertFalse(window.send())
        window.input.setPlainText("Freefall: click OK")
        window.send()
        self.assertIsNone(window.worker)
        self.assertFalse(self.calls or self.events)
