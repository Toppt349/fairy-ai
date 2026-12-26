"""Where windows go: another monitor, one half of a monitor, or two programs side by side.

Windows itself moves them. No model looks for a button and the mouse is not used.
"""

import asyncio
import ctypes
import re
from ctypes import wintypes
from typing import NamedTuple

from . import apps, displays
from .desktop_errors import DesktopError


class Spot(NamedTuple):
    """One window and its place. Without a name it is the window in use; without a place it only comes to the front."""

    name: str = ""
    app_id: str = ""
    url: str = ""  # Of a website Fairy knows
    screen: int | str = ""  # 1 is the monitor furthest left, as in Settings; or "other", "main", "second", "left", "right"
    side: str = ""  # "left" or "right": that half
    full: bool = False
    opens: bool = False  # Start it when it has no window yet


# --- reading the request ---------------------------------------------------------------------

NUMBERS = {
    "หนึ่ง": 1, "แรก": 1, "สอง": 2, "สาม": 3, "สี่": 4,
    "one": 1, "first": 1, "two": 2, "second": 2, "three": 3, "third": 3,
}  # fmt: skip
TO = r"(?:(?:ให้|ไป|มา|ไว้|อยู่|ที่|ตรง|บน|ใน|ยัง|เข้า)\s*)*"
SCREEN = (
    r"(?:หน้า)?จอ(?:ภาพ)?\s*(?:ที่|เลขที่|เลข|หมายเลข|เบอร์)?\s*(?P<number>\d(?![\d.:x×])|หนึ่ง|แรก|สอง|สาม|สี่)"
    r"|(?P<other>อีก\s*(?:หน้า)?จอ(?:หนึ่ง|นึง)?|(?:หน้า)?จอ(?:อื่น|อีกอัน))|(?P<main>(?:หน้า)?จอหลัก)|(?P<second>(?:หน้า)?จอ(?:รอง|เสริม|นอก))"
    r"|(?:(?:on|to|onto|at)\s+)?(?:the\s+)?(?:(?:screen|monitor|display)\s*(?P<number_en>\d(?!\d)|one|two|three)\b"
    r"|(?P<which>first|second|third|other|main|primary|left|right)\s+(?:screen|monitor|display)\b)"
)
PART = r"(?:ชิด|ครึ่ง|ฝั่ง|ด้าน|ข้าง|ทาง|ซีก|ริม|ขอบ)"
SIDE = (
    rf"(?P<part>(?:{PART}\s*)*)(?P<on>(?:หน้า)?จอ\s*)?(?P<part2>(?:{PART}\s*)*)(?P<side>ซ้าย|ขวา)(?:มือ|สุด)?"
    r"(?P<of>\s*(?:ของ|บน)?\s*(?:หน้า)?จอ(?!\s*(?:ที่|เลข|หมายเลข)?\s*(?:\d|หนึ่ง|แรก|สอง|สาม|สี่|หลัก|รอง|เสริม|ซ้าย|ขวา)))?"
    r"|(?:(?:on|to|at|in)\s+)?(?:the\s+)?(?P<half_en>left|right)\s+half(?:\s+of(?:\s+the\s+(?:screen|monitor))?)?"
    r"|(?:on|to|at)\s+the\s+(?P<side_en>left|right)(?:\s+side)?(?P<of_en>\s+of\s+the\s+(?:screen|monitor))?\b"
)
PLACE = re.compile(rf"\s*{TO}(?:ของ\s*)?(?:{SCREEN}|{SIDE}|(?P<full>เต็ม\s*(?:หน้า)?จอ|\bfull\s*screen\b))", re.I)
SOURCE = re.compile(rf"(?:จาก|\bfrom\s+)\s*(?:{SCREEN})", re.I)
VERB = re.compile(
    r"(?:กด\s*)?(?:(?P<opens>เปิด|open\b)|(?P<large>ขยาย|maximi[sz]e\b)|(?P<snap>snap\b)|"
    r"ย้าย|เอา|ดึง|ส่ง|โยน|จัด|วาง|ขยับ|เลื่อน|ลาก|สลับ|(?:move|put|send|place|drag|bring|throw)\b)\s*(?:ให้\s*)?",
    re.I,
)
JOINED = re.compile(r"^(?:\s*(?:แล้วก็|แล้ว|จากนั้น|และ|กับ|ส่วน|ให้|,|(?:and\s+)?then\b|and\b|with\b))+\s*", re.I)
WINDOW_WORD = re.compile(r"^(?:(?:the|this)\s+)?(?:หน้าต่าง|หน้าจอ|จอ|แอปพลิเคชัน|แอป|แอพ|โปรแกรม|window\b|app\b|program\b)\s*", re.I)
# "เปิด Spotify แล้วย้าย(มัน)ไปจอ 2": the second half says no other program
THEN_MOVED = re.compile(r"\s*(?:แล้วก็|แล้ว|และ|,|(?:and\s+)?then\b|and\b)\s*(?:กด\s*)?(?:ย้าย|เอา|ดึง|ส่ง|จัด|วาง|ขยับ|move|put|send)?\s*(?:มัน|it\b)?\s*$", re.I)
THIS = re.compile(r"\s*(?:อัน|ตัว)?(?:นี้|นั้น)$|^(?:มัน|นี้|this|it|that)$|\s+(?:window|app|program)$", re.I)
OTHER_PROGRAM = re.compile(r"^(?:อีก\s*(?:หน้าต่าง|โปรแกรม|แอป|แอพ|อัน|ตัว)(?:หนึ่ง|นึง)?|another(?:\s+(?:one|window|app|program))?)$", re.I)
# Names of programs that are also everyday words: "เลื่อนกล้องไปทางซ้าย" is about a camera
EVERYDAY = {"กล้อง", "รูปภาพ", "นาฬิกา", "ปฏิทิน", "ตั้งค่า", "การตั้งค่า", "ซูม"}
ARTICLE = re.compile(r"^(?:the|a|an|my)\s+", re.I)
UPWARD = re.compile(r"\s*(?:กลับ|ขึ้น|ออก|เข้า|ลง)+$")  # "ดึง Chrome ขึ้นมาไว้จอ 2"

