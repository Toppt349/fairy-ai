"""What the uninstaller runs: close Fairy, then delete the models that the installed Fairy downloaded itself.

Each download is noted before it starts, and only when nothing was there yet. So a model that was on the PC before,
or one the user pointed at, is never in the list and never deleted. Chats and settings stay.
"""

import json
import os
import re
import shutil
import sys
from pathlib import Path

from . import errorlog, paths, updates

KINDS = {".gguf", ".bin", ".onnx", ".task", ".tflite", ".json", ".zip"}


def ledger() -> Path:
    return paths.data_dir() / "downloads.json"


def noted() -> list[str]:
    try:
        saved = json.loads(ledger().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [p for p in saved if isinstance(p, str)] if isinstance(saved, list) else []


def note(path: Path) -> None:
    """Remember a file or folder the installed Fairy is about to make; one already there is left out."""
    if not updates.installed() or path.exists():
        return
    saved = noted()
    if str(path.absolute()) in saved:
        return
    try:
        file = ledger()
        file.parent.mkdir(parents=True, exist_ok=True)
        new = file.with_suffix(".new")
        new.write_text(json.dumps([*saved, str(path.absolute())], ensure_ascii=False), "utf-8")
        new.replace(file)
    except OSError as error:  # The download matters more than the note
        errorlog.note(error)


def ours(path: Path) -> bool:
    """The note says a model file or an engine folder: anything else was not written by `note`."""
    if not path.is_absolute():
        return False
    if path.is_dir():
        return path.parent.name == "engine" and bool(re.match(r"b\d+-", path.name))
    return path.suffix.lower() in KINDS


def clean() -> None:
    for text in noted():
        path = Path(text)
        if not ours(path):
            continue
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:  # The two names an unfinished download can have
            for file in (path, path.with_name(path.name + ".part"), path.with_suffix(".part")):
                try:
                    file.unlink(missing_ok=True)
                except OSError:
                    pass
        for folder in list(path.parents)[:4]:  # Folders left empty; one that holds anything stays
            try:
                folder.rmdir()
            except OSError:
                break
            if folder.name in ("models", "engine", "vision"):
                break
    ledger().unlink(missing_ok=True)
    (paths.data_dir() / "setup.json").unlink(missing_ok=True)  # What the installer left to download


def close_running() -> None:
    """End Fairy and the model engines it started, so that their files can be deleted."""
    import psutil

    places = [Path(sys.prefix).absolute(), *(Path(p) for p in noted() if Path(p).is_dir())]
    own = {os.getpid(), os.getppid()}
    found = []
    for process in psutil.process_iter():
        try:
            if process.pid not in own and any(
                Path(process.exe()).is_relative_to(p) for p in places
            ):
                process.kill()
                found.append(process)
        except (psutil.Error, OSError):
            continue
    psutil.wait_procs(found, timeout=5)


if __name__ == "__main__":
    if updates.installed():
        close_running()
        clean()
