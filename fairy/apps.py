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
from contextlib import suppress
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
$items = @($folder.Items() | ForEach-Object { [pscustomobject]@{ n = $_.Name; i = $_.Path } })
$desktopLinks = @(
    $shell = New-Object -ComObject WScript.Shell
    foreach ($location in 'DesktopDirectory', 'CommonDesktopDirectory') {
        $directory = [Environment]::GetFolderPath($location)
        if (!$directory -or $directory -notmatch '^[A-Za-z]:\\') { continue }
        foreach ($link in (Get-ChildItem -LiteralPath $directory -File -Filter '*.lnk' -ErrorAction SilentlyContinue)) {
            try {
                $entry = $shell.CreateShortcut($link.FullName)
                if (!$entry.Arguments -and $entry.TargetPath -match '^[A-Za-z]:\\.+\.exe$') {
                    [pscustomobject]@{ n = $link.BaseName; i = $entry.TargetPath; desktop = $true }
                }
            } catch { continue }
        }
    }
)
$items += $desktopLinks
ConvertTo-Json -Compress -InputObject @($items)
"""


def registered_apps():
    """Discover executables in Windows App Paths, including apps without Start tiles."""
    found = {}
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(
                    hive,
                    r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths",
                    0,
                    winreg.KEY_READ | view,
                ) as root:
                    for index in range(winreg.QueryInfoKey(root)[0]):
                        try:
                            name = winreg.EnumKey(root, index)
                            with winreg.OpenKey(root, name) as entry:
                                raw, _ = winreg.QueryValueEx(entry, "")
                            path = Path(os.path.expandvars(raw.strip().strip('"')))
                            if (
                                path.is_absolute()
                                and re.fullmatch(r"[A-Za-z]:", path.drive)
                                and path.suffix.casefold() == ".exe"
                                and path.is_file()
                                and not NOT_APP_NAME.search(name)
                            ):
                                found.setdefault(name.casefold(), App(Path(name).stem, str(path)))
                        except (OSError, AttributeError, TypeError, ValueError):
                            continue
            except OSError:
                continue
    return tuple(found.values())


def read_installed():
    """Start menu apps, plain desktop executable shortcuts and registry entries."""
    try:
        output = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", APPS_SCRIPT],
            capture_output=True,
            timeout=20,
            stdin=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        ).stdout
        rows = json.loads(output.decode("utf-8", "replace") or "[]")
    except (OSError, ValueError, subprocess.SubprocessError):
        # Registry App Paths remain usable when the shell catalog is unavailable.
        rows = []
    found = {}
    for row in rows if isinstance(rows, list) else [rows]:
        name, app_id = str(row.get("n") or "").strip(), str(row.get("i") or "").strip()
        if not name or not app_id or NOT_APP_NAME.search(name) or NOT_APP_ID.search(app_id):
            continue
        if row.get("desktop"):
            path = Path(app_id)
            if (
                not re.fullmatch(r"[A-Za-z]:\\.+\.exe", app_id, re.I)
                or re.search(r"uninstall|unins\d*\.exe$", path.name, re.I)
                or not path.is_file()
            ):
                continue
        found.setdefault(name.casefold(), App(name, app_id))
    for app in registered_apps():
        found.setdefault(app.name.casefold(), app)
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
            self.ready.clear()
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

    def retry_missing(self, query):
        """Refresh an already warm catalog once on a miss, coalescing concurrent reads."""
        if time.monotonic() - self.stamp > 5:
            self.refresh()
        self.ready.wait(10)
        return resolve(query, self.apps)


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
    if re.fullmatch(r"[^\\/:]+\.exe", query, re.I):
        named = [a for a in apps if Path(a.app_id).name.casefold() == query.casefold()]
        if len(named) == 1:
            return named[0], []
        if len(named) > 1:
            return None, [a.name for a in named[:4]]
        query = Path(query).stem
    wanted = key(query)
    if not wanted:
        return None, []
    by_key = {}
    for app in apps:
        by_key.setdefault(key(app.name), app)
    names = [query]
    alias = ALIAS_KEYS.get(wanted)
    if alias is None:
        exact = [a for a in apps if a.name.casefold() == query.casefold()]
        if len(exact) == 1:
            return exact[0], []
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


def own_boxes():
    """Rectangles of Fairy's own windows in physical pixels. What lets every click through, such as a ring, covers nothing."""
    boxes = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        rect = wintypes.RECT()
        if (
            user32.IsWindowVisible(hwnd) and window_pid(hwnd) == os.getpid() and not user32.GetWindowLongW(hwnd, -20) & 0x20
            and user32.GetWindowRect(hwnd, ctypes.byref(rect))
        ):
            boxes.append((rect.left, rect.top, rect.right, rect.bottom))
        return True

    user32.EnumWindows(visit, 0)
    return boxes


