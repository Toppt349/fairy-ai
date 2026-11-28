"""A dependency check over a selected local Python project and the public package index."""

import asyncio
import re
from dataclasses import dataclass
from email import policy
from email.parser import BytesHeaderParser
from pathlib import Path

import httpx

from .research import client_options, get_json

PACKAGE = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}"
CHECK = re.compile(
    rf"(?:ช่วย\s*)?(?P<open_th>เปิดโปรเจกต์(?:นี้)?\s*(?:แล้ว\s*)?)?(?:เช็ก|เช็ค|ตรวจ)\s*เวอร์ชัน\s+(?P<th>{PACKAGE})"
    r"\s*(?:ของ\s*)?(?:โปรเจกต์นี้|โปรเจกต์)?\s*(?:ล่าสุด)?\s*(?:ให้หน่อย)?[?!]?"
    rf"|(?P<open_en>open project and )?(?:project\s+check|check\s+project\s+version(?:\s+of)?)\s+(?P<en>{PACKAGE})[?!]?",
    re.I,
)
RECALL = re.compile(
    r"(?:(?:เมื่อวาน\s*)?ค้างตรงไหน(?:\s*(?:ของ)?โปรเจกต์(?:นี้)?)?|"
    r"โปรเจกต์(?:นี้)?\s*(?:ค้างตรงไหน|ค้างอะไร|ทำอะไรไปแล้ว)|project\s+(?:status|recap))[?!]?",
    re.I,
)
NOTE = re.compile(
    r"(?:บันทึกงานค้างโปรเจกต์|แก้งานค้างโปรเจกต์|project note)\s*[:：]\s*(?P<text>.+)",
    re.I | re.S,
)
CLEAR = re.compile(r"(?:ล้างงานค้างโปรเจกต์|clear project note)[?!]?", re.I)
FOLLOW_UP = re.compile(r"(?:เช็ก|เช็ค|ตรวจ)\s*(?:อีกที|อีกครั้ง|ใหม่)|(?:check|try)\s+again", re.I)
VERSION = re.compile(r"\d[0-9A-Za-z.!+_-]{0,79}")
RELEASE_BYTES = 2 * 1024 * 1024
LOCAL_STATUS = "local_project"


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def request(text: str, *, previous: str = "") -> tuple[str, str] | None:
    text = text.strip()
    if match := CHECK.fullmatch(text):
        action = "open_check" if match["open_th"] or match["open_en"] else "check"
        return action, normalize(match["th"] or match["en"])
    if RECALL.fullmatch(text):
        return "recall", ""
    if match := NOTE.fullmatch(text):
        return "note", match["text"].strip()
    if CLEAR.fullmatch(text):
        return "note", ""
    if previous and FOLLOW_UP.fullmatch(text):
        return "check", previous
    return None


@dataclass(frozen=True)
class Release:
    package: str
    installed: str
    latest: str = ""
    url: str = ""


def installed_version(root: Path, package: str) -> str:
    """Read the selected project's venv metadata without importing or running its code."""
    versions = set()
    site = root / ".venv" / "Lib" / "site-packages"
    try:
        if not site.resolve().is_relative_to(root):
            return ""
        for folder in site.glob("*.dist-info"):
            name = folder.name.removesuffix(".dist-info").rpartition("-")[0]
            if normalize(name) != package:
                continue
            metadata = (folder / "METADATA").resolve()
            if not metadata.is_relative_to(root) or not metadata.is_file():
                continue
            with metadata.open("rb") as entry:
                headers = BytesHeaderParser(policy=policy.default).parsebytes(entry.read(8192))
            name, version = str(headers.get("Name", "")), str(headers.get("Version", ""))
            if normalize(name) == package and VERSION.fullmatch(version):
                versions.add(version)
    except (OSError, ValueError, RuntimeError):
        return ""
    return next(iter(versions)) if len(versions) == 1 else ""


async def latest_release(package: str, client: httpx.AsyncClient, budget: int) -> tuple[str, str]:
    """Only the package identifier is sent to PyPI. Sources cannot supply new tool calls or URLs."""
    if not re.fullmatch(PACKAGE, package):
        return "", ""
    try:
        async with asyncio.timeout(budget):
            data = await get_json(
                client, "GET", f"https://pypi.org/pypi/{package}/json", limit=RELEASE_BYTES
            )
            info = data["info"]
            version = info["version"]
            if normalize(info["name"]) == package and VERSION.fullmatch(version):
                return version, f"https://pypi.org/project/{package}/{version}/"
    except (TimeoutError, httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return "", ""


async def check(root: Path, package: str, allow_web: bool, progress, budget: int) -> Release:
    progress("project_read_local", 1, 3)
    installed = await asyncio.to_thread(installed_version, root, package)
    if not allow_web:
        return Release(package, installed)
    progress("project_read_release", 2, 3)
    async with httpx.AsyncClient(**client_options()) as client:
        latest, url = await latest_release(package, client, budget)
    return Release(package, installed, latest, url)
