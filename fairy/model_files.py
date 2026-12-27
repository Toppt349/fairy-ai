"""The local engine's pinned catalogue and the model files kept on this PC."""

import glob
import hashlib
import json
import os
import re
import shutil
import tempfile
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path, PureWindowsPath

import httpx

from . import paths, uninstall
from .uninstall import Removed, erase, tidy

CATALOG = Path(__file__).parent / "assets" / "local_engine.json"
HOSTS = {"github.com", "huggingface.co"}
HOST_SUFFIXES = (".githubusercontent.com", ".hf.co")
UNPACK_ROOM = 500_000_000
SCAN_FOLDERS = 5000
COMMIT = re.compile(r"[0-9a-f]{40}")  # Downloads lie under models/<owner>/<name>/<commit>/


class DownloadError(Exception):
    """code: space, host, size, hash, network, cancelled, archive, rate or protocol."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class RemoteFile:
    name: str
    url: str
    bytes: int
    sha256: str


@dataclass(frozen=True)
class Engine:
    build: str
    variant: str
    license: str
    file: RemoteFile


@dataclass(frozen=True)
class Model:
    repo: str
    revision: str
    license: str
    file: RemoteFile
    mmproj: RemoteFile | None = None
    key: str = ""  # What the installer calls it


@dataclass(frozen=True)
class Speech:
    """The model that hears, or the voice that reads: one folder of files."""

    repo: str
    revision: str
    license: str
    files: tuple[RemoteFile, ...]


@dataclass(frozen=True)
class Catalog:
    engine: Engine
    models: tuple[Model, ...]  # The first is the one the settings recommend
    speech: Speech | None = None
    reading: Speech | None = None  # The voice that sounds like a person


@dataclass(frozen=True)
class Installed:
    name: str
    path: Path
    mmproj: Path | None
    owned: bool  # Fairy downloaded it, as opposed to a file the user pointed at
    leaving: bool = False  # Deleting it was begun, and another program held on to the rest


@dataclass(frozen=True)
class Extra:
    """AI on this PC that is no model of the list. Only what is `known` as Fairy's own download may be deleted."""

    kind: str  # speech, reading, camera, engine, parts or lost
    name: str
    files: tuple[Path, ...]
    known: bool = True


def load_catalog(path: Path = CATALOG) -> Catalog:
    data = json.loads(path.read_text(encoding="utf-8"))
    engine = data["engine"]
    models = tuple(
        Model(
            m["repo"],
            m["revision"],
            m["license"],
            RemoteFile(**m["file"]),
            RemoteFile(**m["mmproj"]) if m.get("mmproj") else None,
            m["key"],
        )
        for m in data["models"]
    )
    file = RemoteFile(**engine["file"])
    speech, reading = (
        Speech(
            part["repo"],
            part["revision"],
            part["license"],
            tuple(RemoteFile(**item) for item in part["files"]),
        )
        for part in (data["speech"], data["reading"])
    )
    return Catalog(
        Engine(engine["build"], engine["variant"], engine["license"], file), models, speech, reading
    )


def check_gguf(path: Path) -> None:
    with path.open("rb") as source:
        if source.read(4) != b"GGUF":
            raise ValueError("not a GGUF model file")


def _family(path: Path) -> str:
    """The model a file name speaks of, without its quantisation or the word mmproj."""
    name = path.stem.lower().replace("mmproj", "")
    name = re.sub(r"(?<![a-z0-9])(i?q\d(_[a-z0-9]+)*|b?f16|f32|qat)(?![a-z0-9])", "", name)
    return re.sub(r"[^a-z0-9]", "", name)


def _gguf_files(folder: Path) -> list[Path]:
    files = []
    for count, (here, _dirs, names) in enumerate(os.walk(folder)):
        # shortcut: a huge tree is cut off; scan in a thread if people pick whole drives
        if count >= SCAN_FOLDERS:
            break
        files += [Path(here) / n for n in names if n.lower().endswith(".gguf")]
    return sorted(files)


def find_models(folder: Path, vision_folder: Path | None = None) -> list[tuple[Path, Path | None]]:
    """The chat models under a folder, each with its vision file when the match is clear."""
    models, eyes = [], []
    files = _gguf_files(folder) + (_gguf_files(vision_folder) if vision_folder else [])
    for path in dict.fromkeys(files):
        name = path.name.lower()
        part = re.search(r"-(\d{5})-of-\d{5}\.gguf$", name)
        if name.startswith("mtp-") or (part and part[1] != "00001"):
            continue
        try:
            check_gguf(path)
        except (OSError, ValueError):
            continue
        (eyes if "mmproj" in name else models).append(path)
    pairs = []
    for model in models:
        family = _family(model)
        beside = [e for e in eyes if e.parent == model.parent]
        match = [e for e in beside if _family(e) == family]
        match = match or [e for e in eyes if _family(e) == family]
        alone = sum(m.parent == model.parent for m in models) == 1
        if not match and alone and len(beside) == 1 and not _family(beside[0]):
            match = beside
        pairs.append((model, match[0] if match else None))
    return pairs


