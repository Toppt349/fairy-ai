"""Three orders that failed on the real screen (2026-12-24): scroll a page, open a Windows settings page, and
"calculate ... then open Notepad" said in one breath. Stand-ins only: no input and no real window."""

import asyncio
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fairy import desktop_control, desktop_engine
from fairy.apps import App
from fairy.desktop_control import Command, command, direct_launch, execute, first_launch
from fairy.desktop_errors import DesktopError
from fairy.freefall import drive

APPS = [App("Calculator", "calc!App"), App("Notepad", "note!App"), App("Google Chrome", "Chrome"), App("Settings", "set!App")]
CHROME = 2


class ScrollWords(unittest.TestCase):
    def test_a_page_is_scrolled_without_a_model(self):
        for text, way, steps, place in (
            ("เลื่อนหน้าเว็บลงใน Chrome", "down", 2, "chrome"),
            ("เลื่อนหน้าเว็บใน Chrome ลง", "down", 2, "chrome"),
            ("ช่วยเลื่อนหน้าจอขึ้นหน่อยครับ", "up", 2, ""),
            ("เลื่อนลง", "down", 2, ""),
            ("เลื่อนลง 3 ครั้ง", "down", 6, ""),
            ("เลื่อนขึ้นอีกนิดนึง", "up", 1, ""),
            ("เลื่อนลงในโครม", "down", 2, "chrome"),
            ("เลื่อนลงในหน้านี้", "down", 2, ""),
            ("scroll down", "down", 2, ""),
            ("scroll the page up in Google Chrome", "up", 2, "chrome"),
            ("scroll down 99 times", "down", 16, ""),
        ):
            plan = command(text, APPS)
            self.assertEqual((plan.action, plan.target, plan.value, plan.app_id), ("scroll", way, (steps,), place), text)

    def test_other_work_that_starts_the_same_way_stays_a_job(self):
        for text in (
            "เลื่อนลงแล้วกดถัดไป", "เลื่อนลงไปหาคำว่า ราคา", "เลื่อนหน้าต่างลง", "เลื่อนลงไปล่างสุด", "เลื่อนลงในสมุดของฉัน",
            "scroll down to the comments", "scroll down in chrome and click ok", "เลื่อนประชุมขึ้นมาเป็นวันศุกร์",
        ):
            plan = command(text, APPS)
            self.assertNotEqual(plan and plan.action, "scroll", text)


class Scrolling(unittest.TestCase):
    def scroll(self, pictures, moved=True, plan=None, covered=(), boxes=((0, 0, 1000, 800),)):
        """(result or error reason, the wheel's calls, the window asked for)"""
        session = SimpleNamespace(boxes=list(boxes), target=None, check=Mock(), status=AsyncMock(), call=AsyncMock())
        shown, faced = iter(pictures), AsyncMock()

        def rect(_hwnd, pointer):
            box = pointer._obj
            box.left, box.top, box.right, box.bottom = 0, 0, 1000, 800
            return 1

        with (
            patch.object(drive, "face_target", faced),
            patch.object(drive.apps, "foreground", return_value=CHROME),
            patch.object(drive.ctypes.windll.user32, "GetWindowRect", rect),
            patch.object(drive, "point_hits_window", lambda _w, x, y: (x, y) not in covered),
            patch.object(drive.opensky_engine, "capture_viewport_bgra", lambda *_: (next(shown), 320, 200)),
            patch.object(drive.opensky_engine, "scroll_moved", return_value=moved),
            patch.object(drive.asyncio, "sleep", AsyncMock()),
        ):
            try:
                result = asyncio.run(drive.scroll(session, plan or Command("scroll", "down", (2,), app_id="chrome"), Mock()))
            except DesktopError as error:
                result = error.reason
        self.assertEqual(session.target, CHROME)  # The session refuses input once another window comes in front
        return result, [call.kwargs for call in session.call.await_args_list], faced.await_args.args[0]

    def test_the_wheel_turns_over_the_window_meant_and_the_page_is_seen_to_move(self):
        result, wheel, goal = self.scroll([b"a", b"b", b"c"])
        self.assertEqual(result, ("desktop_scrolled_down", ""))
        self.assertEqual(wheel, [{"loc": [500, 400], "direction": "down", "wheel_times": 3}] * 2)
        self.assertEqual(goal, "ใน chrome")

    def test_the_end_of_the_page_is_told(self):
        self.assertEqual(self.scroll([b"a", b"a"])[0], "desktop_scroll_still")
        self.assertEqual(self.scroll([b"a", b"b", b"b"], plan=Command("scroll", "up", (6,)))[0], ("desktop_scrolled_up", ""))

    def test_a_video_that_plays_is_no_proof_of_scrolling(self):
        self.assertEqual(self.scroll([b"a", b"b", b"c"], moved=False)[0], "desktop_unverified")

    def test_a_covered_middle_is_passed_over_and_a_window_covered_everywhere_is_left_alone(self):
        self.assertEqual(self.scroll([b"a", b"b", b"c"], covered={(500, 400)})[1][0]["loc"], [500, 560])
        result, wheel, _ = self.scroll([b"a"], boxes=((2000, 0, 3000, 800),))  # On a monitor the user did not allow
        self.assertEqual((result, wheel), ("desktop_no_window", []))


