"""What Fairy did in the last 30 days, and undo for the things that can truly be undone.

Screen steps are only recorded: a click or a message sent in another program cannot be taken back. Memories Fairy
added itself and files it changed in a project can be, as long as nobody touched them since.
"""

import hashlib
import json
import re
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

from .code_tools import Workspace, WorkspaceError
from .core import FairyError
from .memory import is_secret

KEEP_SECONDS = 30 * 24 * 3600
HIDDEN = "พิมพ์ข้อความ (ซ่อนไว้)"
PRIVATE_FIELD = re.compile(r"รหัส|password|passcode|\bpin\b|\botp\b|cvv|บัตร|token|secret", re.I)


@dataclass(frozen=True)
class Entry:
    at: float
    kind: str  # goal, step, result, memory or code
    title: str
    undoable: bool = False
    key: object = None  # What undo needs: (memory id, text) or a checkpoint folder


def safe(text: str) -> str:
    """The text to keep: nothing typed into a private field, no secrets, no web address queries."""
    text = " ".join(str(text).split())
    text = re.sub(r"(https?://[^\s?#]+)[?#]\S*", r"\1", text)  # Queries can carry tokens
    if text.startswith("พิมพ์") and (PRIVATE_FIELD.search(text) or is_secret(text)):
        return HIDDEN
    if is_secret(text):
        return "(ซ่อนข้อความที่อาจเป็นความลับ)"
    return text[:300]


class Timeline:
    def __init__(self, store, code_data: Path, now=time.time):
        self.store, self.now = store, now
        self.code_data = Path(code_data)
        self.file = store.folder / "timeline.jsonl"

    @property
    def on(self) -> bool:
        return self.store.preference("timeline_on", "1") == "1"

    def goal(self, text: str) -> None:
        self._add("goal", text)

    def step(self, text: str) -> None:
        self._add("step", text)

    def result(self, text: str) -> None:
        self._add("result", text)

    def _add(self, kind: str, text: str) -> None:
        if not self.on or not text.strip():
            return
        line = json.dumps({"at": self.now(), "kind": kind, "text": safe(text)}, ensure_ascii=False)
        try:
            with self.file.open("a", encoding="utf-8") as out:
                out.write(line + "\n")
        except OSError:
            pass  # A history that cannot be written must not stop the work

    def _log(self) -> list[Entry]:
        try:
            lines = self.file.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError):
            return []
        since, kept, found = self.now() - KEEP_SECONDS, [], []
        for line in lines:
            try:
                data = json.loads(line)
                entry = Entry(float(data["at"]), str(data["kind"]), str(data["text"]))
            except (ValueError, KeyError, TypeError):
                continue
            if entry.at >= since:
                kept.append(line)
                found.append(entry)
        if len(kept) != len(lines):
            try:
                self.file.write_text("".join(f"{x}\n" for x in kept), encoding="utf-8")
            except OSError:
                pass
        return found

    def _memories(self) -> list[Entry]:
        since = self.now() - KEEP_SECONDS
        return [
            Entry(m.at, "memory", m.text, True, (m.id, m.text))
            for m in self.store.memory_items()
            if m.source == "auto" and m.at >= since
        ]

    def _changes(self) -> list[Entry]:
        since, found = self.now() - KEEP_SECONDS, []
        for folder in (self.code_data / "checkpoints").glob("*"):
            marker = next((p for p in folder.glob("*") if p.suffix in (".orig", ".new")), None)
            if marker is None:
                continue
            try:
                at = marker.stat().st_mtime if marker.suffix == ".new" else folder.stat().st_mtime
                name = marker.name.rsplit(".", 1)[0].replace("__", "/")
            except OSError:
                continue
            if at >= since:
                # Changes made before this history existed lack what a safe undo needs.
                ready = (folder / "after.sha256").is_file() and (folder / "root.txt").is_file()
                undoable = ready and not (folder / "undone").exists()
                found.append(Entry(at, "code", name, undoable, folder))
        return found

    def entries(self) -> list[Entry]:
        found = self._log() + self._changes()
        try:
            found += self._memories()
        except (FairyError, sqlite3.Error):
            pass
        return sorted(found, key=lambda e: e.at, reverse=True)

    def undo(self, entry: Entry) -> str:
        """ "done", "changed" (someone edited it since, so it is left alone) or "gone"."""
        if entry.kind == "memory":
            row, text = entry.key
            now = next((m for m in self.store.memory_items() if m.id == row), None)
            if now is None:
                return "gone"
            if now.text != text:
                return "changed"
            self.store.delete_memory(row)
            return "done"
        if entry.kind != "code":
            return "gone"
        folder: Path = entry.key
        try:
            if (folder / "undone").exists():
                return "gone"
            root = (folder / "root.txt").read_text(encoding="utf-8")
            expected = (folder / "after.sha256").read_text(encoding="utf-8").strip()
            new = next(folder.glob("*.new"), None)
            relative = (new or folder / "path.txt").read_text(encoding="utf-8")
            path = Workspace(root, self.code_data).resolve(relative, write=True)
            if not path.is_file():
                return "gone"
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                return "changed"
            if new:
                path.unlink()
            else:
                path.write_bytes(next(folder.glob("*.orig")).read_bytes())
            (folder / "undone").write_text("", encoding="utf-8")
        except (OSError, WorkspaceError, StopIteration, UnicodeError):
            return "gone"
        return "done"

    def clear(self) -> None:
        """Forget the recorded screen actions. Memories and file copies have their own places."""
        self.file.unlink(missing_ok=True)
