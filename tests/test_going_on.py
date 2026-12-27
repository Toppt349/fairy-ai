"""Work that goes on by itself: which orders mean it, a quiz page after page, and one button again and again."""

import asyncio
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fairy.desktop_control import ordered
from fairy.desktop_errors import ControlError, DesktopError
from fairy.freefall import drive, quiz
from fairy.freefall.steps import going_on
from fairy.strings import STRINGS
from fairy.uia import Internal


class Orders(unittest.TestCase):
    def test_games_quizzes_and_repeated_presses_are_told_apart(self):
        for text, wanted in {
            "เล่นหมากรุกให้หน่อย": ("game", "chess", ""),
            "เล่นหมากฮอตไปเรื่อยๆ": ("game", "draughts", "on"),
            "เล่น XO จนชนะ": ("game", "xo", "won"),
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
    agent = SimpleNamespace(log=log, progress=None, notify=lambda key: None, report=lambda extra="": "\n".join([*log, extra]), provider=provider)
    asked = AsyncMock(return_value=reply)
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
                self.assertEqual((key, page.answers), ("desktop_quiz_done", [2, 1, 0]))
                self.assertEqual(asked.await_count, 1)  # Sums are worked out, not guessed
                self.assertNotIn("(?)", value)

    def test_the_button_that_hands_it_in_is_left_to_the_user_unless_asked_for(self):
        page = Quiz(PAGES, final="ส่งคำตอบ")
        (key, value), _ = answer(page)
        self.assertEqual((key, page.sent), ("desktop_quiz_send", False))
        self.assertIn("ส่งคำตอบ", value)
        page = Quiz(PAGES, final="ส่งคำตอบ")
        self.assertEqual((answer(page, send=True)[0][0], page.sent, page.answers), ("desktop_quiz_done", True, [2, 1, 0]))

    def test_a_guess_is_marked_and_no_model_or_no_question_is_said(self):
        self.assertIn("(?)", answer(Quiz(PAGES), reply=(1, 0.3))[0][1])
        for page, reply, reason in ((Quiz(PAGES[1:]), None, "desktop_quiz_no_model"), (Quiz([]), (1, 1.0), "desktop_quiz_none")):
            with self.assertRaises(DesktopError) as caught:
                answer(page, reply=reply)
            self.assertEqual(caught.exception.reason, reason)

    def test_every_message_exists_in_both_languages(self):
        for key in ("game_won", "game_lost_result", "game_drawn", "games_result", "game_no_next", "game_no_board", "game_middle", "game_lost", "game_stuck",
                    "game_silent", "game_thai_chess", "game_board", "game_waiting", "quiz_done", "quiz_send", "quiz_none", "quiz_no_model",
                    "pressed_on", "rounds_done"):  # fmt: skip
            self.assertEqual(len(STRINGS["desktop_" + key]), 2, key)


class Rounds(unittest.TestCase):
    def agent(self):
        return SimpleNamespace(
            goal="เล่นเกมนี้ไปเรื่อยๆ", steps=[], log=[], progress=None, report=lambda extra="": extra, drive_options={"helper": "cloud"}
        )

    def test_a_game_without_rules_here_goes_on_until_nothing_happens(self):
        agent, seen = self.agent(), []

        async def one(agent, going=None):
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
