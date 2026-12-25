"""Point at something on the screen: Fairy draws a glowing ring and a label over a real control or text.

Everything is local. The thing is found by its name through UI Automation in the top window of another program
(never Fairy's own, never a password box, never a window whose title looks secret) and, if that finds nothing, by
reading the text on a picture of the screen. No model is asked, nothing is saved or sent. A weak match is not drawn:
"not found" is an honest answer, a guess is not.

This module has the words that make a command, the matching, the scan and the overlay window that ignores the mouse and
keys. The window (`window.py`) asks the user once before the first use.
"""

import asyncio
import math
import re
import time
from dataclasses import dataclass
from difflib import SequenceMatcher

from PySide6.QtCore import QPointF, QRectF, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .memory import grams
from .translating import target_language

SECONDS = 10  # The rings go away by themselves after this long
THRESHOLD = 0.6  # Below this a match is not drawn
SCAN_ELEMENTS = 600
SCAN_BUDGET = 1.2  # Seconds a slow window is given
CYAN = QColor(61, 224, 255)
INVISIBLE = re.compile("[​-‏⁠﻿]")
KIND_WORDS = {  # The word before a name says what kind of thing it is, which helps a tie
    "ปุ่ม": "button", "ช่อง": "edit", "เมนู": "menu item", "แท็บ": "tab item", "ลิงก์": "hyperlink",
    "ไอคอน": "button", "ตัวเลือก": "check box",
    "button": "button", "menu": "menu item", "tab": "tab item", "link": "hyperlink", "field": "edit",
}  # fmt: skip
KIND = re.compile(
    r"^(?:" + "|".join(sorted(map(re.escape, KIND_WORDS), key=len, reverse=True)) + r")\s*", re.I
)
FILLER = re.compile(r"^(?:คำว่า|ข้อความ|the|a|an)\s*", re.I)
TAIL = re.compile(
    r"\s*(?:ให้(?:ดู)?(?:หน่อย|ที)?|หน่อย|ที|ด้วย|ให้ดู|บน(?:หน้า)?จอ|ในหน้าจอ|please)\s*$", re.I
)

