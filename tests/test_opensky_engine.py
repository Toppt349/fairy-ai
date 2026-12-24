"""Regression tests for fairy.opensky_engine (Opensky 0.9.9 MIT adaptations)."""

from __future__ import annotations

import math
import sys
import unittest
from types import SimpleNamespace

from fairy import agent, opensky_engine


def _make_stripes_frame(width: int, height: int, offset_y: int = 0) -> bytes:
    """Create a synthetic textured BGRA frame with varied horizontal bands."""
    buf = bytearray(width * height * 4)
    for row in range(height):
        src_row = row + offset_y
        # Non-periodic multi-frequency pattern so directional shift is unambiguous
        if 0 <= src_row < height:
            r = (src_row * 7 + (src_row // 5) * 43) % 256
            g = (src_row * 13 + (src_row // 3) * 29) % 256
            b = (src_row * 19 + (src_row // 7) * 53) % 256
        else:
            r = g = b = 240
        row_off = row * width * 4
        for col in range(width):
            i = row_off + col * 4
            buf[i] = (b + (col % 17) * 3) % 256
            buf[i + 1] = (g + (col % 11) * 5) % 256
            buf[i + 2] = (r + (col % 13) * 7) % 256
            buf[i + 3] = 255
    return bytes(buf)


class OpenSkyEngineTests(unittest.IsolatedAsyncioTestCase):
    def test_scroll_moved_detects_matching_direction_and_rejects_opposite_or_static(self):
        w, h = 120, 120
        before = _make_stripes_frame(w, h, offset_y=0)
        scrolled_down = _make_stripes_frame(w, h, offset_y=18)
        scrolled_up = _make_stripes_frame(w, h, offset_y=-18)

        self.assertTrue(opensky_engine.scroll_moved(before, scrolled_down, w, h, 500, 500, dy=1))
        self.assertFalse(opensky_engine.scroll_moved(before, scrolled_down, w, h, 500, 500, dy=-1))
        self.assertTrue(opensky_engine.scroll_moved(before, scrolled_up, w, h, 500, 500, dy=-1))
        self.assertFalse(opensky_engine.scroll_moved(before, before, w, h, 500, 500, dy=1))
        self.assertFalse(opensky_engine.scroll_moved(before, scrolled_down, w, h, 500, 500, dy=0))
        self.assertFalse(opensky_engine.scroll_moved(b"short", scrolled_down, w, h, 500, 500, dy=1))

    def test_detail_rect_validates_and_scales_normalized_box(self):
        result = opensky_engine.detail_rect(1920, 1080, {"x": 250, "y": 250, "w": 500, "h": 500})
        self.assertIsNotNone(result)
        rect, region = result
        self.assertEqual(rect, (480, 270, 1440, 810))
        self.assertAlmostEqual(region["x"], 250.0, places=2)
        self.assertAlmostEqual(region["w"], 500.0, places=2)

        self.assertIsNone(opensky_engine.detail_rect(1920, 1080, {"x": -1, "y": 0, "w": 100, "h": 100}))
        self.assertIsNone(opensky_engine.detail_rect(1920, 1080, {"x": 900, "y": 0, "w": 200, "h": 100}))
        self.assertIsNone(opensky_engine.detail_rect(1920, 1080, {"x": math.nan, "y": 0, "w": 100, "h": 100}))

    def test_expected_state_after_click(self):
        self.assertIs(opensky_engine.expected_state_after_click("checkbox", False), True)
        self.assertIs(opensky_engine.expected_state_after_click("switch", True), False)
        self.assertIs(opensky_engine.expected_state_after_click("menuitem", False), True)
        self.assertIs(opensky_engine.expected_state_after_click("radio", False), True)
        self.assertIs(opensky_engine.expected_state_after_click("tab", True), True)
        self.assertIsNone(opensky_engine.expected_state_after_click("button", True))
        self.assertIsNone(opensky_engine.expected_state_after_click("checkbox", None))

    async def test_wait_foreground_stable_skips_transient_taskbar_blip(self):
        seq = iter([0, 999, 999, 4242])
        hwnd = await opensky_engine.wait_foreground_stable(
            lambda: next(seq, 4242),
            is_passing=lambda h: h == 999,
            timeout=0.3,
            interval=0.001,
        )
        self.assertEqual(hwnd, 4242)

    def test_win32_virtual_coords_handles_negative_secondary_monitor_offset(self):
        # Dual monitor: secondary left monitor (-1920..0) + primary (0..1920) -> width=3840
        nx, ny = opensky_engine.win32_virtual_coords(0, 540, (-1920, 0, 3840, 1080))
        self.assertEqual(nx, 32768)
        self.assertEqual(ny, 32768)

    @unittest.skipUnless(sys.platform == "win32", "Windows only")
    def test_a_handle_above_32_bits_does_not_stop_the_picture(self):
        # Seen in real use: "int too long to convert" after Fairy had been open for a while, and the scroll order ended
        user32, gdi32 = opensky_engine._screen_api()
        high = 0xFFFFFFFF8A050F24  # Belongs to nothing, so Windows only says no
        self.assertFalse(gdi32.SelectObject(high, high))
        self.assertFalse(gdi32.DeleteObject(high))
        self.assertFalse(gdi32.StretchBlt(high, 0, 0, 1, 1, high, 0, 0, 1, 1, 0x00CC0020))
        self.assertFalse(gdi32.GetDIBits(high, high, 0, 1, None, None, 0))
        self.assertFalse(user32.ReleaseDC(0, high))

    def test_agent_zoom_region_accepts_opensky_normalized_box(self):
        ag = agent.Agent("ซูมดูปุ่มเล็ก", SimpleNamespace(can_see=True), lambda _s: None, internal=None)
        ag.bounds = [(0, 0, 1920, 1080)]
        ag.shot = (0, 0, 1.5, 1280, 720, 8, 6)
        region = ag.zoom_region({"do": "zoom", "x": 400, "y": 300, "w": 200, "h": 200})
        self.assertIsNotNone(region)
        self.assertEqual(len(region), 4)
        self.assertGreater(region[2] - region[0], 300)
        self.assertGreater(region[3] - region[1], 150)


if __name__ == "__main__":
    unittest.main()
