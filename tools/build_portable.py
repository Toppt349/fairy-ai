r"""Make a portable Fairy folder: move it or put it on a flash drive, then run Fairy.exe inside it.

    .\.venv\Scripts\python.exe tools\build_portable.py E:\Fairy [--with-data]

--with-data copies this PC's chats, settings and models into the folder. The originals stay; API keys are not copied.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGE = ROOT / "build" / "package"
# Logs, locks and throwaway browser state are not worth carrying
SKIP_DATA = ("*.lock", "*.log", "*.log.1", "backups", "browser-profile", "location.txt")


def windows_mcp(target: Path, appdata: Path) -> bool:
    """A Python of its own with Windows-MCP, from the one `uv tool install windows-mcp` made."""
    venv = appdata / "uv" / "tools" / "windows-mcp"
    config = venv / "pyvenv.cfg"
    if not config.is_file():
        return False
    home = next(
        line.split("=", 1)[1].strip()
        for line in config.read_text(encoding="utf-8").splitlines()
        if line.startswith("home")
    )
    skip = shutil.ignore_patterns("__pycache__")
    shutil.copytree(home, target, ignore=skip, dirs_exist_ok=True)
    shutil.copytree(venv / "Lib" / "site-packages", target / "Lib" / "site-packages", ignore=skip, dirs_exist_ok=True)
    return True


def assemble(target: Path, stage: Path, appdata: Path, local: Path, with_data: bool) -> None:
    if target.exists() and any(target.iterdir()) and not (target / "portable.txt").is_file():
        raise SystemExit(f"{target} holds other files. Choose an empty or new folder.")
    target.mkdir(parents=True, exist_ok=True)
    (target / "portable.txt").write_text("Fairy keeps everything in the data folder here.\n", encoding="utf-8")
    for name in ("app", "runtime", "mcp"):  # The program's own folders; data is never removed
        shutil.rmtree(target / name, ignore_errors=True)
    shutil.copytree(stage, target, dirs_exist_ok=True)
    if not (target / "mcp" / "python.exe").is_file() and not windows_mcp(target / "mcp", appdata):
        print("Windows-MCP is not installed here: screen control will not be in this copy.")
    source = local / "Fairy AI"
    if with_data and source.is_dir():
        if (target / "data" / "fairy.sqlite3").is_file():
            print("The folder already has its own data; it is left as it is.")
        else:
            shutil.copytree(source, target / "data", ignore=shutil.ignore_patterns(*SKIP_DATA), dirs_exist_ok=True)
            (target / "data" / "location.txt").write_text(str(source), encoding="utf-8")  # Rewritten on start


def main() -> None:
    arguments = [a for a in sys.argv[1:] if a != "--with-data"]
    if len(arguments) != 1:
        raise SystemExit(__doc__)
    subprocess.run([sys.executable, str(ROOT / "tools" / "build_installer.py"), "--stage"], check=True)
    target = Path(arguments[0]).resolve()
    assemble(
        target, STAGE, Path(os.environ["APPDATA"]), Path(os.environ["LOCALAPPDATA"]), "--with-data" in sys.argv
    )
    print(target / "Fairy.exe")


if __name__ == "__main__":
    main()