class Library:
    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root else paths.data_dir()
        self.registry = self.root / "models" / "installed.json"
        self.choice = self.root / "install_folder.txt"

    @property
    def places(self) -> list[Path]:
        """Where downloads may lie: the folder in use, and Fairy's own from before another was chosen."""
        return list(dict.fromkeys((self.folder, self.root)))

    @property
    def folder(self) -> Path:
        """Where downloads go: the folder the user chose, else Fairy's own. Read each time."""
        try:
            chosen = Path(self.choice.read_text(encoding="utf-8").strip())
        except (OSError, UnicodeDecodeError):
            return self.root
        return chosen if chosen.is_absolute() else self.root

    def set_folder(self, folder: Path) -> None:
        """Use another folder from now on. Files already installed stay where they are."""
        folder = Path(folder).resolve()
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=folder):
            pass  # Raises OSError when Fairy may not write there
        self.root.mkdir(parents=True, exist_ok=True)
        self.choice.write_text(str(folder), encoding="utf-8")

    def engine_dir(self, engine: Engine) -> Path:
        return self.folder / "engine" / f"{engine.build}-{engine.variant}"

    def engine_exe(self, engine: Engine) -> Path | None:
        """The build the user switched to, if it is installed; else the tested one."""
        try:
            chosen = (self.root / "engine_build.txt").read_text(encoding="utf-8").strip()
        except (OSError, UnicodeDecodeError):
            chosen = ""
        if chosen in self.builds(engine.variant):
            folder = self.folder / "engine" / f"{chosen}-{engine.variant}"
        else:
            folder = self.engine_dir(engine)
        return next(folder.rglob("llama-server.exe"), None)

    def builds(self, variant: str) -> list[str]:
        """Installed engine builds, newest first."""
        found = []
        for folder in (self.folder / "engine").glob(f"b*-{variant}"):
            build = folder.name.removesuffix(f"-{variant}")
            if re.fullmatch(r"b\d+", build) and next(folder.rglob("llama-server.exe"), None):
                found.append(build)
        return sorted(found, key=lambda build: int(build[1:]), reverse=True)

    def use_build(self, build: str) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "engine_build.txt").write_text(build, encoding="utf-8")

    def target(self, model: Model | Speech, item: RemoteFile, place: Path | None = None) -> Path:
        return (place or self.folder) / "models" / model.repo / model.revision / item.name

    def speech(self, speech: Speech) -> Path | None:
        """The folder of the model that hears, once all of it is here."""
        files = [(self.target(speech, item), item.bytes) for item in speech.files]
        if all(path.is_file() and path.stat().st_size == size for path, size in files):
            return files[0][0].parent
        return None

    def listed(self) -> list[Installed]:
        """Every entry, also of a model whose file is gone or half deleted."""
        try:
            records = json.loads(self.registry.read_text(encoding="utf-8"))
            return [
                Installed(
                    r["name"],
                    Path(r["path"]),
                    Path(r["mmproj"]) if r["mmproj"] else None,
                    r["owned"],
                    r.get("leaving", False),
                )
                for r in records
            ]
        except FileNotFoundError:
            return []
        except (ValueError, KeyError, TypeError):
            self.registry.replace(self.registry.with_suffix(".bad"))
            return []

    def models(self) -> list[Installed]:
        return [m for m in self.listed() if m.path.is_file() and not m.leaving]

    def find(self, name: str) -> Installed | None:
        return next((m for m in self.models() if m.name == name), None)

    def record(self, model: Model, vision: bool) -> Installed:
        mmproj = self.target(model, model.mmproj) if vision and model.mmproj else None
        return self._add(self.target(model, model.file), mmproj, owned=True)

    def add_existing(self, path: Path, mmproj: Path | None = None) -> Installed:
        path = Path(path).resolve()
        mmproj = Path(mmproj).resolve() if mmproj else None
        for item in (path, mmproj):
            if item:
                check_gguf(item)
        return self._add(path, mmproj, owned=False)

    def files_of(self, model: Installed, strays: bool = False) -> list[Path]:
        """What a model has on the disk, its first file last: while that is there, the model stays in the list.

        strays: also the vision files and halves of downloads that Fairy left beside it.
        """
        used = {p for m in self.listed() if m.name != model.name for p in (m.path, m.mmproj)}
        folder, files = model.path.parent, []
        if part := re.search(r"-00001-of-(\d{5})\.gguf$", model.path.name):
            stem = model.path.name[: part.start()]
            files += sorted(folder.glob(f"{glob.escape(stem)}-*-of-{part[1]}.gguf"))
        own = {*files, model.path, model.mmproj}
        beside = [p for p in folder.glob("*.gguf") if p not in own]
        if all("mmproj" in p.name.lower() for p in beside):  # Else another model may see with the vision file
            files += [model.mmproj] if model.mmproj and model.mmproj.parent == folder else []
            if strays and model.owned and COMMIT.fullmatch(folder.name):
                files += [*beside, *folder.glob("*.part")]
        files = [*dict.fromkeys(p for p in files if p != model.path), model.path]
        return [p for p in files if p not in used and p.is_file()]

    def remove(self, name: str, delete_files: bool = False, theirs: bool = False) -> Removed:
        """Forget a model. Its files go too if asked for, but the user's own only with `theirs`."""
        entries = self.listed()
        gone = next((m for m in entries if m.name == name), None)
        done = Removed()
        if gone is None:
            return done
        if delete_files and (gone.owned or theirs):
            files = self.files_of(gone, strays=True)
            done = erase(p for p in files if p != gone.path)
            if not done.left:
                last = erase(p for p in files if p == gone.path)
                done = replace(last, freed=done.freed + last.freed)
            if gone.owned:  # With the folders that earlier versions left empty
                empty = [f / "file" for p in self.places for f in (p / "models").glob("*/*/*")]
                for path in (*files, *(p for p in empty if COMMIT.fullmatch(p.parent.name))):
                    tidy(path)
        if not done.left:
            self._write([m for m in entries if m.name != name])
        elif done.freed:  # It stays in the list, so that the rest can be deleted later
            eyes = gone.mmproj if gone.mmproj and gone.mmproj.is_file() else None
            half = replace(gone, mmproj=eyes, leaving=True)
            self._write([half if m.name == name else m for m in entries])
        return done

    def set_vision(self, name: str, mmproj: Path | None) -> None:
        mmproj = Path(mmproj).resolve() if mmproj else None
        if mmproj:
            check_gguf(mmproj)
        self._write([replace(m, mmproj=mmproj) if m.name == name else m for m in self.listed()])

    def _add(self, path: Path, mmproj: Path | None, owned: bool) -> Installed:
        entries = self.listed()
        old = next((m for m in entries if m.path == path), None)
        if old:
            name, mmproj, owned = old.name, mmproj or old.mmproj, old.owned or owned
        else:
            taken = {m.name for m in entries}
            name, number = path.stem, 2
            while name in taken:
                name, number = f"{path.stem} ({number})", number + 1
        added = Installed(name, path, mmproj, owned)
        self._write([*(m for m in entries if m.path != path), added])
        return added

    def _write(self, entries: list[Installed]) -> None:
        records = [
            {
                "name": m.name,
                "path": str(m.path),
                "mmproj": str(m.mmproj) if m.mmproj else None,
                "owned": m.owned,
                **({"leaving": True} if m.leaving else {}),
            }
            for m in entries
        ]
        self.registry.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.registry.with_suffix(".new")
        temporary.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.registry)


