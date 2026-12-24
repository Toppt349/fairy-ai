"""How the local engine uses this computer: three ready modes, plus values set by hand."""

import json
from dataclasses import asdict, dataclass

from .model_files import Library

# fit: free video memory (MiB) left unused; None: as little as the model allows (server_args).
MODES = {
    "saving": {"context": 6144, "fit": 1536, "idle": 120, "low_priority": True, "cache": 256},
    "balanced": {"context": 8192, "fit": None, "idle": 600, "low_priority": True, "cache": 1024},
    "fast": {"context": 12288, "fit": None, "idle": 1800, "low_priority": False, "cache": 2048},
}
DEVICES = ("auto", "gpu", "cpu")
CONTEXTS = (4096, 8192, 12288, 16384, 32768)
KV_CACHES = ("q8_0", "f16")  # q8_0 halves the attention cache; f16 is the engine's own
KEEPS = (120, 600, 1800, 3600, -1)  # Seconds a model stays loaded; -1: until Fairy closes


@dataclass(frozen=True)
class EngineSettings:
    mode: str = "balanced"
    device: str = "auto"
    gpu_layers: int | None = None  # None: the engine fits what it can
    context: int | None = None  # None: the mode's own
    threads: int | None = None  # None: the engine chooses
    keep: int | None = None  # None: the mode's own
    preload: bool = False  # Load the model when Fairy opens
    flash_attn: bool = True  # Needed for a compressed cache, and faster on a small card
    kv_cache: str = "q8_0"

    @property
    def context_size(self) -> int:
        return self.context or MODES[self.mode]["context"]

    @property
    def kv_type(self) -> str:
        """Cache type for keys and values; a compressed value cache needs flash attention."""
        return self.kv_cache if self.flash_attn else "f16"

    @property
    def fit_margin(self) -> int | None:
        return MODES[self.mode]["fit"]

    @property
    def idle_seconds(self) -> int:
        return self.keep or MODES[self.mode]["idle"]

    @property
    def cache_ram(self) -> int:
        """MiB of RAM for remembered prompts; the engine's own limit is 8192."""
        return MODES[self.mode]["cache"]

    @property
    def low_priority(self) -> bool:
        return MODES[self.mode]["low_priority"]


def _valid(name: str, value) -> bool:
    if name == "mode":
        return value in MODES
    if name == "device":
        return value in DEVICES
    if name == "kv_cache":
        return value in KV_CACHES
    if name in ("preload", "flash_attn"):
        return type(value) is bool
    if type(value) is not int:
        return False
    if name == "keep":
        return value in KEEPS
    if name == "context":
        return value in CONTEXTS
    return 0 <= value <= 999 if name == "gpu_layers" else 1 <= value <= 256


def load_settings(library: Library) -> EngineSettings:
    try:
        data = json.loads((library.root / "engine_settings.json").read_text(encoding="utf-8"))
        known = asdict(EngineSettings())
        return EngineSettings(**{k: v for k, v in data.items() if k in known and _valid(k, v)})
    except (OSError, ValueError, TypeError, AttributeError):
        return EngineSettings()


def save_settings(library: Library, settings: EngineSettings) -> None:
    library.root.mkdir(parents=True, exist_ok=True)
    path = library.root / "engine_settings.json"
    path.write_text(json.dumps(asdict(settings)), encoding="utf-8")
