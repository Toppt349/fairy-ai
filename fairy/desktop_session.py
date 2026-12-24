"""Qt-free app-agnostic desktop continuity session & natural follow-up command detector.

Lets the user work continuously on *any* Windows application (browsers, YouTube, Notepad, Word,
Excel, VS Code, Spotify, File Explorer, LINE, Discord, Windows Settings, etc.) using natural
Thai/English follow-ups like:
- "กดคลิปที่ 3", "ลองเปิดอันที่ 2 ดูหน่อย", "เปิดแชตแรก", "เปิดโฟลเดอร์แรก", "click the 3rd one"
- "ลบอันนี้แล้วเติมว่า ...", "เลือกทั้งหมดแล้วลบ", "ก๊อปปี้ตรงนี้", "วางลงตรงนี้", "กรอก 500 ลงช่องนี้"
- "เลื่อนไปทางขวา", "ติ๊กถูกช่องนี้", "เปิดสวิตช์อันนี้", "เพลงถัดไป", "ปิดแท็บนี้", "รีเฟรชหน้านี้"
"""

from __future__ import annotations

import ctypes
import re
import sys
import time

from .desktop_control import Command

SESSION_TTL_SECONDS = 300.0  # Remember active desktop app/task context for 5 minutes

# 1. Ordinal / item selection on ANY app (video, item, tab, card, row, button, chat, room, folder, file)
_ORDINAL_TH = re.compile(
    r"^(?:ช่วย|ลอง|ขอ)?(?:กด\s*)?(?:กด|คลิก|เปิด|เล่น|เลือก|เข้า|เอา|ดู|ปิด)?\s*"
    r"(?:คลิป(?:วิดีโอ|วีดีโอ)?|วิดีโอ|วีดีโอ|อัน|รายการ|ผลลัพธ์|แท็บ|ปุ่ม|ช่อง|ลิงก์|ไฟล์|โฟลเดอร์|บรรทัด|แถว|รูป|เพลง|ตัวเลือก|แชต|ห้อง|เมนู|สวิตช์)"
    r"(?:ที่\s*\d+|แรก|ที่หนึ่ง|ที่สอง|ที่สาม|ที่สี่|ที่ห้า|สุดท้าย|นี้|นั้น|ข้างบน|ข้างล่าง|ถัดไป|ก่อนหน้า)",
    re.I,
)
_ORDINAL_EN = re.compile(
    r"^(?:please\s+)?(?:click|open|select|pick|play|choose|tap|close|check|uncheck|toggle)\s+"
    r"(?:the\s+)?(?:first|second|third|fourth|fifth|last|next|previous|\d+(?:st|nd|rd|th)|#\d+|this|that)\b"
    r"|^(?:the\s+)?(?:first|second|third|fourth|fifth|\d+(?:st|nd|rd|th))\s+(?:one|video|item|link|tab|result|button|file|folder|row|chat)\b",
    re.I,
)

# 2. In-place edit, clipboard, undo/redo, fill, toggle, and form controls on ANY app
_EDIT_TH = re.compile(
    r"^(?:ช่วย|ลอง|ขอ)?(?:"
    r"ลบ(?:อันนี้|ตรงนี้|ทั้งหมด|บรรทัดนี้|แถวนี้|ข้อความนี้|คำว่า).+|"
    r"(?:เลือกทั้งหมด)(?:แล้ว(?:ลบ|ก๊อป|คัดลอก|แทนที่|พิมพ์).*)?|"
    r"(?:ก๊อป(?:ปี้)?|คัดลอก|ตัด|วาง)(?:ตรงนี้|อันนี้|บรรทัดนี้|ลงตรงนี้|ข้อความนี้|ทั้งหมด)?.*|"
    r"(?:แก้|เปลี่ยน)\s*.{0,60}?\s*(?:เป็น|แทนด้วย)\s*.+|"
    r"(?:เติม|พิมพ์|ใส่|กรอก)(?:ต่อ|ต่อท้าย|เพิ่ม|แทน)?(?:ว่า|ด้วย|\s+).+|"
    r"ขึ้นบรรทัดใหม่(?:แล้ว)?(?:พิมพ์|เติม|เขียน)?.+|"
    r"(?:ติ๊ก(?:ถูก)?|เอาติ๊กออก|เลือก|เปิดสวิตช์|ปิดสวิตช์)\s*(?:ช่องนี้|อันนี้|ตัวเลือกนี้|ตรงนี้).*|"
    r"(?:กด|คลิก)\s*(?:ปุ่ม|เมนู|ช่อง|ลิงก์|แท็บ|ไอคอน)?\s*\S.*|"
    r"สร้างโฟลเดอร์ใหม่.*"
    r")",
    re.I,
)
_EDIT_EN = re.compile(
    r"^(?:please\s+)?(?:"
    r"(?:delete|clear|remove)\s+(?:this|that|all|it|the\s+last\s+line|this\s+row)\s*(?:and\s+)?.*|"
    r"replace\s+(?:this|that|it|.+?)\s+with\s+.+|"
    r"(?:append|add\s+a\s+new\s+line\s+and\s+type|continue\s+typing|fill\s+in|type\s+here)\s+.+|"
    r"(?:copy|cut|paste|select\s+all|undo|redo)(?:\s+(?:this|that|it|here|all))?[!！.\s]*$"
    r")",
    re.I,
)

