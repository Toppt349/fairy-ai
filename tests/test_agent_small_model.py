"""Unit tests for small-model screen-control upgrades in fairy.agent."""

import asyncio
import unittest
from contextlib import asynccontextmanager

from fairy import agent
from fairy.agent import (
    SYSTEM,
    SYSTEM_TEXT_ONLY,
    Agent,
    closest_elements,
    describe,
    goal_tokens,
    parse_action,
    screen_state,
)
from fairy.desktop_control import DesktopError

SNAPSHOT = """Visible Displays: 0:DISPLAY1 (0,0,1920,1080) primary

Focused Window:
Name                          Depth  Status     Width  Height  Handle
---------------------------  ------  -------  -------  ------  ------
Editor - Notes                    5  Normal      1200     800  120003

Opened Windows:
Name                          Depth  Status     Width  Height  Handle
---------------------------  ------  -------  -------  ------  ------
Editor - Notes                    5  Normal      1200     800  120003

UI Tree:
    desktop
    ├── window "Editor - Notes"
    │   ├── (200,80) combo box "Search"  [action: select]
    │   ├── (350,80) button "Search button"  [action: click]
    │   ├── (500,80) button "Delete history"  [action: click]
    │   ├── (600,80) edit "Password"  [action: type]
    │   ├── (700,80) button "Save"  [action: click]
    │   ├── (800,80) button "Save As"  [action: click]
    │   ├── (900,80) button "บันทึก"  [action: click]
"""


def content(text):
    return {"content": [{"type": "text", "text": text}], "isError": False}


class FakeDesktop:
    def __init__(self, snapshot=SNAPSHOT):
        self.snapshot = snapshot
        self.calls = []

    async def status(self, **kwargs):
        pass

    async def call(self, tool, **args):
        self.calls.append((tool, args))
        if tool == "Snapshot":
            return content(self.snapshot)
        return content("OK")

    def actions(self):
        return [call for call in self.calls if call[0] != "Snapshot"]


class FakeModel:
    def __init__(self, *replies, sees_images=True):
        self.replies = list(replies)
        self.seen = []
        self._sees = sees_images

    def sees(self) -> bool:
        return self._sees

    async def stream(self, messages, *, system=None):
        self.seen.append(([m.content for m in messages], system))
        yield self.replies.pop(0)


def run_goal(goal, model, desktop=None):
    desktop = desktop or FakeDesktop()

    @asynccontextmanager
    async def connect():
        yield desktop

    return desktop, asyncio.run(Agent(goal, model, lambda _: None, connect=connect).run())


