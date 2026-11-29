"""Start Windows-MCP with Fairy's control banner and mouse rules.

This script runs inside Windows-MCP's own Python environment (it imports nothing from Fairy)
and patches the running copy only. Nothing in the installed package is modified.
- The "AI is controlling this computer" banner is drawn smaller (FAIRY_MCP_NOTICE_SCALE, 0.3-1.0)
  and names Fairy's short stop key (FAIRY_MCP_STOP_KEYS, for example "Ctrl + Alt + X").
- The fixed pause after a click, key combination or wheel notch is shortened from 0.5 s to 0.2 s.
- The user's mouse is no longer frozen while the AI works. Windows-MCP normally swallows the
  physical mouse during a control period; the hook now passes it through. Set
  FAIRY_MCP_BLOCK_MOUSE=1 to freeze it again.
- Moving the mouse still hands control back to the user, as Windows-MCP does by default. Set
  FAIRY_MCP_IGNORE_MOUSE_MOVE=1 to let the mouse move freely; key presses and clicks still count.
"""

import os
import sys

DEFAULT_SCALE = 0.5


def scale_from_environment():
    try:
        value = float(os.environ.get("FAIRY_MCP_NOTICE_SCALE", DEFAULT_SCALE))
    except ValueError:
        return DEFAULT_SCALE
    return min(1.0, max(0.3, value))


def shrink(bitmap, scale):
    """Scale a (width, height, premultiplied BGRA bytes) banner without re-premultiplying."""
    from PIL import Image

    if bitmap is None or scale >= 1.0:
        return bitmap
    width, height, data = bitmap
    image = Image.frombytes("RGBA", (width, height), data, "raw", "BGRA")
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    # One channel at a time: Pillow would premultiply an RGBA resize a second time.
    channels = [channel.resize(size, Image.Resampling.LANCZOS) for channel in image.split()]
    return (*size, Image.merge("RGBA", channels).tobytes("raw", "BGRA"))


WM_MOUSEMOVE = 0x0200


def ignoring_mouse_movement(original):
    """Wrap ControlCoordinator._queue so plain mouse movement is not user takeover."""

    def queue(self, event):
        if event and (event[0] == "raw" or (event[0] == "point" and event[-1] == WM_MOUSEMOVE)):
            return None
        return original(self, event)

    return queue


def keeping_activity_clock(original, is_movement):
    """Wrap a hook so a plain mouse move leaves the "user was last active at" clock untouched.

    Windows-MCP asks the user to wait 10 s after any recorded input, and that clock is written
    by the hooks before events reach the queue, so dropping queued events is not enough.
    """

    def wrapper(owner, *args):
        before = owner._last_physical_event
        result = original(owner, *args)
        if is_movement(args):
            owner._last_physical_event = before
        return result

    return wrapper


def allowing_physical_mouse(original):
    """Wrap the mouse hook so it never swallows the user's own mouse input.

    During a control period Windows-MCP sets `_suppress`, and the hook then returns 1 for every
    physical mouse event, which freezes the pointer. The injected clicks of the AI are never
    swallowed, so Fairy still works; the user's own movement still counts as taking control back.
    """

    def wrapper(owner, code, wparam, lparam):
        suppressed = owner._suppress
        owner._suppress = False
        try:
            return original(owner, code, wparam, lparam)
        finally:
            if owner._suppress is False:  # Leave a change made meanwhile by another thread alone
                owner._suppress = suppressed

    return wrapper


def patch_mouse_free():
    from windows_mcp.desktop import control_hooks

    control_hooks.physical_mouse = allowing_physical_mouse(control_hooks.physical_mouse)


def patch_control():
    from windows_mcp.desktop import control, control_hooks

    control.ControlCoordinator._queue = ignoring_mouse_movement(control.ControlCoordinator._queue)
    # physical_mouse(owner, code, wparam, lparam): wparam is the mouse message.
    control_hooks.physical_mouse = keeping_activity_clock(
        control_hooks.physical_mouse, lambda args: args[1] == WM_MOUSEMOVE
    )
    # raw_input(owner, lparam) reports relative motion only.
    control_hooks.raw_input = keeping_activity_clock(control_hooks.raw_input, lambda args: True)


def patch_notice_text(stop_keys):
    from windows_mcp.desktop import control_overlay_art as art

    art._NOTICE_SHORTCUT = stop_keys
    art._NOTICE_HINT = f"or press {stop_keys} to stop"


# Windows-MCP sleeps 0.5 s after every click, key combination and wheel notch. Fairy reads the screen
# again until it has changed, so that pause is mostly idle time; a short one stays for the app to react.
INPUT_WAIT = 0.2
INPUT_FUNCTIONS = ("Click", "RightClick", "MiddleClick", "SendKeys", "WheelDown", "WheelUp")


def patch_quick_input(wait=INPUT_WAIT):
    from windows_mcp.uia import core

    for name in INPUT_FUNCTIONS:
        function = getattr(core, name)
        defaults = list(function.__defaults__)
        code = function.__code__
        names = code.co_varnames[code.co_argcount - len(defaults) : code.co_argcount]
        at = names.index("waitTime")
        defaults[at] = min(defaults[at], wait)  # Callers that name their own wait keep it
        function.__defaults__ = tuple(defaults)


def patch(scale):
    from windows_mcp.desktop import control_overlay, control_overlay_art

    original = control_overlay_art._notice_bitmap

    def compact(screen_width):
        return shrink(original(screen_width), scale)

    # control_overlay imported the function by name, so both modules need the new one.
    control_overlay_art._notice_bitmap = compact
    control_overlay._notice_bitmap = compact


def main():
    # Each patch stands alone: a changed Windows-MCP must still start, just less customised.
    steps = [lambda: patch(scale_from_environment()), patch_quick_input]
    if os.environ.get("FAIRY_MCP_BLOCK_MOUSE") != "1":
        steps.append(patch_mouse_free)
    if os.environ.get("FAIRY_MCP_IGNORE_MOUSE_MOVE") == "1":
        steps.append(patch_control)
    if keys := os.environ.get("FAIRY_MCP_STOP_KEYS", "").strip():
        steps.append(lambda: patch_notice_text(keys[:40]))
    for step in steps:
        try:
            step()
        except Exception:
            pass
    from windows_mcp.__main__ import main as windows_mcp_main

    sys.argv[0] = "windows-mcp"
    windows_mcp_main()


if __name__ == "__main__":
    main()
