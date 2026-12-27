"""One switch for Fairy's voice: on the Island, by voice and first in the settings; and the style of an AI assistant."""

import unittest
from unittest.mock import MagicMock, patch

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QPushButton

from fairy import clear_voice, routing, voice_audio, voice_fx, window_tools
from fairy.model_files import Library, load_catalog
from fairy.thai_sounds import Reader
from fairy.voice_ui import VoiceOptions
from fairy.widgets import Toggle
from tests import OWN_DATA
from tests import test_phone_app as app

HERE = Library(OWN_DATA).speech(load_catalog().reading)


class SwitchTests(app.Base):
    def setUp(self):
        super().setUp()
        self.main = self.window()
        self.island, self.voice, self.store = self.main.island, self.main.voice, self.main.store
        self.addCleanup(setattr, self.voice, "process", None)

    def prefer(self, tts, read_all):
        self.store.set_preference("voice_tts", tts)
        self.store.set_preference("voice_read_all", read_all)
        self.island.sync()

    def saved(self):
        return self.store.preference("voice_tts"), self.store.preference("voice_read_all")

    def armed(self):
        self.voice.process, self.voice.armed = MagicMock(), True
        return patch.object(self.voice, "write")

    def test_the_island_switches_her_voice_off_at_once_and_on_as_it_was(self):
        for button in (self.island.q_speech, self.island.sound):
            self.prefer("0", "1")
            self.assertTrue(self.island.q_speech.isChecked())
            with self.armed() as write:
                button.click()
                write.assert_called_once_with("stop_speaking")
            self.voice.voice_turn = True
            self.assertFalse(self.island.q_speech.isChecked())
            self.assertFalse(self.voice.should_speak_reply())
            self.assertEqual(self.island.sound.accessibleName(), self.main.t("live_sound_on_tip"))
            button.click()
            self.voice.voice_turn = False
            self.assertTrue(self.voice.should_speak_reply())  # Typed questions too, as before
            self.assertEqual(self.island.sound.accessibleName(), self.main.t("live_sound_off_tip"))
        self.prefer("1", "0")
        button.click()
        button.click()
        self.assertEqual(self.saved(), ("1", "0"))

    def test_off_also_ends_an_answer_read_without_the_microphone(self):
        self.prefer("1", "1")
        reader = self.voice.process = MagicMock()
        self.voice.read_only, self.voice.armed = True, False
        self.island.sound.click()
        reader.kill.assert_called_once()
        self.assertEqual(self.voice.state, "off")

    def test_short_answers_are_spoken_whichever_way_speech_was_switched_on(self):
        for tts, read_all, way in (("0", "1", "speak_reply"), ("1", "0", "speak_reply"), ("0", "later", "arm")):
            self.prefer(tts, read_all)
            with self.armed() as write:
                self.voice.reply("รับทราบค่ะ")
            self.assertEqual(write.call_args.args[0], way)

    def test_said_to_her_it_is_done_and_not_sent(self):
        self.prefer("1", "1")
        with self.armed() as write, patch.object(self.main, "send") as send:
            self.voice.handle_event("final", "ปิดเสียงพูดหน่อย")
            self.assertEqual(self.saved(), ("0", "later"))
            self.assertEqual(write.call_args.args[0], "arm")
            self.voice.handle_event("final", "แฟรี่ เปิดเสียงพูด")
            self.assertEqual(self.saved(), ("1", "1"))
            self.assertEqual(write.call_args.args[0], "speak_reply")
            send.assert_not_called()

    def test_in_a_live_session_the_same_switch_is_the_session_s_own(self):
        self.prefer("0", "0")
        self.assertTrue(window_tools.toggle_live_session(self.main, start_mic=False))
        self.assertTrue(self.island.q_speech.isChecked())
        self.island.q_speech.click()
        self.assertTrue(window_tools.live_muted(self.main))
        window_tools.toggle_live_session(self.main)
        self.assertEqual(self.saved(), ("0", "0"))
        self.assertFalse(self.island.q_speech.isChecked())

    def test_the_settings_begin_with_her_voice_and_fold_the_rest(self):
        self.prefer("0", "1")
        with patch("fairy.voice_ui.launch"):
            dialog = VoiceOptions(self.voice)
        self.addCleanup(dialog.deleteLater)
        names = {item.accessibleName(): item for item in dialog.findChildren(Toggle)}
        speak, typed = names[self.main.t("voice_read")], names[self.main.t("voice_read_all")]
        self.assertTrue(speak.isChecked() and typed.isChecked() and typed.isEnabled())
        self.assertFalse(names[self.main.t("voice_duplex")].isVisibleTo(dialog))
        title = next(x for x in dialog.findChildren(QLabel) if x.accessibleName() == self.main.t("voice_more"))
        QTest.mouseClick(title, Qt.MouseButton.LeftButton)
        self.assertTrue(names[self.main.t("voice_duplex")].isVisibleTo(dialog))
        speak.setChecked(False)
        self.assertFalse(typed.isEnabled())
        save = next(x for x in dialog.findChildren(QPushButton) if x.text() == self.main.t("voice_apply"))
        with patch.object(self.voice, "start"), patch.object(self.main.downloads, "reading"):
            save.click()
        self.assertEqual(self.saved(), ("0", "later"))


