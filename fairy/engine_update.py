"""Ask GitHub for the newest llama.cpp build. It has not been tried with Fairy; the old one is kept."""

import re

import httpx

from .hub import get_json
from .model_files import Catalog, DownloadError, Engine, RemoteFile

RELEASES = "https://api.github.com/repos/ggml-org/llama.cpp/releases"
DOWNLOADS = "https://github.com/ggml-org/llama.cpp/releases/download/"


def latest_engine(catalog: Catalog, transport: httpx.BaseTransport | None = None) -> Engine:
    releases = get_json(RELEASES, {"per_page": "15"}, transport)
    variant = catalog.engine.variant
    found = []
    try:
        for release in releases:
            tag = release["tag_name"]
            if not re.fullmatch(r"b\d+", tag):
                continue
            name = f"llama-{tag}-bin-win-{variant}-x64.zip"
            for asset in release["assets"]:
                digest = re.fullmatch(r"sha256:([0-9a-f]{64})", asset.get("digest") or "")
                url = asset.get("browser_download_url", "")
                if asset["name"] == name and digest and url == f"{DOWNLOADS}{tag}/{name}":
                    file = RemoteFile(name, url, int(asset["size"]), digest[1])
                    found.append(Engine(tag, variant, catalog.engine.license, file))
    except (KeyError, TypeError, ValueError, AttributeError):
        raise DownloadError("protocol") from None
    if not found:
        raise DownloadError("protocol")
    return max(found, key=lambda engine: int(engine.build[1:]))
