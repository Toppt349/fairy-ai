"""Hand control as a service of the camera: switched on by the user, it follows the hands that Fairy Vision already sees
and turns them into mouse actions through the input coordinator. It starts paused, never starts by itself, and lets go
of everything whenever the camera, the hand, Freefall or the user's stop key says so."""

import json
import math
import time
from dataclasses import replace
from datetime import datetime

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication

from ..hotkey import StopHotkey
from .hand_diagnostics import HandDiagnostics
from .handcontrol import (
    CLICK_GUIDE_TH,
    DEFAULT_MAPPING,
    DWELL_DOUBLE_TH,
    LOST_AFTER,
    MAPPING_CHOICES,
    SIDE_SWIPE_TH,
    Action,
    ControlSettings,
    HandController,
)
from .magnet import Magnet, MagnetScan
from .mouse import DesktopArea, DryRunMouse, InputCoordinator, WindowsMouse

SNAPPED = (
    "move",
    "down",
    "up",
    "click",
    "double_click",
    "right",
)  # Actions the magnet may nudge onto a control

HAND_ID = 0x46414954
HAND_KEYS = ("Ctrl+Alt+H", "Ctrl+Alt+Q", "Ctrl+Alt+F10")
SENSITIVITY_STEP = 0.25
CALIBRATE_SECONDS = 6.0
STALE = 0.4  # A picture older than this (seconds) is dropped, never acted on


GLIDE_MS = 12
COAST = 0.12  # Seconds a missing hand is assumed to be where it was seen last
TRIAL_STEPS = (
    ("resume", "แบมือค้างไว้เพื่อเริ่ม"),
    ("move", "ชี้นิ้วชี้แล้วลากเคอร์เซอร์ไปรอบ ๆ"),
    ("click", "จีบโป้งกับนิ้วชี้สั้น ๆ เพื่อคลิก"),
    ("double", "จีบสั้น ๆ สองครั้งติดกันเพื่อดับเบิลคลิก"),
    ("drag", "จีบค้างไว้เพื่อจับ"),
    ("drop", "ปล่อยนิ้วเพื่อวาง"),
    ("right", "แตะปลายนิ้วโป้งกับนิ้วกลางเพื่อคลิกขวา"),
    ("scroll", "ชูสองนิ้วแล้วขยับมือขึ้นลงเพื่อเลื่อน"),
    ("pause", "กำมือค้างไว้เพื่อหยุด"),
)
TRIAL_STEP_SECONDS = 20.0


class Trial:
    """A guided check of every gesture. Each step is passed by the controller's real actions, or skipped after a while;
    the trial always uses simulated mouse output."""

    def __init__(self, now: float, steps=TRIAL_STEPS):
        self.steps = list(steps)
        self.index = 0
        self.step_started = now
        self.results: list[dict] = []
        self.stray = 0  # Clicks and presses that the current step did not ask for
        self.travel = 0.0
        self.last_move = None

    @property
    def finished(self) -> bool:
        return self.index >= len(self.steps)

    @property
    def current(self) -> tuple:
        return self.steps[self.index] if not self.finished else ("", "")

    def prompt(self) -> str:
        if self.finished:
            return ""
        return f"ลองท่า {self.index + 1}/{len(self.steps)}: {self.current[1]}"

    def advance(self, now: float, ok: bool) -> None:
        self.results.append(
            {"step": self.current[0], "ok": ok, "seconds": round(now - self.step_started, 2)}
        )
        self.index += 1
        self.step_started = now
        self.travel, self.last_move = 0.0, None

    def observe(self, action, now: float) -> None:
        if self.finished:
            return
        key = self.current[0]
        kind = action.kind
        hit = {
            "resume": kind == "resume",
            "click": kind == "click" and action.count == 1,
            "double": kind == "double_click" or (kind == "click" and action.count == 2),
            "drag": kind == "down",
            "drop": kind == "up",
            "right": kind == "right",
            "scroll": kind == "scroll",
            "pause": kind == "pause",
        }.get(key, False)
        if key == "move" and kind == "move":
            if self.last_move is not None:
                self.travel += math.dist(self.last_move, (action.x, action.y))
            self.last_move = (action.x, action.y)
            hit = self.travel >= 0.25
        if hit:
            self.advance(now, True)
        elif kind in ("click", "double_click", "right", "down") and key not in ("drop", "drag"):
            self.stray += 1  # Something clicked that the step did not ask for

    def tick(self, now: float) -> None:
        if not self.finished and now - self.step_started > TRIAL_STEP_SECONDS:
            self.advance(now, False)  # Skipped: it did not happen in time


