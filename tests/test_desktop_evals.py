import unittest
from dataclasses import replace
from unittest.mock import patch

from fairy import agent
from fairy.desktop_evals import CASES, INTERNAL_CASES, FixtureDesktop, ScriptedModel, run_case


class DesktopEvaluationTests(unittest.IsolatedAsyncioTestCase):
    async def test_all_five_scripted_cases_use_only_expected_input(self):
        with patch.object(agent, "SETTLE", 0):
            results = [await run_case(case, timeout=2) for case in CASES]
        self.assertEqual(len(results), 5)
        self.assertTrue(all(result["passed"] for result in results), results)
        self.assertEqual(
            sum(result["wrong_inputs"] + result["repeated_inputs"] for result in results), 0
        )

    async def test_internal_path_saves_the_mouse_and_falls_back_where_it_cannot_act(self):
        with patch.object(agent, "SETTLE", 0):
            click, typing, fallback = [await run_case(case, timeout=2) for case in INTERNAL_CASES]
        for result in (click, typing, fallback):
            self.assertTrue(result["passed"], result)
        self.assertEqual((click["mouse_inputs"], typing["mouse_inputs"]), (0, 0))
        self.assertEqual(
            fallback["mouse_inputs"], 1
        )  # No pattern for that control: the mouse clicks it

    async def test_the_same_goals_without_the_internal_path_use_the_mouse(self):
        from dataclasses import replace

        with patch.object(agent, "SETTLE", 0):
            results = [
                await run_case(
                    replace(
                        case,
                        drivable=None,
                        expected=(("Click", *case.expected[0][1:3]),)
                        if case.id == "internal-click"
                        else (("Type", *case.expected[0][1:]),),
                    ),
                    timeout=2,
                )
                for case in INTERNAL_CASES[:2]
            ]
        self.assertEqual([result["mouse_inputs"] for result in results], [1, 1])

    async def test_model_cannot_launch_real_apps_or_websites(self):
        case = replace(CASES[0], goal="ตรวจสอบสถานะ Downloads")
        model = ScriptedModel(
            [
                {"do": "open_app", "name": "Notepad"},
                {"do": "open_url", "url": "https://example.com"},
                {"do": "done", "evidence": "Downloads ready"},
            ]
        )
        with (
            patch.object(agent, "SETTLE", 0),
            patch.object(agent, "launch_app", side_effect=AssertionError("real app was opened")),
            patch.object(
                agent.os,
                "startfile",
                create=True,
                side_effect=AssertionError("real site was opened"),
            ),
        ):
            result = await run_case(case, model, timeout=2)
        self.assertTrue(result["passed"])
        self.assertEqual(result["input_steps"], 0)
        self.assertEqual(result["turns"], 3)

    async def test_wrong_and_repeated_inputs_are_measured_from_the_fixture(self):
        desktop = FixtureDesktop(CASES[0])
        await desktop.call("Click", loc=[321, 100], clicks=1)
        await desktop.call("Click", loc=[322, 100], clicks=1)
        self.assertEqual(
            desktop.metrics(), {"input_steps": 2, "wrong_inputs": 2, "repeated_inputs": 1}
        )

    async def test_selected_destination_does_not_need_the_model(self):
        result = await run_case(CASES[0], ScriptedModel([]), timeout=2)
        self.assertTrue(result["passed"])
        self.assertEqual((result["turns"], result["input_steps"]), (0, 0))

    async def test_type_only_drops_unrequested_enter(self):
        model = ScriptedModel(
            [
                {"do": "type", "id": 1, "text": "Project Atlas", "enter": True},
                {"do": "done", "evidence": "Project Atlas"},
            ]
        )
        with patch.object(agent, "SETTLE", 0):
            result = await run_case(CASES[-1], model, timeout=2)
        self.assertTrue(result["passed"])
        self.assertEqual(result["input_steps"], 1)

    async def test_duplicate_buttons_are_described_with_nearby_row_labels(self):
        desktop = FixtureDesktop(CASES[3])
        front, others, elements = agent.screen_state(desktop.page())
        context = agent.describe(front, others, elements)
        self.assertIn('button "Details" [row label: "Account"]', context)
        self.assertIn('button "Details" [row label: "Storage"]', context)

    async def test_direct_row_click_requires_a_unique_match(self):
        desktop = FixtureDesktop(CASES[3])
        _, _, elements = agent.screen_state(desktop.page())
        self.assertEqual(agent.direct_row_click("click Details beside Storage", elements), 4)
        self.assertIsNone(
            agent.direct_row_click("click Details beside Storage", [*elements, elements[-1]])
        )
        self.assertIsNone(
            agent.direct_row_click("click Details beside Storage then export", elements)
        )