SPLIT = re.compile(r"^(?:กด\s*)?(?:แบ่ง(?:ครึ่ง)?\s*(?:หน้า)?จอ|split\s*(?:the\s+)?(?:screen|windows?)\b)\s*(?:กัน\s*)?", re.I)
SPLIT_AFTER = re.compile(
    r"\s*(?:แบบ|ให้|โดย|แล้ว)?\s*(?:คู่กัน|ข้าง\s*ๆ?\s*กัน|ข้างกัน|แบ่ง(?:ครึ่ง)?(?:หน้า)?จอ(?:กัน)?|(?:คนละ|อย่างละ)ครึ่ง(?:จอ)?|side by side)$", re.I
)
SPLIT_FILLER = re.compile(
    r"^(?:\s*(?:ระหว่าง|ให้|ของ|เป็น|ครึ่ง(?:หนึ่ง|นึง|จอ)?|(?:2|สอง|two)\s*(?:ฝั่ง|ส่วน|ข้าง|จอ|โปรแกรม|หน้าต่าง|แอป|แอพ|windows|apps)|between\b|for\b|into\b))+\s*", re.I
)
SPLIT_SCREEN = re.compile(r"^(?:ที่)?\s*(?P<number>\d)(?!\d)\s*", re.I)
PAIR = re.compile(r"\s*(?:คู่กับ|กับ|และ|,|/|\+|&|\bwith\b|\band\b)\s*", re.I)

RAISE = re.compile(
    r"^(?:กด\s*)?(?:ดึง|เรียก|เอา|ยก|โชว์|แสดง|เปิด)\s*(?P<name>.+?)\s*(?:ที่(?:พับ|ย่อ|ซ่อน|เปิด|อยู่).*?)?\s*(?:กลับ)?"
    r"(?:(?:ขึ้น|ออก)มา(?:\s*(?:ไว้|อยู่|เป็น|ที่|บน))*\s*(?:(?:ข้าง|ด้าน)?(?:หน้าสุด|บนสุด|หน้าจอ(?:หลัก)?|บน|หน้า)|จอหลัก|จอ)?"
    r"|(?:มา|ไว้|อยู่)+\s*(?:ข้าง|ด้าน)?(?:หน้าสุด|บนสุด|ข้างหน้า|ด้านหน้า))$"
    r"|^(?:bring|pull)\s+(?:up\s+)?(?P<name_en>.+?)\s+(?:back\s+)?(?:up|forward|to\s+(?:the\s+)?(?:front|top))$"
    r"|^bring\s+up\s+(?P<name_up>.+)$",
    re.I,
)


