"""Why the local model feels slow, from facts about this PC. It only reads; nothing is changed."""

import subprocess
from dataclasses import dataclass
from types import SimpleNamespace

from .local_llm import Stats
from .local_settings import load_settings
from .workspace import memory

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
OTHER_AI = {"lm studio.exe": "LM Studio", "ollama.exe": "Ollama"}
GB = 1 << 30


@dataclass(frozen=True)
class Facts:
    stats: Stats | None  # None: no model is loaded
    model_bytes: int | None
    card_bytes: int | None
    ram_free: int | None
    card_free: int | None
    other_ai: tuple[str, ...]
    preload: bool
    web_checks: bool
    memory_learning: bool


@dataclass(frozen=True)
class Finding:
    code: str
    values: dict


def diagnose(facts: Facts) -> list[Finding]:
    """Likely causes, the weightiest first. An unknown number is never treated as a problem."""
    found = []

    def add(code, **values):
        found.append(Finding(code, values))

    stats = facts.stats
    if stats and stats.layers:
        on, total = stats.layers
        if on == 0:
            add("on_cpu")
        elif on < total:
            add("split", on=on, total=total)
    if stats and stats.write_speed is not None and stats.write_speed < 10:
        add("slow_writing", speed=f"{stats.write_speed:.0f}")
    size, card = facts.model_bytes, facts.card_bytes
    if size and card and size > card:
        add("too_big", size=f"{size / GB:.1f}", card=f"{card / GB:.1f}")
    if facts.ram_free is not None and facts.ram_free < 2 * GB:
        add("low_ram", free=f"{facts.ram_free / GB:.1f}")
    # With a model loaded the card is meant to be full, so only blame others before loading.
    if stats is None and facts.card_free is not None and facts.card_free < 1500 << 20:
        add("card_busy", free=facts.card_free >> 20)
    if facts.other_ai:
        add("other_ai", apps=", ".join(facts.other_ai))
    if stats is None and not facts.preload:
        add("not_loaded")
    if stats and stats.load_seconds > 20:
        add("slow_load", seconds=f"{stats.load_seconds:.0f}")
    if facts.memory_learning:
        add("memory_learning")
    if facts.web_checks:
        add("web_checks")
    return found or [Finding("fine", {})]


def report(findings: list[Finding], t) -> str:
    return "\n\n".join("• " + t("slow_" + f.code, **f.values) for f in findings)


def snapshot(store):
    """The stored choices, copied: the database may only be read on the thread that opened it."""
    profile = store.profile("Fairy")
    values = {
        name: store.preference(name, default)
        for name, default in (("web_mode", "auto"), ("memory_on", "1"), ("memory_auto", "1"))
    }
    return SimpleNamespace(
        profile=lambda _: profile, preference=lambda name, default="": values.get(name, default)
    )


def gather(store, library, engine, run=subprocess.run, ram=memory) -> Facts:
    """Read the facts. Takes a second or so: call it away from the interface thread."""

    def output(args) -> str:
        try:
            return run(
                args, capture_output=True, text=True, timeout=10, creationflags=NO_WINDOW
            ).stdout
        except (OSError, subprocess.SubprocessError, UnicodeError):
            return ""

    running = output(["tasklist", "/fo", "csv", "/nh"]).lower()
    others = tuple(name for exe, name in OTHER_AI.items() if f'"{exe}"' in running)
    card = output(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"])
    first = card.split("\n")[0].strip()
    model = library.find(store.profile("Fairy").model)
    try:
        size = model.path.stat().st_size if model else None
    except OSError:
        size = None
    info = ram()
    settings = load_settings(library) if hasattr(library, "root") else None
    return Facts(
        stats=engine.stats(),
        model_bytes=size,
        card_bytes=engine.card_memory(),
        ram_free=info.free if info else None,
        card_free=int(first) << 20 if first.isdigit() else None,
        other_ai=others,
        preload=bool(settings and settings.preload),
        web_checks=store.preference("web_mode", "auto") == "auto",
        memory_learning=store.preference("memory_on", "1") == "1"
        and store.preference("memory_auto", "1") == "1",
    )
