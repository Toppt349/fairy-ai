"""The voice that sounds like a person: how text becomes its sounds, when it is used, and how it gets here."""

import gc
import threading
import time
import unittest
import weakref
from collections import OrderedDict
from unittest import mock

import numpy as np
from PySide6.QtWidgets import QPushButton

from fairy import clear_voice, setup_ai, thai_speech, voice_audio
from fairy.model_files import Library, Speech, load_catalog
from fairy.thai_sounds import Reader
from fairy.voice_ui import VoiceOptions
from fairy.widgets import Toggle
from tests import OWN_DATA
from tests import test_phone_app as app
from tests import test_setup_ai as setup


class ReferenceTests(unittest.TestCase):
    def test_steady_voice_keeps_noise_after_reload(self):
        from fairy.reference_voice import ReferenceVoice

        def render(value):
            voice = ReferenceVoice.__new__(ReferenceVoice)
            voice.lock = threading.Lock()
            voice.audio = np.zeros(256)
            voice.recent = OrderedDict()
            voice.phonemes = mock.Mock(return_value="test")
            voice.prefix, voice.vocab = "", {}
            voice.run = mock.Mock(side_effect=[[np.full((1, 50, 100), value)] * 8, [np.ones(1)]])
            voice._denoise = mock.Mock(return_value=np.ones(1))
            voice.render("test", 1.0, threading.Event(), steady=True)
            return voice._denoise.call_args.args[0][0]

        np.testing.assert_array_equal(render(1), render(2))

    def test_steady_voice_never_substitutes_natural_speaker(self):
        with mock.patch.object(voice_audio, "thai_speaker") as speaker, mock.patch.object(
            voice_audio, "local_audio"
        ) as fallback:
            speaker.return_value.render.side_effect = RuntimeError()
            with self.assertRaises(RuntimeError):
                list(voice_audio.reference_audio("ยินดีค่ะ", 1, threading.Event(), "reference_jp"))
            self.assertEqual(speaker.return_value.render.call_count, 2)
            fallback.assert_not_called()

    def test_cuda_broken_pipe_cleanup_does_not_block_directml(self):
        from fairy.voice_cuda import _close

        child = mock.Mock()
        child.stdin.close.side_effect = BrokenPipeError()
        _close(child)
        child.stdout.close.assert_called_once()

    def test_cuda_failure_replays_original_features_once_on_directml(self):
        from fairy.reference_voice import ReferenceVoice

        voice = ReferenceVoice.__new__(ReferenceVoice)
        worker = voice.cuda = mock.Mock()
        worker.render.side_effect = EOFError()
        features = [np.zeros(1, np.float32)] * 8
        voice.run = mock.Mock(side_effect=lambda index, x, *rest: (x + 1, rest[-1] + 1))
        with self.assertLogs("fairy.reference_voice", level="WARNING"):
            result = voice._denoise(features, threading.Event())
        self.assertEqual(result.item(), 20)
        self.assertEqual(voice.run.call_count, 20)
        self.assertIs(voice.run.call_args_list[0].args[1], features[0])
        worker.close.assert_called_once()
        self.assertIsNone(voice.cuda)

    def test_cuda_stop_does_not_retry_or_run_vocoder(self):
        from fairy.reference_voice import ReferenceVoice

        voice = ReferenceVoice.__new__(ReferenceVoice)
        voice.cuda = mock.Mock()
        voice.cuda.render.return_value = None
        voice.run = mock.Mock()
        stop = threading.Event()
        self.assertIsNone(voice._denoise([], stop))
        stop.set()
        self.assertIsNone(voice._denoise([], stop))
        voice.cuda.render.assert_called_once()
        voice.run.assert_not_called()

    def test_cuda_binding_keeps_all_steps_on_device(self):
        from fairy.voice_cuda import denoise

        graph, ort = mock.Mock(), mock.Mock()
        graph.get_inputs.return_value = [mock.Mock() for _ in range(8)]
        graph.get_outputs.return_value = [mock.Mock(), mock.Mock()]
        binding = graph.io_binding.return_value
        latent = mock.Mock()
        binding.get_outputs.return_value = (latent, mock.Mock())
        denoise(ort, graph, [np.zeros(1)] * 7, lambda: False)
        self.assertEqual(graph.run_with_iobinding.call_count, 20)
        self.assertEqual(ort.OrtValue.ortvalue_from_numpy.call_count, 8)
        self.assertEqual(binding.bind_output.call_count, 40)
        latent.numpy.assert_called_once()

    def test_reference_groups_short_sentences_within_limit(self):
        text = "สวัสดีค่ะ! วันนี้มีอะไรให้ช่วยไหมคะ?"
        phrases = voice_audio.reference_phrases(text, "reference_jp")
        self.assertEqual(len(phrases), 1)
        self.assertEqual(len(voice_audio.reference_phrases(text, "reference_en")), 2)
        self.assertTrue(all(len(p) <= thai_speech.MAX_PIECE for p, _ in
                            voice_audio.reference_phrases(text * 6, "reference_jp")))

    def test_reference_uses_each_model_step_without_extrapolation(self):
        from fairy.reference_voice import ReferenceVoice

        voice = ReferenceVoice.__new__(ReferenceVoice)
        voice.recent = OrderedDict()
        voice.lock = threading.Lock()
        voice.audio = np.zeros((1, 1, 24000), np.int16)
        voice.prefix, voice.vocab = "", {}
        voice.phonemes = mock.Mock(return_value="test")
        steps = []

        def run(graph, *args):
            if graph == 0:
                return [np.zeros(1)] * 8
            if graph == 1:
                latent, step = args[0], args[-1]
                self.assertEqual(latent.item(), len(steps))
                steps.append(step.item())
                return latent + 1, step + 1
            self.assertEqual(args[0].item(), 20)
            return [np.ones(2400, np.int16)]

        voice.run = run
        first = voice.render("test", 1.0, threading.Event())
        self.assertIs(voice.render("test", 1.0, threading.Event()), first)
        stop = threading.Event()
        stop.set()
        self.assertIsNone(voice.render("test", 1.0, stop))
        self.assertEqual(steps, list(range(20)))
        steps.clear()
        voice.render("test", 1.1, threading.Event())
        self.assertEqual(steps, list(range(20)))

    def test_japanese_voice_limits_high_notes_without_flattening(self):
        from fairy.reference_voice import RATE, tune

        t = np.arange(RATE) / RATE
        sound = np.concatenate([0.3 * np.sin(2 * np.pi * hz * t) for hz in (250, 410, 250)])
        result = tune(sound, "reference_jp")
        for center, low, high in ((0.5, 245, 255), (1.5, 315, 365), (2.6, 245, 255)):
            start = int((center - 0.2) * RATE)
            segment = result[start:start + int(0.4 * RATE)]
            frequency = np.argmax(abs(np.fft.rfft(segment))) / 0.4
            self.assertTrue(low <= frequency <= high, frequency)

    def test_brief_high_vowel_keeps_low_opening(self):
        from fairy.reference_voice import RATE, tune

        hz = np.repeat([220, 250, 405, 250], [12000, 18000, 2400, 18000])
        audio = 0.25 * np.sin(2 * np.pi * np.cumsum(hz) / RATE)
        out = tune(audio, "reference_jp")

        def frequency(start):
            piece = out[start:start + 1440]
            return np.argmax(abs(np.fft.rfft(piece * np.hanning(len(piece)), RATE)))

        self.assertAlmostEqual(frequency(3000), 220, delta=4)
        # Keep the original rise without stretching this short vowel down to 295 Hz.
        self.assertTrue(335 <= frequency(30800) <= 360)
        self.assertAlmostEqual(frequency(41000), 250, delta=4)

    def test_japanese_voice_softens_vowel_resonance_but_keeps_consonants(self):
        from fairy.reference_voice import soften_vowels

        t = np.arange(24000) / 24000
        body = 0.25 * np.sin(2 * np.pi * 250 * t)
        ring = 0.09 * np.sin(2 * np.pi * 3300 * t)
        before = body + ring
        after = soften_vowels(before)
        amplitudes = abs(np.fft.rfft(after)) / 12000
        self.assertAlmostEqual(amplitudes[250], 0.25, delta=0.005)
        self.assertLess(amplitudes[3300], 0.045)
        self.assertGreater(soften_vowels(ring).std(), 0.98 * ring.std())
        self.assertEqual(len(after), len(before))

    def test_digital_japanese_modulates_voice_and_shortens_pauses(self):

        samples = (0.25 * np.sin(2 * np.pi * 278 * np.arange(24000) / 24000)).astype(np.float32)
        with mock.patch.object(voice_audio, "thai_speaker") as speaker:
            speaker.return_value.render.return_value = samples
            stop = threading.Event()
            plain, _, pause = next(voice_audio.reference_audio("สวัสดีค่ะ!", 1, stop, "reference_jp"))
            digital, rate, gap = next(voice_audio.reference_audio("สวัสดีค่ะ!", 1, stop, "reference_jp_digital"))
        self.assertLess(gap, pause)
        self.assertLess(len(digital), len(plain))
        spectrum = np.abs(np.fft.rfft(digital, n=rate))
        self.assertGreater(spectrum[338:348].max(), 0.05 * spectrum.max())

    def test_reference_tones_keep_silence_and_match_voiced_pitch(self):
        from fairy import reference_voice

        time_axis = np.arange(24000) / 24000
        samples = np.sin(2 * np.pi * 240 * time_axis).astype(np.float32)
        for style, (target, *_) in reference_voice.TONES.items():
            with self.subTest(style=style):
                quiet = np.zeros_like(samples)
                np.testing.assert_array_equal(reference_voice.tune(quiet, style), quiet)
                tuned = reference_voice.tune(samples, style)
                self.assertLessEqual(np.max(abs(tuned)), 0.97)
                cycles = np.count_nonzero(np.diff(np.signbit(tuned))) / 2
                self.assertAlmostEqual(cycles * 24000 / len(tuned), target, delta=6)

    def test_reference_speech_stays_local_even_with_saved_online_region(self):
        samples = np.ones(2400, dtype=np.float32)
        stop = threading.Event()
        with (
            mock.patch.object(voice_audio, "thai_speaker") as speaker,
            mock.patch.object(voice_audio, "spoken_audio") as online,
            mock.patch("sounddevice.OutputStream") as stream,
        ):
            speaker.return_value.render.return_value = samples
            self.assertTrue(voice_audio.speak("สวัสดีค่ะ", stop, style="reference", online="test"))
            online.assert_not_called()
            stream.return_value.write.assert_called()
            speaker.return_value.render.assert_called_once_with("สวัสดีค่ะ", 1.0, stop)

    def test_cancelled_reference_does_not_load_graphs(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(voice_audio, "thai_speaker") as speaker:
            self.assertEqual(list(voice_audio.reference_audio("หยุด", 1.0, stop)), [])
            speaker.assert_not_called()


class SoundsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.read = Reader()

    def test_thai_is_read_as_the_voice_learnt_it(self):
        # What TLTK 1.16 with Wayu's own changes gives, which the voice was taught with
        for text, sounds in {
            "วันนี้อากาศดีมากค่ะ": "wan→niː↗ʔaː→kaːt˩diː→maːk↘kʰa↘",
            "ปิดไมโครโฟนก่อน": self.read("ปิดไมโครโฟน") + self.read("ก่อน"),
            "บันทึกไฟล์ไม่สำเร็จค่ะ": "ban→tʰɯk↗faj→maj↘sam↓ret˩kʰa↘",
            "ที่อยู่ดาวน์โหลดไม่อยู่ในรายชื่อที่อนุญาต": "tʰiː↘juː˩daːw→loːt˩maj↘juː˩naj→raːj→cʰɯː↘tʰiː↘ʔa˩nu↗jaːt↘",
            "คำสั่งนี้อาจเปลี่ยนไฟล์หรือเครื่อง": "kʰam→saŋ˩niː↗ʔaːt˩pliːan˩faj→rɯː↓kʰrɯːaŋ↘",
            "วันศุกร์": "wan→suk˩",
            "ขนม": "kʰa˩nom↓",
        }.items():
            with self.subTest(text):
                self.assertEqual(self.read(text), sounds)

    def test_polite_words_are_not_swallowed_by_the_word_before(self):
        okay = self.read("โอเค")
        self.assertEqual(self.read("โอเคค่ะ"), okay + "kʰa↘")
        self.assertEqual(self.read("โอเคนะคะ"), okay + "na↗kʰa↗")
        self.assertEqual(self.read("หน้าจอค่ะ"), self.read("หน้าจอ") + "kʰa↘")
        self.assertTrue(self.read("แอปเดสก์ท็อป").startswith(self.read("แอป") + "deːt"))
        self.assertEqual(self.read("ชนะค่ะ"), "cʰa↗na↗kʰa↘")  # Here นะ belongs to the word

    def test_repeated_and_held_letters(self):
        self.assertEqual(self.read("เด็ก ๆ"), "dek˩dek˩")
        self.assertEqual(self.read("อะไรๆ"), self.read("อะไร") * 2)
        self.assertEqual(self.read("มาาากกก"), self.read("มาก"))
        for odd in ("ๆ", "ฯ", "", "์์", "กขฃฅ", "แย็ะ", "ไไไ", "12 # é", "'", "-"):
            with self.subTest(odd):
                self.assertIsInstance(self.read(odd), str)

    def test_english_words_and_names_no_list_has(self):
        self.assertEqual(self.read("Hello"), "həlˈO")
        self.assertEqual(self.read.word("settings"), "sˈɛTɪŋz")
        self.assertEqual(self.read.word("stopped"), "stˈɑpt")
        self.assertEqual(self.read.word("running"), "ɹˈʌnɪŋ")
        self.assertEqual(self.read.word("deadlock"), self.read.word("dead") + self.read.word("lock").replace("ˈ", "ˌ"))
        self.assertTrue(self.read.word("genshin"))
        self.assertTrue(self.read.word("xq"))  # Letter by letter
        self.assertEqual(self.read("the apple, the pear"), "ði ˈæpᵊl, ðə pˈɛɹ")

    def test_every_sound_is_one_the_voice_knows(self):
        said = self.read("เปิด Chrome ให้แล้วค่ะ! ต้องการอะไรอีกไหมคะ? Yes, of course.")
        self.assertEqual({c for c in said if c not in self.read.vocab}, set())

    def test_phrases_keep_their_marks_and_languages_together(self):
        text = thai_speech.prepare("เปิด Notepad แล้ว hello ค่ะ! ต่อไป\n" + "ยาวมาก " * 30)
        phrases = thai_speech.phrases(text)
        self.assertEqual(phrases[0], ("เปิด โน้ตแพด แล้ว hello ค่ะ!", thai_speech.PAUSES["!"]))
        self.assertEqual(phrases[1], ("ต่อไป", thai_speech.PAUSES["\n"]))
        self.assertTrue(all(len(p) <= thai_speech.MAX_PIECE for p, _ in phrases))
        self.assertEqual(sum(p.count("ยาวมาก") for p, _ in phrases), 30)
        self.assertEqual(thai_speech.phrases("!? \n ."), [])


class WhichVoiceTests(unittest.TestCase):
    def said(self, text, clear, style="natural", wanted=True):
        """(voice, words) for each piece, when the clear voice answers with `clear`."""
        heard = []

        def older(piece, style, speed=1.0):
            heard.append(("older", piece))
            return np.ones(10, np.float32), 22050

        def new(piece, style, speed=1.0):
            audio = clear(piece)
            if audio is not None:
                heard.append(("clear", piece))
            return audio

        with (
            mock.patch.object(voice_audio, "thai_audio", older),
            mock.patch.object(voice_audio, "clear_audio", new),
        ):
            list(voice_audio.local_audio(text, style, 1.0, wanted))
        return heard

    def test_the_clear_voice_reads_when_it_is_here_and_wanted(self):
        sound = (np.ones(10, np.float32), 24000)
        self.assertEqual(self.said("สวัสดีค่ะ", lambda _: sound), [("clear", "สวัสดีค่ะ")])
        self.assertEqual(self.said("สวัสดีค่ะ", lambda _: sound, wanted=False), [("older", "สวัสดีค่ะ")])
        self.assertEqual(self.said("สวัสดีค่ะ", lambda _: sound, style="blip"), [])
        self.assertEqual(self.said("สวัสดีค่ะ", lambda _: None), [("older", "สวัสดีค่ะ")])

    def test_the_older_voice_goes_on_from_where_it_failed(self):
        sound = (np.ones(10, np.float32), 24000)
        heard = self.said("หนึ่ง. สอง. สาม.", lambda piece: sound if "หนึ่ง" in piece else None)
        self.assertEqual(heard, [("clear", "หนึ่ง."), ("older", "สอง"), ("older", "สาม")])

    def test_one_voice_at_a_time_and_a_missing_one_leaves_the_other(self):
        class Other:
            pass

        def missing():
            raise FileNotFoundError

        self.addCleanup(voice_audio.release_thai_speaker)
        first = voice_audio.thai_speaker(Other)
        self.assertIs(voice_audio.thai_speaker(Other), first)
        with mock.patch.object(clear_voice, "ClearVoice", type("Gone", (), {"__init__": lambda s: missing()})):
            self.assertIsNone(voice_audio.clear_audio("สวัสดี", "natural"))
        self.assertIs(voice_audio.thai_speaker(Other), first)
        voice_audio.thai_speaker(type("Third", (), {}))  # Takes its place
        self.assertIsNot(voice_audio.thai_speaker(Other), first)

    def test_the_next_piece_is_made_while_one_is_heard_and_stopping_does_not_wait(self):
        made, go = [], threading.Event()

        def pieces():
            for number in range(3):
                if number == 2:
                    go.wait(5)
                made.append(number)
                yield number

        reading = voice_audio.ahead(pieces())
        self.assertEqual(next(reading), 0)
        until = time.monotonic() + 3
        while len(made) < 2 and time.monotonic() < until:
            time.sleep(0.01)
        self.assertEqual(made, [0, 1])
        self.assertEqual(next(reading), 1)
        began = time.monotonic()
        reading.close()  # The third is still being made
        self.assertLess(time.monotonic() - began, 1)
        go.set()

        def broken():
            yield 1
            raise RuntimeError("voice unavailable")

        with self.assertRaises(RuntimeError):
            list(voice_audio.ahead(broken()))


class GettingItTests(setup.FairyStartTests):
    """The base class's own tests run here again with a reading voice in the catalogue."""

    def setUp(self):
        super().setUp()
        voice = Speech("o/voice", "r2", "CC", (self.host.file("model.pth"), self.host.file("voices/a.pt")))
        object.__setattr__(self.host.catalog, "reading", voice)
        self.downloads.offer = setup.Downloads.offer.__get__(self.downloads)
        self.downloads.reading = setup.Downloads.reading.__get__(self.downloads)

    def test_it_is_fetched_only_after_a_yes(self):
        self.main.confirm = mock.Mock(return_value=False)
        self.downloads.reading()
        self.assertEqual((self.jobs, setup_ai.saved()), ([], {}))
        self.main.confirm.return_value = True
        self.downloads.reading()
        self.assertEqual(setup_ai.saved(), {"reading": True})
        self.assertIsNone(self.run_plan(setup_ai.saved()))
        here = self.library.speech(self.host.catalog.reading)
        self.assertTrue((here / "voices" / "a.pt").is_file())
        with mock.patch("fairy.model_files.load_catalog", lambda: self.host.catalog):
            self.assertEqual(clear_voice.folder(), here)
            (here / "model.pth").write_bytes(b"half")
            self.assertIsNone(clear_voice.folder())


class InTheSettingsTests(app.Base):
    def test_the_choice_is_kept_and_asks_only_when_the_voice_is_not_here(self):
        for here in (None, "somewhere"):
            window = self.ready()
            window.downloads.reading = mock.Mock()
            with mock.patch.object(clear_voice, "folder", return_value=here):
                dialog = VoiceOptions(window.voice)
            self.addCleanup(dialog.close)
            name = window.t("voice_clear")
            clear = next(b for b in dialog.findChildren(Toggle) if b.accessibleName() == name)
            self.assertEqual(clear.isChecked(), here is not None)
            self.assertNotIn("clear", window.voice.speech("สวัสดี"))
            clear.setChecked(not clear.isChecked())
            apply = next(
                b for b in dialog.findChildren(QPushButton) if b.text() == window.t("voice_apply")
            )
            apply.click()
            self.assertEqual(window.downloads.reading.called, here is None)
            self.assertEqual(window.voice.speech("สวัสดี").get("clear"), None if here is None else False)


HERE = Library(OWN_DATA).speech(load_catalog().reading)


@unittest.skipUnless(HERE, "the voice itself is not on this PC")
class LiveTests(unittest.TestCase):
    def test_it_speaks(self):
        with mock.patch.object(clear_voice, "folder", return_value=HERE):
            voice = clear_voice.ClearVoice()
        sound = voice.render("สวัสดีค่ะ")
        self.assertTrue(0.6 < len(sound) / clear_voice.RATE < 3)
        self.assertGreater(float(np.sqrt(np.mean(sound**2))), 0.03)
        self.assertLess(len(voice.render("สวัสดีค่ะ", 1.5)), len(sound))
        self.assertEqual(len(voice.render("#")), 1)  # Nothing to say
        gone = weakref.ref(voice.reader)
        del voice
        gc.collect()
        self.assertIsNone(gone())


if __name__ == "__main__":
    unittest.main()
