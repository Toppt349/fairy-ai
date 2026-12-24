"""1-click safe SQLite backup/export and archive inspection (Qt-free)."""

from __future__ import annotations

import json
import os
import posixpath
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__

DB_ARCHIVE_NAME = "fairy.sqlite3"
MANIFEST_ARCHIVE_NAME = "manifest.json"
FORMAT_VERSION = 1
SQLITE_MAGIC = b"SQLite format 3\x00"
MAX_MANIFEST_BYTES = 256 * 1024
MAX_NOTES_CHARS = 1000

_REQUIRED_COUNT_KEYS = ("conversations", "routines", "memories")
_SENSITIVE_KEY_FRAGMENTS = ("api_key", "apikey", "token", "secret", "password", "credential")


def default_backup_name(now: datetime | None = None) -> str:
    """Return a timestamped default filename for a Fairy backup archive."""
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    return f"fairy-backup-{stamp}.zip"


def _table_count(conn: sqlite3.Connection, table: str) -> int:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table,),
    ).fetchone()
    if row is None:
        return 0
    # Table names come strictly from our internal allow-list below.
    if table not in {"conversations", "messages", "routines", "memories"}:
        raise ValueError(f"Unsupported table name: {table}")
    count_row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
    return int(count_row[0]) if count_row else 0


def _validate_archive_member(info: zipfile.ZipInfo) -> None:
    name = info.filename
    if not name or "\x00" in name:
        raise ValueError("Archive contains an empty or NUL path")
    if "\\" in name:
        raise ValueError(f"Archive contains unsafe backslash path: {name!r}")
    if name.startswith("/") or (len(name) >= 2 and name[1] == ":"):
        raise ValueError(f"Archive contains absolute path: {name!r}")
    parts = name.split("/")
    if any(part in ("..", ".") for part in parts):
        raise ValueError(f"Archive contains path traversal segment: {name!r}")
    normalized = posixpath.normpath(name)
    if normalized.startswith("..") or normalized.startswith("/"):
        raise ValueError(f"Archive contains unsafe normalized path: {name!r}")
    mode = (info.external_attr >> 16) & 0o170000
    if mode == 0o120000:
        raise ValueError(f"Archive contains symbolic link: {name!r}")


def export_backup(
    db_path: Path,
    dest_zip: Path,
    *,
    extra_notes: str = "",
) -> dict[str, Any]:
    """Safely snapshot a live SQLite database into a zip archive with manifest.json.

    Uses ``sqlite3.Connection.backup()`` so it is safe to run while Fairy has the
    database open. Never exports API keys, credentials, or auth tokens.
    """
    src_path = Path(db_path)
    out_path = Path(dest_zip)
    if not src_path.is_file():
        raise FileNotFoundError(f"Database not found: {src_path}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    notes = str(extra_notes or "").strip()[:MAX_NOTES_CHARS]

    with tempfile.TemporaryDirectory(prefix="fairy-backup-") as tmp_dir:
        snapshot_path = Path(tmp_dir) / DB_ARCHIVE_NAME
        with closing(sqlite3.connect(src_path)) as src_conn:
            with closing(sqlite3.connect(snapshot_path)) as dst_conn:
                src_conn.backup(dst_conn)
                check = dst_conn.execute("PRAGMA quick_check(1)").fetchone()
                if not check or check[0] != "ok":
                    raise ValueError("Database snapshot failed integrity check")
                conversations = _table_count(dst_conn, "conversations")
                messages = _table_count(dst_conn, "messages")
                routines = _table_count(dst_conn, "routines")
                memories = _table_count(dst_conn, "memories")

        manifest: dict[str, Any] = {
            "format_version": FORMAT_VERSION,
            "version": __version__,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "db_file": DB_ARCHIVE_NAME,
            "db_bytes": snapshot_path.stat().st_size,
            "conversations": conversations,
            "messages": messages,
            "routines": routines,
            "memories": memories,
        }
        if notes:
            manifest["notes"] = notes

        partial_zip = out_path.with_name(f".{out_path.name}.partial")
        try:
            with zipfile.ZipFile(partial_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr(
                    MANIFEST_ARCHIVE_NAME,
                    json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                )
                zf.write(snapshot_path, arcname=DB_ARCHIVE_NAME)
            os.replace(partial_zip, out_path)
        except Exception:
            partial_zip.unlink(missing_ok=True)
            raise

    return manifest


def inspect_backup(zip_path: Path) -> dict[str, Any]:
    """Validate a Fairy backup archive and return its parsed manifest.

    Raises ``ValueError`` if the archive is corrupt, contains unsafe/zip-slip
    paths, is missing required files, has a non-SQLite payload, or has a
    malformed manifest.
    """
    path = Path(zip_path)
    if not path.is_file():
        raise ValueError(f"Backup archive not found: {path}")

    try:
        zf = zipfile.ZipFile(path, "r")
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("Invalid or corrupt backup archive") from exc

    with zf:
        infos = zf.infolist()
        if not infos:
            raise ValueError("Backup archive is empty")

        names: dict[str, zipfile.ZipInfo] = {}
        for info in infos:
            _validate_archive_member(info)
            names[info.filename] = info

        if MANIFEST_ARCHIVE_NAME not in names:
            raise ValueError(f"Backup archive is missing {MANIFEST_ARCHIVE_NAME}")
        if DB_ARCHIVE_NAME not in names:
            raise ValueError(f"Backup archive is missing {DB_ARCHIVE_NAME}")

        manifest_info = names[MANIFEST_ARCHIVE_NAME]
        if manifest_info.file_size > MAX_MANIFEST_BYTES:
            raise ValueError("Backup manifest exceeds maximum allowed size")

        try:
            with zf.open(DB_ARCHIVE_NAME, "r") as db_stream:
                header = db_stream.read(len(SQLITE_MAGIC))
        except (zipfile.BadZipFile, RuntimeError, OSError) as exc:
            raise ValueError("Failed to read database from backup archive") from exc
        if header != SQLITE_MAGIC:
            raise ValueError("Backup database entry is not a valid SQLite 3 file")

        try:
            raw_manifest = zf.read(MANIFEST_ARCHIVE_NAME)
            manifest = json.loads(raw_manifest.decode("utf-8"))
        except (zipfile.BadZipFile, RuntimeError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Backup manifest is unreadable or invalid JSON") from exc

    if not isinstance(manifest, dict):
        raise ValueError("Backup manifest must be a JSON object")

    for key in manifest:
        lowered = str(key).lower()
        if any(frag in lowered for frag in _SENSITIVE_KEY_FRAGMENTS):
            raise ValueError(f"Backup manifest contains disallowed sensitive field: {key!r}")

    if not isinstance(manifest.get("version"), str) or not manifest["version"].strip():
        raise ValueError("Backup manifest is missing a valid version")
    if not isinstance(manifest.get("timestamp"), str) or not manifest["timestamp"].strip():
        raise ValueError("Backup manifest is missing a valid timestamp")

    for count_key in _REQUIRED_COUNT_KEYS:
        value = manifest.get(count_key)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"Backup manifest has invalid count for {count_key!r}")

    return manifest
