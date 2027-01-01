"""Lightweight Windows signals and local model resource budgets, independent of Qt."""

import ctypes
import re
import sys
from dataclasses import dataclass
from pathlib import Path

VOICE = r"Local\FairyReferenceCudaActive"


def voice_handle(create=False):
    """The last voice worker releases the named event, including on process exit."""
    if sys.platform != "win32":
        return None
    kernel = ctypes.windll.kernel32
    if create:
        kernel.CreateEventW.restype = ctypes.c_void_p
        return kernel.CreateEventW(None, True, True, VOICE)
    kernel.OpenEventW.restype = ctypes.c_void_p
    return kernel.OpenEventW(0x100000, False, VOICE)


def release_voice(handle):
    if handle:
        ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(handle))


@dataclass(frozen=True)
class Pressure:
    fullscreen: bool = False
    voice: bool = False
    ram: int | None = None
    commit: int | None = None
    vram: int | None = None

    @property
    def low(self):
        return (
            (self.ram is not None and self.ram < 2048)
            or (self.commit is not None and self.commit < 3072)
            or (self.vram is not None and self.vram < 256)
        )


def free_vram():
    """Query the first NVIDIA card without spawning a command or loading CUDA."""
    try:
        nvml = ctypes.WinDLL("nvml.dll", winmode=0x800)  # System32 only
        if nvml.nvmlInit_v2() != 0:
            return None
        try:
            device = ctypes.c_void_p()
            if nvml.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(device)) != 0:
                return None
            memory = (ctypes.c_ulonglong * 3)()  # total, free, used
            if nvml.nvmlDeviceGetMemoryInfo(device, ctypes.byref(memory)) == 0:
                return memory[1] >> 20
        finally:
            nvml.nvmlShutdown()
    except (OSError, AttributeError):
        return None
    return None


def sample():
    if sys.platform != "win32":
        return Pressure()
    # MEMORYSTATUSEX has two DWORDs followed by seven unsigned 64-bit counts.
    memory = (ctypes.c_ulonglong * 8)()
    memory[0] = ctypes.sizeof(memory)
    ram = commit = None
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
        ram, commit = memory[2] >> 20, memory[4] >> 20
    state = ctypes.c_int()
    ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
    handle = voice_handle()
    release_voice(handle)
    return Pressure(state.value in (2, 3), bool(handle), ram, commit, free_vram())


def weights(path: Path):
    match = re.search(r"-00001-of-(\d{5})\.gguf$", path.name, re.I)
    if not match:
        return path.stat().st_size
    prefix = path.name[: match.start()]
    suffix = path.name[match.start() + 6 :]
    return sum(
        p.stat().st_size
        for p in path.parent.iterdir()
        if p.name.startswith(prefix + "-")
        and p.name.endswith(suffix)
        and len(p.name) == len(path.name)
        and p.name[len(prefix) + 1 : len(prefix) + 6].isdigit()
    )


def cuda_sibling(exe, settings):
    """Only an explicitly enabled, same-build local installation may replace Vulkan."""
    if not exe or settings.device == "cpu" or not re.fullmatch(r"b\d+-vulkan", exe.parent.name):
        return None
    folder = exe.parent.with_name(exe.parent.name.removesuffix("vulkan") + "cuda-13.5")
    candidate = folder / "llama-server.exe"
    if (folder / "fairy-enabled").is_file() and candidate.is_file():
        return candidate
    return None


@dataclass(frozen=True)
class Budget:
    margin: int
    cache: int
    idle: int
    context: int
    vision_gpu: bool


def plan(settings, pressure, listing, device, size, context, vision_gpu, cuda, workload="chat"):
    """Let llama.cpp fit layers to current free VRAM, after reserving a margin in MiB."""
    free = next(
        (
            int(m[1])
            for line in listing.splitlines()
            if device
            and line.strip().startswith(device + ":")
            and (m := re.search(r", (\d+) MiB free", line))
        ),
        None,
    )
    tight = any(x is not None and x < 2048 for x in (free, pressure.vram))
    busy = pressure.fullscreen or pressure.voice or tight
    big = size > 8 << 30
    screen = workload in ("control", "desktop")
    margin = 768 if big else 384
    if screen:
        margin = max(margin, 640)
    if pressure.voice:
        margin = max(margin, 896)
    if pressure.fullscreen:
        margin = max(margin, 1536)
    if tight:
        margin = max(margin, 768)
    if settings.context is None:
        if screen:
            context = min(context, 4096)
        elif big and cuda and settings.kv_type == "q8_0" and not (pressure.low or busy):
            context = min(8192, settings.context_size)
        elif busy or pressure.low:
            context = min(context, 4096)
    if settings.gpu_layers is None and (busy or pressure.low):
        vision_gpu = False
    # Code benefits from prompt reuse on successive edits. Bound the host cache on large models.
    cap = 512 if workload in {"code", "code_turbo"} else 256
    cache = min(
        settings.cache_ram,
        128 if pressure.low else 256 if busy else cap if big else settings.cache_ram,
    )
    idle = (
        settings.idle_seconds
        if settings.keep is not None
        else min(
            settings.idle_seconds,
            120 if busy or pressure.low else 300 if big else settings.idle_seconds,
        )
    )
    return Budget(margin, cache, idle, context, vision_gpu)
