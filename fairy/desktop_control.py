"""Authorized, deterministic Windows actions over a local MCP stdio session."""

import asyncio
import base64
import binascii
import ctypes
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from contextlib import asynccontextmanager, suppress
from ctypes import wintypes
from dataclasses import dataclass, field
from logging.handlers import RotatingFileHandler
from pathlib import Path
from urllib.parse import quote_plus

from . import paths, play_media, sysfast, tolerant
from .apps import BROWSERS, App, installed, key, known, resolve, search_url, words
from .apps import launch as launch_app
from .research import public_url

LOG = logging.getLogger(__name__)
SESSION_IDLE_SECONDS = 120
# Windows-MCP asks "AI is about to take control" with a countdown before each control period.
# Fairy already has its own permission switch, so this extra prompt is off unless Settings turns it on.
CONSENT_COUNTDOWN = 0
# Shown on Windows-MCP's banner as the key that stops control; Fairy owns the key itself.
STOP_KEYS = ""
TOOLS = {
    "App",
    "Click",
    "ControlStatus",
    "Move",
    "Screenshot",
    "Scroll",
    "Shortcut",
    "Snapshot",
    "Type",
    "WaitFor",
}
LEAD = re.compile(
    r"^(?:(?:fairy|แฟรี่|แฟรี|แฟร์รี่|เฟรี่)ๆ*[,\s]*)?"
    r"(?:(?:ช่วย|ชวย|ช้วย|ขอ|please|can you|could you)\s*)?",
    re.I,
)
APP_VERB = re.compile(
    r"^(?:(?P<switch>สลับไป(?:ที่)?|switch\s+to)(?:\s*(?:หน้าต่าง|โปรแกรม|แอป|แอพ))?|"
    r"(?:กด\s*)?(?:เปิด|รัน)(?P<thai_app>\s*(?:โปรแกรม|แอปพลิเคชัน|แอป|แอพ))?|"
    r"(?:open|launch|start|run)(?P<app>\s+(?:the\s+)?(?:app|program|application))?\b)\s*(?:ให้\s*)?",
    re.I,
)
FOLLOW_UP = re.compile(
    r"\s*,?\s*(?:แล้ว|และ|(?:and\s+)?then\b|and\b)?\s*"
    r"(?:(?P<type>พิมพ์|type\b)|(?P<search>ค้นหา|ค้น|search(?:\s+for)?\b|google\b))\s*"
    r"(?:คำว่า|ข้อความ(?:ว่า)?|ว่า|for\b)?\s*",
    re.I,
)
# "... แล้วเปิด Notepad พิมพ์ ...": more steps follow, so the tail is not just the text to type or search for
MORE_STEPS = re.compile(
    r"(?:แล้วก็|แล้ว|จากนั้น|หลังจากนั้น|ต่อจากนั้น|และ|,|(?:and )?then\b|after that\b|and\b)\s*"
    r"(?:เปิด|กด|คลิก|พิมพ์|ไปที่|ไป|เลือก|อ่าน|ดู|สลับ|เลื่อน|บันทึก|คัดลอก|วาง|ปิด|ลาก|ค้นหา|"
    r"(?:open|click|press|type|go|select|read|switch|scroll|save|copy|paste|close|drag|search)\b)",
    re.I,
)
POLITE = re.compile(
    r"(?:\s*(?:ให้(?:หน่อย|ที|ด้วย)?|หน่อย|หนอย|ที|ด้วย|เลย|ได้(?:ไหม|มั้ย|ป่าว|เปล่า)|please|for me|"
    r"ครับผม|คร้าบ|ค้าบ|คับ|ครับ|ค่ะ|ค่า|คร่า|คะ|ค้า|นะ|น้า|จ้า|จ้ะ|จ๊ะ|สิ|ซิ|ดิ|เถอะ|เถิด|[.!?。？]))+$",
    re.I,
)
SHORTCUT_END = re.compile(r"(?:\s*(?:หน่อย|ครับผม|ครับ|ค่ะ|คะ|นะ)|\s+please|[.!。])+$", re.I)
SHORTCUT_LEAD = re.compile(
    r"^(?:(?:fairy\b|แฟรี่|แฟรี|แฟร์รี่|เฟรี่)[,\s]*)?"
    r"(?:(?:ช่วย|please\b)\s*)?",
    re.I,
)
CLICK_COMMAND = re.compile(
    r"^(?:คลิก(?:ที่)?\s*(?:ปุ่ม)?|click\s+(?:the\s+)?(?:button\s+)?)\s*(.+)$", re.I
)
SCROLL_COMMAND = re.compile(
    r"^(?:เลื่อน(?:หน้าจอ|หน้า)?\s*(ขึ้น|ลง)|scroll\s+(up|down))\s*(\d{1,2})?$", re.I
)
SCREEN_COMMAND = re.compile(
    r"^(?:หน้าจอตอนนี้(?:มีอะไร)?|(?:อ่าน|ดู)หน้าจอ(?:ตอนนี้)?|what(?:'s| is) on (?:my|the) screen|read (?:my|the) screen)[?？]?$",
    re.I,
)
SCREENSHOT_COMMAND = re.compile(
    r"^(?:แคป(?:หน้าจอ|จอ)?|จับภาพ(?:หน้าจอ|จอ)|ถ่าย(?:รูป|ภาพ)?(?:หน้าจอ|จอ)|สกรีนช็อต|(?:take )?(?:a )?screenshot)[.!]?$",
    re.I,
)
STATUS_COMMAND = re.compile(
    r"^(?:สถานะ(?:การ)?ควบคุม\s*(?:windows|หน้าจอ|เครื่อง|คอม(?:พิวเตอร์)?)|"
    r"(?:มีเครื่องมือ)?ควบคุม(?:หน้าจอ|เครื่อง|คอม(?:พิวเตอร์)?)(?:ได้ไหม|ได้มั้ย|ไหม|มั้ย)?|"
    r"windows control status|can you control (?:my |the )?(?:screen|computer|desktop))$",
    re.I,
)
RESIZE_COMMAND = re.compile(
    r"^(?:ปรับขนาด(?:หน้าต่าง)?|resize\s+)\s*(.+?)\s+(\d{3,4})\s*[x×]\s*(\d{3,4})$", re.I
)
MOVE_COMMAND = re.compile(
    r"^(?:เลื่อนเมาส์ไป|move (?:the )?mouse to)\s*\(?(-?\d{1,4})\s*,\s*(-?\d{1,4})\)?$", re.I
)
DRAG_COMMAND = re.compile(
    r"^(?:ลากเมาส์จาก|drag from)\s*\(?(-?\d{1,4})\s*,\s*(-?\d{1,4})\)?\s*(?:ไป|to)\s*\(?(-?\d{1,4})\s*,\s*(-?\d{1,4})\)?$",
    re.I,
)
DESKTOP_INTENT = re.compile(
    r"^(?:เปิด(?:โปรแกรม|แอป)|คลิก|พิมพ์(?:ลง|ใน|ข้อความ)|เลื่อน(?:หน้าจอ|เมาส์|ขึ้น|ลง)|"
    r"ลาก(?:เมาส์|ไฟล์)|(?:ปรับขนาด|ย้าย)หน้าต่าง|สลับไป|(?:อ่าน|ดู)หน้าจอ|"
    r"open (?:the )?app|launch (?!(?:date|day|time|event|party|week|plan|price|news|trailer)\b)|click |type .+\b(?:in|into)\b|scroll |drag |"
    r"switch to |resize |move (?:the )?(?:window|mouse)\b)",
    re.I,
)
SAFE_BUTTONS = {"edit", "view", "help", "file", "แก้ไข", "มุมมอง", "วิธีใช้", "ไฟล์"}
EDITOR_NAMES = {"text editor", "ตัวแก้ไขข้อความ"}
WEBSITES = {
    key(alias): (name, url)
    for name, url, aliases in (
        ("YouTube", "https://www.youtube.com/", ("YouTube", "youtube.com", "ยูทูป", "ยูทูบ", "ยูทู้บ")),
        ("Google", "https://www.google.com/", ("Google", "google.com", "กูเกิล", "กูเกิ้ล")),
        ("Gmail", "https://mail.google.com/", ("Gmail", "จีเมล")),
        ("Google Maps", "https://maps.google.com/", ("Google Maps", "กูเกิลแมป", "กูเกิลแมพ")),
        ("GitHub", "https://github.com/", ("GitHub", "github.com", "กิตฮับ", "กิทฮับ")),
    )
    for alias in aliases
}


