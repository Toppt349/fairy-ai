"""Companion mode: every so often Fairy speaks first, in the character the user set.

At the interval the user chose, and only when it would not be rude, Fairy takes a look at the screen (some of
the time) or simply starts a light chat, asks the model for one or two short sentences in Fairy's own voice,
shows them on the island and in the chat, and reads them aloud if the user wants. The picture of the screen
is used for that one request and is not stored. Nothing here changes anything on the PC.

Fairy keeps quiet when: the mode is off; a reply, a voice turn or a screen task is in progress; an app is
full screen (a game, a video, a presentation); the user has been away from the keyboard and mouse for a
while; or the model is online and the user has not allowed that for this mode.
"""

import ctypes
import random
from collections import deque
from ctypes import wintypes
from datetime import datetime
from time import monotonic

from PySide6.QtCore import QBuffer, QIODevice, QObject, Qt, QTimer
from PySide6.QtGui import QImage

from . import screen_ask
from .core import FairyError, Message
from .persona import clock_note
from .providers import ChatProvider
from .storage import Profile
from .worker import RequestWorker, label

MIN_SECONDS = 20
MAX_SECONDS = 7200
DEFAULT_SECONDS = 300
AWAY_SECONDS = 600  # No keyboard or mouse for this long: the user is not at the PC
PAUSE_SECONDS = 2.0  # A person stops touching the PC for this long at least once in TRUST_SECONDS
TRUST_SECONDS = 60.0
PICTURE_SHARE = 0.65  # How often a remark is about the screen rather than a chat on another subject
MAX_REMARK = 260
REMEMBER = 6  # Earlier remarks shown to the model so it does not repeat itself


def clamp_seconds(value) -> int:
    """The interval in seconds, kept between the shortest and the longest allowed."""
    try:
        seconds = int(float(value))
    except (TypeError, ValueError):
        seconds = DEFAULT_SECONDS
    return max(MIN_SECONDS, min(MAX_SECONDS, seconds))


def delay_ms(seconds: int, rng=random) -> int:
    """When to speak next: the interval with a little give, so it does not feel like a clock."""
    return round(clamp_seconds(seconds) * rng.uniform(0.85, 1.15) * 1000)


def split_interval(seconds: int) -> tuple[int, str]:
    """(number, unit) for the settings: whole minutes when it divides evenly, else seconds."""
    seconds = clamp_seconds(seconds)
    return (seconds // 60, "minutes") if seconds % 60 == 0 else (seconds, "seconds")


def join_interval(number: int, unit: str) -> int:
    return clamp_seconds(number * (60 if unit == "minutes" else 1))


# -- Windows facts --------------------------------------------------------------------------------


class _LastInput(ctypes.Structure):
    _fields_ = [("size", wintypes.UINT), ("time", wintypes.DWORD)]


class Presence:
    """When the user last touched the PC. Windows' own answer counts every device: the volume knob of a USB microphone
    sent a signal 18 times a second, so the user was never away. While that answer never pauses, the pointer and the
    keys decide."""

    # shortcut: the wheel alone is not noticed then, listen to it by Raw Input if someone reads like that for minutes

    def __init__(self):
        self.place = self.touched = None
        self.paused = self.asked = float("-inf")

    def idle(self, now: float, windows: float, place, key_down) -> float:
        """windows: Windows' own idle time. key_down(): whether a key went down since it was last asked."""
        if windows >= PAUSE_SECONDS:
            self.paused = now
        elif now - self.asked >= 0.25:  # Often enough: the eye asks at every frame
            self.asked = now
            if key_down():
                self.touched = now
        if self.touched is None or place != self.place:
            self.place, self.touched = place, now
        return windows if now - self.paused < TRUST_SECONDS else now - self.touched


def _key_down() -> bool:
    """Whether any key or mouse button went down since the last look. Which one is not kept."""
    ask = ctypes.windll.user32.GetAsyncKeyState
    return any([ask(key) & 0x8001 for key in range(1, 255)])  # A list: asking a key also clears its mark


_presence = Presence()


def idle_seconds() -> float:
    """Seconds since the user last touched the keyboard or mouse (0 when unknown)."""
    try:
        info = _LastInput(ctypes.sizeof(_LastInput), 0)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return 0.0
        windows = max(0, (ctypes.windll.kernel32.GetTickCount() - info.time) & 0xFFFFFFFF) / 1000
        spot = wintypes.POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(spot))
        return _presence.idle(monotonic(), windows, (spot.x, spot.y), _key_down)
    except (AttributeError, OSError):
        return 0.0


