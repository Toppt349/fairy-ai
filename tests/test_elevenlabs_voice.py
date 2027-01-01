"""Offline regression tests for optional ElevenLabs TTS backend, worker dispatch, and UI."""

import ast
import importlib.util
import unittest
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
from PySide6.QtWidgets import QLineEdit, QPushButton

from fairy import online_voice, voice_worker
from fairy.core import Failure, FairyError
from fairy.voice_ui import VoiceOptions
from fairy.widgets import Select, Toggle
from tests import test_phone_app as app

REPO_ROOT = Path(__file__).resolve().parents[1]


class FakeCredentialStore:
    """In-memory stand-in for Windows Credential Manager so tests never mutate host credentials."""

    def __init__(self):
        self.items: dict[tuple[str, str], str] = {}

    @staticmethod
    def _key(slot) -> tuple[str, str]:
        return (slot.provider, slot.endpoint)

    def write(self, slot, secret: str) -> None:
        self.items[self._key(slot)] = secret

    def read(self, slot) -> str:
        return self.items.get(self._key(slot), "")

    def delete(self, slot) -> None:
        self.items.pop(self._key(slot), None)


class FakeOutputStream:
    """In-memory stand-in for sounddevice.OutputStream."""

    def __init__(self, *, samplerate: int, channels: int, dtype: str, on_write=None):
        self.samplerate = samplerate
        self.channels = channels
        self.dtype = dtype
        self.on_write = on_write
        self.started = False
        self.stopped = False
        self.aborted = False
        self.closed = False
        self.written: list[np.ndarray] = []

    def start(self):
        self.started = True

    def write(self, piece):
        self.written.append(np.array(piece, copy=True))
        if self.on_write is not None:
            self.on_write(len(self.written), piece)

    def stop(self):
        self.stopped = True

    def abort(self):
        self.aborted = True

    def close(self):
        self.closed = True


