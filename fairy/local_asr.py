"""Use the installed Qwen speech engine over an authenticated loopback connection."""

import base64
import ctypes
import io
import os
import secrets
import socket
import subprocess
import wave
from ctypes import wintypes
from pathlib import Path
from time import monotonic, sleep

import httpx

from . import paths
from .voice_audio import RATE

# Words the engine otherwise mishears, given to it as context. Kept as a bare list: a labelled one was once repeated
# back for a silent recording.
VOCABULARY = (
    "แฟรี่ Fairy หยุด พักก่อน ทำต่อ ถึงไหนแล้ว ใช่ ไม่ เปิด ปิด ยูทูป YouTube Spotify Chrome Notepad "
    "Settings สรุปวันนี้ วาดรูป ทำสไลด์ แปลหน้าจอ ดูหน้าจอ ค้นหา ความจำ โค้ด Python GitHub MCP "
    "เสก คราฟต์ วิธีคราฟต์ คบเพลิง เพชร ฆ่ามอนสเตอร์ กลางวัน กลางคืน เปิดยูทูป Minecraft "
    "Paint Discord เครื่องคิดเลข การตั้งค่า บลูทูธ เลื่อนหน้าจอลง เลื่อนหน้าจอขึ้น เต็มจอ ย้อนกลับ ดินสอ ยางลบ เพลงที่ถูกใจ"
)