@dataclass(frozen=True)
class Command:
    action: str
    target: str = ""
    value: str | tuple = ""
    # The Start menu AppUserModelID the target was resolved to; not part of what was asked.
    app_id: str = field(default="", compare=False)

    @property
    def opens_app(self):
        """Opening an app or website needs only launch permission."""
        return self.action in {"search", "website", "play"} or (self.action == "launch" and not self.value)

    @property
    def uses_browser(self):
        return self.action in {"website", "play"} or self.target.casefold() in BROWSERS


CONTROL_VERB = re.compile(
    r"^(?:กด|คลิก|แตะ|พิมพ์|ค้นหา|ไปที่|ไป|เข้า|เปิด|ปิด|เลือก|เลื่อน|ลาก|ย่อ|ขยาย|ปรับ|เพิ่ม|ลด|เล่น|หยุด|ดู|หา|สร้าง|บันทึก|ข้าม|ซูม|รีเฟรช|แคป|"
    r"(?:open|go to|click|press|tap|type|search|play|pause|close|select|scroll|find|turn|set|watch|"
    r"visit|navigate|download|install)\b)\s*",
    re.I,
)
STRONG_VERB = re.compile(
    r"^(?:กด|คลิก|แตะ|ไปที่|ไป|เข้า|เปิด|ปิด|"
    r"(?:open|go to|click|press|tap|close|visit|navigate)\b)",
    re.I,
)
EXPLICIT_CONTROL = re.compile(
    r"^(?:คุม|ควบคุม)(?:หน้าจอ|จอ|คอม(?:พิวเตอร์)?|เครื่อง)\s*[:：,]?\s*(.+)$|"
    r"^(?:control (?:my |the )?(?:screen|computer|pc)[:,]?\s*)(.+)$",
    re.I,
)
UI_NOUN = re.compile(
    r"ปุ่ม|ช่อง|แท็บ|เมนู|หน้าต่าง|หน้าจอ|ไฟล์|โฟลเดอร์|เสียง|แอป|โปรแกรม|เว็บ|ลิงก์|ลิงค์|วิดีโอ|คลิป|เพลง|"
    r"ยูทูบ|ยูทูป|กูเกิล|เฟซบุ๊ก|เฟซบุก|แชต|แชท|โน้ต|วอลลุ่ม|ตั้งค่า|"
    r"\b(?:tab|button|window|file|folder|volume|app|program|site|website|link|video|youtube|google|"
    r"chrome|screen|menu|page|settings|music|song)\b",
    re.I,
)
QUESTION = re.compile(
    r"ทำไม|ยังไง|อย่างไร|คืออะไร|แปลว่า|"
    r"\b(?:how (?:do|to|can)|what is|why|meaning)\b",
    re.I,
)


REQUEST_MARK = re.compile(
    r"ช่วย|ขอ|อยาก|หน่อย|ให้(?:ที|หน่อย|ฉัน|ผม|เรา)|ด้วย|ได้ไหม|ได้มั้ย|ทีนะ|"
    r"\bplease\b|\b(?:can|could|would) you\b|\bi (?:want|need|would like)\b|\bhelp me\b|\blet'?s\b",
    re.I,
)
ACTION_WORD = re.compile(
    r"เปิด|ปิด|เล่น|ฟัง|ดู|ค้นหา|หา|ไป|เข้า|พิมพ์|กด|คลิก|เลื่อน|ปรับ|เพิ่ม|ลด|ย่อ|ขยาย|สลับ|ย้าย|ลาก|"
    r"ดาวน์โหลด|เปลี่ยน|บันทึก|ข้าม|ถ่ายหน้าจอ|แคป|สร้าง|ซูม|รีเฟรช|สว่าง|มืด|"
    r"\b(?:open|play|search|find|go|click|type|close|watch|listen|download|turn|set|switch|move|"
    r"minimize|maximize|scroll|change|save|skip|refresh|zoom|create)\b",
    re.I,
)


def looks_like_request(text):
    """A short message that might ask for something to be done on the PC.

    It is only a cheap filter. Whether it really is such a request is decided by the chat model,
    so wording nobody listed ("อยากฟังเพลงเศร้า ๆ หน่อย") is still understood from context.
    """
    if len(text) > 900 or QUESTION.search(text):
        return False
    return bool(
        CONTROL_VERB.match(text) or (REQUEST_MARK.search(text) and ACTION_WORD.search(text))
    )


# Short words that continue the last turn ("again", "the second one", "go on"): the model decides, with the chat as context.
CONTINUES = re.compile(
    r"^(?:ทำต่อ|ต่อเลย|ต่อไป|อีกที|อีกครั้ง|ลองใหม่|ลองอีก|เอาอัน|อันที่|อันนั้น|อันนี้|ถัดไป|ก่อนหน้า|ย้อนกลับ|"
    r"ข้าม|ปิดอันนั้น|เลือกอัน|(?:do it |try )?again\b|go on\b|continue\b|next one\b|the (?:first|second|third) one\b)",
    re.I,
)


def continues_control(text):
    return len(text.strip()) <= 80 and bool(CONTINUES.match(LEAD.sub("", text.strip()).strip()))


