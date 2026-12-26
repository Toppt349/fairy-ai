import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fairy import apps, arrange, desktop_control
from fairy.apps import App
from fairy.arrange import Rect, Spot
from fairy.desktop_control import Command, DesktopError, command, execute
from fairy.displays import Display
from fairy.freefall import drive

APPS = tuple(
    App(name, name + ".id")
    for name in (
        "Google Chrome", "Spotify", "Discord", "Antigravity IDE", "Camera", "Photos", "Left 4 Dead 2", "Notepad",
    )
)  # fmt: skip
ONE, TWO = Display("1", 0, 0, 1920, 1080, True), Display("2", 1920, 0, 3840, 1080, False)


def places(text):
    """[(name, screen, side)] of a window order, else None."""
    plan = command(text, APPS)
    if plan is None or plan.action != "window" or isinstance(plan.value, str):
        return None
    return [(s.name, s.screen, s.side) for s in plan.value]


class Reading(unittest.TestCase):
    def test_a_window_is_sent_to_a_monitor_or_to_one_half(self):
        chrome, spotify = "Google Chrome", "Spotify"
        for text, wanted in (
            ("ย้ายหน้าต่าง Google Chrome ไปฝั่งซ้ายของหน้าจอ", (chrome, "", "left")),  # Had no answer at all once
            ("กดย้าย Chrome ไปอยู่จอ1", (chrome, 1, "")),
            ("ย้าย Spotify ไปจอสองให้หน่อย", (spotify, 2, "")),
            ("ช่วยย้าย Spotify ไปอีกจอหน่อยครับ", (spotify, "other", "")),
            ("เอาโครมไปไว้จอ 2 ฝั่งขวา", (chrome, 2, "right")),
            ("เอา Chrome ไว้ฝั่งขวาของจอ 2", (chrome, 2, "right")),
            ("ย้าย Chrome จากจอ 1 ไปจอ 2", (chrome, 2, "")),
            ("ย้าย Chrome ไปจอขวา", (chrome, "right", "")),
            ("เปิด Spotify แล้วย้ายไปจอ 2", (spotify, 2, "")),
            ("ดึง Chrome ขึ้นมาไว้จอ 2", (chrome, 2, "")),
            ("เปิด Left 4 Dead 2 ที่จอ 2", ("Left 4 Dead 2", 2, "")),
            ("ย้าย ยูทูบ ไปจอ 2", ("YouTube", 2, "")),
            ("ย้ายหน้าต่างนี้ไปจอ 2", ("", 2, "")),
            ("ย้ายไปจอ 2", ("", 2, "")),
            ("move Spotify to the second monitor", (spotify, 2, "")),
            ("put Chrome on the left half", (chrome, "", "left")),
        ):
            with self.subTest(text=text):
                self.assertEqual(places(text), [wanted])
        self.assertTrue(command("เปิด Chrome บนจอ 2 เต็มจอ", APPS).value[0].full)

    def test_two_programs_share_a_monitor(self):
        both = [("Google Chrome", "", "left"), ("Spotify", "", "right")]
        for text in (
            "แบ่งจอ Chrome กับ Spotify",
            "แบ่งหน้าจอให้โปรแกรม Chrome กับโปรแกรม Spotify หน่อย",
            "แบ่งจอ Chrome ซ้าย Spotify ขวา",
            "เปิด Chrome กับ Spotify คู่กัน",
            "เปิด Chrome และ Spotify คนละครึ่งจอ",
            "เอา Chrome ไว้ฝั่งซ้าย กับ Spotify ไว้ฝั่งขวา",
            "split screen Chrome and Spotify",
        ):
            with self.subTest(text=text):
                self.assertEqual(places(text), both)
        self.assertEqual(places("แบ่งจอ Chrome กับ Spotify ที่จอ 2"), [(n, 2, s) for n, _, s in both])
        self.assertEqual(places("จอ 1 เปิด Chrome จอ 2 เปิด Spotify"), [("Google Chrome", 1, ""), ("Spotify", 2, "")])
        for text in ("แบ่งจอ", "แบ่งจอ 2 โปรแกรม", "แบ่งจอเป็นสองฝั่ง"):
            self.assertEqual(places(text), [("", "", "left"), ("", "", "right")])
        for text in ("แบ่งจอ Chrome", "แบ่งจอ Chrome กับอีกโปรแกรม"):
            self.assertEqual(places(text), [("Google Chrome", "", "left"), ("", "", "right")])

    def test_calling_a_program_up_is_opening_it(self):
        for text in (
            "ดึง Spotify ขึ้นมา",
            "เรียก Spotify ขึ้นมาเป็นหน้าจอหลัก",
            "เอา Spotify ขึ้นมาข้างหน้า",
            "ดึง Spotify ที่พับไว้ขึ้นมา",
            "เปิด Spotify ขึ้นมาหน้าสุด",
            "bring Spotify to the front",
        ):
            with self.subTest(text=text):
                plan = command(text, APPS)
                self.assertEqual((plan, plan.app_id), (Command("launch", "Spotify"), "Spotify.id"))

    def test_other_words_move_no_window(self):
        for text in (
            "เลื่อนกล้องไปทางซ้าย",  # A camera, not the program Camera
            "ย้ายรูปภาพไปทางขวา",
            "วาง logo ชิดซ้าย",
            "ย้าย sidebar ไปทางซ้าย",
            "move the camera to the left",
            "แบ่งจอเล่นเกมกับเพื่อน",
            "แบ่งจอยังไง",
            "ย้าย Chrome ไปจอ 2 ยังไง",
            "ย้าย Chrome ไปจอ 2 แล้วกดเล่น",  # More to do than moving it
            "เปิด Chrome แล้วค้นหาจอ 2",
            "เปิดกล้องขึ้นมา",
            "เอาเรื่องนี้ขึ้นมาคุยต่อ",
            "จอ 2 ไม่ติด",
            "เปิดจอ 2",
            "ย้ายไฟล์ไปจอ 2",
        ):
            with self.subTest(text=text):
                self.assertIsNone(places(text))

    def test_only_opening_a_browser_needs_the_internet(self):
        for text, online in (
            ("ย้าย Chrome ไปจอ 2", False),
            ("เปิด Spotify ที่จอ 2", False),
            ("เปิด Chrome ที่จอ 2", True),
            ("เปิด YouTube ที่จอ 2", True),
            ("ย่อ Chrome", False),
        ):
            with self.subTest(text=text):
                self.assertEqual(command(text, APPS).uses_browser, online)


