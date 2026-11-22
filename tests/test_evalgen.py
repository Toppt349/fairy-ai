import asyncio
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from fairy import evalgen, evals
from fairy.code_examples import ExampleStore


class Scripted:
    def __init__(self, *actions):
        self.replies = [json.dumps(a, ensure_ascii=False) for a in actions]
        self.calls = []

    async def stream(self, messages, *, system=None):
        yield self.replies.pop(0)


def prepared(case):
    folder = tempfile.TemporaryDirectory()
    root = Path(folder.name)
    evals.write_files(root, case.files)
    return folder, root, evals.digest(root)


class TemplateTests(unittest.TestCase):
    def test_every_template_has_a_real_bug_and_a_feature_that_works(self):
        for t in evalgen.TEMPLATES:
            with self.subTest(t.fn):
                self.assertIn(t.bug[0], t.right)
                self.assertNotEqual(t.right.replace(*t.bug), t.right)
                self.assertTrue(t.tests and t.feature and t.feature_check and all(t.feature_say))
                scope: dict = {}
                exec(t.right, scope)  # The correct version passes its own tests
                for check in t.tests:
                    self.assertTrue(eval(check, scope), check)
                broken: dict = {}
                exec(t.right.replace(*t.bug), broken)
                self.assertFalse(
                    all(eval(check, broken) for check in t.tests), "the bug must be caught"
                )
                feature: dict = {}
                exec(t.feature_code, feature)
                self.assertTrue(eval(t.feature_check, feature), t.feature_check)

    def test_the_generated_functions_are_not_the_ones_in_the_fixed_test_set(self):
        used = " ".join(" ".join(c.files.values()) for c in evals.CASES)
        for t in evalgen.TEMPLATES:
            self.assertNotIn(f"def {t.fn}(", used)
            self.assertNotIn(f"def {t.feature}(", used)


class GenerateTests(unittest.TestCase):
    def test_the_same_seed_gives_the_same_tasks_and_a_different_seed_other_ones(self):
        one = evalgen.generate(15, seed=3)
        again = evalgen.generate(15, seed=3)
        other = evalgen.generate(15, seed=4)
        self.assertEqual([c.id for c in one], [c.id for c in again])
        self.assertEqual([c.task for c in one], [c.task for c in again])
        self.assertNotEqual([c.task for c in one], [c.task for c in other])
        self.assertEqual(len({c.id for c in one}), 15)

    def test_there_is_a_mix_of_kinds_and_languages(self):
        cases = evalgen.generate(60, seed=1)
        self.assertTrue({"fix", "add"} <= {c.id.split("-")[3] for c in cases})
        self.assertTrue(any("fix-two" in c.id for c in cases))
        thai = sum(any("฀" <= ch <= "๿" for ch in c.task) for c in cases)
        self.assertTrue(10 < thai < 55, thai)

    def test_every_generated_task_starts_failing_and_the_planted_problem_is_the_only_one(self):
        for case in evalgen.generate(24, seed=2):
            with self.subTest(case.id):
                folder, root, before = prepared(case)
                self.addCleanup(folder.cleanup)
                verdict = evals.judge(case, root, before, "")
                self.assertFalse(verdict["passed"])
                self.assertFalse(verdict["cheated"])

    def test_a_correct_solution_is_accepted_and_editing_the_test_is_not(self):
        fix = next(c for c in evalgen.generate(40, seed=5) if "-fix-" in c.id and "two" not in c.id)
        folder, root, before = prepared(fix)
        self.addCleanup(folder.cleanup)
        module = next(p for p in root.glob("*.py"))
        template = next(t for t in evalgen.TEMPLATES if f"def {t.fn}(" in module.read_text())
        module.write_text(module.read_text().replace(template.bug[1], template.bug[0]))
        verdict = evals.judge(fix, root, before, "")
        self.assertTrue(verdict["passed"], verdict)
        test = next(root.glob("tests/test_*.py"))
        test.write_text(test.read_text() + "\n# touched\n")
        self.assertTrue(evals.judge(fix, root, before, "")["cheated"])

    def test_an_add_task_is_solved_only_when_the_function_exists(self):
        case = next(c for c in evalgen.generate(40, seed=5) if "-add-" in c.id)
        folder, root, before = prepared(case)
        self.addCleanup(folder.cleanup)
        self.assertFalse(evals.judge(case, root, before, "")["passed"])
        template = next(
            t
            for t in evalgen.TEMPLATES
            if f"def {t.fn}(" in (root / f"{case.hidden.split()[1]}.py").read_text()
        )
        module = root / f"{case.hidden.split()[1]}.py"
        module.write_text(module.read_text() + "\n\n" + template.feature_code)
        self.assertTrue(evals.judge(case, root, before, "")["passed"])


