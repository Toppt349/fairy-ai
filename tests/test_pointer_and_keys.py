import unittest
from types import SimpleNamespace

from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication

from fairy import displays, hotkey
from fairy.ai_cursor import physical_to_logical


class HotkeyTests(unittest.TestCase):
    def test_specs_are_parsed_and_unusable_ones_rejected(self):
        self.assertEqual(hotkey.parse("Ctrl+Alt+X"), (0x2 | 0x1, ord("X")))
        self.assertEqual(hotkey.parse("ctrl + shift + space"), (0x2 | 0x4, 0x20))
        for bad in ("", "X", "Ctrl+", "Foo+X", "Ctrl+Alt+Enter", "Ctrl+Alt+XY"):
            self.assertIsNone(hotkey.parse(bad), bad)
        self.assertEqual(hotkey.label("Ctrl+Alt+X"), "Ctrl + Alt + X")
        self.assertTrue(all(hotkey.parse(choice) for choice in hotkey.CHOICES))

    def test_a_global_key_can_be_taken_and_released(self):
        QApplication.instance() or QApplication([])
        first, second = hotkey.StopHotkey(lambda: None), hotkey.StopHotkey(lambda: None)
        try:
            self.assertTrue(first.register("Ctrl+Alt+Esc"))
            # The same key cannot belong to two registrations at once.
            self.assertFalse(second.register("Ctrl+Alt+Esc"))
        finally:
            first.unregister()
        self.assertEqual(first.spec, "")


class DisplayChoiceTests(unittest.TestCase):
    def test_saved_text_round_trips(self):
        self.assertIsNone(displays.choice("all"))
        self.assertIsNone(displays.choice(""))
        self.assertEqual(displays.choice("a|b"), frozenset({"a", "b"}))
        self.assertEqual(displays.saved(True, {"a"}), "all")
        self.assertEqual(displays.saved(False, set()), "all")
        self.assertEqual(displays.saved(False, {"b", "a"}), "a|b")

    def test_windows_lists_this_pcs_monitors(self):
        found = displays.list_displays()
        self.assertTrue(found)
        self.assertTrue(all(d.width > 0 and d.height > 0 for d in found))


class PointerMappingTests(unittest.TestCase):
    def test_physical_points_land_on_the_matching_scaled_monitor(self):
        def screen(x, ratio):
            return SimpleNamespace(
                geometry=lambda: QRect(x, 0, round(1920 / ratio), round(1080 / ratio)),
                devicePixelRatio=lambda: ratio,
            )

        shown = [
            displays.Display("\\\\.\\DISPLAY2", 0, 0, 1920, 1080, True),
            displays.Display("\\\\.\\DISPLAY1", 1920, 0, 3840, 1080, False),
        ]
        screens = [screen(1280, 1.5), screen(0, 1.0)]  # Given out of order on purpose
        self.assertEqual(physical_to_logical(960, 540, screens, shown), (960.0, 540.0))
        # 150% monitor: 300 physical pixels in from its left edge are 200 logical pixels.
        self.assertEqual(physical_to_logical(2220, 300, screens, shown), (1280 + 200.0, 200.0))
        self.assertEqual(physical_to_logical(9000, 5, screens, shown), (9000.0, 5.0))


if __name__ == "__main__":
    unittest.main()