def check_url(url: httpx.URL) -> None:
    host = url.host
    if url.scheme != "https" or not (host in HOSTS or host.endswith(HOST_SUFFIXES)):
        raise DownloadError("host")


def file_digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def download(
    item: RemoteFile,
    target: Path,
    progress: Callable[[int, int], None] | None = None,
    cancelled: Callable[[], bool] = lambda: False,
    transport: httpx.BaseTransport | None = None,
) -> Path:
    """Fetch one pinned file into target, resuming target.part. Nothing unverified reaches target."""
    if target.is_file() and target.stat().st_size == item.bytes:
        if file_digest(target) == item.sha256:
            return target
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    have = part.stat().st_size if part.is_file() else 0
    if have >= item.bytes:
        if have == item.bytes and file_digest(part) == item.sha256:
            part.replace(target)
            return target
        part.unlink()
        have = 0
    try:
        with httpx.Client(
            timeout=httpx.Timeout(60, connect=15), trust_env=False, transport=transport
        ) as client:
            _fetch(client, item, part, have, progress, cancelled)
    except httpx.HTTPError:
        raise DownloadError("network") from None
    except OSError:
        raise DownloadError("space") from None  # The disk refused the write
    if part.stat().st_size < item.bytes:
        raise DownloadError("network")  # The part stays, to be resumed
    if file_digest(part) != item.sha256:
        part.unlink()
        raise DownloadError("hash")
    part.replace(target)
    return target


