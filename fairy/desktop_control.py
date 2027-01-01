"""Authorized Windows actions over an in-process Freefall session."""

import asyncio
import base64
import binascii
import ctypes
import json
import logging
import os
import re
import subprocess
from contextlib import suppress
from ctypes import wintypes
from dataclasses import dataclass, field, replace
from logging.handlers import RotatingFileHandler
from pathlib import Path
from urllib.parse import quote_plus, unquote_plus

from . import arrange, desktop_engine, desktop_shortcuts, paths, play_media, sysfast, tolerant
from .apps import (
    ALIAS_KEYS,
    BROWSERS,
    App,
    allow_front,
    bring_front,
    front_window,
    installed,
    key,
    known,
    program_window,
    resolve,
    search_url,
    set_window,
    window_title,
    words,
)
from .apps import launch as launch_app
from .desktop_errors import ControlError, DesktopError
from .freefall.session import Host
from .freefall.steps import TAB, chess_words, going_on
from .research import public_url

LOG = logging.getLogger(__name__)
CONSENT_COUNTDOWN = 0
STOP_KEYS = ""
PROMPT_TEXT = ""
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
    r"(?:เปิด|กด|คลิก|พิมพ์|ไปที่|ไป|เลือก|อ่าน|ดู|สลับ|เลื่อน|บันทึก|คัดลอก|วาง|ปิด|ลาก|ค้นหา|วาด|เปลี่ยน|แก้|คำนวณ|"
    r"(?:open|click|press|type|go|select|read|switch|scroll|save|copy|paste|close|drag|search|draw|edit|replace|calculate)\b)",
    re.I,
)
POLITE = re.compile(
    r"(?:\s*(?:ให้(?:หน่อย|ที|ด้วย)?|หน่อย|หนอย|ที|ด้วย|เลย|ได้(?:ไหม|มั้ย|ป่าว|เปล่า)|please|for me|"
    r"ครับผม|คร้าบ|ค้าบ|คับ|ครับ|ค่ะ|ค่า|คร่า|คะ|ค้า|นะ|(?<!ห)น้า|จ้า|จ้ะ|จ๊ะ|สิ|ซิ|ดิ|เถอะ|เถิด|[.!?。？]))+$",
    re.I,
)
SHORTCUT_POLITE = re.compile(
    r"(?:\s*(?:ให้(?:หน่อย|ที|ด้วย)?|หน่อย|หนอย|ที|ด้วย|เลย|please|for me|"
    r"ครับผม|คร้าบ|ค้าบ|คับ|ครับ|ค่ะ|ค่า|คร่า|คะ|ค้า|นะ|(?<!ห)น้า|จ้า|จ้ะ|จ๊ะ|สิ|ซิ|ดิ|เถอะ|เถิด|[.!。]))+$",
    re.I,
)
SHORTCUT_COMMANDS = (
    *desktop_shortcuts.COMMANDS,
    (
        "ctrl+t",
        re.compile(
            rf"^(?:(?:(?:กด|ไป|เปิด|เพิ่ม|สร้าง|ปุ่ม|ที่|หน้า)\s*)*{TAB}\s*(?:ใหม่|เปล่า|เพิ่ม)(?:\s*(?:อีก|ขึ้นมา|มา))?(?:\s*(?:หนึ่ง|นึง|1)?\s*(?:แท็บ|หน้า|อัน)(?:หนึ่ง|นึง)?)?|"
            rf"(?:เพิ่ม|เปิดอีก)\s*(?:หนึ่ง\s*)?{TAB}|(?:(?:click|press|open)\s+(?:a\s+|the\s+)?)?new\s+tab(?:\s+button)?)$", re.I
        ),
    ),
    (
        "ctrl+w",
        re.compile(
            rf"^(?:(?:กด\s*)?(?:ปิด|ลบ)\s*(?:หน้า\s*)?{TAB}\s*(?:(?:อัน|หน้า)?นี้|ปัจจุบัน|ที่(?:เปิด|ดู)อยู่)?\s*(?:ทิ้ง|ออก|ไป)*|"
            rf"เอา{TAB}(?:นี้)?\s*(?:ออก|ทิ้ง)(?:ไป)?|close\s+(?:this\s+|the\s+|current\s+)*tab)$", re.I
        ),
    ),
    (
        "f5",
        re.compile(
            r"^(?:รีเฟรช(?:หน้าเว็บ|หน้าจอ|หน้านี้|หน้า)?|"
            r"(?:refresh|reload)(?:\s+(?:the\s+|this\s+)?(?:page|tab|window))?)$",
            re.I,
        ),
    ),
    (
        "alt+left",
        re.compile(
            r"^(?:ย้อนกลับหน้า(?:เว็บ|ก่อนหน้า)|ย้อนหน้าเว็บ|go\s+back(?:\s+a\s+page)?)$", re.I
        ),
    ),
    (
        "alt+right",
        re.compile(r"^(?:ไป(?:หน้า)?ข้างหน้า(?:หน้าเว็บ)?|go\s+forward(?:\s+a\s+page)?)$", re.I),
    ),
    ("ctrl+c", re.compile(r"^(?:คัดลอก(?:ข้อความนี้|อันนี้)?|ก๊อปปี้|copy)$", re.I)),
    ("ctrl+v", re.compile(r"^(?:วาง(?:ข้อความ)?|paste)$", re.I)),
    ("ctrl+z", re.compile(r"^(?:ย้อนกลับการพิมพ์|undo(?:\s+typing)?)$", re.I)),
)
# "กดคีย์ ctrl+w" is the same order as "ปิดแท็บนี้". Any other combination stays with the planner and its gate
BY_KEYS = re.compile(r"(?:กด|press)\s*(?:คีย์(?:ลัด)?|ปุ่ม(?:ลัด)?|key)?\s*((?:(?:ctrl|alt|shift|win)\s*\+\s*)+\S+)", re.I)
IN_PROGRAM = re.compile(r"(.+?)\s*(?:ใน|บน|\bin\b|\bon\b)\s*(?:the\s+)?(\S.*)", re.I)
# "แถบงาน" is the taskbar and "ปิดแท็บอื่นทั้งหมด" is more than one: only a tab said by its name or number
CLOSE_TAB = re.compile(
    r"(?:กด\s*)?(?:ปิด|ลบ)\s*(?:หน้า\s*)?แท็?[บป](?!เล)\s*(?:ของ|ที่(?:ชื่อ|เป็น|เปิด)(?:ว่า)?|ชื่อ)?\s*(?P<name>.+?)\s*(?:อันนั้น|นั้น)?\s*(?:ทิ้ง|ออก|ไป)*|"
    r"close\s+(?:the\s+)?(?P<said>.+?)\s+tab", re.I
)
NOT_ONE_TAB = re.compile(
    r"^(?:อื่น|ทั้ง|ทุก|ที่เหลือ|ทาง|ด้าน|ซ้าย|ขวา|ข้าง|ถัดไป|ก่อน|ใหม่|นี้|นั้น|ไม่|แล้ว|ยัง|ได้|หรือ|มัน|เอง|หมด|(?:\d+|สอง|สาม|สี่|ห้า)\s*(?:แท็บ|อัน|หน้า)|(?:all|other|every|left|right|next|previous|this|that|current|new|my)\b)", re.I
)
# Without a word for the window only a Latin name counts: "ย่อรูปภาพ" is about a picture, "ย่อหน้า" is a paragraph
WINDOW_COMMAND = re.compile(
    r"(?:กด\s*)?(?:(?P<small>ย่อ|พับ|minimi[sz]e\b)|ขยาย|maximi[sz]e\b)\s*(?:(?:the|this)\s+)?"
    r"(?P<what>หน้าต่าง|หน้าจอ|จอ|แอปพลิเคชัน|แอป|แอพ|โปรแกรม|window\b|(?=[a-z]))\s*(?P<name>.*?)"
    r"\s*(?:นี้|window)?\s*(?:ลง(?:ไป)?|(?:ให้)?เต็มจอ)?",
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
# The page as a whole: "เลื่อนลงไปหาคำว่า ..." and "เลื่อนหน้าต่างลง" are something else, and stay a job for the model
SCROLL_COMMANDS = (
    re.compile(
        r"เลื่อน\s*(?:หน้าจอ|หน้าเว็บ|หน้า|จอ|เว็บ)?(?:นี้)?(?:\s*(?:ใน|บน|ของ)\s*(?P<at>\S.*?))?\s*(?P<way>ขึ้น|ลง)(?:ไป|มา)?"
        r"\s*(?:อีก)?\s*(?P<little>(?:นิด|หน่อย)(?:นึง|หนึ่ง|เดียว|หน่อย)?)?\s*(?P<count>\d{1,2})?\s*(?:ครั้ง|รอบ)?"
        r"(?:\s*(?:ใน|บน|ของ)\s*(?P<place>.+))?"
    ),
    re.compile(
        r"scroll\s+(?:(?:the\s+|this\s+)?(?:page|screen)\s+)?(?P<way>up|down)(?:\s+(?:the|this)\s+(?:page|screen))?"
        r"(?:\s+(?:more|further|(?P<little>a (?:bit|little)(?: more)?)))?\s*(?P<count>\d{1,2})?(?:\s*times?)?"
        r"(?:\s+(?:in|on)\s+(?:the\s+)?(?P<place>.+))?",
        re.I,
    ),
)
SCROLL_HERE = re.compile(r"(?:หน้าจอ|หน้าเว็บ|หน้า|จอ|เว็บ|เบราว์เซอร์|เบราเซอร์|บราวเซอร์)(?:นี้)?|(?:this )?(?:page|browser|window|screen)", re.I)
SCROLL_NAME = re.compile(r"[a-z][a-z0-9.+-]*(?: [a-z0-9.+-]+){0,2}", re.I)
SETTINGS_WAIT = 20.0  # Seconds for the window of Windows Settings to appear, as for any program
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
    # The Start menu AppUserModelID the target was resolved to; not part of what was asked. For a website: the browser named.
    # For a scroll: the program or site named.
    app_id: str = field(default="", compare=False)

    @property
    def opens_app(self):
        """Opening an app or website needs only launch permission."""
        return self.action in {"search", "website", "play"} or (self.action == "launch" and not self.value)

    @property
    def uses_browser(self):
        if self.action == "window":  # Its size and place, not what it shows, unless one has to be opened first
            return isinstance(self.value, tuple) and any(
                spot.opens and (spot.url or spot.name.casefold() in BROWSERS) for spot in self.value
            )
        if self.action == "shortcut":
            return desktop_shortcuts.SCOPES.get(self.target) == desktop_shortcuts.BROWSERS
        return self.action in {"website", "play", "tab"} or self.target.casefold() in BROWSERS


CONTROL_VERB = re.compile(
    r"^(?:กด|คลิก|แตะ|พิมพ์|ค้นหา|ไปที่|ไป|เข้า|เปิด|ปิด|ลบ(?=\s*(?:หน้า\s*)?แท็?[บป](?!เล))|เลือก|เลื่อน|ลาก|ย่อ|ขยาย|ปรับ|เพิ่ม|ลด|เล่น|หยุด|ดู|หา|สร้าง|บันทึก|ข้าม|ซูม|รีเฟรช|แคป|"
    r"(?:open|go to|click|press|tap|type|search|play|pause|close|select|scroll|find|turn|set|watch|"
    r"visit|navigate|download|install)\b)\s*",
    re.I,
)
STRONG_VERB = re.compile(
    r"^(?:กด|คลิก|แตะ|ไปที่|ไป|เข้า|เปิด|ปิด|"
    r"(?:open|go to|click|press|tap|close|visit|navigate)\b)",
    re.I,
)
FREEFALL_PREFIX = re.compile(r"^(?:freefall|คุมจอ|control screen)\s*[:：]\s*", re.I)
EXPLICIT_CONTROL = re.compile(
    r"^(?:คุม|ควบคุม)(?:หน้าจอ|จอ|คอม(?:พิวเตอร์)?|เครื่อง)\s*[:：,]?\s*(.+)$|"
    r"^(?:control (?:my |the )?(?:screen|computer|pc)[:,]?\s*)(.+)$",
    re.I,
)
UI_NOUN = re.compile(
    r"ปุ่ม|ช่อง|แท็บ|เมนู|หน้าต่าง|หน้าจอ|ไฟล์|โฟลเดอร์|เสียง|แอป|โปรแกรม|เว็บ|ลิงก์|ลิงค์|วิดีโอ|คลิป|เพลง|"
    r"ยูทูบ|ยูทูป|กูเกิล|เฟซบุ๊ก|เฟซบุก|แชต|แชท|โน้ต|วอลลุ่ม|ตั้งค่า|เบราว์เซอร์|เบราเซอร์|บราวเซอร์|"
    r"\b(?:tab|button|window|file|folder|volume|app|program|browser|site|website|link|video|youtube|google|"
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


SCREEN_VERB = re.compile(
    r"(?:กด|คลิก|แตะ|พิมพ์|เลื่อน|ค้นหา|เลือก(?!ตั้ง|ไม่|ยาก|อะไร|กิน)|(?:click|press|tap|type|scroll|search|select)\b)", re.I
)


def ordered(text, spoken=False):
    """In control mode: the words start with something to do on the screen.

    spoken: the microphone also hears the room ("ไปกินข้าวกัน"), so only words for the screen itself count."""
    going = going_on(text)  # "ทำแบบทดสอบนี้", "เล่นหมากรุก": also when spoken. With its first words: "ขอเล่นเกมนี้ให้จบก่อน" is the user's own plan
    text = re.sub(r"^(?:ใน|บน)\s*[A-Za-z][\w.]*\s*[:,]?\s*(?:ให้)?\s*", "", LEAD.sub("", text.strip()))
    if QUESTION.search(text):
        return False
    return bool(
        SCREEN_VERB.match(text) or not spoken and CONTROL_VERB.match(text)
        or going and (going[0] != "rounds" or re.search(r"เกม|\bgame\b", going[1], re.I))
    )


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


A_VIDEO = r"(?:คลิป|วิดีโอ|วีดีโอ|เพลง|อัน|ตัว|แรก)"
# "เปิด YouTube แล้วค้นหา ... แล้วกดเล่น": what to do on the page. In "...และเล่นกีตาร์" it is still a part of the title
ON_PAGE = re.compile(
    r"\s*,?\s*(?:แล้วก็|แล้วค่อย|แล้ว|หลังจากนั้น|ต่อจากนั้น|จากนั้น|และ|,|\b(?:and )?then\b|\band\b)\s*(?P<there>(?:ช่วย)?"
    rf"(?:กด(?!ดัน|ราคา|ขี่)|คลิก|เลื่อน(?=ลง|ขึ้น|หน้า)|เลือก\s*{A_VIDEO}|(?:เล่น|เปิด|ดู|ฟัง)\s*(?:{A_VIDEO}|เลย|$)"
    r"|(?:click|press|scroll)\b|(?:select|play|open|watch)\s+(?:the|it|first)\b|play$).*)", re.I | re.S
)
PLAY_FIRST = re.compile(
    r"(?:ช่วย)?(?!(?:กด|คลิก|เลือก)\s*(?:เลย|ให้)?$)(?:(?:กด|คลิก|เลือก|เล่น|เปิด|ดู|ฟัง)\s*)+(?:(?:คลิป|วิดีโอ|วีดีโอ|เพลง|อัน|ตัว|มัน)\s*)*"
    r"(?:(?:ที่\s*)?(?:แรก|1|หนึ่ง)\s*)?(?:เลย|ให้)*"
    r"|(?:click|press)?\s*(?:play|open|watch)(?:\s+(?:it|(?:the\s+)?first(?:\s+(?:one|video|clip|result))?))?", re.I
)


def on_page(text, aliases=None):
    """(YouTube or a search there, what to do on that page) of a request that says both, or None."""
    from .freefall.tabs import new_page  # It imports this module

    text = POLITE.sub("", LEAD.sub("", text.strip()).strip())
    cut = ON_PAGE.search(text)
    while cut and ((head := text[: cut.start()]).count('"') % 2 or head.count("“") != head.count("”")):
        cut = ON_PAGE.search(text, cut.start("there"))  # That one is inside a quoted title
    site = cut and (website_command(head, aliases) or new_page(head))  # Also "ค้นหา ... ใน YouTube"
    return (site, cut["there"]) if site and site.target == "YouTube" else None


def play_first(text, aliases=None):
    """"เปิด YouTube แล้วค้นหา ... แล้วกดเล่น" is the first video for these words, which needs no screen control. None for any other."""
    site, there = on_page(text, aliases) or (None, "")
    words = unquote_plus(site.value.partition("search_query=")[2]) if site else ""
    return Command("play", words.strip(' “”"'), app_id=site.app_id) if words and PLAY_FIRST.fullmatch(there) else None


IN_BROWSER = re.compile(r"^(.+?)\s*(?:บน|ใน|ผ่าน|\b(?:in|on)\b)\s*(?:เบราว์เซอร์|(?:the\s+)?browser\b)?\s*(.*)$", re.I)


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
    if (place := IN_BROWSER.match(original)) and (shortcut := WEBSITES.get(key(tolerant.alias_value(place[1], aliases)))):
        browser = ALIAS_KEYS.get(key(place[2]), place[2].casefold())
        if not browser or browser in BROWSERS:
            return Command("website", *shortcut, app_id=browser)
    for part in FOLLOW_UP.finditer(destination):
        if part.start() == 0 or not part["search"]:
            continue
        name, browser = destination[: part.start()].strip(), ""
        shortcut = WEBSITES.get(key(tolerant.alias_value(name, aliases)))
        if not shortcut and (place := IN_BROWSER.match(name)):  # "YouTube ใน Chrome"
            shortcut = WEBSITES.get(key(tolerant.alias_value(place[1], aliases)))
            browser = ALIAS_KEYS.get(key(place[2]), place[2].casefold())
            if browser and browser not in BROWSERS:
                continue
        query = POLITE.sub("", destination[part.end() :]).strip()
        if shortcut and shortcut[0] == "YouTube" and 0 < len(query) <= 300:
            return Command(
                "website", "YouTube", shortcut[1] + "results?search_query=" + quote_plus(query), app_id=browser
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
    if (
        name
        and (explicit or known(name))
        and not MORE_STEPS.search(name)
        and not (
            len(name.split()) >= 2
            and re.search(
                r"เลือก|วาด|กด|คลิก|พิมพ์|ค้นหา|เปลี่ยน|แก้|คำนวณ|เลื่อน|สลับ|\b(?:select|draw|click|type|search|edit|replace|calculate|scroll)\b",
                name,
                re.I,
            )
        )
    ):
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
    "shortcut",
    "window",
    "settings_uri",
    "tab",
}
SLIP_VERBS = ("เปิด", "สลับไป", "รัน", "open", "launch", "start", "switch")


CLOSE_APP = re.compile(r"^(?:กด\s*)?ปิด\s*(?:โปรแกรม|แอปพลิเคชัน|แอป|แอพ)?\s*(?P<name>.+)$")


def command(text, apps=None, *, aliases=None):
    """The plan for a request. A request with a typing or hearing slip is tried again corrected."""
    if prefix := FREEFALL_PREFIX.match(text.strip()):
        goal = text.strip()[prefix.end():].strip()
        return Command("agent", goal) if goal else None
    plan = _command(text, apps, aliases)
    if plan is not None and plan.action in CONFIDENT:
        return plan
    for variant in tolerant.variants(LEAD.sub("", text.strip()).strip(), SLIP_VERBS):
        better = _command(variant, apps, aliases)
        if better is not None and better.action in CONFIDENT:
            return better
    return plan


AND_SWITCH = re.compile(r"^(?:ช่วย)?เปิดและสลับไป(?:ที่|ยัง)?\s*(?:หน้าต่าง|แอป|โปรแกรม)?\s*")


def direct_launch(text, apps=None):
    """A standalone named launch needs no planner or keyboard input."""
    text = AND_SWITCH.sub("เปิด ", text.strip())  # Opening shows a window that is open already
    plain = LEAD.sub("", text.strip()).strip()
    verb = APP_VERB.match(plain)
    if verb and not verb["switch"]:
        candidate = POLITE.sub("", plain[verb.end():]).strip().strip('"')
        path = Path(candidate)
        if re.fullmatch(r"[A-Za-z]:[\\/].+\.exe", candidate, re.I) and path.is_file() and not re.search(r"uninstall|unins[0-9]*\.exe$", path.name, re.I):
            return Command("launch", path.stem, app_id=str(path))
    plan = command(text, apps)
    if plan and plan.action == "launch" and not plan.value and plan.app_id:
        return plan
    if (lead := leading_app(text, apps)) and APP_JOB.match(lead[1]):
        return None  # "เปิดเครื่องคิดเลขคำนวณ 12 คูณ 12": an app and its job, not an app of that name
    if plan and plan.action in ("missing", "choose"):
        return plan
    if (verb and not verb["switch"] and candidate and len(candidate) <= 80
        and not (FOLLOW_UP.search(candidate) or MORE_STEPS.search(candidate) or UI_NOUN.search(candidate))
        and (plan is None or plan.action == "maybe")):
        return Command("missing", candidate)
    return None


# Thai is written without spaces, so the name and the job after it may be one word
APP_JOB = re.compile(r"คำนวณ|กด|คลิก|พิมพ์|วาด|เลือก|ค้นหา|เลื่อน|เล่น")
RUN_ON = re.compile(rf"(?<=\S)(?={APP_JOB.pattern})")


def leading_app(text, apps=None):
    """(app, the rest) of "เปิดเครื่องคิดเลข คำนวณ ...": the longest run of first words that is exactly an app's name, or None."""
    text = LEAD.sub("", text.strip()).strip()
    verb = APP_VERB.match(text)
    if not verb or verb["switch"]:
        return None
    rest = text[verb.end():]
    for said in dict.fromkeys((rest, RUN_ON.sub(" ", rest, count=1))):
        words = said.split()
        for count in range(min(len(words), 6), 0, -1):
            name = " ".join(words[:count])
            app, _ = resolve(name, installed.get(10.0) if apps is None else apps)
            if app and (known(name) or key(app.name) == key(name)):
                return app, " ".join(words[count:])
    return None


def first_launch(text, apps=None):
    """Resolve the first explicit launch in a compound control request."""
    plan = _first_launch(text, apps)
    if (plan is None or plan.action != "launch") and (lead := leading_app(text, apps)) and lead[1]:
        return Command("launch", lead[0].name, app_id=lead[0].app_id)
    return plan


def _first_launch(text, apps):
    match = re.match(r"^(.+?)(?:\s*(?:แล้ว(?:ก็)?|จากนั้น|and then|then|and)\s+|[;,]\s*)(.+)$", text.strip(), re.I)
    if not match:
        # Spoken Thai commonly has no spaces around แล้ว.
        match = re.match(r"^(.+?)(?:แล้ว(?:ก็)?|จากนั้น)(.+)$", text.strip())
    if not match:
        match = re.match(r"^((?:ช่วย)?เปิด.+?)\s+((?:กด|คลิก|พิมพ์).+)$", text.strip())
    if not match:
        return None
    plan = direct_launch(match[1].strip(), apps)
    if plan is None and desktop_engine.settings_uri(match[1]) == ("ms-settings:home", "Settings"):
        app, _ = resolve("settings", installed.get(10.0) if apps is None else apps)
        return Command("launch", app.name, app_id=app.app_id) if app else None
    # "เปิดแอปนาฬิกา แล้ว...": an app asked for as one but not here is told. It is no reason to work in the window in front.
    verb = APP_VERB.match(LEAD.sub("", match[1].strip()).strip())
    return plan if plan and (plan.action == "launch" or verb and (verb["thai_app"] or verb["app"])) else None


# What to do in the app has begun, so its name is whole. "เปิด Chrome แล้วไม่ขึ้น" is a complaint, not an order
JOB_BEGUN = re.compile(
    rf"(?:แล้ว(?:ก็)?|จากนั้น|\b(?:and|then)\b)\s*(?!ไม่|ยัง|มัน|หรือ|นะ|ครับ|คับ|ค่ะ|คะ)[^\s.,!?]|{APP_JOB.pattern}", re.I
)


def early_launch(text, apps=None):
    """The app that an order still being spoken opens first, or None while that is not certain."""
    if not JOB_BEGUN.search(text) or QUESTION.search(text):
        return None
    plan = first_launch(text, apps)
    return plan if plan and plan.action == "launch" else None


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


def shortcut_command(text: str):
    """A safe standalone keyboard shortcut command (0 model calls), else None."""
    stripped = SHORTCUT_LEAD.sub("", text.strip()).strip()
    if not stripped or QUESTION.search(stripped) or MORE_STEPS.search(stripped):
        return None
    if stripped.endswith(("?", "？")):
        return None
    for candidate in dict.fromkeys((stripped, SHORTCUT_POLITE.sub("", stripped).strip())):
        said = (hit := BY_KEYS.fullmatch(candidate)) and re.sub(r"\s", "", hit[1]).casefold()
        if said and any(said == keys for keys, _ in SHORTCUT_COMMANDS):
            return Command("shortcut", said)
        for keys, pattern in SHORTCUT_COMMANDS:
            if pattern.fullmatch(candidate):
                return Command("shortcut", keys)
        if (place := IN_PROGRAM.fullmatch(candidate)) and (plan := shortcut_command(place[1])) and plan.uses_browser:
            browser = ALIAS_KEYS.get(key(place[2]), place[2].casefold())
            if browser in BROWSERS or re.fullmatch(r"(?:web )?browser|เบราว์เซอร์|เบราเซอร์|บราวเซอร์|เว็บ", browser):
                return replace(plan, app_id=browser if browser in BROWSERS else "")
    return None


def tab_command(text):
    """Closing a browser tab, this one or one said by its name or number. The browser itself lists them, so no model picks one."""
    text = POLITE.sub("", LEAD.sub("", text.strip()).strip())
    plan = shortcut_command(text)
    if plan and plan.target == "ctrl+w":
        return plan
    match = CLOSE_TAB.fullmatch(text)
    name = (match["name"] or match["said"]).strip(' “”"') if match else ""
    if not name or len(name) > 80 or NOT_ONE_TAB.match(name) or QUESTION.search(text) or MORE_STEPS.search(text):
        return None
    return Command("tab", name)


def window_command(text, apps=None, aliases=None):
    """"ย่อจอ Spotify ลง", "ย้าย Chrome ไปจอ 2": Windows does it. No control inside a window does, so no model may look for one."""
    text = LEAD.sub("", text.strip()).strip()
    if QUESTION.search(text) or text.endswith(("?", "？")) or len(text) > 200:
        return None
    return _size_command(text, apps, aliases) or _place_command(text, apps, aliases)


def _place_command(text, apps, aliases):
    def program(name, sure):
        name = tolerant.alias_value(name, aliases)
        app, _ = resolve(name, installed.get() if apps is None else apps)
        if app:
            return arrange.Spot(app.name, app.app_id, opens=app.name.casefold() not in BROWSERS)
        if site := WEBSITES.get(key(name)):
            return arrange.Spot(site[0], url=site[1])
        return arrange.Spot(name) if sure and re.fullmatch(r"[A-Za-z][\w .+&'-]{1,40}", name) else None

    spots = arrange.read(POLITE.sub("", text), program)
    if not spots:
        return None
    first = spots[0]
    if len(spots) == 1 and first.app_id and not (first.screen or first.side):
        return Command("launch", first.name, app_id=first.app_id)  # Opening shows a window that is open already
    return Command("window", " + ".join(spot.name for spot in spots if spot.name), spots)


def _size_command(text, apps, aliases):
    match = WINDOW_COMMAND.fullmatch(POLITE.sub("", text))
    if not match:
        return None
    state = "minimized" if match["small"] else "maximized"
    if not match["name"]:
        whole = match["small"] or match["what"].casefold() in ("หน้าต่าง", "window")  # "ขยายจอ" may be a video's
        return Command("window", value=state) if whole else None
    name = tolerant.alias_value(match["name"], aliases)
    app, _ = resolve(name, installed.get() if apps is None else apps)
    if app and (known(name) or key(app.name) == key(name)):
        return Command("window", app.name, state, app_id=app.app_id)
    return None


def settings_command(text):
    """"เปิดหน้าตั้งค่า Bluetooth": Windows opens its own page, so no model looks for a button in the window in front."""
    page = desktop_engine.settings_page(POLITE.sub("", LEAD.sub("", text.strip()).strip()))
    return Command("settings_uri", *page) if page else None


def scroll_command(text):
    """"เลื่อนหน้าเว็บลงใน Chrome": the mouse wheel does it, so no model looks for something to click. value: (steps,)"""
    text = POLITE.sub("", LEAD.sub("", text.strip()).strip())
    match = next(filter(None, (pattern.fullmatch(text) for pattern in SCROLL_COMMANDS)), None)
    if not match or MORE_STEPS.search(text):
        return None
    said = match.groupdict()
    place = (said.get("at") or said["place"] or "").strip()
    if SCROLL_HERE.fullmatch(place):
        place = ""
    elif place:
        name = ALIAS_KEYS.get(key(place)) or (place if SCROLL_NAME.fullmatch(place) else "")
        if not name:
            return None
        place = name.split()[-1].casefold()  # "google chrome": the word its program file carries
    steps = 1 if said["little"] else 2 * max(1, min(8, int(said["count"] or 1)))
    return Command("scroll", "up" if said["way"].casefold() in ("ขึ้น", "up") else "down", (steps,), app_id=place)


def _command(text, apps=None, aliases=None):
    text = LEAD.sub("", text.strip()).strip()
    if re.fullmatch(r"(?:เล่น|เดิน)ต่อ(?:จากเดิม|เกมเดิม|จากที่ค้างไว้)?", POLITE.sub("", text).strip()):
        from .freefall import resume

        if resume.last_kind() == "chess":
            return Command("agent", "เล่นหมากรุกต่อจากเดิม")
    if re.search(r"หมาก\s*[รล]ุก|เชส|\bchess\b", text, re.I) and not QUESTION.search(text):
        if (game := going_on(text)) and game[:2] == ("game", "chess"):
            return Command("agent", chess_words(text))
    if plan := shortcut_command(text) or tab_command(text) or window_command(text, apps, aliases):
        return plan
    if plan := play_first(text, aliases):
        return plan
    more = on_page(text, aliases)  # Else "แล้วกดวิดีโอที่สอง" would be searched for too
    if plan := not more and website_command(text, aliases):
        return plan
    if uri_hit := desktop_engine.settings_uri(POLITE.sub("", text)):
        return Command("settings_uri", uri_hit[0], uri_hit[1])
    if not sysfast.media_request(POLITE.sub("", text)) and (name := play_media.wanted(POLITE.sub("", text))):
        return Command("play", name)
    if more:
        return Command("agent", text)
    if APP_VERB.match(text) and not QUESTION.search(text):
        plan = app_command(text, installed.get() if apps is None else apps, aliases)
        if plan is not None:
            return plan
    if media := sysfast.media_request(POLITE.sub("", text)):
        if POLITE.sub("", text) == "เล่นต่อ":
            from .freefall import resume

            if resume.last_kind():  # A game was left a short while ago: not the music
                return Command("agent", text)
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
    if plan := scroll_command(text):
        return plan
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


async def start_menu_names():
    # Require an exact Start menu entry before launching an editor.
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
    # Read the editor through UI Automation, independently of Freefall and of the model.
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


CONTROL_MARK = "[[CONTROL:"


def model_capabilities(*, control, launch, marker=False):
    """What the chat model is told about Fairy's real tools. `marker`: the model may start screen control itself."""
    app_access = "allowed" if control or launch else "requires user permission"
    input_access = (
        "disabled in Fairy settings"
        if not control
        else "enabled in Fairy settings; Freefall is installed and checks live control before acting"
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
        f"Freefall input, screen capture and inspection: {input_access}. "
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
        "(5) Built-in assistants: coding mode (Code page / «โค้ด:»), Live Canvas (HTML/SVG preview), "
        "PowerPoint slides & charts, screen OCR translation, AI image generation, Drop-to-Island file actions, "
        "long-term memory & 3D brain, Daily Briefing («สรุปวันนี้»), reminders/routines, Command Palette (Ctrl+K), "
        "Fairy's browser, voice wake/dictation, phone remote, Home Assistant, and external MCP servers. "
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


async def initial_control(session, notify, *, wait):
    try:
        await session.status()
    except ControlError as error:
        if not wait or not error.waiting_for_idle:
            raise
        notify("desktop_wait_idle")
        deadline = asyncio.get_running_loop().time() + 12
        while asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(1)
            try:
                await session.status()
                return
            except ControlError as pending:
                if not pending.waiting_for_idle:
                    raise
        raise error


shared = Host()


def only_displays(session, names):
    """Keep to the monitors the user allowed; names is empty when all are."""
    if names:
        session.indices = [i for i, d in enumerate(session.displays) if d.device in names]
        if not session.indices:
            raise DesktopError("desktop_agent_no_display")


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


def _decode_screenshot(result) -> bytes:
    """Extract and base64-decode a PNG/JPEG screenshot block from a Freefall tool response."""
    for block in result.get("content", ()):
        if block.get("type") == "image" and block.get("mimeType") in {"image/png", "image/jpeg"}:
            data = block.get("data", "")
            if isinstance(data, str) and 0 < len(data) < 10 * 1024 * 1024:
                try:
                    return base64.b64decode(data, validate=True)
                except binascii.Error:
                    break
    raise DesktopError("desktop_unverified")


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
    displays=None,
    cursor=None,
):
    if plan.action == "choose":
        raise DesktopError("desktop_app_choices", ", ".join(plan.value))
    if plan.action == "missing":
        raise DesktopError("desktop_app_not_found", plan.target)
    if plan.action == "settings_uri":
        if not str(plan.target or "").startswith("ms-settings:"):
            raise DesktopError("desktop_unsupported")
        notify("desktop_acting")
        name = f"Windows Settings ({plan.value})"
        allow_front()
        try:
            (open_website or os.startfile)(plan.target)
        except OSError:
            raise DesktopError("desktop_launch_failed", name) from None
        notify("desktop_verifying")
        deadline = asyncio.get_running_loop().time() + SETTINGS_WAIT
        while not (hwnd := program_window(App("Settings", ""))):
            if asyncio.get_running_loop().time() >= deadline:
                raise DesktopError("desktop_launch_unverified", name)
            await asyncio.sleep(0.25)
        await bring_front(hwnd)
        return "desktop_opened_result", name
    if plan.action == "website":
        url = public_url(plan.value)
        if url is None:
            raise DesktopError("desktop_unsupported")
        notify("desktop_acting")
        if plan.app_id:
            browser = plan.app_id.title()
            try:
                async with asyncio.timeout(30):
                    shown = await launcher(App(plan.app_id, ""), url=str(url), query=plan.target)
            except LookupError:
                raise DesktopError("desktop_app_not_found", browser) from None
            except (OSError, TimeoutError):
                raise DesktopError("desktop_launch_failed", browser) from None
            if shown is None:
                raise DesktopError("desktop_launch_unverified", f"{plan.target} ({browser})")
            return "desktop_opened_result", f"{plan.target} ({browser})"
        allow_front()
        try:
            (open_website or os.startfile)(str(url))
        except OSError:
            raise DesktopError("desktop_launch_failed", plan.target) from None
        return "desktop_website_result", plan.target
    if plan.action == "play":
        notify("desktop_acting")
        address, title = await asyncio.to_thread(play_media.find, plan.target)
        if plan.app_id:  # "ใน Chrome"
            await execute(replace(plan, action="website", target="YouTube", value=address), notify, launcher=launcher)
        else:
            allow_front()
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
            for _ in range(5 if plan.target in ("up", "down") else 1):  # One press is 2 of 100: nobody hears that
                await sysfast.run(sysfast.press_media, plan.target, plan.value[0])
        except sysfast.Unavailable as error:
            raise DesktopError("desktop_media_none", str(error)) from None
        return "desktop_media_result", plan.target
    if plan.action in {"volume", "filepath"}:
        # Windows answers these itself: no Freefall session, no screen reading, no mouse.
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
    if plan.action == "window":
        notify("desktop_acting")
        if isinstance(plan.value, tuple):

            async def open_spot(spot):
                if spot.url:
                    allow_front()
                    (open_website or os.startfile)(spot.url)
                else:
                    await open_app(Command("launch", spot.name, app_id=spot.app_id), notify, launcher)

            names = " + ".join(await arrange.arrange(plan.value, open_spot))
            if all(spot.side for spot in plan.value) and len(plan.value) > 1:
                return "desktop_window_split", names
            placed = plan.value[0].screen or plan.value[0].side
            return "desktop_window_moved" if placed else "desktop_window_result", names
        hwnd = program_window(App(plan.target, plan.app_id)) if plan.target else front_window()
        if not hwnd:
            raise DesktopError("desktop_no_window")
        name = plan.target or window_title(hwnd)
        if not await set_window(hwnd, plan.value):
            raise DesktopError("desktop_unverified")
        return f"desktop_window_{plan.value}", name
    if plan.opens_app:
        # Opening an app is not input: no Freefall session, and the result is read from Windows.
        return await open_app(plan, notify, launcher)
    if plan.action == "switch":  # Found by its program: the title of a player is the song, not "Spotify"
        await open_app(plan, notify, launcher)
        return "desktop_window_result", plan.target
    notify("desktop_connecting")
    typing = plan.action == "launch" and bool(plan.value)
    listing = asyncio.ensure_future(apps()) if plan.action == "launch" else None

    async def listed():
        try:
            return plan.target.casefold() in await listing
        except (TimeoutError, OSError, UnicodeError):
            return False

    try:
        async with asyncio.timeout(72 if typing else 51), connect() as session:
            await initial_control(
                session, notify, wait=plan.action not in {"status", "screen", "screenshot"}
            )
            if plan.action == "status":
                return "desktop_ready", ", ".join(sorted(session.tools))
            if plan.action == "scroll":
                from .freefall import drive

                only_displays(session, displays)
                return await drive.scroll(session, plan, notify, pause, cursor)
            if plan.action == "tab":
                from .freefall import tabs

                return await tabs.close(session, plan.target, notify)
            if plan.action == "shortcut":
                await desktop_shortcuts.face(plan.target, plan.app_id)
            notify("desktop_observing")

            async def inspect():
                result = await session.call("Snapshot", use_vision=False, use_ui_tree=True)
                return snapshot_text(result)

            async def action(tool, **kwargs):
                original_target = session.target if plan.action == "shortcut" else None
                if pause and await pause(session) and snapshot:
                    observed = await inspect()
                    if (
                        focused_window(observed) != focused_window(snapshot)
                        or observed.partition("UI Tree:")[2] != snapshot.partition("UI Tree:")[2]
                    ):
                        raise DesktopError("desktop_resume_check")
                await session.status()
                if plan.action == "shortcut":
                    if session.target != original_target:
                        raise DesktopError("desktop_target")
                    desktop_shortcuts.check_focus(session, plan.target)
                notify("desktop_acting")
                notify("desktop_mouse_busy")
                sign = {"Click": "click", "Type": "type", "Shortcut": "key", "Move": "glide"}.get(tool)
                if cursor and sign:
                    if kwargs.get("drag"):
                        cursor("press", *kwargs["from_loc"])
                    cursor(sign, *kwargs.get("loc", (0, 0)))
                try:
                    return await session.call(tool, **kwargs)
                finally:
                    notify("desktop_mouse_done")
                    if cursor and sign:
                        cursor("release" if kwargs.get("drag") else "rest", 0, 0)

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
                result = await session.call("Screenshot", use_annotation=False)
                return "desktop_screenshot_result", _decode_screenshot(result)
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
                for _ in range(4):  # Just started, it is still bringing back the tabs of last time
                    earlier, before = before, await editor_state(handle)
                    if before == earlier:
                        break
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
            if plan.action == "shortcut":
                await action("Shortcut", shortcut=plan.target)
                return "desktop_shortcut_sent", plan.target
            if not window.casefold().endswith("notepad"):
                raise DesktopError("desktop_target")
            if plan.action == "click":
                point = target_coordinate(snapshot, {plan.target})
                if point is None:
                    raise DesktopError("desktop_unverified")
                await action("Click", loc=point)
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
        LOG.warning("Freefall: the real cause behind \"did not connect\"", exc_info=True)
        raise DesktopError("desktop_missing") from None
    finally:
        if listing is not None and not listing.done():
            listing.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await listing
