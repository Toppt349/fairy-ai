"""Daily database copies, the error log, and closing while background requests still run."""

import asyncio
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import tomllib
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import errorlog
from fairy.apps import App, Catalog
from fairy.storage import Storage
from fairy.worker import RequestWorker
from tests import test_desktop as desktop

ROOT = Path(__file__).resolve().parents[1]


class BackupTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.store = Storage(self.folder / "fairy.sqlite3")
        self.addCleanup(self.store.close)

    def names(self):
        return sorted(path.name for path in (self.folder / "backups").iterdir())

    def test_one_readable_copy_a_day_and_only_the_newest_seven_stay(self):
        self.store.set_preference("language", "th")
        first = date(2026, 1, 1)
        for day in range(10):
            self.store.backup(today=first + timedelta(days=day))
        self.assertEqual(len(self.names()), 7)
        self.assertEqual(self.names()[0], "fairy-2026-01-04.sqlite3")
        copy = sqlite3.connect(self.folder / "backups" / self.names()[-1])
        self.addCleanup(copy.close)
        self.assertEqual(
            copy.execute("SELECT value FROM preferences WHERE name='language'").fetchone(), ("th",)
        )

    def test_the_days_first_copy_is_not_overwritten(self):
        day = date(2026, 1, 1)
        self.store.set_preference("language", "th")
        self.store.backup(today=day)
        self.store.set_preference("language", "en")
        self.store.backup(today=day)
        copy = sqlite3.connect(self.folder / "backups" / "fairy-2026-01-01.sqlite3")
        self.addCleanup(copy.close)
        self.assertEqual(
            copy.execute("SELECT value FROM preferences WHERE name='language'").fetchone(), ("th",)
        )
        self.assertEqual(len(self.names()), 1)

    def test_a_copy_that_cannot_be_written_does_not_stop_fairy(self):
        (self.folder / "backups").write_text("a file where the folder should be")
        self.assertFalse(self.store.backup())


class ErrorLogTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "errors.log"
        hooks = sys.excepthook, threading.excepthook

        def restore():
            errorlog.close()
            sys.excepthook, threading.excepthook = hooks

        self.addCleanup(restore)
        sys.excepthook = threading.excepthook = lambda *_: None
        errorlog.install(self.file.parent)

    def fail(self, secret="ความลับในแชต"):
        raise ValueError(secret)

    def text(self):
        return self.file.read_text(encoding="utf-8")

    def test_an_uncaught_error_leaves_where_it_happened_but_not_what_was_said(self):
        try:
            self.fail_with_chat()
        except ValueError:
            sys.excepthook(*sys.exc_info())
        self.assertIn("ValueError", self.text())
        self.assertIn("fail_with_chat", self.text())
        self.assertNotIn("ความลับ", self.text())

    def fail_with_chat(self):
        raise ValueError("ความลับในแชต")

    def test_errors_in_threads_and_workers_are_recorded(self):
        thread = threading.Thread(target=self.fail_with_chat)
        thread.start()
        thread.join()

        async def work():
            raise KeyError("ความลับ")

        QApplication.instance() or QApplication([])
        RequestWorker(work()).run()
        self.assertIn("ValueError", self.text())
        self.assertIn("KeyError", self.text())
        self.assertNotIn("ความลับ", self.text())

    def test_the_log_stays_small(self):
        for _ in range(3000):
            try:
                self.fail_with_chat()
            except ValueError as error:
                errorlog.note(error)
        self.assertLess(self.file.stat().st_size, 210_000)
        self.assertLessEqual(len(list(self.file.parent.iterdir())), 2)


class ClosingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_closing_stops_a_request_still_picking_memories(self):
        window = self.window()
        job = RequestWorker(asyncio.sleep(60), window)
        window.learning = job
        job.start()
        self.addCleanup(job.wait)
        self.addCleanup(job.cancel)
        window.close()
        self.assertTrue(job.isFinished())


class AppCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_a_second_window_does_not_read_the_installed_apps_again(self):
        reads = []

        def read():
            reads.append(1)
            return (App("Calculator", "calc"),)

        catalog = Catalog(read)
        with patch("fairy.window.installed_apps", catalog):
            self.window()
            self.assertTrue(catalog.ready.wait(5))
            self.window()
            QTest.qWait(100)
        self.assertEqual(len(reads), 1)


class ToolingTests(unittest.TestCase):
    def test_the_runner_reports_each_module_and_stops_one_that_hangs(self):
        with tempfile.TemporaryDirectory() as folder:
            tests = Path(folder) / "tests"
            tests.mkdir()
            body = (
                "import time, unittest\nclass T(unittest.TestCase):\n    def test(self):\n        "
            )
            for name, line in (("ok", "pass"), ("bad", "self.fail()"), ("slow", "time.sleep(60)")):
                (tests / f"test_{name}.py").write_text(body + line, encoding="utf-8")
            done = subprocess.run(
                [sys.executable, ROOT / "tools/run_tests.py", "--root", folder, "--seconds", "5"],
                capture_output=True,
                text=True,
                timeout=60,
            )
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        for word, name in (("ok", "test_ok"), ("FAILED", "test_bad"), ("TIMEOUT", "test_slow")):
            self.assertRegex(done.stdout, rf"{word}\s+[\d.]+s {name}")

    def test_every_needed_library_has_a_locked_version(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        locked = {
            line.split("==")[0].lower().replace("_", "-")  # pip treats the two alike
            for line in (ROOT / "constraints.txt").read_text(encoding="utf-8").splitlines()
            if "==" in line
        }
        needed = project["dependencies"] + sum(project["optional-dependencies"].values(), [])
        for requirement in needed:
            name = re.match(r"[\w.-]+", requirement).group().lower()
            self.assertIn(name, locked)
        self.assertIn("constraints.txt", (ROOT / "tools/start_fairy.ps1").read_text("utf-8-sig"))


if __name__ == "__main__":
    unittest.main()
