import unittest

from fairy import agent
from fairy.agent import recovery_hint
from fairy.desktop_control import DesktopError
from tests.test_agent import SNAPSHOT, FakeDesktop, FakeModel, content, drive


class Scripted(FakeDesktop):
    """A desktop whose tools fail the way Windows-MCP did in the control log."""

    def __init__(self, failures=(), snapshots=None):
        super().__init__()
        self.failures = list(failures)  # (tool, message) in the order the failures happen
        self.snapshots = list(snapshots or ())
        self.snapshot_errors = 0

    async def call(self, tool, **args):
        if tool == "Snapshot" and self.snapshot_errors:
            self.snapshot_errors -= 1
            raise DesktopError("desktop_tool_error", "Snapshot failed")
        for index, (name, message) in enumerate(self.failures):
            if name == tool:
                del self.failures[index]
                self.calls.append((tool, args))
                raise DesktopError("desktop_tool_error", message)
        if tool == "Snapshot" and self.snapshots:
            self.calls.append((tool, args))
            return content(self.snapshots.pop(0))
        return await super().call(tool, **args)


class PersistenceCase(unittest.TestCase):
    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control)
        agent.SETTLE = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(self.restore)

    def restore(self):
        agent.SETTLE, agent.initial_control = self.saved


class KeepsTryingTests(PersistenceCase):
    def test_a_window_that_will_not_come_to_the_front_is_a_hint_not_the_end(self):
        desktop = Scripted(
            [
                (
                    "App",
                    "Error calling tool 'App': Failed to bring X to the foreground within 1 second.",
                )
            ]
        )
        model = FakeModel(
            '{"do":"switch","name":"Chrome"}',
            '{"do":"click","id":2}',
            '{"do":"done","say":"ok"}',
        )
        _, (key, _) = drive(model, desktop)
        self.assertEqual(key, "desktop_agent_done")
        told = model.seen[1][0][-2]
        self.assertIn("Failed to bring X to the foreground", told)
        self.assertIn("alt+tab", told)

    def test_a_website_named_as_an_app_is_pointed_to_open_url(self):
        self.assertIn(
            "open_url", recovery_hint("Error calling tool 'App': Application Youtube not found.")
        )
        self.assertIn("alt+tab", recovery_hint("Failed to bring Chrome to the foreground"))
        self.assertEqual(recovery_hint("something else"), "Try a different way.")

    def test_failures_only_count_when_they_come_one_after_another(self):
        # Four errors, then a step that works, then four more: never five in a row.
        errors = [("Type", "Either loc or label must be provided.")] * 8
        desktop = Scripted(errors)
        type_step = '{"do":"type","id":1,"text":"a"}'
        key_step = '{"do":"key","keys":"tab"}'
        steps = [type_step] * 4 + [key_step] + [type_step] * 4 + ['{"do":"done","say":"ok"}']
        _, (key, text) = drive(FakeModel(*steps), desktop)
        self.assertEqual(key, "desktop_agent_done")
        self.assertIn("Either loc or label", text)  # What failed is kept for the user to read

    def test_five_errors_in_a_row_stop_and_the_report_says_what_was_tried(self):
        desktop = Scripted([("Type", "No such field")] * 9)
        with self.assertRaises(DesktopError) as caught:
            drive(FakeModel(*['{"do":"type","id":1,"text":"a"}'] * 9), desktop)
        self.assertEqual(caught.exception.reason, "desktop_agent_stuck")
        self.assertIn("ติดกัน 5 ครั้ง", caught.exception.value)
        self.assertIn("ที่ลองแล้วไม่สำเร็จ", caught.exception.value)

    def test_a_failing_snapshot_is_read_again_before_giving_up(self):
        desktop = Scripted()
        desktop.snapshot_errors = 2
        _, (key, _) = drive(
            FakeModel('{"do":"key","keys":"tab"}', '{"do":"done","say":"ok"}'), desktop
        )
        self.assertEqual(key, "desktop_agent_done")
        desktop = Scripted()
        desktop.snapshot_errors = 5
        with self.assertRaises(DesktopError) as caught:
            drive(FakeModel('{"do":"done","say":"x"}'), desktop)
        self.assertEqual(caught.exception.reason, "desktop_agent_stuck")
        self.assertIn("อ่านหน้าจอไม่ได้", caught.exception.value)

    def test_the_first_stuck_is_answered_with_another_way_and_the_job_goes_on(self):
        model = FakeModel(
            '{"do":"key","keys":"tab"}',
            '{"do":"stuck","say":"I cannot find the button"}',
            '{"do":"click","id":2}',
            '{"do":"done","say":"found it"}',
        )
        desktop, (key, text) = drive(model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertIn("found it", text)
        pushed = model.seen[2][0][-2]
        self.assertIn("Do not give up yet", pushed)
        self.assertIn("กดปุ่ม tab", pushed)  # It is told what was already tried

    def test_a_stuck_that_repeats_after_two_pushbacks_is_believed(self):
        model = FakeModel(*['{"do":"stuck","say":"it really is impossible"}'] * 3)
        with self.assertRaises(DesktopError) as caught:
            drive(model)
        self.assertEqual(caught.exception.reason, "desktop_agent_stuck")
        self.assertIn("it really is impossible", caught.exception.value)
        self.assertEqual(len(model.seen), 3)

    def test_a_stuck_about_a_password_or_payment_is_not_pushed_back(self):
        for why in ("I need the user's password", "This needs a payment: ซื้อ"):
            with self.subTest(why):
                model = FakeModel(f'{{"do":"stuck","say":"{why}"}}')
                with self.assertRaises(DesktopError) as caught:
                    drive(model)
                self.assertEqual(len(model.seen), 1)
                self.assertIn(why, caught.exception.value)

    def test_the_same_step_on_a_screen_that_changes_is_work_not_a_loop(self):
        pages = [SNAPSHOT.replace("coffee", f"page {number}") for number in range(12)]
        desktop = Scripted(snapshots=pages)
        steps = ['{"do":"scroll","dir":"down"}'] * 10 + ['{"do":"done","say":"ok"}']
        _, (key, _) = drive(FakeModel(*steps), desktop)
        self.assertEqual(key, "desktop_agent_done")

    def test_a_model_that_is_too_slow_once_is_asked_again(self):
        class Slow(FakeModel):
            def __init__(self, *replies):
                super().__init__(*replies)
                self.late = True

            async def stream(self, messages, *, system=None):
                if self.late:
                    self.late = False
                    raise TimeoutError
                async for chunk in super().stream(messages, system=system):
                    yield chunk

        _, (key, _) = drive(Slow('{"do":"key","keys":"tab"}', '{"do":"done","say":"ok"}'))
        self.assertEqual(key, "desktop_agent_done")

        class Never(FakeModel):
            async def stream(self, messages, *, system=None):
                raise TimeoutError
                yield ""

        with self.assertRaises(DesktopError) as caught:
            drive(Never())
        self.assertEqual(caught.exception.reason, "desktop_agent_stuck")
        self.assertIn("โมเดลตอบช้า", caught.exception.value)

    def test_a_long_job_forgets_old_turns_but_keeps_the_goal_and_what_was_done(self):
        pages = [SNAPSHOT.replace("coffee", f"p{number}") for number in range(60)]
        desktop = Scripted(snapshots=pages)
        steps = ['{"do":"scroll","dir":"down"}'] * 30 + ['{"do":"done","say":"ok"}']
        model = FakeModel(*steps)
        _, (key, _) = drive(model, desktop)
        self.assertEqual(key, "desktop_agent_done")
        last_turns, _ = model.seen[-1]
        self.assertLessEqual(len(last_turns), agent.MAX_HISTORY + 6)
        self.assertIn("Goal: do it", last_turns[0])
        self.assertTrue(any("Done so far" in turn for turn in last_turns))

    def test_the_limits_are_those_of_a_job_that_keeps_going(self):
        self.assertGreaterEqual(agent.MAX_STEPS, 40)
        self.assertGreaterEqual(agent.TOTAL_TIMEOUT, 900)

    def test_the_step_limit_still_ends_an_endless_job_honestly(self):
        saved = agent.MAX_STEPS
        agent.MAX_STEPS = 3
        self.addCleanup(setattr, agent, "MAX_STEPS", saved)
        pages = [SNAPSHOT.replace("coffee", f"q{number}") for number in range(10)]
        with self.assertRaises(DesktopError) as caught:
            drive(FakeModel(*['{"do":"scroll","dir":"down"}'] * 10), Scripted(snapshots=pages))
        self.assertEqual(caught.exception.reason, "desktop_agent_ask")  # Whether to go on
        self.assertIn("ขั้นตอนที่ Fairy ทำจริง", caught.exception.value)


if __name__ == "__main__":
    unittest.main()
