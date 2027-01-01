"""Work that goes on by itself: which orders mean it, a quiz page after page, and one button again and again."""

import asyncio
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fairy.desktop_control import command, ordered
from fairy.desktop_errors import ControlError, DesktopError
from fairy.freefall import drive, ending, quiz, resume, steps
from fairy.freefall.steps import going_on
from fairy.strings import STRINGS
from fairy.uia import Internal


class Orders(unittest.TestCase):
    def test_games_quizzes_and_repeated_presses_are_told_apart(self):
        for text, wanted in {
            "เล่นหมากรุกให้หน่อย": ("game", "chess", ""),
            "เล่นหมากฮอตไปเรื่อยๆ": ("game", "draughts", "on"),
            "เล่น XO จนชนะ": ("game", "xo", "won"),
            "เล่นหมากรุกอีกรอบ": ("game", "chess", "new"),
            "เล่นเชสให้จบ": ("game", "chess", ""),
            "keep playing tic tac toe": ("game", "xo", "on"),
            "เปิด Chrome แล้วเล่นหมากรุกไทย": ("game", "thai chess", ""),
            "ทำแบบทดสอบนี้ให้จบ": ("quiz", False),
            "กดคำตอบที่ถูกแล้วกดถัดไปไปเรื่อยๆ": ("quiz", False),
            "ทำแบบทดสอบนี้แล้วกดส่งเลย": ("quiz", True),
            "กดถัดไปเรื่อยๆ": ("press", "ถัดไป"),
            "กดปุ่ม Next เรื่อยๆ": ("press", "Next"),
        }.items():
            with self.subTest(text):
                self.assertEqual(going_on(text), wanted)
                self.assertTrue(ordered(text))
                self.assertTrue(ordered(text, spoken=True))
        self.assertEqual(going_on("เล่นเกมนี้ไปเรื่อยๆ"), ("rounds", "เล่นเกมนี้"))

    def test_another_round_of_the_game_in_front_is_told_from_a_press(self):
        for text, wanted in {
            "กดเริ่มใหม่แล้วก็เล่นอีกรอบ": "new", "เล่น อีก รอบ": "new", "เล่นเกมใหม่": "new", "play again": "new", "เริ่มเล่นเลย": "", "เล่นเกมต่อไป": "",
            "เล่นต่อ": "", "เล่นต่อจากที่ค้างไว้": "", "เดินต่อให้หน่อย": "",
            "เล่นเกมต่อโดยคลิกในช่องว่างบนกระดาน": "", "คลิกวางวงกลมบนกระดานเพื่อเริ่มเล่นต่อเลย": "", "เล่นเกมต่อจากการวางสัญลักษณ์ล่าสุดบนกระดาน": "",
            "กดเริ่มเกมใหม่": None, "กดปุ่มเล่นใหม่": None, "กด “เล่นอีกครั้ง”": None, "เล่นเพลงต่อ": None, "หยุดเล่นเกม": None, "อย่าเล่นเกมต่อ": None,
            "เปิด Chrome แล้วเล่นเกมต่อ": None, "ค้นหาเกมเล่นใหม่": None, "เกมนี้เล่นต่อยังไง": None, "เมื่อวานเล่นเกมต่อ": None,
        }.items():  # fmt: skip
            with self.subTest(text):
                self.assertEqual(steps.more_play(text), wanted)
        self.assertEqual(going_on("เล่นเกม tic tac toe ในหน้าจอนี้ให้จบ กดเริ่มแล้ว"), ("game", "xo", ""))

    def test_play_on_is_the_game_that_was_left_and_else_the_music(self):
        with patch.object(resume, "last_kind", return_value="chess"):
            self.assertEqual(command("เล่นต่อเลย", []).action, "agent")
            self.assertEqual(command("เล่นเพลงต่อ", []).action, "media")
        with patch.object(resume, "last_kind", return_value=None):
            self.assertEqual(command("เล่นต่อ", []).action, "media")

    def test_work_with_an_end_is_told_from_work_that_only_the_user_ends(self):
        for text, once in {
            "เล่นเกมนี้ให้จบไปเลย": "เล่นเกมนี้", "เล่น เกม นี้ จน จบ": "เล่นเกมนี้", "กดอันนี้ให้จบไปเลย": "กดอันนี้", "กดไปเรื่อยๆจนจบ": "กด",
            "กดถัดไปจนจบ": "กดถัดไป", "ผ่านด่านนี้ให้หน่อย": "ผ่านด่านนี้", "เล่นเกมนี้ให้หน่อย": "เล่นเกมนี้", "play this game until it is over": "play this game",
            "finish this game for me": "finish this game",
        }.items():  # fmt: skip
            with self.subTest(text):
                self.assertEqual(going_on(text), ("finish", once))
                self.assertTrue(ordered(text, spoken=True))
        for text in ("ตอบคำถามให้หมดเลย", "กดตอบคำถามให้จบ", "ทำแบบฝึกหัดหน้านี้ให้ครบ", "answer all the questions"):
            with self.subTest(text):
                self.assertEqual(going_on(text), ("quiz", False))

    def test_talk_and_single_presses_are_no_work_that_goes_on(self):
        for text in (
            "เมื่อวานเล่นเกมจนจบเลย", "ขอเล่นเกมนี้ให้จบก่อน", "เกมนี้เล่นจนจบแล้วสนุกมาก", "เล่นเกมนี้ได้กี่คน", "กดบันทึกให้เสร็จ",
            "ซื้อของในตะกร้าให้หมด", "ลบไฟล์พวกนี้ให้หมด", "ส่งงานให้เสร็จ", "เล่นเพลงนี้ให้จบ",
        ):  # fmt: skip
            with self.subTest(text):
                self.assertIsNone(going_on(text))

    def test_other_requests_stay_what_they_were(self):
        for text in (
            "เล่นเพลงไปเรื่อยๆ", "เล่นเพลง chess ใน Spotify", "กดคำตอบ B", "พิมพ์ว่า ทำไปเรื่อยๆ", 'พิมพ์ "เล่นหมากรุก"', "ค้นหาวิธีเล่นหมากรุก",
            "เปิดเกมหมากรุก", "รอจนกว่าจะโหลดเสร็จแล้วกดบันทึก", "กดบันทึก", "เปิด Spotify",
        ):  # fmt: skip
            with self.subTest(text):
                self.assertIsNone(going_on(text))
        self.assertFalse(ordered("หมากรุกเล่นยังไง"))