class HandControl(QObject):
    changed = Signal()  # State, gesture or settings changed: refresh what shows them
    gesture = Signal(str, str)  # (state, Thai label) when what the hand is doing changes
    note = Signal(str)  # Something the user should be told
    prompt_changed = Signal(str)  # The guided check's instruction (empty when none)
    inspection_changed = Signal()

    def __init__(self, camera, store, parent=None, mouse_factory=None):
        super().__init__(parent)
        self.camera, self.store = camera, store
        self.enabled = False
        self.mouse_factory = mouse_factory or self.make_mouse
        self.coordinator = InputCoordinator(DryRunMouse(), self.coordinator_event)
        self.desktop = DesktopArea.current()
        self.controller = HandController(self.settings())
        self.hotkey = StopHotkey(self.emergency_stop, HAND_ID)
        self.calibrating_until = 0.0
        self.calibration: list = []
        self.last_state = ""
        self.view = None  # The newest hand's landmarks, for the heads-up display
        self.glide = True  # The real cursor follows smoothly between pictures
        self.target = self.shown = None
        self.glide_clock = time.monotonic()
        self.glide_timer = QTimer(self, interval=GLIDE_MS)
        self.glide_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.glide_timer.timeout.connect(self.glide_step)
        self.stats = {}
        self.magnet = Magnet()
        self.magnet_scan = MagnetScan(self.magnet, self)
        self.inspection: HandDiagnostics | None = None
        self.trial: Trial | None = None
        self.trial_summary = None
        self.prompt = ""
        self.started_at = 0.0
        self.pictures = 0
        self.last_hands, self.last_hands_at = None, 0.0
        self.steps = 0
        self.step_time = 0.0  # Seconds spent in controller + output, summed, for the measurements
        self.worst_step = 0.0
        camera.vision.result.connect(self.on_result)
        camera.state_changed.connect(self.on_camera)
        app = QGuiApplication.instance()
        if isinstance(app, QGuiApplication):
            for screen in app.screens():
                screen.geometryChanged.connect(self.refresh_desktop)
            app.screenAdded.connect(self.watch_screen)
            app.screenRemoved.connect(self.refresh_desktop)

    # -- settings ---------------------------------------------------------------------------------

    def settings(self) -> ControlSettings:
        base = ControlSettings()
        try:
            sensitivity = float(self.store.preference("hand_sensitivity", "1.0"))
        except ValueError:
            sensitivity = 1.0
        zone = base.zone
        try:
            saved = json.loads(self.store.preference("hand_zone", "") or "null")
            if saved and len(saved) == 4 and saved[0] < saved[2] and saved[1] < saved[3]:
                zone = tuple(float(v) for v in saved)
        except (ValueError, TypeError):
            pass
        mapping = dict(DEFAULT_MAPPING)
        try:
            for key, value in (
                json.loads(self.store.preference("hand_mapping", "") or "{}")
            ).items():
                if key in MAPPING_CHOICES and value in MAPPING_CHOICES[key]:
                    mapping[key] = value
        except (ValueError, TypeError, AttributeError):
            pass
        try:
            ease = float(self.store.preference("hand_pinch_ease", "1.0"))
        except ValueError:
            ease = 1.0
        try:
            smooth = float(self.store.preference("hand_smooth", "0.5"))
        except ValueError:
            smooth = 0.5
        return ControlSettings(
            max(0.3, min(3.0, sensitivity)),
            zone,
            mapping,
            smooth=max(0.0, min(1.0, smooth)),
            pinch_ease=max(0.7, min(1.4, ease)),
        )

    def set_smooth(self, value: float) -> None:
        self.store.set_preference("hand_smooth", str(round(max(0.0, min(1.0, value)), 2)))
        self.reload()

    def set_pinch_ease(self, value: float) -> None:
        self.store.set_preference("hand_pinch_ease", str(value))
        self.reload()

    def reload(self) -> None:
        was = self.controller.settings
        current = self.controller.settings = self.settings()
        if was.action_for("two_fingers") != current.action_for("two_fingers"):
            self.controller.reset_swipe()
        if was.action_for("pinch_middle") != current.action_for("pinch_middle"):
            self.controller.pinch_middle.state = False
            self.controller.middle_down = False
        tracking_changed = (was.pinch_ease, was.smooth) != (current.pinch_ease, current.smooth)
        click_changed = was.action_for("left_click") != current.action_for("left_click")
        aim_changed = was.action_for("aim_point") != current.action_for("aim_point")
        drag_changed = was.action_for("drag") != current.action_for("drag")
        profile_changed = self.enabled and self.camera.vision.override != self.control_profile()
        if self.enabled and (click_changed or aim_changed or profile_changed):
            self.pause()
            if aim_changed and self.calibrating_until:
                self.calibration.clear()
                self.calibrating_until = 0.0
            if profile_changed:
                self.refresh_control_profile()
            if click_changed:
                self.note.emit("เปลี่ยนท่าคลิกซ้ายแล้ว แบมือค้างไว้หรือกดเริ่มต่อ")
            elif aim_changed:
                self.note.emit("เปลี่ยนจุดเลื่อนเมาส์แล้ว แบมือค้างไว้หรือกดเริ่มต่อ")
            return
        if self.controller.held and (tracking_changed or drag_changed):
            # Pause releases the button before rebuilding the pinch tracker.
            self.pause()
            self.note.emit("ปล่อยปุ่มเมาส์แล้ว แบมือค้างไว้หรือกดเริ่มต่อ")
            return
        if tracking_changed or click_changed or aim_changed or drag_changed:
            self.controller.reset_tracking()
        self.changed.emit()

    @property
    def dry_run(self) -> bool:
        return (
            self.store.preference("hand_dry_run", "0") == "1"
        )  # Real by default: switching it on is the opt-in

    @property
    def magnet_on(self) -> bool:
        return self.store.preference("hand_magnet", "0") == "1"  # Off until the user asks for it

    def set_magnet(self, on: bool) -> None:
        self.store.set_preference("hand_magnet", "1" if on else "0")
        if self.enabled and self.inspection is None:
            self.magnet_scan.start() if on else self.magnet_scan.stop()
        self.changed.emit()

    def hud_on(self) -> bool:
        return self.store.preference("hand_hud", "1") == "1"

    def set_hud(self, on: bool) -> None:
        self.store.set_preference("hand_hud", "1" if on else "0")
        self.changed.emit()

    def set_dry_run(self, on: bool) -> None:
        if self.inspection is not None:
            return
        self.store.set_preference("hand_dry_run", "1" if on else "0")
        if self.enabled:
            self.pause("เปลี่ยนโหมด")
            self.coordinator.mouse.release_all()
            self.coordinator.mouse = self.mouse_factory(on)
        self.changed.emit()

    def make_mouse(self, dry: bool):
        return DryRunMouse() if dry else WindowsMouse(self.desktop)

    def island_can_resume(self) -> bool:
        return (
            self.enabled
            and self.controller.paused
            and self.controller.settings.action_for("palm") == "none"
            and not self.calibrating_until
        )

    def watch_screen(self, screen) -> None:
        screen.geometryChanged.connect(self.refresh_desktop)
        self.refresh_desktop()

    def refresh_desktop(self, *_args) -> None:
        desktop = DesktopArea.current()
        if self.desktop.displays == desktop.displays:
            return
        self.desktop = desktop
        mouse = self.coordinator.mouse
        if isinstance(mouse, WindowsMouse):
            mouse.desktop = desktop
        if self.enabled:
            if self.controller.held and self.coordinator.owner == "hand":
                # Drop at the current position: old coordinates no longer describe the same screen.
                mouse.release_all()
                self.controller.release()
            self.pause("การจัดวางจอเปลี่ยน")
            self.note.emit("การจัดวางจอเปลี่ยนแล้ว แบมือค้างไว้หรือกดเริ่มต่อ")

    def set_mapping(self, key: str, value: str) -> None:
        if key not in MAPPING_CHOICES or value not in MAPPING_CHOICES[key]:
            return
        try:
            mapping = json.loads(self.store.preference("hand_mapping", "") or "{}")
        except ValueError:
            mapping = {}
        mapping[key] = value
        self.store.set_preference("hand_mapping", json.dumps(mapping))
        self.reload()

    def set_sensitivity(self, value: float) -> None:
        self.store.set_preference("hand_sensitivity", str(round(max(0.3, min(3.0, value)), 2)))
        self.reload()

    def adjust_sensitivity(self, delta: float) -> float:
        value = round(max(0.3, min(3.0, self.controller.settings.sensitivity + delta)), 2)
        self.store.set_preference("hand_sensitivity", str(value))
        self.reload()
        return value

    # -- switching on and off ---------------------------------------------------------------------

    def control_profile(self) -> str:
        settings = self.controller.settings
        mode = settings.action_for("left_click")
        two_hands = mode == "offhand" or (
            mode == "pinch" and settings.action_for("two_hands") == "zoom"
        )
        return "control2" if two_hands else "control"

    def refresh_control_profile(self) -> None:
        vision = self.camera.vision
        vision.override = self.control_profile()
        self.last_hands = []
        vision.worker_restart_if_hands()
        vision.refresh()

    def enable(self, source: str = "ผู้ใช้") -> bool:
        """Arms hand control. It is paused until the user opens a palm (or presses resume)."""
        if self.enabled:
            return True
        if self.camera.state != "live":
            self.note.emit("เปิดกล้องก่อน แล้วค่อยเปิดโหมดควบคุมด้วยมือ")
            return False
        vision = self.camera.vision
        if vision.missing_for("hands"):
            self.note.emit("ยังไม่มีโมเดลตรวจจับมือ ดาวน์โหลดในหน้ากล้องก่อน")
            return False
        if not self.coordinator.claim_hand():
            self.note.emit("Fairy กำลังควบคุมหน้าจออยู่ รอให้เสร็จหรือสั่งหยุดก่อน")
            return False
        self.refresh_desktop()
        self.coordinator.mouse = (
            DryRunMouse(record=False)
            if self.inspection is not None
            else self.mouse_factory(self.dry_run)
        )
        self.controller = HandController(self.settings())  # Starts paused
        self.enabled = True
        if self.inspection is None:
            vision.set_layer("hands", True, source)
        self.refresh_control_profile()
        self.hotkey.register(self.store.preference("hand_stop_key", HAND_KEYS[0]))
        self.stats, self.pictures, self.started_at = {}, 0, time.monotonic()
        self.target = self.shown = None
        self.glide_clock = time.monotonic()
        self.glide_timer.start()
        if self.magnet_on and self.inspection is None:
            self.magnet_scan.start()
        self.camera.log(
            "analysis",
            source,
            "เปิดโหมดควบคุมด้วยมือ ("
            + (
                "ซ้อมโดยไม่ขยับเมาส์จริง"
                if self.inspection is not None or self.dry_run
                else "ควบคุมเมาส์จริง"
            )
            + ") เริ่มแบบหยุดชั่วคราว",
        )
        self.last_state = ""
        if self.camera.fps < 30:
            self.note.emit(
                f"กล้องตั้งไว้ {self.camera.fps} เฟรม/วินาที เคอร์เซอร์จะนุ่มขึ้นถ้าเลือก 30 ในหน้ากล้อง"
            )
        self.changed.emit()
        return True

    def disable(self, source: str = "ผู้ใช้", reason: str = "") -> None:
        if not self.enabled:
            return
        self.apply(self.controller.stop())
        self.coordinator.release_hand()
        self.enabled = False
        self.stop_trial(finished=False)
        self.clear_inspection()
        self.glide_timer.stop()
        self.magnet_scan.stop()
        self.target = self.shown = None
        self.view = None
        self.hotkey.unregister()
        vision = self.camera.vision
        vision.override = None
        vision.worker_restart_if_hands()  # The tracker is made again for the new settings
        vision.refresh()
        self.camera.log("analysis", source, "ปิดโหมดควบคุมด้วยมือ" + (f" ({reason})" if reason else ""))
        self.last_state = ""
        self.changed.emit()

    def emergency_stop(self) -> None:
        """The stop key or button: everything released, hand control off, the real mouse back to normal at once."""
        if self.enabled:
            self.apply(self.controller.stop())
        self.coordinator.emergency_stop()
        self.coordinator.mouse.release_all()
        was = self.enabled
        self.enabled = False
        self.stop_trial(finished=False)
        self.clear_inspection()
        self.glide_timer.stop()
        self.magnet_scan.stop()
        self.target = self.shown = None
        self.view = None
        self.hotkey.unregister()
        vision = self.camera.vision
        vision.override = None
        vision.worker_restart_if_hands()  # The tracker is made again for the new settings
        vision.refresh()
        if was:
            self.camera.log("analysis", "ปุ่มหยุดฉุกเฉิน", "หยุดโหมดควบคุมด้วยมือทันที")
        self.note.emit("หยุดควบคุมด้วยมือแล้ว เมาส์กลับมาใช้ปกติ")
        self.changed.emit()

    def pause(self, source: str = "ผู้ใช้") -> None:
        if self.enabled:
            self.apply(self.controller.pause())
            self.changed.emit()

    def resume(self) -> None:
        if not self.enabled:
            return
        if not self.coordinator.claim_hand():
            self.note.emit("Fairy กำลังควบคุมหน้าจออยู่")
            return
        self.apply(self.controller.resume())
        self.changed.emit()

    def toggle_pause(self) -> None:
        if self.controller.paused:
            self.resume()
        else:
            self.pause()

    # -- Freefall ------------------------------------------------------------------------------

    def mcp_begin(self) -> None:
        """Fairy's own screen control starts: hand control lets go and pauses until the user asks for it back."""
        if not self.enabled:
            return
        self.apply(self.controller.pause())
        self.coordinator.mcp_begin()
        self.changed.emit()

    def mcp_end(self) -> None:
        self.coordinator.mcp_end()
        if self.enabled:
            self.changed.emit()

    def coordinator_event(self, event: str) -> None:
        if event == "handed_to_mcp":
            self.note.emit("พักการควบคุมด้วยมือ ขณะ Fairy ควบคุมหน้าจอ")
        elif event == "mcp_done":
            self.note.emit("Fairy ควบคุมหน้าจอเสร็จแล้ว แบมือค้างไว้เพื่อกลับมาควบคุมด้วยมือ")

    # -- calibration ------------------------------------------------------------------------------

    def calibrate(self) -> None:
        """For a few seconds the fingertip's reach is noted; the active zone then fits it. Nothing is clicked."""
        if not self.enabled:
            return
        self.pause()
        self.calibration = []
        self.calibrating_until = time.monotonic() + CALIBRATE_SECONDS
        self.changed.emit()

    def finish_calibration(self) -> None:
        self.calibrating_until = 0.0
        xs = [p[0] for p in self.calibration]
        ys = [p[1] for p in self.calibration]
        self.calibration = []
        if len(xs) < 20 or max(xs) - min(xs) < 0.15 or max(ys) - min(ys) < 0.1:
            self.note.emit("วัดระยะมือไม่พอ ลองขยับมือให้ไกลถึงมุมทั้งสี่ของจอแล้วลองใหม่")
        else:
            pad = 0.02
            zone = [
                max(0.0, min(xs) - pad),
                max(0.0, min(ys) - pad),
                min(1.0, max(xs) + pad),
                min(1.0, max(ys) + pad),
            ]
            self.store.set_preference("hand_zone", json.dumps(zone))
            self.reload()
            self.note.emit("ตั้งพื้นที่ควบคุมใหม่แล้ว")
        self.changed.emit()

    def reset_zone(self) -> None:
        self.store.set_preference("hand_zone", "")
        self.reload()

    # -- the picture stream -----------------------------------------------------------------------

    def on_camera(self, state: str, _detail: str = "") -> None:
        if self.enabled and state != "live":
            self.disable("กล้อง", "กล้องหยุดหรือหลุด")  # Releases a held button before anything else

    def on_result(self, analysis) -> None:
        if not self.enabled:
            return
        now = time.monotonic()
        if 0 < now - getattr(analysis, "stamp", now) < 5 and now - analysis.stamp > STALE:
            return  # A late picture is dropped, never acted on
        if self.calibrating_until:
            hands = analysis.hands
            if hands:
                self.calibration.append(self.controller.aim_point(hands[0].points))
            if now >= self.calibrating_until:
                self.finish_calibration()
            return
        began = time.perf_counter()
        hands = analysis.hands
        tracked = hands
        if hands:
            self.last_hands, self.last_hands_at = hands, now
        elif self.last_hands and now - self.last_hands_at < COAST:
            hands = self.last_hands  # One or two missed pictures: keep following where the hand was
            settings = self.controller.settings
            if (
                settings.action_for("left_click") == "pinch"
                and settings.action_for("two_fingers") != "side_swipe"
                and settings.action_for("drag") != "fist"
                and self.controller.pinch_since is None
            ):
                tracked = hands
        self.view = list(hands[0].points) if hands else None
        # Speeds are reckoned from when the picture was taken: how long it took to look at varies from one to the next.
        actions = self.controller.update(tracked, min(now, getattr(analysis, "stamp", now)))
        if self.inspection is not None:
            selected = self.controller.active_hand
            self.inspection.observe(
                selected if any(hand is selected for hand in analysis.hands) else None,
                len(analysis.hands),
                now,
                problem="hands" in getattr(analysis, "problems", {}),
            )
        self.apply(actions)
        spent = time.perf_counter() - began
        self.pictures += 1
        self.steps += 1
        self.step_time += spent
        self.worst_step = max(self.worst_step, spent)
        self.announce()

    def apply(self, actions) -> None:
        for action in actions:
            if action.kind == "resume" and not self.coordinator.claim_hand():
                self.note.emit("Fairy กำลังควบคุมหน้าจออยู่")
                self.controller.pause()
                continue
            if action.kind == "lost":
                self.note.emit("ไม่เห็นมือ ปล่อยปุ่มเมาส์แล้ว")
            if action.kind in SNAPPED and self.magnet.spots and self.magnet_on:
                action = replace(
                    action,
                    **dict(
                        zip(
                            "xy",
                            self.magnet.snap_unit(self.desktop, action.x, action.y),
                            strict=True,
                        )
                    ),
                )
            self.count(action)
            if action.kind == "move" and self.glide:
                if self.shown is None:
                    self.shown = (action.x, action.y)
                    self.coordinator.apply(action)
                self.target = (action.x, action.y)
                continue
            # Any other action ends the glide where it is.
            positioned = action.kind in (
                "down",
                "up",
                "click",
                "double_click",
                "right",
                "scroll",
                "zoom",
            )
            self.shown, self.target = ((action.x, action.y) if positioned else None), None
            self.coordinator.apply(action)

    def count(self, action) -> None:
        kind = action.kind
        name = (
            "double" if kind == "double_click" or (kind == "click" and action.count == 2) else kind
        )
        self.stats[name] = self.stats.get(name, 0) + 1
        if self.inspection is not None and name in {
            "click",
            "double",
            "right",
            "down",
            "up",
            "scroll",
            "zoom",
        }:
            self.inspection.last_action = name
        if self.trial is not None:
            self.trial.observe(action, time.monotonic())
            self.trial_progress()

    def glide_step(self) -> None:
        """Moves the real cursor part of the way to the hand's newest position: smooth even at 10-15 pictures a second."""
        now = time.monotonic()
        seconds = min(0.1, now - self.glide_clock)
        self.glide_clock = now
        if self.trial is not None:
            self.trial.tick(now)
            self.trial_progress()
        if self.enabled and self.controller.held and now - self.last_hands_at >= LOST_AFTER:
            self.apply(self.controller.no_hand(now))
            self.announce()
        if self.inspection is not None:
            if self.inspection.refresh(now, self.controller, self.camera.mirror):
                self.inspection_changed.emit()
            return  # Diagnostics do not glide a desktop cursor.
        if not self.enabled or self.target is None or self.shown is None:
            return
        distance = math.dist(self.shown, self.target)
        catch_up = 1.0 + min(distance * 18.0, 2.5)
        share = 1.0 - math.exp(-seconds * catch_up / self.controller.settings.glide())
        x = self.shown[0] + (self.target[0] - self.shown[0]) * share
        y = self.shown[1] + (self.target[1] - self.shown[1]) * share
        if math.dist((x, y), self.target) < 0.0008:
            x, y = self.target
            self.target = None
        self.shown = (x, y)
        self.coordinator.apply(Action("move", x, y))

    # -- diagnostics and the guided check ---------------------------------------------------------

    def start_inspection(self) -> bool:
        if self.inspection is not None:
            return True
        if self.coordinator.owner == "mcp":
            self.note.emit("Fairy กำลังควบคุมหน้าจออยู่ รอให้เสร็จหรือสั่งหยุดก่อน")
            return False
        self.inspection = HandDiagnostics()
        if self.enabled:
            self.pause()
            self.coordinator.release_hand()
            self.coordinator.mouse = DryRunMouse(record=False)
            self.target = self.shown = self.view = None
            self.last_hands = None
            self.calibrating_until = 0.0
            self.calibration.clear()
        elif not self.enable("ตรวจมือสด"):
            self.clear_inspection()
            return False
        self.resume()
        self.inspection_changed.emit()
        return True

    def clear_inspection(self) -> None:
        if self.inspection is not None:
            self.inspection = None
            self.inspection_changed.emit()

    def start_trial(self) -> None:
        if not self.start_inspection():
            return
        self.pause()  # The first step is the open palm
        self.inspection.last_action = ""
        self.stats = {}
        self.pictures = self.steps = 0
        self.step_time = self.worst_step = 0.0
        self.started_at = time.monotonic()
        mode = self.controller.settings.action_for("left_click")
        scroll = self.controller.settings.action_for("two_fingers")
        aim = self.controller.settings.action_for("aim_point")
        steps = TRIAL_STEPS
        if self.controller.settings.action_for("palm") != "resume":
            steps = (("resume", "กดเริ่มต่อในแผงควบคุมด้วยมือ"), *steps[1:])
        if self.controller.settings.action_for("pinch_middle") == "ring_right":
            steps = tuple(
                (key, "แตะปลายนิ้วโป้งกับนิ้วนางเพื่อคลิกขวา" if key == "right" else prompt)
                for key, prompt in steps
            )
        if self.controller.settings.action_for("drag") == "fist":
            instructions = {"drag": "กำมือค้างเพื่อจับลาก", "drop": "คลายมือเพื่อวาง"}
            steps = tuple(
                (key, instructions.get(key, prompt)) for key, prompt in steps if key != "pause"
            )
        if aim != "index":
            steps = tuple(
                (key, "ใช้จุดที่เลือกขยับเคอร์เซอร์ไปรอบ ๆ" if key == "move" else prompt)
                for key, prompt in steps
            )
        if mode in CLICK_GUIDE_TH:
            instructions = {
                "click": CLICK_GUIDE_TH[mode],
                "double": "ขยับไปจุดใหม่ " + DWELL_DOUBLE_TH,
            }
            steps = tuple(
                (key, instructions.get(key, prompt))
                for key, prompt in steps
                if key != "double" or mode == "dwell"
            )
        if scroll != "scroll":
            steps = tuple(
                (key, SIDE_SWIPE_TH if key == "scroll" else prompt)
                for key, prompt in steps
                if key != "scroll" or scroll == "side_swipe"
            )
        self.trial = Trial(time.monotonic(), steps)
        self.trial_progress()

    def trial_progress(self) -> None:
        trial = self.trial
        if trial is None:
            return
        if trial.finished:
            self.finish_trial()
            return
        if trial.prompt() != self.prompt:
            self.prompt = trial.prompt()
            self.prompt_changed.emit(self.prompt)
            self.changed.emit()

    def finish_trial(self) -> None:
        trial, self.trial = self.trial, None
        self.prompt = ""
        self.prompt_changed.emit("")
        passed = sum(1 for r in trial.results if r["ok"])
        seconds = max(1e-6, time.monotonic() - self.started_at)
        record = {
            "when": datetime.now().isoformat(timespec="seconds"),
            "dry_run": True,
            "sensitivity": self.controller.settings.sensitivity,
            "zone": list(self.controller.settings.zone),
            "pinch_ease": self.controller.settings.pinch_ease,
            "camera_fps": self.camera.fps,
            "steps": trial.results,
            "stray_clicks": trial.stray,
            "pictures_per_second": round(self.pictures / seconds, 1),
            "controller_mean_us": round(1e6 * self.step_time / max(1, self.steps), 1),
            "controller_worst_us": round(1e6 * self.worst_step, 1),
            "counts": dict(self.stats),
        }
        try:
            path = self.camera.folder / "hand_trials.jsonl"
            with path.open("a", encoding="utf-8") as out:
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
            where = "บันทึกผลไว้ใน hand_trials.jsonl"
        except OSError:
            where = "บันทึกผลไม่ได้"
        self.trial_summary = record
        self.note.emit(
            f"ทดสอบท่าทางเสร็จ ผ่าน {passed}/{len(trial.results)} คลิกเกินที่ขอ {trial.stray} ครั้ง · {where}"
        )
        self.changed.emit()

    def stop_trial(self, finished: bool = True) -> None:
        if self.trial is None:
            return
        if finished:
            self.finish_trial()
        else:
            self.trial, self.prompt = None, ""
            self.prompt_changed.emit("")

    def announce(self) -> None:
        key = self.controller.state + "|" + self.controller.label
        if key != self.last_state:
            self.last_state = key
            self.gesture.emit(self.controller.state, self.controller.label)
            self.changed.emit()

    def shutdown(self) -> None:
        if self.enabled:
            self.disable("ปิดแอป")
        self.hotkey.unregister()
