"""Talking to Fairy while it works: status, hold, stop and the microphone."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch
from uuid import uuid4

from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy.credentials import Credentials
from fairy.storage import Storage
from fairy.window import MainWindow


def fake_worker(desktop=True):
    worker = Mock()
    worker.desktop = Mock() if desktop else None
    worker.desktop_paused = False
    worker.pending = None
    worker.cancelled = False

    def toggle():
        worker.desktop_paused = not worker.desktop_paused

    worker.toggle_desktop_pause.side_effect = toggle
    return worker


class BusyCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        if cls.app.style().name() != "fusion":  # Again would restyle every closed window: 2 s for each
            cls.app.setStyle("Fusion")

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.store = Storage(Path(self.folder.name) / "fairy.sqlite3")
        self.store.set_preference("reply_sound", "0")
        self.store.set_preference("wake_sound", "0")  # Tests must stay silent
        self.store.set_preference("music_island", "0")
        self.addCleanup(self.store.close)
        self.vault = Credentials(f"FairyAI-Test-{uuid4()}")

    def window(self, worker=None):
        window = MainWindow(self.store, self.vault)
        window.show()
        self.addCleanup(window.close)
        QTest.qWait(30)
        window.worker = worker
        self.addCleanup(setattr, window, "worker", None)
        return window


class WindowBusyTests(BusyCase):
    def test_status_comes_from_program_state(self):
        worker = fake_worker()
        window = self.window(worker)
        window.island.set_progress("คลิกปุ่มบันทึก", 3, 12)
        report = window.status_report()
        self.assertIn("คลิกปุ่มบันทึก", report)
        self.assertIn(window.t("status_step", n=3, total=12), report)
        worker.pending = object()
        self.assertIn(window.t("status_approval"), window.status_report())
        window.worker = None
        self.assertEqual(window.status_report(), window.t("voice_busy_nothing"))

    def test_status_of_a_presentation_uses_its_last_step(self):
        window = self.window()
        window.deck_worker = Mock()
        self.addCleanup(setattr, window, "deck_worker", None)
        window.deck_step("deck_plan", "2/8")
        self.assertTrue(window.busy())
        self.assertIn("2/8", window.status_report())

    def test_status_is_never_empty_while_a_job_is_held(self):
        window = self.window(fake_worker())
        window.hold_desktop()
        window.island.state = "desktop_paused"
        self.assertIn(window.t("status_working"), window.status_report())

    def test_hold_resumes_only_what_it_paused(self):
        worker = fake_worker()
        window = self.window(worker)
        window.hold_desktop()
        self.assertTrue(worker.desktop_paused)
        self.assertNotIn(window.t("status_paused"), window.status_report())
        window.release_desktop()
        self.assertFalse(worker.desktop_paused)
        self.assertTrue(window.set_desktop_paused(True))
        window.hold_desktop()
        self.assertIn(window.t("status_paused"), window.status_report())
        window.release_desktop()
        self.assertTrue(worker.desktop_paused)

    def test_a_job_without_screen_control_cannot_be_paused(self):
        worker = fake_worker(desktop=False)
        window = self.window(worker)
        window.hold_desktop()
        self.assertFalse(window.set_desktop_paused(True))
        worker.toggle_desktop_pause.assert_not_called()

    def test_pause_button_takes_over_a_hold(self):
        worker = fake_worker()
        window = self.window(worker)
        window.hold_desktop()
        window.pause_desktop()  # Resume
        window.pause_desktop()  # Pause by hand
        window.release_desktop()
        self.assertTrue(worker.desktop_paused)

    def test_stop_closes_a_modal_approval_as_denied(self):
        worker = fake_worker()
        window = self.window(worker)
        stuck = []

        def rescue():
            if dialog := QApplication.activeModalWidget():
                stuck.append(True)
                dialog.reject()

        guard = QTimer()
        guard.setSingleShot(True)
        guard.timeout.connect(rescue)
        guard.start(3000)
        QTimer.singleShot(50, window.stop_response)
        window.show_approval("command", "t", "d", False)
        guard.stop()
        self.assertEqual(stuck, [])
        worker.cancel.assert_called_once()
        self.assertEqual(worker.answer_approval.call_args, call(False))
        self.assertIsNone(window.approval_dialog)


class LostMicrophoneTests(BusyCase):
    def lose(self, voice):
        voice.process, voice.armed, voice.read_only = Mock(canReadLine=lambda: False), True, False
        voice.handle_event("error", "voice_device_error")
        voice.ended(voice.process)

    def test_a_pulled_out_microphone_is_tried_again_and_stop_ends_the_tries(self):
        voice = self.window().voice
        self.lose(voice)
        self.assertEqual((voice.state, voice.mic_timer.isActive()), ("off", True))
        with patch.object(voice, "start") as start:
            voice.retry_mic()
        start.assert_called_once_with(True)
        self.assertEqual(voice.mic_tries, 1)
        voice.stop()
        self.assertFalse(voice.mic_timer.isActive())

    def test_a_microphone_that_never_comes_back_is_given_up(self):
        voice = self.window().voice
        voice.mic_tries = 12
        self.lose(voice)
        self.assertFalse(voice.mic_timer.isActive())


class ListeningWhileBusyTests(BusyCase):
    def listening(self, worker=None):
        window = self.window(worker or fake_worker())
        voice = window.voice
        voice.process, voice.armed = Mock(), True
        self.addCleanup(setattr, voice, "process", None)
        patcher = patch.object(voice, "write")
        write = patcher.start()
        self.addCleanup(patcher.stop)
        return window, voice, window.worker, write

    def say(self, voice, text):
        voice.handle_event("wake", "")
        voice.handle_event("begin", "")
        voice.handle_event("partial", text)
        voice.handle_event("final", text)

    def test_work_never_pauses_the_microphone(self):
        window, voice, worker, write = self.listening()
        voice.submitted(True)
        write.assert_called_once_with("arm")

    def test_name_during_screen_control_holds_without_opening_anything(self):
        window, voice, worker, write = self.listening()
        voice.handle_event("wake", "")
        self.assertTrue(worker.desktop_paused)
        self.assertTrue(voice.commanding)
        self.assertFalse(window.island.expanded)
        write.assert_not_called()

    def test_status_answers_and_the_job_goes_on(self):
        window, voice, worker, write = self.listening()
        window.island.set_progress("คลิกปุ่มบันทึก", 3, 12)
        self.say(voice, "ถึงไหนแล้ว")
        self.assertFalse(worker.desktop_paused)
        worker.cancel.assert_not_called()
        self.assertEqual(window.input.toPlainText(), "")
        self.assertEqual(window.island.entry.text(), "")
        self.assertIn("คลิกปุ่มบันทึก", window.status.text())
        write.assert_called_once_with("arm")

    def test_the_answer_is_read_aloud_when_reading_is_on(self):
        self.store.set_preference("voice_tts", "1")
        window, voice, worker, write = self.listening()
        self.say(voice, "ถึงไหนแล้ว")
        self.assertEqual(write.call_args.args[0], "speak_reply")

    def test_stop_cancels_and_the_end_of_the_job_does_not_cut_the_answer(self):
        self.store.set_preference("voice_tts", "1")
        window, voice, worker, write = self.listening()
        voice.voice_turn = True
        self.say(voice, "หยุด")
        worker.cancel.assert_called_once()
        self.assertEqual(window.status.text(), window.t("voice_busy_stopped"))
        window.worker = None
        write.reset_mock()
        voice.finished()
        write.assert_not_called()
        self.assertFalse(voice.voice_turn)

    def test_a_second_command_while_a_stopped_job_ends_still_leaves_the_microphone_armed(self):
        for ending in ("final", "timeout"):
            with self.subTest(ending):
                window, voice, worker, write = self.listening()
                self.say(voice, "หยุด")
                voice.handle_event("wake", "")
                window.worker = None
                voice.finished()
                write.reset_mock()
                if ending == "final":
                    voice.handle_event("final", "ถึงไหนแล้ว")
                    self.assertEqual(window.status.text(), window.t("voice_busy_nothing"))
                else:
                    voice.command_timer.timeout.emit()
                write.assert_called_once_with("arm")
                self.assertFalse(voice.stopped)

    def test_pause_stays_and_resume_continues(self):
        window, voice, worker, write = self.listening()
        self.say(voice, "พักก่อน")
        self.assertTrue(worker.desktop_paused)
        self.say(voice, "ถึงไหนแล้ว")
        self.assertTrue(worker.desktop_paused)
        self.say(voice, "ทำต่อ")
        self.assertFalse(worker.desktop_paused)

    def test_other_words_or_silence_resume_the_job(self):
        window, voice, worker, write = self.listening()
        with patch.object(window, "send") as send:
            for text in ("เปิดเพลง", ""):
                with self.subTest(text):
                    self.say(voice, text)
                    self.assertFalse(worker.desktop_paused)
                    self.assertEqual(window.status.text(), window.t("voice_busy_only"))
            send.assert_not_called()
        worker.cancel.assert_not_called()

    def test_timeout_resumes(self):
        window, voice, worker, write = self.listening()
        voice.handle_event("wake", "")
        self.assertEqual(voice.command_timer.interval(), 8000)
        voice.handle_event("begin", "")
        self.assertEqual(voice.command_timer.interval(), 40000)
        voice.command_timer.timeout.emit()
        self.assertFalse(worker.desktop_paused)
        self.assertFalse(voice.commanding)
        write.assert_called_once_with("arm")

    def test_job_ending_mid_command_is_handled_afterwards(self):
        self.store.set_preference("voice_tts", "1")
        window, voice, worker, write = self.listening()
        voice.handle_event("wake", "")
        window.worker = None
        voice.voice_turn, voice.turn_result = True, "ผลงาน"
        voice.finished()
        write.assert_not_called()
        voice.handle_event("final", "ถึงไหนแล้ว")
        self.assertFalse(voice.finish_due)
        write.assert_called_once()
        self.assertEqual(write.call_args.args[1]["text"], "ผลงาน")

    def test_voice_switched_off_mid_command_resumes(self):
        window, voice, worker, write = self.listening()
        voice.handle_event("wake", "")
        proc = voice.process
        proc.canReadLine.return_value = False
        voice.ended(proc)
        self.assertFalse(worker.desktop_paused)
        self.assertFalse(voice.commanding)

    def test_words_that_could_not_be_read_are_said_to_be_unclear(self):
        window, voice, worker, write = self.listening()
        window.worker = None
        voice.handle_event("begin", "")
        voice.handle_event("final", "")
        self.assertEqual(window.status.text(), window.t("voice_unclear"))
        self.assertEqual(window.island.notice, window.t("voice_unclear"))
        voice.handle_event("notice", "voice_quiet")
        self.assertEqual(window.island.notice, window.t("voice_quiet"))

    def test_a_quiet_notice_does_not_end_the_wait_for_a_command(self):
        window, voice, worker, write = self.listening()
        voice.handle_event("wake", "")
        voice.handle_event("notice", "voice_quiet")
        self.assertTrue(voice.commanding)
        self.assertTrue(worker.desktop_paused)

    def test_without_a_wake_speech_during_work_is_still_dropped(self):
        window, voice, worker, write = self.listening()
        voice.handle_event("begin", "")
        voice.handle_event("final", "หยุด")
        worker.cancel.assert_not_called()
        write.assert_not_called()


if __name__ == "__main__":
    unittest.main()
