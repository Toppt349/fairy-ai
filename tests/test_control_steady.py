"""What ended a screen-control job though nothing was wrong: a slow check, a window that changed, a press Windows did not confirm."""

import asyncio
import math
import time
import unittest
from unittest.mock import AsyncMock, patch

from PIL import Image

from fairy.agent import Element
from fairy.core import Failure, FairyError
from fairy.displays import Display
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

    def test_another_store_app_is_another_program(self):
        """Windows gives the windows of all Store apps to one process, the frame: here 50."""
        with (
            patch.object(d.apps, "window_pid", return_value=50),
            patch.object(d.apps, "window_pids", side_effect=lambda hwnd: {50, 99 if hwnd == 456 else 17}),
        ):
            self.assertIn("ไม่ไปกดหน้าต่างอื่น", self.while_reading())
            self.assertFalse(self.events)
            self.flip = None
            with patch.object(d.apps, "window_pids", return_value={50, 17}):  # A second window of the same one
                self.while_reading()
            self.assertEqual(self.presses(), [(300, 205)])

    def test_a_program_the_job_opened_is_one_it_works_in(self):
        self.enterContext(patch.object(d.apps, "process_path", side_effect=lambda pid: self.path if pid == 99 else "C:/Demo.exe"))
        self.enterContext(patch.object(d.apps, "window_title", return_value="Untitled"))
        for step, self.path, ours in (
            ({"do": "open_app", "name": "Notes"}, "C:/Notes.exe", True),
            ({"do": "open_app", "name": "Notes"}, "C:/Chat.exe", False),  # A message came up just then
            ({"do": "open_url", "url": "https://example.com"}, "C:/chrome.exe", True),
            ({"do": "open_url", "url": "https://example.com"}, "C:/Chat.exe", False),
        ):
            with self.subTest(step=step["do"], path=self.path):
                self.flip = None
                self.assertEqual(self.open(step), {17, 99} if ours else {17})

    def open(self, step):
        """A job that opens something, and window 456 comes up. Returns the programs it counts as its own."""
        self.program = 99

        async def opened(executor, cmd):
            self.change(0)
            return d.ExecResult(cmd, posted_t=executor.clock.now(), injected=True), step

        planners = []
        real = d.Planner.observe

        async def look(planner, frame):
            planners.append(planner)
            return await real(planner, frame)

        async def stream(provider, messages, *, system=None):
            yield "YES" if system.startswith("Verify") else 'done "x"\n' if self.up() else 'open "Notes"\n'

        with patch.object(d.DriveExecutor, "open_target", opened), patch.object(d.Planner, "observe", look):
            self.order("click Notes and look", stream)
        return planners[-1].programs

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


