import asyncio
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fairy import coder
from fairy.code_tools import Workspace
from fairy.coder import CodeAgent, CodeError, read_action

PASS = {"do": "run", "command": 'python -c "print(1)"'}  # A check that passes


class FakeModel:
    """Replies with canned text, one reply per turn, and records what it was shown."""

    def __init__(self, *replies):
        self.replies = [r if isinstance(r, str) else json.dumps(r) for r in replies]
        self.seen = []

    async def stream(self, messages, *, system=None):
        self.seen.append([(m.role, m.content) for m in messages])
        yield self.replies.pop(0)


class Approvals:
    """Stands in for the dialog: records every question and answers as told."""

    def __init__(self, *answers, default=True):
        self.answers, self.default, self.asked = list(answers), default, []

    async def __call__(self, kind, title, detail, warn):
        self.asked.append((kind, title, detail, warn))
        return self.answers.pop(0) if self.answers else self.default


class CoderCase(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        base = Path(self.directory.name)
        self.root = base / "project"
        (self.root / "tests").mkdir(parents=True)
        (self.root / "calc.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
        (self.root / "tests" / "test_calc.py").write_text(
            "import unittest\nfrom calc import add\n\n\nclass T(unittest.TestCase):\n"
            "    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n\n\n"
            "if __name__ == '__main__':\n    unittest.main()\n",
            encoding="utf-8",
        )
        (self.root / "tests" / "__init__.py").write_text("")
        (self.root / ".env").write_text("API_KEY=abc\n")
        self.work = Workspace(self.root, base / "data")
        self.steps = []

    def run_agent(self, model, approve=None, *, can_ask=True, task="fix add"):
        self.approve = approve or Approvals()
        agent = CodeAgent(
            task,
            model,
            self.work,
            self.approve,
            lambda key, detail: self.steps.append((key, detail)),
            can_ask=can_ask,
        )
        self.agent = agent
        return asyncio.run(agent.run())


class ContinuousCodingTests(CoderCase):
    def test_crossing_the_old_fifteen_minute_limit(self):
        for minutes in ("0", "15", "60"):
            with self.subTest(minutes=minutes), patch.object(coder, "time") as clock:
                clock.monotonic.side_effect = [0, 0, 901, 902]
                model = FakeModel({"do": "list"}, {"do": "done", "say": "finished"})
                agent = self.agent_for(model, time_limit=coder.coding_seconds(minutes))
                if minutes == "15":
                    with self.assertRaises(CodeError) as error:
                        asyncio.run(agent.run())
                    self.assertEqual(error.exception.code, "time")
                else:
                    self.assertEqual(asyncio.run(agent.run()), "finished")

    def agent_for(self, model, **options):
        return CodeAgent(
            "inspect", model, self.work, Approvals(), lambda *_: None,
            continue_batches=True, emit=self.steps.append, **options,
        )

    def test_unlimited_carries_history_past_forty_actions(self):
        model = FakeModel(
            *[{"do": "plan", "steps": [str(i)]} for i in range(42)],
            {"do": "done", "say": "finished"},
        )
        agent = self.agent_for(model, time_limit=0, max_steps=40)
        self.assertEqual(asyncio.run(agent.run()), "finished")
        self.assertTrue(any(e["type"] == "continuing" for e in self.steps))
        self.assertIn("Continue from the current state", model.seen[40][0][1])
        self.assertLessEqual(max(map(len, model.seen)), coder.HISTORY + 1)

    def test_deadline_and_stop_during_generation(self):
        class Slow:
            async def stream(self, *args, **kwargs):
                await asyncio.sleep(60)
                yield ""

        async def check():
            with self.assertRaises(CodeError) as error:
                await self.agent_for(Slow(), time_limit=0.02).run()
            self.assertEqual(error.exception.code, "time")
            task = asyncio.create_task(self.agent_for(Slow(), time_limit=0).run())
            await asyncio.sleep(0.02)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task

        asyncio.run(check())

    def test_transient_disconnect_retries_generation_only(self):
        class Interrupted(FakeModel):
            async def stream(self, messages, *, system=None):
                if len(self.seen) == 1:
                    self.seen.append([])
                    raise coder.FairyError(coder.Failure.INCOMPLETE)
                async for part in super().stream(messages, system=system):
                    yield part

        model = Interrupted({"do": "list"}, {"do": "done", "say": "ok"})
        self.assertEqual(asyncio.run(self.agent_for(model).run()), "ok")
        self.assertEqual(sum(e["type"] == "tool" for e in self.steps), 1)
        self.assertEqual(sum(e["type"] == "reconnecting" for e in self.steps), 1)

    def test_skip_covered_lines_but_allow_modified_or_truncated_content(self):
        agent = self.agent_for(FakeModel())
        path = self.root / "large.css"
        path.write_text(("a" * 90 + "\n") * 120)
        request = {"path": path.name, "start": 1, "end": 120}
        agent.read_range(request)
        self.assertIn("Already in context", agent.read_range(dict(request, start=20, end=35)))
        self.assertIn("100|", agent.read_range(dict(request, start=100)))
        path.write_text("fresh")
        self.assertIn("fresh", agent.read_range(request))
        agent.round_number += coder.HISTORY
        self.assertIn("fresh", agent.read_range(request))


class CodeAgentTests(CoderCase):
    def test_a_question_is_answered_after_reading_without_changing_or_asking_anything(self):
        model = FakeModel(
            {"do": "list", "path": "."},
            {"do": "read", "path": "calc.py"},
            {"do": "done", "say": "add subtracts"},
        )
        text = self.run_agent(model)
        self.assertEqual(text, "add subtracts")
        self.assertEqual(self.approve.asked, [])
        self.assertEqual([key for key, _ in self.steps], ["code_look", "code_read"])
        self.assertIn("return a - b", model.seen[2][-1][1])  # The model was shown what it read
        self.assertIn("calc.py", model.seen[0][0][1])  # Even the first message lists the folder

    def test_an_approved_edit_and_test_run_end_in_a_report_made_from_what_happened(self):
        model = FakeModel(
            {"do": "read", "path": "calc.py"},
            {"do": "edit", "path": "calc.py", "old": "a - b", "new": "a + b"},
            {"do": "run", "command": "python -m unittest discover -s tests -t ."},
            {"do": "done", "say": "fixed"},
        )
        text = self.run_agent(model)
        self.assertIn("return a + b", (self.root / "calc.py").read_text())
        self.assertEqual([a[0] for a in self.approve.asked], ["edit"])  # A plain test needs no OK
        self.assertIn("+    return a + b", self.approve.asked[0][2])
        self.assertIn("แก้ไขแล้ว: calc.py (+1 −1)", text)
        self.assertIn("→ ผ่าน", text)
        self.assertIn("โค้ด: ย้อนกลับ", text)
        self.assertTrue(text.startswith("fixed"))
        self.assertEqual(self.agent.commands[0][1], 0)

    def test_the_report_does_not_believe_the_model_when_the_tests_failed(self):
        model = FakeModel(
            {"do": "run", "command": 'python -c "import sys; sys.exit(1)"'},
            {"do": "done", "say": "all tests pass"},
        )
        # Not a plain test command, so it is asked about and allowed here.
        text = self.run_agent(model)
        self.assertIn("ไม่ผ่าน (exit 1)", text)
        self.assertEqual([a[0] for a in self.approve.asked], ["command"])

    def test_a_rejected_change_leaves_the_file_alone_and_the_model_is_told_not_to_repeat_it(self):
        model = FakeModel(
            {"do": "edit", "path": "calc.py", "old": "a - b", "new": "a + b"},
            {"do": "done", "say": "left it"},
        )
        text = self.run_agent(model, Approvals(False))
        self.assertIn("return a - b", (self.root / "calc.py").read_text())
        self.assertIn("rejected", model.seen[1][-1][1])
        self.assertIn("ผู้ใช้ไม่อนุญาตให้แก้: calc.py", text)
        self.assertNotIn("โค้ด: ย้อนกลับ", text)

    def test_commands_that_are_not_plain_tests_need_a_yes_and_a_no_stops_them(self):
        (self.root / "marker.txt").write_text("keep")
        model = FakeModel(
            {"do": "run", "command": "python -c \"open('ran.txt','w').write('x')\""},
            {"do": "done", "say": "ok"},
        )
        self.run_agent(model, Approvals(False))
        self.assertFalse((self.root / "ran.txt").exists())
        self.assertIn("did not allow", model.seen[1][-1][1])
        self.assertEqual(self.agent.commands, [])

    def test_dangerous_commands_are_never_even_asked_about(self):
        model = FakeModel({"do": "run", "command": "rd /s /q ."}, {"do": "done", "say": "no"})
        self.run_agent(model)
        self.assertEqual(self.approve.asked, [])
        self.assertIn("refused", model.seen[1][-1][1])
        self.assertTrue((self.root / "calc.py").exists())

    def test_secret_files_and_paths_outside_the_folder_are_refused_to_the_model(self):
        model = FakeModel(
            {"do": "read", "path": ".env"},
            {"do": "read", "path": "../x.py"},
            {"do": "done", "say": "no"},
        )
        self.run_agent(model)
        self.assertIn("Error (secret)", model.seen[1][-1][1])
        self.assertNotIn("abc", json.dumps(model.seen))
        self.assertIn("Error (outside)", model.seen[2][-1][1])

    def test_a_reply_that_is_not_an_action_is_corrected_twice_then_the_run_stops(self):
        model = FakeModel("I will fix it", "sure", "hmm")
        with self.assertRaises(CodeError) as error:
            self.run_agent(model)
        self.assertEqual(error.exception.code, "reply")
        self.assertIn("exactly one JSON", model.seen[1][-1][1])

    def test_one_bad_reply_between_good_ones_does_not_count_against_the_run(self):
        model = FakeModel(
            "oops", {"do": "list"}, "oops", {"do": "list"}, "oops", {"do": "done", "say": "fine"}
        )
        self.assertEqual(self.run_agent(model), "fine")

    def test_the_run_stops_at_the_step_limit_and_says_what_was_done(self):
        saved = coder.MAX_STEPS
        coder.MAX_STEPS = 3
        self.addCleanup(setattr, coder, "MAX_STEPS", saved)
        model = FakeModel(*[{"do": "list"}] * 3)
        with self.assertRaises(CodeError) as error:
            self.run_agent(model)
        self.assertEqual(error.exception.code, "steps")

    def test_stuck_reports_the_models_reason(self):
        model = FakeModel(
            {"do": "stuck", "say": "no tests here"}, {"do": "stuck", "say": "no tests here"}
        )
        with self.assertRaises(CodeError) as error:
            self.run_agent(model)
        self.assertEqual(error.exception.code, "stuck")
        self.assertIn("no tests here", error.exception.detail)

    def test_a_question_goes_to_the_user_as_an_ask_block_and_ends_the_run(self):
        model = FakeModel({"do": "ask", "question": "Which file?", "options": ["a.py", "b.py"]})
        text = self.run_agent(model)
        self.assertTrue(text.startswith("ASK: Which file?\n- a.py\n- b.py"))

    def test_when_asking_is_not_allowed_the_model_must_go_on(self):
        model = FakeModel({"do": "ask", "question": "Which?"}, {"do": "done", "say": "chose"})
        self.assertEqual(self.run_agent(model, can_ask=False), "chose")
        self.assertIn("may not ask", model.seen[1][-1][1])

    def test_the_history_stays_short_and_keeps_the_task_and_alternating_roles(self):
        model = FakeModel(
            *([{"do": "search", "text": f"w{i}"} for i in range(20)]), {"do": "done", "say": "x"}
        )
        self.run_agent(model)
        last = model.seen[-1]
        self.assertLessEqual(len(last), coder.HISTORY + 1)
        self.assertIn("Task: fix add", last[0][1])
        self.assertEqual(last[0][0], "user")
        for (before, _), (after, _) in zip(last, last[1:]):
            self.assertNotEqual(before, after)

    def test_a_new_file_can_be_written_and_the_change_is_in_the_report(self):
        model = FakeModel(
            {"do": "write", "path": "pkg/new.py", "content": "x = 1\n"},
            PASS,
            {"do": "done", "say": "ok"},
        )
        text = self.run_agent(model)
        self.assertEqual((self.root / "pkg" / "new.py").read_text(), "x = 1\n")
        self.assertIn("pkg/new.py (+1 −0)", text)

    def test_the_edit_can_be_undone_afterwards(self):
        model = FakeModel(
            {"do": "edit", "path": "calc.py", "old": "a - b", "new": "a + b"},
            PASS,
            {"do": "done", "say": "ok"},
        )
        self.run_agent(model)
        self.assertEqual(self.work.undo(), "calc.py")
        self.assertIn("return a - b", (self.root / "calc.py").read_text())


class EventTests(CoderCase):
    def run_with(self, model, *, mode="ask", approve=None):
        self.events = []
        self.approve = approve or Approvals()
        agent = CodeAgent(
            "fix add", model, self.work, self.approve, lambda *_: None, emit=self.events.append, mode=mode,
            undo_hint="พิมพ์ /undo",
        )  # fmt: skip
        self.agent = agent
        return asyncio.run(agent.run())

    def kinds(self):
        return [e["type"] for e in self.events]

    def test_each_step_is_reported_as_plain_data_with_thoughts_a_plan_and_numbered_tools(self):
        model = FakeModel(
            {"do": "plan", "thought": "ดูก่อน", "steps": ["a", "b", 5, "c"], "done": [0, 9, "x"]},
            {"do": "read", "thought": "อ่านไฟล์", "path": "calc.py"},
            {"do": "edit", "path": "calc.py", "old": "a - b", "new": "a + b"},
            {"do": "run", "command": "python -m unittest discover -s tests -t ."},
            {"do": "done", "thought": "จบ", "say": "เสร็จ"},
        )
        text = self.run_with(model)
        self.assertEqual(
            self.kinds(),
            [
                "thought",
                "plan",
                "thought",
                "tool",
                "result",
                "tool",
                "decision",
                "decision",
                "result",
                "tool",
                "decision",
                "result",
                "thought",
                "done",
            ],
        )
        plan = next(e for e in self.events if e["type"] == "plan")
        self.assertEqual((plan["steps"], plan["done"]), (["a", "b", "5", "c"], [0]))
        tools = [e for e in self.events if e["type"] == "tool"]
        self.assertEqual(
            [(t["id"], t["tool"]) for t in tools], [(1, "read"), (2, "edit"), (3, "run")]
        )
        self.assertIn("-    return a - b", tools[1]["diff"])
        self.assertEqual((tools[1]["added"], tools[1]["removed"]), (1, 1))
        states = [e["state"] for e in self.events if e["type"] == "decision"]
        self.assertEqual(states, ["asking", "applied", "running"])
        run_result = [e for e in self.events if e["type"] == "result"][-1]
        self.assertEqual(
            (run_result["ok"], run_result["code"]), (True, 0)
        )  # The fix was applied, so the real run passed
        self.assertTrue(text.endswith("พิมพ์ /undo"))
        json.dumps(self.events)  # Everything can be saved

    def test_read_only_mode_refuses_changes_and_unsafe_commands_without_asking(self):
        model = FakeModel(
            {"do": "edit", "path": "calc.py", "old": "a - b", "new": "a + b"},
            {"do": "write", "path": "n.py", "content": "x"},
            {"do": "run", "command": 'python -c "print(1)"'},
            {"do": "run", "command": "python -m unittest discover -s tests -t ."},
            {"do": "done", "say": "x"},
        )
        self.run_with(model, mode="read")
        self.assertEqual([a[0] for a in self.approve.asked], ["command"])  # The test only
        self.assertIn("a - b", (self.root / "calc.py").read_text())
        self.assertFalse((self.root / "n.py").exists())
        states = [e["state"] for e in self.events if e["type"] == "decision"]
        self.assertEqual(
            states, ["refused", "refused", "refused", "asking", "running"]
        )  # A test runs the project's code, so a read-only session asks
        self.assertIn("READ-ONLY", model.seen[0][0][1])

    def test_edit_mode_applies_without_asking_but_commands_still_ask(self):
        model = FakeModel(
            {"do": "edit", "path": "calc.py", "old": "a - b", "new": "a + b"},
            {"do": "run", "command": 'python -c "print(1)"'},
            {"do": "done", "say": "x"},
        )
        self.run_with(model, mode="edits")
        self.assertEqual([a[0] for a in self.approve.asked], ["command"])
        self.assertIn("a + b", (self.root / "calc.py").read_text())
        self.assertEqual([e["state"] for e in self.events if e["type"] == "decision"][0], "auto")
        self.assertIn("applied without asking", model.seen[0][0][1])

    def test_auto_mode_runs_ordinary_commands_without_asking_but_risky_ones_still_ask(self):
        model = FakeModel(
            {"do": "edit", "path": "calc.py", "old": "a - b", "new": "a + b"},
            {"do": "run", "command": "python calc.py"},
            {"do": "run", "command": "pip install requests"},
            {"do": "run", "command": "python -c \"import shutil; shutil.rmtree('../photos')\""},
            {"do": "run", "command": "rm -rf ."},
            {"do": "done", "say": "x"},
        )
        self.run_with(model, mode="auto", approve=Approvals(default=False))
        self.assertEqual([(a[0], a[3]) for a in self.approve.asked], [("command", True)] * 2)
        self.assertEqual([c[0] for c in self.agent.commands], ["python calc.py"])
        states = [e["state"] for e in self.events if e["type"] == "decision"]
        self.assertEqual(states, ["auto", "running"] + ["asking", "rejected"] * 2 + ["refused"])
        self.assertIn("a + b", (self.root / "calc.py").read_text())
        self.assertIn("without asking", model.seen[0][0][1])

    def test_a_stop_ends_the_running_command_at_once(self):
        (self.root / "slow.py").write_text(
            "import subprocess, sys\nsubprocess.run([sys.executable, '-c', 'import time; time.sleep(20)'])\n"
        )
        agent = CodeAgent(
            "fix add", FakeModel({"do": "run", "command": "python slow.py"}), self.work, Approvals(),
            lambda *_: None, mode="auto",
        )  # fmt: skip

        async def stopped():
            job = asyncio.create_task(agent.run())
            await asyncio.sleep(1)
            job.cancel()
            await job

        begun = time.monotonic()
        with self.assertRaises(asyncio.CancelledError):
            asyncio.run(stopped())
        self.assertLess(time.monotonic() - begun, 10)

    def test_auto_mode_still_keeps_secret_files_out(self):
        model = FakeModel({"do": "read", "path": ".env"}, {"do": "done", "say": "x"})
        self.run_with(model, mode="auto")
        results = [e for e in self.events if e["type"] == "result"]
        self.assertFalse(results[0]["ok"])

    def test_an_error_is_a_failed_result_and_an_unknown_mode_means_ask(self):
        model = FakeModel(
            {"do": "read", "path": ".env"},
            {"do": "read", "path": "../x"},
            {"do": "done", "say": "x"},
        )
        self.run_with(model, mode="whatever")
        self.assertEqual(self.agent.mode, "ask")
        results = [e for e in self.events if e["type"] == "result"]
        self.assertEqual([r["ok"] for r in results], [False, False])
        self.assertTrue(results[0]["output"].startswith("Error (secret)"))

    def test_a_longer_run_can_be_allowed(self):
        model = FakeModel(
            *([{"do": "search", "text": f"w{i}"} for i in range(30)]), {"do": "done", "say": "x"}
        )
        events = []
        agent = CodeAgent(
            "t", model, self.work, Approvals(), lambda *_: None, emit=events.append, max_steps=40
        )
        self.assertEqual(asyncio.run(agent.run()), "x")
        self.assertEqual(agent.steps, 30)


class SmallModelHelpTests(CoderCase):
    def test_a_missed_edit_says_what_is_close_and_a_repeat_is_called_out(self):
        bad = {"do": "edit", "path": "calc.py", "old": "return a - c", "new": "return a + b"}
        model = FakeModel(bad, bad, bad, {"do": "done", "say": "x"})
        self.run_agent(model)
        first, second, third = (m[-1][1] for m in model.seen[1:4])
        self.assertIn("closest lines", first)
        self.assertIn("return a - b", first)
        self.assertIn("without the line numbers", first)
        self.assertNotIn("exactly this before", first)
        self.assertIn("exactly this before", second)
        self.assertIn("exactly this before", third)

    def test_a_plan_without_its_verb_is_a_plan(self):
        for reply in ('{"thought": "t", "plan": {"steps": ["a", "b"], "done": [0]}}', '{"thought": "t", "plan": ["a", "b"], "done": [0]}'):
            self.assertEqual(read_action(reply), {"do": "plan", "thought": "t", "steps": ["a", "b"], "done": [0]})
        for reply in ("no", "{}", "[1]", '{"plan": "x"}', '{"plan": {"steps": 1}}', "} {"):
            self.assertIsNone(read_action(reply), reply)

    def test_giving_up_after_a_change_is_sent_back_once(self):
        edit = {"do": "edit", "path": "calc.py", "old": "a - b", "new": "a + b"}
        model = FakeModel(edit, {"do": "stuck", "say": "x"}, PASS, {"do": "done", "say": "fixed"})
        self.assertIn("fixed", self.run_agent(model))
        self.assertIn("already changed files", model.seen[2][-1][1])

    def test_a_question_of_the_user_is_not_handed_back(self):
        ask = {"do": "ask", "question": "What is wrong?", "options": ["A", "B"]}
        model = FakeModel(ask, {"do": "done", "say": "The sign."})
        agent = CodeAgent("what is wrong?", model, self.work, Approvals(), lambda *_: None, mode="read")
        self.assertIn("The sign.", asyncio.run(agent.run()))
        self.assertIn("waiting for your answer", model.seen[1][-1][1])

    def test_a_missing_test_folder_is_no_failure_of_the_change(self):
        model = FakeModel({"do": "run", "command": "python -m unittest discover -s nowhere"}, {"do": "stuck", "say": "x"}, {"do": "done", "say": "x"})
        self.run_agent(model)
        self.assertIn("no such test folder", model.seen[1][-1][1])

    def test_the_model_sees_its_own_code_with_the_indentation_it_wrote(self):
        edit = {"do": "edit", "path": "calc.py", "old": "    return a - b", "new": "    if a:\n        return a + b"}
        model = FakeModel(edit, {"do": "done", "say": "x"}, {"do": "done", "say": "x"}, {"do": "done", "say": "x"})
        self.run_agent(model)
        self.assertIn("\\n        return a + b", model.seen[1][-2][1])

    def test_a_model_that_gives_up_early_is_sent_back_to_work_once(self):
        model = FakeModel(
            {"do": "stuck", "say": "ไม่แน่ใจ"},
            {"do": "edit", "path": "calc.py", "old": "a - b", "new": "a + b"},
            PASS,
            {"do": "done", "say": "x"},
        )
        self.run_agent(model)
        self.assertIn("Do not give up yet", model.seen[1][-1][1])
        self.assertIn("a + b", (self.root / "calc.py").read_text())

    def test_a_second_giving_up_is_accepted(self):
        model = FakeModel({"do": "stuck", "say": "a"}, {"do": "stuck", "say": "b"})
        with self.assertRaises(CodeError) as error:
            self.run_agent(model)
        self.assertEqual(error.exception.code, "stuck")
        self.assertIn("b", error.exception.detail)

    def test_the_same_test_run_with_the_same_result_is_called_out_and_then_stopped(self):
        run = {"do": "run", "command": 'python -c "import sys; sys.exit(1)"'}
        model = FakeModel(*([run] * 8), {"do": "done", "say": "x"})
        with self.assertRaises(CodeError) as error:
            self.run_agent(model)
        self.assertEqual(error.exception.code, "stuck")
        self.assertIn("ซ้ำ", error.exception.detail)
        self.assertEqual(len(self.agent.commands), 1 + coder.LOOP_STOP)
        self.assertIn("exactly this before", model.seen[2][-1][1])

    def test_a_different_action_or_a_different_result_resets_the_count(self):
        bad = {"do": "edit", "path": "calc.py", "old": "return a - c", "new": "x"}
        model = FakeModel(bad, {"do": "list"}, bad, bad, {"do": "done", "say": "x"})
        self.run_agent(model)
        self.assertNotIn("exactly this before", model.seen[3][-1][1])
        self.assertIn("exactly this before", model.seen[4][-1][1])

    def test_tests_are_recognised_and_changing_one_is_flagged_in_the_event_and_the_report(self):
        from fairy.coder import is_test_file

        for yes in (
            "tests/test_calc.py",
            "test_x.py",
            "src/foo.test.ts",
            "a/b_test.go",
            "__tests__/a.js",
            "spec/x.rb",
            "src" + chr(92) + "tests" + chr(92) + "a.py",
        ):
            self.assertTrue(is_test_file(yes), yes)
        for no in ("calc.py", "src/contest.py", "latest.py", "docs/testing_guide.md"):
            self.assertFalse(is_test_file(no), no)
        model = FakeModel(
            {
                "do": "edit",
                "path": "tests/test_calc.py",
                "old": "add(2, 3), 5",
                "new": "add(2, 3), -1",
            },
            PASS,
            {"do": "done", "say": "x"},
        )
        events = []
        agent = CodeAgent("fix", model, self.work, Approvals(), lambda *_: None, emit=events.append)
        text = asyncio.run(agent.run())
        self.assertTrue(next(e for e in events if e["type"] == "tool")["test_file"])
        self.assertIn("มีการแก้ไฟล์เทสต์", text)

    def test_a_report_does_not_let_a_failed_last_run_pass_as_success(self):
        model = FakeModel(
            {"do": "run", "command": 'python -c "import sys; sys.exit(2)"'},
            {"do": "done", "say": "เสร็จแล้ว ทุกอย่างผ่าน"},
        )
        text = self.run_agent(model)
        self.assertIn("ยังไม่ผ่าน", text)

    def test_a_thai_task_asks_for_thai_thoughts_and_the_rules_forbid_weakening_tests(self):
        model = FakeModel({"do": "done", "say": "x"})
        self.run_agent(model, task="แก้บั๊ก")
        self.assertIn("in Thai", model.seen[0][0][1])
        self.assertIn("Never change a test", coder.SYSTEM)
        english = FakeModel({"do": "done", "say": "x"})
        self.run_agent(english, task="fix the bug")
        self.assertNotIn("in Thai", english.seen[0][0][1])


class StatusTextTests(unittest.TestCase):
    def test_every_step_the_agent_reports_has_a_status_text_in_both_languages(self):
        from fairy.strings import STRINGS

        for key in (
            "code_look", "code_read", "code_search", "code_edit", "code_ask_command", "code_run",
        ):  # fmt: skip
            with self.subTest(key):
                self.assertIn("desktop_" + key, STRINGS)


if __name__ == "__main__":
    unittest.main()


class PlanningTests(CoderCase):
    EDIT = {"do": "edit", "path": "calc.py", "old": "a - b", "new": "a + b"}

    def test_done_is_sent_back_when_the_change_was_never_run(self):
        model = FakeModel(self.EDIT, {"do": "done", "say": "x"}, PASS, {"do": "done", "say": "y"})
        self.run_agent(model)
        self.assertIn("have not run the tests", model.seen[2][-1][1])
        self.assertEqual(self.agent.bounces, 1)

    def test_done_is_sent_back_while_the_last_run_fails_and_only_twice(self):
        fail = {"do": "run", "command": 'python -c "import sys; sys.exit(3)"'}
        model = FakeModel(self.EDIT, fail, *[{"do": "done", "say": "x"}] * 3)
        text = self.run_agent(model)
        self.assertIn("last command you ran failed", model.seen[3][-1][1])
        self.assertEqual(self.agent.bounces, 2)
        self.assertIn("ยังไม่ผ่าน", text)  # The third try is let through, and the report still says so

    def test_a_read_only_answer_or_a_run_with_no_changes_is_never_sent_back(self):
        self.run_agent(FakeModel({"do": "done", "say": "x"}))
        self.assertEqual(self.agent.bounces, 0)

    def test_the_first_edit_without_a_plan_is_held_back_once_after_looking_around(self):
        model = FakeModel(
            {"do": "list"}, {"do": "read", "path": "calc.py"}, self.EDIT, self.EDIT, PASS,
            {"do": "done", "say": "x"},
        )  # fmt: skip
        self.run_agent(model)
        self.assertIn("send your plan", model.seen[3][-1][1])
        self.assertIn("a + b", (self.root / "calc.py").read_text())
        self.assertEqual(self.agent.changes[0][0], "calc.py")
        self.assertEqual(
            len(self.agent.changes), 1
        )  # The held edit was resent and the repeat refused to apply twice

    def test_a_plan_before_the_edit_is_not_asked_for_again(self):
        model = FakeModel(
            {"do": "list"}, {"do": "read", "path": "calc.py"},
            {"do": "plan", "steps": ["fix add", "run tests"], "done": []},
            self.EDIT, PASS, {"do": "done", "say": "x"},
        )  # fmt: skip
        self.run_agent(model)
        self.assertFalse(any("send your plan" in m[1] for seen in model.seen for m in seen))

    def test_the_plan_and_what_is_next_follow_every_result(self):
        model = FakeModel(
            {"do": "plan", "steps": ["fix add", "run tests"], "done": []},
            {"do": "list"},
            {"do": "plan", "steps": ["fix add", "run tests"], "done": [0]},
            {"do": "list", "path": "tests"},
            {"do": "done", "say": "x"},
        )
        self.run_agent(model)
        self.assertIn("0/2 done. Next: fix add", model.seen[2][-1][1])
        self.assertIn("1/2 done. Next: run tests", model.seen[4][-1][1])

    def test_after_two_failed_runs_the_model_is_told_to_step_back_and_replan(self):
        fail1 = {"do": "run", "command": 'python -c "import sys; sys.exit(1)"'}
        fail2 = {"do": "run", "command": 'python -c "import sys; sys.exit(2)"'}
        model = FakeModel(
            fail1, fail2, *[{"do": "stuck", "say": "x"}] * 2
        )  # The first giving up is pushed back
        with self.assertRaises(CodeError):
            self.run_agent(model)
        self.assertNotIn("revised", model.seen[1][-1][1])
        self.assertIn('revised "plan"', model.seen[2][-1][1])
