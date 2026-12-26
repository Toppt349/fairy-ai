"""Pure Qt-free Skydive-style On-Screen Guide (point without clicking) & Mouse Takeover guard.

- `guide_target(prompt)`: detects Thai/English "where is / point to / highlight on screen" requests.
- `match_elements(target, elements)`: bilingual Thai<->English UI element matcher.
- `scan_visible_elements(...)`: fast bounded UIA scan of the active non-Fairy window (read-only).
- `MouseTakeoverGuard`: detects physical human mouse movement during a screen-control run so Fairy
  stops immediately and hands control back.
"""

from __future__ import annotations

import ctypes
import math
import re
import sys
import time
from dataclasses import dataclass

from .copilot_overlay import Callout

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

# Role hints inside the query
_ROLE_HINTS = {
    "ปุ่ม": "button",
    "button": "button",
    "ช่อง": "edit",
    "box": "edit",
    "input": "edit",
    "field": "edit",
    "เมนู": "menu item",
    "menu": "menu item",
    "แท็บ": "tab item",
    "tab": "tab item",
    "ลิงก์": "hyperlink",
    "link": "hyperlink",
}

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

_STRIP_LEAD = re.compile(r"^(?:ปุ่ม|เมนู|ช่อง|แท็บ|ไอคอน|ตัวเลือก|คำสั่ง|ลิงก์|the)\s*", re.I)
_STRIP_TAIL = re.compile(r"\s*(?:button|icon|menu|box|field|tab|link)$", re.I)
_STOP_WORDS = {"ปุ่ม", "เมนู", "ช่อง", "แท็บ", "ไอคอน", "ตัวเลือก", "บนจอ", "บนหน้าจอ", "the", "button", "icon", "box"}


@dataclass(frozen=True)
class Element:
    """One visible UI element with physical screen coordinates."""

    name: str
    role: str
    x: int
    y: int
    window: str = ""
    width: int = 0
    height: int = 0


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


def _expanded_tokens(text: str) -> tuple[set[str], str]:
    """Return (expanded search terms, preferred UI role or '')."""
    low = text.lower().strip()
    role = ""
    for word, mapped in _ROLE_HINTS.items():
        if word in low:
            role = mapped
            break
    core = _STRIP_TAIL.sub("", _STRIP_LEAD.sub("", low)).strip() or low
    terms = {core}
    for part in re.split(r"[\s,/-]+", core):
        if part and part not in _STOP_WORDS:
            terms.add(part)
    expanded = set(terms)
    for term in list(terms):
        for key, syns in UI_SYNONYMS.items():
            if key in term or term == key:
                expanded.update(syns)
    return {t for t in expanded if len(t) >= 2}, role


def match_elements(target: str, elements: list[Element], limit: int = 3) -> list[Element]:
    """Rank visible UI elements matching `target` using bilingual synonyms and role hints."""
    terms, wanted_role = _expanded_tokens(target)
    if not terms:
        return []
    scored: list[tuple[int, Element]] = []
    for elem in elements:
        name_low = " ".join((elem.name or "").lower().split())
        if not name_low or (elem.x <= 0 and elem.y <= 0):
            continue
        score = 0
        for term in terms:
            if name_low == term:
                score = max(score, 120)
            elif name_low.startswith(term) or term.startswith(name_low):
                score = max(score, 90)
            elif term in name_low:
                score = max(score, 70)
        if score == 0:
            continue
        if wanted_role and elem.role == wanted_role:
            score += 18
        elif elem.role in ("button", "menu item", "edit", "tab item", "hyperlink"):
            score += 6
        scored.append((score, elem))
    scored.sort(key=lambda pair: (-pair[0], pair[1].y, pair[1].x))
    return [elem for _, elem in scored[:limit]]