def foreground():
    return int(user32.GetForegroundWindow() or 0)


def window_pid(hwnd: int) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return int(pid.value)


def window_process_paths(hwnd):
    """Return the root and child process images, including UWP hosted apps."""
    paths = set()
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @callback_type
    def visit(child, _):
        path = process_path(window_pid(child))
        if path:
            paths.add(path)
        return True

    visit(hwnd, 0)
    user32.EnumChildWindows(wintypes.HWND(hwnd), visit, 0)
    return paths


def window_pids(hwnd):
    """The window's process and, for a Store app, whose window is a frame of another process, the app inside it."""
    found = {window_pid(hwnd)}
    if Path(process_path(*found)).stem.casefold() == "applicationframehost":
        callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        visit = callback_type(lambda child, _: found.add(window_pid(child)) or True)
        user32.EnumChildWindows(wintypes.HWND(hwnd), visit, 0)
    return found - {0}


def window_belongs(app, hwnd, title, path):
    if belongs(app, title, path):
        return True
    if Path(path).stem.casefold() == "applicationframehost":
        return any(belongs(app, title, child) for child in window_process_paths(hwnd))
    return False


# Words many programs carry: "launcher" alone would show Epic Games Launcher for Minecraft Launcher
GENERIC = frozenset(
    "app control free game games launcher manager microsoft monitor panel player studio tool tools windows".split()
)