# "ชี้ ..." but not "ชี้แจง", "ชี้แนะ", "ชี้นำ", "ชี้ขาด", "ชี้เป้า"
POINT = re.compile(
    r"^\s*(?:ช่วย)?(?:ชี้(?!แจง|แนะ|นำ|ขาด|เป้า|โทษ|ช่อง)|ไฮไลต์|ไฮไลท์|(?:point (?:to|at)|highlight)\b)\s*"
    r"(?:ให้(?:ดู|หน่อย|ที)\s*)?(?:ที่|ไปที่|ตรง)?\s*(.+?)\s*$",
    re.I,
)
FIND = re.compile(r"^\s*(?:ช่วย)?หา\s*(.+?)\s*(?:บน|ใน)(?:หน้า)?จอ(?:ให้)?(?:หน่อย|ที)?\s*$", re.I)
CLEAR = re.compile(
    r"^\s*(?:ช่วย)?(?:เลิกชี้|หยุดชี้|ล้างไฮไลต์|ล้างไฮไลท์|ปิดไฮไลต์|ปิดไฮไลท์|ปิดวงชี้)(?:\s*(?:หน่อย|ที|ด้วย))?\s*$"
    r"|^\s*(?:clear (?:the )?highlights?|stop pointing)\s*$",
    re.I,
)
OFF = re.compile(
    r"^\s*(?:ปิด(?:ระบบ)?การชี้(?:บน)?(?:หน้า)?จอ|(?:stop|turn off) pointing on (?:the )?screen)\s*$",
    re.I,
)
HOLO = re.compile(
    r"^\s*(?:ช่วย)?(?:เปิด|ขอ)?\s*(?:โหมด)?\s*(?:โฮโลแกรม|ฮอโลแกรม|ไอรอนแมน)\s*(?:หน่อย|ที)?\s*$"
    r"|^\s*(?:open |start )?(?:the )?hologram(?: mode)?\s*$",
    re.I,
)
HOLO_WINDOW = re.compile(
    r"^\s*(?:ช่วย)?(?:ดึง|เอา)\s*(.+?)\s*(?:ขึ้น(?:มา)?(?:ลอย)?(?:ใน)?โฮโลแกรม|มาลอย(?:ใน)?(?:โฮโลแกรม)?)\s*$"
    r"|^\s*(?:float|show)\s+(.+?)\s+in (?:the )?hologram\s*$",
    re.I,
)
VIEW = re.compile(
    r"^\s*(?:ช่วย)?(?:เปิด|ขอ)?\s*(?:มุมมอง|โหมด)\s*(?:ar|เออาร์)\s*(?:หน่อย|ที)?\s*$"
    r"|^\s*(?:open |start )?(?:the )?ar (?:view|mode)\s*$",
    re.I,
)
# "แปลผ่านกล้อง", "เปิดกล้องแปลให้หน่อย", but not "เปิดกล้องแปลก ๆ" (strange) or a question about it
TRANSLATE = re.compile(
    r"^\s*(?:ช่วย|ขอ)?\s*(?:(?:เปิด|ใช้|เอา)?\s*(?:โหมด)?\s*แปล(?!ก(?:\s|ๆ|$|ดี|มาก|จัง))[^\"“”']{0,40}?(?:ผ่าน|ใน|จาก|ด้วย|หน้า|ที่)\s*(?:ภาพ|จอ)?(?:กล้อง|เว็บแคม)"
    r"|(?:เปิด|ใช้|เอา)\s*(?:กล้อง|เว็บแคม)\s*(?:มา|ช่วย)?\s*แปล(?!ก(?:\s|ๆ|$|ดี|มาก|จัง)))"
    r"|^\s*(?:please )?translate\b[^\"“”']{0,40}\b(?:through|with|from|in|using|on) (?:the |my )?(?:camera|webcam)\b",
    re.I,
)
HOW = re.compile(r"ยังไง|อย่างไร|ทำไม|คืออะไร|\b(?:how|why)\b", re.I)
ON_CAMERA = re.compile(
    r"\s*(?:ใน|ผ่าน|จาก|บน)\s*(?:ภาพ)?(?:กล้อง|เว็บแคม)|\s*ในห้อง|\s*in (?:the )?camera|\s*on (?:the )?camera",
    re.I,
)


@dataclass(frozen=True)
class Target:
    """Something findable on the screen, in logical screen pixels (what Qt draws with)."""

    x: float
    y: float
    w: float
    h: float
    name: str
    role: str = ""
    source: str = "ui"  # "ui" (UI Automation) or "ocr" (read from the picture)


def clean_name(text: str) -> str:
    return " ".join(INVISIBLE.sub("", text or "").split()).strip(" \"'“”‘’「」")


def command(text: str) -> tuple[str, str] | None:
    """("screen" | "camera" | "clear" | "view" | "translate", what) for a request to point or to translate what the
    camera sees (`what` is then the language), else None."""
    text = (text or "").strip()
    if len(text) > 120:
        return None
    if TRANSLATE.search(text) and not HOW.search(text):
        return "translate", target_language(text)
    if CLEAR.match(text):
        return "clear", ""
    if OFF.match(text):
        return "off", ""
    if VIEW.match(text):
        return "view", ""
    if HOLO.match(text):
        return "holo", ""
    if floated := HOLO_WINDOW.match(text):
        what = clean_name(floated[1] or floated[2])
        return ("holo_window", what) if what else None
    found = POINT.match(text) or FIND.match(text)
    if not found:
        return None
    what = TAIL.sub("", found[1]).strip()
    kind = "screen"
    if ON_CAMERA.search(what):
        what, kind = ON_CAMERA.sub("", what).strip(), "camera"
    what = clean_name(what)
    return (kind, what) if what else None


def query_parts(query: str) -> tuple[str, str]:
    """(the name to look for, the kind of control the words named or "")."""
    text = clean_name(query)
    text = FILLER.sub("", text)
    role = ""
    if found := KIND.match(text):
        role = KIND_WORDS.get(found[0].strip().lower(), "")
        text = text[found.end() :]
    return clean_name(text), role


def squash(text: str) -> str:
    return "".join(ch for ch in INVISIBLE.sub("", text or "").casefold() if ch.isalnum())


