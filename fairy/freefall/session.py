"""One in-process Freefall lease across chat, replay, phone and Live workers."""

import asyncio
import base64
import ctypes
import logging
import threading
import time
from contextlib import asynccontextmanager
from ctypes import wintypes

from .. import apps, browser_cdp, displays, uia
from ..desktop_errors import ControlError, DesktopError
from .gate import encode_jpeg
from .input import Monitor, dispatch
from .windows import WindowsBackend


def confirm(seconds, question):
    answer = ctypes.windll.user32.MessageBoxTimeoutW(
        None, question, "Fairy AI · Freefall", 0x10000 | 0x124, 0, seconds * 1000
    )
    return answer == 6


def content(text):
    return {"content": [{"type": "text", "text": text}]}


def grab(boxes, region=None):
    """Assemble only authorized pixels, blacking out gaps between displays."""
    from PIL import Image, ImageGrab

    bounds = (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )
    x, y, right, bottom = region or bounds
    if not (bounds[0] <= x < right <= bounds[2] and bounds[1] <= y < bottom <= bounds[3]):
        raise ValueError
    # A contiguous horizontal row covers the whole rectangle, including negative origins.
    ordered = sorted(boxes)
    if all(b[1] == bounds[1] and b[3] == bounds[3] for b in ordered) and all(
        a[2] == b[0] for a, b in zip(ordered, ordered[1:])
    ):
        return ImageGrab.grab(bbox=(x, y, right, bottom), all_screens=True)
    image = Image.new("RGB", (right - x, bottom - y))
    for left, t, r, b in boxes:
        crop = max(x, left), max(y, t), min(right, r), min(bottom, b)
        if crop[0] < crop[2] and crop[1] < crop[3]:
            image.paste(ImageGrab.grab(bbox=crop, all_screens=True), (crop[0] - x, crop[1] - y))
    return image


def capture(boxes, region):
    data = base64.b64encode(encode_jpeg(grab(boxes, region), 90)).decode("ascii")
    return {"content": [{"type": "image", "mimeType": "image/jpeg", "data": data}]}


def window_row(hwnd):
    rect = wintypes.RECT()
    if not hwnd or not ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        raise DesktopError("desktop_target")
    title = " ".join(apps.window_title(hwnd).split())[:150]
    return f"{title}  0  Normal  {rect.right - rect.left}  {rect.bottom - rect.top}  {hwnd}"


SHARED_MOUSE = False