class Windows:
    """user32 with one window: what it is asked for and how it answers."""

    def __init__(self, rect, state="", least=0, refuses=False):
        self.rect, self.state, self.least, self.refuses = Rect(*rect), state, least, refuses

    def IsIconic(self, _):
        return self.state.startswith("small")

    def IsZoomed(self, _):
        return self.state == "large"

    def ShowWindowAsync(self, _, code):
        self.state = "large" if code == 3 or self.state == "small, large before" else ""

    def SetWindowPos(self, _, _after, left, top, width, height, _flags):
        if self.refuses or self.state:
            return 0
        width = max(width, self.least)
        self.rect = Rect(left, top, left + width, top + height)
        return 1


class Placing(unittest.TestCase):
    def place(self, api, screen, **kwargs):
        with (
            patch.object(apps, "user32", api),
            patch.object(arrange, "outer", lambda _: Rect(api.rect.left, api.rect.top, api.rect.right, api.rect.bottom)),
            patch.object(  # 7 pixels at the left, right and bottom that nobody sees
                arrange, "visible", lambda _: Rect(api.rect.left + 7, api.rect.top, api.rect.right - 7, api.rect.bottom - 7)
            ),
            patch.object(arrange.displays, "work_area", lambda d: (d.left, d.top, d.right, d.bottom - 48)),
            patch.object(arrange.asyncio, "sleep", AsyncMock()),
        ):
            done = asyncio.run(arrange.place(7, screen, [ONE, TWO], **kwargs))
            return done, tuple(arrange.visible(7)), api.state

    def test_a_window_keeps_its_size_and_place_on_the_other_monitor(self):
        self.assertEqual(self.place(Windows((93, 80, 807, 587)), TWO), (True, (2020, 80, 2720, 580), ""))

    def test_a_half_leaves_no_gap_and_the_taskbar_free(self):
        self.assertEqual(self.place(Windows((93, 80, 807, 587)), ONE, side="left"), (True, (0, 0, 960, 1032), ""))
        self.assertEqual(self.place(Windows((93, 80, 807, 587)), TWO, side="right"), (True, (2880, 0, 3840, 1032), ""))

    def test_a_large_window_is_large_again_on_the_other_monitor(self):
        for state in ("large", "small, large before"):
            done, _, now = self.place(Windows((93, 80, 807, 587), state), TWO)
            self.assertEqual((done, now), (True, "large"))
        self.assertEqual(self.place(Windows((93, 80, 807, 587), "large"), ONE, side="left")[2], "")

    def test_a_window_that_cannot_be_so_narrow_stays_on_its_monitor(self):
        done, seen, _ = self.place(Windows((93, 80, 1407, 587), least=1214), ONE, side="right")
        self.assertEqual((done, seen[0], seen[2]), (True, 720, 1920))

    def test_a_window_windows_does_not_move_is_no_success(self):
        self.assertFalse(self.place(Windows((93, 80, 807, 587), refuses=True), TWO)[0])