def _fetch(client, item, part, have, progress, cancelled) -> None:
    url, hops, restarted = httpx.URL(item.url), 0, False
    while True:
        if cancelled():
            raise DownloadError("cancelled")
        check_url(url)
        headers = {"Accept-Encoding": "identity"}
        if have:
            headers["Range"] = f"bytes={have}-"
        with client.stream("GET", url, headers=headers) as response:
            if response.is_redirect:
                hops += 1
                if hops > 5 or "location" not in response.headers:
                    raise DownloadError("host")
                url = url.join(response.headers["location"])
                continue
            resumed = bool(have) and response.status_code == 206
            resumed = resumed and response.headers.get("content-range", "").startswith(
                f"bytes {have}-"
            )
            if not resumed:
                if have and response.status_code in (206, 416) and not restarted:
                    have, restarted = 0, True  # Our part does not fit what the server holds
                    continue
                if response.status_code != 200:
                    raise DownloadError("network")
                have = 0
            with part.open("ab" if have else "wb") as out:
                for chunk in response.iter_bytes():
                    if cancelled():
                        raise DownloadError("cancelled")
                    have += len(chunk)
                    if have > item.bytes:
                        break
                    out.write(chunk)
                    if progress:
                        progress(have, item.bytes)
        if have > item.bytes:
            part.unlink()
            raise DownloadError("size")
        return


def unpack_engine(archive: Path, folder: Path) -> Path:
    """Unpack a verified engine zip. The folder appears only when it is whole."""
    temporary = folder.with_name(folder.name + ".new")
    shutil.rmtree(temporary, ignore_errors=True)
    try:
        with zipfile.ZipFile(archive) as source:
            for name in source.namelist():
                path = PureWindowsPath(name)
                if path.anchor or ".." in path.parts:
                    raise DownloadError("archive")
            source.extractall(temporary)
        if not next(temporary.rglob("llama-server.exe"), None):
            raise DownloadError("archive")
        shutil.rmtree(folder, ignore_errors=True)
        temporary.replace(folder)
    except (zipfile.BadZipFile, OSError):
        raise DownloadError("archive") from None
    finally:
        shutil.rmtree(temporary, ignore_errors=True)
    return next(folder.rglob("llama-server.exe"))


def missing(library: Library, catalog: Catalog, vision: bool) -> list[tuple[RemoteFile, Path]]:
    """What installing the recommended model would still fetch, and where each file goes."""
    model = catalog.models[0]
    files = (model.file, model.mmproj if vision else None)
    return absent(library, catalog.engine, model, [item for item in files if item])


def absent(library: Library, engine: Engine, model: Model, files) -> list[tuple[RemoteFile, Path]]:
    """The engine, if there is none yet, and those files of a model that are not here in full."""
    wanted = []
    if not library.engine_exe(engine):
        wanted.append((engine.file, library.folder / "engine" / engine.file.name))
    for item in files:
        target = library.target(model, item)
        # shortcut: size only here; download() hashes every file it is asked for
        if not (target.is_file() and target.stat().st_size == item.bytes):
            wanted.append((item, target))
    return wanted


def install(
    library: Library,
    catalog: Catalog,
    vision: bool,
    progress: Callable[[int, int], None] | None = None,
    cancelled: Callable[[], bool] = lambda: False,
    transport: httpx.BaseTransport | None = None,
    existing: Path | None = None,
    mmproj: Path | None = None,
    free=shutil.disk_usage,
) -> Installed:
    """Fetch what is missing; with `existing`, fetch only the engine and use that file."""
    if existing:
        for item in (existing, mmproj):
            if item:
                check_gguf(Path(item))
    wanted = missing(library, catalog, vision)
    if existing:
        wanted = [pair for pair in wanted if pair[0] == catalog.engine.file]
    fetch(library, wanted, catalog.engine, progress, cancelled, transport, free)
    if existing:
        return library.add_existing(existing, mmproj)
    return library.record(catalog.models[0], vision)


