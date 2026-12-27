"""The voice that sounds like a person: how text becomes its sounds, when it is used, and how it gets here."""

import gc
import threading
import time
import unittest
import weakref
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
