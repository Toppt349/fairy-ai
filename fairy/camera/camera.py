"""The camera itself: finding cameras, and a worker thread that reads frames with OpenCV.

Capture is kept apart from everything else. The worker keeps only the newest frame (an older one is replaced, never
queued, so there is no growing delay), hands the preview to the window at a modest rate, and watches for the camera
going away: it tries to reconnect a few times and then reports that the camera was lost. Nothing is written to disk.
"""

import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

RESOLUTIONS = {"320x240": (320, 240), "640x480": (640, 480), "1280x720": (1280, 720)}
FRAME_RATES = (10, 15, 30, 60)
DEFAULT_RESOLUTION = "640x480"
DEFAULT_FPS = 15
MAX_READ_FAILURES = 20  # Failed reads in a row before the camera is treated as gone
RECONNECT_WAITS = (0.5, 1.0, 2.0)  # Seconds before each reconnect attempt
PREVIEW_FPS = 20


@dataclass(frozen=True)
class CameraInfo:
    index: int
    name: str


def opencv():
    """The `cv2` module, or None when it is not installed (the vision features then say so)."""
    try:
        import cv2
    except ImportError:
        return None
    return cv2


def list_cameras(runner: Callable | None = None) -> list[CameraInfo]:
    """The names of the cameras Windows knows about. Reading this list does not open any camera."""
    if sys.platform != "win32" and runner is None:
        return []
    if runner is None:
        # DirectShow's own list: the names in the order OpenCV numbers the cameras, virtual cameras of other apps
        # included. Windows' device list is only the fallback (its order and names can differ).
        try:
            from .dshow import video_sources

            sources = video_sources()
        except Exception:  # noqa: BLE001 - never let the name list stop the camera page
            sources = []
        if sources:
            return [CameraInfo(index, name) for index, name in enumerate(sources)]
    command = [
        "powershell",
        "-NoProfile",
        "-NonInteractive",
        "-Command",
        # Real cameras (class Camera or Image) and the virtual ones other apps install (phone-as-webcam apps, OBS
        # Virtual Camera and the like register themselves as DirectShow video sources).
        "Get-PnpDevice -PresentOnly -Status OK -ErrorAction SilentlyContinue | "
        "Where-Object { $_.Class -in 'Camera','Image' } | ForEach-Object { $_.FriendlyName }; "
        "Get-ChildItem 'HKLM:\\SOFTWARE\\Classes\\CLSID\\{860BB310-5D01-11d0-BD3B-00A0C911CE86}\\Instance' "
        "-ErrorAction SilentlyContinue | ForEach-Object { (Get-ItemProperty $_.PSPath).FriendlyName }",
    ]
    try:
        if runner is not None:
            text = runner(command)
        else:
            done = subprocess.run(
                command, capture_output=True, text=True, timeout=8, encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )  # fmt: skip
            text = done.stdout
    except (OSError, subprocess.SubprocessError):
        return []
    names = []
    for line in text.splitlines():
        name = line.strip()
        if name and name not in names:
            names.append(name)
    return [CameraInfo(index, name) for index, name in enumerate(names)]


URL_SCHEMES = ("http://", "https://", "rtsp://", "rtmp://")


def valid_url(text: str) -> bool:
    """A network camera address (a phone app's "IP camera" page, for example)."""
    clean = (text or "").strip().lower()
    return clean.startswith(URL_SCHEMES) and len(clean) > 10 and " " not in clean


def probe_cameras(limit: int = 8, opener: Callable | None = None) -> list[tuple[int, int, int]]:
    """(index, width, height) of every camera number that really opens and gives a picture.

    Each is opened for a moment and given back at once; no picture is kept. Windows names do not say which number is
    which camera, so this is the only sure way to see what can be used."""
    cv2 = opencv()
    found = []
    for index in range(limit):
        capture = None
        try:
            if opener is not None:
                capture = opener(index)
            elif cv2 is not None:
                capture = cv2.VideoCapture(index, getattr(cv2, "CAP_DSHOW", 0))
            if capture is None or not capture.isOpened():
                continue
            ok, image = capture.read()
            if ok and image is not None:
                found.append((index, int(image.shape[1]), int(image.shape[0])))
        except Exception:  # noqa: BLE001 - a broken driver must not stop the scan
            continue
        finally:
            if capture is not None:
                capture.release()
    return found


def open_capture(index, width: int, height: int, fps: int, factory: Callable | None = None):
    """An opened capture object, or None. Tries DirectShow, then Media Foundation, then whatever OpenCV picks."""
    if factory is not None:
        capture = factory(index, width, height, fps)
        return capture if capture is not None and capture.isOpened() else None
    cv2 = opencv()
    if cv2 is None:
        return None
    if isinstance(index, str):  # A network camera
        capture = cv2.VideoCapture(index)
        return capture if capture.isOpened() else None
    for backend in (getattr(cv2, "CAP_DSHOW", 0), getattr(cv2, "CAP_MSMF", 0), 0):
        capture = cv2.VideoCapture(index, backend) if backend else cv2.VideoCapture(index)
        if not capture.isOpened():
            capture.release()
            continue
        # Every setting costs the driver 1-3 seconds, so only what is needed is set: the size when the camera does
        # not already give it, and a compressed format for big pictures (USB 2 cannot carry raw 720p quickly).
        if (
            int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
            int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        ) != (width, height):
            if width >= 1280:
                capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        if fps >= 30:
            capture.set(
                cv2.CAP_PROP_FPS, fps
            )  # Only asked for when wanted: it slows opening a little
        return capture
    return None


