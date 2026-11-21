"""Start Windows-MCP with Fairy's control banner and mouse rules.

This script runs inside Windows-MCP's own Python environment (it imports nothing from Fairy)
and patches the running copy only. Nothing in the installed package is modified.
- The "AI is controlling this computer" banner is drawn smaller (FAIRY_MCP_NOTICE_SCALE, 0.3-1.0)
  and names Fairy's short stop key (FAIRY_MCP_STOP_KEYS, for example "Ctrl + Alt + X").
- Moving the mouse no longer hands control back to the user. Key presses and mouse clicks still
  do, and Fairy's own stop key ends the turn. Set FAIRY_MCP_MOUSE_MOVE_CANCELS=1 to restore it.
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


def patch_control():
    from windows_mcp.desktop import control

    control.ControlCoordinator._queue = ignoring_mouse_movement(control.ControlCoordinator._queue)


def patch_notice_text(stop_keys):
    from windows_mcp.desktop import control_overlay_art as art

    art._NOTICE_SHORTCUT = stop_keys
    art._NOTICE_MOUSE_HINT = "You can still move the mouse"
    art._NOTICE_HINT = f"press {stop_keys} to stop"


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
    steps = [lambda: patch(scale_from_environment())]
    if os.environ.get("FAIRY_MCP_MOUSE_MOVE_CANCELS") != "1":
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