BROWSE = re.compile(
    r"(?:ใน|ด้วย|ผ่าน|ใช้)\s*(?:เบราว์เซอร์|เบราเซอร์|บราวเซอร์|browser)\s*(?:ของ\s*)?(?:fairy|แฟรี่|เธอ|ตัวเอง)|"
    r"\b(?:in|with|using)\s+(?:your|fairy'?s?)\s+(?:own\s+)?browser",
    re.I,
)


def browse_goal(text):
    """The job when the user asks for it in Fairy's own browser, else None."""
    return text.strip() if BROWSE.search(text) and not QUESTION.search(text) else None


def agent_goal(text, apps):
    """A free-form request to operate the screen, or None for ordinary conversation."""
    if match := EXPLICIT_CONTROL.match(text):
        return (match[1] or match[2]).strip() or None
    if QUESTION.search(text) or not CONTROL_VERB.match(text):
        return None
    if UI_NOUN.search(text):
        return text
    # A named app or website counts as a target only after a clear "operate it" verb, so
    # "ดู API ของ Python" or "set up python" stay ordinary conversation.
    if not STRONG_VERB.match(text):
        return None
    for word in {w for w in words(text) if len(w) > 2}:
        if WEBSITES.get(key(word)) or resolve(word, apps)[0]:
            return text
    return None


def website_command(text, aliases=None):
    verb = APP_VERB.match(text)
    if not verb or verb["switch"] or verb["thai_app"] or verb["app"]:
        return None
    destination = text[verb.end() :].strip()
    destination = re.sub(r"^(?:เว็บไซต์|เว็บ|(?:website|site)\s+)\s*", "", destination, flags=re.I)
    original = POLITE.sub("", destination).strip()
    name = tolerant.alias_value(original, aliases)
    link = name if name != original else destination
    if re.match(r"^[a-z][a-z0-9+.-]*:", link, re.I):
        url = public_url(link)
        return Command("website", url.host, str(url)) if url else Command("unsupported")
    if shortcut := WEBSITES.get(key(name)):
        return Command("website", *shortcut)
    for part in FOLLOW_UP.finditer(destination):
        if part.start() == 0 or not part["search"]:
            continue
        name = destination[: part.start()].strip()
        shortcut = WEBSITES.get(key(tolerant.alias_value(name, aliases)))
        query = POLITE.sub("", destination[part.end() :]).strip()
        if shortcut and shortcut[0] == "YouTube" and 0 < len(query) <= 300:
            return Command(
                "website", "YouTube", shortcut[1] + "results?search_query=" + quote_plus(query)
            )
    return None


def find_app(name, apps, aliases=None):
    """Resolve a spoken app name, trying it as said and without trailing polite words."""
    alternatives = []
    for candidate in dict.fromkeys((name.strip(), POLITE.sub("", name).strip())):
        candidate = tolerant.alias_value(candidate, aliases)
        app, others = resolve(candidate, apps)
        if app:
            return app, []
        alternatives = alternatives or others
    return None, alternatives


def app_command(text, apps, aliases=None):
    verb = APP_VERB.match(text)
    if not verb or not (rest := text[verb.end() :].strip()):
        return None
    explicit = bool(verb["thai_app"] or verb["app"])
    splits = [(rest, None, "")]
    splits += [
        (rest[: part.start()], "type" if part["type"] else "search", rest[part.end() :])
        for part in FOLLOW_UP.finditer(rest)
        if part.start() > 0
    ]
    alternatives = []
    for target, kind, value in splits:
        app, others = find_app(target, apps, aliases)
        if app is None and verb["thai_app"] and kind is None:
            # "เปิดโปรแกรมวาดรูป": the word after "โปรแกรม" may be part of the app's own name.
            app, _ = find_app("โปรแกรม" + target, apps, aliases)
        alternatives = alternatives or others
        if app is None:
            continue
        if verb["switch"]:
            return None if kind else Command("switch", app.name, app_id=app.app_id)
        if kind is None:
            return Command("launch", app.name, app_id=app.app_id)
        if kind and MORE_STEPS.search(value):
            return Command("agent", text)  # A job with several steps, not a text to type or a query
        if kind == "type":
            if app.name.casefold() != "notepad" or not value or len(value) > 1000:
                return Command("unsupported")
            return Command("launch", app.name, value, app_id=app.app_id)
        query = POLITE.sub("", value).strip()
        if not query or len(query) > 300:
            return Command("unsupported")
        return Command("search", app.name, query, app_id=app.app_id)
    name = POLITE.sub("", splits[0][0] if len(splits) == 1 else splits[1][0]).strip()
    if alternatives:
        return Command("choose", name, tuple(alternatives))
    if name and (explicit or known(name)):
        return Command("missing", name)
    return None


# Actions that are clear commands, so a corrected reading of a slip may replace a doubtful one.
CONFIDENT = {
    "launch",
    "switch",
    "search",
    "website",
    "play",
    "screen",
    "screenshot",
    "status",
    "scroll",
    "click",
    "resize",
    "move",
    "drag",
}
SLIP_VERBS = ("เปิด", "สลับไป", "รัน", "open", "launch", "start", "switch")


CLOSE_APP = re.compile(r"^(?:กด\s*)?ปิด\s*(?:โปรแกรม|แอปพลิเคชัน|แอป|แอพ)?\s*(?P<name>.+)$")


def command(text, apps=None, *, aliases=None):
    """The plan for a request. A request with a typing or hearing slip is tried again corrected."""
    plan = _command(text, apps, aliases)
    if plan is not None and plan.action in CONFIDENT:
        return plan
    for variant in tolerant.variants(LEAD.sub("", text.strip()).strip(), SLIP_VERBS):
        better = _command(variant, apps, aliases)
        if better is not None and better.action in CONFIDENT:
            return better
    return plan


def taught_phrase(text: str, aliases) -> str:
    """Expand a taught command only when the whole phrase or its polite form matches."""
    if not aliases:
        return text
    exact = tolerant.alias_value(text, aliases)
    if exact != text:
        return exact
    bare = SHORTCUT_END.sub("", SHORTCUT_LEAD.sub("", text.strip())).strip()
    corrected = tolerant.alias_value(bare, aliases)
    return corrected if corrected != bare else text


