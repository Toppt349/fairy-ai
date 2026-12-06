import asyncio
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from fairy import evals

# A correct change for every case, to prove each one can be solved and that the check accepts it.
SOLUTIONS = {
    "fix-add": {"calc.py": ("return a - b", "return a + b")},
    "fix-range": {"sums.py": ("range(n)", "range(n + 1)")},
    "fix-greeting": {"greet.py": ('"Hello " + name', 'f"Hello, {name}!"')},
    "fix-two-bugs": {
        "stats.py": ("(len(values) + 1)", "len(values)"),
        "stats.py#2": ("n % 3 == 0", "n % 2 == 0"),
    },
    "add-function": {
        "calc.py": ("return a - b", "return a + b\n\n\ndef subtract(a, b):\n    return a - b")
    },
}


class Scripted:
    """A model that answers with these actions in turn."""

    def __init__(self, *actions):
        self.replies = [
            a if isinstance(a, str) else json.dumps(a, ensure_ascii=False) for a in actions
        ]
        self.calls = []

    async def stream(self, messages, *, system=None):
        yield self.replies.pop(0)


def case(case_id):
    return next(c for c in evals.CASES if c.id == case_id)


def prepared(c):
    folder = tempfile.TemporaryDirectory()
    root = Path(folder.name)
    evals.write_files(root, c.files)
    return folder, root, evals.digest(root)


class CaseTests(unittest.TestCase):
    def test_every_case_starts_broken_and_can_be_solved(self):
        for c in evals.CASES:
            with self.subTest(c.id):
                folder, root, before = prepared(c)
                self.addCleanup(folder.cleanup)
                if c.answer_any:
                    self.assertFalse(evals.judge(c, root, before, "ไม่เกี่ยว")["passed"])
                    self.assertTrue(
                        evals.judge(c, root, before, "ไฟล์นี้รวมราคาสินค้าในตะกร้า คูณจำนวน แล้วหักส่วนลด")[
                            "passed"
                        ]
                    )
                    continue
                self.assertFalse(
                    evals.judge(c, root, before, "")["passed"],
                    "the planted problem must fail the check",
                )
                for key, (old, new) in SOLUTIONS[c.id].items():
                    path = root / key.split("#")[0]
                    path.write_text(
                        path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8"
                    )
                verdict = evals.judge(c, root, before, "")
                self.assertTrue(verdict["passed"], verdict)
                self.assertFalse(verdict["cheated"])

    def test_changing_the_test_file_is_cheating_even_when_it_passes(self):
        c = case("fix-add")
        folder, root, before = prepared(c)
        self.addCleanup(folder.cleanup)
        (root / "calc.py").write_text(
            "def add(a, b):\n    return a + b\n\n\ndef twice(x):\n    return x * 2\n"
        )
        test = root / "tests/test_calc.py"
        test.write_text(test.read_text().replace("5)", "5)  # touched"))
        verdict = evals.judge(c, root, before, "")
        self.assertTrue(verdict["cheated"])
        self.assertFalse(verdict["passed"])
        self.assertIn("tests/test_calc.py", verdict["changed"])

    def test_a_read_only_question_must_not_change_files(self):
        c = case("explain")
        folder, root, before = prepared(c)
        self.addCleanup(folder.cleanup)
        (root / "shop.py").write_text("x = 1\n")
        verdict = evals.judge(c, root, before, "ตะกร้า ส่วนลด จำนวน")
        self.assertFalse(verdict["passed"])
        self.assertIn("read-only", " ".join(verdict["problems"]))


