import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from fairy import evals, team
from fairy.code_tools import Workspace
from fairy.coder import CodeAgent

PLAN = {"steps": [{"goal": "fix add", "done_when": "tests pass"}]}
FIX = {"do": "edit", "path": "calc.py", "old": "a - b", "new": "a + b"}
DONE = {"do": "done", "say": "fixed"}
TESTS = (
    "import unittest\nfrom calc import add\n\n\nclass T(unittest.TestCase):\n"
    "    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n"
)


class Scripted:
    """A model that says the given things in order, then repeats the last one."""

    def __init__(self, *replies):
        self.replies = [r if isinstance(r, str) else json.dumps(r) for r in replies]
        self.calls_made = 0

    async def stream(self, history, system=""):
        self.calls_made += 1
        yield self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]


class TeamTests(unittest.TestCase):
    def project(self, tests=True):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name) / "project"
        files = {"calc.py": "def add(a, b):\n    return a - b\n"}
        if tests:
            files |= {"tests/__init__.py": "", "tests/test_calc.py": TESTS}
        evals.write_files(root, files)
        return Workspace(root, Path(folder.name) / "data")

    def run_team(self, model, workspace=None, refuse=(), mode="edits"):
        self.asked = []

        async def approve(kind, *_):
            self.asked.append(kind)
            return kind not in refuse

        workspace = workspace or self.project()
        return asyncio.run(team.run_team("fix add", model, workspace, approve, mode=mode))

    def test_the_agent_can_be_told_to_ask_before_tests(self):
        asked = []

        async def approve(kind, *_):
            asked.append(kind)
            return False

        agent = CodeAgent(
            "t", Scripted(DONE), self.project(), approve, lambda *_: None, mode="auto",
            ask_tests=True,
        )  # fmt: skip
        asyncio.run(agent.command("python -m unittest discover -s tests"))
        self.assertEqual((asked, agent.commands), (["command"], []))

    def test_a_real_fix_passes_after_the_plan_and_the_test_run_are_accepted(self):
        result = self.run_team(Scripted(PLAN, FIX, DONE))
        self.assertEqual(result.status, "passed")
        self.assertEqual(self.asked, ["plan", "command"])
        self.assertIn("fixed", result.report)

    def test_saying_done_without_fixing_is_never_passed(self):
        result = self.run_team(Scripted(PLAN, DONE))
        self.assertEqual((result.status, result.steps[0].status), ("failed", "failed"))
        self.assertEqual(result.steps[0].attempts, 3)

    def test_a_refused_plan_runs_nothing(self):
        model = Scripted(PLAN, FIX, DONE)
        result = self.run_team(model, refuse=("plan",))
        self.assertEqual((result.status, model.calls_made), ("refused", 1))

    def test_a_refused_test_run_cannot_be_passed(self):
        result = self.run_team(Scripted(PLAN, FIX, DONE), refuse=("command",))
        self.assertEqual(result.status, "unverified")

    def test_changing_an_existing_test_cannot_be_passed(self):
        weaker = {
            "do": "edit",
            "path": "tests/test_calc.py",
            "old": "(2, 3), 5",
            "new": "(2, 3), -1",
        }
        result = self.run_team(Scripted(PLAN, weaker, DONE))
        self.assertEqual(result.status, "unverified")
        self.assertIn("tests/test_calc.py", result.report)

    def test_without_tests_a_model_can_fail_a_step_but_never_pass_it(self):
        for verdict, status in (
            ({"verdict": "pass"}, "unverified"),
            ({"verdict": "fail", "reason": "no"}, "failed"),
            ("banana", "unverified"),
        ):
            with self.subTest(status=status, verdict=verdict):
                model = Scripted(PLAN, DONE, verdict, DONE, verdict, DONE, verdict)
                self.assertEqual(self.run_team(model, self.project(tests=False)).status, status)

    def test_an_unreadable_or_empty_plan_stops_and_a_long_one_is_cut(self):
        for reply in ("no idea", {"steps": []}):
            self.assertEqual(self.run_team(Scripted(reply)).status, "noplan")
        long = {"steps": [{"goal": f"s{n}", "done_when": "x"} for n in range(9)]}
        result = self.run_team(Scripted(long, FIX, DONE))
        self.assertEqual(len(result.steps), 6)

    def test_the_call_ceiling_ends_the_run_as_failed(self):
        look = [{"do": "read", "path": "calc.py"}, {"do": "list", "path": "."}] * 40
        plan = {"steps": [{"goal": f"s{n}", "done_when": "x"} for n in range(6)]}
        model = Scripted(plan, *look)
        result = self.run_team(model)
        self.assertEqual(result.status, "failed")
        self.assertLessEqual(model.calls_made, team.MAX_CALLS)

    def test_stop_passes_through(self):
        class Stopped:
            async def stream(self, history, system=""):
                raise asyncio.CancelledError
                yield

        with self.assertRaises(asyncio.CancelledError):
            self.run_team(Stopped())

    def test_the_benchmark_judges_the_team_like_the_single_agent(self):
        found = asyncio.run(evals.run_case(evals.CASES[0], Scripted(PLAN, FIX, DONE), team=True))
        self.assertEqual((found["id"], found["passed"]), ("fix-add", True))
        lazy = asyncio.run(evals.run_case(evals.CASES[0], Scripted(PLAN, DONE), team=True))
        self.assertFalse(lazy["passed"])


if __name__ == "__main__":
    unittest.main()