class ElevenLabsBackendTests(unittest.TestCase):
    def test_backend_modules_are_qt_free(self):
        for rel in (
            "fairy/online_voice.py",
            "fairy/voice_worker.py",
            "fairy/voice_audio.py",
            "fairy/wake_voice.py",
        ):
            tree = ast.parse((REPO_ROOT / rel).read_text(encoding="utf-8"), filename=rel)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertFalse(
                            alias.name.startswith("PySide") or alias.name.startswith("PyQt"),
                            f"{rel} imports Qt module {alias.name}",
                        )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertFalse(
                        node.module.startswith("PySide") or node.module.startswith("PyQt"),
                        f"{rel} imports from Qt module {node.module}",
                    )

    def test_voice_id_and_model_id_validation_and_speed_clamping(self):
        self.assertEqual(
            online_voice.validate_elevenlabs_voice_id("  21m00Tcm4TlvDq8ikWAM  "),
            "21m00Tcm4TlvDq8ikWAM",
        )
        for bad_voice in (
            "",
            "short9",
            "a" * 65,
            "21m00Tcm4TlvDq8ikWAM?output_format=mp3",
            "21m00Tcm4Tlv/../../etc",
            "21m00Tcm4Tlv_bad",
            "21m00Tcm4Tlv-bad",
            "21m00Tcm4Tlv bad",
            None,
        ):
            with self.subTest(bad_voice=bad_voice), self.assertRaises(ValueError):
                online_voice.validate_elevenlabs_voice_id(bad_voice)

        for good_model in (
            "eleven_flash_v2_5",
            "eleven_multilingual_v2",
            "custom-model.v3_beta",
            "  eleven_turbo_v2.5  ",
        ):
            self.assertEqual(
                online_voice.validate_elevenlabs_model_id(good_model),
                good_model.strip(),
            )
        for bad_model in ("", "ab", "m" * 65, "bad/model", "bad model", "bad?x=1", None):
            with self.subTest(bad_model=bad_model), self.assertRaises(ValueError):
                online_voice.validate_elevenlabs_model_id(bad_model)

        self.assertEqual(online_voice.clamp_elevenlabs_speed(0.2), online_voice.ELEVENLABS_SPEED_MIN)
        self.assertEqual(online_voice.clamp_elevenlabs_speed(2.5), online_voice.ELEVENLABS_SPEED_MAX)
        self.assertAlmostEqual(online_voice.clamp_elevenlabs_speed(1.05), 1.05)
        self.assertEqual(online_voice.clamp_elevenlabs_speed("invalid"), 1.0)

    def test_credential_manager_helpers_roundtrip(self):
        store = FakeCredentialStore()
        self.assertFalse(online_voice.has_elevenlabs_key(store))
        self.assertEqual(online_voice.read_elevenlabs_key(store), "")
        with self.assertRaises(ValueError):
            online_voice.save_elevenlabs_key("   ", store)

        online_voice.save_elevenlabs_key("  sk_test_secret_12345  ", store)
        self.assertTrue(online_voice.has_elevenlabs_key(store))
        self.assertEqual(online_voice.read_elevenlabs_key(store), "sk_test_secret_12345")
        slot = online_voice.elevenlabs_key_slot()
        self.assertEqual(slot.provider, "elevenlabs")
        self.assertEqual(slot.endpoint, "https://api.elevenlabs.io")

        online_voice.delete_elevenlabs_key(store)
        self.assertFalse(online_voice.has_elevenlabs_key(store))
        self.assertEqual(online_voice.read_elevenlabs_key(store), "")

        broken = Mock()
        broken.read.side_effect = FairyError(Failure.STORAGE)
        self.assertFalse(online_voice.has_elevenlabs_key(broken))

    def test_elevenlabs_audio_streams_pcm_24khz_with_safe_httpx_client(self):
        pcm_int16 = np.array([0, 16384, -16384, 32767], dtype="<i2").tobytes()
        # Append 1 trailing odd byte to verify odd-length PCM truncation safety
        chunks = [pcm_int16[:4], pcm_int16[4:] + b"\x7f"]
        captured = {}

        class FakeStreamResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def raise_for_status(self):
                return None

            def iter_bytes(self, chunk_size=4800):
                captured["chunk_size"] = chunk_size
                yield from chunks

        class FakeHttpxClient:
            def __init__(self, **kwargs):
                captured["client_kwargs"] = kwargs
                self.closed = False

            def stream(self, method, url, **kwargs):
                captured["method"] = method
                captured["url"] = url
                captured["request_kwargs"] = kwargs
                return FakeStreamResponse()

            def close(self):
                self.closed = True
                captured["closed"] = True

        fake_tls = object()
        with (
            patch("httpx.Client", FakeHttpxClient),
            patch("fairy.tls.trusted", return_value=fake_tls),
        ):
            samples, rate = online_voice.elevenlabs_audio(
                "สวัสดีค่ะ",
                "21m00Tcm4TlvDq8ikWAM",
                "sk_live_secret_xyz",
                model_id="eleven_multilingual_v2",
                speed=1.4,
            )

        self.assertEqual(rate, 24000)
        self.assertEqual(samples.dtype, np.float32)
        self.assertEqual(len(samples), 4)
        self.assertAlmostEqual(float(samples[1]), 0.5, places=4)
        self.assertAlmostEqual(float(samples[2]), -0.5, places=4)
        self.assertTrue(captured["closed"])
        self.assertEqual(captured["client_kwargs"]["trust_env"], False)
        self.assertEqual(captured["client_kwargs"]["follow_redirects"], False)
        self.assertIs(captured["client_kwargs"]["verify"], fake_tls)
        self.assertEqual(captured["method"], "POST")
        self.assertEqual(
            captured["url"],
            "https://api.elevenlabs.io/v1/text-to-speech/21m00Tcm4TlvDq8ikWAM?output_format=pcm_24000",
        )
        self.assertEqual(captured["request_kwargs"]["headers"]["xi-api-key"], "sk_live_secret_xyz")
        self.assertEqual(
            captured["request_kwargs"]["json"],
            {
                "text": "สวัสดีค่ะ",
                "model_id": "eleven_multilingual_v2",
                "voice_settings": {"speed": 1.2},
            },
        )

    def test_elevenlabs_audio_scrubs_api_key_from_errors(self):
        secret = "sk_super_secret_token_999"

        def post_http_error(url, **kwargs):
            err = RuntimeError(f"401 Unauthorized for {secret}")
            err.response = SimpleNamespace(status_code=401)
            raise err

        with self.assertRaises(RuntimeError) as ctx_http:
            online_voice.elevenlabs_audio("hi", "21m00Tcm4TlvDq8ikWAM", secret, post=post_http_error)
        self.assertIn("HTTP 401", str(ctx_http.exception))
        self.assertNotIn(secret, str(ctx_http.exception))
        self.assertIsNone(ctx_http.exception.__cause__)

        def post_network_error(url, **kwargs):
            raise OSError(f"connection failed with xi-api-key={secret}")

        with self.assertRaises(RuntimeError) as ctx_net:
            online_voice.elevenlabs_audio("hi", "21m00Tcm4TlvDq8ikWAM", secret, post=post_network_error)
        self.assertIn("OSError", str(ctx_net.exception))
        self.assertNotIn(secret, str(ctx_net.exception))
        self.assertIsNone(ctx_net.exception.__cause__)

    def test_elevenlabs_audio_respects_stop_event_before_and_during_stream(self):
        stop = Event()
        stop.set()
        called = False

        def should_not_post(*args, **kwargs):
            nonlocal called
            called = True
            raise AssertionError("network should not be called when stop_event is already set")

        samples, rate = online_voice.elevenlabs_audio(
            "สวัสดี", "21m00Tcm4TlvDq8ikWAM", "sk_key", stop_event=stop, post=should_not_post
        )
        self.assertFalse(called)
        self.assertEqual((len(samples), rate), (0, 24000))

        # Mid-stream cancellation
        mid_stop = Event()
        yielded = []

        class MidStreamClient:
            def stream(self, method, url, **kwargs):
                class Resp:
                    def __enter__(self_inner):
                        return self_inner

                    def __exit__(self_inner, *args):
                        return False

                    def raise_for_status(self_inner):
                        return None

                    def iter_bytes(self_inner, chunk_size=4800):
                        yielded.append(1)
                        yield b"\x00\x10" * 100
                        mid_stop.set()
                        yielded.append(2)
                        yield b"\x00\x10" * 100
                        yielded.append(3)

                return Resp()

        samples2, rate2 = online_voice.elevenlabs_audio(
            "สวัสดี",
            "21m00Tcm4TlvDq8ikWAM",
            "sk_key",
            stop_event=mid_stop,
            client=MidStreamClient(),
        )
        self.assertEqual((len(samples2), rate2), (0, 24000))
        self.assertEqual(yielded, [1, 2])

    def test_speak_elevenlabs_playback_barge_in_abort_and_fallback(self):
        pcm = (np.ones(4800, dtype=np.float32) * 0.25 * 32767).astype("<i2").tobytes()
        played_calls = []
        created_streams: list[FakeOutputStream] = []

        def fake_post(url, **kwargs):
            return SimpleNamespace(content=pcm, raise_for_status=lambda: None)

        stop = Event()

        def on_write(count, piece):
            if count == 2:
                stop.set()

        def stream_factory(**kwargs):
            stream = FakeOutputStream(**kwargs, on_write=on_write)
            created_streams.append(stream)
            return stream

        store = FakeCredentialStore()
        online_voice.save_elevenlabs_key("sk_valid_key", store)
        fallback = Mock()

        ok = online_voice.speak_elevenlabs(
            "สวัสดีครับ",
            stop,
            "21m00Tcm4TlvDq8ikWAM",
            store=store,
            post=fake_post,
            played=lambda piece, rate: played_calls.append((len(piece), rate)),
            fallback=fallback,
            output_stream_factory=stream_factory,
        )
        self.assertTrue(ok)
        self.assertEqual(len(created_streams), 1)
        self.assertTrue(created_streams[0].started)
        self.assertTrue(created_streams[0].aborted)
        self.assertTrue(created_streams[0].closed)
        self.assertEqual(len(created_streams[0].written), 2)
        self.assertEqual(len(played_calls), 2)
        self.assertTrue(all(rate == 24000 for _, rate in played_calls))
        fallback.assert_not_called()

        # Synthesis failure triggers fallback with remaining text and returns False
        def fail_post(url, **kwargs):
            raise OSError("network down")

        fallback2 = Mock()
        ok2 = online_voice.speak_elevenlabs(
            "ข้อความทดสอบ",
            Event(),
            "21m00Tcm4TlvDq8ikWAM",
            store=store,
            post=fail_post,
            fallback=fallback2,
            output_stream_factory=lambda **kw: FakeOutputStream(**kw),
        )
        self.assertFalse(ok2)
        fallback2.assert_called_once_with("ข้อความทดสอบ")

    def test_speak_elevenlabs_true_streaming_first_slice_and_continuous_multi_chunk(self):
        slice_pcm = (np.ones(1200, dtype=np.float32) * 0.2 * 32767).astype("<i2").tobytes()
        events = []
        urls = []
        created_streams: list[FakeOutputStream] = []

        class StreamingResponse:
            def __init__(self, req_index: int):
                self.req_index = req_index

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def raise_for_status(self):
                return None

            def iter_bytes(self, chunk_size=2400):
                events.append(("yield", self.req_index, 1))
                yield slice_pcm
                events.append(("yield", self.req_index, 2))
                yield slice_pcm

        class StreamingClient:
            def __init__(self, **kwargs):
                self.req_count = 0
                self.closed = False

            def stream(self, method, url, **kwargs):
                self.req_count += 1
                urls.append(url)
                return StreamingResponse(self.req_count)

            def close(self):
                self.closed = True

        def stream_factory(**kwargs):
            stream = FakeOutputStream(
                **kwargs,
                on_write=lambda idx, piece: events.append(("write", len(piece))),
            )
            created_streams.append(stream)
            return stream

        store = FakeCredentialStore()
        online_voice.save_elevenlabs_key("sk_stream_key", store)
        played_calls = []

        # Long text (> 220 chars) splits into at least 2 requests while sharing 1 OutputStream
        online_voice._close_elevenlabs_client()
        self.addCleanup(online_voice._close_elevenlabs_client)
        long_text = (
            "สวัสดีค่ะ นี่คือประโยคแรกที่สั้นเพื่อให้เริ่มพูดได้ทันที. "
            + "และนี่คือประโยคที่สองที่ยาวพอสมควรเพื่อให้ระบบแบ่งเป็นชิ้นถัดไปอย่างต่อเนื่องโดยไม่สะดุดระหว่างชิ้นเลยค่ะ "
            + "พร้อมเพิ่มรายละเอียดอีกเล็กน้อยเพื่อให้ความยาวเกินสองร้อยยี่สิบตัวอักษรและทดสอบการเล่นต่อเนื่องบนลำโพงเดิม"
        )
        with (
            patch("httpx.Client", StreamingClient),
            patch("fairy.tls.trusted", return_value=object()),
        ):
            ok = online_voice.speak_elevenlabs(
                long_text,
                Event(),
                "21m00Tcm4TlvDq8ikWAM",
                store=store,
                played=lambda piece, rate: played_calls.append((len(piece), rate)),
                output_stream_factory=stream_factory,
            )

        self.assertTrue(ok)
        self.assertGreaterEqual(len(urls), 2)
        for u in urls:
            self.assertEqual(
                u,
                "https://api.elevenlabs.io/v1/text-to-speech/21m00Tcm4TlvDq8ikWAM/stream?output_format=pcm_24000",
            )
        # First 50ms slice (1200 samples) is written BEFORE the 2nd chunk of request 1 is yielded
        first_yield = events.index(("yield", 1, 1))
        first_write = events.index(("write", 1200))
        second_yield = events.index(("yield", 1, 2))
        self.assertLess(first_yield, first_write)
        self.assertLess(first_write, second_yield)
        # Single continuous OutputStream kept open across all chunks
        self.assertEqual(len(created_streams), 1)
        self.assertTrue(created_streams[0].started)
        self.assertFalse(created_streams[0].aborted)
        self.assertTrue(created_streams[0].closed)
        self.assertEqual(len(created_streams[0].written), len(urls) * 2)
        self.assertEqual(len(played_calls), len(urls) * 2)
        self.assertTrue(all(n == 1200 and rate == 24000 for n, rate in played_calls))