# 3. Universal navigation, window, browser & media follow-ups on ANY app
_NAV_TH = re.compile(
    r"^(?:ช่วย|ลอง|ขอ)?(?:"
    r"เลื่อน(?:ลง|ขึ้น|ซ้าย|ขวา|ไปทางซ้าย|ไปทางขวา|ไปล่างสุด|ไปบนสุด|ขึ้นไป|ลงไป).*|"
    r"(?:กด)?(?:ปุ่ม)?(?:ย้อนกลับ|ถอยกลับ|ไปข้างหน้า|ถัดไป|ตกลง|ยืนยัน|ยกเลิก|ข้าม|ปิดหน้าต่างนี้|ปิดป๊อปอัป|รีเฟรช(?:หน้านี้)?|บันทึก(?:เลย|ไฟล์นี้)?)|"
    r"(?:ย้อนกลับการแก้|ทำซ้ำ)|"
    r"(?:หยุด|พัก|เล่นต่อ|ปิดเสียง|เปิดเสียง)(?:คลิป|วิดีโอ|เพลง)?|"
    r"(?:เพลง|คลิป|วิดีโอ)(?:ถัดไป|ก่อนหน้า)|"
    r"(?:ขยาย|เข้า|ออกจาก)เต็มจอ|"
    r"ซูม(?:เข้า|ออก)(?:อีก|หน่อย)?"
    r")(?:\s*(?:หน่อย|ที|เลย|ด้วย|นะ|ครับ|ค่ะ|คะ|สิ))*[!！.\s]*$",
    re.I,
)
_NAV_EN = re.compile(
    r"^(?:please\s+)?(?:"
    r"scroll\s+(?:down|up|left|right)(?:\s+more|\s+further)?|"
    r"go\s+(?:back|forward)|"
    r"(?:pause|resume|play|mute|unmute)\s*(?:the\s+)?(?:video|clip|music|audio)?|"
    r"(?:next|previous)\s+(?:song|track|video|clip|page|tab)|"
    r"(?:enter|exit)?\s*full\s*screen|"
    r"zoom\s+(?:in|out)(?:\s+more)?|"
    r"(?:click|press)\s+(?:ok|confirm|next|cancel|skip|save|close)|"
    r"(?:refresh|reload)(?:\s+this\s+page)?|"
    r"save\s+(?:it|this|the\s+file)"
    r")(?:\s+please)?[!！.\s]*$",
    re.I,
)

# Never silently route destructive / irreversible / payment / send-message commands without explicit consent
_RISKY_FOLLOWUP = re.compile(
    r"(?:ลบไฟล์ถาวร|ล้างถังขยะ|โอนเงิน|ชำระเงิน|จ่ายเงิน|ยืนยันการชำระ|สั่งซื้อเลย|"
    r"ส่งข้อความ|ส่งอีเมล|ส่งเมล|"
    r"\b(?:format|rm\s+-rf|delete\s+the\s+file\s+permanently|send\s+(?:this\s+)?(?:message|email)|pay\s+now|checkout)\b)",
    re.I,
)


def foreground_window_title() -> str:
    """Read the current Windows foreground window title (empty string off-Windows or on error)."""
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
        return " ".join(buf.value.split())[:80]
    except Exception:  # noqa: BLE001
        return ""


class DesktopSession:
    """Remembers the active desktop window/task across turns so follow-ups work on any app."""

    def __init__(self, ttl_seconds: float = SESSION_TTL_SECONDS) -> None:
        self.ttl_seconds = ttl_seconds
        self.reset()

    def reset(self) -> None:
        self.last_goal: str = ""
        self.last_result: str = ""
        self.last_app: str = ""
        self.updated_at: float = -9999.0

    def record(
        self,
        goal: str,
        result: str = "",
        *,
        app: str = "",
        now: float | None = None,
    ) -> None:
        clean_goal = " ".join((goal or "").split())[:140]
        if not clean_goal:
            return
        self.last_goal = clean_goal
        self.last_result = " ".join((result or "").split())[:180]
        detected = app or foreground_window_title()
        if detected and "fairy ai" not in detected.lower():
            self.last_app = " ".join(detected.split())[:80]
        self.updated_at = time.monotonic() if now is None else now

    def active(self, now: float | None = None) -> bool:
        if not self.last_goal:
            return False
        ts = time.monotonic() if now is None else now
        return 0.0 <= (ts - self.updated_at) <= self.ttl_seconds

    def context_note(self, now: float | None = None) -> str:
        if not self.active(now):
            return ""
        parts = [f"Previous desktop task: {self.last_goal}"]
        if self.last_app:
            parts.append(f"Window: {self.last_app}")
        if self.last_result:
            parts.append(f"Last result: {self.last_result}")
        return (
            "Active desktop session (continue directly on the current foreground app; "
            "do NOT re-open apps that are already open): " + " | ".join(parts)
        )


def is_desktop_followup(prompt: str) -> bool:
    """True when `prompt` is a natural Thai/English follow-up action on the active desktop window."""
    clean = " ".join((prompt or "").split())
    if not clean or len(clean) > 180 or _RISKY_FOLLOWUP.search(clean):
        return False
    return bool(
        _ORDINAL_TH.match(clean)
        or _ORDINAL_EN.match(clean)
        or _EDIT_TH.match(clean)
        or _EDIT_EN.match(clean)
        or _NAV_TH.match(clean)
        or _NAV_EN.match(clean)
    )


def followup_command(
    prompt: str,
    *,
    session_active: bool,
    copilot_on: bool = False,
) -> Command | None:
    """Return an agent `Command('agent', prompt)` when a natural follow-up applies to the active window."""
    if not (session_active or copilot_on):
        return None
    clean = " ".join((prompt or "").split())
    if not is_desktop_followup(clean):
        return None
    return Command("agent", clean)
