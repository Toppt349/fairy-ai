"""Pure Qt-free Skydive-style On-Screen Guide (point without clicking) & Mouse Takeover guard.

- `guide_target(prompt)`: detects Thai/English "where is / point to / highlight on screen" requests. `ar_screen` finds the thing
  and draws the ring.
- `MouseTakeoverGuard`: detects physical human mouse movement during a screen-control run so Fairy
  stops immediately and hands control back.
"""

from __future__ import annotations

import ctypes
import math
import re
import sys
import time

# Thai & English "point / show me where on screen without clicking" patterns.
_GUIDE_TH_PREFIX = re.compile(
    r"^(?:ช่วย)?(?:ชี้|ไฮไลต์|วง|บอกตำแหน่ง|หาตำแหน่ง|แสดงตำแหน่ง)\s*(.+?)"
    r"(?:\s*(?:บน(?:หน้า)?จอ|ให้(?:หน่อย|ดูหน่อย)|หน่อย|ที|ด้วย|ครับ|ค่ะ|คะ))*[?？!！.\s]*$",
    re.I,
)
_GUIDE_TH_WHERE = re.compile(
    r"^(?:ช่วยดูหน่อยว่า\s*)?(?:ปุ่ม|เมนู|ช่อง|แท็บ|ไอคอน|ตัวเลือก|คำสั่ง|ลิงก์)?\s*(.+?)\s*"
    r"(?:อยู่ตรงไหน|อยู่ไหน|อยู่ที่ไหน)(?:\s*(?:บน(?:หน้า)?จอ|เหรอ|หรอ|ครับ|ค่ะ|คะ|นะ))*[?？!！.\s]*$",
    re.I,
)
_GUIDE_EN = re.compile(
    r"^(?:please\s+)?(?:where\s+is|point\s+to|highlight|show\s+me\s+where)\s+(?:the\s+)?(.+?)"
    r"(?:\s+(?:on\s+(?:the\s+)?screen|is|please))*[?？!！.\s]*$",
    re.I,
)

# Bilingual UI synonyms (lowercase)
UI_SYNONYMS: dict[str, tuple[str, ...]] = {
    "บันทึก": ("save", "apply", "ok", "บันทึก"),
    "เซฟ": ("save", "บันทึก"),
    "ตั้งค่า": ("settings", "setting", "preferences", "options", "config", "ตั้งค่า"),
    "ค้นหา": ("search", "find", "ค้นหา"),
    "ไฟล์": ("file", "ไฟล์"),
    "แก้ไข": ("edit", "แก้ไข"),
    "ปิด": ("close", "exit", "cancel", "ปิด"),
    "ส่ง": ("send", "submit", "post", "ส่ง"),
    "ใหม่": ("new", "create", "add", "ใหม่"),
    "เปิด": ("open", "เปิด"),
    "ช่วย": ("help", "ช่วย"),
    "ย้อนกลับ": ("back", "undo", "ย้อนกลับ"),
    "ถัดไป": ("next", "forward", "ถัดไป"),
    "ลบ": ("delete", "remove", "clear", "ลบ"),
    "แชร์": ("share", "แชร์"),
    "ดาวน์โหลด": ("download", "ดาวน์โหลด"),
    "อัปโหลด": ("upload", "อัปโหลด"),
    "เข้าสู่ระบบ": ("sign in", "log in", "login", "เข้าสู่ระบบ"),
    "หน้าแรก": ("home", "หน้าแรก"),
    "คัดลอก": ("copy", "คัดลอก"),
    "วาง": ("paste", "วาง"),
    "ปิดเสียง": ("mute", "ปิดเสียง"),
    "เปิดเสียง": ("unmute", "เปิดเสียง"),
    "เต็มจอ": ("full screen", "fullscreen", "เต็มหน้าจอ"),
    "เต็มหน้าจอ": ("full screen", "fullscreen", "เต็มจอ"),
    "รีเฟรช": ("reload", "refresh", "โหลดใหม่"),
    "โหลดใหม่": ("reload", "refresh", "รีเฟรช"),
    "ประวัติ": ("history", "ประวัติ"),
    "ติดตาม": ("subscribe", "follow", "ติดตาม"),
    "สมัครสมาชิก": ("subscribe", "sign up"),
    "ถูกใจ": ("like", "ชอบ"),
    "แจ้งเตือน": ("notifications", "การแจ้งเตือน"),
    "โปรไฟล์": ("profile", "account"),
    "เมนู": ("menu", "เมนู"),
    "mute": ("mute", "ปิดเสียง"),
    "full screen": ("fullscreen", "เต็มหน้าจอ", "เต็มจอ"),
    "share": ("share", "แชร์"),
    "พิมพ์": ("print", "พิมพ์"),
    "save": ("save", "บันทึก", "เซฟ"),
    "settings": ("settings", "setting", "preferences", "options", "ตั้งค่า"),
    "search": ("search", "find", "ค้นหา"),
    "file": ("file", "ไฟล์"),
    "edit": ("edit", "แก้ไข"),
    "close": ("close", "ปิด"),
    "send": ("send", "submit", "ส่ง"),
    "new": ("new", "ใหม่"),
    "open": ("open", "เปิด"),
    "back": ("back", "ย้อนกลับ"),
    "delete": ("delete", "remove", "ลบ"),
    "home": ("home", "หน้าแรก"),
}