def score(name: str, target: Target, role: str) -> float:
    seen = squash(target.name)
    if not name or not seen:
        return 0.0
    if name == seen:
        value = 1.0
    elif len(name) >= 2 and (name in seen or (len(seen) >= 3 and seen in name)):
        value = 0.75 + 0.2 * min(len(name), len(seen)) / max(len(name), len(seen))
    else:
        a, b = grams(name), grams(seen)
        overlap = len(a & b) / len(a | b) if a | b else 0.0
        value = max(overlap, SequenceMatcher(None, name, seen).ratio() * 0.9)
    if role and target.role == role:
        value += 0.05
    return value


def overlaps(a: Target, b: Target) -> bool:
    width = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
    height = min(a.y + a.h, b.y + b.h) - max(a.y, b.y)
    return width > 0 and height > 0 and width * height > 0.5 * min(a.w * a.h, b.w * b.h)


def match(query: str, targets, limit: int = 3) -> list[Target]:
    """The best targets for the words, strongest first; ones too weak to trust are left out."""
    name, role = query_parts(query)
    name = squash(name)
    ranked = sorted(
        ((score(name, target, role), target.source == "ui", target) for target in targets),
        key=lambda row: (-row[0], not row[1]),
    )
    chosen: list[Target] = []
    for value, _, target in ranked:
        if value < THRESHOLD or len(chosen) >= limit:
            break
        if not any(overlaps(target, other) for other in chosen):
            chosen.append(target)
    return chosen


# -- finding things -----------------------------------------------------------------------------


def scan_ui(
    handle: int, library, clock=time.monotonic, budget: float = SCAN_BUDGET
) -> list[Target]:
    """Named, visible controls of one window through UI Automation, in physical pixels. Password boxes are skipped."""
    root = library.ControlFromHandle(handle)
    found: list[Target] = []
    deadline = clock() + budget

    def walk(control, depth):
        if len(found) >= SCAN_ELEMENTS or depth > 30:
            return
        for child in control.GetChildren():
            if len(found) >= SCAN_ELEMENTS or clock() > deadline:
                return
            if getattr(child, "IsOffscreen", False) or getattr(child, "IsPassword", False):
                continue
            name = clean_name(getattr(child, "Name", ""))
            box = child.BoundingRectangle
            if name and box.right > box.left and box.bottom > box.top:
                role = getattr(child, "ControlTypeName", "").removesuffix("Control")
                found.append(
                    Target(
                        box.left,
                        box.top,
                        box.right - box.left,
                        box.bottom - box.top,
                        name[:80],
                        role_of(role),
                    )
                )
            walk(child, depth + 1)

    walk(root, 0)
    return found


def ocr_language(query: str, languages: list[str]) -> str:
    """Thai words are read with Thai OCR when Windows has it, everything else with English (or what there is)."""
    wanted = "th" if re.search("[฀-๿]", query) else "en"
    for tag in languages:
        if tag.lower().startswith(wanted):
            return tag
    return "en-US" if "en-US" in languages or not languages else languages[0]


def top_window(windows):
    """(window, "") for the top titled window (Fairy's own already left out), or (None, "secret" | "none")."""
    from .agent import SECRET

    for window in windows:
        title = clean_name(window.title)
        if title and not title.startswith("Fairy"):
            return (None, "secret") if SECRET.search(title) else (window, "")
    return None, "none"


def scan_window(handle: int) -> list[Target]:
    """`scan_ui` for a real window; COM has to be started in the thread that calls it."""
    import uiautomation as auto

    with auto.UIAutomationInitializerInThread():
        return scan_ui(handle, auto)


def role_of(type_name: str) -> str:
    return {
        "Button": "button", "Edit": "edit", "CheckBox": "check box", "RadioButton": "radio button",
        "ComboBox": "combo box", "ListItem": "list item", "MenuItem": "menu item", "TabItem": "tab item",
        "Hyperlink": "hyperlink", "TreeItem": "tree item", "Text": "text", "SplitButton": "button",
    }.get(type_name, type_name.lower())  # fmt: skip


def to_logical(targets, convert) -> list[Target]:
    """Physical pixels to the pixels Qt draws in; `convert(x, y)` maps one point (monitors can be scaled)."""
    moved = []
    for t in targets:
        left, top = convert(t.x, t.y)
        right, bottom = convert(t.x + t.w, t.y + t.h)
        moved.append(Target(left, top, right - left, bottom - top, t.name, t.role, t.source))
    return moved


