import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .core import DEFAULT_ENDPOINTS, Conversation, Failure, FairyError, Message, Profile, Provider
from .persona import Persona


class Storage:
    def __init__(self, file: Path) -> None:
        file.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(file)
        try:
            self.db.execute("PRAGMA foreign_keys = ON")
            self.db.execute("PRAGMA secure_delete = ON")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS preferences (name TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS profiles (
                    provider TEXT PRIMARY KEY, endpoint TEXT NOT NULL, model TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY, conversation INTEGER NOT NULL
                        REFERENCES conversations(id) ON DELETE CASCADE,
                    role TEXT NOT NULL, content TEXT NOT NULL, status TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS messages_by_conversation
                    ON messages(conversation, id);
                """)
            with self.db:
                columns = {row[1] for row in self.db.execute("PRAGMA table_info(messages)")}
                if "sources" not in columns:
                    self.db.execute(
                        "ALTER TABLE messages ADD COLUMN sources TEXT NOT NULL DEFAULT '[]'"
                    )
                self.db.execute(
                    "UPDATE messages SET status = 'interrupted' WHERE status = 'active'"
                )
        except sqlite3.Error:
            self.db.close()
            raise FairyError(Failure.STORAGE) from None

    @contextmanager
    def transaction(self):
        try:
            with self.db:
                yield self.db
        except sqlite3.Error:
            raise FairyError(Failure.STORAGE) from None

    def set_preference(self, name: str, value: str) -> None:
        with self.transaction() as db:
            db.execute("INSERT OR REPLACE INTO preferences VALUES (?, ?)", (name, value))

    def preference(self, name: str, default: str = "") -> str:
        with self.transaction() as db:
            row = db.execute("SELECT value FROM preferences WHERE name = ?", (name,)).fetchone()
        return row[0] if row else default

    def profile(self, provider: Provider) -> Profile:
        with self.transaction() as db:
            row = db.execute(
                "SELECT endpoint, model FROM profiles WHERE provider = ?", (provider,)
            ).fetchone()
        return Profile(provider, *row) if row else Profile(provider, DEFAULT_ENDPOINTS[provider])

    def persona(self) -> Persona:
        return Persona(
            address=self.preference("persona_address", "master"),
            humor=self.preference("persona_humor", "balanced"),
            detail=self.preference("persona_detail", "adaptive"),
        )

    def save_settings(
        self, profile: Profile, language: str, theme: str, *, persona: Persona | None = None
    ) -> None:
        preferences = [("provider", profile.provider), ("language", language), ("theme", theme)]
        if persona is not None:
            preferences.extend(
                [
                    ("persona_address", persona.address),
                    ("persona_humor", persona.humor),
                    ("persona_detail", persona.detail),
                ]
            )
        with self.transaction() as db:
            db.execute(
                "INSERT OR REPLACE INTO profiles VALUES (?, ?, ?)",
                (profile.provider, profile.endpoint, profile.model),
            )
            db.executemany(
                "INSERT OR REPLACE INTO preferences VALUES (?, ?)",
                preferences,
            )

    def conversations(self, query: str = "") -> list[Conversation]:
        with self.transaction() as db:
            rows = db.execute(
                """
                SELECT id, title FROM conversations c
                WHERE ? = '' OR instr(lower(title), lower(?)) OR EXISTS (
                    SELECT 1 FROM messages WHERE conversation = c.id
                    AND instr(lower(content), lower(?))
                )
                ORDER BY id DESC
                """,
                (query, query, query),
            )
            return [Conversation(*row) for row in rows]

    def messages(self, conversation: int | None, *, limit: int | None = None) -> list[Message]:
        with self.transaction() as db:
            rows = db.execute(
                """
                SELECT role, content, status, sources FROM messages WHERE conversation = ?
                ORDER BY id DESC LIMIT ?
                """,
                (conversation, -1 if limit is None else limit),
            ).fetchall()
        return [
            Message(role, content, status, tuple(map(tuple, json.loads(sources))))
            for role, content, status, sources in reversed(rows)
        ]

    def begin_turn(self, conversation: int | None, prompt: str) -> tuple[int, int]:
        with self.transaction() as db:
            if conversation is None:
                title = " ".join(prompt.split())
                conversation = db.execute(
                    "INSERT INTO conversations(title) VALUES (?)", (title[:72],)
                ).lastrowid
                assert conversation is not None
            db.execute(
                "INSERT INTO messages(conversation, role, content, status) VALUES (?, ?, ?, ?)",
                (conversation, "user", prompt, "complete"),
            )
            response = db.execute(
                "INSERT INTO messages(conversation, role, content, status) VALUES (?, ?, ?, ?)",
                (conversation, "assistant", "", "active"),
            ).lastrowid
        assert response is not None
        return conversation, response

    def finish_turn(self, response: int, content: str, status: str, *, sources=()) -> None:
        with self.transaction() as db:
            db.execute(
                "UPDATE messages SET content = ?, status = ?, sources = ? WHERE id = ? AND status = 'active'",
                (content, status, json.dumps(sources, ensure_ascii=False), response),
            )

    def delete(self, conversation: int) -> None:
        with self.transaction() as db:
            db.execute("DELETE FROM conversations WHERE id = ?", (conversation,))

    def close(self) -> None:
        self.db.close()