class _MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD),
        ("monitor", wintypes.RECT),
        ("work", wintypes.RECT),
        ("flags", wintypes.DWORD),
    ]


def full_screen_app(own_windows=()) -> bool:
    """Whether the window in front covers a whole screen (a game, a video, a presentation)."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd or hwnd in own_windows:
            return False
        name = ctypes.create_unicode_buffer(128)
        user32.GetClassNameW(hwnd, name, 128)
        if name.value in ("Progman", "WorkerW", "Shell_TrayWnd"):
            return False
        bounds = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(bounds)):
            return False
        info = _MonitorInfo()
        info.size = ctypes.sizeof(info)
        if not user32.GetMonitorInfoW(user32.MonitorFromWindow(hwnd, 2), ctypes.byref(info)):
            return False
        r = info.monitor
        return (
            bounds.left <= r.left
            and bounds.right >= r.right
            and bounds.top <= r.top
            and bounds.bottom >= r.bottom
        )
    except (AttributeError, OSError):
        return False


# -- deciding whether to speak, and what to ask ---------------------------------------------------


def blocked(
    *,
    enabled,
    busy,
    voice_state,
    away,
    full_screen,
    quiet_full_screen,
    has_model,
    online,
    online_allowed,
) -> str:
    """The reason Fairy should stay quiet now, or "" when it may speak. Pure, so it is easy to test."""
    if not enabled:
        return "off"
    if not has_model:
        return "no model"
    if busy:
        return "busy"
    if voice_state in ("listening", "transcribing", "speaking", "starting"):
        return "voice"
    if away >= AWAY_SECONDS:
        return "away"
    if quiet_full_screen and full_screen:
        return "full screen"
    if online and not online_allowed:
        return "online not allowed"
    return ""


def directive(*, with_picture: bool, recent, music: str = "", daypart: str = "") -> str:
    """What Fairy asks the model: say one short thing, in character, to start a chat."""
    lines = [
        "[โหมดชวนคุย] ตอนนี้ผู้ใช้ไม่ได้ถามอะไร คุณ (Fairy) เป็นฝ่ายเริ่มคุยเอง",
        "ตอบเป็นภาษาไทย 1-2 ประโยคสั้น ๆ (ไม่เกิน 40 คำ) ด้วยน้ำเสียงและนิสัยตามบุคลิกที่ตั้งไว้ เหมือนเพื่อนที่นั่งอยู่ข้าง ๆ ไม่ใช่การรายงาน",
    ]
    if with_picture:
        lines.append(
            "มีรูปหน้าจอของผู้ใช้แนบมา ดูว่าตอนนี้ผู้ใช้กำลังทำอะไร (เช่น เขียนโค้ด ทำเอกสาร ดูวิดีโอ เล่นเกม เลื่อนโซเชียล) "
            "แล้วพูดให้เข้ากับสถานการณ์นั้น เช่น ให้กำลังใจ ชวนพักสายตา แซวเบา ๆ หรือถามสั้น ๆ หนึ่งข้อ "
            "อย่าอ่านข้อความส่วนตัว รหัสผ่าน ตัวเลขบัญชี หรือเนื้อหาละเอียดอ่อนบนจอ และไม่ต้องบอกทุกครั้งว่าเห็นจอ"
        )
    else:
        lines.append(
            "ไม่มีรูปหน้าจอ ให้ชวนคุยเรื่องทั่วไปเพื่อแก้เหงา เช่น ถามสารทุกข์สุขดิบ เรื่องที่ผู้ใช้ชอบตามความจำ "
            "เรื่องเวลาหรือช่วงของวัน หรือเรื่องเล็ก ๆ น่าสนใจ ห้ามพูดถึงหน้าจอ"
        )
    if music:
        lines.append(f"ผู้ใช้กำลังฟังเพลงอยู่: {music} (พูดถึงได้ถ้าเหมาะ)")
    if daypart:
        lines.append(f"ช่วงเวลาตอนนี้: {daypart}")
    if recent:
        lines.append(
            "ที่ผ่านมาคุณพูดไปแล้ว (อย่าพูดซ้ำหัวข้อหรือสำนวนเดิม):\n" + "\n".join(f"- {r}" for r in recent)
        )
    lines.append(
        "ถ้าไม่มีอะไรน่าพูดจริง ๆ หรือจอมีเรื่องส่วนตัวที่ไม่ควรแตะ ให้ตอบคำเดียวว่า SKIP "
        "ห้ามใช้หัวข้อ ตาราง ลิสต์ หรือ ASK:"
    )
    return "\n".join(lines)


def clean_remark(text) -> str:
    """The remark to show, or "" when the model said SKIP, said nothing, or wrote something unusable."""
    text = " ".join(str(text or "").replace("*", "").replace("#", "").split())
    text = text.strip(" \"'“”")
    if not text or text.upper().startswith("SKIP") or text.upper().startswith("ASK:"):
        return ""
    if len(text) > MAX_REMARK:
        cut = max(text.rfind(mark, 0, MAX_REMARK) for mark in (" ", "ๆ", "!", "?", "."))
        text = text[: cut if cut > 60 else MAX_REMARK].rstrip() + "…"
    return text


def daypart(hour: int) -> str:
    for limit, name in (
        (5, "ดึกมากแล้ว"),
        (11, "ตอนเช้า"),
        (13, "ช่วงเที่ยง"),
        (17, "ตอนบ่าย"),
        (20, "ตอนเย็น"),
    ):
        if hour < limit:
            return name
    return "ค่ำแล้ว"


class Recent(deque):
    """The last few remarks, newest last."""

    def __init__(self):
        super().__init__(maxlen=REMEMBER)


# -- the part that runs inside the app ------------------------------------------------------------


def jpeg_bytes(image: QImage, longest=1280, quality=80) -> bytes:
    """The screen picture, reduced, as JPEG bytes for the model (kept in memory only)."""
    if max(image.width(), image.height()) > longest:
        image = image.scaled(
            longest,
            longest,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.convertToFormat(QImage.Format.Format_RGB32).save(buffer, "JPEG", quality)
    return bytes(buffer.data())


class Companion(QObject):
    """Owns the timer; asks the model when it is time and hands the remark to the main window."""

    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.tick)
        self.recent = Recent()
        self.worker: RequestWorker | None = None
        self.rng = random.Random()
        self.seconds = DEFAULT_SECONDS
        self.skipped = ""  # Why the last tick stayed quiet (for the settings page and tests)
        self.spoken = 0

    # -- settings ---------------------------------------------------------------------------------

    def preference(self, name, default="0"):
        return self.main.store.preference(name, default)

    def enabled(self) -> bool:
        return self.preference("companion", "0") == "1"

    def configure(self) -> None:
        """Start, stop or re-time the mode after the settings changed."""
        seconds = clamp_seconds(self.preference("companion_seconds", str(DEFAULT_SECONDS)))
        if self.enabled():
            if seconds != self.seconds or not self.timer.isActive():
                self.seconds = seconds
                self.timer.start(delay_ms(seconds, self.rng))
        else:
            self.timer.stop()
        self.seconds = seconds

    def facts(self) -> dict:
        main = self.main
        profile = main.profile
        voice = getattr(main, "voice", None)
        windows = tuple(int(w.winId()) for w in (main, main.island) if w.isVisible())
        return {
            "enabled": self.enabled(),
            "busy": main.worker is not None
            or main.capturing
            or self.worker is not None
            or getattr(main, "feeling", "") == "focused",  # Not while she is deep in a job
            "voice_state": voice.state if voice is not None else "",
            "away": idle_seconds(),
            "full_screen": full_screen_app(windows),
            "quiet_full_screen": self.preference("companion_quiet", "1") == "1",
            "has_model": bool(profile.model),
            "online": not profile.local,
            "online_allowed": self.preference("companion_online", "1") == "1",
        }

    # -- one turn ---------------------------------------------------------------------------------

    def tick(self, force=False) -> str:
        """Maybe speak. Returns "" when a request was started, else why not."""
        if self.enabled():
            self.timer.start(delay_ms(self.seconds, self.rng))
        facts = self.facts()
        if force:
            facts.update(enabled=True, away=0.0, full_screen=False, online_allowed=True)
        self.skipped = blocked(**facts)
        if self.skipped:
            return self.skipped
        with_picture = self.preference("companion_screen", "1") == "1" and (
            force or self.rng.random() < PICTURE_SHARE
        )
        if not with_picture:
            self.ask(None)
            return ""
        main = self.main
        main.capturing = True
        hidden = [w for w in (main, main.island) if w.isVisible() and w.windowOpacity() > 0.0]
        for window in hidden:
            window.setWindowOpacity(0.0)
        QTimer.singleShot(220, lambda: self.after_capture(hidden))
        return ""

    def after_capture(self, hidden) -> None:
        image = screen_ask.grab()
        for window in hidden:
            window.setWindowOpacity(1.0)
        self.main.capturing = False
        self.ask(image)

    def context(self) -> list[Message]:
        """The last few messages of the open chat, so a remark fits what was being talked about."""
        main = self.main
        if main.conversation is None:
            return []
        try:
            messages = main.store.messages(main.conversation, limit=4)
        except FairyError:
            return []
        return [
            Message(m.role, m.content[:500])
            for m in messages
            if m.status == "complete" and m.content
        ]

    def ask(self, image) -> None:
        main = self.main
        profile = Profile.checked(main.profile.provider, main.profile.endpoint, main.profile.model)
        now = datetime.now()
        track = main.playing_track()
        api = ChatProvider(
            profile,
            main.credentials.read(profile),
            persona=main.persona,
            desktop_context=clock_note(),
            memory_context=main.memory_context("", profile),
        )
        label(api, "companion")
        # A model without eyes still gets to speak, just without the screen.
        images = (jpeg_bytes(image),) if image is not None and api.sees() else ()
        text = directive(
            with_picture=bool(images),
            recent=list(self.recent),
            music=track.line() if track is not None else "",
            daypart=daypart(now.hour),
        )
        messages = [*self.context(), Message("user", text, images=images)]

        async def work():
            parts = []
            async for piece in api.stream(messages):
                parts.append(piece)
                if sum(map(len, parts)) > 2000:
                    break
            return "".join(parts)

        worker = RequestWorker(work(), self)
        worker._api = api
        worker.outcome.connect(self._on_outcome)
        worker.finished.connect(worker.deleteLater)
        self.worker = worker
        worker.start()

    def _on_outcome(self, state, result) -> None:
        api = getattr(self.sender(), "_api", None)
        if api is not None:
            self.finish(state, result, api)

    def finish(self, state, result, api) -> None:
        self.worker = None
        try:
            self.main.store.record_usage(list(api.calls))
        except FairyError:
            pass
        if state != "complete":
            self.skipped = "model error"
            return
        remark = clean_remark(result)
        if not remark:
            self.skipped = "skip"
            return
        self.recent.append(remark)
        self.spoken += 1
        self.skipped = ""
        self.main.say_remark(remark)

    def stop(self) -> None:
        self.timer.stop()
        if self.worker is not None:
            self.worker.cancel()
