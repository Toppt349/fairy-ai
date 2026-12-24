"""The live assistant's voice can be switched off: it answers in words, and the microphone goes on listening."""

from unittest.mock import MagicMock, patch

from fairy import live_bridge, window_live, window_tools
from tests.test_duplex import DuplexUiWiringTests as Base


class LiveMuteTests(Base):
    def setUp(self):
        super().setUp()
        self.mute = self.window.live_sound
        self.addCleanup(setattr, self.window, "gemini_live_worker", None)

    def live(self):
        self.assertTrue(window_tools.toggle_live_session(self.window, start_mic=False))

    def test_the_button_is_there_only_in_a_live_session_and_the_choice_is_kept(self):
        self.assertTrue(self.mute.isHidden())
        self.live()
        self.assertFalse(self.mute.isHidden())
        self.assertEqual(self.mute.text(), "ปิดเสียง")
        self.mute.click()
        self.assertEqual(self.mute.text(), "เปิดเสียง")
        self.assertTrue(window_tools.live_muted(self.window))
        window_tools.toggle_live_session(self.window)
        self.assertTrue(self.mute.isHidden())
        self.assertFalse(window_tools.live_muted(self.window))  # Other answers are read out as before
        self.live()
        self.assertTrue(window_tools.live_muted(self.window))
        self.mute.click()
        self.assertFalse(window_tools.live_muted(self.window))

    def test_the_local_voice_stops_at_once_and_listening_goes_on(self):
        self.live()
        voice = self.window.voice
        voice.process, voice.armed, voice.voice_turn = MagicMock(), True, True
        try:
            with patch.object(voice, "write") as write:
                self.assertTrue(voice.should_speak_reply())
                self.mute.click()
                write.assert_called_once_with("stop_speaking")
                write.reset_mock()
                voice.stream_delta("ประโยคแรกค่ะ ประโยคที่สองค่ะ ")
                voice.turn_result = "คำตอบ"
                voice.finished()
                write.assert_called_once_with("listen")
                write.reset_mock()
                voice.reply("รับทราบค่ะ")
                write.assert_called_once_with("arm")
        finally:
            voice.process, voice.armed = None, False

    def test_what_the_cloud_voice_says_is_written_whole_from_the_middle_of_a_sentence_on(self):
        self.live()
        window, island = self.window, self.window.island
        island.show()
        worker = window.gemini_live_worker = MagicMock()
        window_live.on_gemini_live_delta(window, "สวัสดีค่ะ ")
        self.assertEqual(island.reply.toPlainText(), "")
        self.mute.click()
        worker.set_silent.assert_called_once_with(True)
        self.assertTrue(island.expanded)
        window_live.on_gemini_live_delta(window, "ยาวมาก" * 60)
        window_live.on_gemini_live_turn_done(window)
        shown = island.reply.toPlainText().replace("\u200b", "").replace("\u2060", "")
        self.assertIn("สวัสดีค่ะ", shown)
        self.assertEqual(shown.count("ยาวมาก"), 60)
        self.assertEqual(island.reply_timer.interval(), 15_000)  # Longer than a short answer; a pointer keeps it open
        self.assertEqual(window._gemini_live_buf, [])
        self.mute.click()
        worker.set_silent.assert_called_with(False)

    def test_the_cloud_worker_drops_the_sound_it_still_had_to_play(self):
        worker = live_bridge.GeminiLiveWorker("k", "")
        worker._audio_io = MagicMock()
        worker.set_silent(True)
        worker._audio_io.flush_output.assert_called_once()
        self.assertTrue(worker.silent)
        worker.set_silent(False)
        worker._audio_io.flush_output.assert_called_once()
        self.assertFalse(worker.silent)


for name in [n for n in dir(Base) if n.startswith("test_")]:
    setattr(LiveMuteTests, name, None)
del Base