def ocr_targets(lines, scale: float, origin=(0.0, 0.0)) -> list[Target]:
    """Lines of text read from a screen picture as targets; `scale` turns picture pixels into logical ones."""
    return [
        Target(
            origin[0] + line.x * scale,
            origin[1] + line.y * scale,
            line.width * scale,
            line.height * scale,
            line.text,
            "text",
            "ocr",
        )
        for line in lines
        if clean_name(line.text)
    ]


class ArWorker(QThread):
    """Looks for the words off the Qt thread: UI Automation first, then the text on the picture."""

    done = Signal(list, str)  # targets, why none ("" when something was found)

    def __init__(self, query: str, scan, ocr=None, parent=None):
        super().__init__(parent)
        self.query, self.scan, self.ocr = query, scan, ocr

    def run(self) -> None:
        try:
            found = match(self.query, self.scan())
            if not found and self.ocr is not None:
                found = match(self.query, asyncio.run(self.ocr()))
        except Exception as error:  # noqa: BLE001 - a locked window or a missing OCR must end in a plain answer
            self.done.emit([], type(error).__name__)
            return
        self.done.emit(found, "" if found else "none")


# -- the overlay --------------------------------------------------------------------------------


class Overlay(QWidget):
    """A window over one screen that shows rings and labels and lets every click and key through."""

    def __init__(
        self, geometry, targets: list[Target], *, motion: bool = True, seconds: int = SECONDS
    ):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setGeometry(geometry)
        self.origin = geometry.topLeft()
        self.targets, self.motion = targets, motion
        self.started = time.monotonic()
        self.pulse = QTimer(self, interval=33)
        self.pulse.timeout.connect(self.update)
        self.ender = QTimer(self, singleShot=True, interval=seconds * 1000)
        self.ender.timeout.connect(self.close)

    def showEvent(self, event):
        super().showEvent(event)
        self.ender.start()
        if self.motion:
            self.pulse.start()
        try:
            from .ai_cursor import native_flags

            native_flags(self)
        except Exception:  # noqa: BLE001 - the Qt flags are enough when Win32 is not there
            pass

    def hideEvent(self, event):
        self.pulse.stop()
        super().hideEvent(event)

    def phase(self) -> float:
        return 0.5 + 0.5 * math.sin((time.monotonic() - self.started) * 4.2) if self.motion else 0.5

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        phase = self.phase()
        for number, target in enumerate(self.targets, 1):
            box = QRectF(target.x - self.origin.x(), target.y - self.origin.y(), target.w, target.h)
            box = box.adjusted(-6, -6, 6, 6)
            for width, alpha in ((9, 28), (6, 55), (2.6, 235)):
                tone = QColor(CYAN)
                tone.setAlpha(round(alpha * (0.6 + 0.4 * phase)) if width > 3 else alpha)
                painter.setPen(QPen(tone, width + (phase * 2 if width == 9 else 0)))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(box, 10, 10)
            self.label(
                painter, box, target.name if len(self.targets) == 1 else f"{number}  {target.name}"
            )

    def label(self, painter, box: QRectF, text: str) -> None:
        font = QFont("IBM Plex Sans Thai")
        font.setPixelSize(14)
        font.setBold(True)
        painter.setFont(font)
        text = QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, 280)
        width = QFontMetrics(font).horizontalAdvance(text) + 22
        bubble = QRectF(0, 0, width, 28)
        above = box.top() - 38 >= 0
        bubble.moveTo(
            max(4.0, min(box.center().x() - width / 2, self.width() - width - 4)),
            box.top() - 36 if above else box.bottom() + 8,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(10, 18, 30, 225))
        painter.drawRoundedRect(bubble, 14, 14)
        painter.setPen(QPen(QColor(CYAN), 1.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(bubble, 14, 14)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(bubble, int(Qt.AlignmentFlag.AlignCenter), text)
        tip = QPointF(box.center().x(), box.top() - 2 if above else box.bottom() + 2)
        base = QPointF(tip.x(), bubble.bottom() if above else bubble.top())
        painter.setPen(QPen(QColor(CYAN), 1.6))
        painter.drawLine(base, tip)
