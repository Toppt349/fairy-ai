"""Qt-free Windows screen-control primitives adapted from Opensky 0.9.9 (MIT).

Ports five high-value reliability & precision algorithms from Opensky 0.9.9
(Copyright (c) 2026 Saad Kamal and Opensky contributors, MIT License) into
pure Python 3.12+ for Fairy AI:

1. ``scroll_moved`` — 9-column vertical pixel-shift correlation near the pointer
   to verify whether a scroll action actually moved the pane in the requested
   direction (ignoring blinking carets, clocks, and hover highlights).
2. ``detail_rect`` — normalized 0..1000 close-up zoom rectangle calculation with
   strict bounds checking for high-resolution region inspection.
3. ``expected_state_after_click`` — predictable post-click state expectation for
   checkboxes, switches, radios, tabs, and expandable menu items.
4. ``wait_foreground_stable`` — 400ms transition tolerance for brief Windows
   null-foreground/taskbar blips before injecting keyboard input.
5. ``win32_virtual_coords`` & ``capture_viewport_bgra`` — exact 65,536-step
   virtual-desktop coordinate mapping (``MOUSEEVENTF_VIRTUALDESK``) and fast
   Win32 BitBlt viewport capture for scroll verification.
"""

from __future__ import annotations

import asyncio
import ctypes
import ctypes.wintypes as wintypes
import math
import sys
import time
from typing import Callable

__all__ = [
    "capture_viewport_bgra",
    "detail_rect",
    "expected_state_after_click",
    "scroll_moved",
    "wait_foreground_stable",
    "win32_virtual_coords",
]


# ---------------------------------------------------------------------------
# 1. Directional Scroll-Motion Verification (Opensky app/controls/outcome.js)
# ---------------------------------------------------------------------------

