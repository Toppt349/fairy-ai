"""Installed Windows apps: Start menu discovery, Thai/English name matching and verified launch."""

import asyncio
import ctypes
import difflib
import json
import os
import re
import subprocess
import threading
import time
import winreg
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus


@dataclass(frozen=True)
class App:
    name: str
    app_id: str


# Spoken and Thai names map to words that appear in the Start menu entry.
ALIASES = {
    "โน้ตแพด": "notepad",
    "โน๊ตแพด": "notepad",
    "โน้ตแพ็ด": "notepad",
    "เครื่องคิดเลข": "calculator",
    "แคลคูเลเตอร์": "calculator",
    "โปรแกรมวาดรูป": "paint",
    "เครื่องมือระบายสี": "paint",
    "เพนต์": "paint",
    "เพ้นท์": "paint",
    "โครม": "google chrome",
    "กูเกิลโครม": "google chrome",
    "กูเกิ้ลโครม": "google chrome",
    "chrome": "google chrome",
    "เอดจ์": "microsoft edge",
    "edge": "microsoft edge",
    "ไฟร์ฟอกซ์": "firefox",
    "เบรฟ": "brave",
    "โอเปร่า": "opera",
    "ไลน์": "line",
    "สปอติฟาย": "spotify",
    "สปอทิฟาย": "spotify",
    "ดิสคอร์ด": "discord",
    "ดิสคอร์ท": "discord",
    "สตีม": "steam",
    "เทเลแกรม": "telegram",
    "วอทส์แอป": "whatsapp",
    "ซูม": "zoom",
    "ทีมส์": "microsoft teams",
    "เอาต์ลุก": "outlook",
    "เวิร์ด": "word",
    "เอ็กเซล": "excel",
    "พาวเวอร์พอยต์": "powerpoint",
    "วีเอสโค้ด": "visual studio code",
    "vscode": "visual studio code",
    "vs code": "visual studio code",
    "โอบีเอส": "obs studio",
    "obs": "obs studio",
    "แอลเอ็มสตูดิโอ": "lm studio",
    "ดาวินชี": "davinci resolve",
    "ดาวินชีรีโซล์ฟ": "davinci resolve",
    "เบลนเดอร์": "blender",
    "คล็อด": "claude",
    "แชตจีพีที": "chatgpt",
    "แชทจีพีที": "chatgpt",
    "ไฟล์เอ็กซ์พลอเรอร์": "file explorer",
    "explorer": "file explorer",
    "ตัวสำรวจไฟล์": "file explorer",
    "ตั้งค่า": "settings",
    "การตั้งค่า": "settings",
    "แผงควบคุม": "control panel",
    "ตัวจัดการงาน": "task manager",
    "ทาสก์แมเนเจอร์": "task manager",
    "เทอร์มินัล": "terminal",
    "พรอมต์คำสั่ง": "command prompt",
    "cmd": "command prompt",
    "พาวเวอร์เชลล์": "powershell",
    "กล้อง": "camera",
    "รูปภาพ": "photos",
    "นาฬิกา": "clock",
    "ปฏิทิน": "calendar",
    "เครื่องมือสนิป": "snipping tool",
    "สนิปปิ้งทูล": "snipping tool",
    "ไมโครซอฟท์สโตร์": "microsoft store",
    "สโตร์": "microsoft store",
    "มายคราฟ": "minecraft launcher",
    "minecraft": "minecraft launcher",
    "โรบล็อกซ์": "roblox player",
    "roblox": "roblox player",
    "เอพิค": "epic games launcher",
    "epic": "epic games launcher",
    "เก็นชิน": "genshin impact",
    "เกนชิน": "genshin impact",
    "เดดล็อก": "deadlock",
    "โอเวอร์วอทช์": "overwatch",
    "ไพธอน": "python",
    "มีเดียเพลเยอร์": "media player",
    "ตัวเล่นสื่อ": "media player",
}
BROWSERS = {
    "google chrome": "chrome.exe",
    "microsoft edge": "msedge.exe",
    "firefox": "firefox.exe",
    "brave": "brave.exe",
    "opera": "opera.exe",
}
# Start menu entries that are documents, links or uninstallers rather than apps.
NOT_APP_ID = re.compile(r"^(?:https?|file)://|\.(?:chm|html?|url|txt|pdf|md|rtf)$", re.I)
NOT_APP_NAME = re.compile(r"uninstall|ถอนการติดตั้ง", re.I)
# Letters, digits and Thai combining marks, so vowels and tone marks stay inside the word.
WORD = re.compile("(?:[^\\W_]|[ัิ-ฺ็-๎])+")


