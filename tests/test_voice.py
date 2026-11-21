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
