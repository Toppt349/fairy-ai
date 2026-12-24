"""Internal real-time screen-control primitives (100% Qt-free, Python 3.12+).

Implements frontier GUI-agent internals for Fairy AI:
1. Sub-Goal State Machine (`TaskChecklist`) — prevents losing track on multi-step goals.
2. Local Region Crop Pixel Diff (`capture_region`, `pixel_diff`) — <3ms 120x120px visual
   verification around click targets so Paint/YouTube/Canvas hits are confirmed even when
   Windows UIA does not update.
3. Event-driven foreground window wait (`wait_for_foreground`) — returns immediately once a
   newly launched app becomes the active foreground window instead of blind fixed sleeps.
4. Whitelisted `ms-settings:` URI fast-path (`settings_uri`) — opens Windows Settings pages
   directly in ~0.1s with 0 model calls.
"""

from __future__ import annotations

import asyncio
import ctypes
import re
import sys
import time
from dataclasses import dataclass

from .opensky_engine import capture_viewport_bgra

# Strictly whitelisted Windows Settings URIs (never arbitrary schemes or user-supplied paths)
SETTINGS_URI_MAP: tuple[tuple[re.Pattern[str], str, str], ...] = (
    (re.compile(r"\bdisplay\b|จอแสดงผล|หน้าจอ|ความละเอียด", re.I), "ms-settings:display", "Display"),
    (re.compile(r"\bsound\b|\baudio\b|เสียง|ลำโพง|ไมโครโฟน", re.I), "ms-settings:sound", "Sound"),
    (re.compile(r"\bbluetooth\b|บลูทูธ", re.I), "ms-settings:bluetooth", "Bluetooth"),
    (re.compile(r"\bwi-?fi\b|ไวไฟ|เครือข่าย|\bnetwork\b", re.I), "ms-settings:network-wifi", "Wi-Fi"),
    (re.compile(r"\bpersonalization\b|การตั้งค่าส่วนบุคคล|พื้นหลัง|\bwallpaper\b|\bcolors?\b", re.I), "ms-settings:personalization", "Personalization"),
    (re.compile(r"\babout\b|เกี่ยวกับ|สเปกเครื่อง", re.I), "ms-settings:about", "About"),
    (re.compile(r"\bwindows update\b|อัปเดต\s*windows|\bupdate\b", re.I), "ms-settings:windowsupdate", "Windows Update"),
    (re.compile(r"\bprivacy\b|ความเป็นส่วนตัว", re.I), "ms-settings:privacy", "Privacy"),
    (re.compile(r"\bstorage\b|พื้นที่เก็บข้อมูล", re.I), "ms-settings:storagesense", "Storage"),
    (re.compile(r"\bapps?\b|แอปพลิเคชัน", re.I), "ms-settings:appsfeatures", "Apps"),
    (re.compile(r"\bsystem\b|ระบบ", re.I), "ms-settings:system", "System"),
)

_SETTINGS_TRIGGER = re.compile(
    r"(?:เปิด|ไปที่|เข้าไปที่|open|go to)\s*(?:windows\s*)?(?:settings|การตั้งค่า(?:\s*windows)?)",
    re.I,
)
_EXTRA_APP_AFTER = re.compile(
    r"(?:แล้ว|จากนั้น|then)\s*(?:เปิด|open|พิมพ์|type|จด|write)\s*(?:notepad|โน้ตแพด|chrome|calculator|paint|excel|word)",
    re.I,
)
_PRESS = re.compile(r"(?:แล้วก็|แล้ว|จากนั้น|then|and|,|\s)\s*(?:กด|คลิก|click\b|press\b)", re.I)
_MORE_THAN_A_PAGE = re.compile(r"(?:แล้ว|จากนั้น|then|and)\s*(?:หา|อ่าน|บอก|พิมพ์|find\b|read\b|tell\b|type\b)", re.I)


_PAGE = re.compile(
    r"(?:เปิด|ไปที่|เข้าไปที่|เข้า|ไป)\s*(?:หน้า|เมนู)?\s*(?:การ)?ตั้งค่า\s*(?:ของ|เรื่อง)?\s*(?P<thai>.+)|"
    r"(?:open|go to)\s+(?:the\s+|my\s+)?(?P<english>.+?)\s+settings(?:\s+page)?",
    re.I,
)
_OF_WINDOWS = re.compile(r"\s*(?:ของ|ใน|บน)?\s*(?:windows|วินโดวส์|เครื่อง(?:นี้)?|คอม(?:พิวเตอร์)?)$", re.I)


def settings_page(text: str) -> tuple[str, str] | None:
    """"เปิดหน้าตั้งค่า Bluetooth": the address of the page. Only when nothing else is named, as another program would be."""
    match = _PAGE.fullmatch(" ".join((text or "").split()))
    if not match:
        return None
    name = match["thai"] or match["english"]
    for said in (name, _OF_WINDOWS.sub("", name)):
        for pattern, uri, label in SETTINGS_URI_MAP:
            # Not Apps: "app settings" are those of the program in front
            if label != "Apps" and pattern.search(said) and not pattern.sub("", said).strip():
                return uri, label
    return None