def _command(text, apps=None, aliases=None):
    text = LEAD.sub("", text.strip()).strip()
    if plan := website_command(text, aliases):
        return plan
    if not sysfast.media_request(POLITE.sub("", text)) and (name := play_media.wanted(POLITE.sub("", text))):
        return Command("play", name)
    if APP_VERB.match(text) and not QUESTION.search(text):
        plan = app_command(text, installed.get() if apps is None else apps, aliases)
        if plan is not None:
            return plan
    if media := sysfast.media_request(POLITE.sub("", text)):
        return Command("media", media[0], (media[1],))
    if volume := sysfast.volume_request(POLITE.sub("", text)):
        return Command("volume", volume[0], (volume[1],))
    if sysfast.asks_selected_file(POLITE.sub("", text)):
        return Command("filepath")
    if SCREEN_COMMAND.fullmatch(POLITE.sub("", text)):
        return Command("screen")
    if SCREENSHOT_COMMAND.fullmatch(POLITE.sub("", text)):
        return Command("screenshot")
    if STATUS_COMMAND.fullmatch(POLITE.sub("", text)):
        return Command("status")
    if match := SCROLL_COMMAND.fullmatch(text):
        thai, english, count = match.groups()
        return Command(
            "scroll",
            "up" if thai == "ขึ้น" or english == "up" else "down",
            (min(8, int(count or 1)),),
        )
    if match := RESIZE_COMMAND.fullmatch(text):
        name, width, height = match.groups()
        app, _ = find_app(name, installed.get() if apps is None else apps, aliases)
        if app is None:
            return Command("unsupported")
        return Command("resize", app.name, (min(3840, int(width)), min(2160, int(height))))
    if match := MOVE_COMMAND.fullmatch(text):
        return Command("move", value=tuple(map(int, match.groups())))
    if match := DRAG_COMMAND.fullmatch(text):
        return Command("drag", value=tuple(map(int, match.groups())))
    if match := CLICK_COMMAND.fullmatch(text):
        target = match[1].strip("'\"“” ")
        label = tolerant.alias_value(target, aliases).casefold()
        return Command("click", label) if label in SAFE_BUTTONS else Command("agent", text)
    if goal := agent_goal(text, installed.get() if apps is None else apps):
        return Command("agent", goal)
    if (wanted := CLOSE_APP.match(POLITE.sub("", text))) and find_app(
        wanted["name"], installed.get() if apps is None else apps, aliases
    )[0]:
        return Command("agent", text)  # Closing a named app is always a job for the PC
    if DESKTOP_INTENT.search(text) and not QUESTION.search(text):
        return Command("agent", text)
    if looks_like_request(text):
        return Command("maybe", text)
    return None


class DesktopError(Exception):
    def __init__(self, reason, value=""):
        self.reason = reason
        self.value = value


async def start_menu_names():
    # Windows-MCP picks a launch target by fuzzy name, so Fairy first requires an exact entry.
    process = await asyncio.create_subprocess_exec(
        "powershell.exe",
        "-NoProfile",
        "-NonInteractive",
        "-Command",
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ForEach-Object Name",
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    try:
        async with asyncio.timeout(15):
            output, _ = await process.communicate()
    finally:
        if process.returncode is None:
            with suppress(ProcessLookupError):
                process.kill()
            await process.wait()
    return {line.strip().casefold() for line in output.decode("utf-8", "replace").splitlines()}


NOTEPAD_PROBE = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
Add-Type -Namespace FairyProbe -Name User32 -MemberDefinition '[DllImport("user32.dll")] public static extern System.IntPtr GetForegroundWindow();'
$A = [System.Windows.Automation.AutomationElement]
$scope = [System.Windows.Automation.TreeScope]::Descendants
$kind = [System.Windows.Automation.ControlType]
$window = $A::FromHandle([IntPtr]HANDLE)
$tabs = $window.FindAll($scope, (New-Object System.Windows.Automation.PropertyCondition($A::ControlTypeProperty, $kind::TabItem)))
$documents = $window.FindAll($scope, (New-Object System.Windows.Automation.PropertyCondition($A::ControlTypeProperty, $kind::Document)))
$texts = [System.Collections.Generic.List[string]]::new()
foreach ($document in $documents) {
    $texts.Add($document.GetCurrentPattern([System.Windows.Automation.TextPattern]::Pattern).DocumentRange.GetText(4096))
}
ConvertTo-Json -Compress -InputObject @{
    process = (Get-Process -Id $window.Current.ProcessId).ProcessName
    foreground = ([FairyProbe.User32]::GetForegroundWindow().ToInt64() -eq HANDLE)
    tabs = $tabs.Count
    texts = $texts.ToArray()
}
"""


async def notepad_state(handle):
    # Read the editor through UI Automation, independently of Windows-MCP and of the model.
    script = NOTEPAD_PROBE.replace("HANDLE", str(int(handle)))
    process = await asyncio.create_subprocess_exec(
        "powershell.exe",
        "-NoProfile",
        "-NonInteractive",
        "-EncodedCommand",
        base64.b64encode(script.encode("utf-16-le")).decode("ascii"),
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    try:
        async with asyncio.timeout(10):
            output, _ = await process.communicate()
    finally:
        if process.returncode is None:
            with suppress(ProcessLookupError):
                process.kill()
            await process.wait()
    state = json.loads(output.decode("utf-8"))
    texts = state["texts"]
    if isinstance(texts, str):
        texts = [texts]
    return {
        "notepad": state["process"].casefold() == "notepad",
        "foreground": state["foreground"] is True,
        "tabs": int(state["tabs"]),
        "texts": [text.rstrip("\r\n") for text in texts],
    }


def bundled_python():
    """The Python with Windows-MCP that the installed or portable program carries beside itself, or None."""
    python = Path(sys.executable).parent.parent / "mcp" / "python.exe"  # <folder>\runtime\python(w).exe
    return python if python.is_file() else None


def launcher():
    if python := bundled_python():
        return str(python)
    if path := shutil.which("windows-mcp.exe"):
        return path
    path = Path.home() / ".local" / "bin" / "windows-mcp.exe"
    return str(path) if path.is_file() else None


CONTROL_MARK = "[[CONTROL:"


def model_capabilities(*, control, launch, marker=False):
    """What the chat model is told about Fairy's real tools. `marker`: the model may start screen control itself."""
    app_access = "allowed" if control or launch else "requires user permission"
    input_access = (
        "disabled in Fairy settings"
        if not control
        else "enabled in Fairy settings; Windows-MCP is installed and checks live control before acting"
        if launcher()
        else "enabled in Fairy settings; Windows-MCP installation was not found"
    )
    if marker:
        act = (
            "If the user clearly wants something DONE on this PC and Fairy has not already started it (for example "
            "the request needs several steps, or is worded unusually, or continues the earlier turns), reply with "
            f"exactly one line and nothing else: {CONTROL_MARK} <the complete goal in the user's own language, with "
            "any details from earlier turns>]]. Fairy then does it step by step and reports the real result. "
            "Never use it for questions, explanations, advice or code help."
        )
    elif control:
        act = (
            "If the user wants something done on the PC and you are answering in chat, tell them to type "
            "«คุมจอ: <what to do>» (the current model is online, so Fairy asks that they confirm it)."
        )
    else:
        act = (
            "Screen control is turned off: if the user wants something done on the PC, tell them to turn on "
            "«ควบคุมหน้าจอ» in Settings."
        )
    return (
        f"Runtime desktop configuration. Opening installed apps: {app_access}. "
        f"Windows-MCP input, screen capture and inspection: {input_access}. "
        "FAIRY HAS REAL TOOLS, run by Fairy outside this chat model (you do not call them yourself, but they exist; "
        "never say you have no tools or cannot control the PC): "
        "(1) Screen control: opening or closing apps and websites, searching or playing on YouTube, clicking, typing, "
        "scrolling, switching windows, volume and settings, as a step-by-step controller (up to 40 steps) that checks "
        "the screen after each step and tries another way when one fails. "
        "(2) Web search over Bing, DuckDuckGo, Wikipedia, Stack Overflow, GitHub and OpenAlex, with sources kept; "
        "the user allows it once. "
        "(3) Camera, after the user's permission and with a visible indicator: opening it, counting fingers, "
        "gestures, people in view, objects in view and what the user is holding. "
        "(4) Reading the screen: «ดูหน้าจอ» attaches a screenshot. "
        f"{act} "
        "If the user asks about capability, describe these functions and limits briefly. "
        "For an ambiguous desktop request, ask for the exact app or action. Never claim an action "
        "was executed unless Fairy reports the result. To check the live connection, the user can ask "
        "«สถานะควบคุมหน้าจอ»."
    )


def start_tool_log():
    if LOG.handlers or not (os.environ.get("LOCALAPPDATA") or paths.portable_root()):
        return
    try:
        folder = paths.data_dir()
        folder.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            folder / "windows-control.log", maxBytes=64_000, backupCount=1, encoding="utf-8"
        )
    except OSError:
        return
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    LOG.addHandler(handler)
    LOG.setLevel(logging.INFO)
    LOG.propagate = False


