"""Browser tabs: a new one, closing one, and opening a link in a new one with the middle mouse button."""

import unittest
from contextlib import asynccontextmanager
from itertools import count
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fairy import desktop_shortcuts, uia
from fairy.apps import App
from fairy.desktop_control import LEAD, POLITE, Command, DesktopError, command, ordered
from fairy.freefall import drive as d
from fairy.freefall import steps, tabs

APPS = (App("Google Chrome", "Chrome"), App("Notepad", "notepad"), App("Spotify", "spotify"))
PAGE = [(0, 100, 800, 600)]


class WordTests(unittest.TestCase):
    def test_orders_for_a_new_tab_and_for_closing_one(self):
        for words, plan, browser in (
            ("กดหน้าเปิดแท็บใหม่", Command("shortcut", "ctrl+t"), ""),
            ("เปิดหน้าแท็บใหม่ให้หน่อย", Command("shortcut", "ctrl+t"), ""),
            ("กดปุ่มแท็บใหม่", Command("shortcut", "ctrl+t"), ""),
            ("เปิดแท็บใหม่ใน Chrome", Command("shortcut", "ctrl+t"), "google chrome"),
            ("click the new tab button", Command("shortcut", "ctrl+t"), ""),
            ("ลบแท็บนี้ทิ้งให้หน่อย", Command("shortcut", "ctrl+w"), ""),
            ("ปิดแท็บนี้ทิ้งไปเลย", Command("shortcut", "ctrl+w"), ""),
            ("เอาแท็บนี้ออก", Command("shortcut", "ctrl+w"), ""),
            ("ลบแท็บ YouTube ทิ้งให้หน่อย", Command("tab", "YouTube"), ""),
            ("ปิดแท็บ “ข่าววันนี้”", Command("tab", "ข่าววันนี้"), ""),
            ("ปิดแท็บที่ 2", Command("tab", "ที่ 2"), ""),
            ("close the YouTube tab", Command("tab", "YouTube"), ""),
        ):
            with self.subTest(words):
                found = command(words, APPS)
                self.assertEqual((found, found.app_id, found.opens_app), (plan, browser, False))
        self.assertTrue(ordered("ลบแท็บนี้แล้วเปิดแท็บใหม่"))

    def test_what_only_sounds_like_a_tab_order(self):
        for words in (
            "ปิดแท็บอื่นทั้งหมด", "ปิดทุกแท็บ", "ปิดแท็บสองแท็บ", "ปิดแท็บยังไง", "ปิดแท็บไม่ได้", "ปิดแท็บเล็ต", "ปิดแถบงาน",
            "ลบแถบด้านข้าง", "เปิดแท็บเล็ต", "เปิดแท็บเพลง", "close all tabs", "close the other tab", "open a tab for dinner", "วางใน Chrome",
        ):
            with self.subTest(words):
                found = command(words, APPS)
                self.assertTrue(found is None or found.action not in ("tab", "shortcut"), found)

    def test_what_goes_into_a_new_tab(self):
        for words, wanted in (
            ("เปิดวิดีโอในหน้าแท็บใหม่หน้าวิดีโอนี้ในหน้าแท็บใหม่ให้หน่อย", ("", "วิดีโอหน้าวิดีโอนี้")),  # The user's own words
            ("ช่วยเปิดคลิปที่ 2 แท็บใหม่", ("", "คลิปที่ 2")),
            ("ดูวิดีโอถัดไปในแท็บอื่น", ("", "วิดีโอถัดไป")),
            ("กด “Cat แล้ว dog” ในแท็บใหม่", ("", "“Cat แล้ว dog”")),
            ("เปิดวิดีโอวิธีเปิดร้านแล้วขายดีในแท็บใหม่", ("", "วิดีโอวิธีเปิดร้านแล้วขายดี")),
            ("กดช่อง Music แล้วเปิดวิดีโอแรกในแท็บใหม่", ("กดช่อง Music แล้ว", "วิดีโอแรก")),
            ("คลิกกลางที่วิดีโอแรก", ("", "วิดีโอแรก")),
            ("ใช้เมาส์คลิกกลางที่วิดีโอที่สอง", ("", "วิดีโอที่สอง")),
            ("open this link in another tab", ("", "this link")),
            ("คลิกตรงกลางหน้าจอ", None),
            ("กดเมาส์ตรงกลางจอ", None),
            ("กดปุ่มตรงกลางที่เขียนว่า Play", None),
            ("เปิดแท็บใหม่", None),
            ("พิมพ์คำว่าแมวในแท็บใหม่", None),
        ):
            with self.subTest(words):
                self.assertEqual(steps.in_new_tab(POLITE.sub("", LEAD.sub("", words))), wanted)
        for words, this in (("วิดีโอหน้าวิดีโอนี้", True), ("this link", True), ("วิดีโอแรก", False), ("วิดีโอเพลงนี้ดัง", False)):
            self.assertEqual(bool(steps.THIS.fullmatch(words)), this, words)

    def test_pages_that_bring_their_own_tab(self):
        for words, target, address in (
            ("เข้า YouTube", "YouTube", "youtube.com/"), ("ไปที่ google.com", "Google", "google.com/"),
            ("ค้นหาแมวใน YouTube", "YouTube", "search_query=%E0"), ("ค้นหา cats in the house", "Google: cats in the house", "q=cats+in+the+house"),
        ):
            page = tabs.new_page(words)
            self.assertEqual((page.action, page.target), ("website", target), words)
            self.assertIn(address, page.value)
        for words in ("กดปุ่ม OK", "พิมพ์ว่า สวัสดี", "เปิด วิดีโอแรก", "เปิด Notepad"):
            self.assertIsNone(tabs.new_page(words), words)

    def test_a_tab_by_name_or_number(self):
        strip = [(name, (n, 0, n + 1, 9)) for n, name in enumerate(("Cat - YouTube", "ข่าว - ไทยรัฐ", "Dog - YouTube", "GitHub"))]
        for name, places in (("ยูทูป", [0, 2]), ("cat", [0]), ("ไทยรัฐ", [1]), ("ที่ 2", [1]), ("แรก", [0]), ("สุดท้าย", [3]), ("ที่ 9", []), ("Gmail", [])):
            self.assertEqual([box[0] for _, box in tabs.matching(strip, name)], places, name)


