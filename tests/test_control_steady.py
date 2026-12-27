"""What ended a screen-control job though nothing was wrong: a slow check, a window that changed, a press Windows did not confirm."""

import asyncio
import time
import unittest
from unittest.mock import patch

from PIL import Image

from fairy.freefall import drive as d
from fairy.freefall import session
from fairy.providers import ChatProvider
from tests import test_desktop as desktop
from tests import test_freefall_brain as brain


def tree(*rows, title="Demo"):
    """A window as UI Automation reads it. rows: (x, y, role, name), and the rectangle when it matters."""
    head = f'Focused Window:\n{title}  0  Normal  800  600  123\nOpened Windows:\nUI Tree:\n ├── window "{title}"'
    return head + "".join(
        f'\n │ ├── ({x},{y}) {role} "{name}"' + (f" [bounds={','.join(map(str, box[0]))}]" if box else "") for x, y, role, name, *box in rows
    )


class Steady(unittest.TestCase):
    setUpClass = classmethod(desktop.DesktopTests.setUpClass.__func__)
    window = brain.BrainTests.window

    def setUp(self):
        brain.BrainTests.setUp(self)
        self.enterContext(patch.object(d.apps, "window_pid", return_value=17))
        self.enterContext(patch.object(session, "window_row", return_value="Demo  0  Normal  800  600  123"))

    def presses(self):
        return [(e.x, e.y) for e in self.events if e.kind == "mouse_down"]

    def begin(self, text, stream=None):
        """Give an order; returns the window, whose worker is at it."""
        if stream:
            self.enterContext(patch.object(ChatProvider, "stream", stream))
        window = self.window()
        window.input.setPlainText("Freefall: " + text)
        window.send()
        self.told = []
        window.worker.research_step.connect(self.told.append)
        return window

    def order(self, text, stream=None, seconds=30):
        """Give an order and wait for its end; returns the answer."""
        window = self.begin(text, stream)
        desktop.until(lambda: window.worker is None, timeout=seconds)
        return self.store.messages(window.conversation)[-1].content


class Unconfirmed(Steady):
    """A press through Windows that was made, but that Windows did not confirm."""

    def test_the_job_goes_on_and_nothing_is_pressed_twice(self):
        session.uia.Internal.snapshot.return_value = tree(
            (300, 205, "tab item", "Settings", (250, 190, 350, 220)), (300, 350, "button", "Save", (250, 335, 350, 365))
        )
        pressed = []

        async def invoke(reader, name, *a, **k):
            pressed.append(name)
            reader.pressed = True
            return None if name == "Settings" else True

        for shown in ("changes", "stands still"):
            pressed.clear()
            d.grab.side_effect = lambda _, still=shown == "stands still": Image.new("RGB", (800, 600), "white" if still else (60 * len(pressed),) * 3)
            with self.subTest(shown), patch.object(session.uia.Internal, "invoke_exact", invoke):
                self.order("กด Settings แล้วกด Save")
                self.assertEqual(pressed, ["Settings", "Save"])
        self.assertFalse(self.events)  # And never once more with the mouse

    def test_a_model_that_asks_for_the_same_press_again_does_not_get_it(self):
        session.uia.Internal.snapshot.return_value = tree((300, 205, "tab item", "Settings", (250, 190, 350, 220)))
        d.grab.side_effect = lambda _: Image.new("RGB", (800, 600), "white")
        pressed = []

        async def invoke(reader, name, *a, **k):
            pressed.append(name)
            reader.pressed = True

        async def stream(provider, messages, *, system=None):
            yield "UNKNOWN" if system.startswith("Verify") else "click E1\n"

        with patch.object(session.uia.Internal, "invoke_exact", invoke):
            self.order("click Settings, then look at the page", stream)
        self.assertEqual(pressed, ["Settings"])
        self.assertFalse(self.events)

    def test_a_dialog_that_holds_the_press_is_worked_in(self):
        """Save opens a dialog of the program, and Windows answers the press only once that is closed."""
        import threading
        from types import SimpleNamespace

        closed, pressed = threading.Event(), []
        self.addCleanup(closed.set)
        rows = {"Export": (300, 205, "button", "Export", (250, 190, 350, 220)), "Keep": (300, 350, "button", "Keep", (250, 335, 350, 365))}

        def press(name):
            pressed.append(name)
            closed.wait(20)

        def control(x, y):
            name = next(n for n, row in rows.items() if (row[0], row[1]) == (x, y))
            return SimpleNamespace(
                Name=name, ProcessId=17, ControlTypeName="ButtonControl", IsEnabled=True, IsOffscreen=False, IsPassword=False, AutomationId="",
                GetInvokePattern=lambda: SimpleNamespace(Invoke=lambda: press(name)), GetParentControl=lambda: None,
            )

        library = SimpleNamespace(ControlFromPoint=control, UIAutomationInitializerInThread=threading.Lock)
        self.enterContext(patch.object(session.uia.Internal, "library", return_value=library))
        self.enterContext(patch.object(d.apps, "foreground", side_effect=lambda: 456 if pressed else 123))
        session.uia.Internal.snapshot.side_effect = lambda *a, **k: (
            tree(rows["Keep"], title="Export as") if pressed else tree(rows["Export"])
        )
        d.grab.side_effect = lambda _: Image.new("RGB", (800, 600), (60 * len(pressed) + 60 * len(self.presses()),) * 3)
        began = time.monotonic()
        self.order("กด Export แล้วกด Keep")
        self.assertEqual(pressed, ["Export"])
        self.assertEqual(self.presses(), [(300, 350)])  # The first call still hangs, so this one is made with the mouse
        self.assertLess(time.monotonic() - began, 12)
        self.assertFalse(closed.is_set())  # The worker ended while the dialog was still open


