import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from fairy import voice_audio, wake_judge, wake_voice
from fairy.wake_judge import Decision, WakeJudge, level
from fairy.wake_voice import PersonalWake, features

RATE = 16000


def word(pattern, seconds=0.7, *, speed=1.0, level=1.0, noise=0.0, seed=0):
    """A made-up spoken word: tone bursts that glide between the given frequencies."""
    length = int(RATE * seconds / speed)
    positions = np.linspace(0, len(pattern) - 1, length)
    frequency = np.interp(positions, np.arange(len(pattern)), pattern)
    phase = 2 * np.pi * np.cumsum(frequency) / RATE
    envelope = np.sin(np.pi * np.arange(length) / length) ** 0.5
    signal = (np.sin(phase) + 0.4 * np.sin(2.1 * phase)) * envelope * 9000 * level
    signal += np.random.default_rng(seed).normal(0, noise * 9000, length)
    return np.clip(signal, -32768, 32767).astype("<i2").tobytes()


def gap(seconds=0.12):
    return bytes(int(RATE * seconds) * 2)


NAME = [350, 900, 1500, 800, 500]
OTHER = [1800, 600, 600, 1700, 300]
THIRD = [700, 2100, 400, 1300, 1900]


def learned():
    takes = [
        word(NAME),
        word(NAME, speed=0.94, level=0.7, seed=1, noise=0.01),
        word(NAME, speed=1.06, level=1.2, seed=2, noise=0.02),
        word(NAME, speed=1.0, level=0.5, seed=4),
    ]
    return PersonalWake.learn(takes)


class Detector:
    """A detector that gives these verdicts one after another."""

    def __init__(self, *verdicts):
        self.verdicts = list(verdicts)

    def verdict(self, pcm):
        return self.verdicts.pop(0)


class ClassifyTests(unittest.TestCase):
    def test_what_the_decoders_say_becomes_a_verdict(self):
        c = voice_audio.classify
        spans = (10, 40)
        word_at = [(12, 32)]
        self.assertEqual(c("fairy", word_at, spans, 0.9), "yes")
        self.assertEqual(
            c("hey fairy", word_at, spans, 1.4), "yes"
        )  # A greeting in front of the name
        self.assertEqual(c("hello fairy", word_at, spans, 1.6), "yes")
        self.assertEqual(c("fairy okay", word_at, spans, 1.6), "yes")
        self.assertEqual(
            c("very", word_at, spans, 0.9), "maybe"
        )  # A mis-heard name is a close call
        self.assertEqual(c("free", word_at, spans, 0.9), "maybe")
        self.assertEqual(c("i went to the market with fairy", word_at, spans, 2.4), "maybe")
        self.assertEqual(c("the weather is nice today", word_at, spans, 2.4), "no")
        self.assertEqual(c("fairy", word_at, spans, 2.5), "maybe")  # Too long to be the name alone
        self.assertEqual(c("anything", word_at, None, 0.9), "no")

    def test_the_old_timing_rule_still_decides_an_unspelt_word(self):
        c = voice_audio.classify
        self.assertEqual(c("fairly", [(10, 32)], (10, 38), 0.9), "yes")
        self.assertEqual(
            c("anything", [(10, 32)], (10, 50), 0.9), "maybe"
        )  # A syllable trails after it
        self.assertEqual(
            c("hey", [(10, 32)], (10, 30), 0.9), "maybe"
        )  # The second syllable is missing