def key(text):
    return "".join(WORD.findall(text.casefold()))


def words(text):
    return WORD.findall(text.casefold())


ALIAS_KEYS = {key(name): target for name, target in ALIASES.items()}

APPS_SCRIPT = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$folder = (New-Object -ComObject Shell.Application).NameSpace('shell:AppsFolder')
$items = $folder.Items() | ForEach-Object { [pscustomobject]@{ n = $_.Name; i = $_.Path } }
ConvertTo-Json -Compress -InputObject @($items)
"""


def read_installed():
    """Every Start menu app with its AppUserModelID, the ID the Start menu itself launches."""
    output = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", APPS_SCRIPT],
        capture_output=True,
        timeout=20,
        stdin=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    ).stdout
    rows = json.loads(output.decode("utf-8", "replace") or "[]")
    found = {}
    for row in rows if isinstance(rows, list) else [rows]:
        name, app_id = str(row.get("n") or "").strip(), str(row.get("i") or "").strip()
        if not name or not app_id or NOT_APP_NAME.search(name) or NOT_APP_ID.search(app_id):
            continue
        found.setdefault(name.casefold(), App(name, app_id))
    return tuple(found.values())


class Catalog:
    """Start menu apps, read in the background and refreshed when old or when a name is missing."""

    def __init__(self, reader=read_installed, max_age=600):
        self.reader = reader
        self.max_age = max_age
        self.apps: tuple[App, ...] = ()
        self.stamp = 0.0
        self.ready = threading.Event()
        self.lock = threading.Lock()
        self.loading = False

    def refresh(self):
        with self.lock:
            if self.loading:
                return
            self.loading = True
        threading.Thread(target=self.load, name="Fairy app catalog", daemon=True).start()

    def load(self):
        try:
            apps = self.reader()
        except (OSError, ValueError, subprocess.SubprocessError):
            apps = None
        with self.lock:
            if apps:
                self.apps, self.stamp = tuple(apps), time.monotonic()
            self.loading = False
        self.ready.set()

    def get(self, wait=3.0):
        if not self.ready.is_set():
            self.refresh()
            self.ready.wait(wait)
        elif time.monotonic() - self.stamp > self.max_age:
            self.refresh()
        return self.apps


installed = Catalog()


def candidates(query, apps):
    """Apps whose name contains every word of the query, fewest extra words first."""
    asked = words(query)
    if not asked:
        return []
    scored = []
    for app in apps:
        have = words(app.name)
        if all(word in have for word in asked):
            scored.append((len(have), app))
    if not scored:
        return []
    best = min(size for size, _ in scored)
    return [app for size, app in scored if size == best]


def resolve(query, apps):
    """Return (app, alternatives). app is None when nothing or several apps fit the name."""
    query = query.strip(" \t\"'“”‘’.,!?。？")
    if not query or len(query) > 60 or not apps:
        return None, []
    wanted = key(query)
    if not wanted:
        return None, []
    by_key = {}
    for app in apps:
        by_key.setdefault(key(app.name), app)
    names = [query]
    alias = ALIAS_KEYS.get(wanted)
    if alias is None and len(wanted) >= 4:
        close = difflib.get_close_matches(wanted, list(ALIAS_KEYS), n=1, cutoff=0.8)
        alias = ALIAS_KEYS[close[0]] if close else None
    if alias:
        names.insert(0, alias)
    for name in names:
        if app := by_key.get(key(name)):
            return app, []
        found = candidates(name, apps)
        if len(found) == 1:
            return found[0], []
        if found:
            return None, [app.name for app in found[:4]]
    # Spelling slips such as "spotfy" or a mis-heard word, only for names long enough to be safe.
    if len(wanted) >= 4:
        close = difflib.get_close_matches(wanted, list(by_key), n=3, cutoff=0.84)
        if len(close) == 1 or (
            close and difflib.SequenceMatcher(None, wanted, close[0]).ratio() >= 0.92
        ):
            return by_key[close[0]], []
        if close:
            return None, [by_key[name].name for name in close]
    return None, []


def known(query):
    """Whether the words name a well-known app, installed here or not."""
    wanted = key(query)
    return wanted in ALIAS_KEYS or wanted in {key(name) for name in ALIAS_KEYS.values()}


def nearest(query, apps, count=3):
    wanted = key(query)
    scored = sorted(
        ((difflib.SequenceMatcher(None, wanted, key(app.name)).ratio(), app.name) for app in apps),
        reverse=True,
    )
    return [name for score, name in scored[:count] if score >= 0.5]


# --- launching and checking the result on screen -------------------------------------------

user32 = ctypes.windll.user32 if os.name == "nt" else None
kernel32 = ctypes.windll.kernel32 if os.name == "nt" else None
dwmapi = ctypes.windll.dwmapi if os.name == "nt" else None


def process_path(pid):
    handle = kernel32.OpenProcess(0x1000, False, pid)
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(1024)
        buffer = ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return buffer.value
        return ""
    finally:
        kernel32.CloseHandle(handle)


def window_title(hwnd):
    length = user32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


def app_windows():
    """Visible, uncloaked top-level app windows: {hwnd: (title, process path)}."""
    found = {}

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, 4):
            return True
        if user32.GetWindowLongW(hwnd, -20) & 0x80:  # WS_EX_TOOLWINDOW
            return True
        cloaked = wintypes.DWORD()
        dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
        title = window_title(hwnd)
        if cloaked.value or not title:
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        found[int(hwnd)] = (title, process_path(pid.value))
        return True

    user32.EnumWindows(visit, 0)
    return found


def foreground():
    return int(user32.GetForegroundWindow() or 0)


def window_pid(hwnd: int) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return int(pid.value)


def belongs(app, title, path):
    """Whether a window looks like the app: its title or program file shares the app's name."""
    stem = key(Path(path).stem) if path else ""
    target = Path(app.app_id).stem if "\\" in app.app_id else ""
    if target and stem and key(target) == stem:
        return True
    have = set(words(title)) | ({stem} if stem else set())
    significant = [word for word in words(app.name) if len(word) > 2 and not word.isdigit()]
    return bool(significant) and any(word in have or word in stem for word in significant)


