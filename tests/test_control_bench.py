"""The real-computer benchmark: its curriculum, checks and training records, with no window touched.

Everything here is offline: no Notepad or Calculator is launched, the mouse is never moved and no model is called.
"""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fairy import control_bench as bench
from fairy import desktop_control as desktop
from fairy.apps import App
from fairy.control_bench import KINDS, TASKS, Task, passed, summarize

BASIC = (
    "notepad-type",
    "notepad-two",
    "calc-times",
    "calc-plus",
    "calc-to-notepad",
    "explorer-downloads",
)
INTERMEDIATE = ("notepad-edit-year", "notepad-multiline", "calc-chain", "explorer-documents")
COMPLEX = (
    "calc-budget-to-notepad",
    "notepad-replace-word",
    "settings-system",
    "explorer-then-notepad",
)
PLATFORMS = (
    "calc-subtract",
    "calc-divide",
    "calc-percent",
    "calc-scientific-pow",
    "calc-sqrt",
    "calc-history-notepad",
    "chrome-search-python",
    "youtube-search-lofi",
    "youtube-play-first",
    "facebook-open",
    "instagram-open",
    "spotify-search",
    "paint-open",
    "paint-draw-rect",
    "paint-draw-circle-red",
    "paint-brush-line",
    "settings-display",
    "settings-personalization",
    "notepad-draft-message",
)

STEPS = [
    ({"do": "open_app", "name": "Notepad"}, "Opened Notepad"),
    ({"do": "type", "name": "Text editor", "text": "สวัสดีมาสเตอร์ Fairy"}, "Typed 18 characters"),
]


def by_id(name):
    return next(task for task in TASKS if task.id == name)


