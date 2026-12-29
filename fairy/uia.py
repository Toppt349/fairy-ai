"""Drive a control through its UI Automation pattern, without moving the mouse.

Only used when the control can be found again by its name at the place the screen reading gave, and its pattern
accepts the action. Every method returns a short receipt, or None when the mouse (or the keyboard) must be used
instead: a game or a canvas, a password box, a control that moved or has another name, or no library installed.
Set FAIRY_UIA=0 to switch this path off.
"""

import asyncio
import ctypes
import logging
import os
import re
import sys
import threading
import time
from ctypes import wintypes
from urllib.parse import quote

from . import apps
from .desktop_errors import ControlError

LOG = logging.getLogger("fairy.desktop_control")  # Same file as the Freefall log
# A scan makes some 2,000 short calls and queues behind the animating window after each: 4.1 s at the default 0.005, 1 s so
sys.setswitchinterval(0.0005)
INVISIBLE = re.compile("[​-‏⁠﻿]")
SCAN_SECONDS = 2.5  # Without the names a model must guess from the picture, which takes longer and goes wrong
SCAN_ELEMENTS = 45
BULK_ELEMENTS = 400  # One bulk read costs about the same for 40 controls or 400; the goal picks which ones the model sees
BULK_DEPTH = 60  # Web and Electron pages nest their buttons 20 to 40 levels deep
SCAN_BUDGET = 1.5  # A crowded Spotify page takes about 1 s while Fairy's window animates; a walk cut short misses the results
SCAN_TEXTS = 12  # A result shown as text (a calculator display) must be readable, but a page of text must not crowd out the buttons
SLOW_PAUSE = 60  # Longest pause, in seconds, after a window could not be read; the first ones are short: it may only be starting
ROLES = {
    "ButtonControl": "button", "EditControl": "edit", "CheckBoxControl": "check box",
    "RadioButtonControl": "radio button", "ComboBoxControl": "combo box", "ListItemControl": "list item",
    "MenuItemControl": "menu item", "TabItemControl": "tab item", "HyperlinkControl": "hyperlink",
    "TreeItemControl": "tree item", "DocumentControl": "document", "SliderControl": "slider",
    "SplitButtonControl": "split button", "TextControl": "text",
}  # fmt: skip
ACTION_SECONDS = (
    3.0  # An Invoke that opens a dialog may not return until it closes: the click still happened
)

# Native equivalents of one ordinary activation on a named control.
EXACT_ACTIONS = {
    "button": ("GetInvokePattern", "Invoke"),
    "menu item": ("GetInvokePattern", "Invoke"),
    "hyperlink": ("GetInvokePattern", "Invoke"),
    "tab item": ("GetSelectionItemPattern", "Select"),
    "list item": ("GetSelectionItemPattern", "Select"),
    "radio button": ("GetSelectionItemPattern", "Select"),
    "check box": ("GetTogglePattern", "Toggle"),
    "edit": (None, "SetFocus"),
}

VIDEO = re.compile(r"/(?:watch/?\?(?:.*&)?v=|videos?/)([\w-]{6,})")  # Not /shorts/: people count those apart
# A moment in a video, an entry shown under a playlist, the player's own "Next (SHIFT+n)" and the button of an advertisement
NO_TITLE = re.compile(r"^\d+(?::\d+)+|·\s*\d+(?::\d+)+$|shift\s*\+|^(?:watch(?: now)?|ดู(?:เลย|วิดีโอ)?|รับชม)$", re.I)
MOMENT = re.compile(r"\d+\s*(?:second|minute|hour|วินาที|นาที|ชั่วโมง)", re.I)  # "2 seconds In this tutorial you will learn ..."
ROW_TYPES = {"DataItemControl", "ListItemControl", "TreeItemControl"}
_worker = threading.local()


def control_id(control):
    """Ignore dynamic free text and unsupported UIA properties."""
    try:
        value = getattr(control, "AutomationId", "")
        return value if isinstance(value, str) and re.fullmatch(r"[\w.:-]{1,96}", value) else ""
    except Exception:
        return ""


def _row_label(control):
    if getattr(control, "IsPassword", False):
        return ""
    label = " ".join((control.Name or "").split())
    return label if len(label) <= 100 else ""


