import asyncio
import os
import threading
import time
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fairy.apps import App
from fairy.desktop_control import (
    MCP,
    Command,
    ControlError,
    DesktopError,
    DesktopHost,
    command,
    control_error,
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
    def editor(*states):
        seen = []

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
        self.assertEqual(handles, [120003] * 3)
        self.assertIn("desktop_verifying", progress)

    async def test_only_idle_notepad_shortcut_with_zero_steps_can_retry(self):
        for owner, steps, attempts in (("ai", 0, 2), ("user", 0, 1), ("ai", 1, 1)):
            with self.subTest(owner=owner, steps=steps):
                result = content(
                    f'{{"code":"CONTROL_PREEMPTED","status":{{"state":"{owner}","executed_steps":{steps}}}}}'
                )
                error = control_error(result)
                history = []
                read, _ = self.editor((3, ["earlier"]), (4, [""]), (4, ["test"]))
                options = dict(
                    connect=self.notepad(history, shortcut_error=error),
                    apps=start_menu,
                    read_editor=read,
                )
                if attempts == 2:
                    self.assertEqual(
                        await execute(plan("เปิด Notepad แล้วพิมพ์ test"), lambda _: None, **options),
                        ("desktop_type_result", "Notepad"),
                    )
                    self.assertIn(("ControlStatus", {"release": True}), history)
                else:
                    with self.assertRaises(ControlError):
                        await execute(plan("เปิด Notepad แล้วพิมพ์ test"), lambda _: None, **options)
                    self.assertNotIn("Type", [name for name, _ in history])
                self.assertEqual([name for name, _ in history].count("Shortcut"), attempts)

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

    async def test_changed_schema_and_user_takeover_block_actions(self):
        mcp = MCP(None)
        mcp.tools["Type"] = {"properties": {"text": {"type": "string"}}, "required": ["text"]}
        mcp.send = AsyncMock()
        with self.assertRaises(DesktopError) as err:
            await mcp.call("Type", text="hello", loc=[1, 2])
        self.assertEqual(err.exception.reason, "desktop_capability")
        mcp.send.assert_not_called()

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
        mcp = MCP(None)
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
        mcp = MCP(None)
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


class FakeSession(MCP):
    def __init__(self, log):
        super().__init__(SimpleNamespace(returncode=None))
        self.tools = {"ControlStatus": {}, "App": {}}
        self.log = log

    async def call(self, tool, **arguments):
        self.log.append((tool, arguments, threading.current_thread().name))
        if tool == "ControlStatus":
            return {"structuredContent": {"enabled": True, "state": "ready", "policy": "relaxed"}}
        if tool == "App" and self.log[-1][1].get("name") == "slow":
            await asyncio.Event().wait()
        return content("Notepad launched.")


class DesktopHostTests(unittest.TestCase):
    def setUp(self):
        self.log, self.opened, self.closed = [], [], []

        async def opener():
            self.opened.append(FakeSession(self.log))
            return self.opened[-1]

        async def closer(session):
            session.process.returncode = 0
            self.closed.append(session)

        self.host = DesktopHost(idle=30, opener=opener, closer=closer)
        self.addCleanup(self.host.shutdown)

    def turn(self, prompt="สถานะควบคุม windows"):
        # The Qt worker runs every turn in a fresh event loop.
        return asyncio.run(
            execute(plan(prompt), lambda _: None, connect=self.host.connection, apps=start_menu)
        )

    def releases(self):
        return [entry for entry in self.log if entry[1] == {"release": True}]

    def test_consecutive_turns_reuse_one_process_and_release_control_each_time(self):
        self.assertEqual(self.turn(), ("desktop_ready", "App, ControlStatus"))
        self.assertEqual(self.turn(), ("desktop_ready", "App, ControlStatus"))
        self.assertEqual(len(self.opened), 1)
        self.assertEqual(self.closed, [])
        self.assertEqual(len(self.releases()), 2)
        self.assertEqual({thread for *_, thread in self.log}, {"Fairy Windows-MCP"})
        self.host.shutdown()
        self.assertEqual(self.closed, self.opened)
        self.assertIsNone(self.host.thread)

    def test_cancelled_or_broken_turns_discard_the_process(self):
        async def cancelled():
            async with self.host.connection() as mcp:
                task = asyncio.ensure_future(mcp.call("App", mode="launch", name="slow"))
                await asyncio.sleep(0.05)
                task.cancel()
                await task

        with self.assertRaises(asyncio.CancelledError):
            asyncio.run(cancelled())
        self.assertEqual(self.closed, self.opened[:1])

        async def broken():
            async with self.host.connection():
                raise DesktopError("desktop_missing")

        with self.assertRaises(DesktopError):
            asyncio.run(broken())
        self.assertEqual(self.closed, self.opened[:2])

        async def refused():
            async with self.host.connection():
                raise DesktopError("desktop_takeover")

        with self.assertRaises(DesktopError):
            asyncio.run(refused())
        self.turn()
        self.assertEqual(len(self.opened), 3)
        self.assertEqual(self.closed, self.opened[:2])

    def test_idle_session_and_revoked_permission_close_the_process(self):
        self.host.idle = 0.05
        self.turn()
        deadline = time.monotonic() + 2
        while not self.closed and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(self.closed, self.opened)
        self.host.idle = 30
        self.turn()
        self.host.release_idle()
        deadline = time.monotonic() + 2
        while len(self.closed) < 2 and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(self.closed, self.opened)


class McpConfigTests(unittest.TestCase):
    def test_fairy_only_config_turns_the_takeover_countdown_on_or_off(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch

        from fairy import desktop_control

        with (
            tempfile.TemporaryDirectory() as folder,
            patch.dict(os.environ, {"LOCALAPPDATA": folder}),
        ):
            flag, path = desktop_control.mcp_config()
            self.assertEqual(flag, "--config")
            self.assertEqual(Path(path).parent, Path(folder) / "Fairy AI")
            self.assertIn("consent_countdown_seconds = 0", Path(path).read_text(encoding="utf-8"))
            with patch.object(desktop_control, "CONSENT_COUNTDOWN", 10):
                desktop_control.mcp_config()
                self.assertIn("= 10", Path(path).read_text(encoding="utf-8"))
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(desktop_control.mcp_config(), ())


class BannerShimTests(unittest.TestCase):
    PROBE = """
import sys
sys.path.insert(0, sys.argv[1])
import mcp_shim
from windows_mcp.desktop import control_overlay, control_overlay_art
before = control_overlay_art._notice_bitmap(1920)
mcp_shim.patch(0.5)
after = control_overlay._notice_bitmap(1920)
assert control_overlay_art._notice_bitmap is control_overlay._notice_bitmap
print(before[0], before[1], after[0], after[1], len(after[2]) == after[0] * after[1] * 4)
print(mcp_shim.shrink(None, 0.5), mcp_shim.shrink((2, 2, bytes(16)), 1.0) == (2, 2, bytes(16)))
"""

    def test_banner_is_halved_in_windows_mcp_without_changing_the_package(self):
        from pathlib import Path

        python = Path(os.environ.get("APPDATA", "")) / "uv/tools/windows-mcp/Scripts/python.exe"
        if not python.is_file():
            self.skipTest("Windows-MCP is not installed")
        import subprocess

        folder = Path(__file__).resolve().parent.parent / "fairy"
        done = subprocess.run(
            [str(python), "-c", self.PROBE, str(folder)], capture_output=True, text=True, timeout=60
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        first, second = done.stdout.splitlines()
        width, height, small_width, small_height, sized = first.split()
        self.assertEqual(int(small_width), round(int(width) * 0.5))
        self.assertEqual(int(small_height), round(int(height) * 0.5))
        self.assertEqual(sized, "True")
        self.assertEqual(second, "None True")


class ActivityClockTests(unittest.TestCase):
    PROBE = """
import sys
from types import SimpleNamespace as Owner
sys.path.insert(0, sys.argv[1])
import mcp_shim

def hook(owner, code, wparam, lparam):
    owner._last_physical_event = 99.0

mouse = mcp_shim.keeping_activity_clock(hook, lambda a: a[1] == mcp_shim.WM_MOUSEMOVE)
move, click = Owner(_last_physical_event=5.0), Owner(_last_physical_event=5.0)
mouse(move, 0, 0x200, 0)
mouse(click, 0, 0x201, 0)
raw = Owner(_last_physical_event=5.0)
mcp_shim.keeping_activity_clock(lambda o, lp: setattr(o, "_last_physical_event", 7.0), lambda a: True)(raw, 0)
print(move._last_physical_event, click._last_physical_event, raw._last_physical_event)
mcp_shim.patch_control()
from windows_mcp.desktop import control_hooks
print(control_hooks.physical_mouse.__name__, control_hooks.raw_input.__name__)
"""

    def test_mouse_movement_does_not_start_the_wait_for_the_user_but_clicks_do(self):
        import subprocess
        from pathlib import Path

        python = Path(os.environ.get("APPDATA", "")) / "uv/tools/windows-mcp/Scripts/python.exe"
        if not python.is_file():
            self.skipTest("Windows-MCP is not installed")
        folder = Path(__file__).resolve().parent.parent / "fairy"
        done = subprocess.run(
            [str(python), "-c", self.PROBE, str(folder)], capture_output=True, text=True, timeout=60
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.splitlines(), ["5.0 99.0 5.0", "wrapper wrapper"])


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


class FreeMouseTests(unittest.TestCase):
    PROBE = """
import sys
from types import SimpleNamespace as Owner
sys.path.insert(0, sys.argv[1])
import mcp_shim

def hook(owner, code, wparam, lparam):
    return 1 if owner._suppress else 0   # what Windows-MCP's hook does while the AI holds control

wrapped = mcp_shim.allowing_physical_mouse(hook)
owner = Owner(_suppress=True)
print(hook(owner, 0, 0x200, 0), wrapped(owner, 0, 0x200, 0), owner._suppress)
mcp_shim.patch_mouse_free()
from windows_mcp.desktop import control_hooks
print(control_hooks.physical_mouse.__name__)
"""

    def test_the_users_mouse_passes_through_while_the_ai_is_in_control(self):
        import subprocess
        from pathlib import Path

        python = Path(os.environ.get("APPDATA", "")) / "uv/tools/windows-mcp/Scripts/python.exe"
        if not python.is_file():
            self.skipTest("Windows-MCP is not installed")
        folder = Path(__file__).resolve().parent.parent / "fairy"
        done = subprocess.run(
            [str(python), "-c", self.PROBE, str(folder)], capture_output=True, text=True, timeout=60
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        # Frozen before (1), passed through now (0), and the protection flag is put back.
        self.assertEqual(done.stdout.splitlines(), ["1 0 True", "wrapper"])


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
