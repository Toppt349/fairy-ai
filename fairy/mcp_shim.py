"""Start Windows-MCP with a smaller "AI is controlling this computer" banner.

Windows-MCP draws the banner at a fixed, presentation-sized scale and has no setting for it.
This script runs inside Windows-MCP's own Python environment (it imports nothing from Fairy).
It shrinks the rendered banner bitmap, then hands over to Windows-MCP's normal command line.
Nothing in the installed package is modified. Set FAIRY_MCP_NOTICE_SCALE (0.3 to 1.0) to change
the size; 1.0 keeps the original banner.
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


def patch(scale):
    from windows_mcp.desktop import control_overlay, control_overlay_art

    original = control_overlay_art._notice_bitmap

    def compact(screen_width):
        return shrink(original(screen_width), scale)

    # control_overlay imported the function by name, so both modules need the new one.
    control_overlay_art._notice_bitmap = compact
    control_overlay._notice_bitmap = compact


def main():
    try:
        patch(scale_from_environment())
    except Exception:  # A changed Windows-MCP must still start, with its normal banner.
        pass
    from windows_mcp.__main__ import main as windows_mcp_main

    sys.argv[0] = "windows-mcp"
    windows_mcp_main()


if __name__ == "__main__":
    main()
