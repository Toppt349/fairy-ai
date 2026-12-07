"""The timing summary reads the control log the way the controller writes it."""

import unittest

from tools.control_timing import report, summarize

LOG = """2026-12-05 17:56:32,319 Windows-MCP session started
2026-12-05 17:56:32,325 Windows-MCP ControlStatus returned in 0.00s
2026-12-05 17:56:32,478 Agent read the screen in 0.15s (1799 chars, 1 by UI Automation)
2026-12-05 17:56:32,479 Agent model answered in 4.0s
2026-12-05 17:56:33,002 UIA _type: value
2026-12-05 17:56:33,100 Windows-MCP Click returned in 0.25s
2026-12-05 17:56:33,200 UIA _click: not drivable, using the mouse
2026-12-05 17:56:34,000 Agent model answered in 6.0s""".splitlines()


class Timing(unittest.TestCase):
    def test_each_part_is_counted_on_its_own(self):
        times, uia = summarize(LOG)
        self.assertEqual(times["model"], [4.0, 6.0])
        self.assertEqual(times["screen"], [0.15])
        self.assertEqual(
            times["windows-mcp"], [0.25]
        )  # ControlStatus and the session lines are not actions
        self.assertEqual(uia, {"without the mouse": 1, "mouse": 1})

    def test_the_report_says_what_it_found_and_what_is_missing(self):
        text = report(*summarize(LOG[:4]))
        self.assertIn("screen", text)
        self.assertIn("windows-mcp  no lines", text)


if __name__ == "__main__":
    unittest.main()