class Quiz:
    """A page with questions, one after the other. It stands in for the session, its reader and the table."""

    def __init__(self, pages, final="", ticks=True):
        self.pages, self.final, self.ticks = pages, final, ticks
        self.at, self.chosen, self.answers, self.sent = 0, None, [], False
        self.reader, self.session, self.target, self.corner = self, self, 1, (0, 0)

    def check(self):
        pass

    async def call(self, tool, **_):
        assert tool == "Scroll"

    def rows(self):
        rows = [("hyperlink", "เข้าสู่ระบบ", (0, 0, 80, 20), False), ("button", "แชร์", (90, 0, 150, 20), False)]
        if self.sent or self.at >= len(self.pages):
            return [*rows, ("text", "จบแล้ว", (0, 50, 100, 70), False)]
        question, choices = self.pages[self.at]
        rows.append(("text", question, (0, 50, 300, 70), False))
        for number, choice in enumerate(choices):
            top = 100 + 40 * number
            if self.ticks:
                rows.append(("radio button", "", (0, top, 14, top + 14), self.chosen == number))
                rows.append(("text", choice, (20, top, 120, top + 16), False))
            else:
                rows.append(("button", choice, (0, top, 300, top + 30), False))
        last = self.at == len(self.pages) - 1 and self.final
        if self.ticks or self.chosen is not None:
            rows.append(("button", last or "ถัดไป →", (0, 400, 100, 430), False))
        return rows

    async def page(self):
        return self.rows()

    async def click(self, spot):
        role, name, *_ = next(r for r in self.rows() if r[0] != "text" and r[2][0] <= spot[0] <= r[2][2] and r[2][1] <= spot[1] <= r[2][3])
        if name.startswith("ถัดไป") or name and name == self.final:
            self.sent = bool(self.final) and name == self.final
            self.answers.append(self.chosen)
            self.at, self.chosen = self.at + (not self.sent), None
        else:
            self.chosen = (spot[1] - 100) // 40


PAGES = [("12 x 12 = ?", ["124", "142", "144"]), ("เมืองหลวงของไทย", ["เชียงใหม่", "กรุงเทพ"]), ("10 / 4 = ?", ["2.5", "25", "4"])]


