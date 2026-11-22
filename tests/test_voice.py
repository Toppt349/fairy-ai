import importlib.util
import os
import unittest
from array import array
from concurrent.futures import Future
from pathlib import Path
from unittest.mock import patch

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
        with patch("fairy.voice_audio.speak", side_effect=lambda _, event: event.wait(1)):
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
        with patch("fairy.voice_audio.speak", side_effect=lambda _, event: None):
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
        with patch("fairy.voice_audio.speak", side_effect=lambda _, event, *a: event.wait(5)):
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
            self.assertIsNone(session.local_asr)
            session.decode(b"audio", 3, False)
            decode.assert_called_once()
            close.assert_called_once()
            load.assert_called_once()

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
