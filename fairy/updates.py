"""Is there a newer Fairy on GitHub? Fetches its installer, and runs it only after the user presses the button.

Nothing about the user is sent: one plain request to GitHub's public release list.
"""

import hashlib
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import httpx

from . import __version__, paths

REPOSITORY = "Toppt349/fairy-ai"
LATEST = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
DOWNLOADS = f"https://github.com/{REPOSITORY}/releases/download/"
HEADERS = {"User-Agent": "Fairy-AI", "Accept": "application/vnd.github+json"}
BIGGEST = 2 * 1024**3


@dataclass(frozen=True)
class Update:
    version: str
    url: str
    sha256: str


def installed() -> bool:
    """True for the installed program; a copy run from the source folder updates with git."""
    return (Path(sys.executable).parent.parent / "Fairy.exe").is_file() and not paths.portable_root()


def numbers(version: str) -> tuple[int, ...]:
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", version.strip())
    return tuple(map(int, match.groups())) if match else ()


def newer(release: dict, current: str = __version__) -> Update | None:
    """The release as an update, or None when it is not newer or its installer cannot be trusted."""
    version = str(release.get("tag_name", ""))
    if not numbers(version) or numbers(version) <= numbers(current):
        return None
    for asset in release.get("assets") or []:
        url, digest = str(asset.get("browser_download_url")), str(asset.get("digest"))
        if (
            url.startswith(DOWNLOADS)
            and url.endswith(".exe")
            and re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
        ):
            return Update(version.lstrip("v"), url, digest[7:])
    return None


async def check(transport=None) -> Update | None:
    async with httpx.AsyncClient(timeout=10, headers=HEADERS, transport=transport) as client:
        answer = await client.get(LATEST)
        if answer.status_code == 404:  # Nothing released yet
            return None
        answer.raise_for_status()
        return newer(answer.json())


async def download(update: Update, transport=None) -> Path:
    """The installer in a new folder of its own; removed again when it is not the file GitHub lists."""
    target = Path(tempfile.mkdtemp(prefix="fairy-update-")) / "FairyAI-Setup.exe"
    digest, size = hashlib.sha256(), 0
    try:
        async with httpx.AsyncClient(
            timeout=30, headers=HEADERS, follow_redirects=True, transport=transport
        ) as client:
            async with client.stream("GET", update.url) as answer:
                answer.raise_for_status()
                with target.open("wb") as file:
                    async for part in answer.aiter_bytes(1 << 20):
                        size += len(part)
                        if size > BIGGEST:
                            raise ValueError("too big")
                        digest.update(part)
                        file.write(part)
        if digest.hexdigest() != update.sha256:
            raise ValueError("wrong checksum")
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return target


def install(setup: Path) -> None:
    """Start the installer; it closes Fairy, replaces the program and opens it again."""
    subprocess.Popen([str(setup), "/SILENT", "/NORESTART"])