def to_image(frame, mirror: bool) -> QImage:
    """A BGR frame as a QImage for showing (a mirror view feels natural for a webcam)."""
    cv2 = opencv()
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB) if cv2 is not None else frame[:, :, ::-1]
    if mirror:
        rgb = rgb[:, ::-1]
    rgb = rgb.copy()  # Contiguous memory that outlives the numpy array
    height, width = rgb.shape[:2]
    return QImage(rgb.data, width, height, 3 * width, QImage.Format.Format_RGB888).copy()


class CameraWorker(QThread):
    opened = Signal(int, int)  # The size the camera really gives
    frame = Signal(object)  # A QImage for the preview
    reconnecting = Signal(int)  # Which attempt
    lost = Signal(str)  # open_failed or camera_lost

    def __init__(
        self,
        index,
        width,
        height,
        fps,
        *,
        mirror=True,
        factory=None,
        preview_fps=PREVIEW_FPS,
        parent=None,
    ):
        super().__init__(parent)
        self.index, self.width, self.height, self.fps = index, width, height, fps
        self.mirror, self.factory, self.preview_fps = mirror, factory, preview_fps
        self.stop_flag = threading.Event()
        self.lock = threading.Condition()
        self.newest = None  # (frame, time) of the latest frame: one slot, always replaced
        self.preview_free = (
            True  # The window takes one preview at a time; more are dropped, not queued
        )
        self.quick = (
            False  # Hand control: take every picture the camera has, not only `fps` of them
        )
        self.counted = 0
        self.dropped = 0
        self.began = 0.0
        self.recent: list[float] = []

    # -- what others may ask for ------------------------------------------------------------

    def latest(self, max_age: float = 1.0):
        """(frame copy, age in seconds) of the newest frame, or None when there is none or it is too old."""
        with self.lock:
            if self.newest is None:
                return None
            frame, stamp = self.newest
            age = time.monotonic() - stamp
            if age > max_age:
                return None
            return frame.copy(), age

    def latest_stamped(self, max_age: float = 1.0, *, after=None, wait: float = 0.0):
        """(frame copy, time stamp) of the newest picture, or None when there is none or it is too old."""
        with self.lock:
            if wait:
                self.lock.wait_for(
                    lambda: (
                        self.stop_flag.is_set()
                        or (self.newest is not None and self.newest[1] != after)
                    ),
                    timeout=wait,
                )
            if self.newest is None:
                return None
            frame, stamp = self.newest
            if stamp == after or self.stop_flag.is_set() or time.monotonic() - stamp > max_age:
                return None
            return frame.copy(), stamp

    def stats(self) -> dict:
        with self.lock:
            recent = [t for t in self.recent if time.monotonic() - t <= 2.0]
            newest = self.newest
        fps = (
            (len(recent) - 1) / (recent[-1] - recent[0])
            if len(recent) > 1 and recent[-1] > recent[0]
            else 0.0
        )
        shape = newest[0].shape[:2] if newest is not None else (0, 0)
        return {
            "fps": round(fps, 1), "width": shape[1], "height": shape[0], "frames": self.counted,
            "dropped": self.dropped, "age": round(time.monotonic() - newest[1], 2) if newest else None,
        }  # fmt: skip

    def preview_taken(self) -> None:
        self.preview_free = True

    def stop(self, wait_ms: int = 3000) -> None:
        self.stop_flag.set()
        with self.lock:
            self.lock.notify_all()
        if self.isRunning():
            self.wait(wait_ms)

    # -- the thread -------------------------------------------------------------------------

    def connect_camera(self):
        return open_capture(self.index, self.width, self.height, self.fps, self.factory)

    def run(self) -> None:
        capture = self.connect_camera()
        if capture is None:
            self.lost.emit("open_failed")
            return
        self.began = time.monotonic()
        announced = False
        failures = 0
        last_preview = 0.0
        try:
            while not self.stop_flag.is_set():
                interval = 1.0 / max(1, FRAME_RATES[-1] if self.quick else self.fps)
                started = time.monotonic()
                ok, image = capture.read()
                if not ok or image is None:
                    failures += 1
                    if failures >= MAX_READ_FAILURES:
                        capture.release()
                        capture = self.reconnect()
                        if capture is None:
                            self.lost.emit("camera_lost")
                            return
                        failures = 0
                    else:
                        self.stop_flag.wait(0.03)
                    continue
                failures = 0
                now = time.monotonic()
                with self.lock:
                    self.newest = (image, now)
                    self.lock.notify_all()
                    self.recent.append(now)
                    if len(self.recent) > 60:
                        del self.recent[:-60]
                self.counted += 1
                if not announced:
                    announced = True
                    self.opened.emit(image.shape[1], image.shape[0])
                if now - last_preview >= 1.0 / self.preview_fps:
                    if self.preview_free:
                        self.preview_free = False
                        last_preview = now
                        self.frame.emit(to_image(image, self.mirror))
                    else:
                        self.dropped += 1  # The window has not drawn the last one yet
                pause = interval - (time.monotonic() - started)
                if pause > 0:
                    self.stop_flag.wait(pause)
        finally:
            if capture is not None:
                capture.release()  # The camera is always given back, however the loop ended

    def reconnect(self):
        for attempt, wait in enumerate(RECONNECT_WAITS, start=1):
            if self.stop_flag.is_set():
                return None
            self.reconnecting.emit(attempt)
            if self.stop_flag.wait(wait):
                return None
            capture = self.connect_camera()
            if capture is not None:
                return capture
        return None
