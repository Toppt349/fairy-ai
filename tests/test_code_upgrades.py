"""Regression tests for coding upgrades: closest-block edit hints, instant syntax check, and /preview."""

import asyncio
import tempfile
import unittest
from pathlib import Path

from fairy.code_tools import Workspace, WorkspaceError, closest_block_hint, syntax_check
from fairy.coder import CodeAgent


class FakeCodeProvider:
    def __init__(self, replies):
        self.replies = list(replies)
        self.seen_observations = []

    async def stream(self, messages, **kwargs):
        if messages:
            self.seen_observations.append(messages[-1].content)
        reply = self.replies.pop(0) if self.replies else '{"do":"done","say":"ok"}'
        yield reply


class CodeUpgradesTests(unittest.TestCase):
    def test_closest_block_hint_returns_verbatim_indented_lines_with_numbers(self):
        src = "def greet(name):\n    msg = f'Hello {name}'\n    return msg\n"
        hint = closest_block_hint(src, "msg = f'Hello {name}'  # wrong")
        self.assertIn("2:     msg = f'Hello {name}'", hint)
        self.assertIn("closest lines", hint)

        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(Path(td), Path(td) / ".backups")
            (Path(td) / "app.py").write_text(src, encoding="utf-8")
            with self.assertRaises(WorkspaceError) as ctx:
                ws.propose_edit("app.py", "msg = f'Hello {name}'  # mismatch", "msg = 'hi'")
            self.assertEqual(ctx.exception.code, "nomatch")
            self.assertIn("2:     msg = f'Hello {name}'", ctx.exception.detail)

    def test_syntax_check_catches_python_and_json_errors_fast(self):
        self.assertEqual(syntax_check("ok.py", "x = 1 + 2\n"), "")
        py_err = syntax_check("bad.py", "def broken(:\n    pass\n")
        self.assertIn("Syntax error in bad.py line 1", py_err)

        self.assertEqual(syntax_check("ok.json", '{"a": 1}'), "")
        json_err = syntax_check("bad.json", '{"a": }')
        self.assertIn("JSON syntax error in bad.json", json_err)

        # Non-py/json files return empty string
        self.assertEqual(syntax_check("notes.txt", "{{{invalid"), "")

    def test_code_agent_surfaces_syntax_warning_immediately_after_write(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(Path(td), Path(td) / ".backups")
            provider = FakeCodeProvider(
                [
                    '{"do":"write","path":"calc.py","content":"def add(a, b\\n    return a + b\\n"}',
                    '{"do":"write","path":"calc.py","content":"def add(a, b):\\n    return a + b\\n"}',
                    '{"do":"done","say":"fixed"}',
                ]
            )
            agent = CodeAgent(
                "create calc.py",
                provider,
                ws,
                approve=lambda *a: True,
                notify=lambda *a: None,
                mode="auto",
            )
            asyncio.run(agent.run())
            # The observation after turn 1 must contain the instant syntax warning
            self.assertTrue(
                any("WARNING: Syntax error in calc.py" in obs for obs in provider.seen_observations)
            )
            self.assertEqual((Path(td) / "calc.py").read_text(encoding="utf-8"), "def add(a, b):\n    return a + b\n")


if __name__ == "__main__":
    unittest.main()
