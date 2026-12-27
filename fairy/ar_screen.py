"""Point at something on the screen: Fairy draws a glowing ring and a label over a real control or text.

Everything is local. The thing is found by its name through UI Automation in the windows of other programs that can be
seen (never Fairy's own, never a password box, never a window whose title looks secret) and, if that finds nothing, by
reading the text on a picture of the screen. Last, the small text model on this computer may say which of those names is
meant. Nothing is saved or sent. A weak match is not drawn: "not found" is an honest answer, a guess is not.

This module has the words that make a command, the matching, the scan and the overlay window that ignores the mouse and
keys. The window (`window.py`) asks the user once before the first use.
"""

import asyncio
import ctypes
import math
import re
import time
from ctypes import wintypes
from dataclasses import dataclass, replace
from difflib import SequenceMatcher
from types import SimpleNamespace

from PySide6.QtCore import QPointF, QRectF, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .memory import grams
from .translating import target_language
from .uia import _Cached

SECONDS = 10  # The rings go away by themselves after this long
THRESHOLD = 0.6  # Below this a match is not drawn
EQUAL = 0.04  # Only names that fit as well as the best one are drawn beside it
SCAN_ELEMENTS = 3000
WINDOWS = 5  # Read at most, from the top
FEW = 12  # Names. A browser tells its page only some moments after it was first asked
PRESSED = {"button", "edit", "check box", "radio button", "combo box", "list item", "menu item", "tab item", "hyperlink", "tree item"}
SCAN_BUDGET = 1.2  # Seconds a slow window is given
CYAN = QColor(61, 224, 255)
INVISIBLE = re.compile("[​-‏⁠﻿]")
KIND_WORDS = {  # The word before a name says what kind of thing it is, which helps a tie
    "ปุ่ม": "button", "ช่อง": "edit", "เมนู": "menu item", "แท็บ": "tab item", "ลิงก์": "hyperlink",
    "ไอคอน": "button", "ตัวเลือก": "check box",
    "button": "button", "menu": "menu item", "tab": "tab item", "link": "hyperlink", "field": "edit",
    "icon": "button", "box": "edit",
}  # fmt: skip
KIND_AFTER = re.compile(r"\s+(button|menu|tab|link|field|icon|box)$", re.I)  # "the Save button"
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
    source: str = "ui"  # "ui" (UI Automation, in physical pixels until it is drawn) or "ocr" (read from the picture)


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
    if (found := KIND.match(text)) and found.end() < len(text):  # "เมนู" alone is the name itself
        role = KIND_WORDS.get(found[0].strip().lower(), "")
        text = text[found.end() :]
    elif found := KIND_AFTER.search(text):
        role = KIND_WORDS[found[1].lower()]
        text = text[: found.start()]
    return clean_name(text), role


def squash(text: str) -> str:
    return "".join(ch for ch in INVISIBLE.sub("", text or "").casefold() if ch.isalnum())


def meanings(name: str) -> list[tuple[str, float]]:
    """(another name the thing may have on the screen, how much it counts): its English or Thai name, or the Latin words said."""
    from .agent import THAI_UI_MAP
    from .copilot_guide import UI_SYNONYMS

    said = " ".join(name.casefold().split())
    known = dict.fromkeys((*THAI_UI_MAP.get(said, ()), *UI_SYNONYMS.get(said, ())))
    found = [(word, 0.95 - 0.06 * place) for place, word in enumerate(w for w in known if w != said)]
    if re.search("[ก-๙]", said) and (latin := re.findall(r"[a-z0-9][\w .&+/-]*[a-z0-9]", said, re.A)):
        found.append((max(latin, key=len), 0.94))  # "Subscribe ของช่องนี้"
    return found


def within(name: str, seen: str) -> bool:
    """The name stands in the other one, as a whole word where words have ends: no "ปิด" in "เปิด", no "save" in "autosaved".
    But 1440p is in "1440p60 HD"."""
    after = r"(?![^\W\d_])" if name[-1:].isalpha() else r"(?![^\W_])"
    edges = r"(?<!เ){}" if re.search("[ก-๙]", name) else r"(?<![^\W_]){}" + after
    return bool(re.search(edges.format(re.escape(name)), seen))


