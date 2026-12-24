"""Find GGUF models on Hugging Face. Only the search words and model names leave this PC."""

import re
from dataclasses import dataclass
from urllib.parse import quote

import httpx

from .model_files import DownloadError, RemoteFile

API = "https://huggingface.co/api/models"
REPO = re.compile(r"[A-Za-z0-9][\w.-]*/[A-Za-z0-9][\w.-]*", re.ASCII)
SEGMENT = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._+ -]*(?<![. ])")
RESERVED = re.compile(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?")


@dataclass(frozen=True)
class Repo:
    id: str
    downloads: int
    likes: int
    gated: bool
    license: str
    updated: str = ""  # The day the repository last changed (YYYY-MM-DD), when Hugging Face says


@dataclass(frozen=True)
class Choice:
    label: str
    files: tuple[RemoteFile, ...]  # The first one is what the engine opens

    @property
    def bytes(self) -> int:
        return sum(item.bytes for item in self.files)


@dataclass(frozen=True)
class RepoFiles:
    repo: str
    revision: str
    license: str
    gated: bool
    models: list[Choice]
    vision: list[Choice]


def get_json(url: str, params: dict, transport: httpx.BaseTransport | None):
    try:
        with httpx.Client(timeout=15, trust_env=False, transport=transport) as client:
            response = client.get(url, params=params)
        if response.status_code in (403, 429):
            raise DownloadError("rate")
        if response.status_code != 200:
            raise DownloadError("network")
        return response.json()
    except httpx.HTTPError:
        raise DownloadError("network") from None
    except ValueError:
        raise DownloadError("protocol") from None


def _license(tags) -> str:
    return next((t[8:] for t in tags or [] if str(t).startswith("license:")), "")


ORDERS = ("downloads", "likes", "lastModified", "createdAt")
NEWEST = ("lastModified", "createdAt")  # These can be browsed without any words


def search(
    words: str, transport: httpx.BaseTransport | None = None, sort: str = "downloads"
) -> list[Repo]:
    words = words.strip()[:100]
    sort = sort if sort in ORDERS else "downloads"
    if not words and sort not in NEWEST:
        return []
    params = {"filter": "gguf", "sort": sort, "limit": "30", "full": "true"}
    if words:
        params["search"] = words
    records = get_json(API, params, transport)
    if not isinstance(records, list):
        raise DownloadError("protocol")
    found = []
    for r in records:
        if isinstance(r, dict) and REPO.fullmatch(str(r.get("id"))) and ".." not in r["id"]:
            found.append(
                Repo(
                    r["id"],
                    int(r.get("downloads") or 0),
                    int(r.get("likes") or 0),
                    bool(r.get("gated")),
                    _license(r.get("tags")),
                    str(r.get("lastModified") or "")[:10],
                )
            )
    return found


def _safe(name: str) -> bool:
    return name.lower().endswith(".gguf") and all(
        SEGMENT.fullmatch(part) and not RESERVED.fullmatch(part) for part in name.split("/")
    )


def repo_files(repo: str, transport: httpx.BaseTransport | None = None) -> RepoFiles:
    """The installable files of one model, pinned to the commit shown. Files without a checksum are left out."""
    if not REPO.fullmatch(repo) or ".." in repo:
        raise DownloadError("protocol")
    data = get_json(f"{API}/{repo}", {"blobs": "true"}, transport)
    try:
        revision = data["sha"]
        if not re.fullmatch(r"[0-9a-f]{40}", revision):
            raise DownloadError("protocol")
        files = {}
        for sibling in data["siblings"]:
            name, size = sibling["rfilename"], sibling.get("size")
            sha = (sibling.get("lfs") or {}).get("sha256", "")
            if (
                _safe(name)
                and type(size) is int
                and size > 0
                and re.fullmatch(r"[0-9a-f]{64}", sha)
            ):
                url = f"https://huggingface.co/{repo}/resolve/{revision}/{quote(name)}"
                files[name] = RemoteFile(name, url, size, sha)
        card = data.get("cardData") or {}
        license_name = str(card.get("license") or _license(data.get("tags")))
        gated = bool(data.get("gated"))
    except (KeyError, TypeError, AttributeError):
        raise DownloadError("protocol") from None
    models, vision = [], []
    for name in sorted(files):
        base = name.rsplit("/", 1)[-1].lower()
        if base.startswith("mtp-"):
            continue
        group, label = (files[name],), name
        if part := re.search(r"-(\d{5})-of-(\d{5})\.gguf$", name):
            if part[1] != "00001":
                continue
            stem, total = name[: part.start()], int(part[2])
            names = [f"{stem}-{n:05}-of-{part[2]}.gguf" for n in range(1, total + 1)]
            if any(n not in files for n in names):
                continue
            group, label = tuple(files[n] for n in names), f"{stem} ({total} ไฟล์)"
        (vision if "mmproj" in base else models).append(Choice(label, group))
    return RepoFiles(repo, revision, license_name, gated, models, vision)


def fit(size: int, vram: int | None, ram: int) -> str:
    """A guess from the file size alone: "gpu", "mixed" or "big"."""
    if vram and size * 1.2 <= vram:
        return "gpu"
    return "mixed" if size <= (ram + (vram or 0)) * 0.7 else "big"


FAMILIES = (
    ("typhoon", "Typhoon (SCB 10X)"), ("openthaigpt", "OpenThaiGPT"), ("gemma", "Gemma (Google)"),
    ("qwen", "Qwen (Alibaba)"), ("llama", "Llama (Meta)"), ("mistral", "Mistral"), ("phi", "Phi (Microsoft)"),
    ("deepseek", "DeepSeek"), ("gpt-oss", "gpt-oss (OpenAI)"),
)
TAGS = (  # Read from the name only, so they are hints and not promises
    ("thai", r"typhoon|thai|sea-?lion"),
    ("vision", r"(?<![a-z])vl(?![a-z])|vision|llava"),
    ("code", r"code"),
    ("reasoning", r"(?<![a-z0-9])r1(?![0-9])|reason|think"),
)


def describe(repo: str) -> tuple[str, str, str, str, list[str]]:
    """(readable name, who uploaded it, model family, size such as "8B", tags) from a repository's id."""
    author, _, name = repo.partition("/")
    name = re.sub(r"(?i)([-_.](i1|imatrix))?[-_.]?gguf.*$", "", name or author) or name
    plain = name.lower()
    size = re.search(r"(?i)(?<![a-z0-9.])(e?\d+(?:\.\d+)?[bm])(?![a-z0-9])", name)
    family = next((label for key, label in FAMILIES if key in plain), "")
    tags = [tag for tag, pattern in TAGS if re.search(pattern, plain)]
    return re.sub(r"[-_]+", " ", name).strip(), author, family, size.group(1).upper() if size else "", tags


def likely_bytes(size: str) -> int:
    """About how big the usual (Q4) file of a model is, from a size such as "8B"; 0 when there is none."""
    found = re.fullmatch(r"(E?)(\d+(?:\.\d+)?)([BM])", size)
    if not found:
        return 0
    share = 0.85 if found[1] else 0.62  # Bytes for each weight; an "effective" size counts only some of them
    return round(float(found[2]) * (1e9 if found[3] == "B" else 1e6) * share)


def recommended(choices: list, fits: list[str]) -> int:
    """The file to suggest: the biggest that fits the card, else a Q4 that runs, else the smallest that runs."""
    rows = range(len(choices))
    for good in (
        [i for i in rows if fits[i] == "gpu"],
        [i for i in rows if fits[i] == "mixed" and "q4_k_m" in choices[i].label.lower()],
    ):
        if good:
            return max(good, key=lambda i: choices[i].bytes)
    runs = [i for i in rows if fits[i] != "big"]
    return min(runs, key=lambda i: choices[i].bytes) if runs else -1
