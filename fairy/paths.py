"""Where Fairy keeps its things. A `portable.txt` beside Fairy.exe puts them all in the program's own `data` folder."""

import json
import os
import sqlite3
import sys
from pathlib import Path


def portable_root() -> Path | None:
    folder = Path(sys.executable).parent.parent  # <folder>\runtime\python(w).exe
    return folder if (folder / "portable.txt").is_file() else None


def data_dir() -> Path:
    if root := portable_root():
        return root / "data"
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Fairy AI"


def follow_move(data: Path) -> None:
    """Rewrite paths saved inside the portable data folder after that folder has been moved or copied."""
    note = data / "location.txt"
    try:
        old = note.read_text(encoding="utf-8") if note.is_file() else ""
        new = str(data)
        if old == new:
            return
        if old:
            _rewrite(data, old, new)
        data.mkdir(parents=True, exist_ok=True)
        note.write_text(new, encoding="utf-8")  # Last, so a failed rewrite is tried again
    except (OSError, sqlite3.Error) as error:
        from . import errorlog

        errorlog.note(error)


def _rewrite(data: Path, old: str, new: str) -> None:
    def swap(text: str) -> str:  # Plain and as written inside JSON
        for before, after in ((old, new), (json.dumps(old)[1:-1], json.dumps(new)[1:-1])):
            text = text.replace(before + os.sep, after + os.sep).replace(before + '"', after + '"')
            if text == before:
                text = after
        return text

    for name in ("models/installed.json", "install_folder.txt", "downloads.json", "engine_settings.json"):
        file = data / name
        if file.is_file():
            file.write_text(swap(file.read_text(encoding="utf-8")), encoding="utf-8")
    database = data / "fairy.sqlite3"
    if database.is_file():
        connection = sqlite3.connect(database)
        try:
            with connection:
                for key, value in connection.execute("SELECT name, value FROM preferences").fetchall():
                    if isinstance(value, str) and swap(value) != value:
                        connection.execute("UPDATE preferences SET value=? WHERE name=?", (swap(value), key))
        finally:
            connection.close()
