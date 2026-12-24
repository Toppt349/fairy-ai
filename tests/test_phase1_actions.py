import json
import unittest

from fairy.freefall.core.act.mapping import Mapping
from fairy.freefall.core.commands import NORM1000, LineParser
from fairy.freefall.core.types import DisplayGeometry, Frame
from fairy.freefall.local_vlm import command_line


class ActionTests(unittest.TestCase):
    def test_detail_bounds_and_invalid_actions(self):
        from fairy.freefall.local_vlm import detail_command, zoom_box

        request = dict(action="zoom", x=250, y=250, w=250, h=250)
        self.assertEqual(zoom_box(request, 801, 601), (201, 151, 400, 300))
        for invalid in (dict(x=True), dict(w=0), dict(x=990), dict(h=501)):
            with self.assertRaises(ValueError):
                zoom_box(request | invalid, 800, 600)
        for raw in ('{"action":"click","x":1000,"y":0}', '{"action":"type","text":"x"}'):
            with self.assertRaises(ValueError):
                detail_command(raw, (0, 0, 400, 300), (800, 600), (800, 600))

    def test_opensky_review_catches_small_target_and_ignores_distant_changes(self):
        from PIL import Image

        from fairy.freefall.click_review import patch_matches
        from fairy.freefall.core.capture.gate import encode_jpeg

        screen = Image.new("RGB", (1280, 720), "white")
        frame = encode_jpeg(screen)
        screen.paste("black", (1000, 60, 1200, 300))
        self.assertTrue(patch_matches(frame, screen, 5, 5))
        screen.paste("black", (1, 1, 17, 17))
        self.assertFalse(patch_matches(frame, screen, 5, 5))
        self.assertFalse(patch_matches(frame, screen, -1, 5))

    def test_commands(self):
        for obj, line in [
            ({"action": "click", "element": 1}, "click 0 1000 left x1"),
            ({"action": "click", "element": {"text": "Filter", "x": 900, "y": 68}}, "click 900 68 left x1"),
            ({"action": "move", "x": 0, "y": 1000}, "move 0 1000"),
            ({"action": "drag", "x1": 0, "y1": 1, "x2": 2, "y2": 3}, "drag 0 1 2 3"),
            ({"action": "type", "text": "ภาษาไทย", "enter": True}, 'type "ภาษาไทย" \npress return'),
            ({"action": "hotkey", "keys": ["ctrl", "c"]}, "press ctrl+c"),
            ({"action": "scroll", "x": 20, "y": 10, "delta_y": -100}, "scroll 20 10 0 -100"),
            ({"action": "wait", "ms": 200}, "wait 200"),
            ({"action": "ask_user", "message": "ไหน"}, 'say "ไหน"'),
            ({"action": "done", "summary": "ok"}, 'done "ok"'),
        ]:
            with self.subTest(obj=obj):
                self.assertEqual(command_line(json.dumps(obj), {1: (0, 1000)}), line + "\n")

    def test_normalized_target_maps_to_physical_multimonitor_coordinates(self):
        frame = Frame(b"", 1280, 720, 0, display=DisplayGeometry(0, -1920, 0, 3840, 2160, 1))
        mapping = Mapping.for_frame(frame)
        for x, y in [(-1800, 150), (-5, 900), (1200, 1800)]:
            sx, sy = mapping.to_shot(x, y)
            nx, ny = round(sx * 1000 / frame.width), round(sy * 1000 / frame.height)
            parser = LineParser(width=frame.width, height=frame.height, space=NORM1000)
            result = parser.feed(f"click {nx} {ny}\n")[0]
            actual = mapping.to_global(result.args["x"], result.args["y"])
            self.assertLessEqual(abs(actual[0] - x), 5)
            self.assertLessEqual(abs(actual[1] - y), 5)

    def test_models_that_point_on_the_grid(self):
        from fairy.freefall.core.commands import PIXELS, model_space

        for name in ("Holo-3.1-4B.Q5_K_S", "gemma-4-E2B-it-Artemis-Q3_K_L", "qwen/qwen3.8-27b", "Qwen3VL-2B-Instruct-Q4_K_M", "gemini-3.5-flash"):
            self.assertEqual(model_space(name), NORM1000, name)
        for name in ("gpt-6.1-terra", "qwen2.5-vl-7b", "gemma-2-9b"):
            self.assertEqual(model_space(name), PIXELS, name)

    def test_invalid_objects(self):
        for obj in [
            {"action": "click", "x": 1, "y": 1001},
            {"action": "click", "element": 9},
            {"action": "click", "element": {"x": 1, "y": 1001}},
            {"action": "click", "element": {"text": "Filter"}},
            {"action": "click", "element": {"x": 1, "y": 1}, "x": 2, "y": 2},
            {"action": "move", "x": True, "y": 3},
            {"action": "hotkey", "keys": ["ctrl\npress return"]},
            {"action": "done", "summary": "ok", "extra": 1},
        ]:
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                command_line(json.dumps(obj))