def asr_threads() -> int:
    """Use physical CPU cores (4..8) so Qwen3-ASR decodes near full speed without starving the UI."""
    return min(8, max(4, (os.cpu_count() or 8) // 2))


class JobLimits(ctypes.Structure):
    _fields_ = [
        ("process_time", ctypes.c_int64),
        ("job_time", ctypes.c_int64),
        ("flags", wintypes.DWORD),
        ("min_working_set", ctypes.c_size_t),
        ("max_working_set", ctypes.c_size_t),
        ("processes", wintypes.DWORD),
        ("affinity", ctypes.c_size_t),
        ("priority", wintypes.DWORD),
        ("scheduling", wintypes.DWORD),
        ("io", ctypes.c_uint64 * 6),
        ("memory", ctypes.c_size_t * 4),
    ]


class ProcessJob:
    """Terminate the engine even when Fairy's voice worker is forcibly stopped."""

    def __init__(self):
        self.api = api = ctypes.WinDLL("kernel32", use_last_error=True)
        api.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
        api.CreateJobObjectW.restype = wintypes.HANDLE
        api.SetInformationJobObject.argtypes = (
            wintypes.HANDLE,
            ctypes.c_int,
            ctypes.c_void_p,
            wintypes.DWORD,
        )
        api.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
        api.CloseHandle.argtypes = (wintypes.HANDLE,)
        self.handle = api.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        if not self.limit(0x2000):  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            error = ctypes.WinError(ctypes.get_last_error())
            self.close()
            raise error

    def limit(self, flags):
        limits = JobLimits(flags=flags)
        return self.api.SetInformationJobObject(
            self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)
        )

    def attach(self, process):
        if not self.api.AssignProcessToJobObject(self.handle, int(process._handle)):
            raise ctypes.WinError(ctypes.get_last_error())

    def close(self):
        self.api.CloseHandle(self.handle)

    def release(self):
        """Close without ending the programs that still run."""
        self.limit(0)
        self.close()


def wav_payload(pcm):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        audio.writeframes(pcm)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def transcript_text(raw):
    if not isinstance(raw, str):
        raise ValueError("invalid transcription")
    if not raw.strip() or raw.strip() == "language None":
        return ""
    language, marker, text = raw.partition("<asr_text>")
    if not marker or not language.startswith("language "):
        raise ValueError("missing transcription marker")
    text = text.removesuffix("<|im_end|>").strip()
    squeezed = text.replace(" ", "")
    if len(squeezed) >= 30 and squeezed in VOCABULARY.replace(" ", ""):
        return ""  # the word list itself came back: nothing was said
    return text


def asr_root():
    """FAIRY_ASR_ROOT if set, else D:/FAIRY, FAIRY beside this project, or asr in Fairy's data folder."""
    chosen = os.getenv("FAIRY_ASR_ROOT")
    if chosen is not None:
        return chosen
    beside = Path(__file__).resolve().parents[2] / "FAIRY"
    own = paths.data_dir() / "asr"
    places = (own, beside) if paths.portable_root() else (Path("D:/FAIRY"), beside, own)
    return next((str(p) for p in places if LocalASR.installed(p)), "D:/FAIRY")


class LocalASR:
    @classmethod
    def installed(cls, root):
        assets = Path(root).expanduser().resolve() / "assets"
        engine = assets / "engine-b11669" / "llama-server.exe"
        models = assets / "asr-code-switch"
        model = models / "Qwen3-ASR-0.6B-Q8_0.gguf"
        audio = models / "mmproj-Qwen3-ASR-0.6B-Q8_0.gguf"
        if engine.is_file() and model.is_file() and audio.is_file():
            return cls(engine, model, audio)
        return None

    def __init__(self, engine, model, audio):
        self.engine, self.model, self.audio = engine, model, audio
        self.client = self.process = self.job = None

    def start(self):
        if self.process is not None and self.process.poll() is None:
            return
        self.close()
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        key = secrets.token_urlsafe(24)
        self.job = ProcessJob()
        threads = str(asr_threads())
        args = [
            str(self.engine),
            "-m",
            str(self.model),
            "--mmproj",
            str(self.audio),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--api-key",
            key,
            "--device",
            "none",
            "-ngl",
            "0",
            "--no-mmproj-offload",
            "-c",
            "2048",
            "-np",
            "1",
            "-a",
            "fairy-asr",
            "--jinja",
            "--reasoning",
            "off",
            "--no-webui",
            "-t",
            threads,
            "-tb",
            threads,
            "-b",
            "512",
            "-ub",
            "512",
            "--poll",
            "0",
            "--poll-batch",
            "0",
            "--log-verbosity",
            "0",
        ]
        try:
            self.process = subprocess.Popen(
                args,
                cwd=self.engine.parent,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            self.job.attach(self.process)
            self.client = httpx.Client(
                base_url=f"http://127.0.0.1:{port}",
                headers={"Authorization": f"Bearer {key}"},
                timeout=20,
                trust_env=False,
                follow_redirects=False,
            )
            deadline = monotonic() + 18
            while self.process.poll() is None and monotonic() < deadline:
                try:
                    if self.client.get("/health", timeout=0.5).is_success:
                        return
                except httpx.TransportError:
                    pass
                sleep(0.1)
            raise OSError("speech engine did not start")
        except Exception:
            self.close()
            raise

    def transcribe(self, pcm, partial=False):
        if len(pcm) < RATE // 5:
            return ""
        self.start()
        audio = {"data": wav_payload(pcm), "format": "wav"}
        room, sayable = 128 if partial else 384, 24 + 40 * len(pcm) // (RATE * 2)  # People need about 10 a second
        response = self.client.post(
            "/v1/chat/completions",
            json={
                "model": "fairy-asr",
                "messages": [
                    {"role": "system", "content": VOCABULARY},
                    {"role": "user", "content": [{"type": "input_audio", "input_audio": audio}]},
                ],
                "max_tokens": min(room, sayable),
                "temperature": 0,
                "cache_prompt": True,
                "stream": False,
            },
        )
        response.raise_for_status()
        try:
            choice = response.json()["choices"][0]
            if choice["finish_reason"] == "length":
                if sayable < room:
                    return ""  # Noise: the engine makes up words without end
                raise ValueError("transcription truncated")
            return transcript_text(choice["message"]["content"])
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError("invalid speech engine response") from exc

    def close(self):
        if self.client:
            self.client.close()
            self.client = None
        if self.job:
            self.job.close()
            self.job = None
        if self.process:
            if self.process.poll() is None:
                self.process.kill()
            self.process.wait()
            self.process = None
