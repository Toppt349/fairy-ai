"""Standalone navigation commands shared by chat and Freefall Drive."""

import os
import re
from pathlib import PureWindowsPath

from . import apps
from .desktop_errors import DesktopError

BROWSERS = frozenset(
    {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "vivaldi.exe", "opera.exe"}
)
EDITORS = frozenset({"notepad.exe", "code.exe", "winword.exe", "excel.exe", "powerpnt.exe"})
EXPLORER = frozenset({"explorer.exe"})
SCOPES = {
    "ctrl+1": BROWSERS,
    "ctrl+9": BROWSERS,
    "alt+d": EXPLORER,
    "ctrl+shift+6": EXPLORER,
    "ctrl+p": frozenset({"code.exe"}),
    "ctrl+home": frozenset({"winword.exe", "notepad.exe"}),
    "ctrl+end": frozenset({"winword.exe", "notepad.exe"}),
    "ctrl+pagedown": frozenset({"excel.exe"}),
    "ctrl+pageup": frozenset({"excel.exe"}),
    "ctrl+0": frozenset({"photoshop.exe"}),
    "f3": frozenset({"blender.exe"}),
    "ctrl+t": BROWSERS,
    "ctrl+w": BROWSERS,
    "ctrl+shift+t": BROWSERS,
    "ctrl+tab": BROWSERS,
    "ctrl+shift+tab": BROWSERS,
    "ctrl+l": BROWSERS,
    "ctrl+f": BROWSERS | EDITORS,
    "ctrl+=": BROWSERS | {"notepad.exe", "code.exe"},  # In Word it is something else
    "ctrl+-": BROWSERS | {"notepad.exe", "code.exe"},
    "ctrl+s": EDITORS,
    "f2": EXPLORER,
    "alt+up": EXPLORER,
}
# Editing, closing and pasting still go through the Drive planner and its safety gates.
NAVIGATION = (SCOPES.keys() - {"ctrl+w", "ctrl+s", "f2"}) | {
    "win+up",
    "win+down",
    "win+left",
    "win+right",
}
PATTERNS = (
    ("ctrl+1", r"ไปแท็บแรก|first browser tab"),
    ("ctrl+9", r"ไปแท็บสุดท้าย|last browser tab"),
    ("alt+d", r"ไปช่องที่อยู่โฟลเดอร์|focus folder address"),
    ("ctrl+shift+6", r"แสดงโฟลเดอร์แบบรายละเอียด|folder details view"),
    ("ctrl+p", r"เปิดช่องค้นหาไฟล์ใน VS Code|quick open in VS Code"),
    ("ctrl+home", r"ไปต้นเอกสาร|go to start of document"),
    ("ctrl+end", r"ไปท้ายเอกสาร|go to end of document"),
    ("ctrl+pagedown", r"ไปชีตถัดไป|next worksheet"),
    ("ctrl+pageup", r"ไปชีตก่อนหน้า|previous worksheet"),
    ("ctrl+0", r"ปรับภาพพอดีจอใน Photoshop|fit image in Photoshop"),
    ("f3", r"ค้นหาคำสั่งใน Blender|search commands in Blender"),
    ("ctrl+shift+t", r"เปิดแท็บที่เพิ่งปิด(?:ไป)?|เปิดแท็บที่ปิดไป|reopen (?:the )?(?:last )?closed tab"),
    ("ctrl+tab", r"(?:ไป|สลับไป)(?:ที่)?แท็บถัดไป|next tab"),
    ("ctrl+shift+tab", r"(?:ไป|สลับไป)(?:ที่)?แท็บก่อนหน้า|previous tab"),
    ("ctrl+l", r"(?:ไป|โฟกัส)(?:ที่)?(?:แถบที่อยู่|ช่องเว็บไซต์)|focus (?:the )?address bar"),
    ("ctrl+f", r"เปิดช่องค้นหาใน(?:หน้านี้|เอกสาร)|find in (?:page|document)"),
    ("ctrl+s", r"บันทึกไฟล์(?:นี้)?|save (?:this |the )?file"),
    ("ctrl+=", r"ซูมเข้า|ขยายตัวหนังสือ|zoom in"),
    ("ctrl+-", r"ซูมออก|ย่อตัวหนังสือ|zoom out"),
    ("f2", r"เปลี่ยนชื่อไฟล์ที่เลือก|rename selected file"),
    ("alt+up", r"ไป(?:ที่)?โฟลเดอร์แม่|go to parent folder"),
    ("win+left", r"จัดหน้าต่างชิดซ้าย|snap window left"),
    ("win+right", r"จัดหน้าต่างชิดขวา|snap window right"),
)
COMMANDS = tuple((keys, re.compile(pattern, re.I)) for keys, pattern in PATTERNS)


def program(hwnd):
    path = apps.process_path(apps.window_pid(hwnd))
    return PureWindowsPath(path).name.casefold() if path else ""


async def face(keys, name=""):
    """Put the program these keys are for in front: the browser named, or the one used last. A typed order leaves Fairy's own
    window there, and the keys were refused.

    A new tab may also come up over another program, but not one with tabs of its own. "This tab" never does."""
    allowed, front = SCOPES.get(keys), apps.foreground()
    if not allowed or not name and (
        program(front) in allowed
        or apps.window_pid(front) != os.getpid() and (keys != "ctrl+t" or program(front) in EDITORS)
    ):
        return
    hwnd = apps.program_window(apps.App(name, "")) if name else next(
        (h for h, (_, path) in apps.app_windows().items() if PureWindowsPath(path).name.casefold() in allowed), None  # Front to back
    )
    if not hwnd or not await apps.bring_front(hwnd):
        raise DesktopError("desktop_no_window")


def check_focus(session, keys):
    """Bind the same HWND that Host.check rechecks immediately before dispatch."""
    hwnd = apps.foreground()
    if not hwnd or session.target not in (None, hwnd):
        raise DesktopError("desktop_target")
    session.target = hwnd
    if allowed := SCOPES.get(keys):
        if program(hwnd) not in allowed:
            raise DesktopError("desktop_target")
    session.check()
