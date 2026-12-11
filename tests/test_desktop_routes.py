"""Remembering which way of pressing a control works in which app, so a way that never works is not tried again."""

import asyncio
import tempfile
import unittest
from pathlib import Path

from fairy.agent import Agent, Element
from fairy.desktop_routes import SKIP_AFTER, Routes, app_of, worth_keeping
from fairy.storage import Storage

DAY = 86400


class RoutesTests(unittest.TestCase):
    def rows(self, ok, fail, age_days=0, route="uia"):
        return [("Notepad", "button", "Save", route, ok, fail, 40, 1_000_000 - age_days * DAY)]

    def test_a_way_that_never_worked_is_skipped_after_two_failures(self):
        routes = Routes(self.rows(0, SKIP_AFTER), now=1_000_000)
        self.assertTrue(routes.skip("Notepad", "button", "Save"))
        self.assertFalse(Routes(self.rows(0, SKIP_AFTER - 1), now=1_000_000).skip("Notepad", "button", "Save"))

    def test_a_way_that_worked_even_once_is_never_skipped(self):
        self.assertFalse(Routes(self.rows(1, 9), now=1_000_000).skip("Notepad", "button", "Save"))

    def test_old_failures_are_forgotten_so_an_updated_app_is_tried_again(self):
        self.assertFalse(Routes(self.rows(0, 5, age_days=31), now=1_000_000).skip("Notepad", "button", "Save"))

    def test_another_control_or_app_is_not_affected(self):
        routes = Routes(self.rows(0, 5), now=1_000_000)
        self.assertFalse(routes.skip("Notepad", "button", "Open"))
        self.assertFalse(routes.skip("Paint", "button", "Save"))

    def test_the_app_is_the_last_part_of_the_window_title(self):
        self.assertEqual(app_of("notes.txt - Notepad"), "Notepad")
        self.assertEqual(app_of("Calculator"), "Calculator")
        self.assertEqual(len(app_of("x" * 200)), 40)

    def test_private_looking_names_are_not_kept(self):
        self.assertTrue(worth_keeping("Save"))
        for name in ("", "x" * 61, "Password", "รหัสผ่าน", "Card number"):
            self.assertFalse(worth_keeping(name), name)


class StorageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Storage(Path(folder.name) / "fairy.sqlite3")
        self.addCleanup(self.store.db.close)

    def test_events_add_up_and_are_read_back(self):
        self.store.record_routes([("Notepad", "button", "Save", "uia", False, 50)], now=100)
        self.store.record_routes([("Notepad", "button", "Save", "uia", False, 30)], now=200)
        self.store.record_routes([("Notepad", "button", "Save", "uia", True, 10)], now=300)
        (row,) = self.store.desktop_routes()
        self.assertEqual(row[:6], ("Notepad", "button", "Save", "uia", 1, 2))
        self.assertEqual(row[7], 300)

    def test_only_the_newest_rows_are_kept(self):
        self.store.record_routes([("A", "button", f"b{i}", "uia", True, 5) for i in range(900)], now=1)
        self.store.record_routes([("A", "button", "last", "uia", True, 5)], now=2)
        rows = self.store.desktop_routes()
        self.assertLessEqual(len(rows), 800)
        self.assertIn("last", {row[2] for row in rows})

    def test_clearing_forgets_them(self):
        self.store.record_routes([("A", "button", "b", "uia", True, 5)], now=1)
        self.store.clear_workroom()
        self.assertEqual(self.store.desktop_routes(), [])


class FakeInternal:
    def __init__(self, works):
        self.works, self.tried = works, 0

    async def click(self, name, x, y):
        self.tried += 1
        return "invoke" if self.works else None


class FakeMcp:
    def __init__(self):
        self.calls = []

    async def call(self, tool, **kwargs):
        self.calls.append(tool)
        return ""


class AgentTests(unittest.TestCase):
    def agent(self, works, known=(), events=None):
        class Quiet(Agent):
            async def guard(self, mcp):
                return None

            async def glide(self, where):
                return None

            def point(self, *args):
                return None

        agent = Quiet(
            "goal",
            None,
            lambda *_: None,
            internal=FakeInternal(works),
            known_routes=known,
            route=((lambda *e: events.append(e)) if events is not None else None),
        )
        agent.bounds = [(0, 0, 1000, 1000)]
        return agent

    def click(self, agent):
        elements = [Element(100, 100, "button", "Save")]
        return asyncio.run(agent.run_step(FakeMcp(), {"do": "click", "id": 1}, elements, "a.txt - Notepad"))

    def test_the_result_of_each_try_is_reported_with_the_app_and_control(self):
        events = []
        self.click(self.agent(True, events=events))
        self.click(self.agent(False, events=events))
        self.assertEqual([e[:5] for e in events], [("Notepad", "button", "Save", "uia", True), ("Notepad", "button", "Save", "uia", False)])
        self.assertTrue(all(isinstance(e[5], int) and e[5] >= 0 for e in events))

    def test_a_known_dead_end_skips_the_try_and_goes_straight_to_the_mouse(self):
        agent = self.agent(False, known=[("Notepad", "button", "Save", "uia", 0, 3, 40, 2_000_000_000)])
        text = self.click(agent)
        self.assertEqual(agent.internal.tried, 0)
        self.assertEqual(text, "Clicked Save")

    def test_without_memory_it_behaves_as_before(self):
        agent = self.agent(True)
        self.assertIn("without the mouse", self.click(agent))
        self.assertEqual(agent.internal.tried, 1)


if __name__ == "__main__":
    unittest.main()


class WorkerHandsRoutesToTheAgent(unittest.TestCase):
    def test_run_agent_takes_the_route_arguments_the_worker_passes(self):
        import inspect

        from fairy.agent import run_agent

        self.assertLessEqual({"known_routes", "route"}, set(inspect.signature(run_agent).parameters))
