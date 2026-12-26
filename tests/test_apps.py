import asyncio
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fairy.apps import (
    App,
    Catalog,
    belongs,
    known,
    launch,
    program_window,
    read_installed,
    resolve,
    start,
    window_belongs,
)

INSTALLED = (
    App("Notepad", "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"),
    App("Google Chrome", "Chrome"),
    App("Steam", r"{7C5A40EF-A0FB-4BFC-874A-C0F2E0B9FA8E}\Steam\Steam.exe"),
    App("TreeSize Free", "JAM.TreeSize"),
    App("TreeSize Free (Administrator)", r"C:\TreeSize\TreeSize.exe"),
)


class AppCatalogTests(unittest.TestCase):
    def test_exact_name_precedes_fuzzy_alias(self):
        apps = [App("File Explorer", "folder"), App("IEXPLORE", "browser")]
        self.assertEqual(resolve("iexplore", apps), (apps[1], []))

    def test_only_existing_plain_desktop_executables_are_added(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Example.exe"
            path.touch()
            rows = [
                dict(n="Example", i=str(path), desktop=True),
                dict(n="Missing", i=str(path.with_name("Other.exe")), desktop=True),
                dict(n="Document", i=str(path.with_suffix(".docx")), desktop=True),
            ]
            done = subprocess.CompletedProcess([], 0, json.dumps(rows).encode())
            with (
                patch("fairy.apps.subprocess.run", return_value=done),
                patch("fairy.apps.registered_apps", return_value=()),
            ):
                self.assertEqual(read_installed(), (App("Example", str(path)),))

    def test_new_app_discovered_on_warm_catalog_miss(self):
        added = App("New Editor", "Editor.ID")
        catalog = Catalog(lambda: (*INSTALLED, added))
        catalog.apps = INSTALLED
        catalog.ready.set()
        self.assertEqual(catalog.retry_missing("New Editor"), (added, []))

    def test_calculator_requires_native_process_or_verified_hosted_child(self):
        calc = App("Calculator", "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App")
        self.assertFalse(window_belongs(calc, 123, "Calculator - ChatGPT", r"C:\Chrome\chrome.exe"))
        with patch(
            "fairy.apps.window_process_paths", return_value={r"C:\WindowsApps\CalculatorApp.exe"}
        ):
            self.assertTrue(
                window_belongs(
                    calc, 123, "Calculator", r"C:\Windows\System32\ApplicationFrameHost.exe"
                )
            )
        with patch("fairy.apps.window_process_paths", return_value={r"C:\Other\other.exe"}):
            self.assertFalse(
                window_belongs(
                    calc, 123, "Calculator", r"C:\Windows\System32\ApplicationFrameHost.exe"
                )
            )

    def test_start_menu_rows_skip_documents_links_and_uninstallers(self):
        rows = [
            {"n": "Notepad", "i": "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"},
            {"n": "Uninstall HoYoPlay", "i": r"D:\HoYoPlay\uninstall.exe"},
            {"n": "Node.js website", "i": "https://nodejs.org/"},
            {"n": "Python Manuals", "i": r"C:\Python\Doc\index.html"},
            {"n": "Deadlock", "i": "steam://rungameid/1422450"},
            {"n": "notepad", "i": "duplicate"},
        ]
        done = subprocess.CompletedProcess([], 0, json.dumps(rows).encode())
        with (
            patch("fairy.apps.subprocess.run", return_value=done),
            patch("fairy.apps.registered_apps", return_value=()),
        ):
            apps = read_installed()
        self.assertEqual(
            apps,
            (
                App("Notepad", "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"),
                App("Deadlock", "steam://rungameid/1422450"),
            ),
        )

    def test_catalog_merges_registered_executable_and_start_menu(self):
        registered = App("PortableTool", r"C:\Apps\PortableTool.exe")
        done = subprocess.CompletedProcess(
            [], 0, json.dumps([{"n": "Notepad", "i": "Notepad.ID"}]).encode()
        )
        with (
            patch("fairy.apps.subprocess.run", return_value=done),
            patch("fairy.apps.registered_apps", return_value=(registered,)),
        ):
            self.assertIn(registered, read_installed())
        self.assertEqual(resolve("PortableTool.exe", [registered])[0], registered)

    def test_explicit_portable_path_is_launched_without_shell_or_arguments(self):
        from fairy.desktop_control import direct_launch

        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "Test Portable.exe"
            file.touch()
            plan = direct_launch(f'เปิด "{file}"', [])
            self.assertIsNotNone(plan)
            with patch("fairy.apps.subprocess.Popen") as launch_process:
                start(App(plan.target, plan.app_id))
                self.assertEqual(launch_process.call_args.args[0], [str(file)])
                self.assertEqual(launch_process.call_args.kwargs["cwd"], str(file.parent))

    def test_unknown_explicit_launch_cannot_become_model_task(self):
        from fairy.desktop_control import direct_launch

        plan = direct_launch("เปิดโปรแกรม SomeMissingTool", [])
        self.assertEqual(plan.action, "missing")
        # "Browser" is a kind of program, not a name to look up in the Start menu
        for words in ("เปิดเบราว์เซอร์", "เปิดเบราเซอร์ให้หน่อย", "open the browser"):
            self.assertIsNone(direct_launch(words, []), words)

    def test_registry_still_available_when_start_menu_fails(self):
        app = App("Tool", r"C:\Apps\Tool.exe")
        with (
            patch("fairy.apps.subprocess.run", side_effect=OSError()),
            patch("fairy.apps.registered_apps", return_value=(app,)),
        ):
            self.assertEqual(read_installed(), (app,))

    def test_catalog_keeps_last_good_list_when_a_refresh_fails(self):
        results = [INSTALLED, OSError()]

        def reader():
            result = results.pop(0)
            if isinstance(result, Exception):
                raise result
            return result

        catalog = Catalog(reader, max_age=0)
        self.assertEqual(catalog.get(5), INSTALLED)
        catalog.loading = False
        catalog.load()
        self.assertEqual(catalog.apps, INSTALLED)

    def test_names_typos_and_ambiguity(self):
        self.assertEqual(resolve("โน้ตแพท", INSTALLED)[0], INSTALLED[0])
        self.assertEqual(resolve("กูเกิลโคลม", INSTALLED)[0], INSTALLED[1])
        self.assertEqual(resolve("สตีม", INSTALLED)[0], INSTALLED[2])
        # The plain entry wins over its "(Administrator)" twin.
        self.assertEqual(resolve("treesize", INSTALLED)[0], INSTALLED[3])
        self.assertEqual(resolve("free", INSTALLED), (INSTALLED[3], []))
        self.assertEqual(resolve("ไฟ", INSTALLED), (None, []))
        self.assertTrue(known("edge"))
        self.assertFalse(known("source"))

    def test_window_belongs_to_app_by_title_or_program(self):
        self.assertTrue(belongs(INSTALLED[2], "Friends List", r"C:\Program Files\Steam\steam.exe"))
        self.assertTrue(belongs(INSTALLED[1], "lofi - Google Chrome", r"C:\x\chrome.exe"))
        self.assertFalse(belongs(INSTALLED[0], "Calculator", r"C:\x\ApplicationFrameHost.exe"))

    def test_app_already_in_front_counts_as_open(self):
        windows = {7: ("Steam", r"C:\Steam\steam.exe")}
        with (
            patch("fairy.apps.app_windows", return_value=windows),
            patch("fairy.apps.foreground", return_value=7),
            patch("fairy.apps.start") as start,
        ):
            self.assertEqual(asyncio.run(launch(INSTALLED[2])), "Steam")
        start.assert_not_called()

    def test_a_closed_app_is_started(self):
        opened = {7: ("Steam", r"C:\Steam\steam.exe")}
        with (
            patch("fairy.apps.app_windows", side_effect=[{}, {}, opened]),
            patch("fairy.apps.foreground", return_value=7),
            patch("fairy.apps.start") as start,
        ):
            self.assertEqual(asyncio.run(launch(INSTALLED[2])), "Steam")
        start.assert_called_once_with(INSTALLED[2], None)

    def test_an_event_of_our_own_comes_before_a_window_is_brought_forward(self):
        from fairy import apps
        from fairy.freefall._win32 import OUR_TAG

        with patch("fairy.apps.foreground", side_effect=[1, 7]), patch("fairy.apps.user32") as api:
            api.IsIconic.return_value = 0
            self.assertTrue(asyncio.run(apps.bring_front(7)))
        names = [call[0] for call in api.mock_calls]
        self.assertLess(names.index("mouse_event"), names.index("SetForegroundWindow"))
        self.assertEqual(api.mouse_event.call_args.args[:4], (0, 0, 0, 0))  # Moves and presses nothing
        self.assertEqual(api.mouse_event.call_args.args[4].value, OUR_TAG)

    def test_the_main_window_is_preferred_over_a_pinned_mini_player(self):
        windows = {5: ("Mini", r"C:\Steam\steam.exe"), 7: ("Friends", r"C:\Steam\steam.exe")}
        with (
            patch("fairy.apps.app_windows", return_value=windows),
            patch("fairy.apps.window_pid", return_value=99),
            patch("fairy.apps.user32") as api,
        ):
            api.GetWindowLongW.side_effect = lambda h, _: 0x8 if h.value == 5 else 0
            self.assertEqual(program_window(INSTALLED[2]), 7)
            del windows[7]
            self.assertEqual(program_window(INSTALLED[2]), 5)

    def test_the_window_meant_without_a_name_is_never_fairys_own(self):
        from fairy import apps

        fairy, pinned, small, song = 1, 2, 3, 4
        with (
            patch("fairy.apps.app_windows", return_value=dict.fromkeys((fairy, pinned, small, song), ("", ""))),
            patch("fairy.apps.window_pid", lambda h: os.getpid() if h == fairy else 99),
            patch("fairy.apps.foreground", return_value=fairy) as front,
            patch("fairy.apps.user32") as api,
        ):
            api.IsIconic.side_effect = lambda h: h.value == small
            api.GetWindowLongW.side_effect = lambda h, _: 0x8 if h.value == pinned else 0
            self.assertEqual(apps.front_window(), song)
            front.return_value = pinned
            self.assertEqual(apps.front_window(), pinned)  # It is the one in use

    def test_a_window_counts_as_minimized_only_when_windows_says_so(self):
        from fairy import apps

        with patch("fairy.apps.user32") as api, patch("fairy.apps.asyncio.sleep", AsyncMock()):
            api.IsIconic.side_effect = [0, 0, 1]
            self.assertTrue(asyncio.run(apps.set_window(7, "minimized")))
            self.assertEqual((api.ShowWindowAsync.call_args.args[0].value, api.ShowWindowAsync.call_args.args[1]), (7, 6))
            api.IsIconic.side_effect, api.IsIconic.return_value = None, 0
            self.assertFalse(asyncio.run(apps.set_window(7, "minimized")))

    def test_an_open_app_is_shown_again_instead_of_started_twice(self):
        windows = {4: ("Steam deals - Google Chrome", r"C:\x\chrome.exe"), 7: ("Friends", r"C:\Steam\steam.exe")}
        shown = []

        async def show(hwnd):
            shown.append(hwnd)
            return True

        with (
            patch("fairy.apps.app_windows", return_value=windows),
            patch("fairy.apps.foreground", return_value=4),
            patch("fairy.apps.window_title", return_value="Friends"),
            patch("fairy.apps.bring_front", show),
            patch("fairy.apps.start") as start,
        ):
            self.assertEqual(asyncio.run(launch(INSTALLED[2])), "Friends")
        self.assertEqual(shown, [7])  # Not the browser tab that only mentions Steam
        start.assert_not_called()

    def launch_with(self, app, seen, front, brought=True, alive=1):
        """(title or None, windows brought forward) when app_windows() gives `seen` in turn."""
        forward = []

        async def bring(hwnd):
            forward.append(hwnd)
            return brought

        views = iter(seen)
        last = [{}]

        def windows():
            last[0] = next(views, last[0])
            return last[0]

        with (
            patch("fairy.apps.app_windows", windows),
            patch("fairy.apps.foreground", side_effect=front if callable(front) else lambda: front),
            patch("fairy.apps.window_pid", return_value=99),
            patch("fairy.apps.bring_front", bring),
            patch("fairy.apps.start"),
            patch("fairy.apps.user32") as api,
            patch("fairy.apps.asyncio.sleep", AsyncMock()),
        ):
            api.IsWindow.side_effect = alive if callable(alive) else lambda _: alive
            return asyncio.run(launch(app, timeout=0.2)), forward

    def test_a_new_window_that_opens_behind_the_others_is_brought_forward(self):
        other = {1: ("Work", r"C:\x\editor.exe")}
        opened = {**other, 7: ("Friends", r"C:\Steam\steam.exe")}
        self.assertEqual(self.launch_with(INSTALLED[2], [other, other, opened], front=1), ("Friends", [7]))
        # Told as open even when Windows keeps it behind, as it is
        self.assertEqual(self.launch_with(INSTALLED[2], [other, other, opened], 1, brought=False)[0], "Friends")

    def test_a_window_in_front_that_only_mentions_the_app_is_not_the_app(self):
        tab = {4: ("Steam deals - Google Chrome", r"C:\x\chrome.exe")}
        opened = {**tab, 7: ("Friends", r"C:\Steam\steam.exe")}
        self.assertEqual(self.launch_with(INSTALLED[2], [tab, tab, tab, tab, opened], front=4), ("Friends", [7]))
        self.assertEqual(self.launch_with(INSTALLED[2], [tab], front=4), (None, []))

    def test_a_start_screen_that_closes_is_not_the_app(self):
        first = {3: ("Steam", r"C:\Steam\steam.exe")}
        main = {7: ("Friends", r"C:\Steam\steam.exe")}
        found = self.launch_with(INSTALLED[2], [{}, {}, first, main], front=1, brought=False, alive=lambda h: h.value == 7)
        self.assertEqual(found, ("Friends", [3, 7]))

    def test_the_users_own_mouse_may_come_in_between(self):
        from fairy import apps

        front = iter([1] * 12)  # Not at the first try
        with (
            patch("fairy.apps.foreground", side_effect=lambda: next(front, 7)),
            patch("fairy.apps.user32") as api,
            patch("fairy.apps.asyncio.sleep", AsyncMock()),
        ):
            api.IsIconic.return_value = 0
            self.assertTrue(asyncio.run(apps.bring_front(7)))
        self.assertEqual(api.SetForegroundWindow.call_count, 2)

    def test_words_many_programs_carry_do_not_tell_them_apart(self):
        for name, program, same in (
            ("Minecraft Launcher", "EpicGamesLauncher.exe", False),
            ("Minecraft Launcher", "MinecraftLauncher.exe", True),
            ("OBS Studio", "RobloxStudioBeta.exe", False),
            ("OBS Studio", "obs64.exe", True),
            ("LM Studio", "LM Studio.exe", True),
            ("Visual Studio Code", "LM Studio.exe", False),
            ("Visual Studio Code", "Code.exe", True),
            ("Microsoft Edge", "msedge.exe", True),
            ("Microsoft Store", "WinStore.App.exe", True),
            ("Media Player", "RobloxPlayerBeta.exe", False),
            ("Task Manager", "Taskmgr.exe", True),
        ):
            with self.subTest(name=name, program=program):
                self.assertEqual(belongs(App(name, "id"), "", "C:\\x\\" + program), same)
        self.assertFalse(belongs(App("Microsoft Store", "id"), "News - Microsoft Edge", r"C:\x\msedge.exe"))
        self.assertTrue(belongs(App("Control Panel", "id"), "Control Panel", r"C:\Windows\explorer.exe"))

    @unittest.skipUnless(os.name == "nt", "Windows Start menu")
    def test_reads_this_pcs_start_menu(self):
        apps = read_installed()
        self.assertTrue(apps)
        self.assertTrue(all(app.name and app.app_id for app in apps))


if __name__ == "__main__":
    unittest.main()
