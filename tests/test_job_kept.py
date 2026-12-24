"""A screen job goes on until somebody stops it: talk in the room, a refused message or an old live session do not."""

import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fairy import window_tools
from fairy.desktop_control import LOG, Command
from fairy.freefall import picker
from fairy.worker import ChatWorker
from tests import test_desktop as desktop

LIVE = [name for name, _ in window_tools.LIVE_SESSION_PREFS]


class JobKept(unittest.TestCase):
    setUpClass = classmethod(desktop.DesktopTests.setUpClass.__func__)
    window = desktop.DesktopTests.window

    def setUp(self):
        desktop.DesktopTests.setUp(self)
        desktop.DesktopTests.chat_model(self)
        self.store.set_preference("desktop_control", "1")
        self.store.set_preference("web_mode", "offline")

    def running(self, **settings):
        """A window in Control mode with a job on the screen, and that job."""
        window = self.window()
        for name, value in settings.items():
            self.store.set_preference(name, value)
        window.select_input_mode(True)
        job = MagicMock(desktop=(Command("agent", "กดเล่นเพลง"), window.t), desktop_paused=False, cancelled=False, pending=None)
        window.worker = job
        self.addCleanup(setattr, window, "worker", None)
        self.addCleanup(setattr, window, "pending_steer", None)
        return window, job

    def hear(self, window, words):
        window.voice.handle_event("begin", "")
        window.voice.handle_event("final", words)

    def test_talk_in_the_room_does_not_end_a_job(self):
        window, job = self.running(**dict.fromkeys(LIVE, "1"))
        for words in ("อืม เพลงนี้ดีนะ", "เปิดประตูให้หน่อย", "สถานะ"):
            self.hear(window, words)
        job.cancel.assert_not_called()
        self.assertIsNone(window.pending_steer)

    def test_a_spoken_stop_ends_it_and_a_correction_replaces_it(self):
        window, job = self.running(**dict.fromkeys(LIVE, "1"))
        self.hear(window, "หยุด")
        job.cancel.assert_called_once()
        self.assertIsNone(window.pending_steer)
        job.reset_mock()
        self.hear(window, "เปลี่ยนเป็นเปิด Notepad")
        job.cancel.assert_called_once()
        self.assertEqual(window.pending_steer, "เปิด Notepad")

    def test_the_end_of_a_sentence_begun_before_the_job_waits_its_turn_in_a_live_session(self):
        window, job = self.running()
        window_tools.toggle_live_session(window, start_mic=False)
        window.voice.handle_event("final", "เปิด Paint")
        job.cancel.assert_not_called()
        self.assertEqual(window.voice.queue, ["เปิด Paint"])

    def test_a_message_that_control_mode_refuses_does_not_end_the_job(self):
        window, job = self.running(copilot_mode="1")
        window.input.setPlainText("สวัสดี")
        self.assertFalse(window.send())
        job.cancel.assert_not_called()
        self.assertEqual((window.status.text(), window.prompt()), (window.t("mode_control_refused"), "สวัสดี"))
        for words, then in (("กดค้นหา", "กดค้นหา"), ("หยุด", None), ("คำนวณ 1250 x 12", "คำนวณ 1250 x 12")):
            job.reset_mock()
            window.input.setPlainText(words)
            self.assertTrue(window.send(), words)
            job.cancel.assert_called_once()
            self.assertEqual(window.pending_steer, then)

    def test_what_a_live_session_switched_on_is_put_back_after_fairy_was_closed_during_it(self):
        self.store.set_preference("voice_tts", "1")  # The user's own choice stays
        mine = {name: self.store.preference(name, default) for name, default in window_tools.LIVE_SESSION_PREFS}
        window = self.window()
        window_tools.toggle_live_session(window, start_mic=False)
        self.assertEqual({self.store.preference(name) for name in LIVE}, {"1"})
        window.close()
        self.window()
        self.assertEqual({name: self.store.preference(name) for name in LIVE}, mine)
        self.store.set_preference("voice_auto", "1")  # Chosen afterwards: the next start leaves it alone
        self.window()
        self.assertEqual(self.store.preference("voice_auto"), "1")

    def test_settings_an_older_version_left_on_are_put_back_once(self):
        for name in LIVE:
            self.store.set_preference(name, "1")
        self.window()
        self.assertEqual({name: self.store.preference(name) for name in LIVE}, dict(window_tools.LIVE_SESSION_PREFS))
        for name in LIVE:  # Now it is the user who wants them
            self.store.set_preference(name, "1")
        self.window()
        self.assertEqual({self.store.preference(name) for name in LIVE}, {"1"})

    def test_the_log_says_what_stopped_a_job_but_not_what_was_said(self):
        worker = ChatWorker(None, [], desktop=(Command("agent", "กดเล่นเพลงลับ"), None))
        self.addCleanup(worker.operation.close)

        def stop_button():
            worker.cancel()

        with self.assertLogs(LOG, "INFO") as log:
            stop_button()
            worker.cancel()
        self.assertEqual(len(log.output), 1)
        self.assertIn("stop_button", log.output[0])
        self.assertNotIn("เพลงลับ", log.output[0])

    def test_the_model_that_reads_names_is_loaded_with_the_control_model_and_after_it(self):
        window, loading = self.window(), object()
        local = SimpleNamespace(local=True, provider=desktop.Provider.FAIRY, model="Holo")
        with (
            patch("fairy.window.preload", return_value=loading),
            patch.object(picker, "installed", return_value="Gemma"),
            patch.object(picker, "warm") as warm,
        ):
            window.profile = local
            window.load_local_model()
            warm.assert_not_called()  # The chat has no use for it
            window.control_only = True
            window.load_local_model()
            warm.assert_called_once_with("Gemma", after=loading)


if __name__ == "__main__":
    unittest.main()
