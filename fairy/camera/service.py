"""The camera service: one place that opens and closes the camera, with permission, an indicator and an audit trail.

Everything else (the Vision page, the little camera beside the Dynamic Island, the chat and voice commands) asks
this service. The state is real: "live" is only reported after a frame has really arrived, and "closed" only after
the worker has handed the device back.
"""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QEventLoop, QObject, QThread, QTimer, Signal
from PySide6.QtGui import QImage

from .analysis import VisionAnalysis
from .camera import (
    DEFAULT_FPS,
    DEFAULT_RESOLUTION,
    FRAME_RATES,
    RESOLUTIONS,
    CameraInfo,
    CameraWorker,
    list_cameras,
    opencv,
    probe_cameras,
    to_image,
    valid_url,
)
from .handservice import HandControl
from .models import ModelStore
from .privacy import AuditLog, Privacy

STATES = ("closed", "opening", "live", "reconnecting", "error")
ERRORS = {
    "no_opencv": "ยังไม่ได้ติดตั้ง OpenCV (ติดตั้งด้วย pip install -e .[vision])",
    "no_camera": "ไม่พบกล้องในเครื่อง",
    "open_failed": "เปิดกล้องไม่สำเร็จ (อาจมีโปรแกรมอื่นใช้กล้องอยู่ หรือถูกปิดสิทธิ์ใน Windows)",
    "camera_lost": "กล้องหลุดการเชื่อมต่อและต่อใหม่ไม่ได้",
    "denied": "ไม่ได้รับอนุญาตให้เปิดกล้อง",
}


SIGNAL_NOTES = {
    "blank": " · ภาพมืด/ว่าง: ตรวจว่าแอปต้นทางเปิดและส่งภาพอยู่ หรือลองเลือกกล้องตัวอื่น",
    "stalled": " · ภาพไม่ขยับหรือช้ามาก: แอปต้นทางอาจยังไม่ส่งภาพ",
    "static": " · ภาพเหมือนเดิมทุกเฟรม: แอปต้นทางอาจแสดงภาพรอ (ยังไม่ได้ต่อโทรศัพท์หรือยังไม่เริ่มส่งภาพ)",
}


class Scan(QThread):
    done = Signal(list)

    def __init__(self, probe, parent=None):
        super().__init__(parent)
        self.probe = probe

    def run(self) -> None:
        self.done.emit(self.probe())


