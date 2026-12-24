"""Regression guards for Qt worker-thread signal safety and shutdown cleanup."""

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WorkerSignalSafetyTests(unittest.TestCase):
    def test_worker_signals_do_not_connect_to_raw_lambdas(self):
        """Worker threads emit outcome/done on the worker thread; connecting a raw lambda runs on that thread."""
        offenders = []
        for path in sorted((ROOT / "fairy").rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "connect"
                    and node.args
                    and isinstance(node.args[0], ast.Lambda)
                ):
                    signal = ast.unparse(node.func.value)
                    if signal.endswith((".outcome", ".done")):
                        rel = path.relative_to(ROOT).as_posix()
                        offenders.append(f"{rel}:{node.lineno} {signal}.connect(lambda ...)")
        self.assertEqual(offenders, [])

    def test_close_event_waits_for_all_qthread_children(self):
        """MainWindow.closeEvent must wait for QThread children (including ArWorker), not only RequestWorker."""
        window_src = (ROOT / "fairy" / "window.py").read_text(encoding="utf-8-sig")
        self.assertIn("self.findChildren(QThread)", window_src)


if __name__ == "__main__":
    unittest.main()
