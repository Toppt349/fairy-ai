"""Looking at the camera picture: hands, gestures, body pose and face landmarks, off the window's thread.

`Analyzer` is the logic with no Qt (it takes a picture and a time and returns what was seen, and can be given stand-in
trackers for tests). `AnalysisWorker` runs it on its own thread at a modest, adjustable rate, always on the newest picture
(a picture it has no time for is skipped, never queued), and `VisionAnalysis` is the switchboard the page and the
service talk to: which layers are on, which performance profile, loading the models only when a layer needs them.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from PySide6.QtCore import QObject, QThread, Signal

from .geometry import (
    FINGER_NAMES_TH,
    PINCH_OFF,
    PINCH_ON,
    Hysteresis,
    Smoother,
    direction,
    dist,
    fingers,
    palm_faces_camera,
    pinch_ratio,
    rotation_angles,
)
from .gestures import GestureFilter, PoseFilter, WaveDetector, arms_raised
from .models import MODELS, VLM_KEYS, ModelStore
from .objects import ObjectDetector, ObjectTracker, held_by_hands
from .trackers import FaceTracker, HandTracker, ModelMissing, PoseTracker

LAYERS = ("hands", "pose", "face", "objects")
LAYER_NAMES = {
    "hands": "มือและท่าทาง",
    "pose": "โครงร่างตัว",
    "face": "จุดบนใบหน้า",
    "objects": "วัตถุรอบตัว",
}
LAYER_MODELS = {
    "hands": ("gestures",),
    "pose": ("pose",),
    "face": ("face",),
    "objects": ("objects",),
}


@dataclass(frozen=True)
class Profile:
    key: str
    name: str
    hertz: float  # How many pictures a second are looked at
    hands: int


PROFILES = {
    "eco": Profile("eco", "ประหยัด", 4.0, 1),
    "balanced": Profile("balanced", "สมดุล", 8.0, 2),
    "premium": Profile("premium", "เต็มที่", 14.0, 2),
    # Used only while hand control is on (never chosen by the user): the mouse needs a steady, quick stream.
    "control": Profile("control", "ควบคุมด้วยมือ", 60.0, 1),
    "control2": Profile("control2", "ควบคุมด้วยสองมือ", 60.0, 2),
}
CHOOSABLE = ("eco", "balanced", "premium")
DEFAULT_PROFILE = "balanced"
FACING_LIMIT = 20.0  # Degrees of turn up to which a face counts as looking at the camera
WAVE_HOLD = 1.0  # Seconds a wave keeps being reported, so the stability check can see it
SAME_HAND = 0.2  # Hand control: a wrist this near to where one just was is the same hand, whatever side it is called
HAND_GAP = 0.35  # Hand control: seconds without a hand before its smoothing is forgotten


@dataclass
class HandInfo:
    key: str
    label: str
    score: float
    points: list
    fingers: dict
    count: int
    palm_faces_camera: bool
    gesture: str | None = None  # What the recogniser says this picture
    gesture_score: float = 0.0
    stable: str | None = None  # The gesture that has held for several pictures
    pinching: bool = False
    moving: str = "still"
    world_points: tuple = ()


@dataclass
class PoseInfo:
    points: list
    raised: int
    stable_raised: int


@dataclass
class FaceInfo:
    points: list
    facing_camera: bool | None
    angles: tuple | None


@dataclass
class Analysis:
    stamp: float
    width: int
    height: int
    layers: tuple
    hands: list = field(default_factory=list)
    pose: PoseInfo | None = None
    face: FaceInfo | None = None
    objects: list = field(
        default_factory=list
    )  # ObjectInfo of the things followed for a few pictures
    holding: list = field(
        default_factory=list
    )  # [(ObjectInfo, hand label)] lying over a hand's place
    latency: dict = field(default_factory=dict)  # Milliseconds per layer, measured
    events: list = field(default_factory=list)  # Gestures that just became deliberate
    problems: dict = field(default_factory=dict)  # layer -> code


@dataclass(frozen=True)
class Settings:
    layers: frozenset = frozenset()
    profile: str = DEFAULT_PROFILE
    gestures: bool = True
    confidence: float = 0.5


def default_factory(store: ModelStore) -> Callable:
    def make(layer: str, settings: Settings):
        hands = PROFILES.get(settings.profile, PROFILES[DEFAULT_PROFILE]).hands
        if layer == "hands":
            return HandTracker(
                store, gestures=settings.gestures, hands=hands, confidence=settings.confidence
            )
        if layer == "pose":
            return PoseTracker(store, confidence=settings.confidence)
        if layer == "objects":
            return ObjectDetector(store, confidence=max(0.4, settings.confidence))
        return FaceTracker(store, confidence=settings.confidence)

    return make


class Analyzer:
    def __init__(self, factory: Callable, clock: Callable = time.monotonic):
        self.factory, self.clock = factory, clock
        self.trackers: dict[str, object] = {}
        self.problems: dict[str, str] = {}
        self.last_ms = 0
        self.smoothers: dict[str, Smoother] = {}
        self.light = False
        self.pinch: dict[str, Hysteresis] = {}
        self.waves: dict[str, WaveDetector] = {}
        self.wave_until: dict[str, float] = {}
        self.previous: dict[str, tuple] = {}
        self.seen_at: dict[str, float] = {}
        self.gesture_filter = GestureFilter()
        self.pose_filter = PoseFilter()
        self.object_tracker = ObjectTracker()

    # -- layers ----------------------------------------------------------------------------------

    def ensure(self, layer: str, settings: Settings):
        tracker = self.trackers.get(layer)
        if tracker is not None or layer in self.problems:
            return tracker
        try:
            tracker = self.factory(layer, settings)
        except ModelMissing as missing:
            self.problems[layer] = f"model_missing:{missing.key}"
            return None
        except Exception as error:  # A model that will not load must not stop the other layers
            self.problems[layer] = f"load_failed:{type(error).__name__}"
            return None
        self.trackers[layer] = tracker
        return tracker

    def retire(self, wanted) -> None:
        """Give back the models of layers that are no longer wanted (and let a fixed layer be tried again)."""
        for layer in list(self.trackers):
            if layer not in wanted:
                self.close_layer(layer)
        for layer in list(self.problems):
            if layer not in wanted:
                del self.problems[layer]

    def close_layer(self, layer: str) -> None:
        tracker = self.trackers.pop(layer, None)
        if tracker is not None:
            try:
                tracker.close()
            except Exception:
                pass
        if layer == "hands":
            self.smoothers.clear()
            self.previous.clear()
            self.gesture_filter = GestureFilter()
        if layer == "objects":
            self.object_tracker.reset()

    def close(self) -> None:
        for layer in list(self.trackers):
            self.close_layer(layer)

    # -- one picture -----------------------------------------------------------------------------

    def process(self, rgb, settings: Settings) -> Analysis:
        """`rgb` is the mirror-view picture (what the user sees in the preview), as a numpy array."""
        now = self.clock()
        self.retire(settings.layers)
        height, width = rgb.shape[:2]
        result = Analysis(now, width, height, tuple(sorted(settings.layers)))
        self.last_ms = max(self.last_ms + 1, int(now * 1000))
        light = settings.profile.startswith("control")
        if light != self.light:
            self.light = light
            self.smoothers.clear()  # Hand control wants the landmarks quick, not smooth
        for layer in LAYERS:
            if layer not in settings.layers:
                continue
            tracker = self.ensure(layer, settings)
            if tracker is None:
                continue
            started = time.perf_counter()
            try:
                if layer == "hands":
                    self.read_hands(result, tracker.detect(rgb, self.last_ms), now)
                elif layer == "pose":
                    self.read_pose(result, tracker.detect(rgb, self.last_ms))
                elif layer == "objects":
                    self.read_objects(result, tracker.detect(rgb, self.last_ms), now)
                else:
                    self.read_face(result, tracker.detect(rgb, self.last_ms))
            except Exception as error:
                self.problems[layer] = f"error:{type(error).__name__}"
                self.close_layer(layer)
            result.latency[layer] = round((time.perf_counter() - started) * 1000, 1)
        if result.objects and result.hands:
            result.holding = held_by_hands(result.objects, result.hands)
        result.problems = dict(self.problems)
        return result

    def read_objects(self, result: Analysis, raw_objects, now: float) -> None:
        result.objects, events = self.object_tracker.update(raw_objects, now)
        result.events.extend(events)

    def name_hands(self, raw_hands) -> list[tuple]:
        """[(key, hand)]. While a hand drives the mouse it keeps the side it was first given: the model mixes up left
        and right when a hand closes, and every change would start the smoothing (and end a drag) anew."""
        named, last = [], dict(self.previous) if self.light else {}
        for raw in raw_hands:
            near = min(last, key=lambda key: dist(last[key], raw.points[0]), default=None)
            if near is not None and dist(last[near], raw.points[0]) < SAME_HAND:
                del last[near]
                named.append((near, replace(raw, label=near.rstrip("23456789"))))
                continue
            used = [key for key, _ in named] + list(last)
            number = 1
            while (key := raw.label if number == 1 else f"{raw.label}{number}") in used:
                number += 1
            named.append((key, raw))
        return named

    def read_hands(self, result: Analysis, raw_hands, now: float) -> None:
        seen: dict[str, tuple] = {}
        looks: dict[str, tuple] = {}
        for key, raw in self.name_hands(raw_hands):
            smoother = self.smoothers.setdefault(
                key, Smoother(min_cutoff=6.0, beta=12.0) if self.light else Smoother()
            )
            points = smoother(raw.points, now)
            shape = fingers(points)
            count = sum(shape.values())
            pinching = self.pinch.setdefault(key, Hysteresis(PINCH_ON, PINCH_OFF)).update(
                pinch_ratio(points)
            )
            wrist = points[0]
            moving = direction(self.previous[key], wrist) if key in self.previous else "still"
            self.previous[key], self.seen_at[key] = wrist, now
            open_palm = count >= 4
            waved = self.waves.setdefault(key, WaveDetector()).update(wrist[0], now, open_palm)
            if waved:
                self.wave_until[key] = now + WAVE_HOLD
            label, score = raw.gesture, raw.gesture_score
            if now < self.wave_until.get(key, 0.0):
                label, score = "Wave", 1.0
            elif pinching and count <= 3 and label in (None, "None", "Open_Palm", "Pointing_Up"):
                label, score = "Pinch", 1.0
            looks[key] = (label, score)
            seen[key] = (raw, points, shape, count, pinching, moving, label, score)
        for key in list(self.smoothers):
            gone = now - self.seen_at.get(key, 0.0)
            if key not in seen and not (self.light and gone < HAND_GAP):
                # The hand left: forget how it was moving
                del self.smoothers[key]
                self.previous.pop(key, None)
                self.pinch.pop(key, None)
                self.waves.pop(key, None)
                self.wave_until.pop(key, None)
        for event in self.gesture_filter.update(looks, now):
            result.events.append(f"gesture:{event.hand}:{event.gesture}")
        for key, (raw, points, shape, count, pinching, moving, label, score) in seen.items():
            result.hands.append(
                HandInfo(
                    key,
                    raw.label,
                    raw.score,
                    points,
                    shape,
                    count,
                    palm_faces_camera(points, raw.label),
                    label,
                    score,
                    self.gesture_filter.stable(key),
                    pinching,
                    moving,
                    raw.world_points,
                )
            )

    def read_pose(self, result: Analysis, raw) -> None:
        if raw is None:
            self.pose_filter.update(0)
            return
        state = arms_raised(raw.points)
        result.pose = PoseInfo(raw.points, state.raised, self.pose_filter.update(state.raised))

    def read_face(self, result: Analysis, raw) -> None:
        if raw is None:
            return
        angles = rotation_angles(raw.matrix) if raw.matrix else None
        facing = (
            None
            if angles is None
            else abs(angles[0]) <= FACING_LIMIT and abs(angles[1]) <= FACING_LIMIT
        )
        result.face = FaceInfo(raw.points, facing, angles)


def describe_fingers(info: HandInfo) -> str:
    out = [FINGER_NAMES_TH[name] for name, value in info.fingers.items() if value]
    return f"{info.count} นิ้ว" + (f" ({' '.join(out)})" if out else "")


class AnalysisWorker(QThread):
    analysis = Signal(object)

    def __init__(
        self,
        newest: Callable,
        make_analyzer: Callable,
        get_settings: Callable,
        parent=None,
        *,
        newest_control: Callable | None = None,
    ):
        super().__init__(parent)
        self.newest, self.make_analyzer, self.get_settings = newest, make_analyzer, get_settings
        self.newest_control = newest_control
        self.stopping = False
        self.counted = 0
        self.skipped = 0

    def stop(self, wait_ms: int = 4000) -> None:
        self.stopping = True
        if self.isRunning():
            self.wait(wait_ms)

    def run(self) -> None:
        analyzer = self.make_analyzer()
        last_stamp = None
        try:
            while not self.stopping:
                settings = self.get_settings()
                if not settings.layers:
                    analyzer.retire(settings.layers)
                    self.msleep(150)
                    continue
                profile = PROFILES.get(settings.profile, PROFILES[DEFAULT_PROFILE])
                started = time.monotonic()
                immediate = self.newest_control if settings.profile.startswith("control") else None
                found = immediate(last_stamp) if immediate else self.newest()
                if found is None or found[1] == last_stamp:
                    self.msleep(20)
                    continue
                frame, last_stamp = found
                if self.stopping:
                    return
                result = analyzer.process(self.prepare(frame), settings)
                if immediate:
                    result.stamp = last_stamp
                self.analysis.emit(result)
                self.counted += 1
                if not immediate:
                    spare = 1.0 / profile.hertz - (time.monotonic() - started)
                    if spare > 0:
                        self.msleep(int(spare * 1000))
                    else:
                        self.skipped += 1  # The next picture is the newest, none are queued
        finally:
            analyzer.close()

    @staticmethod
    def prepare(frame):
        """The camera's BGR picture as the mirror-view RGB picture the models and the preview share."""
        return frame[:, ::-1, ::-1].copy()