def matches(value, schema):
    if "anyOf" in schema:
        return any(matches(value, item) for item in schema["anyOf"])
    if "enum" in schema and value not in schema["enum"]:
        return False
    kind = schema.get("type")
    if kind == "array":
        return isinstance(value, list) and all(matches(item, schema["items"]) for item in value)
    types = {
        "string": (str,),
        "integer": (int,),
        "boolean": (bool,),
        "number": (int, float),
        "null": (type(None),),
    }
    return type(value) in types.get(kind, ())


class MCP:
    def __init__(self, process):
        self.process = process
        self.job = None
        self.sequence = 0
        self.tools = {}

    async def send(self, method, params=None, response=True, *, timeout=12):
        self.sequence += 1
        packet = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            packet["params"] = params
        if response:
            packet["id"] = self.sequence
        self.process.stdin.write((json.dumps(packet, ensure_ascii=False) + "\n").encode("utf-8"))
        await self.process.stdin.drain()
        if not response:
            return None
        async with asyncio.timeout(timeout):
            while line := await self.process.stdout.readline():
                incoming = json.loads(line)
                if incoming.get("id") == self.sequence:
                    if "error" in incoming:
                        raise DesktopError("desktop_tool_error")
                    return incoming["result"]
                if "id" in incoming and "method" in incoming:
                    reply = {
                        "jsonrpc": "2.0",
                        "id": incoming["id"],
                        "error": {"code": -32601, "message": "Unsupported client method"},
                    }
                    self.process.stdin.write((json.dumps(reply) + "\n").encode())
                    await self.process.stdin.drain()
        raise DesktopError("desktop_missing")

    async def initialize(self):
        hello = await self.send(
            "initialize",
            {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "Fairy AI", "version": "0.1"},
            },
        )
        if hello["serverInfo"]["name"].lower() != "windows-mcp" or hello["protocolVersion"] not in {
            "2025-11-25",
            "2025-06-18",
            "2025-03-26",
            "2024-11-05",
        }:
            raise DesktopError("desktop_missing")
        await self.send("notifications/initialized", response=False)
        cursor = None
        for _ in range(3):
            page = await self.send("tools/list", {"cursor": cursor} if cursor else {})
            for tool in page["tools"]:
                if tool["name"] in TOOLS and tool["inputSchema"].get("type") == "object":
                    self.tools[tool["name"]] = tool["inputSchema"]
            cursor = page.get("nextCursor")
            if not cursor:
                return

    async def call(self, tool, **arguments):
        schema = self.tools.get(tool)
        if not schema:
            raise DesktopError("desktop_capability")
        properties = schema.get("properties", {})
        if not set(schema.get("required", ())) <= arguments.keys() or any(
            key not in properties or not matches(value, properties[key])
            for key, value in arguments.items()
        ):
            raise DesktopError("desktop_capability")
        timeout = 28 if tool == "App" and arguments.get("mode") == "launch" else 12
        began = time.monotonic()
        result = await self.send(
            "tools/call", {"name": tool, "arguments": arguments}, timeout=timeout
        )
        failed = bool(result.get("isError"))
        took = time.monotonic() - began
        LOG.info("Windows-MCP %s %s in %.2fs", tool, "error" if failed else "returned", took)
        if failed:
            error = control_error(result)
            if error.reason == "desktop_tool_error":
                # Keep the server's own explanation for the log and for the agent to read.
                error.value = text_content(result).strip()[:300]
                LOG.info("Windows-MCP %s said: %s", tool, error.value.replace("\n", " "))
            raise error
        return result

    async def status(self, *, launching=False):
        result = await self.call("ControlStatus")
        state = result.get("structuredContent")
        if not isinstance(state, dict):
            state = json.loads(text_content(result))
        allowed = state.get("state") in {"ready", "ai"} or (
            launching and state.get("policy") == "relaxed" and state.get("state") == "user"
        )
        if not state.get("enabled"):
            raise DesktopError("desktop_mcp_disabled")
        if not allowed:
            if state.get("state") in {"user", "takeover_pending"}:
                wait = state.get("wait_seconds")
                raise ControlError(
                    "desktop_takeover",
                    waiting_for_idle=state.get("state") == "user"
                    and isinstance(wait, (float, int))
                    and 0 < wait <= 12,
                )
            raise ControlError("desktop_control_interrupted")


class ControlError(DesktopError):
    def __init__(self, reason, *, idle_preempted=False, waiting_for_idle=False):
        super().__init__(reason)
        self.idle_preempted = idle_preempted
        self.waiting_for_idle = waiting_for_idle


def control_error(result):
    try:
        error = json.loads(text_content(result))
    except (ValueError, TypeError):
        return DesktopError("desktop_tool_error")
    if not isinstance(error, dict):
        return DesktopError("desktop_tool_error")
    code = error.get("code")
    status = error.get("status")
    if not isinstance(status, dict):
        status = {}
    if code in ("USER_CONTROL", "TAKEOVER_PENDING", "PHYSICAL_INPUT_HELD") or status.get(
        "state"
    ) in ("user", "takeover_pending"):
        return ControlError("desktop_takeover")
    if code == "CONTROL_PREEMPTED":
        return ControlError(
            "desktop_control_interrupted",
            idle_preempted=status.get("state") == "ai" and status.get("executed_steps") == 0,
        )
    if code == "CONTROL_UNAVAILABLE":
        return ControlError("desktop_control_interrupted")
    return DesktopError("desktop_tool_error")


