import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from PySide6.QtWidgets import QApplication

from fairy import worker as worker_module
from fairy.core import Message
from fairy.desktop_control import (
    CONTROL_MARK,
    continues_control,
    looks_like_request,
    model_capabilities,
)
from fairy.desktop_control import command as desktop_command
from fairy.strings import Strings
from fairy.worker import INTENT_SYSTEM, ChatWorker

QApplication.instance() or QApplication([])


class WhatTheModelIsToldTests(unittest.TestCase):
    def test_the_model_is_told_about_every_real_tool_and_never_to_deny_them(self):
        text = model_capabilities(control=True, launch=True, marker=True)
        for needle in (
            "Screen control",
            "Web search",
            "Camera",
            "Reading the screen",
            "up to 40 steps",
        ):
            self.assertIn(needle, text)
        self.assertIn("never say you have no tools", text)
        self.assertIn("Windows-MCP", text)
        self.assertIn("«สถานะควบคุมหน้าจอ»", text)

    def test_the_marker_is_offered_only_when_control_may_start_from_the_chat(self):
        self.assertIn(CONTROL_MARK, model_capabilities(control=True, launch=True, marker=True))
        online = model_capabilities(control=True, launch=True, marker=False)
        self.assertNotIn(CONTROL_MARK, online)
        self.assertIn("«คุมจอ:", online)  # An online model: the user confirms by typing it
        off = model_capabilities(control=False, launch=False, marker=False)
        self.assertNotIn(CONTROL_MARK, off)
        self.assertIn("disabled in Fairy settings", off)
        self.assertIn("«ควบคุมหน้าจอ»", off)


class RoutingTests(unittest.TestCase):
    ACTS = (
        "ช่วยเปิดเพลงให้ฟังหน่อย",
        "อยากดูคลิปแมว",
        "ช่วยลดเสียงลงหน่อย",
        "ปิดหน้าต่างนี้ให้หน่อย",
        "ช่วยเข้า facebook ให้หน่อย",
        "ทำให้หน้าจอสว่างขึ้นหน่อย",
        "ช่วยบันทึกไฟล์นี้ให้หน่อย",
        "ข้ามโฆษณาให้หน่อย",
        "ค้นหาร้านอาหารใกล้ฉันบนแผนที่",
        "เปิด chrome แล้วเข้า gmail แล้วดูว่ามีเมลใหม่ไหม",
        "ช่วยสร้างเอกสารใหม่ในโปรแกรม word",
    )
    CHAT = (
        "สวัสดี สบายดีไหม",
        "ช่วยอธิบายเรื่อง api หน่อย",
        "วันนี้อากาศเป็นยังไง",
        "ทำไมคอมช้า",
        "สรุปบทความนี้ให้หน่อย",
    )

    def test_requests_in_many_wordings_reach_screen_control_or_the_models_judgement(self):
        for text in self.ACTS:
            with self.subTest(text):
                plan = desktop_command(text, apps={})
                self.assertIsNotNone(plan)
                self.assertNotEqual(plan.action, "unsupported")

    def test_ordinary_talk_is_not_taken_for_a_request(self):
        for text in self.CHAT:
            with self.subTest(text):
                self.assertIsNone(desktop_command(text, apps={}))

    def test_a_doubtful_one_is_only_a_maybe_for_the_model_never_a_direct_command(self):
        plan = desktop_command("ช่วยหาวิธีทำใจให้สงบหน่อย", apps={})
        self.assertIn(plan.action if plan else None, (None, "maybe"))

    def test_a_long_command_is_still_a_request_up_to_900_characters(self):
        long = "ช่วยเปิด google docs สร้างเอกสารใหม่ ตั้งชื่อว่ารายงาน แล้วพิมพ์หัวข้อ " + "ข้อมูล " * 80
        self.assertGreater(len(long), 300)
        self.assertTrue(looks_like_request(long))
        self.assertFalse(looks_like_request("ช่วยเปิดไฟล์ " + "ก" * 900))
        self.assertIsNotNone(desktop_command(long, apps={}))

    def test_short_follow_ups_continue_the_last_job(self):
        for text in ("ทำต่อเลย", "อีกที", "เอาอันที่สอง", "ลองใหม่", "ข้ามอันนี้", "try again", "go on"):
            with self.subTest(text):
                self.assertTrue(continues_control(text))
        for text in ("สวัสดี", "ช่วยอธิบายเรื่องนี้", "เล่าเรื่องตลกให้ฟัง", "อีกที" + " ยาว" * 40):
            with self.subTest(text):
                self.assertFalse(continues_control(text))


