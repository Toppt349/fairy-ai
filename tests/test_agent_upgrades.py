"""Regression tests for screen-control upgrades 1-3: submit=true, bilingual by_names, and OCR fallback."""

import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from fairy import ocr_elements
from fairy.agent import Agent, Element, by_names


class AgentUpgradesTests(unittest.TestCase):
    def test_bilingual_by_names_matches_thai_to_english_controls(self):
        elements = [
            Element(100, 50, "button", "Save"),
            Element(250, 50, "edit", "Search"),
            Element(400, 50, "button", "Settings"),
            Element(500, 50, "text", "Save"),  # text role must be ignored
        ]
        self.assertEqual(by_names(["บันทึก"], elements), [1])
        self.assertEqual(by_names(["ค้นหา"], elements), [2])
        self.assertEqual(by_names(["ตั้งค่า"], elements), [3])
        self.assertEqual(by_names(["Save"], elements), [1])

        # Ambiguous synonym match still returns a helpful error string instead of guessing
        ambig = [Element(100, 50, "button", "Save"), Element(200, 50, "button", "OK")]
        res = by_names(["บันทึก"], ambig)
        self.assertIsInstance(res, str)
        self.assertIn("Several", res)

    def test_lines_to_elements_deduplicates_against_existing_uia_controls(self):
        existing = [Element(150, 60, "button", "Play")]
        boxes = [
            ocr_elements.OcrBox("Play", 120, 48, 60, 24),  # center (150, 60) -> duplicate!
            ocr_elements.OcrBox("Export Video", 400, 100, 120, 30),  # center (460, 115) -> kept!
            ocr_elements.OcrBox("x", 10, 10, 8, 8),  # too short -> skipped
        ]
        added = ocr_elements.lines_to_elements(boxes, element_cls=Element, existing=existing)
        self.assertEqual(len(added), 1)
        self.assertEqual(added[0].name, "Export Video")
        self.assertEqual(added[0].role, "ocr")
        self.assertEqual((added[0].x, added[0].y), (460, 115))

    def test_type_accepts_submit_true_alias_for_enter(self):
        mcp = MagicMock()
        mcp.status = AsyncMock()
        mcp.call = AsyncMock(return_value="typed")
        agent = Agent("search YouTube for lofi", MagicMock(), lambda *a: None)
        agent.bounds = [(0, 0, 1920, 1080)]
        elements = [Element(300, 80, "edit", "Search")]

        outcome = asyncio.run(
            agent.run_step(mcp, {"do": "type", "id": 1, "text": "lofi", "submit": True}, elements, "Chrome")
        )
        self.assertIn("Typed", outcome)
        called_kwargs = mcp.call.call_args.kwargs
        self.assertTrue(called_kwargs.get("press_enter"))

    def test_fast_mode_skips_auto_screenshot_when_controls_exist_and_uia_budget_is_tight(self):
        from fairy import uia

        self.assertLessEqual(uia.SCAN_SECONDS, 2.5)
        self.assertLessEqual(uia.SCAN_BUDGET, 1.5)

        mcp = MagicMock()
        mcp.call = AsyncMock()
        provider = MagicMock()
        provider.can_see = True
        agent = Agent("click button", provider, lambda *a: None, pace=lambda: 0.35)
        agent.bounds = [(0, 0, 1920, 1080)]

        # In fast mode with 2 controls already found, no auto screenshot should be requested
        pics = asyncio.run(agent.look_at_screen(mcp, count=2))
        self.assertEqual(pics, ())
        mcp.call.assert_not_called()

    def test_safe_batch_executes_up_to_3_steps_and_blocks_unsafe_subactions(self):
        from fairy.agent import parse_action

        parsed = parse_action(
            '{"do":"chain","steps":[{"do":"key","keys":"ctrl+l"},{"do":"type","id":1,"text":"youtube.com","enter":true}]}'
        )
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["do"], "chain")

        mcp = MagicMock()
        mcp.status = AsyncMock()
        mcp.call = AsyncMock(return_value="ok")
        agent = Agent("open youtube", MagicMock(), lambda *a: None, pace=lambda: 0.35)
        agent.bounds = [(0, 0, 1920, 1080)]
        elements = [Element(300, 50, "edit", "Address bar")]

        res = asyncio.run(agent.act(mcp, parsed, elements, "Chrome"))
        self.assertIn("Batch (2/2)", res)
        self.assertEqual(mcp.call.call_count, 2)

        # Rejects > 3 steps
        too_many = {"do": "batch", "steps": [{"do": "key", "keys": "tab"}] * 4}
        self.assertIn("1 to 3", asyncio.run(agent.act(mcp, too_many, elements, "Chrome")))

        # Rejects disallowed sub-action like open_app inside batch
        bad_sub = {"do": "batch", "steps": [{"do": "open_app", "name": "Notepad"}]}
        self.assertIn("Stopped at sub-step 1", asyncio.run(agent.act(mcp, bad_sub, elements, "Chrome")))


if __name__ == "__main__":
    unittest.main()