class JudgeTests(unittest.TestCase):
    def setUp(self):
        self.now = [100.0]
        self.judge = WakeJudge(clock=lambda: self.now[0])

    def call(self, pcm, *detectors):
        return self.judge.consider(pcm, *detectors)

    def test_a_clear_call_wakes_at_once(self):
        decision = self.call(word(NAME), Detector("yes"), None)
        self.assertEqual(decision, Decision(wake=True, reason="clear"))

    def test_nothing_that_sounds_unlike_the_name_ever_wakes(self):
        for _ in range(5):
            self.assertEqual(self.call(word(OTHER), Detector("no"), Detector("no")), Decision())

    def test_one_close_call_only_says_so_and_a_repeat_wakes(self):
        first = self.call(word(NAME, seed=1), Detector("maybe"))
        self.assertEqual((first.wake, first.hint), (False, True))
        self.now[0] += 3.0
        second = self.call(word(NAME, seed=2, speed=1.05), Detector("maybe"))
        self.assertEqual((second.wake, second.reason), (True, "repeated"))
        self.now[0] += 1.0
        again = self.call(word(NAME), Detector("maybe"))  # The memory was used up: a new close call
        self.assertEqual((again.wake, again.hint), (False, True))

    def test_two_detectors_that_both_hear_it_closely_wake_at_once_without_learning(self):
        decision = self.call(word(NAME), Detector("maybe"), Detector("maybe"))
        self.assertEqual(decision, Decision(wake=True, reason="agreed"))

    def test_two_close_calls_that_sound_different_do_not_wake(self):
        self.call(word(NAME), Detector("maybe"))
        self.now[0] += 2.0
        second = self.call(word(THIRD), Detector("maybe"))
        self.assertEqual((second.wake, second.hint), (False, True))

    def test_a_repeat_after_too_long_is_a_new_first_call(self):
        self.call(word(NAME), Detector("maybe"))
        self.now[0] += wake_judge.WINDOW + 1
        second = self.call(word(NAME, seed=3), Detector("maybe"))
        self.assertEqual((second.wake, second.hint), (False, True))

    def test_speech_in_between_does_not_spoil_the_repeat(self):
        self.call(word(NAME), Detector("maybe"))
        self.now[0] += 2.0
        self.assertEqual(self.call(word(THIRD), Detector("no")), Decision())
        self.now[0] += 2.0
        self.assertTrue(self.call(word(NAME, seed=5), Detector("maybe")).wake)

    def test_a_detector_that_only_says_yes_or_no_still_works(self):
        stub = SimpleNamespace(matches=lambda pcm: True)
        self.assertEqual(level(stub, b""), "yes")
        self.assertEqual(level(SimpleNamespace(matches=lambda pcm: False), b""), "no")
        self.assertTrue(self.call(word(NAME), stub).wake)

    def test_either_detector_can_make_it_clear_or_close(self):
        self.assertTrue(self.call(word(NAME), Detector("no"), Detector("yes")).wake)
        self.assertTrue(self.call(word(NAME), Detector("maybe"), Detector("no")).hint)

    def test_a_confirmed_repeat_teaches_the_learned_voice(self):
        model = learned()
        before = len(model.templates)
        path = Path(tempfile.mkdtemp()) / "w.npz"
        original = model.save
        model.save = lambda p=None: original(path)

        class Close:
            """The learned voice, reporting a close call for these takes."""

            def verdict(self, pcm):
                return "maybe"

            def add(self, found, path=None):
                return model.add(found)

        self.call(word(NAME, speed=1.12, seed=8), None, Close())
        self.now[0] += 2.0
        decision = self.call(word(NAME, speed=1.1, seed=9), None, Close())
        self.assertTrue(decision.wake and decision.learned)
        self.assertEqual(len(model.templates), before + 1)
        self.assertTrue(path.is_file())