def scan_visible_elements(
    *,
    skip_titles: tuple[str, ...] = ("Fairy AI",),
    max_elements: int = 80,
    budget_s: float = 0.8,
) -> tuple[str, list[Element]]:
    """Read-only UIA scan of the active target window (never clicks or moves the mouse)."""
    try:
        import uiautomation as ua
    except ImportError:
        return "", []
    from .uia import ROLES

    try:
        front = ua.GetForegroundControl()
        target_win = front
        front_title = (getattr(front, "Name", "") or "").strip() if front is not None else ""
        if any(skip.lower() in front_title.lower() for skip in skip_titles):
            # Look for the top visible non-Fairy application window behind Fairy
            root = ua.GetRootControl()
            for child in root.GetChildren():
                name = (getattr(child, "Name", "") or "").strip()
                if not name or any(skip.lower() in name.lower() for skip in skip_titles):
                    continue
                if getattr(child, "IsOffscreen", False):
                    continue
                box = getattr(child, "BoundingRectangle", None)
                if box and (box.right - box.left) >= 200 and (box.bottom - box.top) >= 120:
                    target_win = child
                    front_title = name
                    break
        if target_win is None:
            return "", []
        deadline = time.monotonic() + budget_s
        found: list[Element] = []

        def walk(ctrl, depth: int) -> None:
            if len(found) >= max_elements or depth > 18 or time.monotonic() > deadline:
                return
            for child in ctrl.GetChildren():
                if len(found) >= max_elements or time.monotonic() > deadline:
                    return
                if getattr(child, "IsOffscreen", False):
                    continue
                role = ROLES.get(getattr(child, "ControlTypeName", ""))
                if role and role != "text":
                    box = getattr(child, "BoundingRectangle", None)
                    name = " ".join((getattr(child, "Name", "") or "").split())[:60]
                    if name and box and box.right > box.left and box.bottom > box.top:
                        found.append(
                            Element(
                                name=name,
                                role=role,
                                x=(box.left + box.right) // 2,
                                y=(box.top + box.bottom) // 2,
                                window=front_title,
                                width=box.right - box.left,
                                height=box.bottom - box.top,
                            )
                        )
                if role != "button":
                    walk(child, depth + 1)

        walk(target_win, 0)
        return front_title, found
    except Exception:  # noqa: BLE001 - UIA can fail on elevated or closing windows
        return "", []


def build_callouts(matches: list[Element], *, physical_to_logical=None) -> list[Callout]:
    """Convert matched UI elements into numbered guide Callouts, framed where their size is known."""
    callouts: list[Callout] = []
    for idx, elem in enumerate(matches, start=1):
        lx, ly = physical_to_logical(elem.x, elem.y) if physical_to_logical else (elem.x, elem.y)
        width, height = elem.width, elem.height
        if width and height and physical_to_logical:
            left, top = physical_to_logical(elem.x - width // 2, elem.y - height // 2)
            width, height = round(2 * (lx - left)), round(2 * (ly - top))
        shape = "box" if width > 0 and height > 0 else "ring"
        callouts.append(
            Callout(int(lx), int(ly), elem.name[:46], idx, "guide", shape, max(0, width), max(0, height))
        )
    return callouts


def format_guide_reply(
    target: str,
    matches: list[Element],
    window_title: str = "",
    language: str = "th",
) -> str:
    """Short Thai/English reply explaining what Fairy highlighted on screen."""
    en = language == "en"
    if not matches:
        if en:
            where = f" in **{window_title}**" if window_title else ""
            return f"I couldn't find `{target}`{where} on the visible window right now. Try opening the target window in front and ask again."
        where = f" ในหน้าต่าง **{window_title}**" if window_title else ""
        return f"ยังไม่เจอ `{target}`{where} บนหน้าจอตอนนี้ครับ ลองเปิดหน้าต่างที่ต้องการขึ้นมาแล้วถามใหม่อีกทีนะครับ"
    lines = []
    if en:
        where = f" in **{window_title}**" if window_title else ""
        lines.append(f"Highlighted **{len(matches)}** match(es) for `{target}`{where} on screen (guide-only, did not click):")
    else:
        where = f" ในหน้าต่าง **{window_title}**" if window_title else ""
        lines.append(f"ชี้ตำแหน่ง `{target}`{where} บนหน้าจอให้แล้ว **{len(matches)} จุด** (ชี้ให้ดูอย่างเดียว ไม่ได้คลิกแทน):")
    for idx, elem in enumerate(matches, start=1):
        lines.append(f"{idx}. **{elem.name}** (`{elem.role}`)")
    return "\n".join(lines)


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
