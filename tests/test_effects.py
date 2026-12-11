import unittest
from unittest.mock import patch

import numpy as np
import test_desktop
from PySide6.QtWidgets import QPushButton

from fairy import effects


class RecipeTests(unittest.TestCase):
    def test_every_sound_is_short_not_clipped_and_ends_quietly(self):
        made = effects.recipes()
        self.assertEqual(set(made), set(effects.GROUPS))
        self.assertEqual(set(effects.NAMES), set(made) | {"reply", "wake"})
        for name, recipe in made.items():
            samples = effects.wav(*recipe)
            self.assertLess(len(samples) / effects.RATE, 2.5, name)
            self.assertLess(np.abs(samples.astype(int)).max(), 32767 * 0.5, name)
            self.assertGreater(np.abs(samples.astype(int)).max(), 3000, name)
            self.assertLess(np.abs(samples[-20:].astype(int)).max(), 3000, name)

    def test_odd_saved_tuning_is_ignored(self):
        self.assertEqual(effects.read_tuning('{"tap": [900, -99]}'), {"tap": (100, -12)})
        for bad in ("", "x", "[]", "[1]", '{"tap": 3}', '{"tap": []}', "null", '{"tap": null}'):
            self.assertEqual(effects.read_tuning(bad), {}, bad)

    def test_nothing_plays_before_the_app_starts_the_engine(self):
        self.assertFalse(effects.play("tap"))


class PlayerTests(test_desktop.DesktopTests):
    def test_switches_volume_and_new_buttons(self):
        window = self.window()
        player = effects.Player(window)
        self.addCleanup(player.sweeper.stop)
        extra = QPushButton("x", window)
        player.sweep()
        player.sweep()  # Found once only
        with patch.object(player, "play") as play:
            extra.click()
        play.assert_called_once_with("tap")
        self.assertTrue(player.allowed["tap"] and player.allowed["land"])
        self.store.set_preference("sound_buttons", "0")
        self.store.set_preference("sound_volume", "0")
        player.configure()
        self.assertFalse(player.allowed["tap"])
        self.assertTrue(player.allowed["land"])
        self.assertEqual(player.known["land"].volume(), 0)
        self.store.set_preference("sound_volume", "100")
        self.store.set_preference("sound_tuning", '{"tap": [0, 0], "hit": [50, -12]}')
        player.configure()
        self.assertEqual(player.known["tap"].volume(), 0)
        self.assertTrue(player.known["hit"].source().fileName().startswith("hit-12"))
        self.assertGreater((player.path / "hit-12.wav").stat().st_size, 50_000)  # Slower, so longer
        self.store.set_preference("sounds", "0")
        player.configure()
        self.assertFalse(any(player.allowed.values()))


def load_tests(loader, _tests, _pattern):
    """Only this file's own tests: DesktopTests is here for its window, not to run again."""
    suite = loader.loadTestsFromTestCase(RecipeTests)
    suite.addTest(PlayerTests("test_switches_volume_and_new_buttons"))
    return suite


if __name__ == "__main__":
    unittest.main()