async def initial_control(mcp, notify, *, wait):
    try:
        await mcp.status()
    except ControlError as error:
        if not wait or not error.waiting_for_idle:
            raise
        notify("desktop_wait_idle")
        deadline = asyncio.get_running_loop().time() + 12
        while asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(1)
            try:
                await mcp.status()
                return
            except ControlError as pending:
                if not pending.waiting_for_idle:
                    raise
        raise error


def mcp_config():
    """A Fairy-only Windows-MCP config; the user's global ~/.windows-mcp settings stay untouched."""
    if not (os.environ.get("LOCALAPPDATA") or paths.portable_root()):
        return ()
    try:
        folder = paths.data_dir()
        folder.mkdir(parents=True, exist_ok=True)
        file = folder / "windows-mcp.toml"
        text = f"[control]\nconsent_countdown_seconds = {int(CONSENT_COUNTDOWN)}\n"
        if not file.is_file() or file.read_text(encoding="utf-8") != text:
            file.write_text(text, encoding="utf-8", newline="\n")
        return ("--config", str(file))
    except OSError:
        return ()


async def open_session():
    path = launcher()
    if not path:
        raise DesktopError("desktop_missing")
    appdata = os.environ.get("APPDATA", "")
    tools_python = Path(appdata) / "uv" / "tools" / "windows-mcp" / "Scripts" / "python.exe"
    shim = Path(__file__).with_name("mcp_shim.py")
    # The shim starts the same server with a smaller on-screen "AI is controlling" banner.
    entry = (str(shim),) if shim.is_file() else ("-m", "windows_mcp")
    command_line = (str(tools_python), *entry) if appdata and tools_python.is_file() else (path,)
    if bundled := bundled_python():
        command_line = (str(bundled), "-s", *entry)
    process = await asyncio.create_subprocess_exec(
        *command_line,
        "serve",
        *mcp_config(),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
        limit=12 * 1024 * 1024,
        env={
            **os.environ,
            "ANONYMIZED_TELEMETRY": "false",
            "PYTHONUTF8": "1",
            "FAIRY_MCP_STOP_KEYS": STOP_KEYS,
        },
    )
    session = MCP(process)
    try:
        # A kept session must not outlive Fairy, even after a forced exit.
        from .local_asr import ProcessJob

        session.job = ProcessJob()
        session.job.attach(process._transport.get_extra_info("subprocess"))
    except (OSError, AttributeError):
        pass
    start_tool_log()
    try:
        await session.initialize()
    except BaseException:
        await close_session(session)
        raise
    return session


async def close_session(session):
    process = session.process
    if process.returncode is None:
        if "ControlStatus" in session.tools:
            with suppress(Exception):
                async with asyncio.timeout(1.5):
                    await session.call("ControlStatus", release=True)
        process.stdin.close()
        try:
            async with asyncio.timeout(2):
                await process.wait()
        except TimeoutError:
            with suppress(ProcessLookupError):
                process.kill()
            await process.wait()
    if session.job is not None:
        session.job.close()
        session.job = None


@asynccontextmanager
async def connection():
    session = await open_session()
    try:
        yield session
    finally:
        await close_session(session)


class Remote:
    """A turn's view of the kept session; each request runs on the session's own loop."""

    def __init__(self, host, session):
        self.host, self.session, self.tools = host, session, session.tools

    async def call(self, tool, **arguments):
        return await self.host.run(self.session.call(tool, **arguments))

    async def status(self, **kwargs):
        return await self.host.run(self.session.status(**kwargs))


class DesktopHost:
    """Keep one Windows-MCP process between desktop turns.

    Each turn still releases desktop control when it ends. A cancelled, timed-out or broken
    turn discards the process, as the per-turn connection did, because a request may still be
    running in the server.
    """

    def __init__(self, idle=SESSION_IDLE_SECONDS, *, opener=open_session, closer=close_session):
        self.idle, self.opener, self.closer = idle, opener, closer
        self.guard = threading.Lock()
        self.loop = self.thread = None
        self.session = self.expiry = None
        self.active = False

    def host_loop(self):
        with self.guard:
            if self.loop is None:
                self.loop = asyncio.new_event_loop()
                self.thread = threading.Thread(
                    target=self.loop.run_forever, name="Fairy Windows-MCP", daemon=True
                )
                self.thread.start()
            return self.loop

    async def run(self, coroutine):
        return await asyncio.wrap_future(
            asyncio.run_coroutine_threadsafe(coroutine, self.host_loop())
        )

    async def acquire(self):
        if self.expiry is not None:
            self.expiry.cancel()
            self.expiry = None
        if self.active:
            # The app runs one desktop turn at a time; never interleave two on one pipe.
            return await self.opener(), False
        self.active = True
        try:
            if self.session is not None and self.session.process.returncode is None:
                LOG.info("Windows-MCP session reused")
            else:
                self.session = None
                self.session = await self.opener()
                LOG.info("Windows-MCP session started")
        except BaseException:
            self.active = False
            raise
        return self.session, True

    async def finish(self, session, shared, keep):
        if not shared:
            await self.closer(session)
            return
        self.active = False
        if keep and session.process.returncode is None and "ControlStatus" in session.tools:
            try:
                async with asyncio.timeout(1.5):
                    await session.call("ControlStatus", release=True)
            except Exception:
                keep = False
        else:
            keep = False
        if keep:
            loop = asyncio.get_running_loop()
            self.expiry = loop.call_later(self.idle, lambda: loop.create_task(self.expire()))
        else:
            await self.drop()

    async def expire(self):
        if not self.active:
            await self.drop()

    async def drop(self):
        if self.expiry is not None:
            self.expiry.cancel()
            self.expiry = None
        session, self.session = self.session, None
        if session is not None:
            await self.closer(session)
            LOG.info("Windows-MCP session closed")

    @asynccontextmanager
    async def connection(self):
        session, shared = await self.run(self.acquire())
        keep = False
        try:
            yield Remote(self, session)
            keep = True
        except DesktopError as error:
            # Refusals and tool errors leave the protocol in step; a closed pipe does not.
            keep = error.reason != "desktop_missing"
            raise
        finally:
            await self.run(self.finish(session, shared, keep))

    def release_idle(self):
        with self.guard:
            loop = self.loop
        if loop is not None:
            asyncio.run_coroutine_threadsafe(self.expire(), loop)

    def shutdown(self, timeout=5.0):
        with self.guard:
            loop, thread = self.loop, self.thread
            self.loop = self.thread = None
        if loop is None:
            return
        with suppress(Exception):
            asyncio.run_coroutine_threadsafe(self.drop(), loop).result(timeout)
        loop.call_soon_threadsafe(loop.stop)
        thread.join(timeout)
        if not thread.is_alive():
            loop.close()