def score(name: str, target: Target, role: str) -> float:
    said, label = " ".join(name.casefold().split()), " ".join(INVISIBLE.sub("", target.name).casefold().split())
    name, seen = squash(name), squash(target.name)
    if not name or not seen:
        return 0.0
    share = min(len(name), len(seen)) / max(len(name), len(seen))
    if name == seen:
        value = 1.0
    elif len(name) >= 2 and within(said, label):
        value = 0.75 + 0.2 * share
        if re.match(re.escape(said) + r"\s*[(\[]", label):
            value = 0.98  # "Mute (m)": the same name with its key
    elif share >= 0.6 and within(label, said):
        value = 0.75 + 0.2 * share
    elif re.findall(r"\d+", said) != re.findall(r"\d+", label):  # 144p is not a misspelt 1440p
        value = 0.0
    else:
        a, b = grams(name), grams(seen)
        overlap = len(a & b) / len(a | b) if a | b else 0.0
        alike = SequenceMatcher(None, name, seen).ratio()
        # Under that "Save" is as good as "Share", and "ปิด" as "เปิด"
        value = max(overlap, alike * 0.9 if alike >= 0.8 and min(len(name), len(seen)) > 4 else 0.0)
    if value and role and target.role == role:
        value += 0.05
    return value


def overlaps(a: Target, b: Target) -> bool:
    width = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
    height = min(a.y + a.h, b.y + b.h) - max(a.y, b.y)
    return width > 0 and height > 0 and width * height > 0.5 * min(a.w * a.h, b.w * b.h)


def match(query: str, targets, limit: int = 3, near=None) -> list[Target]:
    """The best targets for the words, strongest first; ones too weak to trust or clearly weaker than the best are left out.
    near: a point; of names that fit equally well the closest to it comes first."""
    name, role = query_parts(query)
    names = [(name, 1.0), *meanings(name)]

    def worth(target):
        first = max((score(word, target, role) * counts, -place) for place, (word, counts) in enumerate(names))
        return first[0]

    def away(target):
        return math.dist(near, (target.x + target.w / 2, target.y + target.h / 2)) if near else 0

    ranked = sorted(
        ((worth(target), target) for target in targets),
        key=lambda row: (-row[0], row[1].source != "ui", row[1].role not in PRESSED, away(row[1]), row[1].w * row[1].h),
    )
    if not ranked:
        return []
    best = ranked[0]
    chosen: list[Target] = []
    for value, target in ranked:
        if value < max(THRESHOLD, best[0] - EQUAL) or len(chosen) >= limit:
            break
        if best[1].role in PRESSED and target.role not in PRESSED and target.source == "ui":
            continue  # A heading with the same words as the button
        if not any(overlaps(target, other) for other in chosen):
            chosen.append(narrow(target, name) if target.source == "ocr" else target)
    return chosen


def narrow(line: Target, name: str) -> Target:
    """The part of a line of text where the words stand. shortcut: every letter counts as equally wide."""
    at = line.name.casefold().find(name.casefold())
    if at < 0 or not name:
        return line
    letter = line.w / len(line.name)
    return replace(line, x=line.x + at * letter, w=len(name) * letter)


# -- finding things -----------------------------------------------------------------------------


def scan_ui(
    handle: int, library, clock=time.monotonic, budget: float = SCAN_BUDGET
) -> list[Target]:
    """Named, visible controls of one window through UI Automation, in physical pixels. Password boxes are skipped."""
    try:
        root = _Cached.read(library, handle)  # In one call: 240 names in 0.1 s. One by one it was 130 in 1.2 s
    except Exception:  # noqa: BLE001 - no bulk read here: walk control by control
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
        for _ in range(3):
            if len(found := scan_ui(handle, auto)) >= FEW:
                break
            time.sleep(0.2)
        return found


def window_box(handle: int):
    """(left, top, right, bottom) in physical pixels, or None."""
    rect = wintypes.RECT()
    if not ctypes.windll.user32.GetWindowRect(wintypes.HWND(handle), ctypes.byref(rect)):
        return None
    return rect.left, rect.top, rect.right, rect.bottom