class OneProgram(unittest.TestCase):
    """What one program's run does with these orders. The model and the real screen are out of reach."""

    def setUp(self):
        self.done = AsyncMock(return_value=("done", ""))
        for target, name, value in (
            (drive, "initial_control", AsyncMock()),
            (drive, "capture_geometry", Mock(side_effect=AssertionError("the model was asked"))),
            (drive, "face_target", AsyncMock()),
            (desktop_control.installed, "get", Mock(return_value=APPS)),
        ):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_goal(self, goal):
        @asynccontextmanager
        async def connect():
            yield SimpleNamespace(displays=[], boxes=[], check=Mock())

        agent = SimpleNamespace(
            goal=goal, notify=Mock(), connect=connect, drive_options={}, preview=None, displays=None, pause=None,
            offline=True, launcher=None, background="", cursor=None,
        )  # fmt: skip
        return asyncio.run(drive.drive(agent))

    def test_scrolling_asks_no_model(self):
        with patch.object(drive, "scroll", self.done):
            self.assertEqual(self.run_goal("เลื่อนหน้าเว็บลงใน Chrome"), ("done", ""))
        self.assertEqual(self.done.await_args.args[1], Command("scroll", "down", (2,)))

    def test_a_settings_page_is_never_looked_for_in_the_window_in_front(self):
        with patch.object(drive, "execute", self.done):
            self.assertEqual(self.run_goal("เปิดหน้าตั้งค่า Bluetooth"), ("done", ""))
        self.assertEqual(self.done.await_args.args[0], Command("settings_uri", "ms-settings:bluetooth", "Bluetooth"))

    def test_the_result_goes_from_the_calculator_to_notepad(self):
        for goal in (
            "เปิดเครื่องคิดเลขคำนวณ 12 คูณ 12 แล้วเปิด Notepad พิมพ์ผลลัพธ์",
            "เปิดเครื่องคิดเลขคำนวณ 12 คูณ 12 แล้วเปิด Notepad แล้วพิมพ์ผล",
            "เปิดเครื่องคิดเลขแล้วคำนวณ 12 คูณ 12 แล้วเปิด Notepad พิมพ์คำตอบที่ได้",
        ):
            opened, counted = AsyncMock(), AsyncMock(return_value=144)
            with (
                patch.object(drive, "open_app", opened), patch.object(drive, "execute", self.done),
                patch.object(drive.apps, "foreground", return_value=9), patch.object(drive.apps, "window_belongs", return_value=True),
                patch.object(drive.apps, "app_windows", return_value={9: ("Calculator", "calc.exe")}),
                patch.object(drive.calculator, "foreground_calculator", return_value=9), patch.object(drive.calculator, "execute", counted),
            ):  # fmt: skip
                self.assertEqual(self.run_goal(goal), ("done", ""), goal)
            self.assertEqual(opened.await_args.args[0].target, "Calculator", goal)
            self.assertEqual(counted.await_args.args[1].answer, 144)
            self.assertEqual(self.done.await_args.args[0], Command("launch", "Notepad", "144"), goal)


