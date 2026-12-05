"""Search the words inside the text files of one folder the user chose. It stays on this PC.

An SQLite FTS5 index with the `trigram` tokenizer, which finds any part of a word (also Thai, which has no spaces)
and needs no model or extra library. The index is a separate file, so a damaged one never touches the chats. Not
semantic search: it ranks by matching words.
"""

import os
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

SUFFIXES = frozenset(
    {
        ".txt",
        ".md",
        ".py",
        ".json",
        ".csv",
        ".html",
        ".htm",
        ".log",
        ".ini",
        ".toml",
        ".yaml",
        ".yml",
        ".js",
        ".ts",
        ".css",
    }
)
SKIP_FOLDERS = frozenset(
    {
        ".git",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        ".idea",
        ".vscode",
        "$RECYCLE.BIN",
        "System Volume Information",
    }
)
MIN_QUERY = 3  # The trigram tokenizer cannot match fewer characters


@dataclass(frozen=True)
class Report:
    indexed: int
    skipped: int
    reason: str = ""  # "", "limit", "time" or "stopped"


@dataclass(frozen=True)
class Hit:
    path: str
    snippet: str


class FolderIndex:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS files (path TEXT PRIMARY KEY, mtime REAL NOT NULL, size INTEGER NOT NULL);
            CREATE VIRTUAL TABLE IF NOT EXISTS docs USING fts5(path UNINDEXED, body, tokenize='trigram');
            """
        )

    def close(self) -> None:
        self.db.close()

    def forget(self) -> None:
        with self.db:
            self.db.execute("DELETE FROM files")
            self.db.execute("DELETE FROM docs")

    def build(
        self, root, *, limit_files=20_000, max_bytes=2_000_000, seconds=120.0, stop=lambda: False
    ) -> Report:
        """Index the text files under `root` (new or changed ones only); never follows links, never reads huge files."""
        root = Path(root)
        began, seen, indexed, skipped, reason = time.monotonic(), set(), 0, 0, ""
        pending = [root]
        while pending and not reason:
            folder = pending.pop()
            try:
                entries = list(os.scandir(folder))
            except OSError:
                skipped += 1
                continue
            for entry in entries:
                if stop():
                    reason = "stopped"
                    break
                if time.monotonic() - began > seconds:
                    reason = "time"
                    break
                try:
                    if entry.is_symlink():
                        continue  # A loop or a link out of the folder
                    if entry.is_dir(follow_symlinks=False):
                        if entry.name not in SKIP_FOLDERS and not entry.name.startswith("."):
                            pending.append(Path(entry.path))
                        continue
                    if Path(entry.name).suffix.lower() not in SUFFIXES:
                        continue
                    info = entry.stat(follow_symlinks=False)
                except OSError:
                    skipped += 1
                    continue
                if info.st_size > max_bytes:
                    skipped += 1
                    continue
                if len(seen) >= limit_files:
                    reason = "limit"
                    break
                seen.add(entry.path)
                row = self.db.execute(
                    "SELECT mtime, size FROM files WHERE path = ?", (entry.path,)
                ).fetchone()
                if row == (info.st_mtime, info.st_size):
                    continue
                try:
                    body = Path(entry.path).read_bytes().decode("utf-8", errors="replace")
                except OSError:
                    skipped += 1
                    continue
                with self.db:
                    self.db.execute("DELETE FROM docs WHERE path = ?", (entry.path,))
                    self.db.execute(
                        "INSERT INTO docs(path, body) VALUES (?, ?)", (entry.path, body)
                    )
                    self.db.execute(
                        "INSERT OR REPLACE INTO files VALUES (?, ?, ?)",
                        (entry.path, info.st_mtime, info.st_size),
                    )
                indexed += 1
        if not reason:  # A complete pass: forget files that are gone
            gone = [
                p
                for (p,) in self.db.execute("SELECT path FROM files")
                if p not in seen and p.startswith(str(root))
            ]
            with self.db:
                for path in gone:
                    self.db.execute("DELETE FROM docs WHERE path = ?", (path,))
                    self.db.execute("DELETE FROM files WHERE path = ?", (path,))
        return Report(indexed, skipped, reason)

    def search(self, query: str, limit: int = 8) -> list[Hit]:
        """Files containing the words (every word must appear, any part of a word counts), best match first."""
        words = [w.replace('"', "") for w in query.split() if len(w.replace('"', "")) >= MIN_QUERY]
        if not words:
            return []
        match = " AND ".join(
            f'"{word}"' for word in words
        )  # Quoted: no FTS operator in the query is ever read as one
        try:
            rows = self.db.execute(
                "SELECT path, snippet(docs, 1, '[', ']', '…', 12) FROM docs WHERE docs MATCH ? ORDER BY rank LIMIT ?",
                (match, limit),
            ).fetchall()
        except sqlite3.Error:
            return []
        return [Hit(path, " ".join(snippet.split())) for path, snippet in rows]


import re  # noqa: E402

INDEX_CMD = re.compile(r"^\s*(?:จัดดัชนีโฟลเดอร์|index folder)\s+(.+?)\s*$", re.I)
SEARCH_CMD = re.compile(r"^\s*(?:ค้นไฟล์|ค้นหาในไฟล์|search files)\s+(.+?)\s*$", re.I)
FORGET_CMD = re.compile(r"^\s*(?:ลืมดัชนีโฟลเดอร์|forget folder index)\s*$", re.I)


def command(text: str):
    """("index", folder) / ("search", words) / ("forget", "") for the three chat commands, else None."""
    for name, pattern in (("index", INDEX_CMD), ("search", SEARCH_CMD), ("forget", FORGET_CMD)):
        if match := pattern.match(text or ""):
            return name, (match[1].strip().strip('"') if match.groups() else "")
    return None