class SmallModelAgentTests(unittest.TestCase):
    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control, agent.MAX_STEPS)
        agent.SETTLE = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(self.restore)

    def restore(self):
        agent.SETTLE, agent.initial_control, agent.MAX_STEPS = self.saved

    # --- 1. Smarter parse_action() and single-name click/type ---

    def test_parse_action_strips_thought_and_think_blocks_with_braces(self):
        reply_thought = (
            '<thought>Maybe I should try {"do":"stuck","say":"wrong"} first, '
            'no wait {"do":"click","id":99}</thought>\n{"do":"click","id":5}'
        )
        self.assertEqual(parse_action(reply_thought), {"do": "click", "id": 5})

        reply_think = (
            '<THINK>\nPlan: {step 1}\n{"do":"wait"}\n</THINK>\n'
            '```json\n{"do":"type","id":1,"text":"hi","enter":true}\n```'
        )
        self.assertEqual(
            parse_action(reply_think),
            {"do": "type", "id": 1, "text": "hi", "enter": True},
        )

    def test_parse_action_accepts_action_and_tool_aliases(self):
        self.assertEqual(
            parse_action('{"action":"click","id":5}'),
            {"do": "click", "id": 5},
        )
        self.assertEqual(
            parse_action('{"tool":"open_app","name":"Notepad"}'),
            {"do": "open_app", "name": "Notepad"},
        )
        self.assertEqual(
            parse_action('{"action":"click_and_type","id":1,"text":"ok"}'),
            {"do": "type", "id": 1, "text": "ok"},
        )
        self.assertIsNone(parse_action('{"do": 3, "action": "click"}'))
        self.assertIsNone(parse_action('{"action": 123}'))

    def test_parse_action_coerces_numeric_string_ids(self):
        self.assertEqual(parse_action('{"do":"click","id":"5"}'), {"do": "click", "id": 5})
        self.assertEqual(parse_action('{"do":"click","id":" 12 "}'), {"do": "click", "id": 12})
        self.assertEqual(
            parse_action('{"do":"click","ids":["3","4", 5]}'),
            {"do": "click", "ids": [3, 4, 5]},
        )
        # Non-numeric strings and booleans are not coerced to ints.
        self.assertEqual(parse_action('{"do":"click","id":"abc"}'), {"do": "click", "id": "abc"})
        self.assertEqual(parse_action('{"do":"click","id":true}'), {"do": "click", "id": True})

    def test_click_and_type_with_single_name_resolve_safely(self):
        model = FakeModel(
            '{"do":"click","name":"Save"}',
            '{"do":"done","say":"saved"}',
        )
        desktop, (key, text) = run_goal("click Save", model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [("Click", {"loc": [700, 80], "clicks": 1})])
        self.assertIn("คลิก “Save”", text)

        # Risky control named directly is still blocked.
        with self.assertRaises(DesktopError) as err:
            run_goal("click delete", FakeModel('{"do":"click","name":"Delete history"}'))
        self.assertEqual(err.exception.reason, "desktop_agent_risky")

        # Secret field typed by name is still blocked.
        with self.assertRaises(DesktopError) as err:
            run_goal(
                "type password",
                FakeModel('{"do":"type","name":"Password","text":"secret"}'),
            )
        self.assertEqual(err.exception.reason, "desktop_agent_risky")

    # --- 2. Goal-aware element ranking & highlighting ---

    def test_goal_tokens_extracts_thai_and_english_keywords(self):
        self.assertEqual(goal_tokens("Click Save button"), ("save",))
        self.assertEqual(goal_tokens("ช่วยคลิกปุ่มบันทึกหน่อยค่ะ"), ("save", "บันทึก"))
        self.assertEqual(goal_tokens("เปิดหน้าการตั้งค่า"), ("settings", "การตั้งค่า"))
        self.assertNotIn("close", goal_tokens("เปิดโปรแกรม"))
        self.assertIn("close", goal_tokens("ปิดโปรแกรม"))
        self.assertEqual(goal_tokens("พิมพ์คำว่า กาแฟ ในช่องค้นหา"), ("search", "find", "กาแฟ", "ค้นหา"))
        self.assertEqual(goal_tokens("do it"), ())

    def test_describe_marks_goal_matching_elements_with_star(self):
        front, others, elements = screen_state(SNAPSHOT, goal="ช่วยคลิกปุ่มบันทึก")
        text = describe(front, others, elements, goal="ช่วยคลิกปุ่มบันทึก")
        self.assertIn('button "บันทึก" @900,80 ★', text)
        self.assertIn('button "Save" @700,80 ★', text)

        text_en = describe(front, others, elements, goal="Click Save")
        self.assertIn('button "Save" @700,80 ★', text_en)
        self.assertIn('button "Save As" @800,80 ★', text_en)
        self.assertNotIn('button "Search button" @350,80 ★', text_en)

    def test_screen_state_prioritizes_goal_matches_beyond_max_elements(self):
        lines = [
            "Visible Displays: 0:DISPLAY1 (0,0,1920,1080) primary",
            "",
            "Focused Window:",
            "Name                          Depth  Status     Width  Height  Handle",
            "---------------------------  ------  -------  -------  ------  ------",
            "Many Controls                     5  Normal      1200     800  120003",
            "",
            "Opened Windows:",
            "Name                          Depth  Status     Width  Height  Handle",
            "---------------------------  ------  -------  -------  ------  ------",
            "Many Controls                     5  Normal      1200     800  120003",
            "",
            "UI Tree:",
            "    desktop",
            '    ├── window "Many Controls"',
        ]
        for i in range(1, 61):
            lines.append(f'    │   ├── ({100 + i},{100 + i}) button "Item {i}"  [action: click]')
        lines.append('    │   └── (900,900) button "Export Report"  [action: click]')
        big_snapshot = "\n".join(lines) + "\n"

        # Without goal, trimmed at 50 elements so Export Report (item 61) is dropped.
        _, _, default_elements = screen_state(big_snapshot)
        self.assertEqual(len(default_elements), agent.MAX_ELEMENTS)
        self.assertNotIn("Export Report", [e.name for e in default_elements])

        # With goal mentioning Export, Export Report is kept within MAX_ELEMENTS and starred.
        front, others, ranked = screen_state(big_snapshot, goal="click Export Report")
        self.assertEqual(len(ranked), agent.MAX_ELEMENTS)
        self.assertIn("Export Report", [e.name for e in ranked])
        shown = describe(front, others, ranked, goal="click Export Report")
        self.assertIn('button "Export Report" @900,900 ★', shown)

    # --- 3. Compact text-only system prompt ---

    def test_text_only_provider_gets_compact_prompt_without_vision_rules(self):
        text_only = FakeModel(
            '{"do":"click","id":"5"}', '{"do":"done","say":"ok"}', sees_images=False
        )
        run_goal("click Save", text_only)
        system_sent = text_only.seen[0][1]
        self.assertTrue(system_sent.startswith(SYSTEM_TEXT_ONLY + "\n\nGoal: click Save"))
        self.assertLess(len(SYSTEM_TEXT_ONLY), len(SYSTEM))
        self.assertIn("ONE JSON", SYSTEM_TEXT_ONLY)
        self.assertNotIn("batch", SYSTEM_TEXT_ONLY)
        for vision_token in ('"do":"look"', '"cell"', '"do":"zoom"', '"image":true', "screenshot"):
            self.assertNotIn(vision_token, SYSTEM_TEXT_ONLY)
        # 3 concise few-shot examples covering open_app, click by id, type+enter, done.
        self.assertIn('"do":"open_app"', SYSTEM_TEXT_ONLY)
        self.assertIn('"do":"click","id":4', SYSTEM_TEXT_ONLY)
        self.assertIn('"do":"type","id":1,"text":"coffee","enter":true', SYSTEM_TEXT_ONLY)
        self.assertIn('"do":"done"', SYSTEM_TEXT_ONLY)

        vision_model = FakeModel(
            '{"do":"click","id":5}', '{"do":"done","say":"ok"}', sees_images=True
        )
        run_goal("click Save", vision_model)
        self.assertTrue(vision_model.seen[0][1].startswith(SYSTEM + "\n\nGoal: click Save"))

    # --- 4. Smart recovery hints ---

    def test_closest_elements_excludes_risky_and_secret_controls(self):
        _, _, elements = screen_state(SNAPSHOT)
        hint = closest_elements(elements, "Sav", kind="click")
        self.assertIn('id 5 "Save"', hint)
        self.assertIn('id 6 "Save As"', hint)
        self.assertNotIn("Delete history", hint)
        self.assertNotIn("Password", hint)

    def test_missing_name_and_unknown_id_return_closest_elements_for_self_correction(self):
        model = FakeModel(
            '{"do":"click","name":"Sav"}',
            '{"do":"click","id":99}',
            '{"do":"click","id":5}',
            '{"do":"done","say":"saved"}',
        )
        desktop, (key, _) = run_goal("click Save", model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [("Click", {"loc": [700, 80], "clicks": 1})])

        # Turn 2 saw closest elements for missing name "Sav".
        turn2_messages = "\n".join(model.seen[1][0])
        self.assertIn("Closest elements:", turn2_messages)
        self.assertIn('id 5 "Save"', turn2_messages)
        self.assertIn('id 6 "Save As"', turn2_messages)

        # Turn 3 saw closest elements for unknown id 99 (guided by goal "click Save").
        turn3_messages = "\n".join(model.seen[2][0])
        self.assertIn("No such id", turn3_messages)
        self.assertIn("Closest elements:", turn3_messages)
        self.assertIn('id 5 "Save"', turn3_messages)

    def test_type_unknown_id_prefers_editable_controls_in_closest_hint(self):
        model = FakeModel(
            '{"do":"type","id":99,"text":"coffee"}',
            '{"do":"type","id":1,"text":"coffee"}',
            '{"do":"done","say":"typed"}',
        )
        desktop, (key, _) = run_goal("type coffee", model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [("Type", {"text": "coffee", "loc": [200, 80]})])
        result_line = model.seen[1][0][-2]
        self.assertIn("Closest elements:", result_line)
        self.assertIn('id 1 "Search"', result_line)
        self.assertNotIn("Password", result_line)


if __name__ == "__main__":
    unittest.main()