def enabled() -> bool:
    return os.environ.get("FAIRY_UIA", "1") != "0"


def same_name(seen: str, wanted: str) -> bool:
    seen, wanted = INVISIBLE.sub("", seen or "").strip(), INVISIBLE.sub("", wanted or "").strip()
    # Fairy's list cuts a name at 60 characters and labels an empty one "(no label)"
    return bool(seen and wanted) and (seen.startswith(wanted) or wanted.startswith(seen))


def listed_name(name):
    """A control's name as it stands in Fairy's list of the screen. The list is made with this too: two ways to cut a long
    name differed, and that control was never pressed."""
    return INVISIBLE.sub("", " ".join((name or "").replace('"', "'").split())).strip()[:60].strip()


def _pattern(control, getter):
    """The pattern, or None: a typed control only has the getters of its own patterns."""
    try:
        return (getattr(control, getter, None) or (lambda: None))()
    except Exception:  # noqa: BLE001 - the control went away while it was read
        return None


def _page_unread(screen):
    """Chrome lists what is on a page only after the first question: until then there is the toolbar and a page without
    a name, and a model that has to choose from that takes a toolbar button."""
    return ') document ""' in screen and not re.search(r'\) document "[^"]', screen)


def _app_key(title: str) -> str:
    """Stable app suffix (e.g. 'Google Chrome' from 'Video - YouTube - Google Chrome') for slow-window caching."""
    clean = (title or "").strip()
    if not clean:
        return ""
    for sep in (" - ", " — ", " – "):
        if sep in clean:
            tail = clean.rsplit(sep, 1)[-1].strip()
            if len(tail) >= 3:
                return tail.casefold()
    return clean.casefold()


def _foreground_title() -> str:
    """Fast Win32 foreground window title lookup (no COM/UIA overhead)."""
    if os.name != "nt":
        return ""
    try:
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        if not hwnd:
            return ""
        buf = ctypes.create_unicode_buffer(256)
        length = ctypes.windll.user32.GetWindowTextW(hwnd, buf, 256)
        return buf.value.strip() if length > 0 else ""
    except Exception:  # noqa: BLE001
        return ""


class _Cached:
    """A node of a window read in one call, with the attributes the scan needs. live() is the real control."""

    PROPERTIES = (30001, 30002, 30003, 30005, 30008, 30010, 30011, 30019, 30022, 30036, 30086)

    def __init__(self, ua, element):
        self.ua, self.element = ua, element
        self.IsOffscreen = False  # The read leaves these out
        self.ControlTypeName = ua.ControlTypeNames.get(element.CachedControlType, "")

    Name = property(lambda self: self.element.CachedName or "")
    ProcessId = property(lambda self: self.element.CachedProcessId)
    BoundingRectangle = property(lambda self: self.element.CachedBoundingRectangle)
    HasKeyboardFocus = property(lambda self: bool(self.element.CachedHasKeyboardFocus))
    AutomationId = property(lambda self: self.element.CachedAutomationId or "")
    IsPassword = property(lambda self: bool(self.element.CachedIsPassword))
    IsEnabled = property(lambda self: bool(self.element.CachedIsEnabled))
    ToggledOn = property(lambda self: self.element.GetCachedPropertyValue(30086) == 1)

    @classmethod
    def read(cls, ua, hwnd):
        raw = ua.uiautomation._AutomationClient.instance().IUIAutomation
        request = raw.CreateCacheRequest()
        for number in cls.PROPERTIES:
            request.AddProperty(number)
        request.TreeScope = 7  # The window and everything under it
        request.TreeFilter = raw.CreatePropertyCondition(30022, False)
        return cls(ua, raw.ElementFromHandleBuildCache(hwnd, request))

    def GetChildren(self):
        group = self.element.GetCachedChildren()
        return [type(self)(self.ua, group.GetElement(i)) for i in range(group.Length)] if group else []

    def live(self):
        return self.ua.Control.CreateControlFromElement(self.element)

    def GetValuePattern(self):
        return _pattern(self.live(), "GetValuePattern")

    def GetSelectionItemPattern(self):
        if self.element.GetCachedPropertyValue(30036):
            return _pattern(self.live(), "GetSelectionItemPattern")