def _place(match):
    """(screen, side, full, clear) of one place in the text. Clear: it can only be about a monitor or a window."""
    said = match.groupdict()
    if number := said["number"] or said["number_en"]:
        return NUMBERS.get(number.casefold()) or int(number), "", False, True
    if which := (said["which"] or "").casefold():
        return NUMBERS.get(which) or {"primary": "main"}.get(which, which), "", False, True
    for screen in ("other", "main", "second"):
        if said[screen]:
            return screen, "", False, True
    if said["full"]:
        return "", "", True, False
    side = said["side"] or said["half_en"] or said["side_en"]
    side = {"ซ้าย": "left", "ขวา": "right"}.get(side, side.casefold())
    parts = (said["part"] or "") + (said["part2"] or "")
    if said["on"] and not parts:
        return side, "", False, True  # "จอซ้าย": that monitor
    return "", side, False, bool(said["half_en"] or said["on"] or said["of"] or said["of_en"] or re.search("ชิด|ครึ่ง|ซีก", parts))


def _name(text, find, clear=False, sure=False):
    """The Spot of a program named in the text, an empty Spot for "this window", or None when it names nothing known."""
    said_window = WINDOW_WORD.match(text)
    text = THIS.sub("", WINDOW_WORD.sub("", UPWARD.sub("", THEN_MOVED.sub("", text)))).strip(" \"'“”")
    if not text:
        return Spot()
    if not (clear or said_window) and (text in EVERYDAY or ARTICLE.match(text)):
        return None
    return find(ARTICLE.sub("", text), sure)


def _with_places(text, find, verb=None):
    """Spots of "เอา Chrome ไว้ฝั่งซ้าย Spotify ไว้จอ 2", or of the same with every place before its program."""
    text = SOURCE.sub("", text)
    names, places, end = [], [], 0
    for match in PLACE.finditer(text):
        between = text[end : match.start()]
        if places and not between.strip(" ,"):
            places[-1].append(_place(match))
        else:
            names.append(between)
            places.append([_place(match)])
        end = match.end()
    if not places:
        return None
    names.append(text[end:])
    first = not JOINED.sub("", names[0]).strip() and names[-1].strip()  # "จอ 1 เปิด Chrome จอ 2 เปิด Spotify"
    if (not first and names[-1].strip()) or len(places) > 4:
        return None
    spots = []
    for name, place in zip(names[1:] if first else names, places):
        name = JOINED.sub("", name).strip()
        if own := VERB.match(name):
            verb, name = own, name[own.end() :]
        if not verb and not WINDOW_WORD.match(name):
            return None
        screen = next((p[0] for p in reversed(place) if p[0]), "")
        side = next((p[1] for p in place if p[1]), "")
        said = verb.groupdict() if verb else {}
        full = any(p[2] for p in place) or bool(said.get("large"))
        clear = any(p[3] for p in place) or bool(said.get("snap"))
        if not (screen or side):
            return None  # "เปิดวิดีโอเต็มจอ" is about what a program shows
        spot = _name(name, find, clear, bool(screen))
        if spot is None or not (spot.name or WINDOW_WORD.match(name) or clear and not said.get("opens")):
            return None  # "เปิดจอ 2" is about the monitor
        spots.append(spot._replace(screen=screen, side=side, full=full, opens=bool(said.get("opens")) or spot.opens))
    return tuple(spots)