def on_show(targets, box, above) -> list[Target]:
    """The targets a person can see: cut to their window, not under the windows above it, and not nearly the whole window."""
    if box is None:
        return list(targets)
    seen = []
    for t in targets:
        left, top = max(t.x, box[0]), max(t.y, box[1])
        right, bottom = min(t.x + t.w, box[2]), min(t.y + t.h, box[3])
        x, y = (left + right) / 2, (top + bottom) / 2
        if right <= left or bottom <= top or any(b[0] <= x < b[2] and b[1] <= y < b[3] for b in above):
            continue
        if (right - left) * (bottom - top) <= 0.4 * (box[2] - box[0]) * (box[3] - box[1]):
            seen.append(replace(t, x=left, y=top, w=right - left, h=bottom - top))
    return seen


def views(windows):
    """What can be seen of each window from the top, in physical pixels. Secret windows are not read."""
    above = []
    for window in windows[:WINDOWS]:
        box = window_box(window.handle)
        if top_window([window])[0] is not None:
            yield on_show(scan_window(window.handle), box, above)
        if box:
            above.append(box)


def find(query: str, windows) -> tuple[list[Target], list[Target]]:
    """(the targets for the words in the first window from the top that has them, everything that was read)."""
    read: list[Target] = []
    for seen in views(windows):
        if found := match(query, seen):
            return found, read
        read += seen
    return [], read


def aim(name: str, label: str, point, windows, text=None) -> Target | None:
    """The real thing a model means that points at a picture of the main screen, or None. Its text decides, then the control
    under the point, because models miss by some percent. point: physical pixels. text(): lines read from that screen."""
    seen = list(views(windows))
    for words in filter(None, (name, label)):
        for targets in seen:
            if found := match(words, targets, near=point):
                return found[0]
    if name and text and (found := match(name, text(name), near=point)):
        return replace(found[0], source="ui")
    x, y = point
    under = [t for targets in seen for t in targets if t.role in PRESSED and t.x <= x < t.x + t.w and t.y <= y < t.y + t.h]
    return min(under, key=lambda t: t.w * t.h, default=None)


async def meant(query: str, targets) -> list[Target]:
    """What the small text model on this computer takes the words to mean, such as "Subscribe" for สมัครสมาชิก; [] when unsure."""
    from .freefall import picker

    pressed = list({t.name: t for t in reversed(targets) if t.role in PRESSED}.values())[::-1]
    if not pressed or not (model := picker.installed()):
        return []
    marks = {number: SimpleNamespace(name=t.name, row="") for number, t in enumerate(pressed)}
    answer = await picker.pick(model, f"กด “{query}”", [], marks)
    return [pressed[answer[0]]] if answer and answer[1] >= picker.WISH else []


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


def look_closer(query: str, read, lines=None) -> tuple[list[Target], list[Target]]:
    """The second look, when no control has the name: at the text on the picture, then with the small model.
    lines(): the text as targets, or None when no picture may be taken."""
    return (match(query, lines()) if lines else []) or asyncio.run(meant(query, read)), read


def main_screen_text(words: str) -> list[Target]:
    """The lines of text on the main screen in physical pixels, without Fairy's own windows: they repeat what was asked."""
    from PIL import ImageGrab

    from . import apps, screen_ocr

    if not (languages := screen_ocr.available_languages()):
        return []
    shot = ImageGrab.grab().convert("RGBA")
    pixels = shot.tobytes("raw", "BGRA")
    lines = screen_ocr.read(QImage(pixels, *shot.size, QImage.Format.Format_RGB32), ocr_language(words, languages))
    return on_show(ocr_targets(lines, 1.0), (0, 0, *shot.size), apps.own_boxes())


class ArWorker(QThread):
    """Looks for the words off the Qt thread. look(): (targets, everything it read)."""

    done = Signal(list, str)  # targets, why none ("" when something was found)

    def __init__(self, look, parent=None):
        super().__init__(parent)
        self.look = look
        self.read: list[Target] = []

    def run(self) -> None:
        try:
            found, self.read = self.look()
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
