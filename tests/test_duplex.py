"""Regression tests for Full-Duplex barge-in, streaming TTS, and Co-Pilot live voice steering."""

import math
import sys
import tempfile
import threading
import types
import unittest
from array import array
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

import numpy as np
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import duplex, live_audio, voice_audio, window_tools
from fairy.core import Profile, Provider
from fairy.credentials import Credentials
from fairy.storage import Storage
from fairy.voice_worker import Conversation
from fairy.window import MainWindow


def make_tone(freq_hz: float, duration_s: float = 0.03, amp: int = 4500, rate: int = 16000) -> bytes:
    """Synthesize a clean 16-bit mono PCM sine wave frame."""
    count = int(rate * duration_s)
    samples = array("h", (int(amp * math.sin(2 * math.pi * freq_hz * i / rate)) for i in range(count)))
    return samples.tobytes()


class DuplexPureTests(unittest.TestCase):
    def test_barge_in_ignores_grace_period_and_brief_clicks(self):
        det = duplex.BargeInDetector()
        voiced = make_tone(520.0, amp=4500)
        # During grace period (<0.35s): must never trigger
        for _ in range(6):
            self.assertFalse(det.feed(voiced, in_speech=True, elapsed=0.1, ambient=200.0))
        self.assertFalse(det.triggered)

        # Single brief click after grace period: must not trigger
        self.assertFalse(det.feed(voiced, in_speech=True, elapsed=0.6, ambient=200.0))
        self.assertFalse(det.feed(b"\x00" * len(voiced), in_speech=False, elapsed=0.63, ambient=200.0))
        self.assertFalse(det.triggered)

    def test_barge_in_ignores_low_frequency_rumble(self):
        det = duplex.BargeInDetector()
        rumble = make_tone(45.0, amp=5000)
        for i in range(8):
            self.assertFalse(det.feed(rumble, in_speech=True, elapsed=0.5 + i * 0.03, ambient=200.0))
        self.assertFalse(det.triggered)

    def test_barge_in_triggers_on_sustained_speech_and_preserves_onset(self):
        det = duplex.BargeInDetector()
        speech = make_tone(440.0, amp=4200)
        fired = False
        for i in range(6):
            if det.feed(speech, in_speech=True, elapsed=0.5 + i * 0.03, ambient=250.0):
                fired = True
                break
        self.assertTrue(fired)
        self.assertTrue(det.triggered)
        onset = det.take_onset()
        self.assertGreaterEqual(len(onset), len(speech) * det.MIN_CONSECUTIVE)
        self.assertEqual(det.take_onset(), b"")

    def test_sentence_stream_emits_thai_and_english_incrementally_and_skips_code_and_think(self):
        stream = duplex.SentenceStream()
        out = []
        deltas = [
            "<think>internal reasoning that must not be spoken</think>",
            "สวัสดีครับ วันนี้ผมพร้อมช่วยงานแล้วครับ ",
            "เดี๋ยวเปิด **Notepad** ให้ทันที.\n",
            "```python\nprint('ignore code block')\n```\n",
            "[[CONTROL: open_notepad]]",
            "เรียบร้อยแล้วครับ",
        ]
        for d in deltas:
            out.extend(stream.feed(d))
        # At least the first sentence should have streamed before flush()
        self.assertGreaterEqual(len(out), 1)
        out.extend(stream.flush())
        joined = " ".join(out)
        self.assertIn("สวัสดีครับ", joined)
        self.assertIn("Notepad", joined)
        self.assertIn("เรียบร้อยแล้วครับ", joined)
        self.assertNotIn("internal reasoning", joined)
        self.assertNotIn("ignore code block", joined)
        self.assertNotIn("CONTROL", joined)
        self.assertNotIn("**", joined)