class WindowChanges(Steady):
    """Window 456 comes to the front in place of 123 at a bad moment. Which program it belongs to decides."""

    def setUp(self):
        super().setUp()
        self.flip, self.back, self.program = None, None, 17
        self.enterContext(patch.object(d.apps, "foreground", side_effect=lambda: 456 if self.up() else 123))
        self.enterContext(patch.object(d.apps, "window_pid", side_effect=lambda hwnd: self.program if hwnd == 456 else 17))

    def up(self):
        now = time.monotonic()
        return bool(self.flip) and now >= self.flip and not (self.back and now >= self.back)

    def change(self, after, stays=None):
        if self.flip is None:
            self.flip = time.monotonic() + after
            self.back = self.flip + stays if stays else None

    def while_reading(self, stays=None):
        self.events.clear()
        self.flip = self.back = None

        async def read(*a, **k):
            self.change(0.15, stays)
            await asyncio.sleep(0.3)
            return tree((300, 205, "button", "OK"))

        session.uia.Internal.snapshot.side_effect = read
        return self.order("กดปุ่ม OK")

    def while_thinking(self):
        async def stream(provider, messages, *, system=None):
            if system.startswith("Verify"):
                yield "YES"
                return
            self.change(0.4)
            await asyncio.sleep(1)
            yield 'done "x"\n' if self.presses() else "click E1\n"

        return self.order("click OK", stream)

    def test_another_window_of_the_program_is_looked_at_and_pressed_in_once(self):
        self.while_reading()
        self.assertEqual(self.presses(), [(300, 205)])
        self.while_reading(stays=0.4)  # A menu or a hint that comes and goes
        self.assertEqual(self.presses(), [(300, 205)])

    def test_the_same_while_the_model_thinks(self):
        self.while_thinking()
        self.assertEqual(self.presses(), [(300, 205)])

    def test_a_window_of_another_program_ends_the_job_and_the_reason_is_told(self):
        self.program = 99  # A chat, a notification, a question of Windows for a password
        for ended in (self.while_reading, self.while_thinking):
            self.flip = None
            self.assertIn("ไม่ไปกดหน้าต่างอื่น", ended())
            self.assertFalse(self.events)

    def test_a_program_the_job_opened_is_one_it_works_in(self):
        self.program = 99

        async def opened(executor, cmd):
            self.change(0)
            return d.ExecResult(cmd, posted_t=executor.clock.now(), injected=True), {"do": "open_app", "name": "Notes"}

        planners = []
        real = d.Planner.observe

        async def look(planner, frame):
            planners.append(planner)
            return await real(planner, frame)

        async def stream(provider, messages, *, system=None):
            yield "YES" if system.startswith("Verify") else 'done "x"\n' if self.up() else 'open "Notes"\n'

        with patch.object(d.DriveExecutor, "open_target", opened), patch.object(d.Planner, "observe", look):
            self.order("click Notes and look", stream)
        self.assertEqual(planners[-1].programs, {17, 99})
        self.assertTrue(planners[-1].ours())

    def test_the_rest_of_a_text_never_goes_into_a_new_window(self):
        def post(event):
            self.events.append(event)
            if event.text:
                self.change(0)  # A dialog of the same program, after the first letters

        session.WindowsBackend.return_value.post = post
        session.uia.Internal.snapshot.return_value += '\n │ ├── (300,350) edit "Name" [focused]'
        self.instruction = 'type "abcdefgh"'
        self.order("พิมพ์ abcdefgh")
        self.assertEqual("".join(e.text for e in self.events if e.text), "a")

    def test_windows_that_keep_changing_end_the_job(self):
        turn = [0]

        async def read(*a, **k):
            turn[0] += 1
            self.flip, self.back = (None, None) if self.up() else (time.monotonic(), None)
            return tree((300, 205, "button", "OK"))

        session.uia.Internal.snapshot.side_effect = read
        self.order("กดปุ่ม OK")
        self.assertFalse(self.events)
        self.assertLessEqual(turn[0], 4)


