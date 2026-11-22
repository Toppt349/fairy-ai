"""The model files: where they are kept, and downloading them (only when the user has said yes).

Only the official files below can be fetched: the four MediaPipe files from Google's MediaPipe model storage, and the
YOLOX object detector from the YOLOX project's GitHub release. A download is written to a temporary name and renamed once
its size matches the server's (and, where a checksum is pinned, once the checksum matches), so a half or altered file never
looks complete. The licence of each MediaPipe model card on Hugging Face (litert-community) is Apache-2.0, as read from
the card's metadata; YOLOX is Apache-2.0 per its GitHub repository's licence.
"""

import hashlib
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

BASE = "https://storage.googleapis.com/mediapipe-models/"
HOST = "storage.googleapis.com"
CHUNK = 64 * 1024
LICENCE = "Apache-2.0 (ตามการ์ดโมเดลของ Google บน Hugging Face)"
YOLOX_URL = (
    "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_tiny.onnx"
)
# Where a download may start and where GitHub's release storage may send it on to; nothing else is accepted.
ALLOWED_HOSTS = {
    "storage.googleapis.com",
    "github.com",
    "release-assets.githubusercontent.com",
    "objects.githubusercontent.com",
}


@dataclass(frozen=True)
class ModelFile:
    key: str
    filename: str
    path: str  # Under BASE
    megabytes: float
    use: str  # What it is for, in Thai
    url: str = ""  # A full address, when it is not under BASE
    sha256: str = ""  # Pinned checksum, when known
    origin: str = "storage.googleapis.com/mediapipe-models/"
    licence: str = LICENCE


MODELS = {
    "hands": ModelFile(
        "hands",
        "hand_landmarker.task",
        "hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task",
        7.8,
        "จุดบนมือและนิ้ว",
    ),
    "gestures": ModelFile(
        "gestures",
        "gesture_recognizer.task",
        "gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task",
        8.4,
        "รู้จักท่าทางมือ",
    ),
    "pose": ModelFile(
        "pose",
        "pose_landmarker_lite.task",
        "pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task",
        5.8,
        "จุดบนร่างกาย",
    ),
    "face": ModelFile(
        "face",
        "face_landmarker.task",
        "face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        3.8,
        "จุดบนใบหน้า (ไม่ระบุตัวตน)",
    ),
    "objects": ModelFile(
        "objects",
        "yolox_tiny.onnx",
        "",
        19.3,
        "ตรวจจับวัตถุรอบตัว 80 ชนิด (YOLOX-Tiny)",
        YOLOX_URL,
        "427cc366d34e27ff7a03e2899b5e3671425c262ea2291f88bb942bc1cc70b0f7",
        "github.com/Megvii-BaseDetection/YOLOX (ไฟล์ release 0.1.1rc0)",
        "Apache-2.0 (ตามสัญญาอนุญาตของที่เก็บ YOLOX บน GitHub)",
    ),
}


def total_megabytes(keys=None) -> float:
    return round(sum(MODELS[k].megabytes for k in (keys or MODELS)), 1)


class ModelStore:
    def __init__(self, folder, opener: Callable | None = None):
        self.folder = Path(folder)
        self.opener = opener or urllib.request.urlopen  # A stand-in in automated tests

    def path(self, key: str) -> Path:
        return self.folder / MODELS[key].filename

    def has(self, key: str) -> bool:
        path = self.path(key)
        return path.is_file() and path.stat().st_size > 1_000_000

    def missing(self, keys=None) -> list[str]:
        return [k for k in (keys or MODELS) if not self.has(k)]

    def download(self, key: str, progress: Callable[[int, int], None] | None = None) -> Path:
        """Fetch one official file. Raises OSError on any failure (and leaves no partial file behind)."""
        model = MODELS[key]
        url = model.url or BASE + model.path
        if urlsplit(url).scheme != "https" or urlsplit(url).hostname not in ALLOWED_HOSTS:
            raise OSError("not an allowed source")
        self.folder.mkdir(parents=True, exist_ok=True)
        target = self.path(key)
        temporary = target.with_suffix(".part")
        request = urllib.request.Request(url, headers={"User-Agent": "fairy-ai-model-download"})
        digest = hashlib.sha256()
        try:
            with self.opener(request, timeout=60) as response, temporary.open("wb") as out:
                landed = getattr(response, "geturl", lambda: url)()  # Where redirects ended up
                if urlsplit(landed).hostname not in ALLOWED_HOSTS:
                    raise OSError("redirected to a source that is not allowed")
                expected = int(response.headers.get("Content-Length", 0) or 0)
                done = 0
                while chunk := response.read(CHUNK):
                    out.write(chunk)
                    digest.update(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, expected)
            if expected and done != expected:
                raise OSError(f"incomplete download ({done} of {expected} bytes)")
            if done < 1_000_000:
                raise OSError("the file is too small to be a model")
            if model.sha256 and digest.hexdigest() != model.sha256:
                raise OSError("the file does not match its checksum")
            temporary.replace(target)
        except (OSError, ValueError):
            temporary.unlink(missing_ok=True)
            raise
        return target


try:  # The downloader is a thread of the app; the store itself needs no Qt
    from PySide6.QtCore import QThread, Signal

    class Downloader(QThread):
        """Fetches the missing files one after another, only the ones asked for, and reports honestly."""

        progress = Signal(str, int, int)  # key, bytes done, bytes expected
        finished_all = Signal(list, dict)  # keys fetched, {key: error text}

        def __init__(self, store: ModelStore, keys, parent=None):
            super().__init__(parent)
            self.store, self.keys = store, [k for k in keys if k in MODELS]
            self.cancelled = False

        def cancel(self) -> None:
            self.cancelled = True

        def run(self) -> None:
            fetched, errors = [], {}
            for key in self.keys:
                if self.cancelled:
                    break
                if self.store.has(key):
                    continue
                try:
                    self.store.download(
                        key, lambda done, total, k=key: self.progress.emit(k, done, total)
                    )
                    fetched.append(key)
                except OSError as error:
                    errors[key] = str(error)[:120]
            self.finished_all.emit(fetched, errors)
except ImportError:  # pragma: no cover - Qt is always there in the app
    Downloader = None