def guide_target(prompt: str) -> str:
    """Extract the UI target name if the user is asking Fairy to point/highlight on screen without clicking."""
    clean = " ".join((prompt or "").split())
    if not clean or len(clean) > 120:
        return ""
    for pattern in (_GUIDE_TH_PREFIX, _GUIDE_TH_WHERE, _GUIDE_EN):
        match = pattern.match(clean)
        if match:
            raw = match.group(1).strip(" \"'“”‘’")
            if raw and len(raw) <= 60:
                return raw
    return ""


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def current_cursor_pos() -> tuple[int, int] | None:
    """Return physical desktop mouse coordinates (x, y) on Windows, or None elsewhere."""
    if sys.platform != "win32":
        return None
    try:
        pt = _POINT()
        if ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)):
            return int(pt.x), int(pt.y)
    except Exception:  # noqa: BLE001
        return None
    return None


class MouseTakeoverGuard:
    """Detect when the user physically moves their mouse during Fairy's desktop-control run.

    Uses physical cursor delta from a resting anchor rather than comparing against Fairy's
    requested target point, so UIA-only clicks (which do not move the OS mouse), slow IPC
    clicks, or DPI scaling differences never cause false-positive cancellations.
    """

    SETTLE_SECONDS = 0.55
    DEFAULT_THRESHOLD_PX = 75

    def __init__(self, threshold_px: int = DEFAULT_THRESHOLD_PX) -> None:
        self.threshold_px = threshold_px
        self.reset()

    def reset(self, initial_pos: tuple[int, int] | None = None) -> None:
        self.expected: tuple[int, int] | None = None
        self.anchor: tuple[int, int] | None = initial_pos
        self.settle_until: float = 0.0
        self.fairy_acting: bool = False
        self.triggered: bool = False

    def begin_fairy_action(self, now: float | None = None) -> None:
        """Pause takeover detection while Fairy is actively executing a physical mouse MCP call."""
        self.fairy_acting = True
        self.anchor = None

    def end_fairy_action(self, now: float | None = None) -> None:
        """Resume takeover detection after a physical mouse MCP call returns, with post-action settle."""
        ts = time.monotonic() if now is None else now
        self.fairy_acting = False
        self.anchor = None
        self.settle_until = ts + self.SETTLE_SECONDS

    def note_fairy_move(self, x: int, y: int, now: float | None = None) -> None:
        """Record a real physical mouse move commanded by Fairy and pause takeover checks until it settles."""
        ts = time.monotonic() if now is None else now
        self.expected = (int(x), int(y))
        self.anchor = None  # Re-anchor to the actual resting physical cursor after settle_until
        self.settle_until = ts + self.SETTLE_SECONDS

    def check_human_takeover(self, pos: tuple[int, int] | None, now: float | None = None) -> bool:
        """True if the physical mouse genuinely moved >= threshold_px from its resting anchor."""
        if self.triggered or self.fairy_acting or pos is None:
            return False
        ts = time.monotonic() if now is None else now
        if ts < self.settle_until:
            return False
        if self.anchor is None:
            self.anchor = pos
            return False
        dist = math.hypot(pos[0] - self.anchor[0], pos[1] - self.anchor[1])
        if dist >= self.threshold_px:
            self.triggered = True
            return True
        return False


