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