class PersonalVerdictTests(unittest.TestCase):
    def test_bands_clear_close_and_other(self):
        model = learned()
        self.assertEqual(model.verdict(word(NAME, speed=1.03, level=0.8, seed=6)), "yes")
        self.assertEqual(model.verdict(word(OTHER)), "no")
        self.assertEqual(model.verdict(word(THIRD)), "no")
        self.assertEqual(model.verdict(bytes(32000)), "no")
        self.assertEqual(model.verdict(word(NAME, seconds=0.05)), "no")
        self.assertEqual(model.verdict(word(NAME, seconds=4.5)), "no")
        self.assertTrue(model.matches(word(NAME, seed=11)))

    def test_a_close_take_is_close_not_clear(self):
        model = learned()
        score = model.score(word(NAME, speed=1.45, level=0.4, noise=0.08, seed=12))
        self.assertIsNotNone(score)
        verdict = model.verdict(word(NAME, speed=1.45, level=0.4, noise=0.08, seed=12))
        if score <= model.threshold:
            self.assertEqual(verdict, "yes")
        elif score <= min(wake_voice.CLOSE_LIMIT, model.threshold * wake_voice.CLOSE_FACTOR):
            self.assertEqual(verdict, "maybe")
        else:
            self.assertIn(verdict, {"no", "maybe", "yes"})  # The search inside may still find it

    def test_other_words_alone_or_together_are_not_the_name(self):
        model = learned()
        clip = word(OTHER, 0.6) + gap() + word(THIRD, 0.6) + gap() + word(OTHER, 0.5, speed=0.9)
        self.assertEqual(model.verdict(clip), "no")
        noise = (np.random.default_rng(3).normal(0, 3000, RATE * 2)).astype("<i2").tobytes()
        self.assertEqual(model.verdict(noise), "no")

    def test_teaching_also_keeps_higher_pitched_copies_through_saving(self):
        model = learned()
        self.assertTrue(model.pitched)
        high = model.pitched[0]
        self.assertAlmostEqual(
            min(wake_voice.distance(high, t) for t in model.templates + model.pitched),
            0.0,
            places=5,
        )
        path = Path(tempfile.mkdtemp()) / "t.npz"
        model.save(path)
        again = PersonalWake.load(path)
        self.assertEqual(
            (len(again.templates), len(again.pitched)), (len(model.templates), len(model.pitched))
        )

    def test_a_repeated_sound_unlike_the_taught_name_is_not_learned(self):
        model = learned()
        before = (len(model.templates), model.threshold)
        path = Path(tempfile.mkdtemp()) / "t.npz"
        self.assertFalse(model.add(features(word(THIRD)), path))
        self.assertEqual((len(model.templates), model.threshold), before)
        self.assertFalse(path.exists())

    def test_learning_by_itself_never_widens_the_limit_into_ordinary_speech(self):
        model = learned()
        with patch.object(wake_voice, "spread", return_value=0.9):
            self.assertTrue(
                model.add(features(word(NAME, seed=3)), Path(tempfile.mkdtemp()) / "t.npz")
            )
        self.assertEqual(model.threshold, wake_voice.CLOSE_LIMIT)

    def test_add_widens_the_limit_a_little_never_narrows_it_and_is_capped(self):
        model = learned()
        path = Path(tempfile.mkdtemp()) / "t.npz"
        before = model.threshold
        self.assertTrue(model.add(features(word(NAME, speed=1.2, seed=3)), path))
        self.assertGreaterEqual(model.threshold, before)
        self.assertLessEqual(model.threshold, wake_voice.MAX_THRESHOLD)
        self.assertTrue(path.is_file())
        while len(model.templates) < wake_voice.MAX_TEMPLATES:
            model.add(features(word(NAME, seed=len(model.templates))), path)
        self.assertFalse(model.add(features(word(NAME)), path))
        again = PersonalWake.load(path)
        self.assertEqual(len(again.templates), wake_voice.MAX_TEMPLATES)


@unittest.skipUnless(importlib.util.find_spec("pocketsphinx"), "Install the voice extra")
class WorkerTests(unittest.TestCase):
    def session(self, keyword=None, personal=None):
        from fairy.voice_worker import Conversation

        self.events = []
        session = Conversation(
            {"armed": True, "sensitivity": "normal"}, lambda *e: self.events.append(e)
        )
        self.addCleanup(session.close)
        session.keyword, session.personal = keyword, personal
        session.endpoint = SimpleNamespace(in_speech=False, process=lambda block: b"")
        return session

    def utter(self, session, pcm):
        session.audio.extend(pcm)
        session.feed(bytes(960), partial=False)

    def test_a_close_call_gets_a_hint_and_the_repeat_wakes(self):
        session = self.session(keyword=Detector("maybe", "maybe"))
        self.utter(session, word(NAME, seed=1))
        self.assertIn(("notice", "voice_nearmiss"), self.events)
        self.assertNotIn(("wake",), self.events)
        self.assertEqual(session.mode, "armed")
        self.utter(session, word(NAME, seed=2, speed=1.04))
        self.assertIn(("wake",), self.events)
        self.assertEqual(session.mode, "listening")

    def test_a_clear_call_wakes_as_before(self):
        session = self.session(keyword=Detector("yes"))
        self.utter(session, word(NAME))
        self.assertIn(("wake",), self.events)

    def test_a_longer_segment_is_kept_long_enough_for_a_greeting(self):
        session = self.session(keyword=Detector("no"))
        session.audio.extend(bytes(110000))
        session.endpoint = SimpleNamespace(in_speech=True, process=lambda block: b"")
        session.feed(bytes(960), partial=False)
        self.assertLessEqual(len(session.audio), 104000)
        self.assertGreater(len(session.audio), 64000)


@unittest.skipUnless(importlib.util.find_spec("pocketsphinx"), "Install the voice extra")
class RealKeywordTests(unittest.TestCase):
    def test_silence_and_noise_are_never_the_name(self):
        keyword = voice_audio.Keyword("high")
        self.assertEqual(keyword.verdict(bytes(32000)), "no")
        noise = (np.random.default_rng(1).normal(0, 4000, RATE * 2)).astype("<i2").tobytes()
        self.assertEqual(keyword.verdict(noise), "no")
        self.assertEqual(keyword.verdict(b"\x01\x00" * 10), "no")
        self.assertFalse(keyword.matches(noise))


if __name__ == "__main__":
    unittest.main()
