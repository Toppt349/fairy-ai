import asyncio
import os
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from urllib.parse import quote_plus

from fairy.apps import App
from fairy.desktop_control import (
    Command,
    ControlError,
    DesktopError,
    command,
    execute,
    focused_window,
    initial_control,
    start_menu_names,
    target_coordinate,
)

SNAPSHOT = """Focused Window:
Name                          Depth  Status     Width  Height  Handle
---------------------------  ------  -------  -------  ------  ------
Untitled - Notepad                5  Normal       900     620  120003

Opened Windows:

UI Tree:
    desktop
    ├── window "Untitled - Notepad"
    │   ├── (400,300) document "Text editor"  [focused]
    │   ├── (120,132) menu item "View"  [action: click]
    └── window "Unrelated"
        └── (70,42) menu item "View" [action: click]
"""


def content(text):
    return {"content": [{"type": "text", "text": text}], "isError": False}


async def start_menu():
    return {"notepad", "calculator", "google chrome", "paint", "microsoft store"}


# A fixed Start menu, so routing does not depend on the apps installed on the test machine.
INSTALLED = (
    App("Notepad", "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"),
    App("Calculator", "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"),
    App("Google Chrome", "Chrome"),
    App("Paint", "Microsoft.Paint_8wekyb3d8bbwe!App"),
    App("Microsoft Store", "Microsoft.WindowsStore_8wekyb3d8bbwe!App"),
    App("Spotify", "SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify"),
    App("Discord", "com.squirrel.Discord.Discord"),
    App("LM Studio", "ai.elementlabs.lmstudio"),
    App("Roblox Studio", r"C:\Roblox\RobloxStudioBeta.exe"),
    App("Python 3.12 (64-bit)", r"C:\Python312\python.exe"),
    App("Python 3.12 Manuals (64-bit)", r"C:\Python312\Doc\index.html"),
)


def plan(text):
    return command(text, INSTALLED)