def scroll_moved(
    before: bytes | bytearray | memoryview | None,
    after: bytes | bytearray | memoryview | None,
    width: int,
    height: int,
    x_norm: float,
    y_norm: float,
    dy: int,
) -> bool:
    """Return True only when pixels near ``(x_norm, y_norm)`` shifted in ``sign(dy)``.

    ``before`` and ``after`` are raw 4-byte-per-pixel (BGRA or RGBA) buffers of
    identical ``width * height * 4`` length. ``x_norm`` and ``y_norm`` are in
    ``0..1000`` normalized coordinates. ``dy > 0`` means scrolling down (content
    moves up, or vice versa depending on convention — sign consistency is checked
    against ``-sign(dy)`` so any consistent directional shift is verified).
    """
    if (
        not before
        or not after
        or not (0.0 <= x_norm <= 1000.0 and 0.0 <= y_norm <= 1000.0)
        or not dy
    ):
        return False
    if width < 32 or height < 32:
        return False
    expected_len = width * height * 4
    if len(before) != expected_len or len(after) != expected_len:
        return False

    cx = round((x_norm * (width - 1)) / 1000.0)
    cy = round((y_norm * (height - 1)) / 1000.0)
    gap = max(2, width // 55)
    stride = width * 4
    radius = math.ceil(height * 0.38)
    row_step = max(1, math.ceil(height / 100))

    samples: list[tuple[int, int, int]] = []
    start_row = max(0, cy - radius)
    end_row = min(height, cy + radius)
    for row in range(start_row, end_row, row_step):
        row_off = row * stride
        for line in range(-4, 5):
            col = cx + line * gap
            if col < 0 or col >= width:
                continue
            i = row_off + col * 4
            dist = (
                abs(before[i] - after[i])
                + abs(before[i + 1] - after[i + 1])
                + abs(before[i + 2] - after[i + 2])
            )
            if dist > 105:
                samples.append((i, row, line))

    if len(samples) < 12:
        return False

    min_span = height * 0.08
    max_shift = int(height * 0.88)

    def _best(direction: int) -> int:
        score = 0
        for shift in range(2, max_shift):
            delta = shift * direction
            delta_bytes = delta * stride
            total = 0
            hits = 0
            lines_mask = 0
            first_row = height
            last_row = 0
            for idx, row, line in samples:
                src = row + delta
                if src < 0 or src >= height:
                    continue
                total += 1
                j = idx + delta_bytes
                dist = (
                    abs(before[j] - after[idx])
                    + abs(before[j + 1] - after[idx + 1])
                    + abs(before[j + 2] - after[idx + 2])
                )
                if dist < 56:
                    hits += 1
                    lines_mask |= 1 << (line + 4)
                    if row < first_row:
                        first_row = row
                    if row > last_row:
                        last_row = row
            if (
                hits >= 12
                and (lines_mask & (lines_mask - 1)) != 0
                and (last_row - first_row) >= min_span
                and hits >= total * 0.65
            ):
                if hits > score:
                    score = hits
        return score

    sign_dy = 1 if dy > 0 else -1
    forward = _best(sign_dy)
    return forward >= len(samples) * 0.25 and forward > _best(-sign_dy) * 1.12


# ---------------------------------------------------------------------------
# 2. Close-Up Zoom Rectangle (Opensky app/screen-sample.js & controls/detail.js)
# ---------------------------------------------------------------------------

def detail_rect(
    width: int,
    height: int,
    box: dict[str, float | int],
) -> tuple[tuple[int, int, int, int], dict[str, float]] | None:
    """Convert normalized 0..1000 ``{x, y, w, h}`` into ``(left, top, right, bottom)`` pixels.

    Returns ``((left, top, right, bottom), normalized_region)`` or ``None`` if invalid.
    """
    if width <= 0 or height <= 0 or not isinstance(box, dict):
        return None
    try:
        x = float(box["x"])
        y = float(box["y"])
        w = float(box["w"])
        h = float(box["h"])
    except (KeyError, TypeError, ValueError):
        return None
    if not all(math.isfinite(v) for v in (x, y, w, h)):
        return None
    if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > 1000 or y + h > 1000:
        return None
    left = math.ceil((width * x) / 1000.0)
    top = math.ceil((height * y) / 1000.0)
    wide = math.floor((width * (x + w)) / 1000.0) - left
    tall = math.floor((height * (y + h)) / 1000.0) - top
    if wide <= 0 or tall <= 0 or left < 0 or top < 0 or left + wide > width or top + tall > height:
        return None
    region = {
        "x": (left * 1000.0) / width,
        "y": (top * 1000.0) / height,
        "w": (wide * 1000.0) / width,
        "h": (tall * 1000.0) / height,
    }
    return (left, top, left + wide, top + tall), region


# ---------------------------------------------------------------------------
# 3. Post-Click Control State Expectation (Opensky app/controls/guard.js)
# ---------------------------------------------------------------------------

def expected_state_after_click(role: str | None, state: bool | None) -> bool | None:
    """Return the expected boolean UIA state after a plain click, or None if unpredictable."""
    if not isinstance(state, bool) or not role:
        return None
    low = role.strip().lower()
    if low in {"radio", "radio button", "tab", "tab item"}:
        return True
    if low in {"checkbox", "check box", "switch", "toggle button", "menuitem", "menu item"}:
        return not state
    return None


# ---------------------------------------------------------------------------
# 4. Foreground Transition Tolerance (Opensky app/input-guard.js)
# ---------------------------------------------------------------------------

async def wait_foreground_stable(
    get_hwnd: Callable[[], int | None],
    *,
    expected: int | None = None,
    is_passing: Callable[[int], bool] | None = None,
    timeout: float = 0.4,
    interval: float = 0.005,
) -> int | None:
    """Wait briefly (<=400ms) through Windows' 15ms null/taskbar focus transitions."""
    deadline = time.monotonic() + max(0.0, timeout)
    passing = is_passing or (lambda _hwnd: False)
    while True:
        hwnd = get_hwnd()
        if (hwnd and (hwnd == expected or not passing(hwnd))) or time.monotonic() >= deadline:
            return hwnd
        await asyncio.sleep(interval)


# ---------------------------------------------------------------------------
# 5. Multi-Monitor Virtual-Desktop Coordinate Math & Fast BitBlt Capture
# ---------------------------------------------------------------------------

def win32_virtual_coords(
    x: int,
    y: int,
    virtual_bounds: tuple[int, int, int, int],
) -> tuple[int, int]:
    """Map physical ``(x, y)`` to Windows 65,536-step ``MOUSEEVENTF_VIRTUALDESK`` coords.

    ``virtual_bounds`` is ``(left, top, width, height)``. Rounding up with ``ceil``
    matches Opensky's ``windowsClick`` so Windows' integer truncation lands on the
    exact target pixel across scaled and multi-monitor displays.
    """
    left, top, width, height = virtual_bounds
    if width <= 0 or height <= 0:
        raise ValueError("virtual_bounds width and height must be positive")
    nx = math.ceil(((x - left) * 65536) / width)
    ny = math.ceil(((y - top) * 65536) / height)
    return max(0, min(65535, nx)), max(0, min(65535, ny))


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", _BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


def _screen_api():
    """Own copies of the two libraries: uiautomation sets types on the shared ones, and handles then fail now and then."""
    user32, gdi32, handle, number = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32"), wintypes.HANDLE, ctypes.c_int
    for call, result, *kinds in (
        (user32.GetDC, handle, handle),
        (user32.ReleaseDC, number, handle, handle),
        (gdi32.CreateCompatibleDC, handle, handle),
        (gdi32.CreateCompatibleBitmap, handle, handle, number, number),
        (gdi32.SelectObject, handle, handle, handle),
        (gdi32.SetStretchBltMode, number, handle, number),
        (gdi32.StretchBlt, number, handle, *[number] * 4, handle, *[number] * 4, wintypes.DWORD),
        (gdi32.GetDIBits, number, handle, handle, wintypes.UINT, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT),
        (gdi32.DeleteObject, number, handle),
        (gdi32.DeleteDC, number, handle),
    ):
        call.restype, call.argtypes = result, kinds
    return user32, gdi32


def capture_viewport_bgra(
    left: int,
    top: int,
    width: int,
    height: int,
    *,
    max_width: int = 320,
) -> tuple[bytes, int, int] | None:
    """Fast (<15ms) downsampled Win32 BitBlt capture of a screen region for scroll checks.

    Returns ``(bgra_bytes, out_w, out_h)`` or ``None`` on non-Windows/headless systems.
    """
    if sys.platform != "win32" or width < 32 or height < 32:
        return None
    scale = min(1.0, max_width / float(max(width, 1)))
    out_w = max(32, round(width * scale))
    out_h = max(32, round(height * scale))
    user32, gdi32 = _screen_api()
    hdc_screen = user32.GetDC(0)
    if not hdc_screen:
        return None
    hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
    hbmp = gdi32.CreateCompatibleBitmap(hdc_screen, out_w, out_h)
    old = gdi32.SelectObject(hdc_mem, hbmp)
    try:
        # HALFTONE (4) / COLORONCOLOR (3) fast stretch
        gdi32.SetStretchBltMode(hdc_mem, 3)
        SRCCOPY = 0x00CC0020
        ok = gdi32.StretchBlt(
            hdc_mem, 0, 0, out_w, out_h,
            hdc_screen, int(left), int(top), int(width), int(height),
            SRCCOPY,
        )
        if not ok:
            return None
        bmi = _BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = out_w
        bmi.bmiHeader.biHeight = -out_h  # top-down DIB
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = 0  # BI_RGB
        buf = ctypes.create_string_buffer(out_w * out_h * 4)
        rows = gdi32.GetDIBits(hdc_mem, hbmp, 0, out_h, buf, ctypes.byref(bmi), 0)
        if rows != out_h:
            return None
        return buf.raw, out_w, out_h
    except Exception:
        return None
    finally:
        gdi32.SelectObject(hdc_mem, old)
        gdi32.DeleteObject(hbmp)
        gdi32.DeleteDC(hdc_mem)
        user32.ReleaseDC(0, hdc_screen)
