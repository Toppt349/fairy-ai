"""Run each test module in its own process, with a time limit, so one that hangs cannot hold the rest.

    python tools/run_tests.py                    # every tests/test_*.py
    python tools/run_tests.py test_storage ...   # only these

The full run takes several minutes. Output of failed modules is kept in the printed folder.
"""

import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("modules", nargs="*")
    parser.add_argument("--seconds", type=float, default=600, help="time limit for each module")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    options = parser.parse_args()
    tests = options.root / "tests"
    names = options.modules or sorted(path.stem for path in tests.glob("test_*.py"))
    logs = Path(tempfile.mkdtemp(prefix="fairy-tests-"))
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=str(tests))
    failed = []
    for name in names:
        started = time.monotonic()
        with (logs / f"{name}.log").open("wb") as out:
            child = subprocess.Popen(
                [sys.executable, "-m", "unittest", "-v", f"tests.{name}"],
                cwd=options.root,
                env=env,
                stdout=out,
                stderr=subprocess.STDOUT,
            )
            try:
                result = "ok" if child.wait(options.seconds) == 0 else "FAILED"
            except subprocess.TimeoutExpired:
                if sys.platform == "win32":  # Its own children too
                    subprocess.run(
                        ["taskkill", "/T", "/F", "/PID", str(child.pid)], capture_output=True
                    )
                child.kill()
                child.wait()
                result = "TIMEOUT"
        if result != "ok":
            failed.append(name)
        print(f"{result:8} {time.monotonic() - started:6.1f}s {name}", flush=True)
    print(f"{len(names) - len(failed)}/{len(names)} modules passed. Logs: {logs}")
    return 1 if failed or not names else 0


if __name__ == "__main__":
    raise SystemExit(main())