class CameraService(QObject):
    state_changed = Signal(str, str)  # state, detail
    frame = Signal(object)  # A QImage of the newest preview
    stats_changed = Signal(dict)
    cameras_changed = Signal()
    audit_changed = Signal()
    scanning_changed = Signal()

    def __init__(
        self,
        store,
        folder,
        *,
        factory: Callable | None = None,
        lister: Callable | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.store = store
        self.folder = Path(folder)
        self.factory = factory  # A stand-in for the real camera in automated tests
        self.lister = lister
        self.probe = probe_cameras  # Replaced in tests
        self.scanner = None
        self.signal = ""  # "blank" or "stalled" while the open camera gives nothing useful
        self.dark_ticks = self.stall_ticks = self.static_ticks = 0
        self.last_sample = None
        self.ask_permission: Callable[[], str] | None = (
            None  # Set by the window: returns once, always or no
        )
        self.audit = AuditLog(self.folder / "audit.jsonl", self.keep())
        self.privacy = Privacy(store.preference, store.set_preference, self.audit)
        self.worker: CameraWorker | None = None
        self.state = "closed"
        self.detail = ""
        self.size = (0, 0)
        self.cameras: list[CameraInfo] = []
        self.last_frame: QImage | None = None
        self.models = ModelStore(self.folder / "models")
        self.vision = VisionAnalysis(
            self, store, self.models, parent=self
        )  # Hands, pose and face, when asked for
        self.hands = HandControl(self, store, parent=self)  # Off until the user switches it on
        self.ticker = QTimer(self, interval=1000)
        self.ticker.timeout.connect(self.publish_stats)

    # -- settings (remembered) ---------------------------------------------------------------------

    def keep(self) -> int:
        try:
            return int(self.store.preference("camera_audit_keep", "200"))
        except ValueError:
            return 200

    @property
    def resolution(self) -> str:
        value = self.store.preference("camera_resolution", DEFAULT_RESOLUTION)
        return value if value in RESOLUTIONS else DEFAULT_RESOLUTION

    @property
    def fps(self) -> int:
        try:
            value = int(self.store.preference("camera_fps", str(DEFAULT_FPS)))
        except ValueError:
            return DEFAULT_FPS
        return value if value in FRAME_RATES else DEFAULT_FPS

    @property
    def mirror(self) -> bool:
        return self.store.preference("camera_mirror", "1") == "1"

    @property
    def camera_url(self) -> str:
        return self.store.preference("camera_url", "")

    @property
    def uses_url(self) -> bool:
        return self.store.preference("camera_index", "0") == "url" and valid_url(self.camera_url)

    def target(self):
        """What to open: a camera number, or the address of a network camera."""
        return self.camera_url if self.uses_url else self.camera_index

    def set_url(self, text: str, source: str = "ผู้ใช้") -> bool:
        """Remember a network camera's address and select it. False when it is not an address."""
        if not valid_url(text):
            return False
        self.store.set_preference("camera_url", text.strip())
        self.log("switch", source, "ตั้งกล้องจากเครือข่าย (URL)")
        self.cameras_changed.emit()
        self.set_option("camera", "url", source)
        return True

    @property
    def camera_index(self) -> int:
        try:
            return max(0, int(self.store.preference("camera_index", "0")))
        except ValueError:
            return 0

    def set_option(self, name: str, value, source: str = "ผู้ใช้") -> None:
        """Change resolution, fps, mirror or the camera. A running camera is restarted with the new setting."""
        keys = {
            "resolution": "camera_resolution",
            "fps": "camera_fps",
            "mirror": "camera_mirror",
            "camera": "camera_index",
        }
        if name not in keys:
            return
        text = ("1" if value else "0") if name == "mirror" else str(value)
        if self.store.preference(keys[name]) == text:
            return
        self.store.set_preference(keys[name], text)
        if name == "mirror" and self.worker is not None:
            self.worker.mirror = self.mirror
        elif self.active:
            self.log("switch", source, f"{name} = {text}")
            self.restart(source)

    # -- state ---------------------------------------------------------------------------------------

    @property
    def active(self) -> bool:
        return self.state in ("opening", "live", "reconnecting")

    def set_state(self, state: str, detail: str = "") -> None:
        if state != self.state or detail != self.detail:
            self.state, self.detail = state, detail
            if state == "live" or state == "reconnecting":
                if not self.ticker.isActive():
                    self.ticker.start()
            elif self.ticker.isActive():
                self.ticker.stop()
            self.state_changed.emit(state, detail)

    def log(self, action: str, source: str, detail: str = "") -> None:
        self.audit.add(action, source, detail)
        self.audit_changed.emit()

    def status_text(self) -> str:
        if self.state == "live":
            stats = self.worker.stats() if self.worker is not None else {}
            text = f"กล้องเปิดอยู่ · {self.size[0]}×{self.size[1]} · {stats.get('fps', 0):.0f} fps"
            return text + SIGNAL_NOTES.get(self.signal, "")
        return {
            "opening": "กำลังเปิดกล้อง…",
            "reconnecting": "กล้องหลุด กำลังเชื่อมต่อใหม่…",
            "error": ERRORS.get(self.detail, "กล้องมีปัญหา"),
        }.get(self.state, "กล้องปิดอยู่")

    # -- the cameras ---------------------------------------------------------------------------------

    def available(self) -> tuple[bool, str]:
        """(True, "") when the camera can be used; otherwise the code of what is missing."""
        if self.factory is None and opencv() is None:
            return False, "no_opencv"
        return True, ""

    def refresh_cameras(self) -> list[CameraInfo]:
        self.cameras = self.lister() if self.lister is not None else list_cameras()
        self.cameras_changed.emit()
        return self.cameras

    def scan_cameras(self, source: str = "ผู้ใช้") -> bool:
        """Open every camera number for a moment to see which really work (asks permission like opening does).

        Runs in its own thread; `cameras_changed` fires when it is done. False when it could not start."""
        if self.active or self.scanner is not None:
            return False
        allowed, _reason = self.privacy.decide(source, self.ask_permission)
        self.audit_changed.emit()
        if not allowed:
            return False
        self.log("scan", source, "ไล่เปิดกล้องทีละหมายเลขเพื่อหาว่าตัวไหนใช้ได้ (ไม่เก็บภาพ)")
        self.scanner = Scan(self.probe, parent=self)
        self.scanner.done.connect(self.scan_finished)
        self.scanner.start()
        self.scanning_changed.emit()
        return True

    def scan_finished(self, found: list) -> None:
        names = [info.name for info in (self.lister() if self.lister else list_cameras())]
        self.cameras = [
            CameraInfo(
                index,
                (names[index] if index < len(names) else f"กล้องหมายเลข {index}")
                + f" · {width}×{height}",
            )
            for index, width, height in found
        ]
        scanner, self.scanner = self.scanner, None
        if scanner is not None:
            scanner.deleteLater()
        self.log("scan", "ระบบ", f"พบกล้องที่ใช้ได้ {len(found)} ตัว")
        self.cameras_changed.emit()
        self.scanning_changed.emit()

    # -- open and close ------------------------------------------------------------------------------

    def open(self, source: str = "ผู้ใช้", index: int | None = None) -> bool:
        """Start the camera after the permission question. True when it started (not yet when it is live)."""
        if self.active:
            return True
        ok, why = self.available()
        if not ok:
            self.log("error", source, ERRORS[why])
            self.set_state("error", why)
            return False
        if not self.cameras and self.factory is None:
            self.refresh_cameras()
            if not self.cameras:
                self.log("error", source, ERRORS["no_camera"])
                self.set_state("error", "no_camera")
                return False
        allowed, reason = self.privacy.decide(source, self.ask_permission)
        self.audit_changed.emit()
        if not allowed:
            self.set_state("closed", "denied")
            return False
        self.begin(source, self.target() if index is None else index, reason)
        return True

    def begin(self, source: str, index, reason: str, announce: bool = True) -> None:
        width, height = RESOLUTIONS[self.resolution]
        worker = CameraWorker(
            index, width, height, self.fps, mirror=self.mirror, factory=self.factory, parent=self
        )
        worker.opened.connect(self.on_opened)
        worker.frame.connect(self.on_frame)
        worker.reconnecting.connect(
            self.on_reconnecting
        )  # A method of this object, so Qt delivers it in this thread
        worker.lost.connect(self.on_lost)
        self.worker = worker
        self.last_frame = None
        if announce:  # A restart for a new setting is already in the trail as the switch
            self.log(
                "open",
                source,
                f"{'กล้องจากเครือข่าย' if isinstance(index, str) else f'กล้อง {index}'} · {width}×{height} · {self.fps} fps · {self.permission_note(reason)}",
            )
        self.set_state("opening")
        worker.start()

    @staticmethod
    def permission_note(reason: str) -> str:
        return {"once": "อนุญาตครั้งนี้", "always": "ตั้งค่าอนุญาตเสมอ"}.get(reason, reason)

    def restart(self, source: str) -> None:
        self.stop_worker()
        self.begin(source, self.target(), "once", announce=False)

    def stop_worker(self) -> None:
        worker, self.worker = self.worker, None
        if worker is not None:
            worker.stop()
            if worker.isRunning():
                # A camera that is slow to give back (a phone app's virtual camera) must not be destroyed while its
                # thread still runs: that is a fatal error of Qt and closes the whole program.
                worker.finished.connect(worker.deleteLater)
            else:
                worker.deleteLater()

    def close(self, source: str = "ผู้ใช้") -> None:
        was_active = self.active or self.state == "error"
        self.stop_worker()
        self.last_frame = None
        self.size = (0, 0)
        if was_active:
            self.log("close", source, "ปิดกล้องและคืนอุปกรณ์แล้ว")
        self.set_state("closed", "")

    def shutdown(self) -> None:
        """The app is closing: the camera is given back."""
        self.hands.shutdown()  # Any held mouse button is let go first
        self.vision.shutdown()
        if self.active:
            self.close("ปิดโปรแกรม")
        else:
            self.stop_worker()
        self.blockSignals(True)  # Late reports must not reach a window and database being closed

    def open_and_wait(self, source: str, timeout_ms: int = 5000) -> str:
        """Open the camera and wait until it is really live or has failed. Returns the final state."""
        if not self.open(source):
            return self.state
        if self.state in ("live", "error"):
            return self.state
        loop = QEventLoop()

        def check(state, _detail):
            if state in ("live", "error", "closed"):
                loop.quit()

        self.state_changed.connect(check)
        QTimer.singleShot(timeout_ms, loop.quit)
        loop.exec()
        self.state_changed.disconnect(check)
        return self.state

    # -- what the worker reports ---------------------------------------------------------------------

    def on_opened(self, width: int, height: int) -> None:
        self.size = (width, height)
        self.set_state("live")

    def on_frame(self, image: QImage) -> None:
        self.last_frame = image
        self.frame.emit(image)
        if self.worker is not None:
            self.worker.preview_taken()
        if self.state == "reconnecting":
            self.set_state("live")

    def on_reconnecting(self, attempt: int) -> None:
        self.set_state("reconnecting", str(attempt))

    def on_lost(self, code: str) -> None:
        self.log("error", "กล้อง", ERRORS.get(code, code))
        self.stop_worker()
        self.set_state("error", code)

    def publish_stats(self) -> None:
        if self.worker is not None:
            stats = self.worker.stats()
            self.check_signal(stats)
            self.stats_changed.emit(stats)

    def brightness(self) -> float | None:
        """The average brightness (0-255) of the newest picture, from a tiny copy of it."""
        image = self.last_frame
        if image is None or image.isNull():
            return None
        small = image.scaled(16, 12)
        total = sum(small.pixelColor(x, y).lightness() for x in range(16) for y in range(12))
        return total / 192

    def sample(self) -> bytes | None:
        """A tiny copy of the newest picture as bytes, to see whether it ever changes."""
        image = self.last_frame
        if image is None or image.isNull():
            return None
        small = image.scaled(32, 24).convertToFormat(QImage.Format.Format_Grayscale8)
        return bytes(small.constBits())

    def check_signal(self, stats: dict) -> None:
        """A camera that is open but gives a black or a frozen picture (a phone app that is not connected, a virtual
        camera that is not started) is said so, instead of looking like a working camera."""
        if self.state != "live":
            self.dark_ticks = self.stall_ticks = self.static_ticks = 0
            self.signal = ""
            return
        level = self.brightness()
        self.dark_ticks = self.dark_ticks + 1 if level is not None and level < 3 else 0
        self.stall_ticks = self.stall_ticks + 1 if stats.get("fps", 0) < 0.5 else 0
        # A real camera's picture is never identical twice (sensor noise); the waiting picture of an app that is not
        # connected to anything is.
        sample = self.sample()
        same = (
            sample is not None and sample == self.last_sample and level is not None and level >= 3
        )
        self.static_ticks = self.static_ticks + 1 if same else 0
        self.last_sample = sample
        if self.dark_ticks >= 3:
            signal = "blank"
        elif self.stall_ticks >= 3:
            signal = "stalled"
        elif self.static_ticks >= 4:
            signal = "static"
        else:
            signal = ""
        if signal != self.signal:
            self.signal = signal
            if signal:
                self.log(
                    "signal",
                    "กล้อง",
                    {
                        "blank": "ภาพมืดหรือว่าง",
                        "stalled": "ภาพไม่เคลื่อนไหวหรือช้ามาก",
                        "static": "ภาพเหมือนเดิมทุกเฟรม",
                    }[signal],
                )

    # -- a frame for others ---------------------------------------------------------------------------

    def latest_frame(self, max_age: float = 1.0):
        """The newest frame as a numpy array if the camera is live and the frame is fresh, else None."""
        if self.state != "live" or self.worker is None:
            return None
        found = self.worker.latest(max_age)
        return found[0] if found else None

    def snapshot(self, source: str = "ผู้ใช้") -> QImage | None:
        """The current picture as an image in memory (nothing is saved here), or None if there is no fresh frame."""
        frame = self.latest_frame(max_age=1.5)
        if frame is None:
            return None
        self.log("snapshot", source, "ถ่ายภาพหนึ่งภาพ (ยังไม่ได้บันทึกลงไฟล์)")
        return to_image(frame, self.mirror)
