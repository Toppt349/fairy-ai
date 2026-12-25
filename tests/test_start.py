"""Fairy.exe says why Fairy did not start."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from fairy import start


class Start(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "new" / "Fairy AI"
        self.told = []
        for patch in (
            mock.patch.object(start, "show", self.told.append),
            mock.patch.object(start.paths, "data_dir", lambda: self.data),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def run_with(self, module):
        with mock.patch.dict(sys.modules, {"fairy.__main__": module}):
            return start.main()

    def test_a_missing_or_blocked_library_is_told_and_noted(self):
        self.assertEqual(self.run_with(None), start.TOLD)  # None: importing it raises ImportError
        self.assertEqual(len(self.told), 1)
        self.assertIn("fairy.__main__", self.told[0])
        self.assertIn("ModuleNotFoundError", (self.data / "errors.log").read_text(encoding="utf-8"))

    def test_an_error_inside_is_told_but_its_words_stay_out_of_the_log(self):
        def broken():
            raise KeyError("my words")

        self.assertEqual(self.run_with(SimpleNamespace(main=broken)), start.TOLD)
        self.assertIn("my words", self.told[0])
        log = (self.data / "errors.log").read_text(encoding="utf-8")
        self.assertIn("KeyError", log)
        self.assertNotIn("my words", log)

    def test_a_normal_end_and_an_end_with_its_own_message_stay_quiet(self):
        self.assertEqual(self.run_with(SimpleNamespace(main=lambda: 0)), 0)
        self.assertEqual(self.run_with(SimpleNamespace(main=lambda: 1)), start.TOLD)
        self.assertEqual(self.told, [])

    def test_it_needs_nothing_but_python_itself(self):
        code = "import sys, fairy.start; print([n for n in sys.modules if n.split('.')[0] in ('PySide6', 'numpy', 'PIL')])"
        done = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=True
        )
        self.assertEqual(done.stdout.strip(), "[]")

    def test_the_launcher_uses_it_and_knows_its_code(self):
        text = (Path(__file__).parent.parent / "packaging" / "launcher.cs").read_text(
            encoding="utf-8"
        )
        self.assertIn('"-s -m fairy.start"', text)
        self.assertIn(f"ExitCode != {start.TOLD})", text)

    def test_numpy_reserves_little_memory(self):
        """It took 480 MB for its 16 threads, in Fairy and again in the voice process."""
        code = """
import ctypes, fairy, numpy
size = (ctypes.c_size_t * 10)(80)  # PROCESS_MEMORY_COUNTERS_EX; the last is what this process alone reserved
api = ctypes.WinDLL("kernel32")
api.K32GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
assert api.K32GetProcessMemoryInfo(ctypes.c_void_p(-1), size, 80)
print(size[9] >> 20)
"""
        env = {k: v for k, v in os.environ.items() if k != "OPENBLAS_NUM_THREADS"}
        done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertLess(int(done.stdout), 150)


if __name__ == "__main__":
    unittest.main()
