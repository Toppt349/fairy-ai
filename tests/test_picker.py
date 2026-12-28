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


class AlmostEqual(float):
    def __eq__(self, other):
        return abs(self - other) < 1e-6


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
            goal="เลือกที่ลบ", offline=False, steps=[], log=[], notify=Mock(), report=lambda extra="": extra,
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

    def test_a_title_in_quotes_is_the_whole_order(self):
        """The video had opened, and Fairy waited 17 s for a helper and said that she could not tell whether it worked."""
        for said, name in (
            ("จะเป็นยังไง ถ้าคุณได้พลังของสัตว์ทุกตัวที่คุณเอาชนะ?", "จะเป็นยังไง ถ้าคุณได้พลังของสัตว์ทุกตัวที่คุณเอาชนะ? 38 นาที"),  # ทุก, ตัวที่
            ("ฟังเสียงตัวเองในภาษาไทย", "ฟังเสียงตัวเองในภาษาไทย 1 นาที"),  # The สี of เสียง
            ("เพลงรักแล้วรักเลย", "เพลงรักแล้วรักเลย 4 นาที"),
            ("ถ้ามนุษย์โบราณที่แข็งแกร่งที่สุด กลับมาตื่นในยุคนี้", "ถ้าคุณเป็นมนุษย์โบราณที่แข็งแกร่งที่สุด แล้วตื่นมาในยุคนี้ 20 นาที"),  # From memory
            ("ถ้าทุกคนต้องแอบทำให้คุณใจเย็น? | Miko", "ถ้าทุกคนต้องแอบทำให้คุณใจเย็น? 30 นาที"),
        ):
            for role in ("hyperlink", "button"):
                self.assertTrue(steps.asks_only_for(f"กด “{said}”", Element(9, 9, role, name), {}), said)
            self.assertTrue(steps.one_press(f"กด “{said}”"), said)
        other = Element(9, 9, "hyperlink", "ถ้าทุกคนต้องแอบทำให้คุณใจเย็น? 30 นาที")
        for goal in ("กด “ถ้ามนุษย์โบราณที่แข็งแกร่งที่สุด กลับมาตื่นในยุคนี้”", "กด “Page 1”", "กด “ถ้าทุกคนต้องแอบทำให้คุณใจเย็น?” แล้วกด “แชร์”"):
            self.assertFalse(steps.asks_only_for(goal, other, {}), goal)
        self.assertFalse(steps.asks_only_for("กด “Page 1”", Element(9, 9, "button", "Page 10"), {}))
        self.assertFalse(steps.one_press("กดทุกปุ่ม"))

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

    async def test_an_unsure_choice_waits_for_the_helper(self):
        self.assertEqual(await self.line(self.planner((2, 0.3), helped="click 7 7\n")), "click 7 7")
        with self.assertRaises(DesktopError):  # The pointing model means the same one: both do so when the button is not there
            await self.line(self.planner((1, 0.3)))

    async def test_a_word_of_the_request_in_the_name_is_enough(self):
        clip = {1: MARKS[1], 2: Element(50, 10, "hyperlink", "เกิดอะไรขึ้นกับ Honkai 30 นาที")}
        for sure, line in ((0.71, "click 50 10"), (0.6, "")):
            planner = self.planner((2, sure))
            planner.agent.goal, planner.mark_elements = "กดคลิปเกม honkai", clip
            if line:
                self.assertEqual(await self.line(planner), line)
            else:
                with self.assertRaises(DesktopError):
                    await self.line(planner)

    async def test_the_pointing_model_must_be_surer_when_the_small_one_found_nothing(self):
        """With no Start on the screen it pressed Settings and Downloads, 0.61 sure."""
        for goal, sure, pressed in (("กด “Start”", 0.61, False), ("กด “Start”", 0.95, True), ("กด “Pencil 2”", 0.61, True)):
            planner = self.planner(None)
            planner.agent.goal, planner.plan = goal, steps.split(goal)
            with patch.object(drive.local_vlm, "sureness", return_value=sure):
                if pressed:
                    self.assertTrue((await self.line(planner)).startswith("click 10 10"), goal)
                else:
                    with self.assertRaises(DesktopError) as caught:
                        await self.line(planner)
                    self.assertEqual(caught.exception.reason, "desktop_unsure")

    async def test_a_close_up_that_ends_on_another_button_is_not_pressed(self):
        for goal, end, pressed in (("กด “Start”", "click 50 10 left x1", False), ("กด “Eraser 2”", "click 50 10 left x1", True), ("กด “Start”", "click 90 90 left x1", True)):
            planner = self.planner(None)
            planner.agent.goal, planner.plan = goal, steps.split(goal)
            planner.refine_click = AsyncMock(return_value=end + "\n")
            planner.strange = Mock(side_effect=lambda line, *a: line.strip() == "click 50 10 left x1" and "Start" in goal)
            with patch.object(drive.local_vlm, "sureness", return_value=0.7):
                if pressed:
                    self.assertEqual(await self.line(planner), end)
                else:
                    with self.assertRaises(DesktopError):
                        await self.line(planner)
                    planner.helped.assert_awaited_once()

    async def test_a_way_that_led_nowhere_does_not_end_the_job(self):
        """Search was pressed for "Podcasts", named again, and that counted as done."""
        planner = self.planner((2, 0.95))
        planner.agent.goal, planner.plan = "กด “Podcasts”", steps.split("กด “Podcasts”")
        with patch.object(picker, "leads", AsyncMock(return_value=True)):
            self.assertEqual(await self.line(planner), "click 50 10")
            planner.advance("click")
            planner.done.append("click button 'Eraser'")
            with self.assertRaises(DesktopError):
                await self.line(planner)

    async def test_a_guess_that_nobody_agrees_with_is_told_and_not_pressed(self):
        """In the user's own log "Start" became Settings, 1440p full screen and a video a PowerPoint file."""
        for sure in (0.3, 0.6, 0.86):  # Up to here the small model was mostly wrong when the button was not there
            planner = self.planner((2, sure))
            with self.assertRaises(DesktopError) as caught:
                await self.line(planner)
            self.assertEqual(caught.exception.reason, "desktop_unsure")
            self.assertIn("Eraser", caught.exception.value)
            planner.helped.assert_awaited_once()
        planner = self.planner(None)
        planner.nearest = "Eraser"  # From an earlier look
        with self.assertRaises(DesktopError) as caught:
            await self.line(planner)
        self.assertNotIn("Eraser", caught.exception.value)

    async def test_a_menu_that_may_lead_there_is_pressed_without_much_certainty(self):
        """1440p stands in no list until the settings of the player are open."""
        marks = MARKS | {2: Element(50, 10, "button", "การตั้งค่า")}
        for goal in ("กด “1440p”", "กดความละเอียดวิดีโอ"):
            for sure, leads, line in ((0.65, True, "click 50 10"), (0.65, None, ""), (0.3, True, "")):
                planner = self.planner((2, sure))
                planner.agent.goal, planner.plan = goal, steps.split(goal)
                planner.mark_elements = marks
                with patch.object(picker, "leads", AsyncMock(return_value=leads)):
                    if line:
                        self.assertEqual((await self.line(planner), planner.leading), (line, True), goal)
                    else:
                        with self.assertRaises(DesktopError):
                            await self.line(planner)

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

    async def test_the_plan_and_the_way_there_come_from_the_small_model(self):
        async def says(text, chance=0.9, ends="stop"):
            with patch.object(picker, "_answer", AsyncMock(return_value=self.answer(text, chance) | {"finish_reason": ends})):
                return await picker.plan("gemma", "x"), await picker.leads("gemma", "ประวัติ", "Guide")

        self.assertEqual((await says("กด “ก”\nกด “ข”\n"))[0], ["กด “ก”", "กด “ข”"])
        self.assertEqual((await says("กด “ก”\nกด “ข”\n", ends="length"))[0], [])  # Cut off
        for text, chance, leads in (("2", 0.95, True), ("2", 0.6, None), ("1", 0.6, None), ("1", 0.95, False)):
            self.assertIs((await says(text, chance))[1], leads)
        with patch.object(picker, "_answer", AsyncMock(return_value=None)):  # Too late, or no model
            self.assertEqual((await picker.plan("gemma", "x"), await picker.leads("gemma", "x", "y")), ([], None))

    async def test_the_planner_can_only_write_the_users_own_words(self):
        """Left free it wrote "โปรไฟล์" for "Profile" and invented programs, and 3 plans of 24 could not be used."""
        with patch.object(picker, "_answer", AsyncMock(return_value=None)) as asked:
            await picker.plan("gemma", 'กด  "A"')
        rules = dict(line.split(" ::= ") for line in asked.call_args.kwargs["grammar"].splitlines())
        self.assertEqual(rules["s"], "s0 | s1 | s3 | s4 | s5")  # Begins anywhere but at a space
        self.assertEqual([rules[f"s{n}"] for n in (1, 2, 3, 5)], ['"ด" s2?', '" " s3?', '"\\"" s4?', '"\\""'])

    def test_what_is_a_wish(self):
        for goal in ("อยากดูที่เคยดูไป", "เอาคลิปที่เคยดูไปแล้วขึ้นมาให้หน่อย", "ไม่เอาเสียงแล้ว", "กลับไปหน้าหลัก", "เปลี่ยนสีตัวอักษร", "จะใส่รูปลงในเอกสาร", "ไม่อยากพิมพ์ ขอพูดเอา", "make the text bigger"):
            self.assertTrue(steps.wish(goal) and steps.single(goal), goal)
        for goal in ("กดปุ่ม OK", "เลือกยางลบ", "กด “ก”", "วิดีโอที่ 2", "เลื่อนลงอีกหน่อย", "พิมพ์คำว่า สวัสดี", "เปิดเครื่องคิดเลข", "ลากไฟล์นี้ไปไว้ในเอกสาร", "ค้นหาแมว", "ปิดทุกแท็บ", "open Notepad"):
            self.assertFalse(steps.wish(goal), goal)
        self.assertFalse(steps.single("ไปดูประวัติแล้วลบอันนั้น"))

    async def test_none_of_the_buttons_is_an_answer_too(self):
        for said, found in (("2", (2, 0.9)), ("0", None)):
            with patch.object(picker, "_answer", AsyncMock(return_value=self.answer(said))) as asked:
                found = found and (found[0], AlmostEqual(found[1]))
                self.assertEqual(await picker.pick("gemma", "ลบรอยดินสอ", ["click button 'Pencil'"], MARKS, "Paint"), found)
        messages = asked.call_args.args[1]
        self.assertEqual([m["role"] for m in messages], ["system", *("user", "assistant") * len(picker.PICKED), "user"])
        self.assertIn("Buttons:\n0 none of these\n1 Pencil\n2 Eraser\nSteps done: click button 'Pencil'\nRequest: ลบรอยดินสอ", messages[-1]["content"])

    def wisher(self, pick, leads=False, **options):
        """A run for a wish. The pointing model presses button 1, with certainty."""
        planner = self.planner(pick)
        planner.agent.goal = "อยากลบรอยดินสอ"
        planner.agent.drive_options.update(options)
        planner.unclear = options.get("unclear", False)
        self.enterContext(patch.object(drive.local_vlm, "sureness", return_value=0.9))
        self.leads = self.enterContext(patch.object(picker, "leads", AsyncMock(return_value=leads)))
        return planner

    async def test_a_wish_becomes_the_pressing_of_one_button(self):
        planner = self.wisher((2, 0.8))
        self.assertEqual(await self.line(planner), "click 50 10")
        self.assertEqual(([s.text for s in planner.plan], planner.goal), (["กด “Eraser”"], "กด “Eraser”"))
        self.assertTrue(planner.fulfils(MARKS[2]))
        self.assertFalse(planner.fulfils(MARKS[1]))

    async def test_a_menu_on_the_way_to_a_wish_is_pressed_and_then_it_looks_again(self):
        planner = self.wisher((1, 0.8), leads=True)
        self.assertEqual((await self.line(planner), planner.plan, planner.leading), ("click 10 10", [], True))
        planner.done.append("click button 'Pencil'")
        planner.advance("click")
        self.assertTrue(planner.wishes())
        planner.done.append("click button 'Eraser'")  # The thing itself: from here the picture tells
        self.assertFalse(planner.wishes())

    async def test_a_wish_of_two_things_does_not_end_with_the_first(self):
        planner = self.wisher((2, 0.8))
        planner.agent.goal = "เอายางลบมาแล้วลบตรงนั้น"
        self.assertEqual((await self.line(planner), planner.plan), ("click 50 10", []))

    async def test_an_unsure_wish_goes_to_the_pointing_model_unless_it_may_be_only_talk(self):
        self.assertEqual(await self.line(self.wisher((2, 0.6))), "click 10 10 left x1")  # Its own choice
        self.assertEqual(await self.line(self.wisher((2, 0.9), unclear=True)), "click 50 10")
        for pick in ((2, 0.8), None):
            with self.assertRaises(DesktopError) as caught:
                await self.line(self.wisher(pick, unclear=True))
            self.assertEqual(caught.exception.reason, "desktop_no_button")

    async def test_with_nobody_to_choose_it_still_says_so(self):
        with self.assertRaises(DesktopError) as caught:
            await self.line(self.planner(None))
        self.assertEqual(caught.exception.reason, "desktop_unsure")


if __name__ == "__main__":
    unittest.main()