def browser_path(app):
    exe = BROWSERS.get(app.name.casefold())
    if not exe:
        return None
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(
                hive, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}"
            ) as entry:
                path = winreg.QueryValue(entry, None).strip('"')
        except OSError:
            continue
        if Path(path).is_file():
            return path
    return None


def search_url(text):
    return "https://www.google.com/search?q=" + quote_plus(text)


def start(app, url=None):
    if url:
        path = browser_path(app)
        if path is None:
            raise LookupError(app.name)
        subprocess.Popen(
            [path, url],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.DETACHED_PROCESS,
        )
        return
    # The Start menu opens every entry, store app or shortcut, through its AppUserModelID.
    os.startfile("shell:AppsFolder\\" + app.app_id)


async def launch(app, *, url=None, query=None, timeout=20.0):
    """Open an app and return the title of the window it showed. None if no window appeared."""
    before, front = app_windows(), foreground()
    start(app, url)
    if query is None and front in before and belongs(app, *before[front]):
        # Already the window in front: nothing new can appear, and the user can see it.
        return before[front][0]
    deadline = time.monotonic() + timeout
    seen_new = None
    while time.monotonic() < deadline:
        await asyncio.sleep(0.25)
        now, current = app_windows(), foreground()
        for hwnd, (title, path) in now.items():
            fresh = hwnd not in before or before[hwnd][0] != title
            if query is not None:
                # A search is shown once a browser window title carries the query.
                if belongs(app, title, path) and query.casefold() in title.casefold():
                    return title
                continue
            if hwnd == current and current != front and (fresh or belongs(app, title, path)):
                return title
            if hwnd not in before and belongs(app, title, path):
                seen_new = title
        if seen_new:
            return seen_new
    return None
