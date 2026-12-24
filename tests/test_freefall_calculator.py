"""Controlled Calculator lane tests; no real Windows events are posted."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fairy.desktop_errors import DesktopError
from fairy.freefall import calculator as c


class CalculatorTests(unittest.IsolatedAsyncioTestCase):
    def test_parser(self):
        for goal, answer in [
            ("เปิดเครื่องคิดเลขแล้วกด 8 บวก 5 เท่ากับ", 13),
            ("กด 25 คูณ 8 เท่ากับ", 200),
            ("calculate 3-7", -4),
            ("calculate 144/12", 12),
            ("กดเครื่องคิดเลขห้าคูณสามเท่ากับ.", 15),
            ("คำนวณหนึ่งพันสองร้อยห้าสิบคูณสิบสอง", 15000),
            ("กดยี่สิบเอ็ดลบสิบเท่ากับเท่าไหร่", 11),
        ]:
            self.assertEqual(c.parse(goal).answer, answer)
        for goal in (
            "calculate 2/0",
            "calculate 2/3",
            "calculate 1+2 then open Chrome",
            "type 4+5",
            "กดห้าห้าบวกหนึ่ง",
        ):
            self.assertIsNone(c.parse(goal))

    async def test_ui_buttons_and_result(self):
        plan = c.parse("กด 8 บวก 5 เท่ากับ")
        actions = []
        root = Mock()
        root.TextControl.return_value.Name = "Display is 13"

        def button(AutomationId, **kwargs):
            control = Mock(IsEnabled=True, IsOffscreen=False)
            control.GetInvokePattern.return_value.Invoke.side_effect = lambda waitTime: actions.append(
                AutomationId
            )  # The library waits 0.5 s after a press unless told otherwise
            return control

        root.ButtonControl.side_effect = button
        reader = Mock()
        reader.library.return_value.ControlFromHandle.return_value = root
        reader._guarded.side_effect = lambda work: work()
        session = SimpleNamespace(reader=reader, target=None, check=Mock(), validate_target=Mock())
        with (
            patch.object(c.apps, "foreground", return_value=9),
            patch.object(c.apps, "app_windows", return_value={9: ("Calculator", "Calculator.exe")}),
            patch.object(c.apps, "window_belongs", return_value=True),
        ):
            self.assertEqual(await c.execute(session, plan), 13)
            self.assertEqual(actions, list(plan.buttons))
            actions.clear()
            root.TextControl.return_value.Name = "Display is 12"
            with self.assertRaises(DesktopError):
                await c.execute(session, plan)
            self.assertEqual(actions, list(plan.buttons))

    async def test_unrelated_window_does_not_mutate(self):
        session = Mock()
        with (
            patch.object(c.apps, "foreground", return_value=9),
            patch.object(c.apps, "app_windows", return_value={9: ("ChatGPT", "chrome.exe")}),
            patch.object(c.apps, "window_belongs", return_value=False),
        ):
            self.assertIsNone(await c.execute(session, c.parse("calculate 8+5")))
        session.reader.library.assert_not_called()
