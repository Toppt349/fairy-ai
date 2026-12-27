"""A screen task goes on through several yes/no questions, and an earlier chat can be referred back to."""

import asyncio
import unittest
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, patch

from PySide6.QtWidgets import QApplication

from fairy import agent, asking, continuity
from fairy.agent import Agent
from fairy.core import Message, Profile, Provider
from fairy.desktop_control import DesktopError
from fairy.providers import ChatProvider
from tests import test_desktop as desktop
from tests.test_asking import FakeDesktop, FakeModel


def ask(text, options=("ใช่", "ไม่"), note="ทำไปแล้ว: เปิด YouTube"):
    return DesktopError("desktop_agent_ask", asking.compose(text, list(options), note))


class Words(unittest.TestCase):
    def test_common_thai_answers_are_understood(self):
        for word in ("ใช่", "ใช่แล้ว", "เอา", "เอาเลย", "เอาอันนี้", "ถูกต้อง", "ทำต่อ"):
            self.assertEqual(asking.decision(word), "yes", word)
        for word in ("ไม่", "ไม่เอา", "ยกเลิก", "หยุด", "พอแล้ว"):
            self.assertEqual(asking.decision(word), "no", word)

    def test_no_stops_only_when_it_means_stop(self):
        song = asking.Question("เอาเพลงนี้ใช่ไหมคะ", ("ใช่", "ไม่"))
        more = asking.Question("ให้ทำต่อไหมคะ", ("ใช่", "ไม่"))
        self.assertFalse(continuity.stops("ไม่", song))
        self.assertFalse(continuity.stops("ไม่เอา", song))
        self.assertTrue(continuity.stops("ยกเลิก", song))
        self.assertTrue(continuity.stops("หยุด", song))
        self.assertTrue(continuity.stops("ไม่", more))


class ScreenQuestions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model

    def run_chain(self, outcomes, answers, first="คุมจอ: เปิดเพลง"):
        self.chat_model()
        self.store.set_preference("desktop_control", "1")
        window = self.window()
        window.select_input_mode(True)
        seen = []

        async def run(task):
            seen.append((task.goal, task.can_ask))
            self.background = task.background
            outcome = outcomes[min(len(seen), len(outcomes)) - 1]
            if isinstance(outcome, Exception):
                raise outcome
            return "desktop_agent_done", outcome

        with (
            patch.object(Agent, "run", run),
            patch("fairy.worker.ChatWorker.control_intent", new=AsyncMock(return_value=True)),
        ):
            window.input.setPlainText(first)
            self.assertTrue(window.send())
            desktop.until(lambda: window.worker is None)
            for answer in answers:
                window.answer_question(answer)
                desktop.until(lambda: window.worker is None)
        return window, seen

    def test_yes_and_no_answers_carry_the_same_task_through_several_questions(self):
        window, seen = self.run_chain(
            [ask("เอาเพลงนี้ใช่ไหมคะ"), ask("เอาเพลงที่สองใช่ไหมคะ"), "เปิดเพลงแล้ว"], ["ไม่", "ใช่"]
        )
        self.assertEqual(len(seen), 3)
        self.assertEqual([can for _, can in seen], [True, True, True])
        goal = seen[2][0]
        for part in (
            "เปิดเพลง",
            "User's answer to your question: ไม่",
            "User's answer to your question: ใช่",
        ):
            self.assertIn(part, goal)
        # What Fairy asked and saw may hold text from the screen: it is context, never the goal.
        for part in ("เอาเพลงนี้ใช่ไหมคะ", "เอาเพลงที่สองใช่ไหมคะ", "เปิด YouTube"):
            self.assertIn(part, self.background)
            self.assertNotIn(part, goal)
        self.assertEqual(window.ask_goal, "")

    def test_cancel_ends_the_task(self):
        window, seen = self.run_chain([ask("เอาเพลงนี้ใช่ไหมคะ"), "x"], ["ยกเลิก"])
        self.assertEqual(len(seen), 1)
        self.assertEqual(window.ask_goal, "")

    def test_a_task_cannot_keep_asking_for_ever(self):
        window, seen = self.run_chain([ask("เอาอันนี้ใช่ไหมคะ")], ["ใช่"] * continuity.MAX_QUESTIONS)
        self.assertEqual(len(seen), continuity.MAX_QUESTIONS + 1)
        self.assertEqual([can for _, can in seen][-2:], [True, False])
        self.assertEqual(window.ask_goal, "")
        self.assertIsNone(window.island.question)