def _side_by_side(text, find):
    """Spots of "แบ่งจอ Chrome กับ Spotify". Programs not named are the ones used last."""
    head = SPLIT.match(text)
    if head:
        rest = text[head.end() :]
    else:
        verb = VERB.match(text)
        tail = SPLIT_AFTER.search(text)
        rest = text[verb.end() : tail.start() if tail else None] if verb else ""
        if not verb or not (tail or "คู่กับ" in rest) or not PAIR.search(rest):
            return None
    rest = SPLIT_FILLER.sub("", rest)
    screen = ""
    if number := SPLIT_SCREEN.match(rest):  # "แบ่งจอ 2 ..." or "แบ่งจอที่ 2 ..."
        screen, rest = int(number["number"]), rest[number.end() :]
    if rest and (spots := _with_places(rest, find, VERB.match("จัด "))):
        if len(spots) == 2 and all(s.side for s in spots):
            return tuple(s._replace(screen=s.screen or screen, opens=True) for s in spots)
        if len(spots) != 1 or spots[0].side:
            return None
        # One place after both names: "แบ่งจอ Chrome กับ Spotify ที่จอ 2"
    if place := next((m for m in PLACE.finditer(rest) if m.end() == len(rest)), None):
        screen, side, _, _ = _place(place)
        if side or not screen:
            return None
        rest = rest[: place.start()]
    said = [n for n in PAIR.split(rest) if n.strip()] if rest.strip() else []
    if len(said) > 2:
        return None
    spots = [Spot() if OTHER_PROGRAM.match(n.strip()) else _name(n.strip(), find, True) for n in said]
    if None in spots:
        return None
    spots += [Spot()] * (2 - len(spots))
    return tuple(s._replace(screen=screen, side=side, opens=True) for s, side in zip(spots, ("left", "right")))


def read(text, find):
    """The Spots a request asks for, or None.

    find(name, sure) gives the Spot of a program or None. sure: the words around it leave no doubt that it is a window."""
    if match := RAISE.match(text):
        spot = _name((match["name"] or match["name_en"] or match["name_up"]).strip(), find)
        if spot and spot.name:
            return (spot._replace(opens=True),)
    return _side_by_side(text, find) or _with_places(text, find)


# --- doing it --------------------------------------------------------------------------------


class Rect(NamedTuple):
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self):
        return self.right - self.left

    @property
    def height(self):
        return self.bottom - self.top


def outer(hwnd):
    box = wintypes.RECT()
    apps.user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(box))
    return Rect(box.left, box.top, box.right, box.bottom)


def visible(hwnd):
    """The window without the invisible border that Windows counts as part of it."""
    box = wintypes.RECT()
    if apps.dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), 9, ctypes.byref(box), ctypes.sizeof(box)):
        return outer(hwnd)
    return Rect(box.left, box.top, box.right, box.bottom)


async def until(check, seconds=2.0):
    for _ in range(int(seconds / 0.05)):
        if check():
            return True
        await asyncio.sleep(0.05)
    return bool(check())


def screen_of(hwnd, screens):
    """The monitor that shows most of a window."""
    at = visible(hwnd)

    def shared(d):
        return max(0, min(at.right, d.right) - max(at.left, d.left)) * max(0, min(at.bottom, d.bottom) - max(at.top, d.top))

    return max(screens, key=shared)


def pick(wanted, screens, now):
    """The monitor meant by a number or a word, seen from the one the window is on."""
    if isinstance(wanted, int):
        found = screens[wanted - 1 : wanted] if wanted > 0 else []
    elif wanted in ("left", "right"):
        found = [screens[0 if wanted == "left" else -1]]
    elif wanted == "main":
        found = [d for d in screens if d.primary]
    elif wanted == "second":
        found = [d for d in screens if not d.primary]
    elif wanted == "other":
        found = [screens[(screens.index(now) + 1) % len(screens)]] if len(screens) > 1 else []
    else:
        found = [now]
    if not found:
        raise DesktopError("desktop_no_screen", str(len(screens)))
    return found[0]