class FinalCheck(Steady):
    def setUp(self):
        super().setUp()
        d.grab.side_effect = lambda _: Image.new("RGB", (800, 600), "white")  # Nothing to see: the model is asked
        self.checking = False

    def slow(self, seconds):
        async def stream(provider, messages, *, system=None):
            if system.startswith("Verify the requested"):
                self.checking = True
                await asyncio.sleep(seconds)
                yield "YES"
            elif system.startswith("Verify"):
                yield "UNKNOWN"
            else:
                yield 'done "x"\n' if self.presses() else "click E1\n"

        return stream

    def test_a_slow_final_check_is_waited_for_and_the_user_sees_that_it_checks(self):
        """Of 14 jobs with an unclear end, 8 ended 8.0 s into this check, though every step had been made."""
        window = self.begin("click OK, then look", self.slow(8.5))
        desktop.until(lambda: self.checking)
        desktop.QTest.qWait(200)
        self.assertEqual(self.told[-1], "desktop_verifying")
        desktop.until(lambda: window.worker is None, timeout=20)
        self.assertNotIn("ดูจากหน้าจอไม่ออก", self.store.messages(window.conversation)[-1].content)

    def test_stop_ends_a_long_final_check_at_once(self):
        window = self.begin("click OK, then look", self.slow(60))
        desktop.until(lambda: self.checking)
        began = time.monotonic()
        window.worker.cancel()
        desktop.until(lambda: window.worker is None)
        self.assertLess(time.monotonic() - began, 1)

    def test_what_changes_while_a_press_through_windows_is_still_answered_counts(self):
        """uiautomation waits half a second after each press. The screen had changed by then, and the model was asked for nothing."""
        pressed = []

        async def invoke(reader, name, *a, **k):
            pressed.append(name)
            await asyncio.sleep(0.6)
            return True

        d.grab.side_effect = lambda _: Image.new("RGB", (800, 600), "white" if pressed else "black")
        session.uia.Internal.snapshot.return_value = tree((300, 205, "button", "OK", (250, 190, 350, 220)))
        with patch.object(session.uia.Internal, "invoke_exact", invoke):
            answer = self.order("กดปุ่ม OK", self.slow(0))
        self.assertEqual(pressed, ["OK"])
        self.assertFalse(self.checking)
        self.assertIn("หน้าจอเปลี่ยนตาม", answer)


if __name__ == "__main__":
    unittest.main()
