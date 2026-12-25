"""The AI picked in the install window: fetched while installing, and finished by Fairy when that was cut short.

    runtime\\python.exe -m fairy.setup_ai --chat e4b --eyes --voice --stop <file> [--folder <folder>]

The installer reads what this prints: "<part> <bytes so far> <bytes in all> <bytes a second>", "wait" while the
network is away, or "error <code>".
"""

import argparse
import json
import sys
import time
from collections import deque
from collections.abc import Callable
from pathlib import Path

from . import paths
from .model_files import Catalog, DownloadError, Installed, Library, absent, fetch, load_catalog

WAITS, PAUSE = 40, 3  # Two minutes without the network, then Fairy goes on at its next start


def plan_file() -> Path:
    return paths.data_dir() / "setup.json"


def saved() -> dict:
    try:
        plan = json.loads(plan_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return plan if isinstance(plan, dict) else {}


def save(plan: dict) -> None:
    plan_file().parent.mkdir(parents=True, exist_ok=True)
    plan_file().write_text(json.dumps(plan), encoding="utf-8")


def forget() -> None:
    plan_file().unlink(missing_ok=True)


def chosen(catalog: Catalog, plan: dict) -> dict:
    """The models of a plan: "chat" to talk with and "eyes" to work the screen."""
    keys = {"chat": plan.get("chat"), "eyes": "holo" if plan.get("eyes") else None}
    known = {model.key: model for model in catalog.models if model.key}
    return {part: known[key] for part, key in keys.items() if key in known}


def wanted(library: Library, catalog: Catalog, plan: dict) -> list[tuple[str, list]]:
    """What is still to be fetched, part by part."""
    engine, models = catalog.engine, chosen(catalog, plan)
    parts = []
    if models and not library.engine_exe(engine):
        parts.append(("engine", [(engine.file, library.folder / "engine" / engine.file.name)]))
    for part, model in models.items():
        files = absent(library, engine, model, (model.file, model.mmproj))
        parts.append((part, [pair for pair in files if pair[0] != engine.file]))
    if plan.get("voice") and not library.speech(catalog.speech):
        parts.append(
            (
                "voice",
                [(item, library.target(catalog.speech, item)) for item in catalog.speech.files],
            )
        )
    return [(part, files) for part, files in parts if files]


def run(
    library: Library,
    catalog: Catalog,
    plan: dict,
    progress: Callable[[int, int], None] | None = None,
    cancelled: Callable[[], bool] = lambda: False,
    tell: Callable[[str, int, int], None] | None = None,
    transport=None,
) -> Installed | None:
    """Fetch what is missing and list the models; the one to talk with, if there is one."""
    parts = wanted(library, catalog, plan)
    total = sum(item.bytes for _, files in parts for item, _ in files)
    done = 0
    for part, files in parts:

        def step(have, size, part=part, before=done):
            if tell:
                tell(part, have, size)
            if progress:
                progress(before + have, total)

        fetch(library, files, catalog.engine, step, cancelled, transport)
        done += sum(item.bytes for item, _ in files)
    listed = {part: library.record(model, True) for part, model in chosen(catalog, plan).items()}
    return listed.get("chat")


class Teller:
    """Tells the installer how far a part is, four times a second."""

    def __init__(self):
        self.part, self.told, self.seen = "", 0.0, deque(maxlen=20)
        self.waits = 0

    def __call__(self, part: str, have: int, size: int) -> None:
        now = time.monotonic()
        if part != self.part:
            self.part, self.told = part, 0.0
            self.seen.clear()
        self.waits = 0
        if have < size and now - self.told < 0.25:
            return
        self.told = now
        self.seen.append((now, have))
        first, before = self.seen[0]
        speed = int((have - before) / (now - first)) if now > first else 0
        print(part, have, size, speed, flush=True)


def main(argv=None) -> int:
    options = argparse.ArgumentParser()
    options.add_argument("--chat", default="")
    options.add_argument("--eyes", action="store_true")
    options.add_argument("--voice", action="store_true")
    options.add_argument("--stop", type=Path, required=True)
    options.add_argument("--folder", type=Path)
    given = options.parse_args(argv)
    library, tell = Library(), Teller()
    if given.folder and not library.choice.exists():
        library.set_folder(given.folder)
    plan = {"chat": given.chat, "eyes": given.eyes, "voice": given.voice}
    save(plan)  # Fairy reads it at its first start: to use the model, or to go on
    while True:
        try:
            run(library, load_catalog(), plan, cancelled=given.stop.exists, tell=tell)
            return 0
        except DownloadError as error:
            if error.code == "cancelled":
                return 2
            if error.code != "network" or tell.waits == WAITS:
                print("error", error.code, flush=True)
                return 1
        tell.waits += 1
        print("wait", flush=True)
        for _ in range(PAUSE * 5):
            if given.stop.exists():
                return 2
            time.sleep(0.2)


if __name__ == "__main__":
    sys.exit(main())