class WorkerDispatchTests(unittest.TestCase):
    def test_dispatch_speech_routes_elevenlabs_azure_blip_and_local(self):
        stop = Event()
        played = Mock()

        with (
            patch.object(online_voice, "speak_elevenlabs", return_value=True) as el_speak,
            patch("fairy.voice_audio.speak", return_value=True) as local_speak,
        ):
            # ElevenLabs payload
            result = voice_worker.dispatch_speech(
                {
                    "text": "สวัสดี",
                    "style": "natural",
                    "speed": 1.1,
                    "clear": True,
                    "online_provider": "elevenlabs",
                    "voice_id": "21m00Tcm4TlvDq8ikWAM",
                    "model_id": "eleven_multilingual_v2",
                    "fallback": False,
                },
                stop,
                played=played,
            )
            self.assertTrue(result)
            el_speak.assert_called_once()
            args, kwargs = el_speak.call_args
            self.assertEqual(args, ("สวัสดี", stop, "21m00Tcm4TlvDq8ikWAM"))
            self.assertEqual(kwargs["model_id"], "eleven_multilingual_v2")
            self.assertEqual(kwargs["style"], "natural")
            self.assertEqual(kwargs["speed"], 1.1)
            self.assertIs(kwargs["played"], played)
            self.assertIsNone(kwargs["fallback"])
            local_speak.assert_not_called()

            # Blip stays local even when online_provider is elevenlabs
            el_speak.reset_mock()
            voice_worker.dispatch_speech(
                {
                    "text": "สวัสดี",
                    "style": "blip",
                    "speed": 1.0,
                    "online_provider": "elevenlabs",
                    "voice_id": "21m00Tcm4TlvDq8ikWAM",
                },
                stop,
                played=played,
            )
            el_speak.assert_not_called()
            local_speak.assert_called_once_with("สวัสดี", stop, "blip", 1.0, "", True, played=played)

            # Azure backward compatibility
            local_speak.reset_mock()
            voice_worker.dispatch_speech(
                {
                    "text": "ทดสอบ",
                    "style": "natural",
                    "speed": 1.0,
                    "online": "southeastasia",
                    "clear": True,
                },
                stop,
                played=played,
            )
            local_speak.assert_called_once_with(
                "ทดสอบ", stop, "natural", 1.0, "southeastasia", True, played=played
            )

            # Plain string local speech
            local_speak.reset_mock()
            voice_worker.dispatch_speech("สวัสดี", stop)
            local_speak.assert_called_once_with("สวัสดี", stop)

    def test_elevenlabs_24khz_echo_does_not_false_barge_in_while_mic_on(self):
        events = []
        with (
            patch("fairy.voice_audio.Keyword", return_value=Mock(verdict=Mock(return_value="no"))),
            patch.object(voice_worker.PersonalWake, "load", return_value=None),
        ):
            session = voice_worker.Conversation(
                {"armed": True, "sensitivity": "normal", "duplex": True},
                notify=lambda ev, val="": events.append((ev, val)),
            )
        self.addCleanup(session.close)
        session.enter("speaking")
        session.speaking_since = 100.0
        session.ambient = 120.0

        # Generate 1.5s of 24 kHz ElevenLabs speech-like harmonic audio and matching 16 kHz room echo
        t24 = np.arange(int(24000 * 1.5)) / 24000.0
        sig24 = (
            0.30 * np.sin(2 * np.pi * 420 * t24)
            + 0.20 * np.sin(2 * np.pi * 980 * t24)
            + 0.15 * np.sin(2 * np.pi * 1650 * t24)
        ).astype(np.float32)

        t16 = np.arange(int(16000 * 1.5)) / 16000.0
        echo16 = (
            0.18 * np.sin(2 * np.pi * 420 * t16)
            + 0.12 * np.sin(2 * np.pi * 980 * t16)
            + 0.09 * np.sin(2 * np.pi * 1650 * t16)
        )
        echo_pcm = (echo16 * 32767.0).astype("<i2")

        # Feed 50ms 24kHz slices to _note_played and 30ms 16kHz echo blocks to feed()
        now = 101.0
        with patch("fairy.duplex.monotonic", side_effect=lambda: now), patch(
            "fairy.voice_worker.monotonic", side_effect=lambda: now
        ):
            for i in range(0, len(sig24), 1200):
                session._note_played(sig24[i : i + 1200], 24000)
                now += 0.05
            # Simulate mic receiving echoed 16kHz blocks 0.1s after playback start
            for idx in range(0, len(echo_pcm) - 480, 480):
                block_at = 101.1 + (idx / 16000.0) + 0.03
                now = block_at
                session.feed(echo_pcm[idx : idx + 480].tobytes(), partial=False, at=block_at)

        self.assertEqual(session.mode, "speaking")
        self.assertFalse(any(ev == "barge_in" for ev, _ in events))

        # Also verify residual speaker echo (< 35% of mic RMS) once own.gain is learned
        # is suppressed to 0.0 for BargeInDetector and does not self-cut playback.
        session.own.gain = np.ones(len(session.own.BANDS) - 1)
        loud_echo = (np.sin(2 * np.pi * 600 * np.arange(480) / 16000.0) * 6000).astype("<i2").tobytes()
        with (
            patch.object(session.own, "over", return_value=1400.0),  # > 1350 MIN_RMS but < 0.35 * rms
            patch("fairy.voice_worker.monotonic", return_value=105.0),
        ):
            for _ in range(8):
                session.feed(loud_echo, partial=False, at=105.0)
        self.assertEqual(session.mode, "speaking")
        self.assertFalse(any(ev == "barge_in" for ev, _ in events))

    def test_barge_in_disabled_never_cuts_off_speech_on_mic_sound(self):
        """With barge_in=False (default for speakers), loud mic sound must never cut off speaking."""
        import numpy as np

        events = []
        session = voice_worker.Conversation(
            {"armed": True, "sensitivity": "normal", "duplex": True, "barge_in": False},
            notify=lambda ev, val="": events.append((ev, val)),
        )
        self.addCleanup(session.close)
        session.enter("speaking")
        session.speaking_since = 100.0
        session.ambient = 120.0
        session.own.unheard = True  # Even if OwnVoice assumes headphones

        loud = (np.sin(2 * np.pi * 520 * np.arange(480) / 16000.0) * 8000).astype("<i2").tobytes()
        with patch("fairy.voice_worker.monotonic", return_value=105.0):
            for _ in range(10):
                session.feed(loud, partial=False, at=105.0)
        self.assertEqual(session.mode, "speaking")
        self.assertFalse(any(ev == "barge_in" for ev, _ in events))

    def test_speak_elevenlabs_drains_next_text_on_single_output_stream(self):
        """Queued ElevenLabs sentences drain seamlessly on one open OutputStream with zero gap."""
        import numpy as np

        pcm = (np.ones(1200, dtype="<i2") * 1200).tobytes()
        queued = iter(["ประโยคที่สองต่อเนื่องทันที", ""])
        streams_opened = 0
        writes = []

        class _FakeResponse:
            content = pcm

            def raise_for_status(self):
                return None

        class _FakeStream:
            def start(self):
                pass

            def write(self, data):
                writes.append(len(data))

            def abort(self):
                pass

            def close(self):
                pass

        def make_stream(**_kw):
            nonlocal streams_opened
            streams_opened += 1
            return _FakeStream()

        seen_texts = []

        def fake_post(_url, *, json, **_kw):
            seen_texts.append(json["text"])
            return _FakeResponse()

        ok = online_voice.speak_elevenlabs(
            "ประโยคแรกค่ะ",
            Event(),
            "21m00Tcm4TlvDq8ikWAM",
            api_key="sk_test_continuous",
            post=fake_post,
            output_stream_factory=make_stream,
            next_text=lambda: next(queued, ""),
        )
        self.assertTrue(ok)
        self.assertEqual(streams_opened, 1)
        self.assertEqual(seen_texts, ["ประโยคแรกค่ะ", "ประโยคที่สองต่อเนื่องทันที"])
        self.assertEqual(sum(writes), 2400)