def settings_uri(text: str) -> tuple[str, str] | None:
    """Return `(ms-settings:..., label)` for a safe single-app Windows Settings request, else None."""
    clean = " ".join((text or "").split())
    if page := settings_page(clean):
        return page
    if not clean or not _SETTINGS_TRIGGER.search(clean):
        return None
    if _EXTRA_APP_AFTER.search(clean):
        return None  # Multi-app task (e.g. Settings -> read RAM -> Notepad) must stay in Agent
    if _MORE_THAN_A_PAGE.search(clean):
        return None
    if presses := _PRESS.split(clean)[1:]:
        # A page address replaces the clicks only when the last one names a page: Night light is not one.
        return next(((uri, label) for pattern, uri, label in SETTINGS_URI_MAP if pattern.search(presses[-1])), None)
    for pattern, uri, label in SETTINGS_URI_MAP:
        if pattern.search(clean):
            return uri, label
    return "ms-settings:home", "Settings"


# -- 1. Sub-Goal State Machine -------------------------------------------------------------------------

_CLAUSE_SPLIT = re.compile(
    r"\s*(?:แล้วก็|แล้วจึง|จากนั้น|หลังจากนั้น|ต่อจากนั้น|แล้ว(?=\s*(?:เปิด|กด|คลิก|พิมพ์|เปลี่ยน|แก้|คำนวณ|เลื่อน|เลือก|วาด|สลับ|ค้นหา))|"
    r",?\s*\band\s+then\b|,?\s*\bthen\b)\s*",
    re.I,
)


@dataclass
class SubGoal:
    text: str
    done: bool = False


class TaskChecklist:
    """Tracks multi-step sub-goals so small and fast models never lose track mid-run."""

    def __init__(self, goal: str) -> None:
        parts = [p.strip(" ,.") for p in _CLAUSE_SPLIT.split(goal or "") if p.strip(" ,.")]
        self.items: list[SubGoal] = [SubGoal(p) for p in parts[:6]] if len(parts) >= 2 else []

    @property
    def active(self) -> bool:
        return bool(self.items)

    def note_action(self, step: dict, outcome: str, front: str = "") -> None:
        """Advance the current active sub-goal when an action clearly completes it."""
        if not self.items or not outcome:
            return
        low_out = outcome.lower()
        if low_out.startswith(("skipped:", "rejected:", "give the id", "no such")):
            return
        do = str(step.get("do") or "").lower()
        target_name = str(step.get("name") or "").casefold()
        for item in self.items:
            if item.done:
                continue
            low_goal = item.text.casefold()
            if do in ("open_app", "switch") and target_name and (
                target_name in low_goal or (front and target_name in front.casefold())
            ):
                item.done = True
            elif do == "open_url" and any(k in low_goal for k in ("youtube", "chrome", "facebook", "instagram", "spotify", "เว็บ", "http")):
                item.done = True
            elif do == "type" and any(k in low_goal for k in ("พิมพ์", "ค้นหา", "เปลี่ยน", "แก้", "type", "search", "replace", "edit")):
                item.done = True
            elif do == "scroll" and any(k in low_goal for k in ("เลื่อน", "คอมเมนต์", "scroll", "comment")):
                item.done = True
            elif do == "drag" and any(k in low_goal for k in ("วาด", "ลาก", "สี่เหลี่ยม", "วงกลม", "draw", "drag", "rectangle", "circle")):
                item.done = True
            break  # Only evaluate the current active sub-goal per step

    def format_progress(self) -> str:
        if not self.items:
            return ""
        parts = []
        active_marked = False
        for idx, item in enumerate(self.items, 1):
            if item.done:
                mark = "✓"
            elif not active_marked:
                mark = "→"
                active_marked = True
            else:
                mark = " "
            short = item.text if len(item.text) <= 44 else item.text[:43] + "…"
            parts.append(f"[{mark}] {idx}. {short}")
        return "Sub-goals: " + " | ".join(parts)


# -- 2. Local 120x120px Region Crop Pixel Diff (<3ms) --------------------------------------------------

def pixel_diff(before: bytes, after: bytes) -> float:
    """Mean absolute byte difference (0.0..255.0) between two equal-sized RGB/BGRA buffers."""
    if not before or not after or len(before) != len(after):
        return -1.0
    total = 0
    step = max(1, len(before) // 4800)  # Sample up to ~4800 bytes (<1ms in pure Python)
    samples = 0
    for idx in range(0, len(before), step):
        total += abs(before[idx] - after[idx])
        samples += 1
    return total / samples if samples else 0.0


def capture_region(cx: int, cy: int, size: int = 120) -> bytes:
    """Capture a small `size x size` BGRA crop around screen `(cx, cy)` via Win32 BitBlt (<3ms).

    Returns b"" safely on non-Windows or if GDI capture is unavailable.
    """
    half = max(16, size // 2)
    shot = capture_viewport_bgra(int(cx) - half, int(cy) - half, half * 2, half * 2, max_width=half * 2)
    return shot[0] if shot else b""


# -- 3. Event-Driven Foreground Window Wait ------------------------------------------------------------

def foreground_title() -> str:
    if sys.platform != "win32":
        return ""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ""
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value
    except Exception:  # noqa: BLE001
        return ""


async def wait_for_foreground(
    expected_name: str,
    previous_title: str = "",
    *,
    timeout: float = 1.5,
    poll: float = 0.04,
    title_fn=foreground_title,
) -> str:
    """Wait until foreground title matches `expected_name` or changes from `previous_title`."""
    needle = (expected_name or "").strip().casefold()
    prev = (previous_title or "").strip().casefold()
    deadline = time.monotonic() + max(0.05, timeout)
    latest = ""
    while time.monotonic() < deadline:
        latest = str(title_fn() or "")
        low = latest.casefold()
        if needle and needle in low:
            return latest
        if prev and low and low != prev:
            return latest
        await asyncio.sleep(poll)
    return latest
