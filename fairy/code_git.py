"""The two git actions the Code page runs for the user's own /commit: list the changes, then commit them all.

No shell, a time limit on each, and nothing is pushed. The page asks the user before `commit` runs.
"""

import subprocess
from pathlib import Path

SECONDS = 30


def git(root: Path, *args: str) -> tuple[int, str]:
    try:
        done = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, stdin=subprocess.DEVNULL, timeout=SECONDS,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )  # fmt: skip
    except (OSError, subprocess.TimeoutExpired) as error:
        return -1, str(error)
    return done.returncode, (done.stdout + done.stderr).decode("utf-8", errors="replace").strip()


def changes(root: Path) -> list[str] | None:
    """Lines like ' M calc.py' for each changed or new file; None when the folder is not a git repository."""
    code, text = git(root, "status", "--porcelain")
    return None if code != 0 else [line for line in text.splitlines() if line.strip()]


def commit(root: Path, message: str) -> tuple[int, str]:
    code, text = git(root, "add", "-A")
    if code != 0:
        return code, text
    return git(root, "commit", "-m", message.strip()[:200] or "Update")
