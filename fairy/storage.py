import json
import sqlite3
import time
from contextlib import closing, contextmanager
from datetime import date, datetime
from pathlib import Path

from . import routines
from .core import DEFAULT_ENDPOINTS, Conversation, Failure, FairyError, Message, Profile, Provider
from .desktop_learning import HINTS, TASK_HINTS
from .memory import MAX_COUNT, MAX_LENGTH, Memory, clean_category, outdated, with_date
from .persona import Persona
from .tolerant import MAX_ALIASES, MAX_HEARD, MAX_MEANT


class Storage:
    def __init__(self, file: Path) -> None:
        file.parent.mkdir(parents=True, exist_ok=True)
        self.folder = file.parent  # Where Fairy keeps the user's own files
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
                CREATE TABLE IF NOT EXISTS usage (
                    id INTEGER PRIMARY KEY,
                    at INTEGER NOT NULL, day TEXT NOT NULL, hour INTEGER NOT NULL,
                    message INTEGER REFERENCES messages(id) ON DELETE SET NULL,
                    kind TEXT NOT NULL, model TEXT NOT NULL, local INTEGER NOT NULL,
                    tokens_in INTEGER NOT NULL, tokens_out INTEGER NOT NULL,
                    exact INTEGER NOT NULL, seconds REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS usage_by_day ON usage(day);
                CREATE TABLE IF NOT EXISTS aliases (
                    id INTEGER PRIMARY KEY, heard TEXT NOT NULL, meant TEXT NOT NULL,
                    at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY, text TEXT NOT NULL, at INTEGER NOT NULL,
                    source TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS unlearned (  -- Replies whose turn memories are still to be picked from
                    response INTEGER PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
                    endpoint TEXT NOT NULL, day TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS activity (
                    id INTEGER PRIMARY KEY, at INTEGER NOT NULL, kind TEXT NOT NULL,
                    detail TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS diary (
                    day TEXT PRIMARY KEY, text TEXT NOT NULL, at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS stickers (key TEXT PRIMARY KEY, at INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS desktop_routes (
                    app TEXT NOT NULL, role TEXT NOT NULL, name TEXT NOT NULL, route TEXT NOT NULL,
                    ok INTEGER NOT NULL DEFAULT 0, fail INTEGER NOT NULL DEFAULT 0,
                    ms INTEGER NOT NULL DEFAULT 0, at INTEGER NOT NULL,
                    PRIMARY KEY (app, role, name, route)
                );
                CREATE TABLE IF NOT EXISTS desktop_lessons (
                    task TEXT NOT NULL, outcome TEXT NOT NULL, count INTEGER NOT NULL,
                    PRIMARY KEY (task, outcome)
                );
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY, kind TEXT NOT NULL, text TEXT NOT NULL,
                    hour INTEGER NOT NULL, minute INTEGER NOT NULL, weekday INTEGER,
                    once_at TEXT, created TEXT NOT NULL, last_run TEXT,
                    enabled INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS routines (
                    name TEXT PRIMARY KEY, goal TEXT NOT NULL, steps TEXT NOT NULL,
                    uses INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS project_tasks (
                    folder TEXT PRIMARY KEY, report TEXT NOT NULL DEFAULT '',
                    sources TEXT NOT NULL DEFAULT '[]', checked TEXT NOT NULL DEFAULT '',
                    note TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS desktop_playbooks (
                    id INTEGER PRIMARY KEY,
                    family TEXT NOT NULL,
                    app_hint TEXT NOT NULL DEFAULT '',
                    goal TEXT NOT NULL,
                    steps TEXT NOT NULL,
                    steps_count INTEGER NOT NULL DEFAULT 1,
                    seconds REAL NOT NULL DEFAULT 0,
                    uses INTEGER NOT NULL DEFAULT 1,
                    verified INTEGER NOT NULL DEFAULT 0,
                    created INTEGER NOT NULL,
                    last_used INTEGER NOT NULL
                );
                """)
            with self.db:
                have = {row[1] for row in self.db.execute("PRAGMA table_info(memories)")}
                for name, definition in (
                    ("category", "TEXT NOT NULL DEFAULT ''"),
                    ("importance", "INTEGER NOT NULL DEFAULT 3"),
                    ("uses", "INTEGER NOT NULL DEFAULT 0"),
                    ("last_used", "INTEGER NOT NULL DEFAULT 0"),
                    ("replaced_by", "INTEGER NOT NULL DEFAULT 0"),  # The newer fact, while it can be undone
                ):
                    if name not in have:
                        self.db.execute(f"ALTER TABLE memories ADD COLUMN {name} {definition}")
                columns = {row[1] for row in self.db.execute("PRAGMA table_info(messages)")}
                if "sources" not in columns:
                    self.db.execute(
                        "ALTER TABLE messages ADD COLUMN sources TEXT NOT NULL DEFAULT '[]'"
                    )
                self.db.execute(
                    "UPDATE messages SET status = 'interrupted' WHERE status = 'active'"
                )
                # Counts older than about a year are of no use; the numbers are small anyway.
                self.db.execute("DELETE FROM usage WHERE at < ?", (int(time.time()) - 400 * 86400,))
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

    def backup(self, keep: int = 7, today: date | None = None) -> bool:
        """One copy of the database a day beside it, the newest `keep` kept. False if it could not be."""
        folder = self.folder / "backups"
        target = folder / f"fairy-{(today or date.today()).isoformat()}.sqlite3"
        partial = target.with_suffix(".partial")
        try:
            folder.mkdir(exist_ok=True)
            if not target.exists():
                # A damaged database must not push the good copies out.
                if self.db.execute("PRAGMA quick_check(1)").fetchone()[0] != "ok":
                    return False
                partial.unlink(missing_ok=True)
                with closing(sqlite3.connect(partial)) as copy:
                    self.db.backup(copy)
                partial.replace(target)
            for old in sorted(folder.glob("fairy-????-??-??.sqlite3"))[:-keep]:
                old.unlink()
        except (OSError, sqlite3.Error):
            return False
        return True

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
                SELECT m.role, m.content, m.status, m.sources, u.tokens_in, u.tokens_out,
                       u.seconds, u.exact
                FROM messages m LEFT JOIN (
                    SELECT message, SUM(tokens_in) AS tokens_in, SUM(tokens_out) AS tokens_out,
                           SUM(seconds) AS seconds, MIN(exact) AS exact
                    FROM usage WHERE message IS NOT NULL GROUP BY message
                ) u ON u.message = m.id
                WHERE m.conversation = ? ORDER BY m.id DESC LIMIT ?
                """,
                (conversation, -1 if limit is None else limit),
            ).fetchall()
        return [
            Message(
                role,
                content,
                status,
                tuple(map(tuple, json.loads(sources))),
                usage=(tin, tout, seconds, bool(exact)) if tin is not None else (),
            )
            for role, content, status, sources, tin, tout, seconds, exact in reversed(rows)
        ]

    def record_usage(self, calls, message: int | None = None, *, now: float | None = None) -> None:
        """Keep what model requests cost: numbers only, never the text."""
        at = time.time() if now is None else now
        moment = datetime.fromtimestamp(at)
        rows = [
            (
                int(at),
                moment.strftime("%Y-%m-%d"),
                moment.hour,
                message,
                call.kind,
                call.model,
                int(call.local),
                call.tokens_in,
                call.tokens_out,
                int(call.exact),
                round(call.seconds, 2),
            )
            for call in calls
        ]
        if rows:
            with self.transaction() as db:
                db.executemany(
                    "INSERT INTO usage(at, day, hour, message, kind, model, local, tokens_in, "
                    "tokens_out, exact, seconds) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    rows,
                )

    def usage_totals(self, first: str, last: str) -> dict:
        """Totals for the days first..last (YYYY-MM-DD, both included)."""
        with self.transaction() as db:
            row = db.execute(
                "SELECT COALESCE(SUM(tokens_in), 0), COALESCE(SUM(tokens_out), 0), COUNT(*), "
                "COALESCE(SUM(seconds), 0), COALESCE(SUM(exact), 0) FROM usage "
                "WHERE day BETWEEN ? AND ?",
                (first, last),
            ).fetchone()
        return dict(zip(("tokens_in", "tokens_out", "calls", "seconds", "exact"), row))

    def usage_series(self, first: str, last: str, *, hourly: bool = False) -> list[tuple]:
        """(day or hour, tokens in, tokens out) for the days first..last, in order."""
        key = "hour" if hourly else "day"
        with self.transaction() as db:
            return db.execute(
                f"SELECT {key}, SUM(tokens_in), SUM(tokens_out) FROM usage "
                f"WHERE day BETWEEN ? AND ? GROUP BY {key} ORDER BY {key}",
                (first, last),
            ).fetchall()

    def usage_models(self, first: str, last: str) -> list[tuple]:
        """(model, local, tokens in, tokens out, calls), the biggest first."""
        with self.transaction() as db:
            return db.execute(
                "SELECT model, MAX(local), SUM(tokens_in), SUM(tokens_out), COUNT(*) FROM usage "
                "WHERE day BETWEEN ? AND ? GROUP BY model "
                "ORDER BY SUM(tokens_in + tokens_out) DESC",
                (first, last),
            ).fetchall()

    def usage_kinds(self, first: str, last: str) -> list[tuple]:
        """(kind, tokens in, tokens out, calls), the biggest first."""
        with self.transaction() as db:
            return db.execute(
                "SELECT kind, SUM(tokens_in), SUM(tokens_out), COUNT(*) FROM usage "
                "WHERE day BETWEEN ? AND ? GROUP BY kind ORDER BY SUM(tokens_in + tokens_out) DESC",
                (first, last),
            ).fetchall()

    def local_chat_models(self) -> list[str]:
        """The models on this PC that answered chats, the most used first."""
        with self.transaction() as db:
            rows = db.execute(
                "SELECT model FROM usage WHERE local = 1 AND kind = 'chat' GROUP BY model ORDER BY COUNT(*) DESC"
            ).fetchall()
        return [name for (name,) in rows]

    def memories(self) -> list[tuple[int, str, int, str]]:
        """(id, text, saved at, source) of everything Fairy was asked to remember, oldest first."""
        with self.transaction() as db:
            return db.execute(
                "SELECT id, text, at, source FROM memories WHERE replaced_by = 0 ORDER BY id"
            ).fetchall()

    def memory_items(self) -> list[Memory]:
        """Everything Fairy remembers with its category, importance and use, oldest first."""
        with self.transaction() as db:
            rows = db.execute(
                "SELECT m.id, m.text, m.at, m.source, m.category, m.importance, m.uses, m.last_used, "
                "COALESCE(o.text, '') FROM memories m LEFT JOIN memories o ON o.replaced_by = m.id "
                "WHERE m.replaced_by = 0 ORDER BY m.id"
            ).fetchall()
        return [Memory(*row[:4], clean_category(row[4], row[1]), *row[5:]) for row in rows]

    def touch_memories(self, ids, now: int | None = None) -> None:
        """Note that these memories were given to the model, so useful ones stay near the top."""
        stamp = int(time.time()) if now is None else now
        with self.transaction() as db:
            db.executemany(
                "UPDATE memories SET uses = uses + 1, last_used = ? WHERE id = ?",
                [(stamp, row_id) for row_id in ids],
            )

    def desktop_lessons(self) -> list[tuple[str, str, int]]:
        with self.transaction() as db:
            return db.execute("SELECT task, outcome, count FROM desktop_lessons").fetchall()

    def record_desktop_lessons(self, events) -> None:
        valid = {
            (task, outcome) for task, outcome in events if task in TASK_HINTS and outcome in HINTS
        }
        if valid:
            with self.transaction() as db:
                db.executemany(
                    "INSERT INTO desktop_lessons VALUES (?, ?, 1) "
                    "ON CONFLICT(task, outcome) DO UPDATE SET count = MIN(count + 1, 10000)",
                    sorted(valid),
                )

    KEEP_ROUTES = 800

    def desktop_routes(self) -> list[tuple]:
        """(app, role, name, route, ok, fail, ms, at): how pressing each control has gone."""
        with self.transaction() as db:
            return db.execute(
                "SELECT app, role, name, route, ok, fail, ms, at FROM desktop_routes"
            ).fetchall()

    def record_routes(self, events, now: int | None = None) -> None:
        """events: (app, role, name, route, worked, milliseconds). Only the newest 800 controls are kept."""
        stamp = int(time.time()) if now is None else now
        with self.transaction() as db:
            for app, role, name, route, worked, ms in events:
                db.execute(
                    "INSERT INTO desktop_routes(app, role, name, route, ok, fail, ms, at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(app, role, name, route) DO UPDATE SET "
                    "ok = MIN(ok + excluded.ok, 10000), fail = MIN(fail + excluded.fail, 10000), "
                    "ms = (ms + excluded.ms) / 2, at = excluded.at",
                    (app[:40], role[:40], name[:60], route, int(worked), int(not worked), int(ms), stamp),
                )
            db.execute(
                "DELETE FROM desktop_routes WHERE rowid NOT IN "
                "(SELECT rowid FROM desktop_routes ORDER BY at DESC, rowid DESC LIMIT ?)",
                (self.KEEP_ROUTES,),
            )

    def save_desktop_playbook(self, playbook: dict, *, keep: int = 1000) -> int | None:
        """Upsert a sanitized desktop playbook and prune rows beyond `keep`."""
        if not isinstance(playbook, dict):
            return None
        raw_goal = playbook.get("goal", "")
        if not isinstance(raw_goal, str):
            return None
        goal = raw_goal.strip()[:300]
        raw_steps = playbook.get("steps")
        if (
            not goal
            or not isinstance(raw_steps, (list, tuple))
            or not raw_steps
            or not all(isinstance(step, dict) for step in raw_steps)
        ):
            return None
        steps_list = list(raw_steps)
        steps_json = json.dumps(steps_list, ensure_ascii=False)
        family = str(playbook.get("family") or "general").strip()[:40] or "general"
        app_hint = str(playbook.get("app_hint") or "").strip()[:60]
        steps_count = max(1, int(playbook.get("steps_count") or len(steps_list)))
        seconds = round(max(0.0, float(playbook.get("seconds") or 0.0)), 2)
        verified = 1 if bool(playbook.get("verified")) else 0
        stamp = int(time.time())
        keep_limit = max(1, int(keep))
        goal_key = goal.casefold()
        with self.transaction() as db:
            existing = None
            for row in db.execute(
                "SELECT id, goal, steps_count FROM desktop_playbooks"
            ).fetchall():
                if str(row[1]).strip().casefold() == goal_key:
                    existing = (int(row[0]), int(row[2]))
                    break
            if existing is not None:
                row_id, old_steps_count = existing
                if verified or steps_count <= old_steps_count:
                    db.execute(
                        "UPDATE desktop_playbooks SET family = ?, app_hint = ?, goal = ?, "
                        "steps = ?, steps_count = ?, seconds = ?, uses = uses + 1, "
                        "verified = MAX(verified, ?), last_used = ? WHERE id = ?",
                        (
                            family,
                            app_hint,
                            goal,
                            steps_json,
                            steps_count,
                            seconds,
                            verified,
                            stamp,
                            row_id,
                        ),
                    )
                else:
                    db.execute(
                        "UPDATE desktop_playbooks SET uses = uses + 1, "
                        "verified = MAX(verified, ?), last_used = ? WHERE id = ?",
                        (verified, stamp, row_id),
                    )
            else:
                uses = max(1, int(playbook.get("uses") or 1))
                created = int(playbook.get("created") or stamp)
                last_used = int(playbook.get("last_used") or stamp)
                inserted = db.execute(
                    "INSERT INTO desktop_playbooks("
                    "family, app_hint, goal, steps, steps_count, seconds, "
                    "uses, verified, created, last_used"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        family,
                        app_hint,
                        goal,
                        steps_json,
                        steps_count,
                        seconds,
                        uses,
                        verified,
                        created,
                        last_used,
                    ),
                ).lastrowid
                assert inserted is not None
                row_id = int(inserted)
            db.execute(
                "DELETE FROM desktop_playbooks WHERE id NOT IN ("
                "SELECT id FROM desktop_playbooks "
                "ORDER BY verified DESC, last_used DESC, uses DESC LIMIT ?"
                ")",
                (keep_limit,),
            )
        return row_id

    def desktop_playbooks(self, limit: int = 100) -> list[dict]:
        """Saved desktop playbooks ordered by verification, reuse count, and recency."""
        if limit <= 0:
            return []
        with self.transaction() as db:
            rows = db.execute(
                "SELECT id, family, app_hint, goal, steps, steps_count, seconds, "
                "uses, verified, created, last_used FROM desktop_playbooks "
                "ORDER BY verified DESC, uses DESC, last_used DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
        found: list[dict] = []
        for (
            row_id,
            family,
            app_hint,
            goal,
            raw_steps,
            steps_count,
            seconds,
            uses,
            verified,
            created,
            last_used,
        ) in rows:
            try:
                parsed = json.loads(raw_steps)
            except (TypeError, ValueError):
                continue
            if (
                not isinstance(parsed, list)
                or not parsed
                or not all(isinstance(step, dict) for step in parsed)
            ):
                continue
            found.append(
                {
                    "id": int(row_id),
                    "family": str(family),
                    "app_hint": str(app_hint),
                    "goal": str(goal),
                    "steps": parsed,
                    "steps_count": int(steps_count),
                    "seconds": float(seconds),
                    "uses": int(uses),
                    "verified": bool(verified),
                    "created": int(created),
                    "last_used": int(last_used),
                }
            )
        return found

    def delete_desktop_playbooks(self) -> None:
        with self.transaction() as db:
            db.execute("DELETE FROM desktop_playbooks")

    def set_memory_category(self, row_id: int, category: str) -> None:
        with self.transaction() as db:
            row = db.execute("SELECT text FROM memories WHERE id = ?", (row_id,)).fetchone()
            if row is not None:  # A category that does not exist falls back to what the words say
                db.execute(
                    "UPDATE memories SET category = ? WHERE id = ?",
                    (clean_category(category, row[0]), row_id),
                )

    def add_memory(
        self, text: str, source: str = "user", category: str = "", importance: int = 3, replaces: str = ""
    ) -> tuple[str, int | None]:
        """Keep one memory: ("added" | "exists" | "full", its id).

        A fact that it makes untrue (`replaces`, else what the words say) steps aside and can be brought back.
        """
        text = with_date(text)[:MAX_LENGTH]
        category = clean_category(category, text)
        importance = max(1, min(5, int(importance)))
        with self.transaction() as db:
            rows = db.execute("SELECT id, text FROM memories WHERE replaced_by = 0 ORDER BY id").fetchall()
            for row_id, other in rows:
                if other.casefold() == text.casefold():
                    return "exists", row_id
            replaces = replaces or outdated(text, [other for _, other in rows])
            old = next((row_id for row_id, other in rows if other == replaces), 0)
            if len(rows) >= MAX_COUNT and not old:
                return "full", None
            row_id = db.execute(
                "INSERT INTO memories(text, at, source, category, importance) VALUES (?, ?, ?, ?, ?)",
                (text, int(time.time()), source, category, importance),
            ).lastrowid
            if old:
                db.execute("DELETE FROM memories WHERE replaced_by = ?", (old,))  # One step back is enough
                db.execute("UPDATE memories SET replaced_by = ? WHERE id = ?", (row_id, old))
        return "added", row_id

    def update_memory(self, row_id: int, text: str) -> bool:
        text = with_date(text)[:MAX_LENGTH]
        if not text:
            return False
        with self.transaction() as db:
            return (
                db.execute("UPDATE memories SET text = ? WHERE id = ?", (text, row_id)).rowcount > 0
            )

    def delete_memory(self, row_id: int) -> None:
        """Forget it, with the older fact it took the place of."""
        with self.transaction() as db:
            db.execute("DELETE FROM memories WHERE ? IN (id, replaced_by)", (row_id,))

    def undo_memory(self, row_id: int) -> None:
        """Forget it and bring back the fact it took the place of."""
        with self.transaction() as db:
            db.execute("DELETE FROM memories WHERE id = ?", (row_id,))
            db.execute("UPDATE memories SET replaced_by = 0 WHERE replaced_by = ?", (row_id,))

    KEEP_UNLEARNED = 30

    def wait_to_learn(self, response: int, endpoint: str, day: date | None = None) -> None:
        """Note that memories are still to be picked from this turn, and which model it was told to."""
        with self.transaction() as db:
            db.execute(
                "INSERT OR REPLACE INTO unlearned VALUES (?, ?, ?)",
                (response, endpoint, (day or date.today()).isoformat()),
            )
            db.execute(
                "DELETE FROM unlearned WHERE response NOT IN "
                "(SELECT response FROM unlearned ORDER BY response DESC LIMIT ?)",
                (self.KEEP_UNLEARNED,),
            )

    def turns_to_learn(self, endpoint: str | None = None) -> list[tuple[int, date, str, str]]:
        """(reply's id, day, what the user said, the reply), oldest first; only what `endpoint` was told, if given."""
        with self.transaction() as db:
            rows = db.execute(
                "SELECT w.response, w.day, (SELECT content FROM messages WHERE conversation = m.conversation "
                "AND id < m.id AND role = 'user' ORDER BY id DESC LIMIT 1), m.content "
                "FROM unlearned w JOIN messages m ON m.id = w.response "
                "WHERE ? IS NULL OR w.endpoint = ? ORDER BY w.response",
                (endpoint, endpoint),
            ).fetchall()
        return [(row, date.fromisoformat(day), said, reply) for row, day, said, reply in rows if said]

    def learned(self, responses) -> None:
        with self.transaction() as db:
            db.executemany("DELETE FROM unlearned WHERE response = ?", [(row,) for row in responses])

    # -- the workroom: what Fairy did, the diary written from it, the stickers earned ----------------

    KEEP_ACTIVITY_DAYS = 60

    def add_activity(self, kind: str, detail: str = "", now: int | None = None) -> None:
        """Note one thing Fairy did (kept only on this PC; old notes are dropped after 60 days)."""
        stamp = int(time.time()) if now is None else now
        with self.transaction() as db:
            db.execute(
                "INSERT INTO activity(at, kind, detail) VALUES (?, ?, ?)",
                (stamp, kind[:24], " ".join(detail.split())[:120]),
            )
            db.execute(
                "DELETE FROM activity WHERE at < (SELECT MAX(at) FROM activity) - ?",
                (self.KEEP_ACTIVITY_DAYS * 86400,),
            )

    def activities(self, since: int, limit: int = 50) -> list[tuple[int, str, str]]:
        """(when, kind, detail) of what Fairy did since `since`, newest first."""
        with self.transaction() as db:
            return db.execute(
                "SELECT at, kind, detail FROM activity WHERE at >= ? ORDER BY id DESC LIMIT ?",
                (since, limit),
            ).fetchall()

    def activity_counts(self, first: int = 0, last: int = 2**62) -> dict[str, int]:
        with self.transaction() as db:
            rows = db.execute(
                "SELECT kind, COUNT(*) FROM activity WHERE at >= ? AND at < ? GROUP BY kind",
                (first, last),
            ).fetchall()
        return dict(rows)

    def diary_entry(self, day: str) -> str | None:
        with self.transaction() as db:
            row = db.execute("SELECT text FROM diary WHERE day = ?", (day,)).fetchone()
        return row[0] if row else None

    def save_diary(self, day: str, text: str) -> None:
        with self.transaction() as db:
            db.execute(
                "INSERT OR IGNORE INTO diary(day, text, at) VALUES (?, ?, ?)",
                (day, text, int(time.time())),
            )

    def diary_days(self) -> list[str]:
        """The days that have anything to read, newest first."""
        with self.transaction() as db:
            rows = db.execute(
                "SELECT DISTINCT date(at, 'unixepoch', 'localtime') FROM activity "
                "UNION SELECT day FROM diary ORDER BY 1 DESC"
            ).fetchall()
        return [row[0] for row in rows]

    def stickers(self) -> list[tuple[str, int]]:
        with self.transaction() as db:
            return db.execute("SELECT key, at FROM stickers ORDER BY at, key").fetchall()

    def earn_sticker(self, key: str) -> bool:
        """True only the first time."""
        with self.transaction() as db:
            return (
                db.execute(
                    "INSERT OR IGNORE INTO stickers(key, at) VALUES (?, ?)", (key, int(time.time()))
                ).rowcount
                > 0
            )

    def clear_workroom(self) -> None:
        with self.transaction() as db:
            db.execute("DELETE FROM activity")
            db.execute("DELETE FROM diary")
            db.execute("DELETE FROM stickers")
            db.execute("DELETE FROM desktop_routes")
            db.execute("DELETE FROM desktop_playbooks")

    def aliases(self) -> list[tuple[int, str, str, int]]:
        """(id, heard, meant, saved at): words the user taught Fairy, oldest first."""
        with self.transaction() as db:
            return db.execute("SELECT id, heard, meant, at FROM aliases ORDER BY id").fetchall()

    def add_alias(self, heard: str, meant: str) -> tuple[str, int | None]:
        """Teach a word: ("added" | "updated" | "full", its id). The same word is replaced."""
        heard, meant = " ".join(heard.split())[:MAX_HEARD], " ".join(meant.split())[:MAX_MEANT]
        with self.transaction() as db:
            for row_id, other in db.execute("SELECT id, heard FROM aliases"):
                if other.casefold() == heard.casefold():
                    db.execute(
                        "UPDATE aliases SET meant = ?, at = ? WHERE id = ?",
                        (meant, int(time.time()), row_id),
                    )
                    return "updated", row_id
            if db.execute("SELECT COUNT(*) FROM aliases").fetchone()[0] >= MAX_ALIASES:
                return "full", None
            row_id = db.execute(
                "INSERT INTO aliases(heard, meant, at) VALUES (?, ?, ?)",
                (heard, meant, int(time.time())),
            ).lastrowid
        return "added", row_id

    def delete_alias(self, row_id: int) -> None:
        with self.transaction() as db:
            db.execute("DELETE FROM aliases WHERE id = ?", (row_id,))

    def clear_memories(self) -> None:
        with self.transaction() as db:
            db.execute("DELETE FROM memories")
            db.execute("DELETE FROM unlearned")  # Or what was said before would come back

    def clear_usage(self) -> None:
        with self.transaction() as db:
            db.execute("DELETE FROM usage")

    def other_turns(self, conversation: int | None, limit: int = 600) -> list[Message]:
        """The newest finished messages of every other chat, oldest first."""
        with self.transaction() as db:
            rows = db.execute(
                "SELECT role, content FROM messages WHERE conversation IS NOT ? AND status = 'complete' ORDER BY id DESC LIMIT ?",
                (conversation, limit),
            ).fetchall()
        return [Message(role, content) for role, content in reversed(rows)]

    def new_conversation(self, title: str) -> int:
        with self.transaction() as db:
            return db.execute(
                "INSERT INTO conversations(title) VALUES (?)", (title[:72],)
            ).lastrowid

    def untitled(self, conversation: int | None) -> tuple[str, str] | None:
        """(question, answer) of a chat that is still on its first turn and still named after its first question."""
        if conversation is None:
            return None
        with self.transaction() as db:
            rows = db.execute(
                "SELECT role, content, status FROM messages WHERE conversation = ? ORDER BY id LIMIT 3",
                (conversation,),
            ).fetchall()
            title = db.execute(
                "SELECT title FROM conversations WHERE id = ?", (conversation,)
            ).fetchone()
        if len(rows) != 2 or title is None or rows[1][2] != "complete" or rows[0][0] != "user":
            return None
        if title[0] != " ".join(rows[0][1].split())[:72]:
            return None  # Someone already named it
        return rows[0][1], rows[1][1]

    def retitle(self, conversation: int, old: str, new: str) -> bool:
        """Rename only when the name is still the one it was given at the start."""
        with self.transaction() as db:
            return bool(
                db.execute(
                    "UPDATE conversations SET title = ? WHERE id = ? AND title = ?",
                    (new[:72], conversation, old[:72]),
                ).rowcount
            )

    def add_job(self, job, now) -> int:
        with self.transaction() as db:
            row = db.execute(
                "INSERT INTO jobs(kind, text, hour, minute, weekday, once_at, created) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    job.kind,
                    job.text[:300],
                    job.hour,
                    job.minute,
                    job.weekday,
                    job.once_at.isoformat() if job.once_at else None,
                    now.isoformat(),
                ),
            ).lastrowid
        assert row is not None
        return row

    def jobs(self) -> list:
        from datetime import datetime

        from .schedule import Job, JobRow

        with self.transaction() as db:
            rows = db.execute(
                "SELECT id, kind, text, hour, minute, weekday, once_at, created, last_run, enabled FROM jobs ORDER BY id"
            ).fetchall()
        return [
            JobRow(
                r[0],
                Job(r[1], r[2], r[3], r[4], r[5], datetime.fromisoformat(r[6]) if r[6] else None),
                datetime.fromisoformat(r[7]),
                datetime.fromisoformat(r[8]) if r[8] else None,
                bool(r[9]),
            )
            for r in rows
        ]

    def mark_job_run(self, job_id: int, when, *, finished: bool = False) -> None:
        with self.transaction() as db:
            db.execute(
                "UPDATE jobs SET last_run = ?, enabled = CASE WHEN ? THEN 0 ELSE enabled END WHERE id = ?",
                (when.isoformat(), int(finished), job_id),
            )

    def save_routine(self, name: str, goal: str, steps: list) -> None:
        with self.transaction() as db:
            db.execute(
                "INSERT OR REPLACE INTO routines(name, goal, steps, created) VALUES (?, ?, ?, datetime('now'))",
                (name[:40], goal[:300], json.dumps(steps, ensure_ascii=False)),
            )

    def routines(self) -> list[tuple[str, str, list]]:
        """(name, goal, steps) of each saved routine whose steps still read back as safe."""
        found = []
        with self.transaction() as db:
            rows = db.execute("SELECT name, goal, steps FROM routines ORDER BY name").fetchall()
        for name, goal, steps in rows:
            if (kept := routines.loads(steps)) is not None:
                found.append((name, goal, kept))
        return found

    def delete_routine(self, name: str) -> None:
        with self.transaction() as db:
            db.execute("DELETE FROM routines WHERE name = ?", (name,))

    def delete_job(self, job_id: int) -> None:
        with self.transaction() as db:
            db.execute("DELETE FROM jobs WHERE id = ?", (job_id,))

    def begin_turn(
        self, conversation: int | None, prompt: str, *, user_status="complete"
    ) -> tuple[int, int]:
        with self.transaction() as db:
            if conversation is None:
                title = " ".join(prompt.split())
                conversation = db.execute(
                    "INSERT INTO conversations(title) VALUES (?)", (title[:72],)
                ).lastrowid
                assert conversation is not None
            db.execute(
                "INSERT INTO messages(conversation, role, content, status) VALUES (?, ?, ?, ?)",
                (conversation, "user", prompt, user_status),
            )
            response = db.execute(
                "INSERT INTO messages(conversation, role, content, status) VALUES (?, ?, ?, ?)",
                (conversation, "assistant", "", "active"),
            ).lastrowid
        assert response is not None
        return conversation, response

    def add_remark(self, conversation: int | None, text: str, status: str = "complete") -> int:
        """A message Fairy started by itself (no question before it); returns the conversation's id."""
        with self.transaction() as db:
            if conversation is None:
                conversation = db.execute(
                    "INSERT INTO conversations(title) VALUES (?)",
                    ("ชวนคุย · " + " ".join(text.split())[:48],),
                ).lastrowid
                assert conversation is not None
            db.execute(
                "INSERT INTO messages(conversation, role, content, status) VALUES (?, ?, ?, ?)",
                (conversation, "assistant", text, status),
            )
        return conversation

    def finish_turn(
        self, response: int, content: str, status: str, *, sources=(), project_record=None
    ) -> None:
        with self.transaction() as db:
            saved = db.execute(
                "UPDATE messages SET content = ?, status = ?, sources = ? WHERE id = ? AND status = 'active'",
                (content, status, json.dumps(sources, ensure_ascii=False), response),
            )
            if saved.rowcount and project_record is not None:
                folder, report = project_record
                db.execute(
                    """INSERT INTO project_tasks (folder, report, sources, checked) VALUES (?, ?, ?, ?)
                    ON CONFLICT(folder) DO UPDATE SET report=excluded.report,
                    sources=excluded.sources, checked=excluded.checked""",
                    (
                        folder,
                        report,
                        json.dumps(sources, ensure_ascii=False),
                        datetime.now().isoformat(timespec="minutes"),
                    ),
                )

    def all_project_notes(self, limit: int = 5) -> list[tuple[str, str]]:
        """(folder, note) for workspaces with a saved work note."""
        with self.transaction() as db:
            rows = db.execute(
                "SELECT folder, note FROM project_tasks WHERE TRIM(note) != '' LIMIT ?",
                (limit,),
            ).fetchall()
        return [(str(folder), str(note)) for folder, note in rows]

    def project_task(self, folder: str):
        with self.transaction() as db:
            row = db.execute(
                "SELECT report, sources, checked, note FROM project_tasks WHERE folder = ?",
                (folder,),
            ).fetchone()
        if row is None:
            return "", (), "", ""
        report, sources, checked, note = row
        return report, tuple(map(tuple, json.loads(sources))), checked, note

    def set_project_note(self, folder: str, note: str) -> None:
        with self.transaction() as db:
            db.execute(
                """INSERT INTO project_tasks (folder, note) VALUES (?, ?)
                ON CONFLICT(folder) DO UPDATE SET note=excluded.note""",
                (folder, note),
            )

    def delete(self, conversation: int) -> None:
        with self.transaction() as db:
            db.execute("DELETE FROM conversations WHERE id = ?", (conversation,))

    def close(self) -> None:
        self.db.close()
