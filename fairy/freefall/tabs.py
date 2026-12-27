"""Browser tabs, with no model: closing one by its name, and opening something in a new one. The browser's own list of tabs
tells whether it worked."""

import asyncio
import ctypes
import re
from ctypes import wintypes

from .. import apps, desktop_shortcuts
from ..desktop_control import MORE_STEPS, WEBSITES, Command, website_command
from ..desktop_errors import DesktopError
from . import normal_close
from ._win32 import point_hits_window
from .steps import NUMBERS

NUMBER = re.compile(rf"(?:ที่|อันที่|number)?\s*(\d{{1,2}}|{'|'.join(NUMBERS)})(?:st|nd|rd|th)?", re.I)
SEARCH = re.compile(r"(?:ช่วย)?(?:ค้นหา|ค้น|หา|search(?: for)?\b|google\b)\s*(?:คำว่า|ว่า)?\s*(.+?)(?:\s*(?:ใน|บน|\bon\b|\bin\b)\s*([\w.]+))?", re.I)
GO = re.compile(r"^(?:ช่วย)?(?:เข้า|ไปที่|ไป|เปิด|go to\b|open\b|visit\b)\s*(?:ที่)?\s*", re.I)


def new_page(text):
    """The website or search that this part of a request puts into a new tab, or None. Such a page opens in one by itself."""
    if not (hit := SEARCH.fullmatch(text)):
        return website_command(GO.sub("เปิด ", text)) if GO.match(text) else None
    if MORE_STEPS.search(text):
        return None
    site = WEBSITES.get(apps.key(hit[2])) if hit[2] else None
    if site and site[0] == "YouTube":
        return website_command(f"เปิด YouTube ค้นหา {hit[1]}")
    query = hit[1] if not hit[2] or site else hit[0][hit.start(1) - hit.start():]
    query = query.strip(' “”"')
    return Command("website", f"Google: {query}", apps.search_url(query))


async def changed(session, hwnd, before, way):
    """Whether the browser has more (way 1) or fewer (-1) tabs than before; None when it does not tell."""
    if not before:
        return None
    for _ in range(12):
        if way < 0 and not normal_close.window_exists(hwnd):
            return True  # It was the last one, and the window went with it
        now = len((await session.reader.tabs(hwnd))[0])
        if now and (now - before) * way > 0:
            return True
        await asyncio.sleep(0.15)
    return False


def matching(tabs, name):
    """The tabs meant by a name or a number."""
    if number := NUMBER.fullmatch(name):
        place = NUMBERS.get(number[1].casefold())
        place = int(number[1]) if place is None else place
        return tabs[place - 1:place or None] if place <= len(tabs) else []
    site = WEBSITES.get(apps.key(name))
    wanted = apps.key(site[0] if site else apps.ALIAS_KEYS.get(apps.key(name), name))
    return [tab for tab in tabs if wanted and wanted in apps.key(tab[0])]


async def close(session, name, notify):
    """Close the one tab with this name, in whichever browser window it is. Several, or none, and nothing is closed."""
    notify("desktop_observing")
    found = []
    for hwnd in apps.app_windows():  # Front to back
        if desktop_shortcuts.program(hwnd) in desktop_shortcuts.BROWSERS:
            found += [(hwnd, tab[0]) for tab in matching((await session.reader.tabs(hwnd))[0], name)]
            if NUMBER.fullmatch(name):
                break  # Counted in the window used last
    if len(found) != 1:
        raise DesktopError("desktop_tab_several" if found else "desktop_tab_none", "\n".join(f"- {t}" for _, t in found) or name)
    hwnd, title = found[0]
    if not await apps.bring_front(hwnd):
        raise DesktopError("desktop_no_window")
    session.target = hwnd
    tabs = (await session.reader.tabs(hwnd))[0]  # Where they are now
    place = [box for text, box in matching(tabs, name) if text == title]
    if len(place) != 1:
        raise DesktopError("desktop_tab_none", name)
    left, top, right, bottom = place[0]
    # Not the middle: on a narrow tab in front that is its close button, which does not take the middle button everywhere
    x, y = left + (right - left) // 3, (top + bottom) // 2
    if not point_hits_window(hwnd, x, y):
        raise DesktopError("desktop_target")
    notify("desktop_acting")
    notify("desktop_mouse_busy")
    try:
        await session.call("Click", loc=[x, y], button="middle")
    finally:
        notify("desktop_mouse_done")
    if not await changed(session, hwnd, len(tabs), -1):
        raise DesktopError("desktop_tab_stays", title)
    return "desktop_tab_closed", title


def pointer():
    spot = wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(spot))
    return spot.x, spot.y


async def open_this(session, notify):
    """"This video" is the link under the mouse. With none there it is the page itself, which opens a second time."""
    x, y = pointer()
    # Before any window moves: a typed order has the mouse on Fairy, and what lies behind it there is nobody's choice
    under = next((h for h in apps.app_windows() if desktop_shortcuts.program(h) in desktop_shortcuts.BROWSERS and point_hits_window(h, x, y)), 0)
    if under:
        await apps.bring_front(under)
    else:
        await desktop_shortcuts.face("ctrl+t")
    desktop_shortcuts.check_focus(session, "ctrl+t")
    hwnd = session.target
    before = len((await session.reader.tabs(hwnd))[0])
    link = await session.reader.link_at(x, y) if hwnd == under else None
    notify("desktop_acting")
    if link is None:
        await session.call("Shortcut", shortcut="ctrl+l")
        await asyncio.sleep(0.2)
        await session.call("Shortcut", shortcut="alt+enter")
    else:
        await session.call("Click", loc=[x, y], button="middle")
    if (opened := await changed(session, hwnd, before, 1)) is not True:
        raise DesktopError("desktop_unverified" if opened is None else "desktop_tab_not_opened", link or "")
    return ("desktop_tab_copied", "") if link is None else ("desktop_tab_opened", link)
