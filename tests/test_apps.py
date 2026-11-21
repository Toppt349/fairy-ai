import asyncio
import json
import os
import subprocess
import unittest
from unittest.mock import patch

from fairy.apps import App, Catalog, belongs, known, launch, read_installed, resolve

INSTALLED = (
    App("Notepad", "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"),
    App("Google Chrome", "Chrome"),
    App("Steam", r"{7C5A40EF-A0FB-4BFC-874A-C0F2E0B9FA8E}\Steam\Steam.exe"),
    App("TreeSize Free", "JAM.TreeSize"),
    App("TreeSize Free (Administrator)", r"C:\TreeSize\TreeSize.exe"),
)


class AppCatalogTests(unittest.TestCase):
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
        with patch("fairy.apps.subprocess.run", return_value=done):
            apps = read_installed()
        self.assertEqual(
            apps,
            (
                App("Notepad", "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"),
                App("Deadlock", "steam://rungameid/1422450"),
            ),
        )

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
        start.assert_called_once()

    @unittest.skipUnless(os.name == "nt", "Windows Start menu")
    def test_reads_this_pcs_start_menu(self):
        apps = read_installed()
        self.assertTrue(apps)
        self.assertTrue(all(app.name and app.app_id for app in apps))


if __name__ == "__main__":
    unittest.main()
