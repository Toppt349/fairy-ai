"""Tests for fairy.backup (1-click SQLite backup/export & inspection)."""

from __future__ import annotations

import json
import re
import sqlite3
import tempfile
import unittest
import zipfile
from contextlib import closing
from datetime import datetime
from pathlib import Path

from fairy import __version__
from fairy.backup import (
    DB_ARCHIVE_NAME,
    MANIFEST_ARCHIVE_NAME,
    default_backup_name,
    export_backup,
    inspect_backup,
)
from fairy.storage import Storage


class BackupTests(unittest.TestCase):
    def test_default_backup_name_format(self) -> None:
        fixed = datetime(2026, 12, 17, 9, 5, 3)
        self.assertEqual(default_backup_name(fixed), "fairy-backup-20261217-090503.zip")
        live = default_backup_name()
        self.assertRegex(live, r"^fairy-backup-\d{8}-\d{6}\.zip$")

    def test_live_sqlite_backup_and_manifest_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = root / "fairy.sqlite3"
            zip_path = root / "exports" / default_backup_name()

            # Keep Storage open to verify live sqlite3.Connection.backup() works cleanly.
            store = Storage(db_path)
            try:
                c1 = store.new_conversation("แชทแรก")
                c2 = store.new_conversation("งานโปรเจกต์")

                with store.transaction() as db:
                    db.execute(
                        "INSERT INTO messages (conversation, role, content, status) VALUES (?, ?, ?, ?)",
                        (c1, "user", "สวัสดี", "complete"),
                    )
                    db.execute(
                        "INSERT INTO messages (conversation, role, content, status) VALUES (?, ?, ?, ?)",
                        (c2, "user", "สรุปงานวันนี้", "complete"),
                    )
                    db.execute(
                        "INSERT INTO routines (name, goal, steps, uses, created) VALUES (?, ?, ?, ?, ?)",
                        ("เปิดข่าว", "open news", "[]", 2, "2026-12-17"),
                    )
                    db.execute(
                        "INSERT INTO routines (name, goal, steps, uses, created) VALUES (?, ?, ?, ?, ?)",
                        ("เปิดเพลง", "open music", "[]", 1, "2026-12-17"),
                    )
                    db.execute(
                        "INSERT INTO routines (name, goal, steps, uses, created) VALUES (?, ?, ?, ?, ?)",
                        ("เช็กเมล", "open mail", "[]", 0, "2026-12-17"),
                    )
                    db.execute(
                        "INSERT INTO memories (text, at, source) VALUES (?, ?, ?)",
                        ("ผู้ใช้ชอบโหมดมืด", 1700000000, "explicit"),
                    )

                manifest = export_backup(db_path, zip_path, extra_notes="สำรองก่อนอัปเดต")
            finally:
                store.db.close()

            self.assertTrue(zip_path.is_file())
            self.assertEqual(manifest["version"], __version__)
            self.assertEqual(manifest["conversations"], 2)
            self.assertEqual(manifest["routines"], 3)
            self.assertEqual(manifest["memories"], 1)
            self.assertGreaterEqual(manifest["messages"], 2)
            self.assertEqual(manifest["notes"], "สำรองก่อนอัปเดต")
            self.assertTrue(re.match(r"^\d{4}-\d{2}-\d{2}T", manifest["timestamp"]))

            # Inspecting the archive returns the same manifest.
            inspected = inspect_backup(zip_path)
            self.assertEqual(inspected, manifest)

            # Verify no credential/token/secret fields appear in manifest.json.
            with zipfile.ZipFile(zip_path, "r") as zf:
                self.assertEqual(
                    set(zf.namelist()),
                    {MANIFEST_ARCHIVE_NAME, DB_ARCHIVE_NAME},
                )
                raw_manifest_text = zf.read(MANIFEST_ARCHIVE_NAME).decode("utf-8").lower()
                for forbidden in ("api_key", "apikey", "token", "secret", "password", "credential"):
                    self.assertNotIn(forbidden, raw_manifest_text)

                # Verify extracted SQLite DB is intact and contains the expected rows.
                restored = root / "restored.sqlite3"
                restored.write_bytes(zf.read(DB_ARCHIVE_NAME))
                with closing(sqlite3.connect(restored)) as conn:
                    self.assertEqual(conn.execute("PRAGMA quick_check(1)").fetchone()[0], "ok")
                    self.assertEqual(conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0], 2)
                    self.assertEqual(conn.execute("SELECT COUNT(*) FROM routines").fetchone()[0], 3)
                    self.assertEqual(conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0], 1)

    def test_inspect_rejects_zip_slip_and_unsafe_paths(self) -> None:
        valid_manifest = json.dumps(
            {
                "version": __version__,
                "timestamp": "2026-12-17T00:00:00+00:00",
                "conversations": 0,
                "routines": 0,
                "memories": 0,
            }
        )
        valid_sqlite = b"SQLite format 3\x00" + b"\x00" * 84

        unsafe_entries = [
            "../evil.txt",
            "nested/../../escape.txt",
            "/etc/passwd",
            "C:/Windows/win.ini",
            r"..\evil.txt",
            "./manifest.json",
        ]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for idx, bad_name in enumerate(unsafe_entries):
                zpath = root / f"unsafe-{idx}.zip"
                with zipfile.ZipFile(zpath, "w") as zf:
                    zf.writestr(MANIFEST_ARCHIVE_NAME, valid_manifest)
                    zf.writestr(DB_ARCHIVE_NAME, valid_sqlite)
                    bad_info = zipfile.ZipInfo("placeholder")
                    bad_info.filename = bad_name
                    zf.writestr(bad_info, "payload")
                with self.subTest(bad_name=bad_name):
                    with self.assertRaises(ValueError):
                        inspect_backup(zpath)

            # Raw backslash traversal member must be rejected.
            bslash_zip = root / "backslash.zip"
            with zipfile.ZipFile(bslash_zip, "w") as zf:
                zf.writestr(MANIFEST_ARCHIVE_NAME, valid_manifest)
                zf.writestr(DB_ARCHIVE_NAME, valid_sqlite)
                zf.writestr("sub/../../evil.txt", "payload")
            bslash_zip.write_bytes(
                bslash_zip.read_bytes().replace(b"sub/../../evil.txt", b"sub\\..\\..\\evil.txt")
            )
            with self.assertRaises(ValueError):
                inspect_backup(bslash_zip)

            # Unix symlink inside zip must also be rejected.
            symlink_zip = root / "symlink.zip"
            with zipfile.ZipFile(symlink_zip, "w") as zf:
                zf.writestr(MANIFEST_ARCHIVE_NAME, valid_manifest)
                zf.writestr(DB_ARCHIVE_NAME, valid_sqlite)
                info = zipfile.ZipInfo("link.txt")
                info.external_attr = (0o120777 << 16)
                zf.writestr(info, "/etc/passwd")
            with self.assertRaises(ValueError):
                inspect_backup(symlink_zip)

    def test_inspect_rejects_corrupt_missing_or_sensitive_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # Corrupt non-zip file
            corrupt = root / "corrupt.zip"
            corrupt.write_bytes(b"not a zip archive at all")
            with self.assertRaises(ValueError):
                inspect_backup(corrupt)

            # Missing fairy.sqlite3
            missing_db = root / "missing_db.zip"
            with zipfile.ZipFile(missing_db, "w") as zf:
                zf.writestr(
                    MANIFEST_ARCHIVE_NAME,
                    json.dumps(
                        {
                            "version": "0.3.0",
                            "timestamp": "2026-12-17T00:00:00+00:00",
                            "conversations": 0,
                            "routines": 0,
                            "memories": 0,
                        }
                    ),
                )
            with self.assertRaises(ValueError):
                inspect_backup(missing_db)

            # Non-SQLite payload
            bad_db = root / "bad_db.zip"
            with zipfile.ZipFile(bad_db, "w") as zf:
                zf.writestr(
                    MANIFEST_ARCHIVE_NAME,
                    json.dumps(
                        {
                            "version": "0.3.0",
                            "timestamp": "2026-12-17T00:00:00+00:00",
                            "conversations": 0,
                            "routines": 0,
                            "memories": 0,
                        }
                    ),
                )
                zf.writestr(DB_ARCHIVE_NAME, b"definitely not sqlite")
            with self.assertRaises(ValueError):
                inspect_backup(bad_db)

            # Manifest containing disallowed sensitive key
            leaky = root / "leaky.zip"
            with zipfile.ZipFile(leaky, "w") as zf:
                zf.writestr(
                    MANIFEST_ARCHIVE_NAME,
                    json.dumps(
                        {
                            "version": "0.3.0",
                            "timestamp": "2026-12-17T00:00:00+00:00",
                            "conversations": 0,
                            "routines": 0,
                            "memories": 0,
                            "api_key": "sk-should-never-exist",
                        }
                    ),
                )
                zf.writestr(DB_ARCHIVE_NAME, b"SQLite format 3\x00" + b"\x00" * 84)
            with self.assertRaises(ValueError):
                inspect_backup(leaky)


if __name__ == "__main__":
    unittest.main()