shared = DesktopHost()


def text_content(result):
    return "\n".join(
        item["text"] for item in result.get("content", ()) if item.get("type") == "text"
    )


def snapshot_text(result):
    text = text_content(result)
    if text.startswith("["):
        data = json.loads(text)
        return next((item for item in data if isinstance(item, str)), "")
    return text


def focused_row(snapshot):
    section = snapshot.partition("Focused Window:")[2].partition("Opened Windows:")[0]
    return re.search(r"^(.+?)\s{2,}\d+\s{2,}\S+\s+(\d+)\s+(\d+)\s+(\d+)\s*$", section, re.M)


def focused_window(snapshot):
    row = focused_row(snapshot)
    return row.group(1).strip()[:150] if row else ""


def target_coordinate(snapshot, names, roles=("menu item", "menuitem", "button")):
    # Keep lookup inside the focused window and require an unambiguous menu item.
    window = focused_window(snapshot)
    section = snapshot.partition(f'window "{window}"')[2]
    section = re.split(r'\n[^\n]*[├└]── window "', section, maxsplit=1)[0]
    role_pattern = "|".join(roles)
    hits = {
        (int(x), int(y))
        for x, y, title in re.findall(
            rf'\((-?\d+),(-?\d+)\) (?:{role_pattern}) "([^"]+)"',
            section,
            re.I,
        )
        if title.casefold() in names
    }
    return list(hits.pop()) if len(hits) == 1 else None


def document_drag(snapshot, positions):
    row = focused_row(snapshot)
    if not row or not re.match(r"^(?:untitled|ไม่มีชื่อ).* - Notepad$", row[1].strip(), re.I):
        return False
    editor = target_coordinate(snapshot, EDITOR_NAMES, ("document", "edit"))
    if editor is None:
        return False
    user32 = ctypes.windll.user32
    handle = wintypes.HWND(int(row[4]))
    rect = wintypes.RECT()
    if user32.GetForegroundWindow() != handle.value or not user32.GetWindowRect(
        handle, ctypes.byref(rect)
    ):
        return False
    # Keep both ends and the entire straight path inside the visible editor's interior.
    x1, y1, x2, y2 = positions
    return all(
        rect.left + 48 < x < rect.right - 48
        and max(rect.top + 145, editor[1] - 210) < y < min(rect.bottom - 60, editor[1] + 210)
        for x, y in ((x1, y1), (x2, y2))
    )


async def open_app(plan, notify, launcher):
    """Open a Start menu app, or a browser search, and confirm a window for it appeared."""
    notify("desktop_acting")
    app = App(plan.target, plan.app_id) if plan.app_id else None
    if app is None:
        app, _ = resolve(plan.target, await asyncio.to_thread(installed.get, 10.0))
    if app is None:
        raise DesktopError("desktop_app_not_found", plan.target)
    browser = plan.action == "search" and app.name.casefold() in BROWSERS
    notify("desktop_verifying")
    try:
        async with asyncio.timeout(30):
            title = await launcher(
                app,
                url=search_url(plan.value) if browser else None,
                query=plan.value if browser else None,
            )
    except (OSError, LookupError, TimeoutError):
        raise DesktopError("desktop_launch_failed", app.name) from None
    if title is None:
        raise DesktopError("desktop_launch_unverified", app.name)
    if browser:
        return "desktop_search_result", plan.value
    if plan.action == "search":
        return "desktop_opened_no_search", app.name
    return "desktop_opened_result", app.name


