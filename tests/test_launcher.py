import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(sys.platform == "win32", "The Fairy launcher targets Windows")
class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.scratch = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="fairy-start-")))
        self.project = self.scratch / "โปรเจกต์ Fairy [test]"
        (self.project / "tools").mkdir(parents=True)
        self.launcher = self.project / "Start Fairy.cmd"
        shutil.copyfile(ROOT / self.launcher.name, self.launcher)
        shutil.copyfile(ROOT / "tools/start_fairy.ps1", self.project / "tools/start_fairy.ps1")

    def start(self, *args):
        return subprocess.run(
            ["cmd.exe", "/d", "/c", "call", str(self.launcher), *args],
            cwd=self.scratch,
            capture_output=True,
            timeout=30,
        )

    def prepare_ready_environment(self):
        (self.project / "pyproject.toml").touch()
        app = self.project / "fairy"
        app.mkdir()
        (app / "__init__.py").touch()
        (app / "__main__.py").write_text(
            "from pathlib import Path\n"
            'if __name__ == "__main__":\n'
            '    Path("launched.txt").write_text("working copy", encoding="utf-8")\n',
            encoding="utf-8",
        )
        venv.EnvBuilder(with_pip=False).create(self.project / ".venv")
        site_packages = self.project / ".venv/Lib/site-packages"
        (site_packages / "httpx.py").touch()
        (site_packages / "numpy.py").touch()
        (site_packages / "PIL.py").touch()
        (site_packages / "uiautomation.py").touch()
        (site_packages / "PySide6").mkdir()
        (site_packages / "PySide6/QtWidgets.py").touch()

    def test_check_uses_the_checkout_from_a_different_working_directory(self):
        self.prepare_ready_environment()
        result = self.start("-Check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"Fairy AI environment OK", result.stdout)
        marker = self.project / ".venv/fairy-checkout.txt"
        self.assertEqual(Path(marker.read_text(encoding="utf-8-sig").strip()), self.project)
        self.assertFalse((self.project / "launched.txt").exists())

    def test_start_runs_the_working_copy_without_a_console(self):
        self.prepare_ready_environment()
        result = self.start()
        self.assertEqual(result.returncode, 0, result.stderr)
        launched = self.project / "launched.txt"
        deadline = time.monotonic() + 10
        while not launched.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(launched.read_text(encoding="utf-8"), "working copy")

    def test_incomplete_source_copy_fails_before_creating_an_environment(self):
        result = self.start("-Check")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"Start Fairy.cmd", result.stderr)
        self.assertFalse((self.project / ".venv").exists())
