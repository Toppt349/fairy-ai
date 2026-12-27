"""A model that rests is woken when the user begins to type or speak, not when the question is sent."""

import unittest
from contextlib import contextmanager
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PySide6.QtWidgets import QApplication

from fairy.core import Provider
from tests import test_desktop as desktop


class WakeModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        desktop.DesktopTests.setUp(self)
        self.main = desktop.DesktopTests.window(self)

    @contextmanager
    def resting(self, control=True, provider=Provider.FAIRY, covered=False):
        """Both engines rest. Gives what wakes the main one, and the small one of control mode."""
        self.main.control_only = control
        self.main.profile = replace(self.main.profile, provider=provider)
        main, small = (SimpleNamespace(asleep=True, wake=Mock()) for _ in range(2))
        with (
            patch("fairy.window.shared", return_value=main),
            patch("fairy.freefall.picker.engine", return_value=small),
            patch("fairy.window.screen_covered", return_value=covered),
        ):
            yield main.wake, small.wake

    def test_typing_wakes_both_models_of_control_mode(self):
        with self.resting() as (main, small):
            self.main.input.setPlainText("ก")
        main.assert_called_once_with(None)
        small.assert_called_once_with(main.return_value)  # The one that points goes first

    def test_typing_in_the_island_wakes_them_too(self):
        with self.resting() as (main, _):
            self.main.island.entry.setText("ก")
        main.assert_called_with(None)

    def test_speech_wakes_them(self):
        for event in ("begin", "wake"):
            with self.resting() as (main, _):
                self.main.voice.handle_event(event, "")
            main.assert_called_with(None)

    def test_an_order_spoken_to_gemini_live_wakes_them_before_it_ends(self):
        self.main.gemini_live_worker = Mock()
        for control in (True, False):
            with self.resting(control=control) as (main, _), patch.object(self.main, "update_copilot_mic"):
                self.main.update_live_transcript("เปิด")
            self.assertEqual(main.called, control)
        self.main.gemini_live_worker = None

    def test_the_chat_needs_its_own_model_only(self):
        with self.resting(control=False) as (main, small):
            self.main.input.setPlainText("ก")
        main.assert_called_with(None)
        small.assert_not_called()

    def test_nothing_is_loaded_for_an_online_model_or_over_a_game(self):
        for case in ({"provider": Provider.GEMINI}, {"covered": True}):
            with self.resting(**case) as (main, small):
                self.main.wake_local_model()
            main.assert_not_called()
            small.assert_not_called()


if __name__ == "__main__":
    unittest.main()