def answer(page, send=False, reply=(2, 0.99)):
    clock = [0.0]

    async def quick(seconds, _sleep=asyncio.sleep):
        clock[0] += seconds
        await _sleep(0)

    async def silent(messages, system):
        yield ""

    log, provider = [], SimpleNamespace(profile=None, stream=silent)
    agent = SimpleNamespace(log=log, progress=None, notify=lambda key: None, report=lambda extra="": "\n".join([*log, extra]), provider=provider, point=lambda *_: None)

    async def judge(name, system, text, count, *_, **__):
        if system == ending.PROMPT:
            return (1 if "จบแล้ว" in text else 2), 0.95
        return reply

    asked = AsyncMock(side_effect=judge)
    with (
        patch.object(quiz.picker, "ask", asked), patch.object(quiz.picker, "installed", return_value="model"),
        patch.object(quiz.asyncio, "sleep", quick), patch.object(quiz, "time", SimpleNamespace(monotonic=lambda: clock[0])),
    ):  # fmt: skip
        return asyncio.run(quiz.answer(agent, page, send, page)), asked


class Answering(unittest.TestCase):
    def test_every_page_is_answered_until_there_is_none(self):
        for ticks in (True, False):
            with self.subTest(ticks=ticks):
                page = Quiz(PAGES, ticks=ticks)
                (key, value), asked = answer(page)
                self.assertEqual((key, page.answers), ("desktop_finished", [2, 1, 0]))
                self.assertIn("“จบแล้ว”", value)  # What the page says of its end, not only that nothing is left to press
                self.assertEqual(sum(call.args[1] == quiz.PROMPT for call in asked.await_args_list), 1)  # Sums are worked out, not guessed
                self.assertNotIn("(?)", value)

    def test_the_button_that_hands_it_in_is_left_to_the_user_unless_asked_for(self):
        page = Quiz(PAGES, final="ส่งคำตอบ")
        (key, value), _ = answer(page)
        self.assertEqual((key, page.sent), ("desktop_quiz_send", False))
        self.assertIn("ส่งคำตอบ", value)
        page = Quiz(PAGES, final="ส่งคำตอบ")
        self.assertEqual((answer(page, send=True)[0][0], page.sent, page.answers), ("desktop_finished", True, [2, 1, 0]))

    def test_a_guess_is_marked_and_no_model_or_no_question_is_said(self):
        self.assertIn("(?)", answer(Quiz(PAGES), reply=(1, 0.3))[0][1])
        for page, reply, reason in ((Quiz(PAGES[1:]), None, "desktop_quiz_no_model"), (Quiz([]), (1, 1.0), "desktop_quiz_none")):
            with self.assertRaises(DesktopError) as caught:
                answer(page, reply=reply)
            self.assertEqual(caught.exception.reason, reason)

    def test_every_message_exists_in_both_languages(self):
        for key in ("game_won", "game_lost_result", "game_drawn", "games_result", "game_no_next", "game_no_board", "game_middle", "game_lost", "game_stuck",
                    "game_silent", "game_thai_chess", "game_board", "game_waiting", "quiz_done", "quiz_send", "quiz_none", "quiz_no_model",
                    "pressed_on", "rounds_done", "finished", "looks_finished"):  # fmt: skip
            self.assertEqual(len(STRINGS["desktop_" + key]), 2, key)