class Session:
    tools = frozenset(
        {
            "App",
            "Click",
            "ControlStatus",
            "Drag",
            "Move",
            "Scroll",
            "Shortcut",
            "Screenshot",
            "Snapshot",
            "Type",
        }
    )

    def __init__(self):
        self.backend = WindowsBackend()
        self.displays = displays.list_displays()
        if not self.displays:
            raise DesktopError("desktop_agent_no_display")
        self.indices = list(range(len(self.displays)))
        self.reader = uia.Internal()
        self.browser_binding = None
        self.monitor = None
        self.cancelled = threading.Event()
        self.target = None

    @property
    def boxes(self):
        return [tuple(self.displays[i][1:5]) for i in self.indices]

    def release(self):
        if self.monitor:
            self.monitor.close()
            self.monitor = None

    def check(self):
        if self.cancelled.is_set() or not self.monitor or self.monitor.stopped.is_set():
            raise ControlError("desktop_takeover")
        if self.target is not None and self.target != apps.foreground():
            raise ControlError("desktop_target")

    def validate_target(self, tool, args):
        if self.target is None:
            self.target = apps.foreground()
        if not self.target:
            raise DesktopError("desktop_target")
        if len(self.indices) != len(self.displays):
            # Keyboard and scroll-without-position must not act on a hidden monitor.
            rect = wintypes.RECT()
            if not ctypes.windll.user32.GetWindowRect(self.target, ctypes.byref(rect)):
                raise DesktopError("desktop_target")
            if not any(
                left <= (rect.left + rect.right) // 2 < r and t <= (rect.top + rect.bottom) // 2 < b
                for left, t, r, b in self.boxes
            ):
                raise DesktopError("desktop_target")
            if tool == "Scroll" and "loc" not in args:
                raise DesktopError("desktop_target")

    async def status(self, **kwargs):
        if self.monitor is None:
            self.monitor = Monitor(shared_mouse=SHARED_MOUSE)
            try:
                self.monitor.start()
            except OSError:
                raise ControlError("desktop_control_interrupted") from None
        self.check()

    async def snapshot(self, tree):
        self.browser_binding = None
        header = "Visible Displays: " + " ".join(
            f"{i}:{self.displays[i].device} ({left},{t},{r},{b})"
            for i, (left, t, r, b) in zip(self.indices, self.boxes)
        )
        cursor = wintypes.POINT()
        if ctypes.windll.user32.GetCursorPos(ctypes.byref(cursor)) and any(
            x <= cursor.x < r and y <= cursor.y < b for x, y, r, b in self.boxes
        ):
            header += f"\nCursor Position: ({cursor.x}, {cursor.y})"
        if not tree:
            return content(header)
        self.target = apps.foreground()
        self.check()
        # UIA and CDP can expose windows on other monitors. With a display
        # restriction, expose only a fully contained front window, never the window list.
        if len(self.indices) != len(self.displays):
            rect = wintypes.RECT()
            if not ctypes.windll.user32.GetWindowRect(self.target, ctypes.byref(rect)) or not any(
                x <= rect.left and y <= rect.top and rect.right <= r and rect.bottom <= b
                for x, y, r, b in self.boxes
            ):
                return content(header + "\nFocused Window:\nOpened Windows:\nUI Tree:\n")
            text = await self.reader.snapshot()
            self.check()
            if text:
                tree_text = text.partition("UI Tree:")[2]
                return content(
                    f"{header}\nFocused Window:\n{window_row(self.target)}\nOpened Windows:\nUI Tree:{tree_text}"
                )
            return content(
                f"{header}\nFocused Window:\n{window_row(self.target)}\nOpened Windows:\nUI Tree:\n"
            )
        text = await self.reader.snapshot()
        if not text:
            title = uia._foreground_title()
            if title:
                text = await browser_cdp.cdp_snapshot(
                    title, bind=lambda value: setattr(self, "browser_binding", value)
                )
        self.check()
        if text:
            return content(header + "\nFocused Window:" + text.partition("Focused Window:")[2])
        row = window_row(self.target)
        return content(f"{header}\nFocused Window:\n{row}\nOpened Windows:\nUI Tree:\n")

    async def app(self, mode, name, window_size=None):
        wanted = name.strip().casefold()
        if not wanted:
            raise DesktopError("desktop_target")
        if mode == "launch":
            catalog = await asyncio.to_thread(apps.installed.get, 10.0)
            matches = [app for app in catalog if app.name.casefold() == wanted]
            self.check()
            if len(matches) != 1 or not await apps.launch(matches[0]):
                raise DesktopError("desktop_app_missing")
            self.target = None
            return content(f"{name} launched.")
        windows = apps.app_windows()
        candidates = [h for h, (title, _) in windows.items() if title.casefold() == wanted]
        if not candidates:
            candidates = [h for h, (title, _) in windows.items() if wanted in title.casefold()]
        if mode == "resize":
            candidates = [h for h in candidates if h == apps.foreground()]
        if len(candidates) != 1:
            raise DesktopError("desktop_target")
        self.check()
        hwnd = wintypes.HWND(candidates[0])
        api = ctypes.windll.user32
        if mode == "switch":
            if api.IsIconic(hwnd):
                api.ShowWindowAsync(hwnd, 9)
            if apps.foreground() != hwnd.value:
                if not api.SetForegroundWindow(hwnd):
                    raise DesktopError("desktop_unverified")
                for _ in range(15):
                    if apps.foreground() == hwnd.value:
                        break
                    await asyncio.sleep(0.02)
                else:
                    raise DesktopError("desktop_unverified")
        elif mode == "resize":
            w, h = window_size
            if not (100 <= w <= 16384 and 100 <= h <= 16384):
                raise ValueError
            if not api.SetWindowPos(hwnd, None, 0, 0, w, h, 0x16):
                raise DesktopError("desktop_unverified")
        else:
            raise ValueError
        self.target = None
        return content("OK")

    async def call(self, tool, **args):
        started = time.monotonic()
        try:
            return await self._call(tool, **args)
        finally:
            if tool in self.tools:
                logging.getLogger("fairy.desktop_control").info(
                    "Freefall %s finished in %.2fs", tool, time.monotonic() - started
                )

    async def _call(self, tool, **args):
        if tool == "ControlStatus" and args.get("release"):
            self.release()
            return content("released")
        try:
            if tool == "Snapshot":
                self.target = None
            await self.status()
            if tool == "ControlStatus":
                return content("ready")
            if displays.list_displays() != self.displays:
                raise ControlError("desktop_agent_no_display")
            selected = args.get("display")
            if selected is not None:
                if (
                    not selected
                    or len(set(selected)) != len(selected)
                    or any(type(i) is not int or i not in self.indices for i in selected)
                ):
                    raise DesktopError("desktop_agent_no_display")
                self.indices = list(selected)
            if tool == "Snapshot":
                return await self.snapshot(args.get("use_ui_tree", True))
            if tool == "Screenshot":
                result = await asyncio.to_thread(capture, self.boxes, args.get("region"))
                self.check()
                return result
            if tool == "App":
                return await self.app(**args)
            self.validate_target(tool, args)
            # A modifier already held when the hook started can change the
            # meaning of a click or shortcut. Never release the user's keys.
            if any(
                ctypes.windll.user32.GetAsyncKeyState(k) & 0x8000
                for k in (1, 2, 4, 16, 17, 18, 91, 92)
            ):
                raise ControlError("desktop_takeover")
            try:
                await dispatch(self.backend, self.check, self.boxes, tool, args)
            except OSError:
                # A partial SendInput must never be retried by the planner.
                raise ControlError("desktop_control_interrupted") from None
            return content("OK")
        except (KeyError, ValueError, TypeError, OSError, RuntimeError):
            raise DesktopError("desktop_tool_error") from None


class Host:
    def __init__(self):
        self.lock = threading.Lock()
        self.current = None

    @asynccontextmanager
    async def connection(self):
        from .. import desktop_control as control

        if not self.lock.acquire(blocking=False):
            raise ControlError("desktop_takeover")
        try:
            control.start_tool_log()
            try:
                self.current = Session()
            except (OSError, RuntimeError, AttributeError):
                raise ControlError("desktop_missing") from None
            if control.CONSENT_COUNTDOWN and not await asyncio.to_thread(
                confirm, control.CONSENT_COUNTDOWN, control.PROMPT_TEXT
            ):
                raise ControlError("desktop_control_interrupted")
            yield self.current
        finally:
            try:
                if self.current:
                    self.current.cancelled.set()
                    self.current.release()
            finally:
                self.current = None
                self.lock.release()

    def shutdown(self):
        current = self.current
        if current:
            current.cancelled.set()
