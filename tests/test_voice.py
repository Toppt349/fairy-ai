import importlib.util
import os
import unittest
from array import array
from concurrent.futures import Future
from pathlib import Path
from unittest.mock import Mock, patch

from fairy import local_asr
from fairy.local_asr import LocalASR, transcript_text, wav_payload
from fairy.voice_worker import Conversation


@unittest.skipUnless(importlib.util.find_spec("pocketsphinx"), "Install the voice extra")
class VoiceTests(unittest.TestCase):
    def session(self, armed=False):
        self.events = []
        session = Conversation(
            {"armed": armed, "sensitivity": "normal"}, lambda *event: self.events.append(event)
        )
        self.addCleanup(session.close)
        return session

    def test_live_buffers_follow_up_until_review_and_preserves_next_decode(self):
        session = self.session(True)
        session.live_session = True
        session.enter("transcribing")
        session.job = Future()
        session.feed(bytes(960))
        session.job.set_result((session.generation, "เปิดเครื่องคิดเลข"))
        session.tick()
        self.assertEqual(session.mode, "review")
        session.feed(bytes(960))
        with patch.object(session, "feed") as feed:
            session.command("arm")
            session.command("listen")
            self.assertEqual(feed.call_count, 2)
        session.enter("transcribing")
        epoch = session.generation
        session.command("speak_reply", "ok")
        session.command("listen")
        self.assertEqual((session.generation, session.mode), (epoch, "transcribing"))

    def test_live_follow_up_is_bounded_and_discarded_on_stop_or_pause(self):
        session = self.session(True)
        session.live_session = True
        for action in ("discard_follow", "pause"):
            session.enter("transcribing")
            for _ in range(200):
                session.feed(bytes(960))
            self.assertEqual(len(session.follow_audio), 80)
            session.command(action)
            self.assertFalse(session.follow_audio)

    def test_live_onset_keeps_soft_start_without_duplicating_detected_frames(self):
        session = self.session(True)
        session.live_session = True
        session.local_asr = None
        session.enter("listening")
        quiet, start, end = (bytes([v]) * 960 for v in (1, 2, 3))
        session.endpoint = Mock(in_speech=False)
        session.endpoint.process.side_effect = [None, None, start + end]
        for block in (quiet, start, end):
            session.feed(block)
        self.assertEqual(session.audio, quiet + start + end)

    def test_overflow_never_submits_a_truncated_order(self):
        session = self.session(True)
        session.live_session = True
        session.enter("review")
        for _ in range(81):
            session.feed(bytes(960))
        with patch.object(session, "feed") as feed:
            session.command("listen")
            feed.assert_not_called()
        self.assertIn(("notice", "voice_overflow"), self.events)
        self.assertEqual(session.mode, "listening")

    def test_input_mute_drops_microphone_blocks_and_invalidates_pending_transcript(self):
        session = self.session(True)
        session.live_session = True
        session.enter("transcribing")
        epoch = session.generation
        session.command("input_muted", True)
        self.assertGreater(session.generation, epoch)
        session.endpoint = Mock()
        session.feed(bytes(960))
        session.endpoint.process.assert_not_called()
        session.command("input_muted", False)
        self.assertFalse(session.input_muted)
        self.assertEqual(session.mode, "listening")

    def test_late_transcript_and_interrupted_playback_are_discarded(self):
        session = self.session()
        pending = Future()
        pending.set_running_or_notify_cancel()
        session.job = pending
        epoch = session.generation
        session.command("pause")
        pending.set_result((epoch, "stale words"))
        session.tick()
        self.assertNotIn(("final", "stale words"), self.events)
        with patch("fairy.voice_audio.speak", side_effect=lambda _, event, **told: event.wait(1)):
            session.command("speak", "มีอะไรให้ช่วยคะ")
            token = session.interrupt
            session.command("listen")
            self.assertTrue(token.is_set())
            session.tick()
            self.assertEqual(session.mode, "listening")

    @staticmethod
    def wind(seconds=1.5, seed=0):
        import numpy as np

        count = int(16000 * seconds)
        spectrum = np.fft.rfft(np.random.default_rng(seed).normal(0, 1, count))
        spectrum /= 1 + (np.fft.rfftfreq(count, 1 / 16000) / 120) ** 3
        signal = np.fft.irfft(spectrum, count)
        return (signal / np.abs(signal).max() * 9000).astype("<i2").tobytes()

    def settle(self, session, mode="speaking"):
        from time import sleep

        for _ in range(200):
            session.tick()
            if session.mode != mode:
                return
            sleep(0.01)

    def test_a_greeting_waits_for_the_request_but_a_reply_goes_back_to_waiting(self):
        session = self.session(True)
        with patch("fairy.voice_audio.speak", side_effect=lambda _, event, **told: None):
            session.command("speak", "มีอะไรให้ช่วยคะ")
            self.settle(session)
            self.assertEqual(session.mode, "listening")
            session.command("speak_reply", "นี่คือคำตอบ")
            self.settle(session)
            self.assertEqual(session.mode, "armed")

    class Talking:
        """A stand-in for the microphone's speech detector while Fairy's own voice fills the room."""

        in_speech = True

        @staticmethod
        def process(block):
            return block

    class Name:
        def __init__(self, answers):
            self.answers = list(answers)
            self.heard = []

        def verdict(self, pcm):
            self.heard.append(len(pcm))
            return self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]

    def talking_session(self, answers):
        session = self.session(True)
        session.keyword = self.Name(answers)
        session.personal = None
        with patch("fairy.voice_audio.speak", side_effect=lambda _, event, **told: event.wait(5)):
            session.command("speak_reply", "คำตอบยาว ๆ")
        token = session.interrupt
        session.endpoint = self.Talking()
        return session, token

    def hear(self, session, seconds):
        for _ in range(int(seconds * 16000 * 2 / 960)):
            session.feed(bytes(960))

    def test_calling_the_name_over_fairys_own_voice_stops_it_and_listens(self):
        session, token = self.talking_session(["no", "no", "no", "yes"])
        self.hear(session, 1.5)
        self.assertEqual(session.mode, "speaking")  # Nothing yet
        self.assertFalse(token.is_set())
        self.hear(session, 1.0)
        self.assertEqual(session.mode, "listening")
        self.assertTrue(token.is_set())  # The reading is cut off
        self.assertIn(("wake",), self.events)
        self.assertIn(("state", "listening"), self.events)

    def test_a_close_call_over_fairys_voice_is_ignored_and_never_hints(self):
        session, token = self.talking_session(["maybe"])
        self.hear(session, 3.0)
        self.assertEqual(session.mode, "speaking")
        self.assertFalse(token.is_set())
        self.assertNotIn("notice", [event[0] for event in self.events])
        self.assertNotIn("wake", [event[0] for event in self.events])

    def test_while_talking_the_newest_three_seconds_are_kept_not_the_oldest(self):
        session, _ = self.talking_session(["no"])
        for number in range(120):
            session.feed(bytes([number % 250 + 1]) * 960)
        self.assertLessEqual(len(session.audio), 104000)
        self.assertEqual(session.audio[-1], 120 % 250)  # The last block heard is still there

    def test_a_reply_that_asks_to_go_on_listening_does_so_and_then_gives_up_quietly(self):
        from time import monotonic

        session = self.session(True)
        with patch("fairy.voice_audio.speak", side_effect=lambda *_, **told: None):
            session.command("speak_reply", {"text": "นี่คือคำตอบ", "then": "listen"})
            self.settle(session)
        self.assertEqual(session.mode, "listening")  # No need to say the name again
        self.assertLessEqual(session.deadline - monotonic(), 12.5)
        session.deadline = monotonic() - 1
        session.tick()
        self.assertEqual(
            session.mode, "armed"
        )  # Silence: back to waiting for the name, with no notice
        self.assertNotIn("notice", [event[0] for event in self.events])

    def test_with_continuing_on_a_minute_of_quiet_is_allowed_and_no_more(self):
        from time import monotonic

        for asked, expected in ((60, 60), (500, 60), (12, 12), (1, 5)):
            session = Conversation(
                {"armed": True, "sensitivity": "normal", "window": asked}, lambda *event: None
            )
            self.addCleanup(session.close)
            session.command("listen")
            self.assertAlmostEqual(session.deadline - monotonic(), expected, delta=1)

    def test_something_said_starts_the_minute_again_but_noise_only_resumes_the_old_one(self):
        from time import monotonic

        session = Conversation(
            {"armed": True, "sensitivity": "normal", "window": 60}, lambda *event: None
        )
        self.addCleanup(session.close)
        session.command("listen")
        session.deadline = session.session_deadline = (
            monotonic() + 20
        )  # 40 s of the minute are used up
        session.command("listen", {"resume": True})  # An unclear sound was heard
        self.assertAlmostEqual(session.deadline - monotonic(), 20, delta=1)
        session.command("listen", {})  # Something was really said
        self.assertAlmostEqual(session.deadline - monotonic(), 60, delta=1)
        session.deadline = session.session_deadline = monotonic() - 1  # The minute passed in quiet
        session.command("listen", {"resume": True})
        self.assertAlmostEqual(session.deadline - monotonic(), 60, delta=1)

    def test_after_the_name_fairy_waits_only_a_short_while_for_the_request(self):
        from time import monotonic

        session = self.session(True)
        session.command("listen")
        self.assertLessEqual(session.deadline - monotonic(), 12.5)
        session.deadline = monotonic() - 1
        session.tick()
        self.assertEqual(session.mode, "armed")

    def test_wind_is_ignored_while_waiting_and_never_typed(self):
        from fairy.voice_audio import mostly_rumble

        wind = self.wind()
        self.assertTrue(mostly_rumble(wind))
        session = self.session(True)
        session.command("listen")
        session.audio.extend(wind)
        session.finish()
        self.assertEqual(session.mode, "listening")
        self.assertFalse(session.audio)
        self.assertFalse([event for event in self.events if event[0] == "final"])
        # Push-to-talk has no waiting window: noise just ends the phrase with nothing typed.
        pushed = self.session(False)
        pushed.audio.extend(wind)
        pushed.finish()
        self.assertIn(("final", ""), self.events)

    @classmethod
    def close_voice(cls, seconds=1.6, loudness=1500, blowing=1):
        """A deep voice with the mouth on the microphone: it booms, and breath blows over it."""
        import numpy as np

        time = np.arange(int(16000 * seconds)) / 16000
        voice = sum(np.sin(2 * np.pi * 120 * n * time) / n for n in range(1, 25))
        voice *= np.abs(np.sin(2 * np.pi * 2 * time)) * loudness  # Syllables
        return (voice + np.frombuffer(cls.wind(seconds), "<i2") * blowing).clip(-32000, 32000).astype("<i2").tobytes()

    def test_a_voice_close_to_the_microphone_is_not_thrown_away_as_wind(self):
        import numpy as np

        from fairy.voice_audio import mostly_rumble

        close = self.close_voice()
        power = np.abs(np.fft.rfft(np.frombuffer(close, "<i2").astype(float))) ** 2
        low = power[np.fft.rfftfreq(len(close) // 2, 1 / 16000) < 180].sum() / power.sum()
        self.assertGreater(low, 0.6)  # By the low part alone this is wind
        self.assertFalse(mostly_rumble(close))
        for seed in range(8):
            self.assertTrue(mostly_rumble(self.wind(seed=seed)), seed)
        hum = (6000 * np.sin(2 * np.pi * 50 * np.arange(24000) / 16000)).astype("<i2").tobytes()
        self.assertTrue(mostly_rumble(hum))
        for armed in (True, False):
            session = self.session(armed)
            session.command("listen")
            with patch.object(session, "decode", side_effect=lambda pcm, gen, partial: (gen, "เปิดเพลง")):
                session.audio.extend(close)
                session.finish()
                self.settle(session, "transcribing")
            self.assertIn(("final", "เปิดเพลง"), self.events)

    def test_a_breath_before_the_words_is_passed_over_and_the_microphone_stays_open(self):
        """Press to talk ended on it; in a live session the speech model made up a page of words from it."""
        from fairy.voice_audio import only_noise

        breath = self.sound(0.42, 400)
        self.assertTrue(only_noise(breath))
        self.assertTrue(only_noise(self.wind()))
        self.assertFalse(only_noise(self.sound(1.2, 2500)))  # Long enough to be whispered words
        word = self.close_voice(0.5)
        self.assertFalse(only_noise(word))
        self.assertFalse(only_noise(self.close_voice(0.5, 500, 0)))  # A short word said far from the microphone
        for live in (False, True):
            events = []
            session = Conversation(
                {"armed": False, "sensitivity": "normal", "live_session": live}, lambda *event, heard=events: heard.append(event)
            )
            self.addCleanup(session.close)
            session.local_asr = None
            with patch.object(session, "decode", side_effect=lambda pcm, gen, partial: (gen, str(len(pcm)))) as decode:
                for piece in (breath, self.wind(0.6), word):
                    session.endpoint = Mock(in_speech=False, process=Mock(side_effect=[piece] + [b""] * 20))
                    for _ in range(16):
                        session.feed(bytes(960))
                    if piece is not word:
                        self.assertEqual(session.mode, "listening", live)
                        self.assertEqual(events[-1][0], "passed")
                        decode.assert_not_called()
                self.settle(session, "transcribing")
                decode.assert_called_once()
            self.assertEqual([e[0] for e in events].count("final"), 1)
            session.command("listen")
            session.audio.extend(breath)
            session.command("release")  # The button is let go: that is the end, whatever was heard
            self.assertEqual(events[-1], ("final", ""))

    @staticmethod
    def sound(seconds, loudness, seed=1, rate=16000):
        """Noise with a speech-like wobble, at about this 16-bit RMS."""
        import numpy as np

        count = int(rate * seconds)
        generator = np.random.default_rng(seed)
        wobble = 0.6 + 0.4 * np.sin(np.arange(count) / rate * 2 * np.pi * 4)
        signal = generator.normal(0, 1, count) * wobble
        signal = signal / (signal.std() + 1e-9) * loudness
        return signal.clip(-32000, 32000).astype("<i2").tobytes()

    def test_only_real_speech_sounds_pass_the_noise_gate(self):
        from fairy.voice_audio import plausible_speech

        self.assertTrue(plausible_speech(self.sound(1.0, 2500)))
        self.assertFalse(plausible_speech(self.sound(0.12, 4000)))  # A click or a cough
        self.assertFalse(plausible_speech(self.sound(1.5, 150)))  # Far away or very quiet
        self.assertFalse(
            plausible_speech(self.sound(1.0, 3000), ambient=2000)
        )  # Hardly above a noisy room
        self.assertTrue(plausible_speech(self.sound(1.0, 3000), ambient=300))
        self.assertFalse(plausible_speech(bytes(32000)))  # Silence

    def test_while_waiting_for_a_request_noise_is_passed_over_without_a_word_or_a_transcript(self):
        session = self.session(True)
        session.command("listen")
        for noise in (self.sound(0.12, 4000), self.sound(1.5, 150), self.wind()):
            session.audio.extend(noise)
            session.finish()
            self.assertEqual(session.mode, "listening")
            self.assertFalse(session.audio)
        self.assertFalse([e for e in self.events if e[0] in ("final", "partial", "notice")])

    def test_a_quiet_sentence_is_reported_instead_of_vanishing(self):
        session = self.session(True)
        session.command("listen")
        session.audio.extend(self.sound(1.5, 330))
        session.finish()
        self.assertEqual(session.mode, "listening")
        self.assertIn(("notice", "voice_quiet"), self.events)

    @staticmethod
    def whisper(seen, language="<|en|>", confidence=0.1):
        """A stand-in for the Whisper model that records the width and language it was asked to use."""
        import numpy as np

        model = Mock()
        model.feature_extractor.side_effect = lambda audio: np.zeros((80, len(audio) // 160))
        model.encode.side_effect = lambda features: seen.update(width=features.shape[-1])
        other = "<|th|>" if language == "<|en|>" else "<|en|>"
        model.model.detect_language.return_value = [[(language, confidence), (other, 0.05)]]
        model.hf_tokenizer.token_to_id.side_effect = lambda token: seen.setdefault(
            "tokens", []
        ).append(token)
        model.hf_tokenizer.decode.return_value = "เปิดเพลง"
        model.model.generate.return_value = [
            Mock(scores=[-0.3], no_speech_prob=0.0, sequences_ids=[[1]])
        ]
        return model

    def test_a_short_phrase_is_not_padded_to_thirty_seconds(self):
        from fairy.voice_audio import transcript

        for seconds, partial, width in ((2, False, 1000), (15, False, 1600), (2, True, 600)):
            seen = {}
            with patch("faster_whisper.vad.get_speech_timestamps", return_value=[1]):
                transcript(self.whisper(seen), bytes(32000 * seconds), partial)
            self.assertEqual(seen["width"], width, (seconds, partial))

    def test_an_unsure_language_is_read_as_thai_instead_of_dropped(self):
        from fairy.voice_audio import transcript

        for language, confidence, expected in (
            ("<|en|>", 0.1, "<|th|>"),
            ("<|th|>", 0.2, "<|th|>"),
            ("<|en|>", 0.9, "<|en|>"),
        ):
            seen = {}
            with patch("faster_whisper.vad.get_speech_timestamps", return_value=[1]):
                text = transcript(self.whisper(seen, language, confidence), bytes(64000))
            self.assertEqual(text, "เปิดเพลง")
            self.assertIn(expected, seen["tokens"], (language, confidence))

    def test_previews_are_skipped_when_only_the_slow_model_is_there(self):
        for engine, wanted in ((None, False), (LocalASR(None, None, None), True)):
            session = self.session()
            session.local_asr = engine
            session.endpoint = Mock(in_speech=True, process=Mock(return_value=bytes(96000)))
            with (
                patch.object(session, "decode", return_value=(0, "")),
                patch.object(LocalASR, "start"),
                patch.object(LocalASR, "close"),
            ):
                session.feed(bytes(960))
                self.assertEqual(session.partial_job is not None, wanted)
                session.executor.shutdown()

    def test_a_real_request_still_gets_through_the_gate(self):
        session = self.session(True)
        session.command("listen")
        with patch.object(
            session, "decode", side_effect=lambda pcm, gen, partial: (gen, "เปิดเพลง")
        ):
            session.audio.extend(self.sound(1.2, 2500))
            session.finish()
            for _ in range(200):
                session.tick()
                if ("final", "เปิดเพลง") in self.events:
                    break
                __import__("time").sleep(0.01)
        self.assertIn(("final", "เปิดเพลง"), self.events)

    def test_the_room_level_is_learned_between_sounds_and_the_tail_of_fairys_voice_is_not_heard(
        self,
    ):
        session = self.session(True)
        quiet = self.sound(0.06, 400)
        for _ in range(30):
            session.endpoint = type(
                "E", (), {"process": staticmethod(lambda block: b""), "in_speech": False}
            )()
            session.feed(quiet[:960])
        self.assertGreater(session.ambient, 100)
        with patch("fairy.voice_audio.speak", side_effect=lambda *_, **told: None):
            session.command("speak_reply", "ตอบ")
            self.settle(session)
        from time import monotonic

        self.assertGreater(session.mute_until - monotonic(), 0.5)

    def test_the_first_sounds_of_a_word_are_not_learned_as_the_room(self):
        """The detector needs 0.3 s to be sure. Until then the voice itself raised the bar for the words after it."""
        session = self.session(True)
        session.command("listen")
        quiet, voice = self.sound(0.03, 60), self.sound(0.03, 3000)
        session.endpoint = Mock(in_speech=False, process=Mock(return_value=b""))
        for _ in range(40):
            session.feed(quiet, partial=False)
        room = session.ambient
        self.assertTrue(40 < room < 90, room)
        for _ in range(4):
            for _ in range(9):  # Heard, but not yet known to be speech
                session.feed(voice, partial=False)
            session.endpoint.in_speech = True
            session.endpoint.process.return_value = voice
            session.feed(voice, partial=False)
            session.endpoint.in_speech = False
            session.endpoint.process.return_value = b""
        self.assertEqual(session.ambient, room)
        for _ in range(60):  # Noise that never becomes speech is the room
            session.feed(self.sound(0.03, 400), partial=False)
        self.assertGreater(session.ambient, 200)

    def test_fillers_and_one_word_said_over_and_over_are_not_typed(self):
        from fairy.voice_audio import junk_transcript

        for junk in ("อืม", "ครับ", "ค่ะ ค่ะ ค่ะ", "เอ่อ", "um", "yeah", "นะ นะ นะ นะ"):
            self.assertTrue(junk_transcript(junk), junk)
        for real in ("ครับผม เปิดเพลง", "ค่ะ ขอบคุณ", "เปิดไฟ", "ok go"):
            self.assertFalse(junk_transcript(real), real)

    def test_noise_hallucinations_are_not_typed(self):
        from fairy.voice_audio import junk_transcript

        for junk in ("Thank you.", "Thanks for watching!", "ขอบคุณที่รับชม", ".", "a", "…"):
            self.assertTrue(junk_transcript(junk), junk)
        for real in ("เปิดเพลง", "ขอบคุณ", "ช่วยอธิบาย Python", "ok go"):
            self.assertFalse(junk_transcript(real), real)
        session = self.session(True)
        session.mode = "transcribing"
        session.job = Future()
        session.job.set_result((session.generation, "Thanks for watching!"))
        session.tick()
        self.assertEqual(self.events[-1], ("final", ""))

    @unittest.skipUnless(os.environ.get("FAIRY_VOICE_FIXTURES"), "Supply controlled PCM fixtures")
    def test_real_speech_is_never_taken_for_wind(self):
        from fairy.voice_audio import mostly_rumble

        base = Path(os.environ["FAIRY_VOICE_FIXTURES"])
        for name in ("wake_th", "wake_en", "th", "en", "mixed", "other"):
            self.assertFalse(mostly_rumble((base / f"fairy_fixture_{name}.pcm").read_bytes()), name)

    def test_the_room_level_is_reported_only_while_listening_and_not_too_often(self):
        from array import array
        from time import sleep

        loud = array("h", [3000, -3000] * 240).tobytes()
        session = self.session(True)
        session.feed(loud, partial=False)
        self.assertFalse([e for e in self.events if e[0] == "level"])  # Armed: nothing to show
        session.command("listen")
        session.feed(loud, partial=False)
        session.feed(loud, partial=False)  # Within 100 ms of the last report
        levels = [e for e in self.events if e[0] == "level"]
        self.assertEqual(len(levels), 1)
        self.assertAlmostEqual(levels[0][1], 0.6, places=1)
        sleep(0.12)
        session.feed(bytes(960), partial=False)
        self.assertEqual(len([e for e in self.events if e[0] == "level"]), 2)

    def test_pending_preview_precedes_final_and_review_is_editable(self):
        session = self.session()
        session.mode = "transcribing"
        session.partial_job = Future()
        session.partial_job.set_result((session.generation, "ช่วยอธิบาย"))
        session.job = Future()
        session.job.set_result((session.generation, "ช่วยอธิบาย Python"))
        session.tick()
        self.assertEqual(
            self.events[-3:],
            [("partial", "ช่วยอธิบาย"), ("state", "review"), ("final", "ช่วยอธิบาย Python")],
        )
        session.command("listen")
        self.assertEqual(session.mode, "listening")

    def test_silence_and_follow_up_timeout_do_not_load_whisper(self):
        session = self.session(True)
        for _ in range(100):
            session.feed(bytes(960))
        session.command("listen")
        session.deadline = 0
        session.tick()
        self.assertEqual(session.mode, "armed")
        self.assertIsNone(session.model)
        self.assertNotIn(("wake",), self.events)

    def test_the_speech_engine_starts_loading_when_the_request_begins_not_on_silence(self):
        session = self.session()
        session.local_asr = LocalASR(None, None, None)
        session.endpoint = Mock(in_speech=True, process=Mock(side_effect=[None, bytes(960), None]))
        with patch.object(LocalASR, "start") as start, patch.object(LocalASR, "close"):
            session.feed(bytes(960), partial=False)
            start.assert_not_called()
            session.feed(bytes(960), partial=False)
            session.feed(bytes(960), partial=False)
            session.executor.shutdown()
            start.assert_called_once()
            self.assertTrue(session.used_stt)  # So standby still releases the engine

    def test_local_asr_falls_back_to_whisper_after_engine_failure(self):
        session = self.session()
        with (
            patch.object(LocalASR, "transcribe", side_effect=OSError) as decode,
            patch.object(LocalASR, "close") as close,
            patch("fairy.voice_audio.speech_model", return_value=object()) as load,
            patch("fairy.voice_audio.transcript", return_value="ช่วยอธิบาย Python"),
        ):
            session.local_asr = LocalASR(None, None, None)
            self.assertEqual(session.decode(b"audio", 2, False), (2, "ช่วยอธิบาย Python"))
            self.assertIsNotNone(session.local_asr)  # One failure: it is started again
            session.decode(b"audio", 3, False)
            self.assertIsNotNone(session.local_asr)  # Kept: it is tried again after a pause
            session.decode(b"audio", 4, False)
            self.assertEqual((decode.call_count, close.call_count), (2, 2))
            load.assert_called_once()

    def test_one_phrase_that_is_too_long_keeps_the_good_engine(self):
        session = self.session()
        engine = session.local_asr = Mock()
        engine.transcribe.side_effect = [ValueError("transcription truncated"), "สวัสดี"]
        self.assertEqual(session.decode(b"audio", 1, True), (1, ""))
        self.assertEqual(session.decode(b"audio", 1, False), (1, "สวัสดี"))
        engine.close.assert_not_called()

    def test_a_failed_phrase_does_not_end_the_voice_process(self):
        session = self.session()
        session.job = Mock(done=lambda: True, result=Mock(side_effect=RuntimeError))
        session.tick()
        self.assertIn(("final", ""), self.events)

    @unittest.skipUnless(os.environ.get("FAIRY_VOICE_FIXTURES"), "Supply controlled PCM fixtures")
    def test_real_keyword_and_background(self):
        base = Path(os.environ["FAIRY_VOICE_FIXTURES"])
        for name, expected, gain in (
            ("wake_th", True, 1),
            ("wake_th", True, 0.32),
            ("wake_en", True, 1),
            ("noise", False, 1),
            ("other", False, 1),
        ):
            with self.subTest(name=name, gain=gain):
                session = self.session(True)
                pcm = (base / f"fairy_fixture_{name}.pcm").read_bytes()
                if gain != 1:
                    pcm = array("h", (int(sample * gain) for sample in array("h", pcm))).tobytes()
                for i in range(0, len(pcm) - 959, 960):
                    session.feed(pcm[i : i + 960], partial=False)
                self.assertEqual(("wake",) in self.events, expected)
                self.assertIsNone(session.model)


class LocalASRTests(unittest.TestCase):
    def test_the_install_beside_the_project_is_found_and_the_setting_wins(self):
        beside = Path(local_asr.__file__).resolve().parents[2] / "FAIRY"
        with patch.dict(os.environ), patch.object(LocalASR, "installed") as installed:
            os.environ.pop("FAIRY_ASR_ROOT", None)
            installed.side_effect = lambda root: Path(root) == beside
            self.assertEqual(Path(local_asr.asr_root()), beside)
            installed.side_effect = lambda root: True
            self.assertEqual(Path(local_asr.asr_root()), Path("D:/FAIRY"))
            own = Path(os.environ["LOCALAPPDATA"]) / "Fairy AI" / "asr"
            installed.side_effect = lambda root: Path(root) == own
            self.assertEqual(Path(local_asr.asr_root()), own)  # Fairy's own copy
            installed.side_effect = lambda root: False
            self.assertEqual(Path(local_asr.asr_root()), Path("D:/FAIRY"))
            for chosen in ("off", "", "E:/speech"):
                os.environ["FAIRY_ASR_ROOT"] = chosen
                self.assertEqual(local_asr.asr_root(), chosen)

    def test_wav_and_transcript_format(self):
        import base64
        import io
        import wave

        pcm = b"\x40\x00" * 160
        with wave.open(io.BytesIO(base64.b64decode(wav_payload(pcm)))) as audio:
            self.assertEqual((audio.getframerate(), audio.getnchannels()), (16000, 1))
            self.assertEqual(audio.readframes(160), pcm)
        self.assertEqual(
            transcript_text("language Thai<asr_text>ช่วยอธิบาย Python<|im_end|>"),
            "ช่วยอธิบาย Python",
        )
        self.assertEqual(transcript_text("language None<asr_text>"), "")
        words = local_asr.VOCABULARY
        self.assertEqual(
            transcript_text(f"language Thai<asr_text>{words}"), ""
        )  # an echo, not speech
        self.assertEqual(transcript_text("language Thai<asr_text>วิธีคราฟต์คบเพลิง"), "วิธีคราฟต์คบเพลิง")
        with self.assertRaises(ValueError):
            transcript_text("unexpected reply")

    @unittest.skipUnless(os.environ.get("FAIRY_TEST_ASR_ROOT"), "Supply the local ASR installation")
    def test_local_engine_recognizes_mixed_speech_and_releases_process(self):
        root = os.environ["FAIRY_TEST_ASR_ROOT"]
        model = LocalASR.installed(root)
        self.assertIsNotNone(model)
        self.addCleanup(model.close)
        fixtures = Path(os.environ["FAIRY_VOICE_FIXTURES"])
        speech = (fixtures / "fairy_fixture_mixed.pcm").read_bytes()
        answer = model.transcribe(speech)
        self.assertIn("Python", answer)
        self.assertIn("ช่วยอธิบาย", answer)
        noise = (fixtures / "fairy_fixture_noise.pcm").read_bytes()
        self.assertEqual(model.transcribe(noise), "")
        child = model.process
        model.close()
        self.assertIsNotNone(child.poll())


@unittest.skipUnless(importlib.util.find_spec("pocketsphinx"), "Install the voice extra")
class EngineRecoveryTests(unittest.TestCase):
    def test_two_failures_send_phrases_to_whisper_for_a_while_then_the_main_engine_returns(self):
        import httpx

        session = Conversation({"armed": False, "sensitivity": "normal"}, lambda *event: None)
        self.addCleanup(session.close)
        engine = Mock()
        engine.transcribe.side_effect = [httpx.ConnectError("down")] * 2 + ["กลับมาแล้ว"]
        session.local_asr = engine
        with (
            patch("fairy.voice_audio.speech_model", return_value=object()),
            patch("fairy.voice_audio.transcript", return_value="สำรอง"),
            patch("fairy.voice_worker.monotonic", return_value=1000.0),
        ):
            for _ in range(2):
                self.assertEqual(session.decode(b"x", 1, False)[1], "สำรอง")
            self.assertIsNotNone(session.local_asr)  # Never dropped for good
            self.assertEqual(session.decode(b"x", 1, False)[1], "สำรอง")
            self.assertEqual(engine.transcribe.call_count, 2)  # Not asked during the pause
        with patch("fairy.voice_worker.monotonic", return_value=1061.0):
            self.assertEqual(session.decode(b"x", 1, False)[1], "กลับมาแล้ว")
