"""Screen control must not sit idle after each input, and its log must show where the time goes."""

import os
import subprocess
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

from fairy import desktop_control

PYTHON = Path(os.environ.get("APPDATA", "")) / "uv/tools/windows-mcp/Scripts/python.exe"
PROBE = """
import inspect, sys
sys.path.insert(0, sys.argv[1])
import mcp_shim
from windows_mcp import uia

def waits():
    return [
        inspect.signature(getattr(uia, name)).parameters["waitTime"].default
        for name in ("Click", "RightClick", "MiddleClick", "SendKeys", "WheelDown", "WheelUp")
    ]

before = waits()
mcp_shim.patch_quick_input()
print(max(before), max(waits()), min(waits()))
print(inspect.signature(uia.SendKeys).parameters["interval"].default)
"""


@unittest.skipUnless(PYTHON.is_file(), "Windows-MCP is not installed")
class QuickInputTests(unittest.TestCase):
    def test_the_pause_after_a_click_key_or_scroll_is_short_but_not_gone(self):
        folder = Path(__file__).resolve().parent.parent / "fairy"
        done = subprocess.run(
            [str(PYTHON), "-c", PROBE, str(folder)], capture_output=True, text=True, timeout=60
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.splitlines(), ["0.5 0.2 0.2", "0.01"])


class TimingLogTests(unittest.IsolatedAsyncioTestCase):
    async def test_each_tool_call_is_logged_with_how_long_it_took(self):
        mcp = desktop_control.MCP.__new__(desktop_control.MCP)
        mcp.tools = {"ControlStatus": {"type": "object", "properties": {}}}
        mcp.send = AsyncMock(return_value={"content": []})
        with self.assertLogs(desktop_control.LOG, "INFO") as logs:
            await mcp.call("ControlStatus")
        self.assertRegex(logs.output[0], r"Windows-MCP ControlStatus returned in \d+\.\d\ds")


if __name__ == "__main__":
    unittest.main()