class Arranging(unittest.TestCase):
    def arrange(self, spots, windows, screens=(ONE, TWO), on=ONE):
        """(names or the error, [(window, monitor, side)], windows brought to the front, programs opened)"""
        moved, front, opened = [], [], []

        async def place(hwnd, screen, _screens, side="", full=False):
            moved.append((hwnd, screen.device, side))
            return True

        async def bring(hwnd):
            front.append(hwnd)
            return True

        async def open_spot(spot):
            opened.append(spot.name)
            windows[spot.name] = 90 + len(opened)

        def find(spot, used):
            return next((h for n, h in windows.items() if h not in used and spot.name in ("", n)), None)

        with (
            patch.object(arrange.displays, "list_displays", return_value=list(screens)),
            patch.object(arrange, "screen_of", return_value=on), patch.object(arrange, "find", find),
            patch.object(arrange, "place", place), patch.object(apps, "bring_front", bring),
            patch.object(apps, "window_title", return_value="Song"), patch.object(arrange, "resizable", bool),
        ):  # fmt: skip
            try:
                result = asyncio.run(arrange.arrange(spots, open_spot))
            except DesktopError as error:
                result = error.reason
        return result, moved, front, opened

    def test_both_halves_are_on_the_monitor_of_the_first_and_both_come_to_the_front(self):
        spots = (Spot("A", side="left"), Spot(side="right"))
        self.assertEqual(
            self.arrange(spots, {"Other": 5, "A": 6}, on=TWO),
            (["A", "Song"], [(6, "2", "left"), (5, "2", "right")], [5, 6], []),
        )

    def test_a_missing_monitor_is_told_before_any_window_moves(self):
        spots = (Spot("A", screen=1), Spot("B", screen=3))
        self.assertEqual(self.arrange(spots, {"A": 5, "B": 6}), ("desktop_no_screen", [], [], []))
        self.assertEqual(self.arrange((Spot("A", screen="other"),), {"A": 5}, [ONE])[0], "desktop_no_screen")

    def test_a_closed_program_is_opened_only_when_the_order_opens_it(self):
        self.assertEqual(self.arrange((Spot("A", screen=2),), {}), ("desktop_no_window", [], [], []))
        self.assertEqual(self.arrange((Spot("A", screen=2, opens=True),), {}), (["A"], [(91, "2", "")], [91], ["A"]))

    def test_the_right_monitor_of_a_single_one_is_its_right_half(self):
        self.assertEqual(self.arrange((Spot("A", screen="right"),), {"A": 5}, [ONE])[1], [(5, "1", "right")])

    def test_the_answer_names_what_was_done(self):
        for text, answer in (
            ("แบ่งจอ Chrome กับ Spotify", ("desktop_window_split", "Google Chrome + Spotify")),
            ("ย้าย Spotify ไปจอ 2", ("desktop_window_moved", "Spotify")),
        ):
            plan, connect = command(text, APPS), Mock(side_effect=AssertionError("no session"))
            with patch.object(arrange, "arrange", AsyncMock(return_value=[s.name for s in plan.value])):
                self.assertEqual(asyncio.run(execute(plan, Mock(), connect=connect)), answer)

    def test_switching_goes_by_the_program_not_by_the_title(self):
        launcher = AsyncMock(return_value="Some song")
        with patch.object(desktop_control.installed, "get", return_value=APPS):
            result = asyncio.run(execute(command("สลับไป Spotify", APPS), Mock(), launcher=launcher))
        self.assertEqual((result, launcher.await_args.args[0].name), (("desktop_window_result", "Spotify"), "Spotify"))

    def test_a_step_of_a_job_asks_no_model_and_stays_offline(self):
        agent = SimpleNamespace(goal="ย้าย Spotify ไปจอ 2", notify=None, drive_options={}, offline=True)
        done = AsyncMock(return_value=("desktop_window_moved", "Spotify"))
        with patch.object(drive, "execute", done), patch.object(desktop_control.installed, "get", return_value=APPS):
            self.assertEqual(asyncio.run(drive.drive(agent)), done.return_value)
            agent.goal = "เปิด Chrome ที่จอ 2"
            with self.assertRaises(DesktopError) as err:
                asyncio.run(drive.drive(agent))
        self.assertEqual((err.exception.reason, done.await_count), ("desktop_offline_browser", 1))


if __name__ == "__main__":
    unittest.main()