class Neighbours(Steady):
    """A risky control beside the right one. Only the right one is judged, and only when nothing speaks against it."""

    EDIT = (300, 205, "button", "Edit", (270, 190, 330, 220))

    def press(self, *rows, order="กดปุ่ม Edit", at=None, shown=True):
        """Give the order; at: where a model points instead. Returns the presses. shown: what Windows says is at the pixel."""
        self.events.clear()
        d.grab.side_effect = lambda _: Image.new("RGB", (800, 600), (60 * len(self.presses()),) * 3)
        session.uia.Internal.snapshot.return_value = tree(*rows)
        asked = []

        async def on_top(reader, x, y, items):
            asked.append((x, y))
            if shown is True:  # As on a real screen: the smallest one there
                items = sorted(d.targeting.hits(items, (x, y)), key=lambda i: i.bounds[2] - i.bounds[0])
            return next((i for i in items if shown is True or i.name == shown), None)

        async def stream(provider, messages, *, system=None):
            yield "YES" if system.startswith("Verify") else 'done "x"\n' if self.presses() else f"click {at[0]} {at[1]}\n"

        with (
            patch.object(session.uia.Internal, "on_top", on_top), patch.object(session.uia.Internal, "invoke_exact", return_value=False),
        ):
            self.said = self.order(order, stream if at else None)
        self.asked = asked
        return self.presses()

    def test_the_right_button_is_pressed_beside_a_risky_one_in_both_languages(self):
        for name, other in (("Edit", "Delete"), ("แก้ไข", "ลบ"), ("Edit", "Card number")):
            for left in (True, False):
                with self.subTest(name=name, other=other, left=left):
                    x = 272 if left else 328
                    risky = (x, 205, "button", other, (x - 14, 190, x + 14, 220))
                    right = (300, 205, "button", name, (288, 190, 312, 220))
                    self.assertEqual(self.press(right, risky, order=f"กดปุ่ม {name}"), [(300, 205)])
                    self.assertEqual(self.asked[-1], (300, 205))  # Windows was asked what is there, just before
                    # And the risky one itself is refused as ever, with the harmless one beside it
                    pressed = self.press(right, risky, order=f"กดปุ่ม {other}")
                    self.assertNotIn((x, 205), pressed)
                    if other != "Card number":  # Its name is never told to a model, and the one here takes the first it sees
                        self.assertEqual(pressed, [])

    def test_a_risky_edge_within_four_pixels_keeps_the_old_rule(self):
        for left, pressed in ((303, False), (308, True)):  # The press is at 300
            delete = (left + 16, 205, "button", "Delete", (left, 190, left + 32, 220))
            self.assertEqual(bool(self.press((300, 205, "button", "Edit", (600 - left, 190, left, 220)), delete)), pressed, left)
        for edge, clear in ((303, False), (304, True)):  # The limit itself, on all four sides
            for turn in (lambda x, y: (x, y), lambda x, y: (y, x), lambda x, y: (600 - x, y), lambda x, y: (y, 600 - x)):
                (left, top), (right, bottom) = turn(edge, 290), turn(edge + 20, 310)
                box = min(left, right), min(top, bottom), max(left, right), max(top, bottom)
                edit = Element(300, 300, "button", "Edit", bounds=(280, 280, 320, 320))
                delete = Element((box[0] + box[2]) // 2, (box[1] + box[3]) // 2, "button", "Delete", bounds=box)
                self.assertEqual(d.DriveExecutor.clear_of_risk((300, 300), [edit, delete]), edit if clear else None, (edge, box))

    def test_overlapping_edges_keep_the_old_rule(self):
        self.assertEqual(self.press(self.EDIT, (320, 205, "button", "Delete", (290, 190, 350, 220))), [])
        # Harmless over harmless, with a risky one near: which of the two it is, is not certain
        delete = (322, 232, "button", "Delete", (312, 224, 332, 240))
        self.assertEqual(self.press(self.EDIT, delete), [(300, 205)])
        for more in ((313, 205, "button", "More", (290, 190, 336, 220)), (313, 205, "button", "More")):  # Or its edges are not told
            self.assertEqual(self.press(self.EDIT, more, delete), [])

    def test_a_control_without_a_name_keeps_the_old_rule(self):
        nameless = (300, 205, "button", "", (270, 190, 330, 220))
        delete = (328, 230, "button", "Delete", (318, 222, 338, 240))
        self.assertEqual(self.press(nameless, delete, order="click the pencil", at=(300, 205)), [])
        items = [Element(300, 205, "button", " ", bounds=(270, 190, 330, 220))]
        self.assertIsNone(d.DriveExecutor.clear_of_risk((300, 205), items))

    def test_a_control_inside_a_larger_one(self):
        delete = (326, 205, "button", "Delete", (316, 190, 336, 220))
        edit = (300, 205, "button", "Edit", (290, 190, 310, 220))
        row = (400, 205, "list item", "Report", (100, 180, 700, 230))
        self.assertEqual(self.press(row, edit, delete), [(300, 205)])
        risky = (400, 205, "list item", "Delete all reports", (100, 180, 700, 230))
        self.assertEqual(self.press(risky, edit, delete), [])
        # The larger one is meant, and its middle is on the risky one inside it
        whole = (326, 205, "button", "Report", (200, 180, 452, 230))
        self.assertEqual(self.press(whole, delete, order="กดปุ่ม Report"), [])

    def test_what_windows_shows_at_the_pixel_decides(self):
        delete = (328, 205, "button", "Delete", (314, 190, 342, 220))
        edit = (300, 205, "button", "Edit", (288, 190, 312, 220))
        self.assertEqual(self.press(edit, delete, shown="Delete"), [])  # Something else lies there
        self.assertEqual(self.press(edit, delete, shown=None), [])  # Windows cannot tell

    def test_rectangles_in_another_scale_keep_the_old_rule(self):
        """At 150 percent a program may report its places in units of its own: they do not hold the point then."""
        edit = (300, 205, "button", "Edit", (192, 126, 208, 146))
        self.assertEqual(self.press(edit, (328, 205, "button", "Delete", (209, 126, 228, 146))), [])

    def test_a_place_only_the_picture_shows_keeps_the_old_rule(self):
        delete = (328, 205, "button", "Delete", (318, 190, 338, 220))
        self.assertEqual(self.press(delete, order="click the star", at=(300, 205)), [])
        # Inside a long row, away from its middle: only the picture says what is there
        row = (300, 205, "list item", "Report", (200, 190, 400, 220))
        delete = (272, 205, "button", "Delete", (262, 190, 282, 220))
        self.assertEqual(self.press(row, delete, order="click the star", at=(250, 205)), [])


class Unread(Steady):
    """The names of the controls could not be read in time, though the program has them."""

    NAMED = tree((300, 205, "button", "OK"), (600, 400, "button", "Other"), (100, 100, "button", "More"), (700, 100, "button", "Help"))

    def setUp(self):
        super().setUp()
        self.store.set_preference("drive_json", "json")
        self.enterContext(patch.object(session.browser_cdp, "cdp_snapshot", AsyncMock(return_value=None)))
        self.looks = 0

    def order(self, text, read, sure=0.1):
        """read(number of the look): what the scan gives. The model points at an empty place, this sure of it."""
        self.events.clear()
        self.looks = 0

        def look(*a, **k):
            self.looks += 1
            return read(self.looks)

        async def stream(provider, messages, *, system=None, action_json=False):
            if system.startswith("Verify"):
                yield "YES"
                return
            provider.tokens = [('{"action":"click","x":', 0.0), ("7", math.log(sure)), ('50,"y":660}', 0.0)]
            yield '{"action":"click","x":750,"y":660}' if len(self.presses()) < text.count("กด") else '{"action":"done","summary":"x"}'

        session.uia.Internal.snapshot.side_effect = look
        d.grab.side_effect = lambda _: Image.new("RGB", (800, 600), (60 * len(self.presses()),) * 3)
        return super().order(text, stream)

    def test_one_failed_look_is_repeated_and_the_named_button_pressed(self):
        self.order("กดปุ่ม OK", lambda look: self.NAMED if look > 1 else None)
        self.assertEqual(self.presses(), [(300, 205)])

    def test_no_unsure_press_where_names_were_read_before(self):
        """A program that has names, and gives none for the rest of the job: the picture alone must then be sure."""
        said = self.order("กดปุ่ม OK แล้วกดดาว", lambda look: None if self.presses() else self.NAMED)
        self.assertEqual(self.presses(), [(300, 205)])
        self.assertIn("ไม่แน่ใจ", said)

    def test_a_game_that_never_gives_names_is_played_as_before(self):
        """Its picture is all there is. Only the first look is taken twice, so its play is not slower."""
        self.order("กดดาว", lambda look: None)
        self.assertEqual(len(self.presses()), 1)
        self.assertEqual(self.looks, 4)  # Before, the third


class SmallFailures(Steady):
    def stars(self, number):
        """Press this many things that only a wide picture shows, each after a close-up. Returns (presses, close-ups)."""
        self.events.clear()
        self.store.set_preference("drive_json", "json")
        d.displays.list_displays.return_value = [Display("demo", 0, 0, 1920, 1080, True)]
        d.grab.side_effect = lambda _: Image.new("RGB", (1920, 1080), (len(self.presses()) * 40 % 256,) * 3)
        session.uia.Internal.snapshot.return_value = tree()
        closeups = []

        async def stream(provider, messages, *, system=None, action_json=False):
            if system.startswith("Verify"):
                yield "YES"
            elif system.startswith("The image is a close-up"):
                closeups.append(1)
                yield '{"action":"click","x":500,"y":500}'
            elif len(self.presses()) < number:
                yield f'{{"action":"click","x":{100 + 100 * len(self.presses())},"y":500}}'
            else:
                yield '{"action":"done","summary":"x"}'

        self.order("กดดาวทุกดวงจากซ้ายไปขวา", stream)
        return len(self.presses()), len(closeups)

    def test_close_ups_are_renewed_after_a_press_that_changed_something(self):
        self.assertEqual(self.stars(5), (5, 5))

    def test_close_ups_have_a_limit_for_the_whole_job(self):
        with patch.object(d, "MORE_CLOSEUPS", 2):
            self.assertEqual(self.stars(8), (5, 5))

    def test_a_model_that_fails_once_is_asked_again_before_anything_was_done(self):
        for code, fails, presses in ((Failure.INCOMPLETE, 1, 1), (Failure.UNAVAILABLE, 1, 1), (Failure.INCOMPLETE, 2, 0), (Failure.AUTH, 1, 0)):
            self.events.clear()
            asked = []

            async def stream(provider, messages, *, system=None, asked=asked, code=code, fails=fails):
                if system.startswith("Verify"):
                    yield "YES"
                    return
                asked.append(1)
                if len(asked) <= fails:
                    raise FairyError(code)
                yield 'done "x"\n' if self.presses() else "click E1\n"

            with self.subTest(code=code, fails=fails):
                self.order("click OK", stream)
                self.assertEqual(len(self.presses()), presses)
                if not presses:
                    self.assertEqual(len(asked), fails)

    def pictures(self, fails, when):
        """So many pictures fail one after the other, from the moment when() is true."""
        self.events.clear()
        self.thinking, failed = False, []

        def grab(_):
            if when() and len(failed) < fails:
                failed.append(1)
                raise OSError("screen grab failed")
            return Image.new("RGB", (800, 600), "white" if self.events else "black")

        async def stream(provider, messages, *, system=None):
            if system.startswith("Verify"):
                yield "YES"
                return
            self.thinking = True
            await asyncio.sleep(1)
            yield 'done "x"\n' if self.presses() else "click E1\n"

        d.grab.side_effect = grab
        with self.assertLogs(d.LOG, "INFO") as log:
            self.order("click OK", stream)
        self.log = "\n".join(log.output)
        return len(self.presses())

    def test_one_failed_picture_does_not_end_the_job(self):
        self.assertEqual(self.pictures(1, lambda: self.thinking), 1)
        self.assertIn("status=done", self.log)

    def test_two_failed_pictures_or_one_after_a_press_do(self):
        self.assertEqual(self.pictures(2, lambda: self.thinking), 0)
        self.assertRegex(self.log, "reason=.*Capture lost")
        self.pictures(1, self.presses)  # What the press did is not known then
        self.assertRegex(self.log, "reason=.*Capture lost")

    def test_the_log_tells_why_a_job_ended_and_no_names(self):
        session.uia.Internal.snapshot.return_value = tree((300, 205, "button", "Delete Holiday plans"), title="Private letter")
        with self.assertLogs(d.LOG, "INFO") as log:
            self.order("กดปุ่ม Delete Holiday plans")
        ended = next(line for line in log.output if "Freefall Brain status" in line)
        self.assertIn("reason=freefall_full_access_blocked/Sensitive action stopped", ended)
        for word in ("Holiday", "Private", "letter"):
            self.assertNotIn(word, ended)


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