async def execute(
    plan,
    notify,
    *,
    connect=shared.connection,
    pause=None,
    apps=start_menu_names,
    read_editor=notepad_state,
    launcher=launch_app,
    open_website=None,
):
    if plan.action == "choose":
        raise DesktopError("desktop_app_choices", ", ".join(plan.value))
    if plan.action == "missing":
        raise DesktopError("desktop_app_not_found", plan.target)
    if plan.action == "website":
        url = public_url(plan.value)
        if url is None:
            raise DesktopError("desktop_unsupported")
        notify("desktop_acting")
        try:
            (open_website or os.startfile)(str(url))
        except OSError:
            raise DesktopError("desktop_launch_failed", plan.target) from None
        return "desktop_website_result", plan.target
    if plan.action == "play":
        notify("desktop_acting")
        address, title = await asyncio.to_thread(play_media.find, plan.target)
        try:
            (open_website or os.startfile)(address)
        except OSError:
            raise DesktopError("desktop_launch_failed", "YouTube") from None
        if address.startswith(play_media.WATCH):
            return "desktop_play_result", title or plan.target
        return "desktop_play_search_result", plan.target
    if plan.action == "media":
        notify("desktop_acting")
        try:
            await sysfast.run(sysfast.press_media, plan.target, plan.value[0])
        except sysfast.Unavailable as error:
            raise DesktopError("desktop_media_none", str(error)) from None
        return "desktop_media_result", plan.target
    if plan.action in {"volume", "filepath"}:
        # Windows answers these itself: no Windows-MCP session, no screen reading, no mouse.
        notify("desktop_acting")
        try:
            if plan.action == "volume":
                await sysfast.run(sysfast.set_app_volume, plan.target, plan.value[0])
                return "desktop_volume_result", f"{plan.target} {plan.value[0]}"
            return "desktop_file_path_result", "; ".join(await sysfast.run(sysfast.selected_files))
        except sysfast.Unavailable as error:
            library = str(error) in {"pycaw", "pywin32"}
            reason = "desktop_fast_library" if library else f"desktop_{plan.action}_none"
            raise DesktopError(reason, str(error)) from None
    if plan.opens_app:
        # Opening an app is not input: no Windows-MCP session, and the result is read from Windows.
        return await open_app(plan, notify, launcher)
    notify("desktop_connecting")
    typing = plan.action == "launch" and bool(plan.value)
    listing = asyncio.ensure_future(apps()) if plan.action == "launch" else None

    async def listed():
        try:
            return plan.target.casefold() in await listing
        except (TimeoutError, OSError, UnicodeError):
            return False

    try:
        async with asyncio.timeout(72 if typing else 51), connect() as mcp:
            await initial_control(
                mcp, notify, wait=plan.action not in {"status", "screen", "screenshot"}
            )
            if plan.action == "status":
                return "desktop_ready", ", ".join(sorted(mcp.tools))
            notify("desktop_observing")

            async def inspect():
                result = await mcp.call("Snapshot", use_vision=False, use_ui_tree=True)
                return snapshot_text(result)

            async def action(tool, **kwargs):
                if pause and await pause(mcp) and snapshot:
                    observed = await inspect()
                    if (
                        focused_window(observed) != focused_window(snapshot)
                        or observed.partition("UI Tree:")[2] != snapshot.partition("UI Tree:")[2]
                    ):
                        raise DesktopError("desktop_resume_check")
                await mcp.status()
                notify("desktop_acting")
                try:
                    return await mcp.call(tool, **kwargs)
                except ControlError as error:
                    if tool != "Shortcut" or not error.idle_preempted:
                        raise
                    # Only replay a shortcut that sent zero inputs. Recheck the lease and
                    # the exact target after Windows-MCP has processed any pending takeover.
                    await mcp.status()
                    await mcp.call("ControlStatus", release=True)
                    await asyncio.sleep(0.45)
                    await mcp.status()
                    before = focused_row(snapshot)
                    current = focused_row(await inspect())
                    if before is None or current is None or before.groups() != current.groups():
                        raise DesktopError("desktop_target") from None
                    if pause and await pause(mcp):
                        raise DesktopError("desktop_resume_check") from None
                    await mcp.status()
                    return await mcp.call(tool, **kwargs)

            async def check_window(app):
                # One UI tree read per check; WaitFor rebuilds the whole tree on every attempt.
                nonlocal snapshot
                notify("desktop_verifying")
                for attempt in range(2):
                    snapshot = await inspect()
                    if app.casefold() in focused_window(snapshot).casefold():
                        break
                    if not attempt:
                        await asyncio.sleep(0.6)
                return focused_window(snapshot)

            async def editor_state(handle):
                try:
                    state = await read_editor(handle)
                except (TimeoutError, OSError, ValueError, KeyError, TypeError, AttributeError):
                    raise DesktopError("desktop_unverified") from None
                if not state["notepad"] or not state["foreground"]:
                    raise DesktopError("desktop_target")
                return state

            # A launch has no target yet, so its first observation follows the launch.
            snapshot = "" if typing else await inspect()
            window = focused_window(snapshot)
            if plan.action == "screenshot":
                result = await mcp.call("Screenshot", use_annotation=False)
                for block in result.get("content", ()):
                    if block.get("type") == "image" and block.get("mimeType") in {
                        "image/png",
                        "image/jpeg",
                    }:
                        data = block.get("data", "")
                        if isinstance(data, str) and 0 < len(data) < 10 * 1024 * 1024:
                            try:
                                return "desktop_screenshot_result", base64.b64decode(
                                    data, validate=True
                                )
                            except binascii.Error:
                                break
                raise DesktopError("desktop_unverified")
            if plan.action == "screen":
                if not window:
                    raise DesktopError("desktop_unverified")
                return "desktop_screen_result", window
            if plan.action in {"launch", "switch", "resize"}:
                settings = {"mode": plan.action, "name": plan.target}
                if plan.action == "launch":
                    if not await listed():
                        raise DesktopError("desktop_app_missing")
                    settings["name"] = plan.target.casefold()
                if plan.action == "resize":
                    if plan.target.casefold() not in window.casefold():
                        raise DesktopError("desktop_target")
                    settings["window_size"] = list(plan.value)
                result = text_content(await action("App", **settings)).strip()
                if plan.action == "launch":
                    if result.casefold() != f"{plan.target} launched.".casefold():
                        raise DesktopError(
                            "desktop_app_missing"
                            if "not found in start menu" in result.casefold()
                            else "desktop_unverified"
                        )
                elif not result or re.search(r"not found|unable|failed|could not", result, re.I):
                    raise DesktopError("desktop_tool_error")
                window = await check_window(plan.target)
                if plan.target.casefold() not in window.casefold():
                    raise DesktopError("desktop_unverified")
                if plan.action == "resize":
                    row = focused_row(await inspect())
                    if not row or tuple(map(int, row.groups()[1:3])) != plan.value:
                        raise DesktopError("desktop_unverified")
                if not typing:
                    return (
                        "desktop_size_result"
                        if plan.action == "resize"
                        else "desktop_window_result"
                    ), plan.target
                row = focused_row(snapshot)
                if not row:
                    raise DesktopError("desktop_target")
                handle = int(row[4])
                before = await editor_state(handle)
                await action("Shortcut", shortcut="Ctrl+t")
                window = await check_window("Notepad")
                row = focused_row(snapshot)
                if (
                    not re.search(r"^(?:untitled|ไม่มีชื่อ)(?:\s|$)", window, re.I)
                    or not row
                    or int(row[4]) != handle
                ):
                    raise DesktopError("desktop_unverified")
                # The new tab is the only editor in the tree and must be empty before typing.
                fresh = await editor_state(handle)
                if fresh["tabs"] != before["tabs"] + 1 or fresh["texts"] != [""]:
                    raise DesktopError("desktop_unverified")
                editor = target_coordinate(snapshot, EDITOR_NAMES, ("document", "edit"))
                if editor is None:
                    raise DesktopError("desktop_unverified")
                await action("Type", text=plan.value, loc=editor)
                notify("desktop_verifying")
                typed = await editor_state(handle)
                if typed["tabs"] != fresh["tabs"] or typed["texts"] != [plan.value]:
                    raise DesktopError("desktop_unverified")
                return "desktop_type_result", "Notepad"
            if plan.action == "move":
                await action("Move", loc=list(plan.value))
                notify("desktop_verifying")
                if f"Cursor Position: ({plan.value[0]}, {plan.value[1]})" not in await inspect():
                    raise DesktopError("desktop_unverified")
                return "desktop_input_result", ""
            if not window.casefold().endswith("notepad"):
                raise DesktopError("desktop_target")
            if plan.action == "click":
                point = target_coordinate(snapshot, {plan.target})
                if point is None:
                    raise DesktopError("desktop_unverified")
                await action("Click", loc=point)
            elif plan.action == "scroll":
                editor = target_coordinate(snapshot, EDITOR_NAMES, ("document", "edit"))
                if editor is None:
                    raise DesktopError("desktop_unverified")
                await action("Scroll", direction=plan.target, wheel_times=plan.value[0], loc=editor)
            elif plan.action == "drag":
                if not document_drag(snapshot, plan.value):
                    raise DesktopError("desktop_target")
                await action(
                    "Move", from_loc=list(plan.value[:2]), loc=list(plan.value[2:]), drag=True
                )
            notify("desktop_verifying")
            if focused_window(await inspect()) != window:
                raise DesktopError("desktop_unverified")
            return "desktop_input_result", ""
    except DesktopError:
        raise
    except (TimeoutError, OSError, ValueError, KeyError, TypeError):
        LOG.warning("Windows-MCP: the real cause behind \"did not connect\"", exc_info=True)
        raise DesktopError("desktop_missing") from None
    finally:
        if listing is not None and not listing.done():
            listing.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await listing
