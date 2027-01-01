"""Validated Fairy actions translated into Freefall Windows events."""

import asyncio
import logging
import threading
from contextlib import contextmanager

from .. import displays
from . import interrupt_win
from .events import OSEvent
from .windows import TYPE_GAP_S, VK_NAMES

ALIASES = {
    "ctrl": "control",
    "alt": "option",
    "win": "cmd",
    "enter": "return",
    "esc": "escape",
    "backspace": "delete",
    "pgup": "pageup",
    "pgdn": "pagedown",
}
MODIFIERS = {"control", "option", "shift", "cmd"}


def in_corner(at, screens):
    """The pointer is pushed into an outer corner. A corner where the pointer can go on to the next monitor does not count."""

    def outside(x, y):
        return not any(s.left <= x < s.right and s.top <= y < s.bottom for s in screens)

    x, y = at
    for s in screens:
        for edge_x, beyond_x in ((s.left, s.left - 1), (s.right - 1, s.right)):
            for edge_y, beyond_y in ((s.top, s.top - 1), (s.bottom - 1, s.bottom)):
                if abs(x - edge_x) <= 1 and abs(y - edge_y) <= 1 and outside(beyond_x, edge_y) and outside(edge_x, beyond_y):
                    return True
    return False


class Monitor:
    """Own both listen-only hooks for exactly one active desktop turn."""

    def __init__(self, *, shared_mouse=False):
        self.shared_mouse = shared_mouse
        self.stopped = threading.Event()
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True, name="Freefall input")
        self.error = None
        self.screens = displays.list_displays() if shared_mouse else ()

    def handle(self, kind, keycode, tagged, at=None):
        if not tagged and self.shared_mouse and kind == "mouse_move" and at and in_corner(at, self.screens):
            kind = "mouse_corner"  # The emergency stop that needs no aim, where moving the mouse is allowed
        if not tagged and not (self.shared_mouse and kind == "mouse_move"):
            if not self.stopped.is_set():
                logging.getLogger("fairy.desktop_control").info("Freefall gave control back: %s", kind)  # Never which key
            self.stopped.set()

    def _run(self):
        try:
            interrupt_win.run_hook(self)
        finally:
            self.stopped.set()
            self._ready.set()

    def start(self):
        self._thread.start()
        if not self._ready.wait(2) or self.error or self.stopped.is_set():
            self.error = "unavailable"
            self.close()
            raise OSError("Input monitor unavailable")

    def close(self):
        self.stopped.set()
        interrupt_win.stop_hook(self)


def chord(text):
    if not isinstance(text, str) or not 0 < len(text) <= 40:
        raise ValueError
    raw = text.lower().replace(" ", "").split("+")
    keys = [ALIASES.get(k, k) for k in raw]
    mods = set(keys[:-1])
    key = keys[-1]
    if (
        not mods <= MODIFIERS
        or len(mods) != len(keys) - 1
        or key not in VK_NAMES
        or key in MODIFIERS
        or (key.startswith("right") and key != "right")
        or raw[-1] == "delete"
        or key == "forwarddelete"
        or ("cmd" in mods and key not in {"up", "down", "left", "right", "d", "e"})
        or ("option" in mods and key == "f4")
    ):
        raise ValueError
    return keys


@contextmanager
def held(post, down, up):
    post(down)
    try:
        yield
    finally:
        post(up)


def shortcut(post, keys):
    if keys:
        key = keys[0]
        with held(post, OSEvent("key_down", key=key), OSEvent("key_up", key=key)):
            shortcut(post, keys[1:])


def point(value, boxes):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError
    x, y = value
    if type(x) is not int or type(y) is not int:
        raise ValueError
    if not any(left <= x < r and t <= y < b for left, t, r, b in boxes):
        raise ValueError
    return x, y


async def board_hover(backend, check, location):
    backend.post(OSEvent("mouse_move", *location))
    await asyncio.sleep(0.06)
    check()
    backend.move_relative(1, 0)
    await asyncio.sleep(0.1)
    check()
    actual = backend.cursor_position()
    if max(abs(a - b) for a, b in zip(actual, location)) > 3:
        logging.getLogger("fairy.desktop_control").info("RoChess cursor missed square: %s vs %s", actual, location)
        raise OSError("Board cursor moved")


