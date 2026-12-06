"""Run the downloaded llama-server for local chat: loopback only, a new key each start."""

import atexit
import os
import re
import secrets
import socket
import subprocess
import threading
from dataclasses import dataclass, field, replace
from pathlib import Path
from time import monotonic

import httpx

from .local_asr import ProcessJob
from .local_settings import EngineSettings, load_settings
from .model_files import Catalog, Installed, Library, load_catalog

LOAD_SECONDS = 120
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


def server_args(
    exe: Path, model: Installed, port: int, device: str | None, cpu: bool, settings=EngineSettings()
) -> list[str]:
    args = [str(exe), "-m", str(model.path)]
    if model.mmproj:
        args += ["--mmproj", str(model.mmproj)]
    args += ["-a", model.name, "--host", "127.0.0.1", "--port", str(port)]
    args += ["-np", "1", "-c", str(settings.context_size), "--jinja", "--reasoning", "off"]
    args += ["--no-ui", "--offline", "--sleep-idle-seconds", str(settings.idle_seconds)]
    args += [
        "--cache-ram",
        str(settings.cache_ram),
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
    if settings.fit_margin is not None:
        args += ["--fit-target", str(settings.fit_margin)]
    if settings.gpu_layers is not None:
        args += ["-ngl", str(settings.gpu_layers)]
    return args


class LocalEngine:
    def __init__(
        self,
        library: Library,
        catalog: Catalog,
        spawn=subprocess.Popen,
        run=subprocess.run,
        transport: httpx.BaseTransport | None = None,
        job=ProcessJob,
    ):
        self.library, self.catalog = library, catalog
        self.spawn, self.run, self.transport, self.make_job = spawn, run, transport, job
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.process = self.job = self.current = None
        self.model: Installed | None = None
        self.settings: EngineSettings | None = None  # What the running engine started with
        self.load_seconds = 0.0
        self.exe: Path | None = None
        self.layers = self.read_speed = self.write_speed = None

    def card_memory(self) -> int | None:
        """Bytes of memory on the NVIDIA card, when an installed engine can tell."""
        exe = self.library.engine_exe(self.catalog.engine)
        if exe is None:
            return None
        found = re.search(r"NVIDIA.*\((\d+) MiB", self._list(exe))
        return int(found[1]) << 20 if found else None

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
        for name, key in (
            ("read_speed", "prompt_per_second"),
            ("write_speed", "predicted_per_second"),
        ):
            value = timings.get(key)
            if isinstance(value, int | float):
                setattr(self, name, float(value))

    def running(self, name: str) -> bool:
        return self.status() is not None and self.model is not None and self.model.name == name

    def ensure(self, name: str, cancel: threading.Event | None = None) -> Running:
        """Start the engine with this model, or return the one already running it."""
        cancel = cancel or threading.Event()
        while not self.lock.acquire(timeout=0.1):
            if cancel.is_set():
                raise EngineError("cancelled")
        try:
            self.stopping.clear()
            model = self.library.find(name)
            # Preloading changes when a model loads, not how it runs: no restart for it.
            settings = replace(load_settings(self.library), preload=False)
            exe = self.library.engine_exe(self.catalog.engine)
            same = model is not None and model == self.model and settings == self.settings
            same = same and exe == self.exe  # Another engine build means a fresh start
            if same and self.status():
                return self.current
            self._stop()
            if exe is None:
                raise EngineError("engine")
            if model is None:
                raise EngineError("model")
            listing = self._list(exe)
            found = devices(listing)
            card = pick_device(listing)
            attempts = [(None, True, "CPU")]
            if found and settings.device != "cpu":
                label = dict(found).get(card, "GPU")
                attempts.insert(0, (card, False, label))
            if settings.device == "gpu":
                attempts = [a for a in attempts if not a[1]]  # No silent move to the CPU
            # A build that cannot compress the cache or use flash attention gets one plain try on the same device.
            plain = replace(settings, flash_attn=False)
            if settings.flash_attn:
                attempts = [x for a in attempts for x in (a, (*a, plain))]
            for device, cpu, label, *other in attempts:
                began = monotonic()
                running = self._start(exe, model, device, cpu, label, cancel, *other or [settings])
                if running:
                    self.settings, self.load_seconds = settings, monotonic() - began
                    self.exe = exe
                    return running
            raise EngineError("start")
        finally:
            self.lock.release()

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

    def _start(self, exe, model, device, cpu, label, cancel, settings) -> Running | None:
        """One attempt. None means it failed and another way may be tried."""
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        key = secrets.token_urlsafe(24)
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("LLAMA_")}
        env["LLAMA_API_KEY"] = key
        ready = False
        self.layers = self.read_speed = self.write_speed = None
        try:
            self.job = self.make_job()
            self.process = self.spawn(
                server_args(exe, model, port, device, cpu, settings),
                cwd=exe.parent,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=NO_WINDOW
                | (
                    getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
                    if settings.low_priority
                    else 0
                ),
            )
            self.job.attach(self.process)
            if output := getattr(self.process, "stdout", None):
                threading.Thread(target=self._watch, args=(output,), daemon=True).start()
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}",
                headers={"Authorization": f"Bearer {key}"},
                trust_env=False,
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
                                break
                    except httpx.TransportError:
                        pass
                    cancel.wait(0.1)
        except OSError:
            pass
        finally:
            if not ready:
                self._stop()
        if not ready:
            return None
        self.model = model
        self.current = Running(f"http://127.0.0.1:{port}/v1", key, label)
        return self.current

    def _watch(self, output) -> None:
        """Drain the engine's log, keeping only the layer count. Nothing is stored."""
        try:
            for line in output:
                found = OFFLOADED.search(line)
                if found and self.process is not None and self.process.stdout is output:
                    self.layers = (int(found[1]), int(found[2]))
        except (OSError, ValueError):
            pass  # The pipe closed with the engine

    def _stop(self) -> None:
        job, process = self.job, self.process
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
