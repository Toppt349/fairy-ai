"""Run the downloaded llama-server for local chat: loopback only, a new key each start."""

import atexit
import ctypes
import logging
import os
import re
import secrets
import socket
import subprocess
import threading
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field, replace
from pathlib import Path
from time import monotonic

import httpx

from . import resource_policy as resources
from .local_asr import ProcessJob
from .local_settings import EngineSettings, load_settings
from .model_files import Catalog, Installed, Library, load_catalog
from .tls import trusted

LOG = logging.getLogger("fairy.desktop_control")  # Same file as the Freefall log
LOAD_SECONDS = 120
LOADING = threading.Lock()  # One model at a time: two at once fight for the disk and the memory
QUIET = 8  # Seconds without a question before a slow model is loaded again
AGAIN = 300  # Seconds until that may happen once more: a busy processor makes it slow too, and loading cures nothing then
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class EngineError(Exception):
    """code: engine, model, start or cancelled."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Running:
    url: str
    key: str = field(repr=False)
    device: str
    context: int = 0  # Tokens a question and its answer may take together


@dataclass(frozen=True)
class Stats:
    device: str
    load_seconds: float
    layers: tuple[int, int] | None  # On the graphics card, of how many
    read_speed: float | None  # Tokens a second, from the last reply
    write_speed: float | None


OFFLOADED = re.compile(rb"offloaded (\d+)/(\d+) layers to GPU")


def devices(listing: str) -> list[tuple[str, str]]:
    return re.findall(r"^\s+(\w+\d+): (.+?)(?: \([^()]*MiB[^()]*\))?\s*$", listing, re.MULTILINE)


def pick_device(listing: str) -> str | None:
    return next((code for code, name in devices(listing) if "NVIDIA" in name), None)


def card_memory_from_listing(listing: str) -> int | None:
    """Bytes of VRAM on the NVIDIA card from `llama-server --list-devices` output."""
    found = re.search(r"NVIDIA.*\((\d+) MiB", listing or "")
    return int(found[1]) << 20 if found else None


def _file_bytes(path: Path | None) -> int | None:
    if path is None:
        return 0
    try:
        return resources.weights(path)
    except OSError:
        return None


def mmproj_fits_vram(model: Installed, vram_bytes: int | None, settings=EngineSettings()) -> bool:
    """Keep a big mmproj on CPU/RAM when model + mmproj exceeds 80% of VRAM (prevents 4 GB Vulkan OOM).

    One of at most 512 MiB (half the margin of a mode that sets one) still goes on the card: reading a
    screenshot with Holo 3.1 4B took 16 s on the CPU and 1.7 s on an RTX 3050 with as many model layers.
    """
    if not model.mmproj or not vram_bytes or vram_bytes <= 0:
        return True
    model_size = _file_bytes(model.path)
    mmproj_size = _file_bytes(model.mmproj)
    if model_size is None or mmproj_size is None:
        return True
    if settings.gpu_layers is None and mmproj_size <= ((settings.fit_margin or 1024) << 20) // 2:
        return True
    return (model_size + mmproj_size) <= int(vram_bytes * 0.80)


def context_cap_for_vram(model: Installed, settings: EngineSettings, vram_bytes: int | None) -> int:
    """Cap default context to 4096 when a tight model fills >70% of VRAM (honors explicit user context).

    Not for Gemma: most of its layers look back through a short window, so twice the context cost gemma-4-E4B
    38 MiB on an RTX 3050, with every layer still on the card and the same speed. At 4096 a web answer did not fit.
    """
    if settings.context is not None or not vram_bytes or vram_bytes <= 0:
        return settings.context_size
    model_size = _file_bytes(model.path)
    if "gemma" in model.name.casefold():
        return settings.context_size
    if model_size is not None and model_size > int(vram_bytes * 0.70):
        return min(settings.context_size, 4096)
    return settings.context_size


def server_args(
    exe: Path,
    model: Installed,
    port: int,
    device: str | None,
    cpu: bool,
    settings=EngineSettings(),
    *,
    offload_mmproj: bool = True,
    context_size: int | None = None,
    budget=None,
) -> list[str]:
    args = [str(exe), "-m", str(model.path)]
    if model.mmproj:
        args += ["--mmproj", str(model.mmproj)]
    args += ["-a", model.name, "--host", "127.0.0.1", "--port", str(port)]
    args += ["-np", "1", "-c", str(context_size or settings.context_size), "--jinja", "--reasoning", "off"]
    args += ["--no-ui", "--offline", "--sleep-idle-seconds", str(budget.idle if budget else settings.idle_seconds)]
    args += [
        "--cache-ram",
        str(budget.cache if budget else settings.cache_ram),
        "--cache-reuse",
        "256",
    ]  # Reuse the shared prompt start
    if settings.flash_attn:
        args += ["-fa", "on"]
    if settings.kv_type != "f16":
        args += ["--cache-type-k", settings.kv_type, "--cache-type-v", settings.kv_type]
    args += ["-lv", "4"]  # The level that says how many layers reached the card
    if settings.threads:
        args += ["-t", str(settings.threads)]
    if cpu:
        return args + ["--device", "none", "-ngl", "0", "--no-mmproj-offload"]
    if device:
        args += ["--device", device]
    if model.mmproj and not offload_mmproj:
        args += ["--no-mmproj-offload"]
    margin = settings.fit_margin
    if margin is None:
        pictures = _file_bytes(model.mmproj) if model.mmproj and offload_mmproj else 0
        if pictures == 0:
            margin = 256
        elif pictures and pictures <= 512 << 20:
            margin = 512  # Holo's 350 MiB took 130 more at work. A bigger part gets the engine's own 1024
    if budget and settings.gpu_layers is None:
        margin = max(margin or 0, budget.margin)
    if margin is not None:
        args += ["--fit-target", str(margin)]
    if settings.gpu_layers is not None:
        args += ["-ngl", str(settings.gpu_layers)]
    return args


def _rank(process, rank: int) -> None:
    """Set the engine's place among the programs that want the processor."""
    with suppress(AttributeError, OSError, TypeError):  # Not on Windows, or a stand-in
        ctypes.WinDLL("kernel32").SetPriorityClass(ctypes.c_void_p(int(process._handle)), rank)


