"""What the uninstaller runs: close Fairy, then offer to delete the models that Fairy downloaded herself.

Each download is noted before it starts, and only when nothing was there yet. Models that the library lists as downloaded
count as well. A model that was on the PC before, or one the user pointed at, is never deleted. Chats and settings stay.
The page with the models deletes with `erase` too: what it tells comes from looking at the disk again.
"""

import json
import os
import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from time import monotonic, sleep

from . import errorlog, paths, updates

KINDS = {".gguf", ".bin", ".onnx", ".task", ".tflite", ".json", ".zip", ".pth", ".pt"}
IN_USE = {32, 33}  # Windows' numbers for a file another program has open


@dataclass(frozen=True)
class Removed:
    """What deleting really did."""

    freed: int = 0  # Bytes of the files that are gone
    left: tuple[Path, ...] = ()  # Still on the disk
    busy: bool = False  # Another program has one of those open


def there(path: Path) -> bool:
    try:
        os.lstat(path)
    except FileNotFoundError:
        return False
    except OSError:
        pass  # It cannot be looked at, so nobody can say that it is gone
    return True


def erase(files) -> Removed:
    """Delete files for good, and look at the disk to see which are gone.

    Windows takes the name of a file away while a program still works from it, and keeps the room until that program ends.
    So each file is emptied first, which does nothing then. An engine that just ended lets go within a second.
    """
    freed, left, busy, until = 0, [], False, monotonic() + 2
    for path in files:
        if not there(path):
            continue
        info = os.lstat(path)
        size, alone = info.st_size, info.st_nlink == 1 and not path.is_symlink()  # Else emptying it empties the other name's file too
        while True:
            try:
                path.rename(path)  # Refused while a program has it open: then nothing is lost
                if alone:
                    os.truncate(path, 0)
                in_use = alone and path.stat().st_size > 0
                if not in_use:
                    path.unlink()
            except OSError as error:
                in_use = getattr(error, "winerror", None) in IN_USE
            if not in_use or monotonic() > until:
                break
            sleep(0.1)
        busy = busy or in_use
        if there(path):
            left.append(path)
        else:
            freed += size
    return Removed(freed, tuple(left), busy)


def tidy(path: Path) -> None:
    """Take away the folders that a deleted file leaves empty; one that holds anything stays."""
    for folder in list(path.parents)[:4]:
        try:
            folder.rmdir()
        except OSError:
            break
        if folder.name in ("models", "engine", "vision"):
            break


def ledger() -> Path:
    return paths.data_dir() / "downloads.json"


def noted() -> list[str]:
    try:
        saved = json.loads(ledger().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [p for p in saved if isinstance(p, str)] if isinstance(saved, list) else []


def write(notes: list[str]) -> None:
    file = ledger()
    file.parent.mkdir(parents=True, exist_ok=True)
    new = file.with_suffix(".new")
    new.write_text(json.dumps(notes, ensure_ascii=False), "utf-8")
    new.replace(file)


def note(path: Path) -> None:
    """Remember a file or folder the installed Fairy is about to make; one already there is left out."""
    if not updates.installed() or path.exists():
        return
    saved = noted()
    if str(path.absolute()) in saved:
        return
    try:
        write([*saved, str(path.absolute())])
    except OSError as error:  # The download matters more than the note
        errorlog.note(error)


def ours(path: Path) -> bool:
    """The note says a model file or an engine folder: anything else was not written by `note`."""
    if not path.is_absolute():
        return False
    if path.is_dir():
        return path.parent.name == "engine" and bool(re.match(r"b\d+-", path.name))
    return path.suffix.lower() in KINDS


def files_at(path: Path) -> list[Path]:
    """What one note stands for on the disk: an engine's files, or a model file under its unfinished names too."""
    if not ours(path):
        return []
    if path.is_dir():
        return [p for p in path.rglob("*") if p.is_file()]
    names = (path, path.with_name(path.name + ".part"), path.with_suffix(".part"))
    return [p for p in names if p.is_file()]


def downloads() -> list[Path]:
    """Every file here that Fairy fetched herself, by her notes or as the library lists it, and none of the user's."""
    from .model_files import Library  # It uses this module

    library = Library()
    listed = library.listed()
    theirs = {p for m in listed if not m.owned for p in (m.path, m.mmproj)}
    files = [p for text in noted() for p in files_at(Path(text))]
    for m in listed:
        if m.owned:
            files += library.files_of(m) + [p for p in (m.path, m.mmproj) if p and p.parent == m.path.parent]
    return [p for p in dict.fromkeys(files) if p.is_file() and p not in theirs]


def total(files) -> int:
    return sum(p.stat().st_size for p in files if p.is_file())


def clean(ask, tell) -> None:
    """Delete what Fairy downloaded if `ask(files)` says so; `tell(removed)` hears of what could not be deleted."""
    (paths.data_dir() / "setup.json").unlink(missing_ok=True)  # What the installer left to download
    files = downloads()
    if files and not ask(files):
        return  # The notes stay, for the next time
    done = erase(files)
    for path in files:
        tidy(path)
    left = [text for text in noted() if files_at(Path(text))]
    left += [str(p) for p in done.left if ours(p) and str(p) not in left]
    if left:
        write(left)
        tell(done)
    else:
        ledger().unlink(missing_ok=True)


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
                # An engine from another folder ends with Fairy, but a moment later: wait for it as well
                engines = [c for c in process.children() if c.name().lower() == "llama-server.exe"]
                process.kill()
                found += [process, *engines]
        except (psutil.Error, OSError):
            continue
    psutil.wait_procs(found, timeout=5)


def silent() -> bool:
    """Nobody is there to answer: the uninstaller runs with /SILENT or /VERYSILENT. Also when that cannot be told."""
    import psutil

    try:
        words = psutil.Process(os.getppid()).cmdline()
    except psutil.Error:
        return True
    return any(word.upper() in ("/SILENT", "/VERYSILENT") for word in words)


def box(key: str, flags: int, files, **values) -> bool:
    """A message box in the user's language, in front; whether OK was pressed."""
    import ctypes

    from .strings import Strings

    language = "th"
    try:
        found = sqlite3.connect(f"{(paths.data_dir() / 'fairy.sqlite3').as_uri()}?mode=ro", uri=True)
        language = found.execute("SELECT value FROM preferences WHERE name='language'").fetchone()[0]
        found.close()
    except (sqlite3.Error, TypeError):  # No settings yet
        pass
    text = Strings(language)(key, count=len(files), size=f"{total(files) / 1e9:.2f}", **values)
    return ctypes.windll.user32.MessageBoxW(None, text, "Fairy AI", flags | 0x50000) == 1


def ask(files) -> bool:
    """OK deletes. Enter, Esc and the cross keep the models."""
    return not silent() and box("uninstall_models_ask", 0x121, files)


def tell(done: Removed) -> None:
    if not silent():
        box("uninstall_models_left", 0x30, done.left, first=done.left[0])


if __name__ == "__main__":
    if updates.installed():
        close_running()
        clean(ask, tell)