class DesktopControlTests(unittest.IsolatedAsyncioTestCase):
    def test_route_is_deterministic_and_targets_are_bounded(self):
        self.assertEqual(
            plan("Fairy เปิด Notepad แล้วพิมพ์สวัสดีมาสเตอร์"),
            Command("launch", "Notepad", "สวัสดีมาสเตอร์"),
        )
        self.assertEqual(plan("open Chrome"), Command("launch", "Google Chrome"))
        self.assertEqual(plan("แฟรี่ช่วยเปิดแอปโน๊ตแพดให้หน่อยครับ"), Command("launch", "Notepad"))
        self.assertEqual(plan("เปิดโครมได้ไหม?"), Command("launch", "Google Chrome"))
        self.assertEqual(plan("คลิกปุ่มลบ"), Command("agent", "คลิกปุ่มลบ"))
        self.assertEqual(plan("open Notepad and type notes"), Command("launch", "Notepad", "notes"))
        self.assertIsNone(plan("How can I open an app?"))
        self.assertIsNone(plan("Translate the word click"))
        self.assertEqual(plan("แฟรี่ช่วยดูหน้าจอให้หน่อยค่ะ"), Command("screen"))
        self.assertEqual(plan("ควบคุมหน้าจอได้ไหม?"), Command("status"))
        self.assertEqual(focused_window(SNAPSHOT), "Untitled - Notepad")

    def test_any_installed_app_from_real_spoken_requests(self):
        # Requests the user really made, including speech-to-text spelling slips.
        # "maybe" = not a known command; the chat model decides whether it is a request or chat.
        cases = {
            "Open notepad.": Command("launch", "Notepad"),
            "เปิดโน้ตแพท": Command("launch", "Notepad"),
            "กดเปิดโน้ตแพดพิมพ์ว่าสวัสดี": Command("launch", "Notepad", "สวัสดี"),
            "ช่วยเปิด google chrome และค้นหาเพลงใหม่ให้ที": Command("search", "Google Chrome", "เพลงใหม่"),
            "เปิดกูเกิลโคลมค้นหาเพลงไม่เคย": Command("search", "Google Chrome", "เพลงไม่เคย"),
            "open Spotify please": Command("launch", "Spotify"),
            "เปิดดิสคอร์ดให้หน่อย": Command("launch", "Discord"),
            "start lm studio": Command("launch", "LM Studio"),
            "run python": Command("launch", "Python 3.12 (64-bit)"),
            "spotfy": None,
            "open spotfy": Command("launch", "Spotify"),
            "เปิด studio": Command("choose", "studio", ("LM Studio", "Roblox Studio")),
            "เปิดโปรแกรม photoshop": Command("missing", "photoshop"),
            "open Edge": Command("missing", "Edge"),
            "เปิด Spotify แล้วพิมพ์ hello": Command("unsupported"),
            "สลับไปโครม": Command("switch", "Google Chrome"),
            "open source คืออะไร": None,
            "เปิดเผยข้อมูลส่วนตัวไหม": Command("maybe", "เปิดเผยข้อมูลส่วนตัวไหม"),
            "เปิดใจ": Command("maybe", "เปิดใจ"),
            "เปิดเพลง": Command("agent", "เปิดเพลง"),
            "เปิดแอปได้ยังไง": None,
            "อยากฟังเพลงเศร้า ๆ หน่อย": Command("maybe", "อยากฟังเพลงเศร้า ๆ หน่อย"),
            "ช่วยดูโค้ดนี้ให้หน่อยว่าผิดตรงไหน": Command("maybe", "ดูโค้ดนี้ให้หน่อยว่าผิดตรงไหน"),
            "ช่วยอธิบายว่า API คืออะไรหน่อย": None,
            "ขอบคุณมากนะ": None,
            "ช่วยแนะนำร้านกาแฟหน่อย": None,
            "ช่วยดู API ของ Python": Command("maybe", "ดู API ของ Python"),
            "ปรับโค้ด Python ให้หน่อย": Command("maybe", "ปรับโค้ด Python ให้หน่อย"),
            "คุมจอ: ปรับเสียงให้ดังขึ้น": Command("agent", "ปรับเสียงให้ดังขึ้น"),
            "กดเปิดช่อง Mister Beat ใน YouTube": Command("agent", "กดเปิดช่อง Mister Beat ใน YouTube"),
        }
        for text, expected in cases.items():
            with self.subTest(text):
                self.assertEqual(plan(text), expected)
        self.assertEqual(plan("open Spotify").app_id, INSTALLED[5].app_id)
        self.assertTrue(plan("เปิด Chrome ค้นหา lofi").opens_app)
        self.assertFalse(plan("เปิด Notepad แล้วพิมพ์ x").opens_app)
        self.assertEqual(target_coordinate(SNAPSHOT, {"view"}), [120, 132])

    @staticmethod
    def notepad(history, *, shortcut_error=None):
        class Desktop:
            async def status(self):
                history.append(("health", {}))

            async def call(self, tool, **args):
                history.append((tool, args))
                if tool == "Snapshot":
                    return content(SNAPSHOT)
                if (
                    tool == "Shortcut"
                    and shortcut_error
                    and sum(name == "Shortcut" for name, _ in history) == 1
                ):
                    raise shortcut_error
                return content("Notepad launched." if tool == "App" else "OK")

        @asynccontextmanager
        async def connect():
            yield Desktop()

        return connect

    @staticmethod
    def editor(*states, settled=True):
        seen = []
        if settled:
            states = states[:1] + states  # The tabs are read until two readings agree

        async def read(handle):
            seen.append(handle)
            tabs, texts = states[len(seen) - 1]
            return {"notepad": True, "foreground": True, "tabs": tabs, "texts": texts}

        return read, seen

    async def test_notepad_multistep_bypasses_model_and_verifies(self):
        history, progress = [], []
        read, handles = self.editor((3, ["earlier"]), (4, [""]), (4, ["สวัสดีมาสเตอร์"]))
        outcome = await execute(
            plan("เปิด Notepad แล้วพิมพ์สวัสดีมาสเตอร์"),
            progress.append,
            connect=self.notepad(history),
            apps=start_menu,
            read_editor=read,
        )
        self.assertEqual(outcome, ("desktop_type_result", "Notepad"))
        self.assertIn(("App", {"mode": "launch", "name": "notepad"}), history)
        self.assertIn(("Shortcut", {"shortcut": "Ctrl+t"}), history)
        self.assertIn(("Type", {"text": "สวัสดีมาสเตอร์", "loc": [400, 300]}), history)
        self.assertEqual(history[0][0], "health")
        self.assertNotIn("WaitFor", [tool for tool, _ in history])
        self.assertEqual(handles, [120003] * 4)
        self.assertIn("desktop_verifying", progress)

    async def test_a_notepad_that_is_still_loading_its_tabs_is_waited_for(self):
        read, _ = self.editor((1, [""]), (3, ["old"]), (3, ["old"]), (4, [""]), (4, ["x"]), settled=False)
        outcome = await execute(
            plan("เปิด Notepad แล้วพิมพ์ x"), lambda _: None, connect=self.notepad([]), apps=start_menu, read_editor=read
        )
        self.assertEqual(outcome, ("desktop_type_result", "Notepad"))

    async def test_interrupted_notepad_shortcut_is_never_replayed(self):
        history = []
        read, _ = self.editor((3, ["earlier"]))
        with self.assertRaises(ControlError):
            await execute(
                plan("เปิด Notepad แล้วพิมพ์ test"),
                lambda _: None,
                connect=self.notepad(history, shortcut_error=ControlError("desktop_takeover")),
                apps=start_menu,
                read_editor=read,
            )
        self.assertEqual([name for name, _ in history].count("Shortcut"), 1)
        self.assertNotIn("Type", [name for name, _ in history])

    async def test_first_input_waits_for_reported_idle_but_status_query_returns_promptly(self):
        busy = ControlError("desktop_takeover", waiting_for_idle=True)
        mcp = SimpleNamespace(status=AsyncMock(side_effect=[busy, None]))
        steps = []
        await initial_control(mcp, steps.append, wait=True)
        self.assertEqual(steps, ["desktop_wait_idle"])
        self.assertEqual(mcp.status.await_count, 2)
        mcp.status = AsyncMock(side_effect=busy)
        with self.assertRaises(ControlError):
            await initial_control(mcp, steps.append, wait=False)
        mcp.status.assert_awaited_once()

    async def test_notepad_typing_needs_a_fresh_tab_and_exact_editor_text(self):
        # Text elsewhere on screen, such as Fairy's own chat bubble, must not count as success.
        cases = {
            "no new tab": ((3, [""]), (3, [""])),
            "tab not empty": ((3, [""]), (4, ["old"])),
            "text missing": ((3, [""]), (4, [""]), (4, [""])),
            "text altered": ((3, [""]), (4, [""]), (4, ["สวัสดีมาสเต"])),
        }
        for name, states in cases.items():
            with self.subTest(name):
                history = []
                read, _ = self.editor(*states)
                with self.assertRaises(DesktopError) as err:
                    await execute(
                        plan("เปิด Notepad แล้วพิมพ์สวัสดีมาสเตอร์"),
                        lambda _: None,
                        connect=self.notepad(history),
                        apps=start_menu,
                        read_editor=read,
                    )
                self.assertEqual(err.exception.reason, "desktop_unverified")
                typed = [tool for tool, _ in history].count("Type")
                self.assertEqual(typed, int(len(states) == 3))

    async def test_user_takeover_blocks_actions(self):
        mcp = SimpleNamespace()
        mcp.status = AsyncMock(side_effect=DesktopError("desktop_takeover"))
        mcp.call = AsyncMock()

        @asynccontextmanager
        async def connect():
            yield mcp

        with self.assertRaises(DesktopError):
            await execute(plan("คลิกปุ่ม View"), lambda _: None, connect=connect)
        mcp.call.assert_not_called()

    async def test_resume_rechecks_that_target_is_unchanged(self):
        changed = SNAPSHOT.replace("Untitled - Notepad", "Other - Notepad")
        mcp = SimpleNamespace()
        mcp.status = AsyncMock()
        mcp.call = AsyncMock(side_effect=[content(SNAPSHOT), content(changed)])

        @asynccontextmanager
        async def connect():
            yield mcp

        async def resumed(session):
            self.assertIs(session, mcp)
            return True

        with self.assertRaises(DesktopError) as err:
            await execute(plan("คลิกปุ่ม View"), lambda _: None, connect=connect, pause=resumed)
        self.assertEqual(err.exception.reason, "desktop_resume_check")
        self.assertEqual(
            [call.args[0] for call in mcp.call.await_args_list], ["Snapshot", "Snapshot"]
        )

    async def test_cancel_leaves_lease_context_and_does_not_send_action(self):
        entered, closed = asyncio.Event(), asyncio.Event()

        class Desktop:
            async def status(self, **kwargs):
                entered.set()
                await asyncio.Event().wait()

            call = AsyncMock()

        desktop = Desktop()

        @asynccontextmanager
        async def connect():
            try:
                yield desktop
            finally:
                closed.set()

        task = asyncio.create_task(execute(plan("คลิกปุ่ม View"), lambda _: None, connect=connect))
        await asyncio.wait_for(entered.wait(), 1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(closed.is_set())
        desktop.call.assert_not_called()

    @staticmethod
    def unused():
        @asynccontextmanager
        async def connect():
            raise AssertionError("opening an app must not start Windows-MCP")
            yield

        return connect

    async def test_open_app_uses_start_menu_id_and_checks_for_a_window(self):
        opened = []

        async def launcher(app, *, url=None, query=None):
            opened.append((app, url, query))
            return {"Spotify": "Spotify Premium", "Google Chrome": "lofi - Google Search"}.get(
                app.name
            )

        run = lambda text: execute(  # noqa: E731
            plan(text), lambda _: None, connect=self.unused(), launcher=launcher
        )
        self.assertEqual(await run("เปิด Spotify"), ("desktop_opened_result", "Spotify"))
        self.assertEqual(opened[-1], (INSTALLED[5], None, None))
        self.assertEqual(await run("เปิด Chrome ค้นหา lofi"), ("desktop_search_result", "lofi"))
        self.assertEqual(opened[-1], (INSTALLED[2], "https://www.google.com/search?q=lofi", "lofi"))
        # A search in an app that is not a browser only opens the app, and says so.
        self.assertEqual(
            await run("เปิด Spotify ค้นหา lofi"), ("desktop_opened_no_search", "Spotify")
        )
        self.assertEqual(opened[-1], (INSTALLED[5], None, None))
        # No window appearing is reported, never claimed as success.
        with self.assertRaises(DesktopError) as err:
            await run("เปิด Discord")
        self.assertEqual(
            (err.exception.reason, err.exception.value), ("desktop_launch_unverified", "Discord")
        )

    async def test_website_shortcuts_open_directly_without_windows_mcp(self):
        cases = (
            ("เปิดยูทูป", "YouTube", "https://www.youtube.com/"),
            ("แฟรี่ช่วยเปิดเว็บยูทูบให้หน่อย", "YouTube", "https://www.youtube.com/"),
            ("open Gmail", "Gmail", "https://mail.google.com/"),
            (
                "เปิดยูทูปแล้วค้นหา lofi beats",
                "YouTube",
                "https://www.youtube.com/results?search_query=lofi+beats",
            ),
            ("เปิด https://example.org/about", "example.org", "https://example.org/about"),
        )
        for prompt, name, url in cases:
            with self.subTest(prompt=prompt):
                sent = []
                command = plan(prompt)
                self.assertTrue(command.opens_app and command.uses_browser)
                result = await execute(
                    command, lambda _: None, connect=self.unused(), open_website=sent.append
                )
                self.assertEqual(result, ("desktop_website_result", name))
                self.assertEqual(sent, [url])
        self.assertEqual(plan("เปิด file:///C:/Windows/test.txt"), Command("unsupported"))
        self.assertEqual(plan("เปิด https://127.0.0.1/"), Command("unsupported"))
        self.assertIsNone(plan("YouTube คืออะไร"))

    async def test_a_search_with_more_to_do_on_the_page_keeps_both_parts(self):
        """The search was lost, and "Play" was pressed on whatever page was open."""
        for prompt, action, target, browser in (
            ("เปิด YouTube ใน Chrome แล้วค้นหาคำว่า รีวิวหูฟัง EP 10 และกดเล่น", "play", "รีวิวหูฟัง EP 10", "google chrome"),
            ("เปิด YouTube แล้วค้นหาแมว แล้วกดวิดีโอแรก", "play", "แมว", ""),
            ("เปิด YouTube แล้วค้นหา “รักแล้วกดไลก์” แล้วกดเล่น", "play", "รักแล้วกดไลก์", ""),
            ("open YouTube and search for lofi beats and play it", "play", "lofi beats", ""),
            ("ค้นหาแมวใน YouTube แล้วกดเล่น", "play", "แมว", ""),
            ("เข้า YouTube แล้วค้นหาแมว แล้วกดเล่น", "play", "แมว", ""),
        ):
            command = plan(prompt)
            self.assertEqual((command.action, command.target, command.app_id), (action, target, browser), prompt)
        for prompt in (
            "เปิด YouTube แล้วค้นหาแมวแล้วกดเล่นวิดีโอที่สอง", "เปิด YouTube แล้วค้นหาแมว แล้วเลื่อนลง", "เปิด YouTube แล้วค้นหาแมว แล้วกดเลย",
            "เปิด Spotify แล้วค้นหา sunflower แล้วกดเล่น", "ค้นหาแมวใน Google แล้วกดเล่น",
        ):
            self.assertEqual(plan(prompt).action, "agent", prompt)
        for prompt, query in (("เปิด YouTube ใน Chrome แล้วค้นหาแมว", "แมว"), ("เปิด YouTube ค้นหาวิธีทำขนมและเปิดร้าน", "วิธีทำขนมและเปิดร้าน"),
                              ("เปิด YouTube ค้นหาคนเล่นเกมแล้วกดดัน", "คนเล่นเกมแล้วกดดัน")):  # Part of the title
            command = plan(prompt)
            self.assertEqual((command.action, command.value), ("website", "https://www.youtube.com/results?search_query=" + quote_plus(query)), prompt)

    async def test_a_song_plays_in_the_browser_that_was_named(self):
        asked = []

        async def launcher(app, url=None, query=None):
            asked.append((app.name, url))
            return "Cats - YouTube - Google Chrome"

        address = "https://www.youtube.com/watch?v=abcdefghijk"
        with patch("fairy.play_media.find", return_value=(address, "Cats")):
            result = await execute(Command("play", "แมว", app_id="google chrome"), lambda _: None, connect=self.unused(), launcher=launcher)
        self.assertEqual((result, asked), (("desktop_play_result", "Cats"), [("google chrome", address)]))

    async def test_a_site_opens_in_the_browser_that_was_named(self):
        for prompt, name, browser in (
            ("เปิด YouTube บน Chrome.", "YouTube", "google chrome"),
            ("เปิดยูทูปในโครมหน่อย", "YouTube", "google chrome"),
            ("open GitHub in Edge", "GitHub", "microsoft edge"),
            ("เปิด YouTube ในเบราว์เซอร์", "YouTube", ""),
        ):
            command = plan(prompt)
            self.assertEqual((command.action, command.target, command.app_id), ("website", name, browser), prompt)
        for prompt in ("เปิด YouTube บน Spotify", "เปิด YouTube ในมือถือ"):
            self.assertNotEqual(getattr(plan(prompt), "action", None), "website", prompt)
        command, asked = plan("เปิด YouTube บน Chrome"), []

        async def launcher(app, url=None, query=None):
            asked.append((app.name, url, query))
            return shown

        shown = "YouTube - Google Chrome"
        result = await execute(command, lambda _: None, connect=self.unused(), launcher=launcher)
        self.assertEqual(result, ("desktop_opened_result", "YouTube (Google Chrome)"))
        self.assertEqual(asked, [("google chrome", "https://www.youtube.com/", "YouTube")])
        shown = None
        with self.assertRaises(DesktopError) as err:
            await execute(command, lambda _: None, connect=self.unused(), launcher=launcher)
        self.assertEqual(err.exception.reason, "desktop_launch_unverified")

    async def test_missing_or_ambiguous_names_open_nothing(self):
        async def launcher(*args, **kwargs):
            raise AssertionError("nothing should open")

        for text, reason, value in (
            ("open Edge", "desktop_app_not_found", "Edge"),
            ("เปิดโปรแกรม photoshop", "desktop_app_not_found", "photoshop"),
            ("เปิด studio", "desktop_app_choices", "LM Studio, Roblox Studio"),
        ):
            with self.subTest(text), self.assertRaises(DesktopError) as err:
                await execute(plan(text), lambda _: None, connect=self.unused(), launcher=launcher)
            self.assertEqual((err.exception.reason, err.exception.value), (reason, value))

        async def failing(app, **kwargs):
            raise OSError

        with self.assertRaises(DesktopError) as err:
            await execute(
                plan("เปิด Paint"), lambda _: None, connect=self.unused(), launcher=failing
            )
        self.assertEqual(err.exception.reason, "desktop_launch_failed")

    async def test_typing_route_requires_exact_start_menu_entry(self):
        # Windows-MCP fuzzy-matched a missing Microsoft Edge to Microsoft Store on a real host.
        mcp = SimpleNamespace(status=AsyncMock())
        mcp.call = AsyncMock(
            return_value={
                "structuredContent": {"enabled": True, "state": "ready", "policy": "relaxed"}
            }
        )

        @asynccontextmanager
        async def connect():
            yield mcp

        async def broken():
            raise OSError

        with self.assertRaises(DesktopError) as err:
            await execute(
                plan("เปิด Notepad แล้วพิมพ์ทดสอบ"), lambda _: None, connect=connect, apps=broken
            )
        self.assertEqual(err.exception.reason, "desktop_app_missing")
        self.assertNotIn("App", [call.args[0] for call in mcp.call.await_args_list])

    async def test_start_menu_listing_reads_installed_names(self):
        if os.name != "nt":
            self.skipTest("Windows Start menu")
        names = await start_menu_names()
        self.assertIsInstance(names, set)
        self.assertTrue(all(name == name.casefold() for name in names))


class ControlIntentTests(unittest.IsolatedAsyncioTestCase):
    @staticmethod
    def model(*chunks, error=None):
        class Model:
            seen = []

            async def stream(self, messages, *, system=None):
                self.seen.append((messages[0].content, system))
                if error:
                    raise error
                for chunk in chunks:
                    yield chunk

        return Model()

    async def test_the_model_decides_from_context_and_failures_mean_chat(self):
        from fairy.core import Failure, FairyError
        from fairy.worker import INTENT_SYSTEM, ChatWorker

        model = self.model("CON", "TROL")
        self.assertTrue(await ChatWorker.control_intent(model, "อยากฟังเพลงเศร้า ๆ หน่อย"))
        self.assertIn("อยากฟังเพลงเศร้า", model.seen[0][0])
        self.assertIs(model.seen[0][1], INTENT_SYSTEM)
        self.assertFalse(await ChatWorker.control_intent(self.model("chat"), "ช่วยอธิบายหน่อย"))
        self.assertFalse(await ChatWorker.control_intent(self.model("I think so"), "x"))
        broken = self.model(error=FairyError(Failure.UNAVAILABLE))
        self.assertFalse(await ChatWorker.control_intent(broken, "เปิดเพลง"))

    def test_long_or_plain_messages_are_not_sent_for_a_decision(self):
        self.assertIsNone(
            command("ช่วยดูโค้ดนี้ให้หน่อย " + "x" * 1000, [])
        )  # Over 900 characters: not a command
        self.assertIsNone(command("สวัสดีวันนี้เป็นอย่างไรบ้าง", []))


class SeveralSteps(unittest.TestCase):
    """A sentence with more steps is a job for the agent, never one search or one text to type."""

    def plan(self, text):
        from fairy import desktop_control as desktop

        return desktop.command(text, apps=[App("Google Chrome", "c"), App("Notepad", "n")])

    def test_later_steps_make_it_an_agent_job(self):
        for text in (
            'เปิด Chrome ค้นหา "ราคาทองวันนี้" อ่านราคาจากผลลัพธ์ แล้วเปิด Notepad พิมพ์ว่า "ราคาทอง:" ตามด้วยราคาที่เห็น',
            'เปิด Chrome ค้นหา "สภาพอากาศกรุงเทพ" แล้วเปิดผลลัพธ์แรก',
            "เปิด Notepad แล้วพิมพ์สวัสดี แล้วบันทึก",
            "open Chrome and search android and then open Notepad",
        ):
            plan = self.plan(text)
            self.assertEqual((plan.action, plan.target), ("agent", text), text)

    def test_one_search_or_one_text_is_still_done_directly(self):
        for text, action in (
            ("เปิด Chrome ค้นหา python tutorial", "search"),
            ("เปิด Chrome ค้นหา ราคาทองและน้ำมัน", "search"),
            ("open Chrome search for sandwiches and shops", "search"),
            ("open Chrome search for android and opening hours", "search"),
            ("เปิด Notepad แล้วพิมพ์สวัสดีมาสเตอร์", "launch"),
        ):
            self.assertEqual(self.plan(text).action, action, text)