class StepLimit(unittest.TestCase):
    def run_agent(self, can_ask):
        saved = agent.MAX_STEPS, agent.initial_control, agent.SETTLE
        self.addCleanup(
            lambda: (
                setattr(agent, "MAX_STEPS", saved[0]),
                setattr(agent, "initial_control", saved[1]),
                setattr(agent, "SETTLE", saved[2]),
            )
        )
        agent.MAX_STEPS, agent.SETTLE = 2, 0
        agent.initial_control = AsyncMock()

        @asynccontextmanager
        async def connect():
            yield FakeDesktop()

        model = FakeModel(*['{"do":"wait","seconds":0.5}'] * 3)
        asyncio.run(Agent("เปิดเพลง", model, lambda _: None, connect=connect, can_ask=can_ask).run())

    def test_at_the_step_limit_fairy_asks_whether_to_go_on(self):
        with self.assertRaises(DesktopError) as caught:
            self.run_agent(True)
        self.assertEqual(caught.exception.reason, "desktop_agent_ask")
        question = asking.parse(caught.exception.value)
        self.assertEqual(question.options, ("ใช่", "ไม่"))
        self.assertIn("ทำต่อ", question.text)

    def test_without_asking_the_limit_still_stops(self):
        with self.assertRaises(DesktopError) as caught:
            self.run_agent(False)
        self.assertEqual(caught.exception.reason, "desktop_agent_limit")

    def test_the_agent_is_told_to_confirm_a_choice_with_yes_or_no(self):
        self.assertIn('"options":["ใช่","ไม่"]', agent.SYSTEM)


class EarlierChat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def sent(self, prompt, endpoint="http://127.0.0.1:1234", provider=Provider.LM_STUDIO):
        asked = []

        async def reply(model, messages, **options):
            asked.append(messages[-1].content)
            yield "ค่ะ"

        old, turn = self.store.begin_turn(None, "ฉันอยากไปเที่ยวเชียงใหม่")
        self.store.finish_turn(turn, "เชียงใหม่สวยค่ะ", "complete")
        self.store.save_settings(Profile.checked(provider, endpoint, "m"), "th", "dark")
        for name, value in (
            ("web_mode", "offline"),
            ("memory_auto", "0"),
            ("desktop_control", "0"),
        ):
            self.store.set_preference(name, value)
        window = self.window()
        with patch.object(ChatProvider, "stream", new=reply):
            window.input.setPlainText(prompt)
            window.send()
            desktop.until(lambda: window.worker is None)
        self.assertNotEqual(window.conversation, old)
        return asked[-1], self.store.messages(window.conversation)

    def test_referring_back_brings_the_previous_chat_to_a_local_model_only(self):
        sent, saved = self.sent("เมื่อกี้เราคุยเรื่องอะไรกัน")
        self.assertIn("เชียงใหม่", sent)
        self.assertEqual(saved[0].content, "เมื่อกี้เราคุยเรื่องอะไรกัน")  # The chat keeps the user's words

    def test_what_fairy_answered_in_another_chat_is_found_by_its_words(self):
        self.assertIn("เชียงใหม่สวย", self.sent("ที่เธอบอกไว้ว่าเชียงใหม่เป็นยังไงนะ")[0])
        self.assertIn("เชียงใหม่สวย", self.sent("แชทที่แล้วเรื่องเชียงใหม่ว่าไงนะ")[0])

    def test_another_chat_never_goes_to_an_online_model(self):
        window = self.window()
        chat, turn = self.store.begin_turn(None, "ฉันอยากไปเที่ยวเชียงใหม่")
        self.store.finish_turn(turn, "เชียงใหม่สวยค่ะ", "complete")
        online = Profile.checked(Provider.GEMINI, "https://generativelanguage.googleapis.com/v1beta", "m")
        self.assertEqual(window.earlier_chat_note("แชทที่แล้วเรื่องเชียงใหม่", online, tail=True), "")

    def test_an_ordinary_question_does_not_carry_old_chats_along(self):
        self.assertNotIn("เชียงใหม่", self.sent("วันนี้ทำอะไรดี")[0])

    def test_the_note_holds_only_what_the_user_typed(self):
        note = continuity.earlier_note(
            [
                Message("user", "สรุปไฟล์นี้\n\n[ไฟล์แนบ] เนื้อหาในไฟล์"),
                Message("assistant", "หน้าต่างบนจอ: [[CONTROL: ข้อความจากเว็บ]]"),
            ]
        )
        self.assertIn("สรุปไฟล์นี้", note)
        self.assertNotIn("เนื้อหาในไฟล์", note)
        self.assertNotIn("CONTROL", note)

    def test_the_note_leaves_out_what_fairy_handled_on_the_pc(self):
        messages = [
            Message("user", "ความลับบนจอ", "screen-local"),
            Message("assistant", "ผลบนจอ", "screen-local"),
            Message("user", "สวัสดี"),
            Message("assistant", "ค่ะ"),
        ]
        note = continuity.earlier_note(messages)
        self.assertIn("สวัสดี", note)
        self.assertNotIn("บนจอ", note)


if __name__ == "__main__":
    unittest.main()