class FakeProvider:
    def __init__(self, *chunks):
        self.chunks = chunks
        self.kind = ""
        self.calls = []

    async def stream(self, messages, *, system=None):
        self.calls.append((messages, system))
        for chunk in self.chunks:
            yield chunk


def run(provider, marker=True, **options):
    shown, results = [], []
    worker = ChatWorker(
        provider,
        [Message("user", "ช่วยหน่อย")],
        control_marker=Strings("th") if marker else None,
        **options,
    )
    worker.delta.connect(shown.append)
    results.append(worker)
    asyncio.run(worker.operation)
    return worker, "".join(shown)


class MarkerTests(unittest.TestCase):
    def agent(self, text="เสร็จแล้ว"):
        return patch.object(
            worker_module, "run_agent", AsyncMock(return_value=("desktop_agent_done", text))
        )

    def test_a_request_the_model_hands_over_runs_the_controller_and_shows_the_real_result(self):
        provider = FakeProvider("[[CONTR", "OL: เปิด youtube ", "แล้วหาเพลงเศร้า]]")
        with self.agent("เปิดเพลงให้แล้วค่ะ") as agent:
            worker, shown = run(provider)
        agent.assert_awaited_once()
        self.assertEqual(agent.await_args.args[0], "เปิด youtube แล้วหาเพลงเศร้า")
        self.assertEqual(shown, "เปิดเพลงให้แล้วค่ะ")  # The marker itself is never shown
        self.assertEqual("".join(worker.parts), "เปิดเพลงให้แล้วค่ะ")

    def test_leading_spaces_and_one_chunk_work_too(self):
        with self.agent() as agent:
            run(FakeProvider("\n [[CONTROL: ปิดเสียง]]"))
        self.assertEqual(agent.await_args.args[0], "ปิดเสียง")

    def test_an_ordinary_answer_is_shown_in_full_and_at_once(self):
        provider = FakeProvider("[1] ", "คือคำตอบ", " ค่ะ")
        with self.agent() as agent:
            worker, shown = run(provider)
        agent.assert_not_awaited()
        self.assertEqual(shown, "[1] คือคำตอบ ค่ะ")
        provider = FakeProvider("สวัสดี", "ค่ะ")
        with self.agent() as agent:
            _, shown = run(provider)
        agent.assert_not_awaited()
        self.assertEqual(shown, "สวัสดีค่ะ")

    def test_an_answer_that_ends_inside_the_held_back_words_is_not_lost(self):
        with self.agent() as agent:
            _, shown = run(FakeProvider("[[CON"))
        agent.assert_not_awaited()
        self.assertEqual(shown, "[[CON")

    def test_a_broken_marker_is_shown_not_run(self):
        with self.agent() as agent:
            _, shown = run(FakeProvider("[[CONTROL: ไม่มีวงเล็บปิด"))
        agent.assert_not_awaited()
        self.assertIn("ไม่มีวงเล็บปิด", shown)

    def test_without_permission_a_marker_is_just_text(self):
        with self.agent() as agent:
            _, shown = run(FakeProvider("[[CONTROL: เปิดเพลง]]"), marker=False)
        agent.assert_not_awaited()
        self.assertEqual(shown, "[[CONTROL: เปิดเพลง]]")

    def test_a_stopped_or_risky_job_reports_why_instead_of_pretending(self):
        from fairy.desktop_control import DesktopError

        refuse = patch.object(
            worker_module,
            "run_agent",
            AsyncMock(side_effect=DesktopError("desktop_agent_risky", "x")),
        )
        with refuse:
            worker, shown = run(FakeProvider("[[CONTROL: ลบไฟล์ทั้งหมด]]"))
        self.assertIn("ขั้นนี้ให้คุณทำเอง", shown)
        self.assertEqual(worker.alert, "risky")


class IntentTests(unittest.TestCase):
    def test_a_long_message_is_cut_for_the_judgement_not_refused(self):
        provider = FakeProvider("CONTROL")
        long = "เปิดเอกสารใหม่ " + "รายละเอียด " * 200
        self.assertTrue(asyncio.run(ChatWorker.control_intent(provider, long)))
        sent = provider.calls[0][0][0].content
        self.assertLess(len(sent), 800)
        self.assertIn("เปิดเอกสารใหม่", sent)
        self.assertIn("…", sent)

    def test_the_prompt_teaches_context_and_long_requests(self):
        for needle in ("ทำต่อเลย", "เอาอันที่สอง", "A long message with several steps", "ข้ามโฆษณา"):
            self.assertIn(needle, INTENT_SYSTEM)


if __name__ == "__main__":
    unittest.main()
