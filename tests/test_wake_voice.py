import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from fairy import wake_voice
from fairy.wake_voice import PersonalWake, distance, features

RATE = 16000


def word(pattern, seconds=0.7, *, speed=1.0, level=1.0, noise=0.0, seed=0):
    """A made-up spoken word: tone bursts that glide between the given frequencies."""
    length = int(RATE * seconds / speed)
    t = np.arange(length) / RATE
    positions = np.linspace(0, len(pattern) - 1, length)
    frequency = np.interp(positions, np.arange(len(pattern)), pattern)
    phase = 2 * np.pi * np.cumsum(frequency) / RATE
    envelope = np.sin(np.pi * np.arange(length) / length) ** 0.5
    signal = (np.sin(phase) + 0.4 * np.sin(2.1 * phase)) * envelope * 9000 * level
    signal += np.random.default_rng(seed).normal(0, noise * 9000, length)
    del t
    return np.clip(signal, -32768, 32767).astype("<i2").tobytes()


NAME = [350, 900, 1500, 800, 500]
OTHER = [1800, 600, 600, 1700, 300]


class FeatureTests(unittest.TestCase):
    def test_silence_and_tiny_clips_have_no_features(self):
        self.assertIsNone(features(bytes(32000)))
        self.assertIsNone(features(word(NAME)[:2000]))

    def test_the_same_word_is_close_and_another_word_is_far(self):
        a = features(word(NAME, level=1.0))
        same = features(word(NAME, speed=1.08, level=0.4, noise=0.02, seed=3))
        other = features(word(OTHER))
        self.assertLess(distance(a, same), 0.5 * distance(a, other))
        self.assertAlmostEqual(distance(a, a), 0.0, places=6)


class PersonalWakeTests(unittest.TestCase):
    def takes(self):
        return [
            word(NAME),
            word(NAME, speed=0.94, level=0.7, seed=1, noise=0.01),
            word(NAME, speed=1.06, level=1.2, seed=2, noise=0.02),
            word(NAME, speed=1.0, level=0.5, seed=4),
        ]

    def test_it_accepts_the_learned_name_and_rejects_other_sounds(self):
        model = PersonalWake.learn(self.takes())
        self.assertIsNotNone(model)
        for variant in (
            word(NAME, speed=0.92, level=0.3, seed=7),
            word(NAME, speed=1.1, noise=0.03, seed=8),
        ):
            self.assertTrue(model.matches(variant))
        self.assertFalse(model.matches(word(OTHER)))
        self.assertFalse(
            model.matches(
                np.random.default_rng(1).integers(-9000, 9000, 11000, dtype="<i2").tobytes()
            )
        )
        self.assertFalse(model.matches(bytes(20000)))
        # Only short, isolated sounds count: a long phrase is never a wake word.
        self.assertFalse(model.matches(word(NAME, seconds=3.0)))

    def test_too_few_or_inconsistent_samples_are_refused(self):
        self.assertIsNone(PersonalWake.learn(self.takes()[:2]))
        self.assertIsNone(
            PersonalWake.learn(
                [word(NAME), word(OTHER), word([300, 300, 1900]), word(NAME, speed=1.4)]
            )
        )

    def test_templates_round_trip_through_a_file_and_can_be_forgotten(self):
        model = PersonalWake.learn(self.takes())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "wake.npz"
            model.save(path)
            loaded = PersonalWake.load(path)
            self.assertEqual(len(loaded.templates), len(model.templates))
            self.assertAlmostEqual(loaded.threshold, model.threshold)
            self.assertTrue(loaded.matches(word(NAME, speed=1.03, seed=9)))
            PersonalWake.forget(path)
            self.assertIsNone(PersonalWake.load(path))
            PersonalWake.forget(path)  # Forgetting twice is fine
        self.assertIsNone(PersonalWake.load(Path(folder) / "missing.npz"))

    def test_only_features_are_stored_not_audio(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "wake.npz"
            PersonalWake.learn(self.takes()).save(path)
            self.assertLess(path.stat().st_size, 60_000)
            with np.load(path) as data:
                self.assertTrue(
                    all(data[name].dtype in (np.float32, np.float64) for name in data.files)
                )

    def test_default_location_is_inside_fairys_data_folder(self):
        with patch.dict(os.environ, {"LOCALAPPDATA": r"C:\\Data"}):
            self.assertEqual(
                wake_voice.storage_path(), Path(r"C:\\Data") / "Fairy AI" / "wake-voice.npz"
            )


@unittest.skipUnless(importlib.util.find_spec("pocketsphinx"), "Install the voice extra")
@unittest.skipUnless(os.environ.get("FAIRY_VOICE_FIXTURES"), "Supply controlled PCM fixtures")
class TeachingFlowTests(unittest.TestCase):
    def test_teaching_the_name_makes_the_personal_path_wake_fairy(self):
        from types import SimpleNamespace

        from fairy.voice_worker import Conversation

        base = Path(os.environ["FAIRY_VOICE_FIXTURES"])
        pcm = (base / "fairy_fixture_wake_th.pcm").read_bytes()
        silence = bytes(32000)
        events = []

        def feed(session, audio):
            for i in range(0, len(audio) - 959, 960):
                session.feed(audio[i : i + 960], partial=False)

        def scaled(gain):
            samples = np.frombuffer(pcm, "<i2").astype(np.float32) * gain
            return np.clip(samples, -32768, 32767).astype("<i2").tobytes()

        with (
            tempfile.TemporaryDirectory() as folder,
            patch.dict(os.environ, {"LOCALAPPDATA": folder}),
        ):
            session = Conversation(
                {"armed": True, "sensitivity": "normal"}, lambda *e: events.append(e)
            )
            self.addCleanup(session.close)
            # The built-in English spotter hears nothing, so only the learned voice can wake it.
            session.keyword = SimpleNamespace(matches=lambda audio: False)
            feed(session, scaled(1.0) + silence)
            self.assertNotIn(("wake",), events)
            session.command("calibrate")
            for gain in (1.0, 0.8, 1.15, 0.6):
                feed(session, scaled(gain) + silence)
            steps = [value for kind, value in events if kind == "calibration"]
            self.assertEqual(steps, ["0/4", "1/4", "2/4", "3/4", "4/4", "done"])
            self.assertEqual(session.mode, "armed")
            self.assertTrue(wake_voice.storage_path().is_file())
            events.clear()
            feed(session, scaled(0.32) + silence)
            self.assertIn(("wake",), events)
            # A fresh session loads what was learned; forgetting removes it.
            again = Conversation({"armed": True, "sensitivity": "normal"}, lambda *e: None)
            self.addCleanup(again.close)
            self.assertIsNotNone(again.personal)
            session.command("forget_voice")
            self.assertIsNone(session.personal)
            self.assertFalse(wake_voice.storage_path().exists())
            other = (base / "fairy_fixture_other.pcm").read_bytes()
            events.clear()
            session.keyword = SimpleNamespace(matches=lambda audio: False)
            feed(session, other + silence)
            self.assertNotIn(("wake",), events)


if __name__ == "__main__":
    unittest.main()