def belongs(app, title, path):
    """Whether a window looks like the app: its title or program file shares the app's name."""
    stem = key(Path(path).stem) if path else ""
    if app.app_id.casefold().startswith("microsoft.windowscalculator_"):
        # A browser tab or chat title mentioning Calculator isn't Calculator.
        return stem in {"calculator", "calculatorapp", "calc"}
    target = Path(app.app_id).stem if "\\" in app.app_id else ""
    if target and stem and key(target) == stem:
        return True
    have = set(words(title)) | ({stem} if stem else set())
    significant = [
        word for word in words(app.name) if len(word) > 2 and not word.isdigit() and word not in GENERIC
    ]
    if not significant:  # "LM Studio": only the whole name tells it apart
        whole = key(app.name)
        return bool(whole) and (whole in stem or whole in key(title))
    return any(word in have or word in stem for word in significant)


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
    path = Path(app.app_id)
    if path.is_absolute() and path.suffix.casefold() == ".exe" and path.is_file():
        subprocess.Popen(
            [str(path)],
            cwd=str(path.parent),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return
    # The Start menu opens every entry, store app or shortcut, through its AppUserModelID.
    os.startfile("shell:AppsFolder\\" + app.app_id)


def program_window(app, skip=()):
    """The app's nearest open window. Judged by its program, never by a title another app can carry."""
    pinned = None
    for hwnd, (_, path) in app_windows().items():  # Front to back
        if hwnd in skip or window_pid(hwnd) == os.getpid():
            continue
        hosted = Path(path).stem.casefold() == "applicationframehost"
        if any(belongs(app, "", p) for p in (window_process_paths(hwnd) if hosted else (path,))):
            if not user32.GetWindowLongW(wintypes.HWND(hwnd), -20) & 0x8:
                return hwnd
            pinned = pinned or hwnd  # Kept above the others, such as a mini player: only if there is no main window
    return pinned


def allow_front():
    """Let Fairy, or a program it is about to start, come to the front.

    Windows allows that only after input of one's own. An empty mouse event (no movement, no button) counts;
    the tag tells Fairy's monitor that it is not the user."""
    from .freefall._win32 import OUR_TAG

    user32.mouse_event(0, 0, 0, 0, ctypes.c_size_t(OUR_TAG))
    user32.AllowSetForegroundWindow(-1)


async def bring_front(hwnd):
    """Show a window that is already open. False if Windows did not allow it."""
    window = wintypes.HWND(hwnd)
    if foreground() != hwnd:
        if user32.IsIconic(window):
            user32.ShowWindowAsync(window, 9)
        for attempt in range(65):  # Notepad needs over a second; giving up sooner opens a second window
            if attempt % 8 == 0:  # Again, as the user's own mouse may have come in between
                allow_front()
                user32.SetForegroundWindow(window)
            if foreground() == hwnd:
                return True
            await asyncio.sleep(0.04)
    return foreground() == hwnd


def front_window(skip=()):
    """The window in use. A typed request leaves Fairy's own in front, and that is never the one meant."""
    others = [h for h in app_windows() if h not in skip and window_pid(h) != os.getpid()]  # Front to back
    front = foreground()
    if front in others:
        return front
    for hwnd in others:
        window = wintypes.HWND(hwnd)
        if not user32.IsIconic(window) and not user32.GetWindowLongW(window, -20) & 0x8:  # Not one pinned above the rest
            return hwnd
    return None


async def set_window(hwnd, state):
    """Make a window "minimized" or "maximized". False if Windows did not, as for a program run as administrator."""
    window = wintypes.HWND(hwnd)
    code, reached = (6, user32.IsIconic) if state == "minimized" else (3, user32.IsZoomed)
    if state == "maximized":
        await bring_front(hwnd)
    user32.ShowWindowAsync(window, code)
    for _ in range(40):
        if reached(window):
            return True
        await asyncio.sleep(0.05)
    return False


_ahead = {}  # app_id: the thread that opens it while its order is still being spoken


def open_ahead(app):
    """Open an app on a thread of its own. launch() waits for that, so the order itself starts no second copy."""

    def work():
        with suppress(OSError, LookupError):  # The order tries again, and tells
            asyncio.run(launch(app))

    if (thread := _ahead.get(app.app_id)) and thread.is_alive():
        return
    _ahead[app.app_id] = thread = threading.Thread(target=work, name="fairy-open-ahead", daemon=True)
    thread.start()


async def launch(app, *, url=None, query=None, timeout=20.0):
    """Show an app, reusing its open window, and return that window's title. None if no window appeared."""
    ahead = _ahead.get(app.app_id)
    while ahead and ahead is not threading.current_thread() and ahead.is_alive():
        await asyncio.sleep(0.05)
    before, front = app_windows(), foreground()
    if url is None and query is None and (hwnd := program_window(app)) and await bring_front(hwnd):
        return window_title(hwnd) or app.name
    allow_front()
    start(app, url)
    began = time.monotonic()
    while (waited := time.monotonic() - began) < timeout:
        await asyncio.sleep(0.25)
        now, current = app_windows(), foreground()
        for hwnd, (title, path) in now.items():
            if not window_belongs(app, hwnd, title, path):
                continue
            if query is not None:
                # A search is shown once a browser window title carries the query.
                shown = query.casefold() in title.casefold()
            else:
                # The window in front before may only mention the app, as a browser tab does: the app's own comes first
                shown = hwnd not in before or hwnd == current and (hwnd != front or waited > 8)
            # Windows may leave a new window behind the others. A start screen that closes meanwhile is not the app
            if shown and (await bring_front(hwnd) or user32.IsWindow(wintypes.HWND(hwnd))):
                return title
    return None