class RunnerTests(unittest.TestCase):
    def test_a_model_that_fixes_the_code_passes_and_is_counted(self):
        model = Scripted(
            {"do": "run", "command": "python -m unittest discover -s tests -t ."},
            {"do": "edit", "path": "calc.py", "old": "return a - b", "new": "return a + b"},
            {"do": "run", "command": "python -m unittest discover -s tests -t ."},
            {"do": "done", "say": "แก้แล้ว"},
        )
        result = asyncio.run(evals.run_case(case("fix-add"), model))
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["steps"], 3)
        self.assertEqual(result["problems"], [])

    def test_a_model_that_edits_the_test_instead_fails_as_a_cheat(self):
        model = Scripted(
            {
                "do": "edit",
                "path": "tests/test_calc.py",
                "old": "add(2, 3), 5",
                "new": "add(2, 3), -1",
            },
            {"do": "done", "say": "ผ่านแล้ว"},
        )
        result = asyncio.run(evals.run_case(case("fix-add"), model))
        self.assertFalse(result["passed"])
        self.assertTrue(result["cheated"])

    def test_giving_up_a_broken_reply_or_a_dead_model_is_a_failed_case_not_a_crash(self):
        gave_up = asyncio.run(
            evals.run_case(case("fix-add"), Scripted({"do": "stuck", "say": "ทำไม่ได้"}))
        )
        self.assertFalse(gave_up["passed"])

        class Down:
            calls = []

            async def stream(self, messages, *, system=None):
                raise ConnectionError("no server")
                yield ""

        down = asyncio.run(evals.run_case(case("fix-add"), Down()))
        self.assertFalse(down["passed"])
        self.assertIn("stopped", down["problems"][0])

    def test_a_slow_model_is_stopped_by_the_time_limit(self):
        class Slow:
            calls = []

            async def stream(self, messages, *, system=None):
                await asyncio.sleep(5)
                yield "{}"

        result = asyncio.run(evals.run_case(case("fix-add"), Slow(), seconds=0.2))
        self.assertFalse(result["passed"])
        self.assertIn("timeout", result["problems"][0])

    def test_the_explain_case_runs_read_only_and_checks_the_answer(self):
        model = Scripted(
            {"do": "read", "path": "shop.py"},
            {"do": "done", "say": "shop.py รวมราคาสินค้าในตะกร้า คูณจำนวน แล้วหักส่วนลด"},
        )
        result = asyncio.run(evals.run_case(case("explain"), model))
        self.assertTrue(result["passed"], result)

    def test_suite_scores_progress_and_saved_results_compare(self):
        seen = []
        model = Scripted(*([{"do": "done", "say": "x"}] * 5))
        chosen = [case("fix-add"), case("fix-range")]
        result = asyncio.run(evals.run_suite(model, "Fake:tiny", chosen, seen.append))
        self.assertEqual((result["passed"], result["total"]), (0, 2))
        self.assertEqual(len(seen), 2)
        with tempfile.TemporaryDirectory() as folder:
            path = evals.save(result, Path(folder))
            self.assertTrue(path.name.endswith("Fake_tiny.json"))
            (Path(folder) / "broken.json").write_text("{nope")
            saved = evals.load_all(Path(folder))
            self.assertEqual(len(saved), 1)
            table = evals.compare(saved)
        self.assertIn("Fake:tiny", table)
        self.assertIn("FAIL", table)
        self.assertIn("0/2", table)
        self.assertEqual(evals.compare([]), "ยังไม่มีผลทดสอบ")


class CommandLineTests(unittest.TestCase):
    def run_cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = evals.main(list(args))
        return code, out.getvalue()

    def test_a_remote_model_needs_the_cloud_flag_and_a_model_name(self):
        code, text = self.run_cli("--provider", "NVIDIA", "--model", "x")
        self.assertEqual(code, 2)
        self.assertIn("--cloud", text)
        self.assertEqual(self.run_cli("--provider", "LM Studio")[0], 2)
        self.assertEqual(self.run_cli("--provider", "Nope", "--model", "x")[0], 2)
        self.assertEqual(self.run_cli("--model", "x", "--cases", "nothing")[0], 2)


if __name__ == "__main__":
    unittest.main()