class VisionAnalysis(QObject):
    """Which layers are on and how hard to work; starts and stops the analysing thread with the camera."""

    result = Signal(object)
    changed = Signal()

    def __init__(self, service, store, models: ModelStore, parent=None):
        super().__init__(parent)
        self.service, self.store, self.models = service, store, models
        self.worker: AnalysisWorker | None = None
        self.last: Analysis | None = None
        self.override: str | None = (
            None  # A profile that something else needs for a while (hand control)
        )
        self.factory = default_factory(models)  # Replaced in tests
        self.current = (
            Settings()
        )  # The snapshot the thread reads (the database belongs to the window's thread)
        service.state_changed.connect(self.on_camera)

    # -- settings ---------------------------------------------------------------------------------

    def layers(self) -> frozenset:
        if self.override in PROFILES:
            return frozenset(
                {"hands"}
            )  # Hand control needs the hands alone: the other layers would only slow it
        return frozenset(
            layer for layer in LAYERS if self.store.preference(f"vision_{layer}", "0") == "1"
        )

    @property
    def profile(self) -> str:
        if self.override in PROFILES:
            return self.override
        value = self.store.preference("vision_profile", DEFAULT_PROFILE)
        return value if value in CHOOSABLE else DEFAULT_PROFILE

    @property
    def overlay(self) -> bool:
        return self.store.preference("vision_overlay", "1") == "1"

    def settings(self) -> Settings:
        if self.override in PROFILES:
            # Hand control needs only the landmarks (no gesture model, which costs time), and it should rather
            # find a hand it is not sure of than lose it: a lower confidence bar.
            return Settings(self.layers(), self.profile, False, 0.3)
        return Settings(
            self.layers(), self.profile, self.store.preference("vision_gestures", "1") == "1"
        )

    def set_layer(self, layer: str, on: bool, source: str = "ผู้ใช้") -> None:
        if layer not in LAYERS or self.store.preference(f"vision_{layer}", "0") == (
            "1" if on else "0"
        ):
            return
        self.store.set_preference(f"vision_{layer}", "1" if on else "0")
        self.service.log(
            "analysis", source, ("เปิด" if on else "ปิด") + f"การตรวจจับ: {LAYER_NAMES[layer]}"
        )
        if not on and not self.layers():
            self.last = None
        self.refresh()

    def set_profile(self, key: str) -> None:
        if key in CHOOSABLE and key != self.profile:
            self.store.set_preference("vision_profile", key)
            self.current = self.settings()
            self.worker_restart_if_hands()
            self.changed.emit()

    def set_overlay(self, on: bool) -> None:
        self.store.set_preference("vision_overlay", "1" if on else "0")
        self.changed.emit()

    def worker_restart_if_hands(self) -> None:
        """The number of hands follows the profile, so a running hand tracker is made again."""
        if self.worker is not None and "hands" in self.layers():
            self.stop(wait=False)  # Never block the window on the old thread: it ends by itself
            self.refresh()

    # -- the models -------------------------------------------------------------------------------

    def missing_for(self, layer: str) -> list[str]:
        return [key for key in LAYER_MODELS[layer] if not self.models.has(key)]

    def vlm_missing(self) -> list[str]:
        return [key for key in VLM_KEYS if not self.models.has(key)]

    def vlm_on(self) -> bool:
        """The local vision-language model is switched on and its files are there."""
        return self.store.preference("vision_vlm", "0") == "1" and not self.vlm_missing()

    def set_vlm(self, on: bool, source: str = "ผู้ใช้") -> None:
        if self.store.preference("vision_vlm", "0") == ("1" if on else "0"):
            return
        self.store.set_preference("vision_vlm", "1" if on else "0")
        self.service.log("analysis", source, ("เปิด" if on else "ปิด") + "โมเดลมองภาพในเครื่อง")
        self.changed.emit()

    def models_ready(self) -> dict[str, bool]:
        return {key: self.models.has(key) for key in MODELS}

    # -- running ----------------------------------------------------------------------------------

    def newest(self):
        """(frame, stamp) of the newest picture, or None. Never an old one."""
        worker = self.service.worker
        if worker is None or self.service.state != "live":
            return None
        found = worker.latest_stamped(0.6)
        return found

    def newest_control(self, last_stamp):
        worker = self.service.worker
        if worker is None or self.service.state != "live":
            return None
        return worker.latest_stamped(0.6, after=last_stamp, wait=0.08)

    def on_camera(self, state: str, _detail: str = "") -> None:
        self.refresh()

    def refresh(self) -> None:
        self.current = self.settings()
        camera = self.service.worker
        if camera is not None:
            camera.quick = self.override in PROFILES
        wanted = bool(self.layers()) and self.service.state == "live"
        if wanted and self.worker is None:
            self.worker = AnalysisWorker(
                self.newest,
                lambda: Analyzer(self.factory),
                lambda: self.current,
                parent=self,
                newest_control=self.newest_control,
            )
            self.worker.analysis.connect(self.on_result)
            self.worker.start()
        elif not wanted and self.worker is not None:
            self.stop()
            if self.service.state != "live":
                self.last = None
        self.changed.emit()

    def stop(self, wait: bool = True) -> None:
        """Ends the analysing thread. With `wait` False it is only asked to finish (the window does not freeze)."""
        worker, self.worker = self.worker, None
        if worker is not None:
            worker.stop(4000 if wait else 0)
            if worker.isRunning():
                # It is still finishing a picture: it must not be destroyed while it runs (that closes the program).
                worker.finished.connect(worker.deleteLater)
            else:
                worker.deleteLater()

    def on_result(self, analysis: Analysis) -> None:
        source = self.sender()
        if source is not None and source is not self.worker:
            return  # The replaced worker may still have a queued frame.
        self.last = analysis
        self.result.emit(analysis)

    def shutdown(self) -> None:
        self.stop()