def node(kind, name="", box=(0, 0, 9, 9), *children):
    left, top, right, bottom = box
    return SimpleNamespace(
        ControlTypeName=kind, Name=name, GetChildren=lambda: list(children),
        BoundingRectangle=SimpleNamespace(left=left, top=top, right=right, bottom=bottom),
    )


class BrowserTests(unittest.IsolatedAsyncioTestCase):
    """The keys, the clicks and what the browser says afterwards, with no real window."""

    def setUp(self):
        self.open = [("Cat - YouTube", (0, 0, 90, 30)), ("ข่าว", (90, 0, 180, 30))]
        self.sent, self.answers = [], True
        self.front, self.windows = 5, {5: ("Fairy", r"C:\python.exe"), 7: ("Song", r"C:\Spotify.exe"), 17: ("Cat", r"C:\chrome.exe")}
        self.link, self.pointer, self.under = "Dog video", (300, 300), 17

        async def call(tool, **args):
            self.sent.append((tool, *args.values()))
            if not self.answers or args.get("shortcut") == "ctrl+l":
                return
            if args.get("loc") and args["loc"][1] < 30:
                self.open = [tab for tab in self.open if not tab[1][0] <= args["loc"][0] < tab[1][2]]
            else:
                self.open.append(("New", (180, 0, 270, 30)))

        async def front(hwnd):
            self.front = hwnd
            return True

        self.session = SimpleNamespace(
            target=None, check=Mock(), call=call, status=AsyncMock(),
            reader=SimpleNamespace(tabs=AsyncMock(side_effect=lambda hwnd: (list(self.open), PAGE)), link_at=AsyncMock(side_effect=lambda x, y: self.link)),
        )
        for name, value in (
            ("foreground", lambda: self.front), ("app_windows", lambda: self.windows), ("bring_front", front),
            ("window_pid", lambda hwnd: hwnd), ("process_path", lambda pid: self.windows.get(pid, ("", ""))[1]),
            ("program_window", lambda app: next((h for h, (_, path) in self.windows.items() if app.name.split()[-1] in path), None)),
        ):
            self.enterContext(patch.object(d.apps, name, value))
        self.enterContext(patch.object(desktop_shortcuts.os, "getpid", return_value=5))
        self.enterContext(patch.object(tabs, "point_hits_window", lambda hwnd, x, y: y < 60 or hwnd == self.under))
        self.enterContext(patch.object(tabs, "pointer", lambda: self.pointer))
        self.enterContext(patch.object(tabs.normal_close, "window_exists", return_value=True))
        self.enterContext(patch.object(tabs.asyncio, "sleep", AsyncMock()))

    async def test_a_typed_order_goes_to_the_browser_not_to_fairys_own_window(self):
        for front, keys, name, ends in (
            (5, "ctrl+t", "", 17), (5, "ctrl+w", "", 17), (7, "ctrl+t", "", 17), (7, "ctrl+t", "google chrome", 17),
            (7, "ctrl+w", "", 7),  # "This tab" is never one of a browser behind the program in use
            (17, "ctrl+w", "", 17), (5, "win+left", "", 5),
        ):
            with self.subTest(front=front, keys=keys):
                self.front = front
                await desktop_shortcuts.face(keys, name)
                self.assertEqual(self.front, ends)
        self.windows[7] = ("a.txt", r"C:\Notepad.exe")  # It has tabs of its own
        self.front = 7
        await desktop_shortcuts.face("ctrl+t")
        self.assertEqual(self.front, 7)
        del self.windows[17]
        self.front = 5
        with self.assertRaises(DesktopError):
            await desktop_shortcuts.face("ctrl+t")

    async def test_closes_the_one_tab_with_that_name(self):
        self.assertEqual(await tabs.close(self.session, "ยูทูป", Mock()), ("desktop_tab_closed", "Cat - YouTube"))
        self.assertEqual((self.sent, self.front), ([("Click", [30, 15], "middle")], 17))
        self.assertEqual([name for name, _ in self.open], ["ข่าว"])

    async def test_closes_nothing_when_the_name_fits_none_or_several(self):
        self.open.append(("Dog - YouTube", (180, 0, 270, 30)))
        for name, reason, told in (("YouTube", "desktop_tab_several", "- Cat - YouTube\n- Dog - YouTube"), ("Gmail", "desktop_tab_none", "Gmail")):
            with self.assertRaises(DesktopError) as error:
                await tabs.close(self.session, name, Mock())
            self.assertEqual((error.exception.reason, error.exception.value), (reason, told))
        self.assertFalse(self.sent)

    async def test_says_when_the_page_does_not_let_go(self):
        self.answers = False
        with self.assertRaises(DesktopError) as error:
            await tabs.close(self.session, "ข่าว", Mock())
        self.assertEqual((error.exception.reason, len(self.sent)), ("desktop_tab_stays", 1))
        with patch.object(tabs.normal_close, "window_exists", return_value=False):  # The last tab takes the window with it
            self.assertEqual((await tabs.close(self.session, "ข่าว", Mock()))[0], "desktop_tab_closed")

    async def test_an_unreadable_browser_is_not_taken_for_a_closed_tab(self):
        self.session.reader.tabs = AsyncMock(return_value=([], []))
        self.assertIsNone(await tabs.changed(self.session, 17, 0, 1))
        self.assertFalse(await tabs.changed(self.session, 17, 3, -1))

    async def test_this_video_is_the_link_under_the_mouse(self):
        self.front = 17
        self.assertEqual(await tabs.open_this(self.session, Mock()), ("desktop_tab_opened", "Dog video"))
        self.assertEqual(self.sent, [("Click", [300, 300], "middle")])

    async def test_without_a_link_under_the_mouse_the_page_opens_once_more(self):
        for link, under in ((None, 17), ("Whatever lies behind Fairy", 5)):  # A typed order has the mouse on Fairy
            self.sent, self.front, self.link, self.under = [], 5, link, under
            self.assertEqual(await tabs.open_this(self.session, Mock()), ("desktop_tab_copied", ""))
            self.assertEqual((self.sent, self.front), ([("Shortcut", "ctrl+l"), ("Shortcut", "alt+enter")], 17))

    async def test_no_new_tab_is_told(self):
        self.front, self.answers = 17, False
        with self.assertRaises(DesktopError) as error:
            await tabs.open_this(self.session, Mock())
        self.assertEqual(error.exception.reason, "desktop_tab_not_opened")

    def test_tabs_that_a_page_draws_do_not_count(self):
        tree = node(
            "WindowControl", "", (0, 0, 800, 600),
            node("DocumentControl", "Page", PAGE[0], node("TabItemControl", "Videos", (10, 110, 90, 140))),
            node("DocumentControl", "Hidden", (0, 0, 0, 0)),
            node("PaneControl", "", (0, 0, 800, 40), node("TabItemControl", "B", (90, 0, 180, 30)), node("TabItemControl", "A", (0, 0, 90, 30))),
        )
        with patch.object(uia._Cached, "read", return_value=tree):
            self.assertEqual(uia.Internal(Mock())._tabs(17), ([("A", (0, 0, 90, 30)), ("B", (90, 0, 180, 30))], PAGE))

    def agent(self, goal, **more):
        @asynccontextmanager
        async def connect():
            yield self.session

        return SimpleNamespace(goal=goal, notify=Mock(), connect=connect, cursor=None, offline=False, **more)

    async def test_what_follows_a_tab_order_goes_on_from_there(self):
        ran = []

        async def execute(plan, *_, **__):
            ran.append((plan.action, plan.target))
            return "done", plan.target

        async def one(agent, going=None):
            ran.append(agent.goal)
            return "drove", agent.goal

        pages = count()  # The title changes with every page, else each visit waits for it
        with (
            patch.object(d, "execute", execute), patch.object(d, "drive_one", one), patch.object(d, "leading_app", return_value=None),
            patch.object(d.apps, "window_title", side_effect=lambda hwnd: f"({next(pages)}) YouTube - Google Chrome"), patch.object(d.asyncio, "sleep", AsyncMock()),
        ):
            for goal, expected in (
                ("เปิดแท็บใหม่แล้วเข้า YouTube", [("website", "YouTube")]),  # It brings its own tab: no empty one is left behind
                ("เปิด YouTube ในแท็บใหม่", [("website", "YouTube")]),
                ("เปิด YouTube แท็บใหม่", [("website", "YouTube")]),
                ("เปิด YouTube หน้าแท็บใหม่", [("website", "YouTube")]),
                ("เปิดแท็บใหม่ YouTube", [("website", "YouTube")]),
                ("เปิดรูปแมวแท็บใหม่", ["เปิดรูปแมวแท็บใหม่"]),  # No site by that name
                ("เปิด YouTube แล้วค้นหาแมว แล้วกดเล่นวิดีโอที่สอง", [("website", "YouTube"), "กดเล่นวิดีโอที่สอง"]),
                ("เปิด YouTube ใน Chrome แล้วค้นหาคำว่า แมว และกดเล่น", [("play", "แมว")]),
                ("เปิด YouTube แล้วกดเล่นคลิปที่สาม", ["กดเล่นคลิปที่สาม"]),  # It is open already
                ("ค้นหาแมวใน YouTube ในแท็บใหม่", [("website", "YouTube")]),
                ("เปิดแท็บใหม่แล้วเข้า YouTube แล้วกดวิดีโอแรก", [("website", "YouTube"), "กดวิดีโอแรก"]),
                ("ลบแท็บนี้แล้วกดปุ่ม OK", [("shortcut", "ctrl+w"), "กดปุ่ม OK"]),
                ("ปิดแท็บ YouTube แล้วเปิดแท็บใหม่", [("tab", "YouTube"), "เปิดแท็บใหม่"]),
                ("กดปุ่ม OK แล้วปิดแท็บนี้", ["กดปุ่ม OK แล้วปิดแท็บนี้"]),
            ):
                ran.clear()
                agent = self.agent(goal)
                await d.drive(agent)
                self.assertEqual((ran, agent.goal, agent.new_tab), (expected, goal, False), goal)
            ran.clear()
            for goal in ("เปิด YouTube ในแท็บใหม่", "เปิด YouTube แท็บใหม่", "เปิด YouTube แล้วค้นหาแมว แล้วกดเล่น", "ปิดแท็บ YouTube แล้วกดปุ่ม OK", "เปิดวิดีโอนี้ในแท็บใหม่"):
                with self.assertRaises(DesktopError) as error:
                    await d.drive(SimpleNamespace(**{**vars(self.agent(goal)), "offline": True}))
                self.assertEqual((error.exception.reason, ran), ("desktop_offline_browser", []), goal)
        self.assertTrue(Command("tab", "YouTube").uses_browser)


if __name__ == "__main__":
    unittest.main()