class DuplexWorkerTests(unittest.TestCase):
    def test_early_transcript_only_submitted_after_pause(self):
        events = []
        session = Conversation(
            {"live_session": True, "fast_endpoint": True, "armed": False},
            notify=lambda kind, value="": events.append(kind),
        )
        self.addCleanup(session.close)
        session.endpoint = MagicMock(in_speech=False)
        session.endpoint.process.return_value = None
        session.audio.extend(make_tone(440, 0.4))
        with patch.object(session.executor, "submit") as submit:
            submit.return_value.result.return_value = (session.generation, "เปิดเครื่องคิดเลข")
            for _ in range(7):
                session.feed(bytes(960))
                session.tick()
            self.assertNotIn("final", events)
            session.feed(bytes(960))
            session.tick()
            self.assertEqual(events.count("final"), 1)
            submit.assert_called_once()

    def test_early_decode_is_discarded_when_speech_resumes(self):
        session = Conversation({"live_session": True, "armed": False}, notify=lambda *_: None)
        self.addCleanup(session.close)
        session.endpoint = MagicMock(in_speech=False)
        session.endpoint.process.side_effect = [None, None, bytes(960)]
        session.audio.extend(make_tone(440, 0.4))
        with patch.object(session.executor, "submit") as submit:
            for _ in range(2):
                session.feed(bytes(960))
            self.assertIsNotNone(session.early_job)
            self.assertIsNone(session.job)
            session.feed(bytes(960))
            submit.return_value.cancel.assert_called_once()
            self.assertIsNone(session.early_job)

    def _make_session(self, duplex_on: bool):
        events = []
        session = Conversation(
            {"armed": True, "sensitivity": "normal", "window": 30, "duplex": duplex_on},
            notify=lambda ev, val="": events.append((ev, val)),
        )
        self.addCleanup(session.close)
        return session, events

    def test_live_session_listens_immediately_and_uses_selected_preview_delay(self):
        for fast, delay in ((True, 1.2), (False, 2.6)):
            session = Conversation(
                {"armed": True, "sensitivity": "normal", "live_session": True, "fast_endpoint": fast},
                notify=lambda *_: None,
            )
            try:
                self.assertEqual(session.mode, "listening")
                self.assertEqual(session.part_at, delay)
            finally:
                session.close()

    def test_live_microphone_never_times_out_or_returns_to_wake_word(self):
        events = []
        session = Conversation(
            {"armed": True, "sensitivity": "normal", "live_session": True, "duplex": True},
            notify=lambda ev, val="": events.append((ev, val)),
        )
        self.addCleanup(session.close)
        session.used_stt = True
        with patch("fairy.voice_worker.monotonic", return_value=10**12):
            session.tick()
            self.assertEqual(session.mode, "listening")
            session.command("arm")
            session.tick()
            self.assertEqual(session.mode, "listening")
            session.enter("speaking")
            session.after_speech = "armed"
            session.command("stop_speaking")
            self.assertEqual(session.mode, "listening")
        self.assertFalse(any(ev == "standby" for ev, _ in events))
        self.assertEqual(session.deadline, float("inf"))

    def test_reference_prefetches_late_chunk_during_output(self):
        session, _ = self._make_session(duplex_on=True)
        first_write, second_ready = threading.Event(), threading.Event()
        calls = []

        def render(text, *args):
            calls.append(text)
            if text == "สองค่ะ":
                second_ready.set()
            yield np.ones(2400, np.float32), 24000, 0.3

        def write(piece):
            if not first_write.is_set():
                first_write.set()
                self.assertTrue(second_ready.wait(2))

        with patch("fairy.voice_audio.reference_audio", side_effect=render), \
                patch("sounddevice.OutputStream") as stream, patch("fairy.voice_audio.release_soon"):
            stream.return_value.write.side_effect = write
            session.command("speak_chunk", {"text": "หนึ่งค่ะ", "style": "reference_jp"})
            self.assertTrue(first_write.wait(2))
            session.command("speak_chunk", {"text": "สองค่ะ", "style": "reference_jp"})
            session.command("speak_chunk", {"text": "อื่น", "style": "natural"})
            _, status = session.playback.get(timeout=4)
            self.assertEqual(status, "done")
            self.assertEqual(calls, ["หนึ่งค่ะ", "สองค่ะ"])
            self.assertEqual(session.speech_queue[0]["text"], "อื่น")
            stream.assert_called_once()

    def test_speak_chunk_queues_and_advances_seamlessly(self):
        session, events = self._make_session(duplex_on=True)
        spoken_texts = []

        def fake_speak(words, token, *how, **told):
            spoken_texts.append(words)
            return True

        with patch("fairy.voice_audio.speak", side_effect=fake_speak):
            session.command("speak_chunk", {"text": "ประโยคแรกครับ", "then": "listen"})
            self.assertEqual(session.mode, "speaking")
            session.command("speak_chunk", {"text": "ประโยคที่สองครับ", "then": "listen"})
            self.assertEqual(len(session.speech_queue), 1)

            # Wait briefly for chunk 1 thread to report done, then tick to start chunk 2
            token1, status1 = session.playback.get(timeout=2.0)
            session.playback.put((token1, status1))
            session.tick()
            self.assertEqual(session.mode, "speaking")
            self.assertEqual(len(session.speech_queue), 0)

            token2, status2 = session.playback.get(timeout=2.0)
            session.playback.put((token2, status2))
            session.tick()
            self.assertEqual(session.mode, "listening")
        self.assertEqual(spoken_texts, ["ประโยคแรกครับ", "ประโยคที่สองครับ"])

    def test_duplex_barge_in_stops_playback_and_preserves_onset(self):
        session, events = self._make_session(duplex_on=True)
        # Put session into speaking mode past grace period
        session.enter("speaking")
        session.speaking_since = 0.0
        token = session.interrupt
        speech_frame = make_tone(480.0, amp=5000)
        session.endpoint = MagicMock(in_speech=True, process=MagicMock(return_value=speech_frame))

        for _ in range(5):
            if session.mode != "speaking":
                break
            session.feed(speech_frame)

        self.assertEqual(session.mode, "listening")
        self.assertTrue(token.is_set())
        self.assertGreater(len(session.audio), 0)
        self.assertTrue(any(ev == "barge_in" for ev, _ in events))

    def test_non_duplex_does_not_barge_in_without_wake_word(self):
        session, events = self._make_session(duplex_on=False)
        session.enter("speaking")
        session.speaking_since = 0.0
        speech_frame = make_tone(480.0, amp=5000)
        session.endpoint = MagicMock(in_speech=True, process=MagicMock(return_value=speech_frame))

        with patch.object(session, "name_heard", return_value=False):
            for _ in range(6):
                session.feed(speech_frame)

        self.assertEqual(session.mode, "speaking")
        self.assertFalse(any(ev == "barge_in" for ev, _ in events))