class VoiceSpeechAndOptionsUITests(app.Base):
    def ready_with_fake_creds(self):
        window = self.ready()
        window.credentials = FakeCredentialStore()
        return window

    def test_voice_speech_payload_for_elevenlabs_azure_and_offline_mode(self):
        window = self.ready_with_fake_creds()
        store = self.store

        # Default: local only
        spoken = window.voice.speech("สวัสดี")
        self.assertNotIn("online_provider", spoken)
        self.assertNotIn("online", spoken)

        # ElevenLabs enabled
        store.set_preference("voice_online", "1")
        store.set_preference("voice_online_provider", "elevenlabs")
        store.set_preference("voice_online_elevenlabs_voice_id", "21m00Tcm4TlvDq8ikWAM")
        store.set_preference("voice_online_elevenlabs_model_id", "eleven_multilingual_v2")
        online_voice.save_elevenlabs_key("sk_never_in_payload", window.credentials)

        spoken_el = window.voice.speech("สวัสดี")
        self.assertEqual(spoken_el["online_provider"], "elevenlabs")
        self.assertEqual(spoken_el["voice_id"], "21m00Tcm4TlvDq8ikWAM")
        self.assertEqual(spoken_el["model_id"], "eleven_multilingual_v2")
        self.assertNotIn("online", spoken_el)
        self.assertNotIn("sk_never_in_payload", str(spoken_el))

        # Offline mode strictly blocks ElevenLabs cloud TTS
        store.set_preference("web_mode", "offline")
        spoken_offline = window.voice.speech("สวัสดี")
        self.assertNotIn("online_provider", spoken_offline)
        self.assertNotIn("voice_id", spoken_offline)
        self.assertNotIn("online", spoken_offline)

        # Azure enabled + online mode
        store.set_preference("web_mode", "auto")
        store.set_preference("voice_online_provider", "azure")
        store.set_preference("voice_online_region", "southeastasia")
        spoken_az = window.voice.speech("สวัสดี")
        self.assertEqual(spoken_az["online"], "southeastasia")
        self.assertNotIn("online_provider", spoken_az)

        # Offline mode also blocks Azure
        store.set_preference("web_mode", "offline")
        spoken_az_offline = window.voice.speech("สวัสดี")
        self.assertNotIn("online", spoken_az_offline)

        # Invalid voice_id falls back safely (omits ElevenLabs payload)
        store.set_preference("web_mode", "auto")
        store.set_preference("voice_online_provider", "elevenlabs")
        store.set_preference("voice_online_elevenlabs_voice_id", "bad/voice")
        self.assertNotIn("online_provider", window.voice.speech("สวัสดี"))

    def _find_el_controls(self, dialog, t):
        online = next(b for b in dialog.findChildren(Toggle) if b.accessibleName() == t("voice_online"))
        selects = {s.accessibleName(): s for s in dialog.findChildren(Select)}
        edits = {e.accessibleName(): e for e in dialog.findChildren(QLineEdit)}
        buttons = dialog.findChildren(QPushButton)
        provider = selects[t("voice_online_provider")]
        model = selects[t("voice_online_elevenlabs_model_id")]
        voice_id = edits[t("voice_online_elevenlabs_voice_id")]
        api_key = edits[t("voice_online_elevenlabs_key")]
        apply_btn = next(b for b in buttons if b.text() == t("voice_apply"))
        test_btn = next(b for b in buttons if b.text() == t("voice_online_elevenlabs_test"))
        # Second forget button belongs to ElevenLabs (first is Azure)
        forget_btns = [b for b in buttons if b.text() == t("voice_online_forget")]
        el_forget_btn = forget_btns[-1]
        return online, provider, voice_id, model, api_key, el_forget_btn, test_btn, apply_btn

    def test_voice_options_elevenlabs_consent_save_test_and_forget_flow(self):
        window = self.ready_with_fake_creds()
        t = window.t
        dialog = VoiceOptions(window.voice)
        self.addCleanup(dialog.close)

        online, provider, voice_id, model, api_key, el_forget, el_test, apply_btn = (
            self._find_el_controls(dialog, t)
        )
        online.setChecked(True)
        el_idx = provider.findData(online_voice.ELEVENLABS_PROVIDER)
        self.assertGreaterEqual(el_idx, 0)
        provider.setCurrentIndex(el_idx)

        # Missing key -> apply keeps voice_online disabled
        voice_id.setText("21m00Tcm4TlvDq8ikWAM")
        model.setCurrentText("custom-model.v2")
        apply_btn.click()
        self.assertNotEqual(self.store.preference("voice_online"), "1")

        # Provide API key, refuse consent -> remains disabled & key not stored
        secret = "sk_ui_secret_token_42"
        api_key.setText(secret)
        with patch.object(window, "confirm", return_value=False) as confirm_no:
            apply_btn.click()
        confirm_no.assert_called_once()
        self.assertNotEqual(self.store.preference("voice_online"), "1")
        self.assertFalse(online_voice.has_elevenlabs_key(window.credentials))

        # Test voice in offline mode -> blocked without calling say_aloud
        self.store.set_preference("web_mode", "offline")
        with (
            patch.object(window.voice, "say_aloud") as say_offline,
            patch.object(window, "confirm", return_value=True),
        ):
            el_test.click()
        say_offline.assert_not_called()

        # Test voice in online mode with consent -> saves key and invokes say_aloud(fallback=False)
        self.store.set_preference("web_mode", "auto")
        with (
            patch.object(window.voice, "say_aloud") as say_online,
            patch.object(window, "confirm", return_value=True) as confirm_test,
        ):
            el_test.click()
        confirm_test.assert_called_once()
        say_online.assert_called_once()
        test_payload = say_online.call_args[0][0]
        self.assertEqual(test_payload["online_provider"], "elevenlabs")
        self.assertEqual(test_payload["voice_id"], "21m00Tcm4TlvDq8ikWAM")
        self.assertEqual(test_payload["model_id"], "custom-model.v2")
        self.assertFalse(test_payload["fallback"])
        self.assertNotIn(secret, str(test_payload))
        self.assertEqual(online_voice.read_elevenlabs_key(window.credentials), secret)

        # Apply saves preferences (custom model preserved, secret NOT in SQLite)
        with patch.object(window, "confirm", return_value=True):
            apply_btn.click()
        self.assertEqual(self.store.preference("voice_online"), "1")
        self.assertEqual(self.store.preference("voice_online_provider"), "elevenlabs")
        self.assertEqual(self.store.preference("voice_online_elevenlabs_voice_id"), "21m00Tcm4TlvDq8ikWAM")
        self.assertEqual(self.store.preference("voice_online_elevenlabs_model_id"), "custom-model.v2")
        rows = self.store.db.execute("SELECT name, value FROM preferences").fetchall()
        for k, v in rows:
            self.assertNotIn(secret, f"{k}={v}")

        # Reopen dialog and click Forget key -> removes key from Credential Manager and turns online off
        dialog2 = VoiceOptions(window.voice)
        self.addCleanup(dialog2.close)
        online2, _, _, _, _, el_forget2, _, _ = self._find_el_controls(dialog2, t)
        self.assertTrue(online2.isChecked())
        self.assertTrue(el_forget2.isEnabled())
        el_forget2.click()
        self.assertFalse(online_voice.has_elevenlabs_key(window.credentials))
        self.assertEqual(self.store.preference("voice_online"), "0")
        self.assertFalse(online2.isChecked())
        self.assertFalse(el_forget2.isEnabled())

    def test_stream_delta_dispatches_elevenlabs_speak_chunk_before_reply_finishes(self):
        window = self.ready_with_fake_creds()
        store = self.store
        store.set_preference("voice_tts", "1")
        store.set_preference("voice_duplex", "1")
        store.set_preference("voice_online", "1")
        store.set_preference("voice_online_provider", "elevenlabs")
        store.set_preference("voice_online_elevenlabs_voice_id", "21m00Tcm4TlvDq8ikWAM")
        store.set_preference("voice_online_elevenlabs_model_id", "eleven_v3")
        online_voice.save_elevenlabs_key("sk_stream_delta_secret", window.credentials)

        voice = window.voice
        voice.process = Mock()
        voice.armed = True
        voice.voice_turn = True
        voice.sentence_stream.reset()
        voice.streamed_speech = False

        sent_commands = []
        with patch.object(voice, "write", side_effect=lambda action, value=None: sent_commands.append((action, value))):
            voice.stream_delta("สวัสดีค่ะ วันนี้อากาศดีมากเลยนะคะ ")
            voice.stream_delta("พร้อมช่วยงานคุณแล้วค่ะ ")
            # Sentence 1 should already have been dispatched while reply is still streaming
            self.assertTrue(voice.streamed_speech)
            self.assertGreaterEqual(len(sent_commands), 1)
            action, payload = sent_commands[0]
            self.assertEqual(action, "speak_chunk")
            self.assertEqual(payload["online_provider"], "elevenlabs")
            self.assertEqual(payload["voice_id"], "21m00Tcm4TlvDq8ikWAM")
            self.assertEqual(payload["model_id"], "eleven_v3")
            self.assertNotIn("sk_stream_delta_secret", str(payload))

            # Trailing fragment is flushed via speak_chunk on finished(), never duplicated by speak_reply
            voice.stream_delta("มีอะไรให้ช่วยบอกได้เลย")
            voice.turn_result = "สวัสดีค่ะ วันนี้อากาศดีมากเลยนะคะ พร้อมช่วยงานคุณแล้วค่ะ มีอะไรให้ช่วยบอกได้เลย"
            voice.finished()

        actions = [a for a, _ in sent_commands]
        self.assertIn("speak_chunk", actions)
        self.assertNotIn("speak_reply", actions)
        self.assertFalse(voice.streamed_speech)


if __name__ == "__main__":
    unittest.main()
