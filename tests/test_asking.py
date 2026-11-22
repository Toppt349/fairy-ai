import asyncio
import unittest
from contextlib import asynccontextmanager

from PySide6.QtWidgets import QApplication

from fairy import agent, asking
from fairy.agent import Agent
from fairy.desktop_control import DesktopError
from fairy.persona import Persona
from tests.test_agent import FakeDesktop, FakeModel

QApplication.instance() or QApplication([])


class ParseTests(unittest.TestCase):
    def test_a_question_with_options_and_a_note(self):
        text = "ASK: คุณหมายถึงไฟล์ไหน?\n- รายงาน2025.docx\n- รายงานฉบับร่าง.docx\n\nทำไปแล้ว: เปิดโฟลเดอร์เอกสาร"
        question = asking.parse(text)
        self.assertEqual(question.text, "คุณหมายถึงไฟล์ไหน?")
        self.assertEqual(question.options, ("รายงาน2025.docx", "รายงานฉบับร่าง.docx"))
        self.assertEqual(question.note, "ทำไปแล้ว: เปิดโฟลเดอร์เอกสาร")

    def test_other_ways_models_write_it(self):
        for text, options in (
            ("ask: Which one?\n1. Chrome\n2) Edge", ("Chrome", "Edge")),
            ("ASK：เปิดอันไหน\n• โครม\n• เอดจ์\n• ไฟร์ฟอกซ์", ("โครม", "เอดจ์", "ไฟร์ฟอกซ์")),
            ("  ASK: ชื่ออะไร\n- \"A\"\n- 'B'", ("A", "B")),
            ("ASK: ชื่อ\nอะไรดี\n- A\n- B", ("A", "B")),  # The question may run to two lines
        ):
            with self.subTest(text):
                self.assertEqual(asking.parse(text).options, options)
        self.assertEqual(asking.parse("ASK: ชื่ออะไร").options, ())  # Type the answer yourself

    def test_replies_that_are_not_questions_stay_text(self):
        for text in (
            "",
            "สวัสดีค่ะ",
            "I will ASK: later",
            "ASK:",
            "ASK: อะไร\n- เดียว",  # One option is no choice
            "ASK: x\n- a\n- b\n- c\n- d\n- e\n- f",  # Too many
            "ASK: " + "ก" * 300,
            "ASK: ok\n- a\n- " + "ข" * 80,
        ):
            with self.subTest(text[:30]):
                self.assertIsNone(asking.parse(text))

    def test_text_form_compose_and_the_no_second_question_rule(self):
        question = asking.parse("ASK: Q?\n- a\n- b\n\nnote")
        self.assertEqual(asking.as_text(question), "Q?\n- a\n- b\n\nnote")
        self.assertEqual(asking.parse(asking.compose("Q?", ["a", "b"], "note")), question)
        self.assertTrue(asking.answered("ASK: Q?\n- a\n- b"))
        self.assertFalse(asking.answered("ได้ค่ะ"))
        self.assertFalse(asking.answered(None))

    def test_the_model_is_taught_when_to_ask_and_when_not_to(self):
        text = Persona().instructions()
        self.assertIn("ASK:", text)
        self.assertIn("ไม่รู้จริง", text)
        self.assertIn("ห้ามถามเรื่องคุยเล่น", text)


class AgentAskTests(unittest.TestCase):
    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control)
        agent.SETTLE = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(
            lambda: (
                setattr(agent, "SETTLE", self.saved[0]),
                setattr(agent, "initial_control", self.saved[1]),
            )
        )

    def run_agent(self, *replies, can_ask=True):
        desktop, model = FakeDesktop(), FakeModel(*replies)

        @asynccontextmanager
        async def connect():
            yield desktop

        return asyncio.run(
            Agent("เปิดไฟล์รายงาน", model, lambda _: None, connect=connect, can_ask=can_ask).run()
        )

    def test_the_screen_agent_can_ask_with_options(self):
        reply = '{"do":"ask","question":"ไฟล์ไหน?","options":["a.docx","b.docx"]}'
        with self.assertRaises(DesktopError) as err:
            self.run_agent(reply)
        self.assertEqual(err.exception.reason, "desktop_agent_ask")
        question = asking.parse(err.exception.value)
        self.assertEqual((question.text, question.options), ("ไฟล์ไหน?", ("a.docx", "b.docx")))

    def test_right_after_an_answer_a_second_question_is_only_a_stop_message(self):
        with self.assertRaises(DesktopError) as err:
            self.run_agent('{"do":"ask","question":"ไฟล์ไหน?","options":["a","b"]}', can_ask=False)
        self.assertEqual(err.exception.reason, "desktop_agent_stuck")
        self.assertIn("ไฟล์ไหน?", err.exception.value)

    def test_an_ask_with_no_question_is_a_plain_stop(self):
        with self.assertRaises(DesktopError) as err:
            self.run_agent('{"do":"ask"}')
        self.assertEqual(err.exception.reason, "desktop_agent_stuck")

    def test_the_agent_is_told_about_ask_and_when_to_use_it(self):
        self.assertIn('"do":"ask"', agent.SYSTEM)
        self.assertIn("ask", agent.ACTIONS)
        self.assertIn("question", agent.ACT_SCHEMA["properties"])


if __name__ == "__main__":
    unittest.main()