class Scenes:
    """Pages as (texts and controls, where a press on each name leads). It stands in for the session, its reader and the table."""

    def __init__(self, scenes, at="start"):
        self.scenes, self.at, self.pressed, self.typed = scenes, at, [], []
        self.reader, self.session, self.target, self.corner = self, self, 1, (0, 0)
        self.reads = 0

    def check(self):
        pass

    async def call(self, tool, **more):
        if tool == "Type":
            self.typed.append(more["text"])

    def rows(self):
        rows = []
        for number, row in enumerate(self.scenes[self.at][0]):
            role, name = row if isinstance(row, tuple) else ("text", row)
            rows.append((role, name, (0, 40 * number, 200, 40 * number + 30), role != "button" and name in self.pressed))
        return rows

    async def page(self):
        self.reads += 1
        later = self.scenes[self.at][1].get("")  # A page that goes on by itself after a while
        if later and self.reads > 4:
            self.at, self.reads = later, 0
        return self.rows()

    async def click(self, spot):
        name = self.rows()[spot[1] // 40][1]
        self.pressed.append(name)
        if name in self.scenes[self.at][1]:
            self.at, self.reads = self.scenes[self.at][1][name], 0


def button(name):
    return "button", name


class ToTheEnd(unittest.TestCase):
    def test_a_quiz_goes_from_its_start_button_to_the_result(self):
        page = Scenes({
            "start": (["แบบทดสอบ", button("เริ่มทำแบบทดสอบ")], {"เริ่มทำแบบทดสอบ": "loading"}),
            "loading": (["กำลังโหลด…"], {"": "one"}),
            "one": (["เลือกจำนวนคู่ได้หลายข้อ", ("check box", "2"), ("check box", "3"), ("check box", "4"), button("ถัดไป")], {"ถัดไป": "two"}),
            "two": (["12 x 12 = ?", ("edit", "คำตอบ"), button("ตรวจคำตอบ")], {"ตรวจคำตอบ": "between"}),
            "between": (["จบแล้ว 2 ข้อ"], {"": "all"}),  # For a moment only
            "all": (["จบแล้ว ครบทุกข้อ", button("ดูผลคะแนน")], {"ดูผลคะแนน": "end"}),
            "end": (["จบแล้ว", "คะแนน 2/2", button("เล่นอีกครั้ง"), button("ชุดสัตว์โลก"), button("ชุดดาราศาสตร์")], {"เล่นอีกครั้ง": "start"}),
        })
        with patch.object(quiz.picker, "words", AsyncMock(return_value="1, 3")):
            (key, value), _ = answer(page)
        self.assertEqual((key, page.at, page.typed), ("desktop_finished", "end", ["144"]))
        self.assertIn("“จบแล้ว”", value)
        self.assertEqual(page.pressed, ["เริ่มทำแบบทดสอบ", "2", "4", "ถัดไป", "ตรวจคำตอบ", "ดูผลคะแนน"])

    def test_a_game_goes_from_level_to_level_and_a_wrong_answer_is_not_given_twice(self):
        page = Scenes({
            "start": (["แตะที่รูปไหนคือแมว", button("หมา"), button("แมว")], {"หมา": "wrong", "แมว": "won"}),
            "wrong": (["แตะที่รูปไหนคือแมว", button("หมา"), button("แมว"), "ผิด ลองอีกครั้ง"], {"แมว": "won"}),
            "won": (["ผ่านแล้ว!", button("ด่านถัดไป")], {"ด่านถัดไป": "end"}),
            "end": (["จบแล้ว", button("เล่นใหม่")], {}),
        })
        (key, _), _ = answer(page, reply=(1, 0.9))
        self.assertEqual((key, page.pressed), ("desktop_finished", ["หมา", "แมว", "ด่านถัดไป"]))

    def test_the_model_carries_a_story_on_and_never_through_a_risky_button(self):
        page = Scenes({
            "start": (["ตกปลา", button("ปิดเสียง"), button("ซื้อเหยื่อ"), button("เหวี่ยงเบ็ดยาว ๆ")], {"เหวี่ยงเบ็ดยาว ๆ": "end"}),
            "end": (["จบแล้ว"], {}),
        })
        with patch.object(quiz, "_buttons", return_value=()):
            (key, _), asked = answer(page, reply=(1, 0.9))
        self.assertEqual((key, page.pressed), ("desktop_finished", ["เหวี่ยงเบ็ดยาว ๆ"]))
        self.assertNotIn("ซื้อเหยื่อ", next(c.args[2] for c in asked.await_args_list if c.args[1] == quiz.MOVE))

    def test_without_words_of_an_end_it_does_not_claim_one(self):
        page = Scenes({"start": (["แบบทดสอบ", button("เริ่ม")], {"เริ่ม": "shut"}), "shut": (["หน้านี้ว่าง", "ลองดูหน้าอื่น"], {})})
        self.assertEqual(answer(page)[0][0], "desktop_quiz_done")

    def test_a_quiz_that_comes_back_to_its_start_is_not_begun_again(self):
        page = Scenes({
            "start": (["แบบทดสอบ", button("เริ่มทำ")], {"เริ่มทำ": "one"}),
            "one": (["2 + 2 = ?", ("radio button", "4"), ("radio button", "5"), button("ถัดไป")], {"ถัดไป": "start"}),
        })
        self.assertEqual((answer(page)[0][0], page.pressed), ("desktop_quiz_done", ["เริ่มทำ", "4", "ถัดไป"]))

    def test_a_chat_beside_a_game_is_no_button_that_hands_it_in(self):
        with self.assertRaises(DesktopError) as caught:
            answer(Scenes({"start": (["เกม", ("edit", "พิมพ์ข้อความ"), button("ส่งข้อความ")], {})}), reply=(1, 0.0))
        self.assertEqual(caught.exception.reason, "desktop_quiz_none")
        page = Scenes({"start": (["เกม", button("เริ่มเกม")], {"เริ่มเกม": "on"}), "on": (["ด่าน 1", ("edit", "พิมพ์ข้อความ"), button("ส่งข้อความ")], {})})
        self.assertEqual(answer(page, reply=(1, 0.0))[0][0], "desktop_quiz_done")

    def test_a_form_about_the_user_or_a_consent_is_no_question(self):
        for rows in (
            ["ชื่อของคุณคืออะไร?", ("edit", "ชื่อ")], ["รหัสของคุณคือ?", ("edit", "รหัสผ่าน")],
            ["เลือกแบบไหนดี?", ("check box", "ยอมรับข้อกำหนด"), ("check box", "รับข่าวสาร")],
        ):  # fmt: skip
            parts = [quiz.Part(*row) for row in Scenes({"start": (rows, {})}).rows()]
            with self.subTest(rows[0]):
                self.assertEqual([*quiz.questions(parts), *quiz.blanks(parts)], [])


class Ending(unittest.TestCase):
    def judge(self, order, rows, reply=(1, 0.95)):
        with patch.object(ending.picker, "installed", return_value="model"), patch.object(ending.picker, "ask", AsyncMock(return_value=reply)) as asked:
            return asyncio.run(ending.over(order, [row if isinstance(row, tuple) else ("text", row) for row in rows])), asked.await_count

    def test_a_way_forward_is_never_the_end(self):
        for rows in (
            ["ผ่านด่านแล้ว!", button("ด่านต่อไป")], ["คะแนน 3", "ข้อ 4", ("radio button", "ก"), ("radio button", "ข")], ["จบแล้ว", "กำลังโหลด…"],
            ["Your score: 3", button("Next question")],
        ):  # fmt: skip
            with self.subTest(rows):
                self.assertEqual(self.judge("เล่นเกมนี้ให้จบ", rows), ("", 0))

    def test_the_model_has_the_last_word(self):
        rows = ["จบเกม", "คะแนนของคุณ 1,240", button("เล่นอีกครั้ง")]
        self.assertEqual(self.judge("เล่นเกมนี้ให้จบ", rows), ("จบเกม", 1))
        self.assertEqual(self.judge("เล่นเกมนี้ให้จบ", rows, (2, 0.9))[0], "")
        self.assertEqual(self.judge("ทำแบบทดสอบนี้ให้จบ", ["จบแล้ว", "คะแนน 3/4"], (1, 0.26))[0], "จบแล้ว")
        self.assertEqual(self.judge("เล่นเกมนี้ให้จบ", ["เกมจบเมื่อเวลาหมด", "เวลา 0:32"], (1, 0.86))[0], "")  # A rule of the game
        self.assertEqual(self.judge("เล่นเกมนี้ให้จบ", ["ตกปลา", "ได้ 3 ตัว"], (1, 0.7))[0], "")  # No words of an end: it must be surer

    def test_one_level_ends_only_an_order_for_that_level(self):
        rows = ["ด่าน 5", "ผ่านด่านแล้ว!", button("ด่านต่อไป")]
        self.assertTrue(self.judge("เล่นด่านนี้ให้จบ", rows)[0])
        self.assertFalse(self.judge("เล่นให้ผ่านทุกด่าน", rows)[0])


class BeforeEachPress(unittest.TestCase):
    def look(self, texts=(), said="NO", thai=False, until="เล่นเกมนี้ให้จบ", steps=("click",), local=True):
        """(whether the pointing model's round ends here, how often it was asked)"""
        asked = []

        async def stream(messages, system):
            asked.append(system)
            yield said

        planner = SimpleNamespace(
            agent=SimpleNamespace(until=until, steps=steps, begun=False), elements=[], vision=True, local_json=local, provider=SimpleNamespace(stream=stream)
        )
        with (
            patch.object(ending, "drawn", AsyncMock(return_value=[("text", text) for text in texts])), patch.object(drive.targeting, "readable", return_value=thai),
            patch.object(ending.picker, "installed", return_value="model"), patch.object(ending.picker, "ask", AsyncMock(return_value=(1, 0.9))),
        ):  # fmt: skip
            return asyncio.run(drive.Planner.over(planner, SimpleNamespace(jpeg=b""))), len(asked)

    def test_a_finished_game_is_not_begun_again(self):
        self.assertEqual(self.look(["GAME OVER", "Play again"]), (True, 0))  # Read by Windows: nothing to ask
        self.assertEqual(self.look(["auwa"], "YES."), (True, 1))  # Thai in a picture, which Windows cannot read here
        self.assertEqual(self.look(["Score 3"]), (False, 1))
        self.assertEqual(self.look(["คะแนน 3"], "YES", thai=True), (False, 0))

    def test_the_look_comes_before_the_model_is_asked_for_a_press(self):
        planner = SimpleNamespace(pressed=False, worked=False, agent=SimpleNamespace(goal="เล่นเกมนี้ให้จบ"), observe=AsyncMock(return_value=""), over=AsyncMock(return_value=True))

        async def lines():
            return [line async for line in drive.Planner.stream(planner, [], images=[None], max_tokens=9)]

        self.assertEqual((asyncio.run(lines()), planner.worked), (['done "เล่นเกมนี้ให้จบ"\n'], True))

    def test_an_end_that_is_only_drawn_counts_after_a_round_too(self):
        page = [("text", name, (0, 0, 9, 9), False) for name in ("My games", "Settings", "Help")]  # The site around the game
        agent, session = SimpleNamespace(until="เล่นเกมนี้ให้จบ"), SimpleNamespace(reader=SimpleNamespace(page=AsyncMock(return_value=page)))
        for words, end in (("GAME OVER", "GAME OVER"), ("Score 3", "")):
            with (
                patch.object(ending, "Table"), patch.object(ending, "drawn", AsyncMock(return_value=[("text", words)])),
                patch.object(ending.picker, "installed", return_value="model"), patch.object(ending.picker, "ask", AsyncMock(return_value=(1, 0.5))),
                patch.object(ending.asyncio, "sleep", AsyncMock()),
            ):  # fmt: skip
                self.assertEqual(asyncio.run(ending.seen(agent, session)), end)

    def test_other_orders_and_the_first_look_cost_nothing(self):
        for more in ({"until": ""}, {"steps": ()}, {"local": False}):  # An online model has few free requests
            with self.subTest(more):
                self.assertEqual(self.look(["Score 3"], "YES", **more), (False, 0))


class Rounds(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(drive, "game_shown", lambda shown=drive.game_shown: shown() if self.page else None))
        self.page = False  # Else the window that is in front of this computer right now would count

    def agent(self):
        return SimpleNamespace(
            goal="เล่นเกมนี้ไปเรื่อยๆ", steps=[], log=[], progress=None, report=lambda extra="": extra, drive_options={"helper": "cloud"}
        )

    def test_a_game_without_rules_here_goes_on_until_nothing_happens(self):
        agent, seen = self.agent(), []

        async def one(agent, going=None):
            if going:  # First by the names on it: a drawn game has none
                raise DesktopError("desktop_quiz_none")
            seen.append((agent.goal, agent.drive_options["helper"]))
            agent.steps = [("click", "done")] if len(seen) < 4 else []
            if len(seen) == 2:
                raise DesktopError("desktop_agent_limit")
            return "desktop_agent_done", ""

        with patch.object(drive, "drive_one", one):
            key, _ = asyncio.run(drive.drive(agent))
        self.assertEqual((key, len(seen)), ("desktop_rounds_done", 3 + drive.IDLE_ROUNDS))
        self.assertEqual(seen[:2], [("เล่นเกมนี้", "cloud"), ("เล่นเกมนี้", None)])  # Its free requests are few
        self.assertEqual((agent.goal, agent.drive_options, len(agent.steps)), ("เล่นเกมนี้ไปเรื่อยๆ", {"helper": "cloud"}, 3))

    def finish(self, goal, *results, over=()):
        """Drive this order. results: what each go says, an exception or an outcome; over: the go after which the screen says that it ended."""
        agent, goes = self.agent(), []
        agent.goal = goal

        async def one(agent, going=None):
            goes.append((agent.goal, going and going[0]))
            result = results[min(len(goes), len(results)) - 1]
            agent.over = "GAME OVER" if len(goes) in over else ""
            if not going:
                agent.steps = [] if result == "freefall_no_action" else [("click", "done")]
            if isinstance(result, str):
                raise DesktopError(result)
            return result

        with patch.object(drive, "drive_one", one):
            return asyncio.run(drive.drive(agent))[0], goes

    def test_a_drawn_game_is_played_on_until_the_screen_says_that_it_is_over(self):
        done = "desktop_agent_done", ""
        self.assertEqual(
            self.finish("เล่นเกมนี้ให้จบ", "desktop_quiz_none", *["desktop_agent_limit"] * 2, done, over=(4,)),
            ("desktop_finished", [("เล่นเกมนี้ให้จบ", "quiz"), *[("เล่นเกมนี้ให้จบ", None)] * 3]),
        )
        # Nothing on the screen can be read: the model's own look is told as what it is
        self.assertEqual(self.finish("เล่นเกมนี้ให้จบ", "desktop_quiz_none", "desktop_agent_limit", done)[0], "desktop_looks_finished")
        key, goes = self.finish("กดอันนี้ให้จบไปเลย", "desktop_quiz_none", "desktop_agent_limit", done)
        self.assertEqual((key, {goal for goal, going in goes if not going}), ("desktop_looks_finished", {drive.CARRY_ON[0]}))
        self.assertIsNone(steps.parse(drive.CARRY_ON[0]))  # Else it would be done after one press

    def test_what_comes_after_the_end_is_done_only_after_it(self):
        over = "desktop_finished", "“จบแล้ว”"
        key, goes = self.finish("เล่นเกมนี้ให้จบแล้วกดปุ่มเมนู", over, ("desktop_agent_done", ""))
        self.assertEqual((key, goes), ("desktop_agent_done", [("เล่นเกมนี้ให้จบแล้วกดปุ่มเมนู", "quiz"), ("กดปุ่มเมนู", None)]))
        self.assertEqual(self.finish("ทำแบบทดสอบนี้ให้จบแล้วบอกฉัน", over), ("desktop_finished", [("ทำแบบทดสอบนี้ให้จบแล้วบอกฉัน", "quiz")]))
        self.assertEqual([len(part) for part in self.finish("เล่นเกมนี้ให้จบแล้วกดปุ่มเมนู", ("desktop_quiz_send", ""))], [len("desktop_quiz_send"), 1])

    def test_after_work_by_names_one_look_without_anything_to_do_is_enough(self):
        key, goes = self.finish("เล่นเกมนี้ให้จบ", ("desktop_quiz_done", ""), "freefall_no_action")
        self.assertEqual((key, len(goes)), ("desktop_quiz_done", 2))

    def test_a_game_that_the_page_names_is_played_by_its_rules(self):
        won, self.page = ("desktop_game_won", "4"), True
        with patch.object(drive.apps, "window_pid", lambda hwnd: 1), patch.object(drive.apps, "foreground", lambda: 5):
            with patch.object(drive.apps, "window_title", lambda hwnd: "tic tac toe - ค้นหาด้วย Google"):
                for goal, again in (("เล่นเกมนี้ให้จบ", ""), ("เล่นเกมนี้ไปเรื่อยๆ", "on"), ("กดเริ่มใหม่แล้วก็เล่นอีกรอบ", "new"), ("เริ่มเล่นเลย", "")):
                    with self.subTest(goal), patch.object(drive, "drive_one", AsyncMock(return_value=won)) as one:
                        agent = self.agent()
                        agent.goal = goal
                        self.assertEqual(asyncio.run(drive.drive(agent)), won)
                        one.assert_awaited_once_with(agent, ("game", "xo", again))
                # A page about the game, without a board
                key, goes = self.finish("เล่นเกมนี้ให้จบ", "desktop_game_no_board", ("desktop_finished", ""))
                self.assertEqual((key, [going for _, going in goes]), ("desktop_finished", ["game", "quiz"]))
            for title in ("Snake", "Chess final - YouTube"):
                with self.subTest(title), patch.object(drive.apps, "window_title", lambda hwnd: title):
                    self.assertEqual(self.finish("เล่นอีกรอบ", ("desktop_agent_done", ""))[1], [("เล่นอีกรอบ", None)])

    def test_what_comes_before_it_is_done_once(self):
        key, goes = self.finish("กดปุ่มเริ่มแล้วเล่นเกมนี้ให้จบ", ("desktop_agent_done", ""), "desktop_quiz_none", "desktop_agent_limit", ("desktop_agent_done", ""), over=(4,))
        self.assertEqual((key, goes), ("desktop_finished", [("กดปุ่มเริ่ม", None), ("เล่นเกมนี้ให้จบ", "quiz"), *[("เล่นเกมนี้ให้จบ", None)] * 2]))

    def test_the_user_taking_the_mouse_ends_it_at_once(self):
        one = AsyncMock(side_effect=ControlError("desktop_control_interrupted"))
        with patch.object(drive, "drive_one", one), self.assertRaises(ControlError):
            asyncio.run(drive.drive(self.agent()))
        self.assertEqual(one.await_count, 1)


class Wired(unittest.TestCase):
    def test_an_order_reaches_its_own_loop_in_the_window_meant_and_no_model(self):
        session = SimpleNamespace(boxes=[(0, 0, 1920, 1080)], check=lambda: None, target=0)

        @asynccontextmanager
        async def connect():
            yield session

        for goal, place, name, wanted in (
            ("เล่น XO ไปเรื่อยๆ", drive.games, "play", ("xo", "on")),
            ("ทำแบบทดสอบนี้ให้จบ", drive.quiz, "answer", (False,)),
            ("กดปุ่ม Next เรื่อยๆ", drive.quiz, "repeat", ("Next",)),
        ):
            agent = SimpleNamespace(
                goal=goal, connect=connect, notify=lambda *_: None, offline=False, preview=None, displays=(), background="", drive_options={}
            )
            work = AsyncMock(return_value=("desktop_quiz_done", ""))
            with (
                self.subTest(goal), patch.object(place, name, work), patch.object(drive, "initial_control", AsyncMock()),
                patch.object(drive, "only_displays"), patch.object(drive, "face_target", AsyncMock()) as faced,
                patch.object(drive.apps, "foreground", return_value=42), patch.object(drive, "window_command", return_value=None),
            ):  # fmt: skip
                self.assertEqual(asyncio.run(drive.drive(agent))[0], "desktop_quiz_done")
            work.assert_awaited_once_with(agent, session, *wanted)
            faced.assert_awaited_once_with(goal)
            self.assertEqual(session.target, 42)


class Page(unittest.TestCase):
    def test_the_whole_name_and_what_is_chosen_are_read_from_the_page_only(self):
        def node(kind, name="", children=(), box=(0, 0, 100, 20), **more):
            made = SimpleNamespace(
                ControlTypeName=kind + "Control", Name=name, IsEnabled=True, IsPassword=False, ToggledOn=False,
                BoundingRectangle=SimpleNamespace(left=box[0], top=box[1], right=box[2], bottom=box[3]), GetChildren=lambda: list(children),
            )  # fmt: skip
            made.__dict__.update(more)
            return made

        long = "คำถามยาวมาก " * 12
        page = node("Document", "Quiz", [
            node("Text", long), node("Button", "ถัดไป", [node("Text", "ถัดไป")]),
            node("RadioButton", "ก", GetSelectionItemPattern=lambda: SimpleNamespace(IsSelected=True)),
            node("Edit", "รหัสผ่าน", IsPassword=True), node("Text", "ซ่อน", box=(0, 0, 0, 0)),
        ], box=(0, 100, 900, 800))  # fmt: skip
        window = node("Window", "Chrome", [node("Button", "Reload"), page])
        front = SimpleNamespace(NativeWindowHandle=5)
        reader = Internal(SimpleNamespace(GetForegroundControl=lambda: front))
        with patch.object(reader, "_tree", return_value=window):
            rows = reader._page()
        self.assertEqual([(r[0], r[1], r[3]) for r in rows], [("text", long.strip(), False), ("button", "ถัดไป", False), ("radio button", "ก", True)])


if __name__ == "__main__":
    unittest.main()