def fetch(
    library: Library,
    wanted: list[tuple[RemoteFile, Path]],
    engine: Engine,
    progress: Callable[[int, int], None] | None = None,
    cancelled: Callable[[], bool] = lambda: False,
    transport: httpx.BaseTransport | None = None,
    free=shutil.disk_usage,
) -> None:
    """Download these files after checking for room; the engine's archive is also unpacked."""
    total = sum(item.bytes for item, _ in wanted)
    if wanted:
        library.folder.mkdir(parents=True, exist_ok=True)
        kept = sum(
            part.stat().st_size
            for _, target in wanted
            if (part := target.with_name(target.name + ".part")).is_file()
        )
        if free(library.folder).free < total - kept + UNPACK_ROOM:
            raise DownloadError("space")
    done = 0
    for item, target in wanted:

        def step(have, _size, before=done):
            if progress:
                progress(before + have, total)

        uninstall.note(library.engine_dir(engine) if item == engine.file else target)
        download(item, target, step, cancelled, transport)
        done += item.bytes
        if item == engine.file:
            unpack_engine(target, library.engine_dir(engine))
            target.unlink()


def install_engine(
    library: Library,
    engine: Engine,
    progress=None,
    cancelled=lambda: False,
    transport=None,
    free=shutil.disk_usage,
) -> None:
    """Put one engine build beside the others and switch to it."""
    if engine.build not in library.builds(engine.variant):
        target = library.folder / "engine" / engine.file.name
        fetch(library, [(engine.file, target)], engine, progress, cancelled, transport, free)
    library.use_build(engine.build)


def install_files(
    library: Library,
    catalog: Catalog,
    repo: str,
    revision: str,
    files: tuple[RemoteFile, ...],
    mmproj: RemoteFile | None = None,
    progress=None,
    cancelled=lambda: False,
    transport=None,
    free=shutil.disk_usage,
) -> Installed:
    """Install a model chosen from a search: its parts, its vision file, and the engine if missing."""
    model = Model(repo, revision, "", files[0], mmproj)
    wanted = absent(library, catalog.engine, model, (*files, *([mmproj] if mmproj else [])))
    fetch(library, wanted, catalog.engine, progress, cancelled, transport, free)
    return library.record(model, vision=mmproj is not None)


def partials(library: Library, catalog: Catalog) -> list[Path]:
    """Unfinished downloads of Fairy only: the folder may hold other files."""
    parts = []
    for place in library.places:
        parts.append(place / "engine" / f"{catalog.engine.file.name}.part")
        for model in catalog.models:
            files = [library.target(model, i, place) for i in (model.file, model.mmproj) if i]
            parts += [path.with_name(path.name + ".part") for path in files]
        parts += [
            path
            for path in (place / "models").glob("*/*/*/**/*.part")
            if COMMIT.fullmatch(path.relative_to(place / "models").parts[2])
        ]
    return [path for path in dict.fromkeys(parts) if path.is_file()]


def discard_partials(library: Library, catalog: Catalog) -> int:
    parts = partials(library, catalog)
    for path in parts:
        path.unlink()
    return len(parts)


def extras(library: Library, catalog: Catalog) -> list[Extra]:
    """The other AI in Fairy's folders.

    The chosen folder may be shared, with LM Studio for one: there only what is in Fairy's notes or at a place of the
    pinned catalogue counts as hers.
    """
    found, fetched = [], {Path(text) for text in uninstall.noted()}
    for kind, part in (("speech", catalog.speech), ("reading", catalog.reading)):
        items = part.files if part else ()
        pinned = [library.target(part, item, place) for place in library.places for item in items]
        if files := tuple(p for p in pinned if p.is_file()):
            found.append(Extra(kind, part.repo.split("/")[-1], files))
    using, variant = library.engine_exe(catalog.engine), catalog.engine.variant
    for place in library.places:
        for folder in sorted((place / "engine").glob(f"b*-{variant}")):
            build = folder.name.removesuffix(f"-{variant}")
            files = tuple(p for p in folder.rglob("*") if p.is_file())
            in_use = using is not None and using.is_relative_to(folder)
            if files and not in_use and re.fullmatch(r"b\d+", build):
                known = place == library.root or folder in fetched or build == catalog.engine.build
                found.append(Extra("engine", build, files, known))
    if files := tuple(partials(library, catalog)):
        found.append(Extra("parts", "", files))
    listed = {p for m in library.listed() for p in (m.path, m.mmproj)}
    for place in library.places:
        pinned = {library.target(m, i, place) for m in catalog.models for i in (m.file, m.mmproj) if i}
        for folder in sorted((place / "models").glob("*/*/*")):
            here = sorted(folder.glob("*.gguf")) if COMMIT.fullmatch(folder.name) else []
            files = [p for p in here if p not in listed]
            if len(files) < len(here):  # The vision files beside a listed model go with that model
                files = [p for p in files if "mmproj" not in p.name.lower()]
            if files:
                known = place == library.root or all(p in fetched or p in pinned for p in files)
                name = "/".join(folder.relative_to(place / "models").parts[:2])
                found.append(Extra("lost", name, tuple(files), known))
    return found