async def place(hwnd, screen, screens, side="", full=False):
    """Put a window on a monitor, whole or on one half. False if Windows did not, as for a program run as administrator."""
    window, api, large = wintypes.HWND(hwnd), apps.user32, False
    for shown in (api.IsIconic, api.IsZoomed):  # Neither can be moved. One from the taskbar may come back at full size
        if shown(window):
            large = shown == api.IsZoomed
            api.ShowWindowAsync(window, 9)
            if not await until(lambda shown=shown: not shown(window)):
                return False
    area, seen = Rect(*displays.work_area(screen)), visible(hwnd)
    if side:
        middle = (area.left + area.right) // 2
        want = area._replace(right=middle) if side == "left" else area._replace(left=middle)
    else:  # The same size and the same place, seen from the corner of the monitor
        old = Rect(*displays.work_area(screen_of(hwnd, screens)))
        width, height = min(seen.width, area.width), min(seen.height, area.height)
        left = area.left + max(0, min(seen.left - old.left, area.width - width))
        top = area.top + max(0, min(seen.top - old.top, area.height - height))
        want = Rect(left, top, left + width, top + height)

    def there():
        return all(abs(a - b) <= 2 for a, b in zip(visible(hwnd), want))

    for attempt in range(3):  # The border may change on a monitor with another scale
        if there():
            break
        edge, seen = outer(hwnd), visible(hwnd)
        if attempt and seen.width > want.width + 2 and side == "right":  # It keeps a larger size: not off the monitor
            want = want._replace(left=area.right - seen.width)
        if not api.SetWindowPos(
            window, None,
            want.left - (seen.left - edge.left), want.top - (seen.top - edge.top),
            want.width + edge.width - seen.width, want.height + edge.height - seen.height,
            0x4014,  # Not in front yet, not active, and a program that hangs cannot hold Fairy up
        ):  # fmt: skip
            return False
        if not await until(there, 0.6) and attempt and visible(hwnd) == seen:
            break  # It keeps a size of its own
    if screen_of(hwnd, screens) != screen or side and abs(visible(hwnd).left - want.left) > 8:
        return False
    if full or large and not side:
        api.ShowWindowAsync(window, 3)
        return await until(lambda: api.IsZoomed(window))
    return True


def find(spot, used):
    """The open window of a program or website that no earlier Spot has, or None."""
    if not spot.name:
        return apps.front_window(used)
    if hwnd := apps.program_window(apps.App(spot.name, spot.app_id), used):
        return hwnd
    if spot.app_id:
        return None
    wanted = apps.key(spot.name)
    return next(
        (h for h, (title, _) in apps.app_windows().items() if h not in used and wanted in apps.key(title)
         and apps.window_pid(h) != apps.os.getpid()), None
    )  # fmt: skip


def resizable(hwnd):
    """Not a start screen, which the program closes again."""
    return bool(hwnd and apps.user32.GetWindowLongW(wintypes.HWND(hwnd), -16) & 0x40000)


async def arrange(spots, open_spot):
    """Put every window in its place and then in front. Returns the names. open_spot(spot) starts one that is not open."""
    screens, windows = displays.list_displays(), {}
    # Programs with a name first, so that "the other window" is not one of them
    for index in sorted(range(len(spots)), key=lambda i: not spots[i].name):
        spot = spots[index]
        hwnd = find(spot, windows.values())
        if not hwnd and spot.opens and spot.name:
            await open_spot(spot)
            await until(lambda spot=spot: resizable(find(spot, windows.values())), 8)
            hwnd = find(spot, windows.values())
        if not hwnd:
            raise DesktopError("desktop_no_window")
        windows[index] = hwnd
    names = [spot.name or apps.window_title(windows[i]) for i, spot in enumerate(spots)]
    goals, shared = [], None
    for index, spot in enumerate(spots):  # Every monitor is known to exist before the first window moves
        now = shared if shared and not spot.screen else screen_of(windows[index], screens)
        goals.append(pick(spot.screen, screens, now))
        shared = shared or goals[0]
    for index, spot in enumerate(spots):
        side, screen = spot.side, goals[index]
        if spot.screen in ("left", "right") and len(screens) == 1:
            side = side or spot.screen  # "จอซ้าย" with one monitor: its left half
        if (side or spot.screen or spot.full) and not await place(windows[index], screen, screens, side, spot.full):
            raise DesktopError("desktop_window_fixed", names[index])
    for index in reversed(range(len(spots))):
        if not await apps.bring_front(windows[index]):
            raise DesktopError("desktop_window_behind", names[index])
    return names
