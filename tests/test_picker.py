"""When the pointing model is unsure, a local text model chooses; Fairy no longer stands still."""

import asyncio
import json
import math
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fairy.agent import Element
from fairy.core import Provider
from fairy.desktop_control import ordered
from fairy.desktop_errors import DesktopError
from fairy.freefall import drive, normal_close, picker, steps

MARKS = {1: Element(10, 10, "button", "Pencil"), 2: Element(50, 10, "button", "Eraser")}


class PickerTests(unittest.IsolatedAsyncioTestCase):
    def answer(self, text, chance=0.9):
        return {"message": {"content": text}, "logprobs": {"content": [{"token": text, "logprob": math.log(chance)}]}}

    def test_only_a_number_on_the_list_counts(self):
        self.assertEqual(picker.read(self.answer("2"), 2)[0], 2)
        self.assertAlmostEqual(picker.read(self.answer("2", 0.4), 2)[1], 0.4)
        for text in ("3", "0", "none"):
            self.assertIsNone(picker.read(self.answer(text), 2))

    def test_choosing_something_is_an_order_but_talk_in_the_room_is_not(self):
        self.assertTrue(ordered("เลือกดินสอ", spoken=True) and ordered("เลือกดินสอ"))
        for heard in ("เลือกตั้งปีนี้", "เลือกอะไรกินดี", "ไปกินข้าวกัน"):
            self.assertFalse(ordered(heard, spoken=True), heard)

    def test_ways_to_ask_for_closing_one_program(self):
        for goal in ("ปิด Notepad", "กดปุ่มกากบาทปิด Notepad ด้านขวาบน", "กดปุ่มกากบาทปิดหน้าต่าง Notepad"):
            self.assertEqual(normal_close.requested_app(goal), "notepad", goal)
        self.assertIsNone(normal_close.requested_app("กดปุ่มกากบาทปิด Notepad และเลือกไม่บันทึก"))

    def test_the_usual_english_name_of_a_thai_word(self):
        words = {"ลบ": ("minus",), "ยางลบ": ("eraser",), "คูณ": ("multiply",)}
        self.assertEqual(steps.translated("เปิด Paint แล้วเลือกยางลบหน่อย", MARKS, words), 2)
        self.assertEqual(steps.translated("กดคูณ", {4: Element(0, 0, "button", "Multiply by")}, words), 4)
        self.assertIsNone(steps.translated("กดลบ", MARKS, words))
        self.assertIsNone(steps.translated("ยางลบอยู่ไหน", MARKS, words))

    async def test_only_a_known_name_may_be_confirmed_by_windows_alone(self):
        """The model chose Brushes for "pencil", chose it again, and that was reported as done."""
        planner = self.planner((1, 0.9), done=["click button 'Pencil'"])  # Wrong, and repeated
        planner.agent.goal = "เลือกปากกา"
        self.assertTrue((await self.line(planner)).startswith("done "))
        self.assertEqual(planner.exact, "")
        planner = self.planner(None, done=["click button 'Eraser'"])
        planner.agent.goal = "เลือกยางลบ"
        self.assertTrue((await self.line(planner)).startswith("done "))
        self.assertEqual(planner.exact, "Eraser")

    def planner(self, pick, helped=None, done=()):
        """A run whose pointing model answers button 1 with little certainty."""
        agent = SimpleNamespace(
            goal="เลือกที่ลบ", offline=False, steps=[], log=[], notify=Mock(), report=lambda *a: "",
            drive_options={"picker": "gemma"}, provider=Mock(), language="th",
        )

        async def stream(messages, **kwargs):
            yield json.dumps({"action": "click", "element": 1})

        agent.provider.stream, agent.provider.profile = stream, None
        planner = drive.Planner(agent, Mock())
        planner.local_json, planner.vision, planner.done = True, False, list(done)
        planner.marks, planner.mark_elements = {n: (e.x, e.y) for n, e in MARKS.items()}, MARKS
        planner.observe = AsyncMock(return_value="")
        planner.app_name = lambda: "Paint"
        planner.helped = AsyncMock(return_value=helped)
        self.enterContext(patch.object(drive.local_vlm, "sureness", return_value=0.2))
        self.enterContext(patch.object(picker, "pick", AsyncMock(return_value=pick)))
        return planner

    async def line(self, planner):
        frame = SimpleNamespace(jpeg=b"", display=None, width=800, height=600, meta={})
        message = SimpleNamespace(content="")
        return "".join([part async for part in planner.stream([message], images=[frame], max_tokens=9)]).strip()

    async def test_the_local_choice_is_pressed_without_asking_the_cloud(self):
        planner = self.planner((2, 0.9))
        self.assertEqual(await self.line(planner), "click 50 10")
        planner.helped.assert_not_awaited()

    def test_a_request_that_one_press_completes(self):
        words = {"หยุดเพลง": ("pause",), "ยางลบ": ("eraser",)}
        back, pause = Element(20, 63, "button", "Back"), Element(9, 9, "button", "Pause")
        for goal, item in (("กดปุ่ม Back ใน YouTube", back), ("กดปุ่ม Back ใน browser", back), ("กด “Back”", back),
                           ("กดปุ่มหยุดเพลงใน Spotify", pause), ("กดหยุดเพลงบน Spotify", pause), ("เลือกยางลบ", MARKS[2]),
                           ("กดปุ่มเปิดใน Chrome", Element(5, 5, "button", "เปิดใน Chrome"))):
            self.assertTrue(steps.asks_only_for(goal, item, words), goal)
        for goal, item in (("กดปุ่ม Back ใน YouTube", pause), ("กดปุ่ม Back แล้วกด Pause", back), ("วาดต้นไม้", MARKS[1]),
                           ("กดปุ่มกลับ", back), ("พิมพ์ Back", back), ("Back", back)):
            self.assertFalse(steps.asks_only_for(goal, item, words), goal)

    def test_a_link_is_known_by_its_name_or_a_part_of_it(self):
        """The page had opened, and Fairy looked for the link again and said that she could not go on."""
        news = Element(9, 9, "hyperlink", "ข่าววันนี้")
        headline = Element(9, 9, "hyperlink", "ข่าววันนี้: ฝนตกหนักทั่วกรุงเทพ")
        for place in ("", " ใน Chrome", " ในโครม", " บนเว็บ", " in Chrome", " ในหน้านี้หน่อย", " บนหน้าจอ"):
            for item in (news, headline):
                self.assertTrue(steps.asks_only_for("กดลิงก์ ข่าววันนี้" + place, item, {}), (place, item.name))
        for goal, item in (("กดลิงก์ ข่าวกีฬา", headline), ("กดลิงก์แรก", Element(9, 9, "hyperlink", "หน้าแรก")),
                           ("กดลิงก์ ข่าววันนี้ แล้วกดถัดไป", news), ("กดปุ่ม Save", Element(9, 9, "button", "Save as"))):
            self.assertFalse(steps.asks_only_for(goal, item, {}), goal)
        self.assertTrue(steps.by_name("เปิดลิงก์ ข่าววันนี้"))
        self.assertFalse(steps.by_name("เปิดลิงก์ https://example.com/news"))  # Nothing on the page is to be pressed

    async def test_choosing_the_pencil_is_not_a_drawing(self):
        answer = SimpleNamespace(name="step_done", probability=None)
        planner = self.planner(None)
        planner.agent.goal, planner.agent.steps = "เปิด Paint วาดต้นไม้สักหนึ่งต้น", [({"do": "click"}, "Pencil")]
        planner.app_name = lambda: "mspaint"
        planner.ask_helper = AsyncMock(return_value='done "x"')  # The cloud model said it was finished
        with patch.object(drive.LocalDecider, "decide", AsyncMock(return_value=[answer])):
            await drive.Judge(planner).decide([], images=[SimpleNamespace(jpeg=b"")])
        self.assertEqual(answer.probability, 0.0)

    def test_which_requests_need_no_picture(self):
        for goal in ("เลือกยางลบ", "เปิด Paint แล้วเลือกยางลบ", "กดปุ่มย้อนกลับ", "กดหน้าแรก", "select the eraser"):
            self.assertTrue(steps.by_name(goal), goal)
        for goal in ("กดวิดีโอที่ 2", "กดปุ่มสีแดง", "เลือกดินสอแล้ววาดวงกลม", "กดคีย์ f", "กดเล่นเพลง", "กดรูปซ้าย", "สวัสดี"):
            self.assertFalse(steps.by_name(goal), goal)

    async def test_a_named_control_does_not_wait_for_the_pointing_model(self):
        planner = self.planner((2, 0.9))
        planner.agent.provider.stream = Mock(side_effect=AssertionError("asked"))
        self.assertEqual(await self.line(planner), "click 50 10")

    async def test_an_unsure_choice_waits_for_the_helper_and_is_pressed_when_there_is_none(self):
        self.assertEqual(await self.line(self.planner((2, 0.3), helped="click 7 7\n")), "click 7 7")
        self.assertEqual(await self.line(self.planner((2, 0.3))), "click 50 10")

    async def test_the_control_pressed_last_is_not_pressed_again(self):
        self.assertTrue((await self.line(self.planner((2, 0.9), done=["click button 'Eraser'"]))).startswith("done "))

    def test_a_job_does_not_wait_for_a_model_still_loading(self):
        """The job was over at 20:21:04 and the window stood still until 20:21:51, when the loading ended."""
        loaded = threading.Event()
        self.addCleanup(loaded.set)
        threading.Timer(4, loaded.set).start()
        engine = SimpleNamespace(ensure=lambda *a: loaded.wait(10), status=lambda: None)
        with patch.object(picker, "engine", return_value=engine), patch.object(picker, "SECONDS", 0.2):
            began = time.monotonic()
            self.assertIsNone(asyncio.run(picker.pick("gemma", "เลือกยางลบ", [], MARKS)))
        self.assertLess(time.monotonic() - began, 2)

    def notes(self, planner):
        return [call.args[0] for call in planner.agent.notify.call_args_list]

    async def test_it_says_that_a_model_is_loading(self):
        for running, asleep, note in (
            (False, False, "desktop_model_loading"), (True, True, "desktop_model_loading"), (True, False, "desktop_agent_thinking"),
        ):  # fmt: skip
            planner = self.planner((2, 0.9))
            planner.agent.goal = "กดรูปซ้าย"  # Needs the pointing model
            planner.provider.profile = SimpleNamespace(provider=Provider.FAIRY, model="Holo", local=True)
            planner.provider.local_engine = SimpleNamespace(running=lambda name, on=running: on, asleep=asleep)
            with patch.object(picker, "engine", return_value=SimpleNamespace(running=lambda name: True, asleep=False)):
                await self.line(planner)
            self.assertEqual(self.notes(planner)[0], note)

    async def test_it_says_that_it_is_still_thinking(self):
        planner = self.planner((2, 0.9))
        planner.agent.goal = "กดรูปซ้าย"

        async def slow(messages, **kwargs):
            await asyncio.sleep(0.1)
            yield json.dumps({"action": "click", "element": 1})

        planner.agent.provider.stream = slow
        with patch.object(drive, "SLOW_AFTER", 0.01):
            await self.line(planner)
        self.assertIn("desktop_agent_slow", self.notes(planner))

    async def test_with_nobody_to_choose_it_still_says_so(self):
        with self.assertRaises(DesktopError) as caught:
            await self.line(self.planner(None))
        self.assertEqual(caught.exception.reason, "desktop_unsure")


if __name__ == "__main__":
    unittest.main()
