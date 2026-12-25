import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fairy import desktop_control
from fairy.apps import App
from fairy.freefall import drive

APPS = [App("Calculator", "calc!App"), App("Notepad", "note!App"), App("Spotify", "Spotify.exe")]
GOAL = (
    "เปิดเครื่องคิดเลข คำนวณ 1250 คูณ 12 แล้วเปิด Notepad สร้างแท็บใหม่ พิมพ์ว่า ค่าใช้จ่ายทั้งปี "
    "ตามด้วยผลลัพธ์จากเครื่องคิดเลข"
)


class AppChain(unittest.TestCase):
    def run_goal(self, goal, outcome=("freefall_calculator_result", "15000")):
        """(goals given to one program's run, texts typed into a new Notepad tab, result)"""
        goals, agent = [], SimpleNamespace(goal=goal, notify=None, connect=None, cursor=None, drive_options={})

        async def one(agent):
            goals.append(agent.goal)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        typed = AsyncMock(return_value=("desktop_type_result", "Notepad"))
        with (
            patch.object(drive, "drive_one", one), patch.object(drive, "execute", typed),
            patch.object(desktop_control.installed, "get", return_value=APPS),
        ):  # fmt: skip
            try:
                result = asyncio.run(drive.drive(agent))
            except RuntimeError:
                result = None
        self.assertEqual(agent.goal, goal)
        return goals, [call.args[0].value for call in typed.await_args_list], result

    def test_a_step_that_makes_a_window_small_asks_no_model(self):
        agent = SimpleNamespace(goal="ย่อ Spotify", notify=None, drive_options={})  # No connect: a session would fail
        done = AsyncMock(return_value=("desktop_window_minimized", "Spotify"))
        with patch.object(drive, "execute", done), patch.object(desktop_control.installed, "get", return_value=APPS):
            self.assertEqual(asyncio.run(drive.drive(agent)), done.return_value)
        self.assertEqual(done.await_args.args[0], desktop_control.Command("window", "Spotify", "minimized"))

    def test_the_result_of_the_calculator_goes_into_a_new_notepad_tab(self):
        goals, typed, result = self.run_goal(GOAL)
        self.assertEqual(goals, ["เปิดเครื่องคิดเลข คำนวณ 1250 คูณ 12"])
        self.assertIsNotNone(drive.calculator.parse(goals[0]))
        self.assertEqual(typed, ["ค่าใช้จ่ายทั้งปี 15000"])
        self.assertEqual(result, ("desktop_type_result", "Notepad"))

    def test_a_failure_stops_before_the_next_program(self):
        self.assertEqual(self.run_goal(GOAL, RuntimeError())[1:], ([], None))

    def test_without_a_known_result_nothing_is_typed_for_it(self):
        goals, typed, _ = self.run_goal(GOAL, ("desktop_agent_done", ""))
        self.assertEqual((len(goals), typed), (2, []))  # The model is asked instead

    def test_other_requests_stay_whole(self):
        for goal in ("เปิด Spotify แล้วเปิดเมนู File", "เปิด Spotify แล้วกดเล่น Chill", 'กดค้นหา แล้วพิมพ์ "แล้วเปิด Notepad"'):
            self.assertEqual(self.run_goal(goal)[0], [goal])

    def test_the_app_named_first_is_opened_when_words_follow(self):
        for goal, name in (
            ("เปิดเครื่องคิดเลข คำนวณ 1250 คูณ 12", "Calculator"),
            ("เปิดแอป Spotify ที่อยู่ล่างจอ แล้วกดเล่น", "Spotify"),
        ):
            launch = desktop_control.first_launch(goal, APPS)
            self.assertEqual((launch.action, launch.target), ("launch", name))
        self.assertIsNone(desktop_control.first_launch("เปิดเมนู File ของ Spotify", APPS))


if __name__ == "__main__":
    unittest.main()