"""The real-computer benchmark: its checks and summary, with no window touched."""

import unittest

from fairy import desktop_control as desktop
from fairy.apps import App
from fairy.control_bench import TASKS, Task, passed, summarize


class Checks(unittest.TestCase):
    def test_every_task_is_a_screen_job_with_a_unique_id(self):
        self.assertEqual(len({task.id for task in TASKS}), len(TASKS))
        apps = [App("Notepad", "n"), App("Calculator", "c"), App("File Explorer", "e")]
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


if __name__ == "__main__":
    unittest.main()