async def board_path(backend, check, start, end):
    """Track Windows pointer acceleration while the button remains held."""
    distance = max(abs(b - a) for a, b in zip(start, end))
    steps = max(16, (distance + 15) // 16)
    gain = 1.0
    previous = start
    sent = 0
    for index in range(1, steps + 9):
        await asyncio.sleep(0.008)
        check()
        actual = backend.cursor_position()
        if sent >= 4:
            travelled = max(abs(b - a) for a, b in zip(previous, actual))
            if travelled:
                gain = min(4.0, max(0.5, (gain + travelled / sent) / 2))
        if index > steps and max(abs(b - a) for a, b in zip(actual, end)) <= 2:
            break
        progress = min(index / steps, 1.0)
        waypoint = tuple(round(a + (b - a) * progress) for a, b in zip(start, end))
        delta = tuple(max(-16, min(16, round((b - a) / gain))) for a, b in zip(actual, waypoint))
        previous, sent = actual, max(map(abs, delta))
        if sent:
            backend.move_relative(*delta)

    # A low pointer speed or a delayed frame may leave a residual offset.
    # Correct it before releasing, without starting another drag or click.
    await asyncio.sleep(0.06)
    check()
    actual = backend.cursor_position()
    if max(abs(b - a) for a, b in zip(actual, end)) > 2:
        backend.post(OSEvent("mouse_drag", *end))
    await asyncio.sleep(0.06)
    check()
    actual = backend.cursor_position()
    logging.getLogger("fairy.desktop_control").info("RoChess cursor at release: %s expected %s", actual, end)
    if max(abs(b - a) for a, b in zip(actual, end)) > 3:
        # If the endpoint is inaccessible, return the piece to its own square.
        backend.post(OSEvent("mouse_drag", *start))
        await asyncio.sleep(0.06)
        raise OSError("Board cursor missed destination")


async def dispatch(backend, check, boxes, tool, args):
    """Stay on the requesting loop. Cancellation always unwinds held buttons."""
    permitted = {
        "Shortcut": {"shortcut"},
        "Move": {"loc", "from_loc", "drag"},
        "Drag": {"from_loc", "to_loc", "board_drag"},
        "Scroll": {"loc", "direction", "wheel_times"},
        "Click": {"loc", "clicks", "button", "board_click"},
        "Type": {"loc", "text", "clear", "press_enter"},
    }
    if tool not in permitted or args.keys() - permitted[tool]:
        raise ValueError
    if any(type(args[k]) is not bool for k in ("drag", "clear", "press_enter", "board_click", "board_drag") if k in args):
        raise ValueError
    post = backend.post
    loc = point(args["loc"], boxes) if "loc" in args else (None, None)
    check()
    if tool == "Shortcut":
        shortcut(post, chord(args["shortcut"]))
    elif tool == "Scroll":
        times = args.get("wheel_times", 3)
        if type(times) is not int or not 1 <= times <= 10:
            raise ValueError
        dx, dy = {"up": (0, times), "down": (0, -times), "left": (times, 0), "right": (-times, 0)}[
            args["direction"]
        ]
        post(OSEvent("scroll", *loc, dx=dx, dy=dy))
    elif tool == "Drag" or (tool == "Move" and args.get("drag")):
        start = point(args["from_loc"], boxes)
        end = point(args.get("to_loc", loc), boxes)
        if not any(
            all(left <= x < r and t <= y < b for x, y in (start, end)) for left, t, r, b in boxes
        ):
            raise ValueError
        board = args.get("board_drag", False)
        if board:
            await board_hover(backend, check, start)
        # The pointer is already over the piece. Keep the button press separate
        # from movement so the game can pick up the source before the first step.
        down = OSEvent("mouse_down") if board else OSEvent("mouse_down", *start)
        with held(post, down, OSEvent("mouse_up")):
            if board:
                await asyncio.sleep(0.06)
                await board_path(backend, check, start, end)
            else:
                distance = max(abs(b - a) for a, b in zip(start, end))
                steps = min(96, max(16, (distance + 23) // 24))
                for i in range(1, steps + 1):
                    await asyncio.sleep(0.008)
                    check()
                    waypoint = tuple(round(a + (b - a) * i / steps) for a, b in zip(start, end))
                    post(OSEvent("mouse_drag", *waypoint))
    elif tool == "Move":
        post(OSEvent("mouse_move", *point(loc, boxes)))
    elif tool in {"Click", "Type"}:
        typing = tool == "Type"
        button = args.get("button", "left")
        clicks = args.get("clicks", 1)
        if button not in ("left", "right", "middle") or type(clicks) is not int or clicks not in (1, 2):
            raise ValueError
        if typing:
            text = args["text"]
            if not isinstance(text, str) or not 1 <= len(text) <= backend.max_type_chars:
                raise ValueError
            text = text.replace("\r\n", "\n")
            text.encode("utf-16-le")
            if any(ord(c) < 32 and c not in "\r\n\t" for c in text):
                raise ValueError
        if not typing or "loc" in args:
            point(loc, boxes)
            for i in range(clicks):
                if i:
                    await asyncio.sleep(0.045)
                    check()
                if args.get("board_click"):
                    await board_hover(backend, check, loc)
                with held(
                    post,
                    OSEvent("mouse_down", button=button) if args.get("board_click") else OSEvent("mouse_down", *loc, button=button),
                    OSEvent("mouse_up", button=button),
                ):
                    if args.get("board_click"):
                        await asyncio.sleep(0.055)
        if typing:
            if "loc" in args:
                await asyncio.sleep(0.06)
            check()
            if args.get("clear") is True:
                shortcut(post, chord("ctrl+a"))
            for i, char in enumerate(text):
                if i:
                    await asyncio.sleep(TYPE_GAP_S)
                check()
                post(OSEvent("unicode", text=char))
            if args.get("press_enter") is True:
                await asyncio.sleep(TYPE_GAP_S)
                check()
                shortcut(post, ["return"])
    else:
        raise ValueError