class SettingsPages(unittest.TestCase):
    def test_a_page_of_windows_settings_is_opened_by_its_address(self):
        for text, page in (
            ("เปิดหน้าตั้งค่า Bluetooth", "bluetooth"), ("เปิดหน้าตั้งค่าบลูทูธหน่อยครับ", "bluetooth"),
            ("ช่วยเปิดตั้งค่าเสียง", "sound"), ("ไปที่หน้าการตั้งค่าหน้าจอ", "display"),
            ("เปิดหน้าตั้งค่า Wi-Fi ของ Windows", "network-wifi"), ("เปิดหน้าตั้งค่า Windows Update", "windowsupdate"),
            ("open bluetooth settings", "bluetooth"), ("open the display settings page", "display"),
        ):  # fmt: skip
            plan = command(text, APPS)
            self.assertEqual((plan.action, plan.target), ("settings_uri", "ms-settings:" + page), text)

    def test_the_settings_of_another_program_or_a_longer_job_are_not_windows_settings(self):
        for text in (
            "เปิดหน้าตั้งค่าของ Discord", "เปิดหน้าตั้งค่าเสียงใน Discord", "เปิดหน้าตั้งค่า Bluetooth ใน Android Studio",
            "เปิดหน้าตั้งค่าเสียงแล้วลดเสียง", "open discord sound settings", "open the app settings", "กดตั้งค่าเสียง",
        ):  # fmt: skip
            self.assertIsNone(desktop_engine.settings_page(text), text)
            plan = command(text, APPS)
            self.assertNotEqual(plan and plan.action, "settings_uri", text)

    def test_opened_is_said_only_after_windows_shows_the_window(self):
        plan, opened = command("เปิดหน้าตั้งค่า Bluetooth", APPS), []
        with patch.object(desktop_control, "bring_front", AsyncMock()), patch.object(desktop_control, "program_window", return_value=7):
            result = asyncio.run(execute(plan, Mock(), open_website=opened.append))
        self.assertEqual((opened, result), (["ms-settings:bluetooth"], ("desktop_opened_result", "Windows Settings (Bluetooth)")))
        with (
            patch.object(desktop_control, "program_window", return_value=None), patch.object(desktop_control, "SETTINGS_WAIT", 0),
            self.assertRaises(DesktopError) as failed,
        ):  # fmt: skip
            asyncio.run(execute(plan, Mock(), open_website=opened.append))
        self.assertEqual(failed.exception.reason, "desktop_launch_unverified")


class RunOnThai(unittest.TestCase):
    def test_an_app_and_its_job_without_a_space_are_not_one_long_app_name(self):
        for text in ("เปิดเครื่องคิดเลขคำนวณ 12 คูณ 12", "เปิดแอปเครื่องคิดเลขคำนวณ12คูณ12", "เปิดเครื่องคิดเลขกด 8 บวก 5"):
            self.assertIsNone(direct_launch(text, APPS), text)
            self.assertEqual(first_launch(text, APPS).target, "Calculator", text)

    def test_a_real_missing_app_is_still_told(self):
        for text in ("เปิดโปรแกรมเครื่องเล่นเพลงเก่า", "เปิด SomeMissingTool", "เปิดโปรแกรม Notepad Vault"):
            self.assertEqual(direct_launch(text, APPS).action, "missing", text)


if __name__ == "__main__":
    unittest.main()