@contextmanager
def hurried(*engines):
    """Before other programs while the user waits for the screen to be worked, then back to the usual place.

    A few of Holo's layers run on the processor. With it full, one short answer took 17 s at low priority and 5 at this one.
    """
    for engine in engines:
        engine.hurry(True)
    try:
        yield
    finally:
        for engine in engines:
            engine.hurry(False)


def release_unused(process) -> None:
    """Give Windows back the RAM of a loaded model's file, whose layers are on the card now: Holo held 3.8 GB, then 1.0.

    What the model does use comes back with its next answer, which took no longer (2.7 s, RTX 3050).
    """
    with suppress(AttributeError, OSError):  # Not on Windows
        ctypes.WinDLL("kernel32").K32EmptyWorkingSet(ctypes.c_void_p(int(process._handle)))


class LocalEngine:
    def __init__(
        self,
        library: Library,
        catalog: Catalog,
        spawn=subprocess.Popen,
        run=subprocess.run,
        transport: httpx.BaseTransport | None = None,
        job=ProcessJob,
        words=False,
    ):
        self.library, self.catalog = library, catalog
        self.spawn, self.run, self.transport, self.make_job = spawn, run, transport, job
        self.words = words  # A second, small model beside the main one: text only, off the graphics card
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.process = self.job = self.current = None
        self.model: Installed | None = None
        self.settings: EngineSettings | None = None  # What the running engine started with
        self.load_seconds = 0.0
        self.exe: Path | None = None
        self.layers = self.read_speed = self.write_speed = None
        self.asleep = False  # Resting: the engine runs, but its model has to load again
        self._last_used = 0.0
        self._cuda_failed = None
        self.waker: threading.Thread | None = None
        self.fastest: dict[tuple, float] = {}  # Tokens a second, by model and layers on the card
        self.asked = 0.0  # When the last question came
        self.healer: threading.Thread | None = None
        self.healed: float | None = None
        self.draft_active = self.draft_requested = False
        self.rank = self.rank_now = 0  # Windows priority class: the usual one, and the one while hurried

    def hurry(self, on: bool) -> None:
        self.rank_now = getattr(subprocess, "ABOVE_NORMAL_PRIORITY_CLASS", 0) if on else 0
        if process := self.process:
            _rank(process, self.rank_now or self.rank)

    def card_memory(self) -> int | None:
        """Bytes of memory on the NVIDIA card, when an installed engine can tell."""
        exe = self.library.engine_exe(self.catalog.engine)
        if exe is None:
            return None
        return card_memory_from_listing(self._list(exe))

    def status(self) -> Running | None:
        process, current = self.process, self.current
        return current if process is not None and process.poll() is None else None

    def stats(self) -> Stats | None:
        current = self.status()
        if current is None:
            return None
        return Stats(
            current.device, self.load_seconds, self.layers, self.read_speed, self.write_speed
        )

    def note_timings(self, timings: dict) -> None:
        self._last_used = monotonic()
        for name, key in (
            ("read_speed", "prompt_per_second"),
            ("write_speed", "predicted_per_second"),
        ):
            value = timings.get(key)
            if isinstance(value, int | float):
                setattr(self, name, float(value))
        self._heal(timings)

    def _heal(self, timings) -> None:
        """When another program needs the card, Windows moves part of the model into RAM and never back: Holo wrote 5 tokens
        a second instead of 23 from then on, also with the card free again. Loaded anew it fits what is free now.

        shortcut: a model that was slow from its first answer is not noticed, as nothing faster is known. Ask Windows how
        much of it lies in shared memory when that turns out to happen."""
        model, layers, speed, wrote = self.model, self.layers, self.write_speed, timings.get("predicted_n")
        if not (model and layers and layers[0] and speed and isinstance(wrote, int) and wrote >= 8):
            return
        best = self.fastest[model.name, layers] = max(speed, self.fastest.get((model.name, layers), 0))
        now = monotonic()
        if speed > best / 2 or self.healed is not None and now - self.healed < AGAIN or self.healer and self.healer.is_alive():
            return
        self.healer = threading.Thread(target=self._load_again, args=(self.process, now), name="fairy-heal", daemon=True)
        self.healer.start()

    def _load_again(self, process, since) -> None:
        while (left := max(since, self.asked) + QUIET - monotonic()) > 0 or self._working():
            if self.stopping.wait(max(left, 1)):
                return
        with self.lock:
            if self.process is not process or self.stopping.is_set() or not self.model or monotonic() - self.asked < QUIET:
                return
            name, self.healed = self.model.name, monotonic()
            LOG.info("Local engine %s writes slowly, part of it left the card: loading it again", name)
            self._stop()
        with suppress(EngineError):  # The next question reports what is wrong
            if not self.stopping.is_set():
                self.ensure(name)

    def _working(self) -> bool:
        """The engine is in the middle of an answer. Unknown counts as no: a hung engine is best loaded anew."""
        current = self.status()
        if current is None:
            return False
        with suppress(httpx.HTTPError, ValueError, TypeError, AttributeError), httpx.Client(
            trust_env=False, verify=trusted(), timeout=2, transport=self.transport
        ) as client:
            slots = client.get(current.url.removesuffix("/v1") + "/slots", headers={"Authorization": f"Bearer {current.key}"}).json()
            return any(slot.get("is_processing") for slot in slots)
        return False

    def wake(self, after: threading.Thread | None = None) -> threading.Thread | None:
        """A question is coming: load again now what rests. Holo needs about 6 s, so nobody waits for it here.
        after: a loading that goes first."""
        process, current = self.process, self.status()
        if not self.asleep or current is None or (self.waker and self.waker.is_alive()):
            return self.waker

        def work():
            if after:
                after.join()
            with (
                suppress(httpx.HTTPError),  # The question itself reports what is wrong
                httpx.Client(trust_env=False, verify=trusted(), timeout=LOAD_SECONDS, transport=self.transport) as client,
            ):
                client.post(
                    current.url.removesuffix("/v1") + "/tokenize",  # The smallest request that wakes the engine
                    json={"content": "."},
                    headers={"Authorization": f"Bearer {current.key}"},
                )
                release_unused(process)

        self.waker = threading.Thread(target=work, name="fairy-wake", daemon=True)
        self.waker.start()
        return self.waker

    def running(self, name: str) -> bool:
        return self.status() is not None and self.model is not None and self.model.name == name

    def ensure(self, name: str, cancel: threading.Event | None = None, *, workload="chat") -> Running:
        """Start the engine with this model, or return the one already running it."""
        cancel, loading = cancel or threading.Event(), False
        self.asked = monotonic()
        while not self.lock.acquire(timeout=0.1):
            if cancel.is_set():
                raise EngineError("cancelled")
        try:
            self.stopping.clear()
            model = self.library.find(name)
            # Preloading changes when a model loads, not how it runs: no restart for it.
            settings = replace(load_settings(self.library), preload=False)
            if self.words:
                settings = replace(settings, mode="saving", device="cpu", context=4096, keep=1800)
                model = model and replace(model, mmproj=None)
            exe = self.library.engine_exe(self.catalog.engine)
            cuda = resources.cuda_sibling(exe, settings)
            if cuda == self._cuda_failed:
                cuda = None
            self._last_used = monotonic()
            same = model is not None and model == self.model and settings == self.settings
            same = same and (cuda or exe) == self.exe  # Another engine build means a fresh start
            turbo = (
                workload == "code_turbo" and model is not None and settings.device != "cpu"
                and (_file_bytes(model.path) or 0) > (8 << 30)
            )
            if same and self.status():
                switch = (turbo and not self.draft_requested) or (
                    workload == "code" and self.draft_active
                )
                if not switch or not self._confirmed_idle():
                    self.wake()
                    return self.current
            self.draft_requested = turbo
            self.draft_active = False
            self._stop()
            if exe is None:
                raise EngineError("engine")
            if model is None:
                raise EngineError("model")
            while not LOADING.acquire(timeout=0.1):
                if cancel.is_set() or self.stopping.is_set():
                    raise EngineError("cancelled")
            loading = True
            for binary in ([cuda, exe] if cuda else [exe]):
                if cancel.is_set() or self.stopping.is_set():
                    raise EngineError("cancelled")
                running = self._try_backend(binary, model, settings, cancel, binary == cuda, workload)
                if running:
                    self.settings, self.exe = settings, binary
                    self._last_used = monotonic()
                    if settings.keep is None and isinstance(self.process, subprocess.Popen):
                        threading.Thread(target=self._watch_pressure, args=(self.process,), daemon=True).start()
                    return running
                if binary == cuda:
                    self._cuda_failed = cuda  # Do not restart a working Vulkan fallback each turn.
            raise EngineError("start")
        finally:
            if loading:
                LOADING.release()
            self.lock.release()

    def _try_backend(self, exe, model, settings, cancel, cuda, workload):
        listing = self._list(exe)
        card = pick_device(listing)
        if cuda and (not card or not card.startswith("CUDA")):
            return None
        vram = card_memory_from_listing(listing)
        found = dict(devices(listing))
        attempts = []
        if found and settings.device != "cpu":
            attempts.append((card, False, found.get(card, "GPU")))
        if not cuda and settings.device != "gpu":
            attempts.append((None, True, "CPU"))
        pressure = resources.sample()
        size = _file_bytes(model.path) or 0
        draft = (
            self.draft_requested and card and settings.device != "cpu"
            and not pressure.low and self._supports_draft(exe)
        )
        for device, cpu, label in attempts:
            for flash in ((True, False) if settings.flash_attn else (False,)):
                if cancel.is_set() or self.stopping.is_set():
                    raise EngineError("cancelled")
                active = replace(settings, flash_attn=flash)
                ctx = active.context_size if cpu else context_cap_for_vram(model, active, vram)
                budget = resources.plan(
                    active, pressure, listing, device, size, ctx,
                    mmproj_fits_vram(model, vram, active), cuda, workload,
                )
                began = monotonic()
                for use_draft in ((True, False) if draft and not cpu else (False,)):
                    if cancel.is_set() or self.stopping.is_set():
                        raise EngineError("cancelled")
                    try:
                        running = self._start(
                            exe, model, device, cpu, label, cancel, active,
                            offload_mmproj=budget.vision_gpu, context_size=budget.context,
                            budget=budget, draft=use_draft,
                        )
                    except EngineError as error:
                        if not use_draft or error.code != "incompatible":
                            raise
                        running = None
                    if running:
                        self.draft_active = use_draft
                        break
                    draft = False
                if running:
                    self.load_seconds = monotonic() - began
                    return running
        return None

    def _watch_pressure(self, process):
        """Only retire a confirmed idle server. Never resize a running generation."""
        while not self.stopping.wait(5):
            if self.process is not process or process.poll() is not None:
                return
            if self.asleep:
                continue
            pressure = resources.sample()
            if not (pressure.low or pressure.fullscreen or pressure.voice):
                continue
            grace = 30 if pressure.low or pressure.fullscreen else 90
            if monotonic() - self._last_used < grace:
                continue
            with self.lock:
                if self.process is not process or self.stopping.is_set():
                    return
                if self.asleep or monotonic() - self._last_used < grace:
                    continue
                if self._confirmed_idle():
                    self._stop()
                    return
                self._last_used = monotonic()

    def _confirmed_idle(self):
        current = self.status()
        if current is None:
            return False
        try:
            response = httpx.get(
                current.url.removesuffix("/v1") + "/slots",
                headers={"Authorization": f"Bearer {current.key}"},
                trust_env=False, timeout=1,
            )
            slots = response.json() if response.is_success else None
            return isinstance(slots, list) and bool(slots) and all(
                isinstance(s, dict) and s.get("is_processing") is False for s in slots
            )
        except (httpx.HTTPError, ValueError):
            return False

    def _supports_draft(self, exe: Path) -> bool:
        try:
            help_text = self.run(
                [str(exe), "--help"], cwd=exe.parent, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                encoding="utf-8", errors="replace", timeout=8, creationflags=NO_WINDOW,
            ).stdout
            return all(flag in help_text for flag in (
                "--spec-type", "ngram-simple", "--spec-ngram-simple-size-n", "--spec-ngram-simple-size-m"
            ))
        except (OSError, subprocess.SubprocessError):
            return False

    def _list(self, exe: Path) -> str:
        try:
            return self.run(
                [str(exe), "--list-devices"],
                cwd=exe.parent,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                creationflags=NO_WINDOW,
            ).stdout
        except (OSError, subprocess.SubprocessError):
            return ""

    def _start(
        self,
        exe,
        model,
        device,
        cpu,
        label,
        cancel,
        settings,
        *,
        offload_mmproj: bool = True,
        context_size: int | None = None,
        budget=None,
        draft=False,
    ) -> Running | None:
        """One attempt. None means it failed and another way may be tried."""
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        key = secrets.token_urlsafe(24)
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("LLAMA_")}
        env["LLAMA_API_KEY"] = key
        ready, began = False, monotonic()
        incompatible = threading.Event()
        watcher = None
        self.layers = self.read_speed = self.write_speed = None
        self.asleep = False
        self.rank = getattr(
            subprocess, "BELOW_NORMAL_PRIORITY_CLASS" if settings.low_priority else "NORMAL_PRIORITY_CLASS", 0
        )
        try:
            self.job = self.make_job()
            self.process = self.spawn(
                server_args(
                    exe,
                    model,
                    port,
                    device,
                    cpu,
                    settings,
                    offload_mmproj=offload_mmproj,
                    context_size=context_size,
                    budget=budget,
                ) + ([
                    "--spec-type", "ngram-simple",
                    "--spec-ngram-simple-size-n", "6", "--spec-ngram-simple-size-m", "8",
                ] if draft else []),
                cwd=exe.parent,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=NO_WINDOW | (self.rank_now or self.rank),
            )
            self.job.attach(self.process)
            if output := getattr(self.process, "stdout", None):
                watcher = threading.Thread(target=self._watch, args=(output, incompatible), daemon=True)
                watcher.start()
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}",
                headers={"Authorization": f"Bearer {key}"},
                trust_env=False,
                verify=trusted(),
                transport=self.transport,
            ) as client:
                deadline = monotonic() + LOAD_SECONDS
                while self.process.poll() is None and monotonic() < deadline:
                    if cancel.is_set() or self.stopping.is_set():
                        raise EngineError("cancelled")
                    try:
                        if client.get("/health", timeout=0.5).is_success:
                            # A dead process means something else answered on that port.
                            if self.process.poll() is None:
                                ready = True
                                release_unused(self.process)
                                break
                    except httpx.TransportError:
                        pass
                    cancel.wait(0.1)
        except OSError:
            pass
        finally:
            LOG.info("Local engine %s %s after %.1fs", model.name, "ready" if ready else "not started", monotonic() - began)
            if not ready:
                self._stop()
        if not ready:
            if watcher is not None:
                watcher.join(timeout=0.5)
            if incompatible.is_set() and not cancel.is_set() and not self.stopping.is_set():
                raise EngineError("incompatible")
            return None
        self.model = model
        self.current = Running(f"http://127.0.0.1:{port}/v1", key, label, context_size or settings.context_size)
        return self.current

    def _watch(self, output, incompatible=None) -> None:
        """Drain the engine's log, keeping only the layer count and whether it rests. Nothing is stored."""
        try:
            for line in output:
                # Only retain the failure category, never the engine's raw output.
                if incompatible is not None and b"error loading model" in line.lower() and (
                    b"unknown pre-tokenizer type" in line.lower() or b"unknown model architecture" in line.lower()
                ):
                    incompatible.set()
                found = OFFLOADED.search(line)
                if self.process is None or self.process.stdout is not output:
                    continue
                if found:
                    self.layers, self.asleep = (int(found[1]), int(found[2])), False
                elif b"server is entering sleeping state" in line:
                    self.asleep = True
                elif b"server is exiting sleeping state" in line and self.model:
                    LOG.info("Local engine %s loads again after a rest", self.model.name)
        except (OSError, ValueError):
            pass  # The pipe closed with the engine

    def _stop(self) -> None:
        job, process = self.job, self.process
        if self.model:
            LOG.info("Local engine %s closed", self.model.name)
        self.job = self.process = self.current = self.model = self.settings = None
        if job:
            job.close()
        if process:
            if process.poll() is None:
                process.kill()
            process.wait()

    def close(self) -> None:
        self.stopping.set()  # A model still loading gives up first
        with self.lock:
            self._stop()


def preload(engine, name: str, cancel: threading.Event) -> threading.Thread | None:
    """Load the model in the background if the user asked for that. A failure shows at the first question."""
    if not name or not load_settings(engine.library).preload:
        return None

    def work():
        try:
            pressure = resources.sample()
            if not (pressure.low or pressure.fullscreen or pressure.voice):
                engine.ensure(name, cancel)
        except Exception:  # noqa: BLE001 - the same error is reported when a question is sent
            pass

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    return thread


_shared: LocalEngine | None = None
_shared_lock = threading.Lock()


def shared() -> LocalEngine:
    global _shared
    with _shared_lock:
        if _shared is None:
            _shared = LocalEngine(Library(), load_catalog())
            atexit.register(_shared.close)
        return _shared