class _Linked(_Cached):
    """The same, with the address of every link."""

    PROPERTIES = (*_Cached.PROPERTIES, 30045)
    Address = property(lambda self: self.element.GetCachedPropertyValue(30045) or "")


class Internal:
    def __init__(self, automation=None):
        self._automation = automation
        self.clock = time.monotonic
        self._slow = {}  # Window title -> until when to skip the scan
        self._misses = {}  # Window title -> failed scans in a row
        self._pages = set()  # Titles of windows whose page was waited for
        self._paths = {}  # Per-session hints only. No COM objects, names, values or images.
        self._fail_until = 0.0  # Short global backoff when foreground title is unavailable
        self.pressed = True  # Whether the last invoke_exact may have pressed something

    # The thread of the last press, for all jobs: while one hangs behind the dialog it opened, there is no second
    pressing = None

    def _missed(self, title):
        for name in {title, _app_key(title)} - {""}:
            count = self._misses[name] = self._misses.get(name, 0) + 1
            self._slow[name] = self.clock() + min(SLOW_PAUSE, 0.5 * 4 ** (count - 1))

    def library(self):
        if self._automation is None:
            try:
                import uiautomation
            except ImportError:
                return None
            self._automation = uiautomation
        return self._automation

    def _tree(self, window):
        """The window read in one call, or the window itself when that is not possible."""
        try:
            return _Cached.read(self.library(), window.NativeWindowHandle)
        except Exception:  # noqa: BLE001 - no bulk read here: walk control by control
            return window

    async def click(self, name: str, x: int, y: int) -> str | None:
        return await self._run(self._click, name, x, y)

    def _by_id(self, hwnd, pid, role, aid, bounds, stopped):
        root = self.library().GetForegroundControl()
        if not root or root.NativeWindowHandle != hwnd or root.ProcessId != pid:
            return None, None
        key = (hwnd, pid, role, aid)
        deadline = self.clock() + SCAN_BUDGET
        seen = 0

        pids = {pid} | apps.window_pids(hwnd)

        def matches(node):
            if node.ProcessId not in pids or ROLES.get(node.ControlTypeName) != role or control_id(node) != aid:
                return False
            rect = node.BoundingRectangle
            return (rect.left, rect.top, rect.right, rect.bottom) == bounds

        tree = self._tree(root)
        if tree is not root:
            hits, nodes = [], [tree]
            while nodes:
                if stopped.is_set():
                    raise TimeoutError
                for node in nodes.pop().GetChildren():
                    if matches(node):
                        hits.append(node)
                    if node.ControlTypeName != "ButtonControl":
                        nodes.append(node)
            return (hits[0].live(), None) if len(hits) == 1 else (None, None)

        def children(node):
            if stopped.is_set() or self.clock() > deadline:
                raise TimeoutError
            return node.GetChildren()

        # An index is a hint, never proof. Resolve the siblings anew and reject ambiguity.
        cached = self._paths.pop(key, None)
        if cached and self.clock() - cached[0] < 60:
            parent = root
            for index in cached[1]:
                group = children(parent)
                if index >= len(group):
                    break
                parent = group[index]
            else:
                hits = [c for c in children(parent) if matches(c)]
                if len(hits) == 1:
                    return hits[0], (key, cached[1])

        def walk(parent, path):
            nonlocal seen
            if len(path) > 14:
                return
            for index, node in enumerate(children(parent)):
                seen += 1
                if seen > 350 or stopped.is_set() or self.clock() > deadline:
                    raise TimeoutError
                if node.IsOffscreen:
                    continue
                if matches(node):
                    yield node, (key, path)
                if node.ControlTypeName != "ButtonControl":
                    yield from walk(node, path + (index,))

        found = walk(root, ())
        first = next(found, None)
        return first if first and next(found, None) is None else (None, None)

    def _by_place(self, hwnd, pid, role, name, bounds, stopped):
        """The one control with this role, name and rectangle. Chromium apps such as Spotify answer
        "what is at this point" with their outer frame only, so the point cannot find it."""
        root = self.library().GetForegroundControl()
        if not root or root.NativeWindowHandle != hwnd or root.ProcessId != pid:
            return None
        tree = self._tree(root)
        if tree is root:
            return None
        pids = {pid} | apps.window_pids(hwnd)
        hits, nodes = [], [tree]
        while nodes:
            if stopped.is_set():
                raise TimeoutError
            for node in nodes.pop().GetChildren():
                rect = node.BoundingRectangle
                if (
                    node.ProcessId in pids
                    and ROLES.get(node.ControlTypeName) == role
                    and (rect.left, rect.top, rect.right, rect.bottom) == bounds
                    and listed_name(node.Name) == name
                ):
                    hits.append(node)
                nodes.append(node)
        return hits[0].live() if len(hits) == 1 else None

    async def invoke_exact(self, name, x, y, pid, check, *, role="button", row="", checked=None,
                           automation_id="", hwnd=None, bounds=None):
        """Activate one known control without moving the pointer.

        False allows coordinate fallback for an unsupported action. None stops
        dispatch when identity is lost, the control is unsafe, or the outcome is uncertain.
        """
        if role not in EXACT_ACTIONS or not enabled() or self.library() is None:
            return False
        stopped = threading.Event()
        self.pressed = False
        if Internal.pressing and Internal.pressing.is_alive():
            return False if checked is None else None

        def work():
            memory = None
            pids = {pid} | (apps.window_pids(hwnd) if hwnd else set())
            if automation_id:
                check()
                control, memory = self._by_id(hwnd, pid, role, automation_id, bounds, stopped)
            else:
                control = self.library().ControlFromPoint(x, y)
                # Only when the point gives a bare frame: anything else there may be covering the control.
                if bounds and hwnd and control and control.ControlTypeName == "PaneControl" and int(control.ProcessId) in pids:
                    check()
                    control = self._by_place(hwnd, pid, role, name, bounds, stopped)
                    if control is None:
                        return False  # Nothing was pressed, and the caller has just seen it there
            face = bool(bounds) and not automation_id  # So far only parts of the control itself lie at the point
            for _ in range(8):
                if control is None or int(control.ProcessId) not in pids:
                    return None
                if automation_id and (listed_name(control.Name) != name or control_id(control) != automation_id):
                    return None
                if ROLES.get(control.ControlTypeName) == role and listed_name(control.Name) == name:
                    if not control.IsEnabled or control.IsOffscreen or control.IsPassword:
                        return None
                    getter, action = EXACT_ACTIONS[role]
                    receiver = _pattern(control, getter) if getter else control
                    if not receiver:
                        return False if checked is None else None
                    if role == "edit" and control.HasKeyboardFocus:
                        return False  # A click in a focused editor can reposition its caret.
                    if row:
                        parent = control.GetParentControl()
                        for _ in range(14):
                            if parent is None or int(parent.ProcessId) not in pids:
                                return None
                            if parent.ControlTypeName in ROW_TYPES:
                                if _row_label(parent) != row:
                                    return None
                                break
                            parent = parent.GetParentControl()
                        else:
                            return None
                    check()
                    self.pressed = True  # Before the last look at stopped, so a late press never counts as none
                    if stopped.is_set():
                        return None
                    if role == "check box" and checked is not None:
                        state = receiver.ToggleState
                        if state == int(checked):
                            return True
                        if state not in (0, 1):
                            return None
                        check()
                        if stopped.is_set():
                            return None
                    getattr(receiver, action)()
                    if action == "Select" and not receiver.IsSelected:
                        return None
                    if action == "SetFocus" and not control.HasKeyboardFocus:
                        return None
                    if checked is not None and role == "check box" and receiver.ToggleState != int(checked):
                        return None
                    if memory and not stopped.is_set():
                        if len(self._paths) >= 32:
                            self._paths.pop(next(iter(self._paths)))
                        self._paths[memory[0]] = self.clock(), memory[1]
                    return True
                if face:
                    box, other = control.BoundingRectangle, ROLES.get(control.ControlTypeName) in EXACT_ACTIONS and listed_name(control.Name)
                    if box.left < bounds[0] or box.top < bounds[1] or box.right > bounds[2] or box.bottom > bounds[3]:
                        LOG.info("UIA press: its face is not inside the control in the tree")
                        return False  # The caller has just seen it there, and nothing else to press lies over it: the mouse can
                    face = not other
                control = control.GetParentControl()
            return None

        receipt = []

        def press():
            try:
                with self.library().UIAutomationInitializerInThread():
                    receipt.append(work())
            except Exception as error:  # noqa: BLE001 - the caller hears that nothing is known
                LOG.info("UIA press failed: %s", type(error).__name__)

        # On a thread of its own: asyncio.run would wait for a to_thread one until the user has closed the dialog
        Internal.pressing = threading.Thread(target=press, name="fairy-press", daemon=True)
        Internal.pressing.start()
        until = time.monotonic() + ACTION_SECONDS
        try:
            while Internal.pressing.is_alive() and time.monotonic() < until:
                try:
                    check()
                except Exception as error:
                    if isinstance(error, ControlError) and error.reason != "desktop_target":
                        raise  # The user took over, or stopped it
                    # Another window is in front, or this one closed. An ordinary press returns after half a second
                    until = min(until, time.monotonic() + 0.7)
                await asyncio.sleep(0.02)
            return receipt[0] if receipt else None
        finally:
            stopped.set()

    async def type(self, name: str, x: int, y: int, text: str, *, clear: bool) -> str | None:
        return await self._run(self._type, name, x, y, text, clear)

    async def times_typed(self, text: str) -> int:
        """How often the box with the keyboard holds this text now, by Windows' own word; 0 also when it cannot tell."""
        return len(await self._run(self._typed, text) or "")

    async def on_top(self, x, y, items):
        """Which of these overlapping controls Windows shows at this pixel, or None when it cannot tell."""
        number = await self._run(self._on_top, x, y, items)  # Never the name: this is logged
        return items[number - 1] if number else None

    def _on_top(self, x, y, items):
        control = self.library().ControlFromPoint(x, y)
        for _ in range(6):  # The point may give a label inside the control
            if control is None:
                return None
            box = control.BoundingRectangle
            seen = ROLES.get(control.ControlTypeName), listed_name(control.Name), (box.left, box.top, box.right, box.bottom)
            for number, item in enumerate(items, 1):
                if (item.role, item.name, item.bounds) == seen:
                    return number
            control = control.GetParentControl()
        return None

    def _typed(self, text):
        control = self.library().GetFocusedControl()
        if control is None or control.IsPassword:
            return None
        if pattern := _pattern(control, "GetValuePattern"):
            held = pattern.Value
        elif pattern := _pattern(control, "GetTextPattern"):
            held = pattern.DocumentRange.GetText(200_000)
        else:
            return None
        return "*" * "".join((held or "").split()).count("".join(text.split()) or "\0")  # Never the text: this is logged

    async def snapshot(self) -> str | None:
        """The front window as a Freefall style snapshot, read straight through UI Automation (about 0.1 s).

        None means: use the Freefall snapshot (nothing readable, a slow tree, an elevated window, no library)."""
        if not enabled() or self.library() is None:
            return None
        now = self.clock()
        if now < self._fail_until:
            return None
        title = _foreground_title()
        app_k = _app_key(title)
        if (title and self._slow.get(title, 0) > now) or (app_k and self._slow.get(app_k, 0) > now):
            return None
        try:
            async with asyncio.timeout(SCAN_SECONDS):
                screen = await asyncio.to_thread(self._guarded, self._snapshot)
                if screen and title not in self._pages and _page_unread(screen):
                    self._pages.add(title)  # Some programs never name their page: wait only once
                    for _ in range(3):
                        await asyncio.sleep(0.2)
                        again = await asyncio.to_thread(self._guarded, self._snapshot)
                        if again and not _page_unread(again):
                            return again
                return screen
        except Exception as error:  # noqa: BLE001 - any failure means: ask Freefall instead
            LOG.info("UIA scan failed: %s", type(error).__name__)
            if title:
                self._missed(title)
            else:
                self._fail_until = self.clock() + 12.0
            return None

    async def page(self):
        """(role, whole name, rectangle, chosen) of every text and control in the front window, in reading order, or None.
        Of a browser only what is on the page."""
        if not enabled() or self.library() is None:
            return None
        try:
            async with asyncio.timeout(3 * ACTION_SECONDS):  # A long page on a busy computer
                return await asyncio.to_thread(self._guarded, self._page)
        except Exception as error:  # noqa: BLE001 - not through _run: that writes what it got into the log
            LOG.info("UIA page failed: %s", type(error).__name__)
            return None

    async def tabs(self, hwnd):
        """([(name, rectangle)] of a browser's own tabs, [rectangle] of its page). Tabs a page draws itself do not count.
        Both are empty when Windows cannot tell."""
        if not enabled() or self.library() is None:
            return [], []
        try:
            async with asyncio.timeout(3 * ACTION_SECONDS):
                return await asyncio.to_thread(self._guarded, self._tabs, hwnd)
        except Exception as error:  # noqa: BLE001 - not through _run: that writes what it got into the log
            LOG.info("UIA tabs failed: %s", type(error).__name__)
            return [], []

    def _tabs(self, hwnd):
        tabs, pages = [], []

        def walk(parent):
            for child in parent.GetChildren():
                kind, box = child.ControlTypeName, child.BoundingRectangle
                place = (box.left, box.top, box.right, box.bottom)
                shown = box.right > box.left and box.bottom > box.top
                if kind == "DocumentControl":
                    pages.extend([place] * shown)
                elif kind == "TabItemControl" and shown:
                    tabs.append((INVISIBLE.sub("", " ".join((child.Name or "").split())), place))
                else:
                    walk(child)

        walk(_Cached.read(self.library(), hwnd))
        return sorted(tabs, key=lambda tab: (tab[1][1], tab[1][0])), pages

    async def videos(self, hwnd):
        """[(name, rectangle)] of the links to videos on a browser's page, in reading order. Empty when there are none or Windows
        cannot tell."""
        if not enabled() or self.library() is None:
            return []
        try:
            async with asyncio.timeout(3 * ACTION_SECONDS):
                return await asyncio.to_thread(self._guarded, self._videos, hwnd)
        except Exception as error:  # noqa: BLE001 - not through _run: that writes what it got into the log
            LOG.info("UIA videos failed: %s", type(error).__name__)
            return []

    def _videos(self, hwnd):
        links, bars = {}, []

        def walk(parent, page):
            for child in parent.GetChildren():
                kind, box = child.ControlTypeName, child.BoundingRectangle
                if kind == "DocumentControl":
                    walk(child, box)
                elif kind != "HyperlinkControl":
                    if page and kind in ("EditControl", "ComboBoxControl") and box.top - page.top < 80:
                        bars.append(box.bottom)  # The search box in a bar that stays on top: titles scroll away under it
                    walk(child, page)
                # Half of it below the edge of the page cannot be pressed
                elif page and box.right > box.left and page.top <= (box.top + box.bottom) // 2 < page.bottom and (video := VIDEO.search(child.Address)):
                    name = INVISIBLE.sub("", " ".join((child.Name or "").split()))
                    # A picture and a title may both lead to it: the title has the longer name
                    if "&t=" in child.Address and MOMENT.match(name):
                        continue
                    if name and not NO_TITLE.search(name) and len(name) > len(links.get(video[1], ("",))[0]):
                        links[video[1]] = name, (box.left, box.top, box.right, box.bottom)

        walk(_Linked.read(self.library(), hwnd), None)
        rows, covered = [], max(bars, default=0)
        for name, box in sorted(links.values(), key=lambda link: link[1][1]):
            if (box[1] + box[3]) // 2 <= covered:
                continue
            first = rows[-1][0][1] if rows else None
            if first and min(first[3], box[3]) - box[1] > (box[3] - box[1]) // 2:
                rows[-1].append((name, box))
            else:
                rows.append([(name, box)])
        return [link for row in rows for link in sorted(row, key=lambda link: link[1][0])]

    async def link_at(self, x, y):
        """The name of the link at this pixel, or None when there is none."""
        found = []  # Never the name through _run: that is logged
        await self._run(lambda: found.extend(self._link_at(x, y)))
        return found[0] if found else None

    def _link_at(self, x, y):
        control = self.library().ControlFromPoint(x, y)
        for _ in range(8):  # The point gives the picture or text inside the link
            if control is None:
                break
            if control.ControlTypeName == "HyperlinkControl":
                return [" ".join((control.Name or "").split())]
            control = control.GetParentControl()
        return []

    def _page(self):
        front = self.library().GetForegroundControl()
        tree = front and self._tree(front)
        if tree is front:
            return None
        found, page, nodes = [], None, [tree]

        def size(node):
            box = node.BoundingRectangle
            return (box.right - box.left) * (box.bottom - box.top)

        while nodes:
            node = nodes.pop()
            if node.ControlTypeName == "DocumentControl" and (page is None or size(node) > size(page)):
                page = node
            nodes += node.GetChildren()

        def walk(parent):
            for child in parent.GetChildren():
                role, box = ROLES.get(child.ControlTypeName), child.BoundingRectangle
                if role and box.right > box.left and box.bottom > box.top and child.IsEnabled and not child.IsPassword:
                    chosen = role in ("check box", "button") and child.ToggledOn
                    if role in ("radio button", "list item") and (pattern := _pattern(child, "GetSelectionItemPattern")):
                        chosen = bool(pattern.IsSelected)
                    name = INVISIBLE.sub("", " ".join((child.Name or "").split()))
                    found.append((role, name, (box.left, box.top, box.right, box.bottom), chosen))
                if role not in ("button", "hyperlink"):  # Their texts are their names once more
                    walk(child)

        walk(page or tree)
        return found

    def _snapshot(self):
        ua = self.library()
        front = ua.GetForegroundControl()
        if front is None or not (title := (front.Name or "").strip()):
            return None
        if self._slow.get(title, 0) > self.clock():
            return None
        found, texts = [], set()
        tree = self._tree(front)
        deadline = self.clock() + SCAN_BUDGET
        limit, deepest = (SCAN_ELEMENTS, 14) if tree is front else (BULK_ELEMENTS, BULK_DEPTH)

        def walk(control, depth, row=""):
            if len(found) >= limit or depth > deepest:
                return
            if self.clock() > deadline:
                raise TimeoutError
            for child in control.GetChildren():
                if len(found) >= limit:
                    return
                if child.IsOffscreen:
                    continue
                if role := ROLES.get(child.ControlTypeName):
                    # A greyed-out button cannot be pressed, and a model that picked one ended the whole run.
                    # Only in a bulk read: asking a live control for it costs one more call each.
                    if role in ("button", "menu item") and tree is not front and not child.IsEnabled:
                        continue
                    box = child.BoundingRectangle
                    if role == "text" and (
                        # A repeat tells nothing new: "HEX", "0", "HEX", "0" kept out the heading of the page
                        len(texts) >= SCAN_TEXTS or child.Name in texts or not any(c.isalnum() for c in child.Name or "")
                    ):
                        pass
                    elif box.right > box.left and box.bottom > box.top:
                        texts.add(child.Name) if role == "text" else None
                        found.append(
                            (child, role, (box.left + box.right) // 2, (box.top + box.bottom) // 2, row,
                             (box.left, box.top, box.right, box.bottom))
                        )
                if (
                    role != "button"
                ):  # Its children are only the face of the button (a glyph, the digit again)
                    child_row = row
                    if child.ControlTypeName in ROW_TYPES:
                        child_row = _row_label(child)
                    walk(child, depth + 1, child_row)

        try:
            walk(tree, 0)
        except TimeoutError:
            pass  # What was read so far beats pointing from the picture alone
        if not found:  # Too slow or nothing readable (a game, a canvas): do not try again at once
            self._missed(title)
            return None
        for name in (title, _app_key(title)):
            self._misses.pop(name, None)
        rows = []
        for child, role, x, y, row, bounds in found:
            name = listed_name(child.Name)
            extra = " [bounds=" + ",".join(map(str, bounds)) + "]"
            password = getattr(child, "IsPassword", False)
            if password:
                name = "Password"
            elif role in EXACT_ACTIONS and (aid := control_id(child)):
                extra += f" [aid={aid}]"
            pattern = None
            if not password and role in {"edit", "combo box", "document"} and self.clock() < deadline and (
                pattern := _pattern(child, "GetValuePattern")
            ):
                extra += f' [value:"{" ".join((pattern.Value or "").replace(chr(34), chr(39)).split())[:40]}"]'
            if role in {"tab item", "list item", "radio button", "menu item"} and (
                pattern := _pattern(child, "GetSelectionItemPattern")
            ):
                extra += " [selected]" if pattern.IsSelected else ""
            elif role in {"button", "check box"} and getattr(child, "ToggledOn", False):  # Known from a bulk read only
                extra += " [selected]"
            # A web page is a document too, but keys pressed there are shortcuts, not text
            if (role == "edit" or role == "document" and not (pattern and pattern.IsReadOnly)) and child.HasKeyboardFocus:
                extra += " [focused]"
            if row and not password:
                extra += f" [row={quote(row, safe='')}]"
            rows.append(f'    │   ├── ({x},{y}) {role} "{name}"{extra}')

        def line(hwnd, name):  # From Windows itself: UI Automation asks every window, and Fairy's own takes seconds to answer
            rect = wintypes.RECT()
            ctypes.windll.user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect))
            return f"{name.strip()[:60]}  0  Normal  {rect.right - rect.left}  {rect.bottom - rect.top}  {hwnd}"

        left, top, width, height = (
            ctypes.windll.user32.GetSystemMetrics(n) for n in (76, 77, 78, 79)
        )
        header = ["Name  Depth  Status  Width  Height  Handle"]
        parts = [
            f"Visible Displays: 0:DISPLAY1 ({left},{top},{left + width},{top + height}) primary",
            "",
            "Focused Window:",
            *header,
            line(front.NativeWindowHandle, title),
            "",
            "Opened Windows:",
            *header,
            *(line(hwnd, name) for hwnd, (name, _) in list(apps.app_windows().items())[:15]),
            "",
            "UI Tree:",
            "    desktop",
            f'    ├── window "{title}"',
            *rows,
        ]
        return "\n".join(parts) + "\n"

    async def _run(self, work, *arguments):
        if not enabled() or self.library() is None:
            return None
        try:
            async with asyncio.timeout(ACTION_SECONDS):
                receipt = await asyncio.to_thread(self._guarded, work, *arguments)
        except TimeoutError:
            receipt = "invoke" if work == self._click else None
        except Exception as error:  # noqa: BLE001 - any COM or library failure means: use the mouse
            LOG.info("UIA %s failed: %s", work.__name__, type(error).__name__)
            return None
        LOG.info("UIA %s: %s", work.__name__, receipt or "not drivable, using the mouse")
        return receipt

    def _guarded(self, work, *arguments):
        # Recycling COM between snapshot and Invoke on the same pool thread
        # invalidates Qt UIA elements (E_INVALIDARG). The initializer releases
        # its COM reference when thread-local storage is torn down.
        initializer = self.library().UIAutomationInitializerInThread
        if getattr(initializer, "__module__", "").startswith("uiautomation"):
            if not hasattr(_worker, "com"):
                _worker.com = initializer()
            return work(*arguments)
        with initializer():
            return work(*arguments)

    def _chain(self, name, x, y):
        """The control at the point and its parents, kept while they carry the name (a button's own label counts)."""
        control, found = self.library().ControlFromPoint(x, y), []
        for _ in range(4):
            if control is None:
                break
            if same_name(control.Name, name):
                found.append(control)
            control = control.GetParentControl()
        return found

    def _click(self, name, x, y):
        for control in self._chain(name, x, y):
            if not control.IsEnabled or control.IsOffscreen:
                return None
            # A typed control (a ButtonControl, a GroupControl) only has the getters for its own patterns
            for receipt, getter, act in (
                ("invoke", "GetInvokePattern", "Invoke"),
                ("select", "GetSelectionItemPattern", "Select"),
                ("toggle", "GetTogglePattern", "Toggle"),
            ):
                if (get := getattr(control, getter, None)) and (pattern := get()):
                    getattr(pattern, act)()
                    return receipt
        return None

    def _type(self, name, x, y, text, clear):
        found = self._chain(name, x, y)
        control = found[0] if found else None
        if control is None or not control.IsEnabled or control.IsOffscreen or control.IsPassword:
            return None
        pattern = getattr(control, "GetValuePattern", lambda: None)()
        if pattern is None or pattern.IsReadOnly:
            return None
        control.SetFocus()
        wanted = text if clear else (pattern.Value or "") + text
        pattern.SetValue(wanted)
        return "value" if pattern.Value == wanted else None