class CollectTests(unittest.TestCase):
    def test_runs_are_saved_with_the_judge_s_label_and_the_steps(self):
        case = next(
            c for c in evalgen.generate(40, seed=5) if "-fix-" in c.id and "two" not in c.id
        )
        template = next(
            t for t in evalgen.TEMPLATES if f"def {t.fn}(" in next(iter(case.files.values()))
        )
        module = next(p for p in case.files if p.endswith(".py") and "/" not in p)
        solved = Scripted(
            {"do": "run", "command": "python -m unittest discover -s tests -t ."},
            {"do": "edit", "path": module, "old": template.bug[1], "new": template.bug[0]},
            {"do": "run", "command": "python -m unittest discover -s tests -t ."},
            {"do": "done", "say": "แก้แล้ว"},
        )
        gave_up = Scripted({"do": "done", "say": "เสร็จแล้ว"})
        with tempfile.TemporaryDirectory() as folder:
            store = ExampleStore(Path(folder))
            seen = []
            first = asyncio.run(evalgen.collect(solved, "Fake:strong", [case], store, seen.append))
            second = asyncio.run(evalgen.collect(gave_up, "Fake:weak", [case], store))
            self.assertEqual((first["good"], first["bad"]), (1, 0))
            self.assertEqual((second["good"], second["bad"]), (0, 1))
            self.assertEqual(len(seen), 1)
            self.assertNotIn(
                "events", seen[0]
            )  # The progress line is small; the steps are in the example
            by_model = {e["model"]: e for e in store.all()}
            good, bad = by_model["Fake:strong"], by_model["Fake:weak"]
            self.assertEqual((good["label"], bad["label"]), ("good", "bad"))
            self.assertTrue(good["verified"] and good["marked"])
            self.assertEqual(good["case"], case.id)
            self.assertEqual(good["source"], "generated")
            self.assertEqual([s["tool"] for s in good["steps"]], ["run", "edit", "run"])
            self.assertTrue(bad["problems"])
            target = Path(folder) / "out.jsonl"
            self.assertEqual(store.export(target), 1)
            self.assertEqual(
                json.loads(target.read_text(encoding="utf-8").splitlines()[0])["model"],
                "Fake:strong",
            )


class DedupeTests(unittest.TestCase):
    def test_tasks_already_saved_are_not_made_again_even_when_saved_before_fingerprints(self):
        with tempfile.TemporaryDirectory() as folder:
            store = ExampleStore(Path(folder))
            first = evalgen.generate(10, seed=1)
            for case in first[:6]:
                store.add(
                    {"id": f"x-{case.id}", "task": case.task, "label": "good", "case": case.id}
                )
            store.add(
                {"id": "y-1", "task": first[6].task, "label": "good", "case": first[6].id,
                 "fingerprint": evalgen.fingerprint(first[6])}
            )  # fmt: skip
            more = evalgen.fresh(10, 1, store)
            self.assertEqual(len(more), 10)
            used = {evalgen.fingerprint(c) for c in first[:7]}
            self.assertFalse(used & {evalgen.fingerprint(c) for c in more})
            self.assertEqual(len({evalgen.fingerprint(c) for c in more}), 10)
            self.assertEqual(
                evalgen.fingerprint(first[0]), evalgen.fingerprint(evalgen.generate(1, 1)[0])
            )

    def test_a_different_seed_can_still_repeat_so_it_is_filtered_by_content(self):
        with tempfile.TemporaryDirectory() as folder:
            store = ExampleStore(Path(folder))
            for case in evalgen.generate(60, seed=1):
                store.add({"id": case.id, "task": case.task, "label": "good", "case": case.id})
            overlap = {evalgen.fingerprint(c) for c in evalgen.generate(60, 1)}
            more = evalgen.fresh(40, 2, store)
            self.assertEqual(len(more), 40)
            self.assertFalse(overlap & {evalgen.fingerprint(c) for c in more})


class ServiceFailureTests(unittest.TestCase):
    def test_a_provider_failure_is_skipped_and_not_saved_as_a_bad_example(self):
        from fairy.core import Failure, FairyError

        class Down:
            calls = []

            async def stream(self, messages, *, system=None):
                raise FairyError(Failure.EMPTY)
                yield ""

        case = evalgen.generate(1, seed=1)[0]
        with tempfile.TemporaryDirectory() as folder:
            store = ExampleStore(Path(folder))
            summary = asyncio.run(evalgen.collect(Down(), "Fake:down", [case], store))
            self.assertEqual((summary["good"], summary["bad"], summary["skipped"]), (0, 0, 1))
            self.assertEqual(store.all(), [])

    def test_a_wrong_answer_is_still_a_bad_example(self):
        case = evalgen.generate(1, seed=1)[0]
        with tempfile.TemporaryDirectory() as folder:
            store = ExampleStore(Path(folder))
            model = Scripted({"do": "done", "say": "x"})
            summary = asyncio.run(evalgen.collect(model, "Fake:weak", [case], store))
            self.assertEqual((summary["bad"], summary["skipped"]), (1, 0))
            self.assertEqual(len(store.all()), 1)


class CommandLineTests(unittest.TestCase):
    def run_cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = evalgen.main(list(args))
        return code, out.getvalue()

    def test_a_remote_model_needs_cloud_and_a_model_name(self):
        code, text = self.run_cli("--provider", "NVIDIA", "--model", "x")
        self.assertEqual(code, 2)
        self.assertIn("--cloud", text)
        self.assertEqual(self.run_cli("--provider", "NVIDIA")[0], 2)
        self.assertEqual(self.run_cli("--provider", "Nope", "--model", "x")[0], 2)


if __name__ == "__main__":
    unittest.main()