SPEED_FACTORS: dict[str, float] = {"slow": 1.6, "normal": 1.0, "fast": 0.35}
SPEED_ORDER: tuple[str, ...] = ("normal", "fast", "slow")

_SPEED_FAST_RE = re.compile(
    r"^(?:ช่วย|ขอ)?(?:เร่ง(?:ความเร็ว|มือ|เครื่อง|สปีด)?|ทำ(?:ให้)?เร็ว(?:\s*ๆ|ขึ้น|กว่านี้|สุด)?|"
    r"เร็ว(?:\s*ๆ|ขึ้น|กว่านี้|สุด|หน่อย)|รีบ(?:หน่อย|ทำ)|"
    r"speed\s*up|go\s+faster|faster|fastest|hurry(?:\s+up)?|max\s+speed)"
    r"(?:\s*(?:หน่อย|ที|เลย|ด้วย|นะ|ครับ|ค่ะ|คะ|please))*[!！.\s]*$",
    re.I,
)
_SPEED_SLOW_RE = re.compile(
    r"^(?:ช่วย|ขอ)?(?:ช้า(?:ลง|หน่อย|ๆ|กว่านี้)|ทำ(?:ให้)?ช้า(?:ลง|หน่อย|ๆ)?|"
    r"ค่อย\s*ๆ\s*ทำ|ลดความเร็ว|"
    r"slow\s*down|go\s+slower|slower|take\s+it\s+slow|careful\s+speed)"
    r"(?:\s*(?:หน่อย|ที|เลย|ด้วย|นะ|ครับ|ค่ะ|คะ|please))*[!！.\s]*$",
    re.I,
)
_SPEED_NORMAL_RE = re.compile(
    r"^(?:ช่วย|ขอ|ปรับ(?:เป็น)?)?(?:ความเร็วปกติ|เร็วปกติ|สปีดปกติ|ปกติ|"
    r"normal\s+speed|default\s+speed)"
    r"(?:\s*(?:หน่อย|ที|เลย|นะ|ครับ|ค่ะ|คะ|please))*[!！.\s]*$",
    re.I,
)


def speed_factor(mode: str) -> float:
    """Return the step-delay multiplier for a Co-Pilot speed preset ('slow' | 'normal' | 'fast')."""
    return SPEED_FACTORS.get((mode or "normal").lower(), 1.0)


def speed_command(text: str) -> str:
    """Detect a live speed-adjustment command ('fast' | 'slow' | 'normal'), or '' if not one."""
    clean = " ".join((text or "").split())
    if not clean or len(clean) > 60:
        return ""
    if _SPEED_FAST_RE.match(clean):
        return "fast"
    if _SPEED_SLOW_RE.match(clean):
        return "slow"
    if _SPEED_NORMAL_RE.match(clean):
        return "normal"
    return ""


class DoubleEscDetector:
    """Detect two Esc presses within `window_s` seconds as an emergency kill-switch."""

    def __init__(self, window_s: float = 1.0) -> None:
        self.window_s = max(0.2, float(window_s))
        self.last_press: float = -999.0

    def press(self, now: float | None = None) -> bool:
        ts = time.monotonic() if now is None else now
        if 0.0 <= (ts - self.last_press) <= self.window_s:
            self.last_press = -999.0
            return True
        self.last_press = ts
        return False

    def reset(self) -> None:
        self.last_press = -999.0