def talk(seconds, pitch, seed, rate=16000):
    """A made-up voice (-0.5..0.5): syllables of harmonics under three formants, with short gaps."""
    rng, parts, size = np.random.default_rng(seed), [], 0
    while size < seconds * rate:
        t = np.arange(int(rate * rng.uniform(0.12, 0.28))) / rate
        phase = 2 * np.pi * pitch * (rng.uniform(0.9, 1.1) * t + rng.uniform(-0.3, 0.3) * t**2)
        tops = rng.uniform((300, 900, 2200), (900, 2200, 3600))
        sound = sum(np.sin(n * phase) * np.exp(-(((n * pitch - tops) / 180) ** 2)).sum() for n in range(1, 4000 // pitch))
        parts += [sound * np.hanning(len(t)) ** 0.5 * rng.uniform(0.5, 1), np.zeros(int(rate * rng.uniform(0.02, 0.1)))]
        size = sum(map(len, parts))
    whole = np.concatenate(parts)[: int(seconds * rate)]
    return whole / np.abs(whole).max() / 2


class OwnVoiceTests(unittest.TestCase):
    """Fairy's voice comes out of a pretend loudspeaker, through a pretend room, back into the microphone."""

    LATE = 0.18  # Seconds the sound card holds a sound

    def hear(self, seconds=5.0, echo=3000, air=0.05, person=None, louder=1.0, after=0.0, **kept):
        """Play her voice for `seconds` and feed what the microphone would hear. (the session, its events with times)"""
        rng = np.random.default_rng(1)
        hers = talk(seconds, 230, 1, 24000)
        mic = rng.normal(0, 40, int((seconds + after) * 16000))
        if echo:
            sound = np.interp(np.arange(int(seconds * 16000)) * 1.5, np.arange(len(hers)), hers)
            sound = np.diff(sound, prepend=0) + 0.2 * sound  # A small loudspeaker has no bass
            ring = rng.normal(0, 0.06, 4800) * 10 ** (-3 * np.arange(4800) / 4800)
            ring[0] = 1
            size = len(sound) + len(ring)
            sound = np.fft.irfft(np.fft.rfft(sound, size) * np.fft.rfft(ring, size), size)
            sound = np.concatenate([np.zeros(int((self.LATE + air) * 16000)), sound])[: len(mic)]
            sound[int(2.2 * 16000) :] *= louder
            mic[: len(sound)] += sound / sound[: int(2.2 * 16000)].std() * echo
        if person:
            words = talk(1.5, 120, 7)
            mic[32000 : 32000 + len(words)] += words / words.std() * person  # From the second second on
        blocks = mic.clip(-32000, 32000).astype("<i2")[: len(mic) // 480 * 480].reshape(-1, 480)
        events, now = [], MagicMock(return_value=1000.0)
        with patch("fairy.voice_worker.monotonic", now), patch("fairy.duplex.monotonic", now):
            options = {"armed": True, "sensitivity": "normal", "duplex": True, "live_session": True, **kept}
            session = Conversation(options, lambda name, value="": events.append((now.return_value - 1000, name, value)))
            self.addCleanup(session.close)
            session.local_asr = session.personal = None
            session.decode = lambda pcm, generation, partial: (generation, "คำอื่น")
            session.keyword = MagicMock(verdict=lambda pcm: "yes" if duplex.frame_rms(pcm) > 500 else "no")
            with patch("fairy.voice_audio.speak", side_effect=lambda words, stop, **told: stop.wait(5)):
                session.command("speak_reply", "ถ้าอยากให้แฟรี่หยุด ให้พูดว่าหยุดก่อน แล้วจะหยุดทันที")
            stop, sent = session.interrupt, 0
            self.addCleanup(stop.set)
            for number, block in enumerate(blocks):
                now.return_value = 1000 + 0.03 * (number + 1)
                while sent < len(hers) and sent / 24000 <= 0.03 * number + self.LATE and not stop.is_set():
                    session.own.played(hers[sent : sent + 1200], 24000)
                    sent += 1200
                if 0.03 * number > seconds and session.mode == "speaking":
                    session.playback.put((stop, "done"))
                session.tick()
                session.feed(block.tobytes(), partial=False)
        return session, events

    @staticmethod
    def when(events, *names):
        return [round(at, 2) for at, name, _ in events if name in names]

    def test_her_own_voice_does_not_interrupt_her(self):
        for case in ({"echo": 1500}, {"echo": 6000}, {"air": 0.25}, {"louder": 2.0}, {"louder": 4.0}):
            with self.subTest(case):
                session, events = self.hear(**case)
                self.assertEqual(self.when(events, "barge_in", "wake", "begin"), [])
                self.assertEqual(session.mode, "speaking")

    def test_a_person_speaking_over_her_is_noticed_soon(self):
        for person in (2100, 3000, 6000):  # 3 dB below her echo, as loud, 6 dB above
            with self.subTest(person):
                session, events = self.hear(person=person)
                self.assertTrue(2.0 < self.when(events, "barge_in")[0] < 2.8, events)
                self.assertGreater(len(session.audio), 0)

    def test_with_headphones_a_person_is_heard_as_if_she_were_silent(self):
        with patch.object(duplex.OwnVoice, "played"):
            _, silent = self.hear(echo=0, person=3000)
        _, events = self.hear(echo=0, person=3000)
        self.assertTrue(self.when(events, "barge_in"))
        self.assertEqual(self.when(events, "barge_in"), self.when(silent, "barge_in"))

    def test_the_name_counts_when_a_person_says_it_not_when_she_does(self):
        _, events = self.hear(duplex=False)
        self.assertEqual(self.when(events, "wake"), [])
        _, events = self.hear(duplex=False, person=4000)
        self.assertTrue(2.0 < self.when(events, "wake")[0] < 3.8, events)

    def test_her_last_words_are_not_the_next_message(self):
        for live in (True, False):
            session, events = self.hear(air=0.6, after=2.0, duplex=False, live_session=live)
            self.assertEqual(session.mode, "listening" if live else "armed")
            self.assertEqual(self.when(events, "begin", "final", "wake"), [])

    def cut(self, heard, seconds):
        """Someone seems to speak over her after 2 s, for so long, and the speech model writes `heard`."""
        events, now = [], MagicMock(return_value=1000.0)
        with patch("fairy.voice_worker.monotonic", now), patch("fairy.voice_audio.speak", side_effect=lambda *_, **__: None):
            session = Conversation({"armed": True, "sensitivity": "normal", "live_session": True}, lambda *e: events.append(e))
            self.addCleanup(session.close)
            session.command("speak_reply", "ถ้าอยากให้แฟรี่หยุด ให้พูดว่าหยุดก่อน แล้วจะหยุดทันที")
            now.return_value = 1002.0
            session.call_during_speech()
            session.decode = lambda pcm, generation, partial: (generation, heard)
            session.audio.extend((talk(max(0.5, seconds), 120, 7) * 20000).astype("<i2").tobytes())
            now.return_value += seconds
            session.finish()
            session.job.result(5)
            session.tick()
        return events[-1]

    def test_a_scrap_of_her_own_words_is_never_an_order(self):
        for scrap in ("อยากให้แฟรี่", "จะหยุดทันที", "พูดว่าหยุดกอน"):
            self.assertEqual(self.cut(scrap, 0.4), ("final", ""), scrap)
        for order in ("หยุดก่อน", "แฟรี่ หยุด"):  # The user's stop is never thrown away, whatever she just said
            self.assertEqual(self.cut(order, 0.4), ("final", order))
        self.assertEqual(self.cut("เปิดเพลง", 0.4), ("final", "เปิดเพลง"))
        self.assertEqual(self.cut("หยุดก่อน", 1.5), ("final", "หยุดก่อน"))  # Her sound was long gone: a person said it

    def test_every_piece_is_told_before_it_is_played(self):
        order = []

        class Stream:
            start = stop = close = lambda self: None

            def __init__(self, **_):
                pass

            def write(self, piece):
                order.append(("heard", len(piece)))

        with (
            patch.dict(sys.modules, {"sounddevice": types.SimpleNamespace(OutputStream=Stream)}),
            patch.object(voice_audio, "spoken_audio", lambda *_: iter([(np.ones(2400, np.float32) * 0.1, 24000, 0.05)])),
            patch.object(voice_audio, "release_soon"),
        ):
            voice_audio.speak("ทดสอบ", threading.Event(), played=lambda piece, rate: order.append(("told", len(piece))))
        self.assertEqual(order, [("told", 1200), ("heard", 1200)] * 3)

    def test_gemini_waits_for_the_sound_card_too(self):
        io, stop = live_audio.LiveAudioIO(), threading.Event()
        stream = MagicMock(latency=0.18)
        stream.write.side_effect = lambda _: stop.set()
        with patch.dict(sys.modules, {"sounddevice": types.SimpleNamespace(RawOutputStream=lambda **_: stream)}):
            io.start_output()
            with patch.object(live_audio, "monotonic", return_value=10.0):
                io.play_output(b"\1\1" * 24000)  # Until 11.0
            self.assertTrue(stop.wait(2))
            io.close()
        heard = []
        io._speaking_until = 11.0
        with (
            patch.object(voice_audio, "open_input") as opened,
            patch.object(live_audio, "monotonic", return_value=11.5) as now,
        ):
            loop = MagicMock(call_soon_threadsafe=lambda _, chunk: heard.append(chunk))
            loop.create_task.side_effect = lambda task: task.close()
            io.start_input(loop, None)
            hear = opened.call_args.args[1]
            hear(b"ab")
            now.return_value = 11.6
            hear(b"cd")
        self.assertEqual(heard, [b"\0\0", b"cd"])


class DuplexUiWiringTests(unittest.TestCase):
    def test_local_pointing_uses_speech_start_frame(self):
        from PySide6.QtGui import QImage

        from fairy import screen_ask

        window = self.window
        window_tools.toggle_live_session(window, start_mic=False)
        image = QImage(800, 600, QImage.Format_RGB32)
        image.fill(0xFFEEEEEE)
        with (
            patch.object(screen_ask, "grab_pointed", return_value=("demo", image, 50, 80)) as grab,
            patch.object(window, "look_at_voice_window", return_value=False) as fallback,
            patch.object(window, "screen_item", wraps=window.screen_item) as attach,
            patch("fairy.window.ChatWorker.start"),
        ):
            window.voice.handle_event("begin", "")
            grab.return_value = ("demo", image, 650, 300)
            window.voice.handle_event("final", "ตรงนี้คืออะไร")
            grab.assert_called_once()
            fallback.assert_not_called()
            attach.assert_called_once()
            self.assertEqual(attach.call_args.args[0], screen_ask.pointer_view(image, 50, 80))
            self.assertIsNone(window.voice.pointed_frame)
            self.assertIsNotNone(window.worker)
            window.worker.operation.close()
            self.assertTrue(window.worker.files.screen)
            window.worker = None

    def test_live_pointing_respects_window_scope_and_screen_setting(self):
        window = self.window
        window_tools.toggle_live_session(window, start_mic=False)
        with patch("fairy.screen_ask.grab_pointed") as grab:
            self.store.set_preference("screen_auto", "0")
            window.voice.handle_event("begin", "")
            self.store.set_preference("screen_auto", "1")
            window.voice.window_target = MagicMock()
            window.voice.handle_event("begin", "")
            grab.assert_not_called()

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def setUp(self):
        self.base = tempfile.TemporaryDirectory()
        self.addCleanup(self.base.cleanup)
        base = Path(self.base.name)
        self.store = Storage(base / "f.sqlite3")
        self.addCleanup(self.store.close)
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        self.store.set_preference("reply_sound", "0")
        self.store.set_preference("music_island", "0")
        self.store.set_preference("auto_title", "0")
        folder = patch.object(MainWindow, "code_data_dir", staticmethod(lambda: base / "code"))
        folder.start()
        self.addCleanup(folder.stop)
        self.window = MainWindow(self.store, Credentials(f"FairyAI-Duplex-{uuid4()}"))
        self.window.show()
        self.addCleanup(self.window.close)
        QTest.qWait(30)

    def test_live_mode_keeps_listening_after_typed_reply_and_stops_on_voice_command(self):
        window = self.window
        voice = window.voice
        self.assertTrue(window_tools.toggle_live_session(window, start_mic=False))
        voice.process = MagicMock()
        voice.armed = True
        voice.state = "listening"
        voice.voice_turn = False
        self.store.set_preference("voice_tts", "0")
        try:
            self.assertIsNone(voice.seconds_left())
            with patch.object(voice, "write") as write:
                voice.finished()
                write.assert_called_with("listen")
                voice.handle_event("final", "หยุดพูด")
                write.assert_called_with("listen")
                self.assertTrue(window_tools.live_session_active(window))
                voice.handle_event("final", "หยุดฟัง")
                self.assertFalse(window_tools.live_session_active(window))
                self.assertIsNone(voice.process)
        finally:
            voice.process = None
            voice.armed = False

    def test_toggle_duplex_and_palette_entry(self):
        self.assertFalse(window_tools.duplex_enabled(self.window))
        self.assertTrue(window_tools.toggle_duplex(self.window))
        self.assertTrue(window_tools.duplex_enabled(self.window))
        items = window_tools.build_palette_items(self.window)
        self.assertTrue(any("Full-Duplex" in it.title and "(เปิด)" in it.title for it in items))

    def test_reference_jp_keeps_selected_speed_when_sleepy(self):
        self.store.set_preference("voice_style", "reference_jp")
        self.store.set_preference("voice_speed", "1.05")
        with patch.object(self.window, "mood_pace", return_value=0.8):
            self.assertEqual(self.window.voice.speech("คืนนี้ค่ะ")["speed"], 1.05)

    def test_reference_voice_keeps_short_greeting_with_the_next_phrase(self):
        self.store.set_preference("voice_duplex", "1")
        self.store.set_preference("voice_tts", "1")
        self.store.set_preference("voice_style", "reference_jp")
        voice = self.window.voice
        voice.armed = voice.voice_turn = True
        with patch.object(voice, "process", MagicMock()), patch.object(voice, "write") as write:
            voice.stream_delta("สวัสดีค่ะ ")
            write.assert_not_called()
            voice.stream_delta("วันนี้สบายดีไหม")
            voice.turn_result = "สวัสดีค่ะ วันนี้สบายดีไหม"
            voice.finished()
            self.assertEqual([c.args[1]["text"] for c in write.call_args_list], ["สวัสดีค่ะ วันนี้สบายดีไหม"])

    def test_reader_prepares_without_mic_and_cancels_on_stop(self):
        self.store.set_preference("voice_read_all", "1")
        self.store.set_preference("voice_style", "reference_jp")
        voice = self.window.voice
        with patch("fairy.voice_ui.launch") as launch:
            voice.prepare_reply()
            launch.assert_called_once_with(voice.prepared_reader, "--read", "--warm")
            self.assertIsNone(voice.process)
            voice.stop_speaking()
            self.assertIsNone(voice.prepared_reader)
            self.assertFalse(voice.reader_timeout.isActive())

    def test_streaming_tts_emits_speak_chunks_and_flushes_tail(self):
        self.store.set_preference("voice_duplex", "1")
        self.store.set_preference("voice_tts", "1")
        self.window.voice.voice_turn = True
        self.window.voice.process = MagicMock()
        self.window.voice.armed = True

        sent = []
        with patch.object(self.window.voice, "write", side_effect=lambda a, v=None: sent.append((a, v))):
            self.window.voice.stream_delta("สวัสดีครับ วันนี้พร้อมช่วยแล้วครับ ")
            self.window.voice.stream_delta("ต่อท้ายอีกนิด")
            self.assertEqual(len(sent), 1)
            self.assertEqual(sent[0][0], "speak_chunk")
            self.assertIn("สวัสดีครับ", sent[0][1]["text"])

            self.window.voice.turn_result = "สวัสดีครับ วันนี้พร้อมช่วยแล้วครับ ต่อท้ายอีกนิด"
            self.window.voice.finished()
            self.assertEqual(len(sent), 2)
            self.assertEqual(sent[1][0], "speak_chunk")
            self.assertEqual(sent[1][1]["text"], "ต่อท้ายอีกนิด")

        self.window.voice.process = None
        self.window.voice.armed = False

    def test_live_spoken_correction_replaces_active_screen_job(self):
        from fairy.desktop_control import Command
        self.window._live_session_active = True
        self.store.set_preference("copilot_mode", "1")
        job = MagicMock()
        job.desktop = (Command("agent", "click first"), self.window.t)
        job.desktop_paused = False
        self.window.worker = job
        try:
            self.window.voice.handle_event("begin", "")
            self.assertTrue(self.window.voice.commanding)
            self.window.voice.handle_event("final", "instead click second")
            job.cancel.assert_called_once()
            self.assertTrue(self.window.pending_steer.startswith("Freefall:"))
            self.assertIn("click second", self.window.pending_steer)
        finally:
            self.window.worker = None
            self.window.pending_steer = None
            self.window._live_session_active = False

    def test_a_sound_that_was_no_words_does_not_hold_the_job(self):
        from fairy.desktop_control import Command

        window, job = self.window, MagicMock()
        window._live_session_active = True
        job.desktop, job.desktop_paused = (Command("agent", "click first"), window.t), False
        job.toggle_desktop_pause.side_effect = lambda: setattr(job, "desktop_paused", not job.desktop_paused)
        window.worker = job
        try:
            window.voice.handle_event("begin", "")
            self.assertTrue(job.desktop_paused)
            window.voice.handle_event("passed", "")
            self.assertFalse(job.desktop_paused)
            self.assertFalse(window.voice.commanding)
            job.cancel.assert_not_called()
        finally:
            window.worker = None
            window._live_session_active = False

    def test_voice_final_steers_active_worker_in_duplex_mode(self):
        self.store.set_preference("voice_duplex", "1")
        fake_worker = MagicMock()
        self.window.worker = fake_worker

        self.window.voice.handle_event("final", "เปลี่ยนเป็นเปิด Notepad")
        fake_worker.cancel.assert_called_once()
        self.assertEqual(self.window.pending_steer, "เปิด Notepad")
        self.window.worker = None
        self.window.pending_steer = None


if __name__ == "__main__":
    unittest.main()