def run_main(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = bench.main(argv)
    return code, out.getvalue()


class Checks(unittest.TestCase):
    def test_every_task_is_a_screen_job_with_a_unique_id(self):
        self.assertEqual(len({task.id for task in TASKS}), len(TASKS))
        apps = [
            App("Notepad", "n"),
            App("Calculator", "c"),
            App("File Explorer", "e"),
            App("Google Chrome", "gc"),
            App("Paint", "p"),
            App("Settings", "s"),
        ]
        for task in TASKS:
            plan = desktop.command(task.goal, apps=apps)
            self.assertIsNotNone(plan, task.id)

    def test_numbers_match_with_or_without_commas_and_the_text_must_really_be_there(self):
        task = Task("calc", "g", "calculator", ("1000",))
        self.assertTrue(passed(task, ["Display is 1,000", "Calculator"]))
        self.assertFalse(passed(task, ["Display is 0", "Calculator"]))
        notepad = Task("n", "g", "notepad", ("ผลลัพธ์คือ 1000",))
        self.assertTrue(passed(notepad, ["ผลลัพธ์คือ 1,000"]))
        self.assertFalse(passed(notepad, ["ผลลัพธ์คือ"]))
        self.assertFalse(passed(notepad, []))

    def test_the_summary_counts_by_task(self):
        runs = [
            {
                "id": "a",
                "checked": True,
                "seconds": 4.0,
                "steps": 2,
                "outcome": "desktop_agent_done",
            },
            {
                "id": "a",
                "checked": False,
                "seconds": 6.0,
                "steps": 4,
                "outcome": "provider:rate_limit",
            },
            {
                "id": "b",
                "checked": True,
                "seconds": 10.0,
                "steps": 1,
                "outcome": "desktop_agent_done",
            },
        ]
        summary = summarize(runs)
        self.assertEqual(
            (summary["runs"], summary["passed"], summary["service_failures"]), (3, 2, 1)
        )
        self.assertEqual(
            summary["tasks"]["a"], {"runs": 2, "passed": 1, "mean_seconds": 5.0, "steps": 3.0}
        )


class CurriculumTests(unittest.TestCase):
    def test_thirty_three_tasks_in_four_levels(self):
        self.assertEqual(len(TASKS), 33)
        for level, names in (
            ("basic", BASIC),
            ("intermediate", INTERMEDIATE),
            ("complex", COMPLEX),
            ("platforms", PLATFORMS),
        ):
            self.assertEqual([task.id for task in TASKS if task.level == level], list(names))

    def test_tasks_are_well_formed(self):
        ids = [task.id for task in TASKS]
        self.assertEqual(len(ids), len(set(ids)))
        for task in TASKS:
            with self.subTest(task=task.id):
                self.assertIn(task.where, KINDS)
                self.assertIn(task.level, bench.LEVELS)
                self.assertTrue(task.goal.strip())
                self.assertTrue(task.expect)
                self.assertTrue(all(want.strip() for want in task.expect))

    def test_positional_task_defaults_to_basic(self):
        task = Task("x", "goal", "notepad", ("a",))
        self.assertEqual(task.level, "basic")
        self.assertEqual(by_id("notepad-type").level, "basic")

    def test_new_task_contracts(self):
        task = by_id("settings-system")
        self.assertEqual(task.where, "settings")
        self.assertEqual(task.expect, ("System", "ระบบ", "Settings", "การตั้งค่า"))
        self.assertEqual(by_id("calc-chain").expect, ("300",))
        self.assertEqual(
            by_id("calc-budget-to-notepad").expect,
            ("งบประมาณรวม 1000 บาท", "งบประมาณรวม 1,000 บาท"),
        )
        self.assertEqual(by_id("explorer-documents").expect, ("Documents", "เอกสาร"))
        self.assertEqual(KINDS["settings"], ("ApplicationFrameWindow", "Settings"))
        for name in ("notepad", "calculator", "explorer"):
            self.assertIn(name, KINDS)


class SelectTests(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(tuple(t.id for t in bench.select_tasks()), BASIC)
        self.assertEqual(tuple(t.id for t in bench.select_tasks("basic")), BASIC)
        self.assertEqual(tuple(t.id for t in bench.select_tasks("intermediate")), INTERMEDIATE)
        self.assertEqual(tuple(t.id for t in bench.select_tasks("complex")), COMPLEX)
        self.assertEqual(tuple(t.id for t in bench.select_tasks("platforms")), PLATFORMS)
        self.assertEqual(bench.select_tasks("all"), TASKS)

    def test_task_filter(self):
        picked = bench.select_tasks("all", ["settings-system", "calc-plus"])
        self.assertEqual([t.id for t in picked], ["calc-plus", "settings-system"])
        self.assertEqual(bench.select_tasks("basic", ["settings-system"]), ())
        self.assertEqual(len(bench.select_tasks("complex", ["settings-system"])), 1)

    def test_rejects_bad_level_and_unknown_task(self):
        with self.assertRaises(ValueError):
            bench.select_tasks("expert")
        with self.assertRaises(ValueError):
            bench.select_tasks("all", ["nope"])


class ListTests(unittest.TestCase):
    def setUp(self):
        # Listing must never run tasks, reach a provider, read credentials or touch UI Automation
        guard = mock.patch.object(bench.asyncio, "run", side_effect=AssertionError("ran tasks"))
        guard.start()
        self.addCleanup(guard.stop)

    def test_list_all_prints_json_without_a_model(self):
        code, text = run_main(["--list", "--level", "all"])
        self.assertEqual(code, 0)
        rows = json.loads(text)
        self.assertEqual(len(rows), 33)
        self.assertEqual(set(rows[0]), {"id", "level", "where", "goal"})
        self.assertEqual([row["id"] for row in rows], [task.id for task in TASKS])
        self.assertEqual({row["level"] for row in rows}, set(bench.LEVELS))
        self.assertIn("สถานะ: พร้อม", text)  # Thai stays readable, not escaped

    def test_list_defaults_to_basic(self):
        code, text = run_main(["--list"])
        self.assertEqual(code, 0)
        self.assertEqual([row["id"] for row in json.loads(text)], list(BASIC))

    def test_list_task_filter(self):
        _, text = run_main(["--list", "--level", "complex", "--task", "settings-system"])
        self.assertEqual([row["id"] for row in json.loads(text)], ["settings-system"])
        # A task id is found without naming its level
        _, text = run_main(["--list", "--task", "calc-chain", "--task", "calc-plus"])
        self.assertEqual([row["id"] for row in json.loads(text)], ["calc-plus", "calc-chain"])

    def test_model_is_still_required_to_run(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            bench.main(["--level", "all"])
        self.assertEqual(caught.exception.code, 2)

    def test_unknown_task_is_refused(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            bench.main(["--list", "--task", "nope"])


class PassedTests(unittest.TestCase):
    def test_numbers_ignore_commas_and_spaces(self):
        self.assertTrue(passed(by_id("calc-times"), ["Display is 1,000"]))
        self.assertTrue(passed(by_id("calc-times"), ["1 000"]))
        self.assertTrue(passed(by_id("calc-times"), ["1\u00a0000"]))
        self.assertTrue(passed(by_id("calc-chain"), ["Display is 300"]))
        self.assertFalse(passed(by_id("calc-chain"), ["Display is 30", "Calculator"]))

    def test_thai_text_and_comma_variants(self):
        budget = by_id("calc-budget-to-notepad")
        self.assertTrue(passed(budget, ["งบประมาณรวม 1,000 บาท"]))
        self.assertTrue(passed(budget, ["สรุป\nงบประมาณรวม 1000 บาท"]))
        self.assertTrue(passed(budget, ["งบประมาณรวม1,000บาท"]))
        self.assertFalse(passed(budget, ["งบประมาณรวม 100 บาท"]))
        self.assertTrue(passed(by_id("notepad-edit-year"), ["แผนงานปี 2027"]))
        self.assertFalse(passed(by_id("notepad-edit-year"), ["แผนงานปี 2026"]))
        self.assertTrue(passed(by_id("notepad-multiline"), ["หัวข้อ: ประชุมทีม\r\nสถานะ: พร้อม"]))
        self.assertTrue(passed(by_id("explorer-documents"), ["เอกสาร - File Explorer"]))

    def test_nothing_read_never_passes(self):
        for task in TASKS:
            self.assertFalse(passed(task, []), task.id)

    def test_settings_matches_title_or_heading(self):
        task = by_id("settings-system")
        self.assertTrue(passed(task, ["ระบบ", "Settings"]))
        self.assertFalse(passed(task, ["Calculator"]))


class FakeControl:
    def __init__(self, name="", klass="", kind="", children=(), handle=0):
        self.Name, self.ClassName, self.ControlTypeName = name, klass, kind
        self._children, self.NativeWindowHandle = list(children), handle

    def GetChildren(self):
        return self._children


class FakeUia:
    def __init__(self, *top):
        self.root = FakeControl(children=top)

    def GetRootControl(self):
        return self.root


class WindowTests(unittest.TestCase):
    def test_settings_window_matching(self):
        english = FakeControl("Settings", "ApplicationFrameWindow")
        thai = FakeControl("การตั้งค่า", "ApplicationFrameWindow")
        calc = FakeControl("Calculator", "ApplicationFrameWindow")
        other = FakeControl("Settings", "Notepad")
        ua = FakeUia(english, thai, calc, other)
        self.assertEqual(bench.windows(ua, "settings"), [english, thai])
        self.assertEqual(bench.windows(ua, "calculator"), [calc])

    def test_read_settings_collects_headings_and_title(self):
        heading = FakeControl("System", kind="TextControl")
        deep = FakeControl("Display", kind="TextControl")
        pane = FakeControl(kind="PaneControl", children=[deep])
        button = FakeControl("Back", kind="ButtonControl")
        window = FakeControl("Settings", "ApplicationFrameWindow", children=[heading, pane, button])
        self.assertEqual(bench.read(FakeUia(window), "settings"), ["System", "Display", "Settings"])

    def test_read_survives_a_vanishing_window(self):
        class Broken(FakeControl):
            def GetChildren(self):
                raise OSError("gone")

        window = Broken("Settings", "ApplicationFrameWindow")
        self.assertEqual(bench.headings(window), [])
        self.assertEqual(bench.read(FakeUia(window), "settings"), ["Settings"])
        with mock.patch.object(bench, "headings", side_effect=OSError("gone")):
            self.assertEqual(bench.read(FakeUia(window), "settings"), [])

    def test_headings_are_bounded(self):
        many = [FakeControl(f"h{n}", kind="TextControl") for n in range(30)]
        window = FakeControl("Settings", "ApplicationFrameWindow", children=many)
        self.assertEqual(len(bench.headings(window)), bench.HEADINGS)


class SummaryTests(unittest.TestCase):
    RUNS = [
        {"id": "calc-plus", "checked": True, "seconds": 2.0, "steps": 3, "outcome": "desktop_done"},
        {"id": "calc-plus", "checked": False, "seconds": 4.0, "steps": 5, "outcome": "timeout"},
    ]

    def test_summary_has_no_playbooks_unless_training(self):
        summary = summarize(self.RUNS)
        self.assertNotIn("playbooks_saved", summary)
        self.assertEqual(
            (summary["runs"], summary["passed"], summary["service_failures"]), (2, 1, 1)
        )

    def test_summary_reports_playbooks_saved(self):
        self.assertEqual(summarize(self.RUNS, 0)["playbooks_saved"], 0)
        self.assertEqual(summarize(self.RUNS, 3)["playbooks_saved"], 3)

    def test_public_drops_raw_steps(self):
        run = {"id": "x", "raw_steps": STEPS, "checked": True}
        self.assertEqual(bench.public(run), {"id": "x", "checked": True})
        self.assertIn("raw_steps", run)
        json.dumps(bench.public(run))


class FakeTrainer:
    def __init__(self):
        self.calls = []

    def build_playbook(self, goal, raw_steps, *, verified=False, seconds=0.0):
        self.calls.append((goal, list(raw_steps), verified, seconds))
        steps = [step for step, _ in raw_steps]
        return {"goal": goal, "steps": steps, "verified": verified, "seconds": seconds}


class FakeStore:
    def __init__(self):
        self.saved = []

    def save_desktop_playbook(self, playbook):
        self.saved.append(playbook)
        return len(self.saved)


def run_result(name, checked, outcome="desktop_done", steps=STEPS, seconds=3.5):
    result = {"id": name, "checked": checked, "outcome": outcome, "seconds": seconds, "steps": 2}
    if steps is not None:
        result["raw_steps"] = steps
    return result


class RecordTests(unittest.TestCase):
    def record(self, results):
        trainer, store = FakeTrainer(), FakeStore()
        with mock.patch.object(bench, "_trainer", return_value=trainer):
            count = bench.record_verified_runs(results, store=store)
        return count, trainer, store

    def test_only_checked_runs_become_verified_playbooks(self):
        count, trainer, store = self.record(
            [
                run_result("notepad-type", True),
                run_result("calc-plus", False),  # The model said done, the screen disagreed
                run_result("calc-times", False, outcome="desktop_done"),
            ]
        )
        self.assertEqual(count, 1)
        self.assertEqual(len(store.saved), 1)
        goal, raw, verified, seconds = trainer.calls[0]
        self.assertEqual(goal, by_id("notepad-type").goal)
        self.assertEqual(raw, STEPS)
        self.assertIs(verified, True)
        self.assertEqual(seconds, 3.5)
        self.assertIs(store.saved[0]["verified"], True)

    def test_unchecked_runs_are_never_saved(self):
        for checked in (False, None, 1, "yes", 0):
            with self.subTest(checked=checked):
                count, trainer, store = self.record(
                    [run_result("notepad-type", checked, outcome="desktop_done")]
                )
                self.assertEqual(count, 0)
                self.assertEqual((trainer.calls, store.saved), ([], []))

    def test_missing_steps_or_unknown_task_are_skipped(self):
        count, trainer, store = self.record(
            [
                run_result("notepad-type", True, steps=None),
                run_result("notepad-type", True, steps=[]),
                run_result("not-a-task", True),
            ]
        )
        self.assertEqual((count, trainer.calls, store.saved), (0, [], []))

    def test_unusable_playbooks_are_not_counted(self):
        trainer, store = FakeTrainer(), FakeStore()
        trainer.build_playbook = lambda *a, **k: None  # e.g. the steps touched a secret
        with mock.patch.object(bench, "_trainer", return_value=trainer):
            self.assertEqual(bench.record_verified_runs([run_result("calc-plus", True)], store), 0)
        self.assertEqual(store.saved, [])

    def test_nothing_is_loaded_without_a_checked_run(self):
        with mock.patch.object(bench, "_trainer", side_effect=AssertionError("imported")):
            self.assertEqual(bench.record_verified_runs([run_result("calc-plus", False)]), 0)
            self.assertEqual(bench.record_verified_runs([]), 0)

    def test_real_trainer_and_storage(self):
        try:
            from fairy import desktop_trainer  # noqa: F401
            from fairy.storage import Storage
        except ImportError:
            self.skipTest("desktop_trainer is not available")
        if not hasattr(Storage, "save_desktop_playbook"):
            self.skipTest("Storage has no playbook table yet")
        with tempfile.TemporaryDirectory() as folder:
            store = Storage(Path(folder) / "fairy.sqlite3")
            try:
                count = bench.record_verified_runs(
                    [run_result("notepad-type", True), run_result("calc-plus", False)], store=store
                )
                rows = store.desktop_playbooks()
            finally:
                store.close()
        self.assertEqual(count, 1)
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["verified"])
        self.assertEqual(rows[0]["goal"], by_id("notepad-type").goal)


class AttemptTests(unittest.IsolatedAsyncioTestCase):
    def fake_agent(self, made):
        class FakeAgent:
            def __init__(self, goal, *args, **kwargs):
                made.append(goal)
                self.log, self.internal_inputs, self.steps = ["a", "b"], 1, list(STEPS)

            async def run(self):
                return "desktop_done", None

        return FakeAgent

    async def attempt(self, task, plan, made):
        with (
            mock.patch.object(bench.desktop, "command", return_value=plan),
            mock.patch.object(bench, "Agent", self.fake_agent(made)),
        ):
            return await bench.attempt(task, object(), 5)

    async def test_attempt_keeps_raw_steps_of_the_agent(self):
        made = []
        plan = mock.Mock(action="agent", target="goal")
        result = await self.attempt(by_id("calc-plus"), plan, made)
        self.assertEqual(result["outcome"], "desktop_done")
        self.assertEqual(result["steps"], 2)
        self.assertEqual(result["raw_steps"], STEPS)
        self.assertEqual(made, ["goal"])

    async def test_chained_goals_reach_the_agent_whole(self):
        made = []
        task = by_id("notepad-edit-year")
        plan = mock.Mock(action="launch", target="Notepad")  # The quick launcher would type the sentence
        result = await self.attempt(task, plan, made)
        self.assertEqual(made, [task.goal])
        self.assertEqual(result["raw_steps"], STEPS)

    async def test_attempt_without_agent_has_no_raw_steps(self):
        with mock.patch.object(bench.desktop, "command", return_value=None):
            result = await bench.attempt(by_id("notepad-type"), object(), 5)
        self.assertEqual(result["outcome"], "not_a_command")
        self.assertNotIn("raw_steps", result)


class SaturationTests(unittest.TestCase):
    def test_verified_goals_and_remaining_tasks_filter_verified_only(self):
        from fairy import desktop_trainer
        from fairy.storage import Storage

        with tempfile.TemporaryDirectory() as tmp:
            store = Storage(Path(tmp) / "fairy.sqlite3")
            try:
                t1, t2 = by_id("calc-plus"), by_id("calc-times")
                pb_v = desktop_trainer.build_playbook(
                    t1.goal, [({"do": "open_app", "name": "Calculator"}, "ok")], verified=True
                )
                pb_live = desktop_trainer.build_playbook(
                    t2.goal, [({"do": "open_app", "name": "Calculator"}, "ok")], verified=False
                )
                store.save_desktop_playbook(pb_v)
                store.save_desktop_playbook(pb_live)
                done = bench.verified_goals(store)
            finally:
                store.close()
        self.assertIn(" ".join(t1.goal.split()).casefold(), done)
        self.assertNotIn(" ".join(t2.goal.split()).casefold(), done)
        left = bench.remaining_tasks([t1, t2], done)
        self.assertEqual([t.id for t in left], ["calc-times"])

    def test_parse_args_accepts_saturation_flags(self):
        args = bench.parse_args(
            ["--model", "m", "--until-saturated", "--skip-trained", "--cooldown", "4", "--max-rounds", "7"]
        )
        self.assertTrue(args.until_saturated)
        self.assertTrue(args.skip_trained)
        self.assertEqual(args.cooldown, 4.0)
        self.assertEqual(args.max_rounds, 7)

    def test_windows_skips_vanished_uia_controls(self):
        class Vanished:
            @property
            def ClassName(self):
                raise OSError("COMError: vanished window")

        good = mock.Mock(ClassName="Notepad", Name="Untitled - Notepad")
        ua = mock.Mock()
        ua.GetRootControl.return_value.GetChildren.return_value = [Vanished(), good]
        self.assertEqual(bench.windows(ua, "notepad"), [good])


if __name__ == "__main__":
    unittest.main()
