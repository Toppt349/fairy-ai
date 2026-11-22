"""The camera service: one place that opens and closes the camera, with permission, an indicator and an audit trail.

Everything else (the Vision page, the little camera beside the Dynamic Island, the chat and voice commands) asks
this service. The state is real: "live" is only reported after a frame has really arrived, and "closed" only after
the worker has handed the device back.
"""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QEventLoop, QObject, QTimer, Signal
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
    to_image,
)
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


class CameraService(QObject):
    state_changed = Signal(str, str)  # state, detail
    frame = Signal(object)  # A QImage of the newest preview
    stats_changed = Signal(dict)
    cameras_changed = Signal()
    audit_changed = Signal()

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
            return f"กล้องเปิดอยู่ · {self.size[0]}×{self.size[1]} · {stats.get('fps', 0):.0f} fps"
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
        self.begin(source, self.camera_index if index is None else index, reason)
        return True

    def begin(self, source: str, index: int, reason: str, announce: bool = True) -> None:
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
                f"กล้อง {index} · {width}×{height} · {self.fps} fps · {self.permission_note(reason)}",
            )
        self.set_state("opening")
        worker.start()

    @staticmethod
    def permission_note(reason: str) -> str:
        return {"once": "อนุญาตครั้งนี้", "always": "ตั้งค่าอนุญาตเสมอ"}.get(reason, reason)

    def restart(self, source: str) -> None:
        self.stop_worker()
        self.begin(source, self.camera_index, "once", announce=False)

    def stop_worker(self) -> None:
        worker, self.worker = self.worker, None
        if worker is not None:
            worker.stop()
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
        self.vision.shutdown()
        if self.active:
            self.close("ปิดโปรแกรม")
        else:
            self.stop_worker()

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
            self.stats_changed.emit(self.worker.stats())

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