class WordsTests(unittest.TestCase):
    def test_only_her_own_voice_is_meant(self):
        for text, wish in {
            "ปิดเสียงพูด": False, "ช่วยปิดเสียงพูดหน่อยค่ะ": False, "ปิด เสียง พูด": False, "ปิดเสียงแฟรี่": False,
            "ไม่ต้องพูดออกเสียง": False, "ตอบเป็นข้อความพอ": False, "mute yourself": False,
            "เปิดเสียงพูด": True, "ตอบเป็นเสียงได้ไหม": True, "พูดออกเสียงด้วยเสียง": None, "Speak out loud please": True,
            "ปิดเสียง": None, "เปิดเสียงเพลง": None, "ปิดเสียงพูดในวิดีโอนี้": None, "หยุดพูด": None, "": None,
        }.items():
            self.assertIs(routing.speech_command(text), wish, text)


def rise_and_fall(sound):
    """How far a voice's height spreads, in semitones, read from how it repeats itself 50 times a second."""
    notes = []
    for at in range(0, len(sound) - 1200, 480):
        part = sound[at : at + 1200] * np.hanning(1200)
        again = np.fft.irfft(np.abs(np.fft.rfft(part, 4096)) ** 2)[:200]
        step = 57 + int(np.argmax(again[57:]))  # 120 to 420 Hz
        if np.sqrt((part**2).mean()) > 0.02 and again[step] > 0.45 * again[0]:
            notes.append(12 * np.log2(24000 / step))
    return float(np.std(notes))


class StyleTests(unittest.TestCase):
    def test_the_assistant_s_style_keeps_loudness_and_length(self):
        t = np.arange(24000) / 24000
        voice = (0.2 * np.sin(2 * np.pi * 240 * t)).astype(np.float32)
        out = voice_fx.change("fairy", voice, 24000)
        self.assertEqual(len(out), len(voice))
        self.assertAlmostEqual(float(np.sqrt((out**2).mean() / (voice**2).mean())), 1, 2)
        self.assertGreater(float(abs(out - voice).max()), 0.02)
        for short in (0, 1, 50):  # Nothing to change breaks it
            self.assertEqual(len(voice_fx.change("fairy", voice[:short], 24000)), short)
        self.assertFalse(voice_fx.change("fairy", np.zeros(500, np.float32), 24000).any())

    def test_only_that_style_is_said_more_evenly(self):
        speaker = MagicMock()
        with patch.object(voice_audio, "thai_speaker", return_value=speaker):
            for style in ("fairy", "calm"):
                voice_audio.clear_audio("สวัสดี", style)
        fairy, calm = (call.args[2] for call in speaker.render.call_args_list)
        self.assertLess(fairy[1], 1)
        self.assertEqual(calm, (1.0, 1.0))

    def test_master_is_said_with_its_s(self):
        self.assertIn("maːs↗tɤː↘", Reader()("สวัสดีค่ะมาสเตอร์"))

    @unittest.skipUnless(HERE, "The voice is not on this PC")
    def test_the_voice_itself_rises_and_falls_less(self):
        with patch.object(clear_voice, "folder", return_value=HERE):
            voice = clear_voice.ClearVoice()
        even, usual = (
            rise_and_fall(voice.render("สวัสดีค่ะ หนูพร้อมแล้ว", 1.0, (1.0, reach))) for reach in (0.3, 1.0)
        )
        self.assertLess(even, 0.7 * usual)


if __name__ == "__main__":
    unittest.main()