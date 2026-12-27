"""Native controls for the optional, isolated microphone process."""

import asyncio
import json
import sys
import threading
from contextlib import suppress
from pathlib import Path
from time import monotonic

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from . import (
    clear_voice,
    control_model,
    copilot_guide,
    copilot_overlay,
    displays,
    online_voice,
    routing,
    screen_ask,
    voice_fx,
)
from .apps import App, installed, open_ahead
from .core import CONVERSATION_WINDOW, LISTEN_WINDOW, FairyError
from .desktop_control import LOG, Command, early_launch
from .duplex import SentenceStream
from .freefall import loose
from .material import style_titlebar
from .reply_sound import play_wake_sound
from .voice_audio import can_hear
from .widgets import Fold, Select, Toggle, button, center_labels, dialog_header, scroll_body
from .window_tools import (
    live_control,
    live_muted,
    live_session_active,
    set_speech,
    speaks,
    speaks_typed,
)

# While Fairy works, the name opens a short wait for one command; screen control is held meanwhile.
MIC_RETRIES, MIC_RETRY_MS = 12, 10_000  # A pulled-out microphone is tried again for two minutes
COMMAND_WAIT = 8000  # Milliseconds to start speaking
COMMAND_LIMIT = 40000  # Milliseconds for the words to be spoken and recognised


def launch(proc, *args):
    # A Windows venv python.exe is a redirector. Own the actual interpreter
    # so switching the mic off closes the audio process even during inference.
    executable = sys.executable
    if sys.platform == "win32":
        executable = str(Path(sys._base_executable).with_name("python.exe"))
        env = QProcessEnvironment.systemEnvironment()
        env.insert("__PYVENV_LAUNCHER__", str(Path(sys.executable).with_name("python.exe")))
        proc.setProcessEnvironment(env)
    proc.start(executable, ["-u", "-m", "fairy.voice_worker", *args])


class Voice(QObject):
    made_out = Signal(str, str)  # What was heard, and the order that is meant

    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.process = None
        self.state = "off"
        self.armed = False
        self.read_only = False
        self.start_queue = []
        self.calibration_listener = None
        self.listening_since = 0.0
        self.restart_count = False  # A new request restarts the quiet countdown (listening again)
        self.pressed_at = 0
        self.original = self.preview = None
        self.island_draft = False
        self.called = False  # The talk began with the name, not with the microphone button: what is said is sent
        self.split = ("", "")  # The draft before and after the cursor when a phrase began
        self.target = None  # Another box that takes the words (the Code page), instead of the chat or the island
        self.pending = self.voice_turn = False
        self.turn_result = None
        self.sentence_stream = SentenceStream()
        self.streamed_speech = False
        self.window_target = None
        self.pointed_frame = None
        self.live_submission = False
        self.frame_timer = QTimer(self)
        self.frame_timer.setSingleShot(True)
        self.frame_timer.timeout.connect(self.clear_pointed_frame)
        self.window_endpoint = None
        self.window_turns = []
        self.interrupt = None
        self.commanding = False  # The name was said during work: the next phrase is a command
        self.finish_due = False  # The job ended while that command was being heard
        self.stopped = False  # After "stop", the ending job must not talk over the answer
        self.live_spoken_goal = ""
        self.queue = []  # Requests said in a live session while a job runs
        self.last_order = ""  # The last one carried out, for "อีกที"
        self.opened_early = False  # The phrase being said has opened its app already
        self.loosely = ""  # What the small model is asked about now
        self.own_words = ""  # What Fairy said last: an open microphone hears that too
        self.made_out.connect(self.carry_out)
        self.command_timer = QTimer(self)
        self.command_timer.setSingleShot(True)
        self.command_timer.timeout.connect(self.expire_command)
        self.mic_lost, self.mic_tries = False, 0
        self.mic_timer = QTimer(self, singleShot=True, interval=MIC_RETRY_MS)
        self.mic_timer.timeout.connect(self.retry_mic)

    def retry_mic(self):
        tries = self.mic_tries + 1
        self.start(True)  # Clears the count, like every start the user makes
        self.mic_tries = tries

    def sync(self):
        t = self.main.t
        state_label = t(
            "voice_output_only"
            if self.read_only and self.state == "speaking"
            else "mic_" + self.state
        )
        self.main.mic_status.setText(state_label)
        self.main.mic_status.setChecked(self.state != "off" and not self.read_only)
        self.main.mic_status.setToolTip(t("voice_options"))
        self.main.mic_status.setAccessibleName(t("voice_options") + " · " + state_label)
        # Saying the name works only while the microphone is on.
        self.main.intro.setText(t("intro_voice" if self.state == "armed" else "intro"))
        self.main.talk.setAccessibleName(t("voice_talk"))
        self.main.talk.setToolTip(f"{t('voice_talk')} · {t('voice_hold')}")
        self.main.island.sync()
        code_page = getattr(self.main, "code_page", None)
        if code_page is not None:
            code_page.sync_mic()

    def window(self):
        """Seconds of quiet allowed while listening: a minute when continuing is on, else a short wait."""
        on = self.main.store.preference("voice_follow", "1") == "1"
        return CONVERSATION_WINDOW if on else LISTEN_WINDOW

    def seconds_left(self):
        """Seconds of the short window left for the request after the name, or None."""
        if self.state != "listening" or not self.armed or getattr(self.main, "_live_session_active", False):
            return None
        return max(0, self.window() - int(monotonic() - self.listening_since))

    def set_state(self, state):
        if state == "listening" and (self.state != "listening" or self.restart_count):
            self.listening_since = monotonic()
            self.restart_count = False
        self.state = state
        self.sync()
        if page := getattr(self.main, "minecraft_page", None):
            page.voice_state(state)
        if state in ("listening", "speaking"):
            self.main.island.eye.start_motion()
            self.main.hero.eye.start_motion()

    def speech(self, text):
        """What the voice process is given to say: the words and the chosen voice style."""
        self.own_words = (self.own_words + text)[-600:]
        store = self.main.store
        try:
            speed = float(store.preference("voice_speed", "1.0"))
        except ValueError:
            speed = 1.0
        speed = getattr(self.main, "mood_pace", lambda value: value)(
            speed
        )  # A little slower when sleepy
        spoken = {"text": text, "style": store.preference("voice_style", "natural"), "speed": speed}
        if region := self.online_region():
            spoken["online"] = region
        if store.preference("voice_clear", "1") == "0":
            spoken["clear"] = False
        return spoken

    def online_region(self) -> str:
        """The Azure region when the user switched the online voice on, else ""."""
        store = self.main.store
        if store.preference("voice_online") != "1":
            return ""
        return store.preference("voice_online_region", "")

    def say_aloud(self, spoken):
        """Say it now, unless the microphone is busy with the user's own words."""
        if self.process and self.armed:
            if self.state == "armed":
                self.write("speak_reply", spoken)
        elif self.state in ("off", "paused") or self.read_only:
            self.start(False, reply=spoken)

    def write(self, action, value=None):
        if self.process:
            data = (json.dumps([action, value]) + "\n").encode()
            if self.process.state() == QProcess.ProcessState.Starting:
                self.start_queue.append(data)
            else:
                self.process.write(data)

    def duplex_enabled(self) -> bool:
        return self.main.store.preference("voice_duplex", "0") == "1"

    def should_speak_reply(self) -> bool:
        if live_muted(self.main):
            return False
        store = self.main.store
        return (self.voice_turn and store.preference("voice_tts") == "1") or (
            store.preference("voice_read_all") == "1"
        )

    def stream_delta(self, text: str) -> None:
        """Feed streaming LLM text into SentenceStream so TTS starts speaking sentence 1 immediately."""
        if not text or not self.duplex_enabled() or not self.should_speak_reply():
            return
        if not (self.process and self.armed):
            return
        for chunk in self.sentence_stream.feed(text):
            spoken = self.speech(chunk)
            if self.follow_up():
                spoken["then"] = "listen"
            self.write("speak_chunk", spoken)
            self.streamed_speech = True

    def stop_speaking(self) -> None:
        """Immediately halt any active or queued TTS playback."""
        self.sentence_stream.reset()
        self.streamed_speech = False
        if self.process and self.armed:
            self.write("stop_speaking")
        elif self.read_only:
            self.stop()

    def start(self, armed, reply=None):
        if getattr(self.main, "_live_session_cloud", False):
            return
        self.stop()
        if reply is None and not can_hear():
            QTimer.singleShot(0, self.offer_hearing)  # Later: a live session may be half begun
            return
        self.armed = armed
        self.read_only = reply is not None
        self.start_queue.clear()
        self.set_state("speaking" if self.read_only else "starting")
        proc = self.process = QProcess(self)
        options = {
            "armed": armed,
            "device": self.main.store.preference("voice_device", ""),
            "sensitivity": self.main.store.preference("voice_sensitivity", "normal"),
            "window": self.window(),
            "duplex": self.duplex_enabled(),
            "live_session": bool(getattr(self.main, "_live_session_active", False)),
            "fast_endpoint": self.main.store.preference("voice_fast_endpoint", "1") == "1",
            "orders": live_control(self.main),
        }

        def opened():
            if proc is not self.process:
                return
            proc.write((json.dumps(reply if self.read_only else options) + "\n").encode())
            for data in self.start_queue:
                proc.write(data)
            self.start_queue.clear()

        proc.started.connect(opened)
        proc.readyReadStandardOutput.connect(lambda: self.read(proc))
        proc.finished.connect(lambda *_: self.ended(proc))
        proc.errorOccurred.connect(lambda _: self.failed(proc))
        launch(proc, *(["--read"] if self.read_only else []))

    def offer_hearing(self):
        """Instead of a microphone that nothing here understands."""
        if self.main.closing:
            return
        if getattr(self.main, "_live_session_active", False):
            self.main._toggle_live_session()
        self.main.downloads.hearing()

    def read(self, proc):
        while proc.canReadLine():
            raw = bytes(proc.readLine())
            if proc is self.process:
                event, value = json.loads(raw)
                self.handle_event(event, value)

    def failed(self, proc):
        if proc is self.process:
            self.say(self.main.t("voice_device_error"))
            if getattr(self.main, "_live_session_active", False):
                self.mic_lost = self.armed
            self.ended(proc)

    def ended(self, proc):
        if proc is self.process:
            self.read(proc)
            if self.process is proc:
                self.process = None
                self.end_command()
                self.finish_due = False
                self.cancel_draft()
                self.set_state("off")
                if self.mic_lost and self.mic_tries < MIC_RETRIES:
                    self.mic_timer.start()
                elif getattr(self.main, "_live_session_active", False):
                    self.main._toggle_live_session()
                    self.tell("voice_device_error")
                self.mic_lost = False
        proc.deleteLater()

    def stop(self):
        self.pointed_frame = None
        self.mic_timer.stop()
        self.mic_lost, self.mic_tries = False, 0
        proc, self.process = self.process, None
        if proc:
            proc.kill()
            proc.waitForFinished(1500)
        self.end_command()
        self.finish_due = self.stopped = False
        self.queue.clear()
        self.cancel_draft()
        self.pending = self.voice_turn = self.called = False
        self.turn_result = None
        self.sentence_stream.reset()
        self.streamed_speech = False
        self.interrupt = None
        self.clear_window()
        self.set_state("off")

    def change_chat(self):
        if self.process and self.armed:
            self.start(True)
        else:
            self.stop()
        self.island_draft = False

    def say(self, text):
        if self.target is not None:
            self.target.say(text)
        else:
            self.main.status.setText(text)

    def draft_text(self):
        if self.target is not None:
            return self.target.text()
        if self.island_draft:
            return self.main.island.entry.text()
        return self.main.input.toPlainText()

    def write_draft(self, text, caret=None):
        """Put the draft in its box with the text cursor at `caret` (the end when None)."""
        if self.target is not None:
            self.target.set(text, caret)
        elif self.island_draft:
            self.main.island.entry.setText(text)
        else:
            box = self.main.input
            box.setPlainText(text)
            cursor = box.textCursor()
            cursor.setPosition(len(text) if caret is None else min(caret, len(text)))
            box.setTextCursor(cursor)

    def caret_split(self):
        """(text before the cursor, text after it) of the draft, so speech lands where the user clicked."""
        text = self.draft_text()
        box = self.target.page.input if self.target is not None else None if self.island_draft else self.main.input
        if box is None:
            return text, ""
        position = box.textCursor().position()
        return text[:position], text[position:]

    @staticmethod
    def join_speech(before, value, after):
        """The draft with `value` inserted between `before` and `after`; also where the cursor goes."""
        lead = " " if before and value and not before[-1].isspace() else ""
        tail = " " if after and value and not after[0].isspace() else ""
        head = before + lead + value
        return head + tail + after, len(head) + len(tail)

    def cancel_draft(self):
        if self.preview is not None and self.draft_text() == self.preview:
            self.write_draft(self.original, len(self.split[0]) if self.split else None)
        self.original = self.preview = None

    def press(self, *, island=False, target=None):
        if self.main.worker is not None:
            if self.voice_turn and target is None:
                self.interrupt = island
                self.main.stop_response()
            return
        if self.commanding:  # The button means dictation, not a command
            self.end_command()
            self.finish_due = False
        self.pressed_at = monotonic()
        self.called = False
        if target is not self.target:
            self.cancel_draft()
        self.target = target
        if self.process is None or not self.armed:
            self.start(False)
        else:
            self.cancel_draft()
            self.write("listen")
        self.island_draft = island

    def release(self):
        if self.process and monotonic() - self.pressed_at > 0.45:
            self.write("release")

    def end_talk(self):
        """Something like "พอแล้ว": the conversation ends, nothing is typed or sent, Fairy waits for its name."""
        self.clear_pointed_frame()
        self.cancel_draft()
        self.original = self.preview = None
        self.pending = False
        self.clear_window()
        self.restart_count = False
        self.say(self.main.t("voice_end"))
        if getattr(self.main, "_live_session_active", False):
            self.main._toggle_live_session()
        else:
            self.write("arm")

    def begin_command(self):
        """The name during work. Nothing opens, nothing takes focus: the screen may be in use."""
        if self.main.store.preference("wake_sound", "1") == "1":
            play_wake_sound()
        self.main.island.eye.react("wake")
        self.main.hero.eye.react("wake")
        self.commanding = True
        self.main.hold_desktop()
        self.command_timer.start(COMMAND_WAIT)

    def end_command(self):
        self.live_spoken_goal = ""
        self.command_timer.stop()
        if self.commanding:
            self.commanding = False
            self.main.release_desktop()

    def expire_command(self):
        self.end_command()
        if not self.finished_late():
            self.write("arm")

    def finished_late(self):
        """Handle a job that ended while a command was being heard. True when that was done."""
        due, self.finish_due = self.finish_due, False
        if not due or self.main.worker is not None:
            return False
        # A stopped job has nothing to read out and writes nothing: the command still has to answer.
        silent = self.stopped
        self.finished()
        return not silent

    def run_command(self, text):
        main, t = self.main, self.main.t
        kind = routing.busy_command(text)
        answer = ""
        if kind == "stop":
            self.queue.clear()  # Also when the job just ended
        if kind in ("stop", "pause", "resume") and not main.busy():
            answer = t("voice_busy_nothing")
        elif kind == "stop":
            self.stopped = main.worker is not None or main.deck_worker is not None
            main.desktop_held = False  # A job being stopped is not resumed first
            main.stop_response()
            answer = t("voice_busy_stopped")
        elif kind == "status":
            answer = main.status_report()  # Read before the hold is released
        elif kind in ("pause", "resume"):
            done = main.set_desktop_paused(kind == "pause")
            key = f"voice_busy_{kind}d" if done else "voice_busy_no_pause"
            answer = t(key)
        elif not kind and text.strip() and self.live_spoken_goal and main.worker is None:
            old = self.live_spoken_goal
            self.end_command()
            self.finish_due = False
            steer = copilot_overlay.is_steer_request(text)
            correction = copilot_overlay.strip_steer_prefix(text)
            if correction and not steer:  # The job ended while the next request was being said
                self.queue.append(text)
                self.run_next()
            elif correction:
                main.send(quick_prompt="Freefall: " + t("live_correct_goal", old=old, new=correction))
            else:
                self.after_phrase(True)
            return
        elif (
            not kind and text.strip() and getattr(main, "_live_session_active", False)
            and main.worker and main.worker.desktop
            and not (copilot_overlay.is_steer_request(text) or copilot_guide.speed_command(text))
        ):
            self.queue.append(text)
            answer = t("live_queued", text=text[:80])
        elif (
            not kind and text.strip() and getattr(main, "_live_session_active", False)
            and main.worker and main.worker.desktop
        ):
            # Keep the old job held until cancellation. The replacement is submitted
            # by the UI only after the old worker releases the Windows session.
            if not main.send(quick_prompt=text):
                self.end_command()
                return
            if main.worker and main.worker.cancelled:
                main.desktop_held = False
            self.end_command()
            return
        elif not kind:
            answer = t("voice_busy_only")
        self.end_command()
        if answer:
            self.say(answer)
        if self.finished_late():
            return  # The result of the job is what gets read out
        if answer and text.strip():
            self.reply(answer)
        else:
            self.write("arm")

    def reply(self, text, shown=""):
        self.say(shown or text)
        self.main.island.say_notice(shown or text)
        if speaks(self.main):
            self.write("speak_reply", self.speech(text))
        else:
            self.write("arm")

    def switch_speech(self, on):
        """"ปิดเสียงพูด" or "เปิดเสียงพูด" said to her: done at once, nothing is typed or sent."""
        self.cancel_draft()
        self.end_command()
        set_speech(self.main, on, speaks_typed(self.main))
        self.reply(self.main.t("live_unmuted" if on else "speech_off"))

    def run_next(self):
        """Start the next request that was said while a job ran."""
        if not getattr(self.main, "_live_session_active", False):
            self.queue.clear()
        elif self.state == "speaking":  # Starting a job would cut off the last result
            QTimer.singleShot(300, self.run_next)
        elif self.queue and not (self.main.worker or self.main.pending_steer or self.commanding):
            self.submit_live(self.queue.pop(0))

    def submit_live(self, value):
        """Send what was said in a live session. False when it was not taken, or not yet."""
        self.loosely = ""
        if self.last_order and loose.AGAIN.fullmatch(value):
            value = self.last_order
        sent = self.send_live(value)
        if not sent and live_control(self.main) and self.main.worker is None:
            self.make_out(value)
        return sent

    def send_live(self, value, shown="", plan=None):
        self.pending = self.live_submission = True
        try:
            sent = self.main.send(quick_prompt=value, **({"forced_plan": plan} if plan else {}))
        finally:
            self.live_submission = False
        if sent and self.main.worker is not None and self.main.worker.desktop:
            self.last_order = value
            self.reply(self.main.t("live_accepted"), shown)  # An order said aloud could be heard as the next one
        return sent

    def send_beside(self, typed, value):
        """Send what was said after the name. What was typed before stays in its box, not sent."""
        self.write_draft(typed, len(self.split[0]))
        self.live_submission = True
        try:
            sent = self.main.send(quick_prompt=value)
        finally:
            self.live_submission = False
        if not sent:
            self.write_draft(*self.join_speech(self.split[0], value, self.split[1]))

    def make_out(self, heard):
        """Not in the words of an order: the small model on this computer may know what is meant, or that nothing is."""
        if "".join(heard.split()) in "".join(self.own_words.split()):
            return self.run_next()
        self.loosely = heard
        title, program = loose.in_front()
        name = control_model.guide(self.main.store)

        def work():
            order = asyncio.run(loose.order(name, heard, title, program)) if name else ""
            with suppress(RuntimeError):  # Fairy was closed meanwhile
                self.made_out.emit(heard, order)

        threading.Thread(target=work, name="fairy-loose-order", daemon=True).start()

    def carry_out(self, heard, order):
        """The model's answer, unless something else was said or begun since."""
        if heard != self.loosely or not live_control(self.main) or self.main.worker is not None:
            return
        self.loosely = ""
        if not order:
            self.run_next()  # Only talk: it does not hold up what was said after it
        elif order == heard:
            self.send_live(heard, plan=Command("agent", heard))
        else:
            self.send_live(order, self.main.t("live_understood", text=order))

    def open_early(self, heard):
        """Open the app an order begins with while the rest is still being said. The order then finds it open."""
        main, preference = self.main, self.main.store.preference
        if (
            self.opened_early
            or not live_control(main)
            or main.ask_goal  # The words are an answer
            or QApplication.activeModalWidget()
            or preference("desktop_control") != "1"
            or preference("drive_mode", "drive") != "drive"
            or "1" in (preference("plan_preview"), preference("desktop_prompt"))  # She asks before she begins
        ):
            return
        plan = early_launch(heard, installed.get(wait=0))
        if plan and not (plan.uses_browser and preference("web_mode", "auto") == "offline"):
            self.opened_early = True
            open_ahead(App(plan.target, plan.app_id))
            LOG.info("Live order opens %s while it is still being said", plan.target)
            self.say(main.t("live_opening", app=plan.target))

    def clear_pointed_frame(self):
        self.pointed_frame = None
        self.frame_timer.stop()

    def handle_event(self, event, value):
        if event in ("begin", "wake", "error", "standby", "barge_in"):
            self.clear_pointed_frame()
        if event in ("begin", "wake"):
            self.opened_early = False
            self.main.wake_local_model()
        try:
            return self._handle_event(event, value)
        finally:
            if event == "final":
                self.clear_pointed_frame()

    def _handle_event(self, event, value):
        if event == "final" and self.armed and (wish := routing.speech_command(value)) is not None:
            self.switch_speech(wish)
            return
        if (event == "final" and value and getattr(self.main, "_live_session_active", False)
            and (live_command := routing.voice_command(value))):
            if live_command == "end":
                self.end_talk()
            else:
                self.stop_speaking()
                self.end_command()
                self.write("listen")
            return
        if (
            event == "begin" and not self.commanding
            and getattr(self.main, "_live_session_active", False)
            and self.main.worker and self.main.worker.desktop
        ):
            self.commanding = True
            self.live_spoken_goal = str(self.main.worker.desktop[0].target)[:2000]
            self.main.hold_desktop()  # Never cancelled for a sound alone: it may be noise, or the next request
            self.command_timer.start(COMMAND_LIMIT)
            return
        if self.commanding:
            if event == "wake":  # Said again: wait afresh
                self.command_timer.start(COMMAND_WAIT)
                return
            if event == "begin":
                self.command_timer.start(COMMAND_LIMIT)
                return
            if event == "final":
                self.run_command(value)
                return
            if event == "partial" and value:
                self.main.update_copilot_mic("hearing", heard=value)
            if event == "passed" and self.live_spoken_goal:  # Not words after all: the job must not wait for more
                self.end_command()
                self.finished_late()
                return
            if event in ("partial", "standby"):
                return
            if value == "voice_quiet":
                return  # Still waiting: the command can be said again
            if event in ("notice", "error"):
                self.expire_command()
        elif event == "wake" and self.armed and self.main.busy():
            self.begin_command()
            return
        if (self.main.worker or self.main.voice_window_worker) and event in (
            "wake",
            "begin",
            "partial",
            "final",
        ):
            if event == "begin":
                self.main.update_copilot_mic("hearing", heard="")
            elif event == "partial" and value:
                self.main.update_copilot_mic("hearing", heard=f"ได้ยินว่า: {value}")
            elif event == "final":
                job = self.main.worker is not None and self.main.worker.desktop
                live = getattr(self.main, "_live_session_active", False)
                open_talk = self.duplex_enabled() or self.main.store.preference("copilot_mode", "0") == "1"
                if value and job and (live or open_talk and routing.busy_command(value) == "stop"):
                    self.run_command(value)  # It began before the job did: a stop, a correction or the next order all the same
                    return
                if (
                    value
                    and self.main.worker is not None
                    and (
                        copilot_overlay.is_steer_request(value)
                        # The open microphone also hears the room: that may cut in on an answer, not on a job
                        or open_talk and (not job or copilot_guide.speed_command(value))
                    )
                ):
                    self.main.update_copilot_mic("heard", heard=f"✓ {value}")
                    self.stop_speaking()
                    self.main.send(quick_prompt=value)
                if getattr(self.main, "_live_session_active", False):
                    self.write("listen")
            return
        if event == "barge_in":
            self.sentence_stream.reset()
            self.streamed_speech = False
            self.main.island.eye.react("wake")
            self.main.hero.eye.react("wake")
            self.cancel_draft()
            self.say(self.main.t("voice_barge_in"))
            self.main.update_copilot_mic("hearing", heard="กำลังฟังคุณแทรก…")
            return
        if event == "final" and value and self.armed and routing.voice_command(value):
            self.end_talk()
            return
        if event == "state":
            self.mic_tries = 0  # The microphone works
            self.set_state(value)
        elif event == "standby" and self.armed and not self.main.worker:
            # Release native inference libraries and their allocator caches.
            # Keep an editable, already completed voice draft associated with its reply.
            pending = self.pending
            self.start(True)
            self.pending = pending
        elif event == "level":
            lvl = float(value)
            self.main.island.set_level(lvl)
            if self.main.worker is not None:
                self.main.update_copilot_mic(None, level=lvl)
        elif event == "wake":
            if self.main.store.preference("wake_sound", "1") == "1":
                play_wake_sound()
            self.main.island.eye.react("wake")
            self.main.hero.eye.react("wake")
            self.cancel_draft()
            self.called = True
            code_page = getattr(self.main, "code_page", None)
            on_code_page = code_page is not None and self.main.stack.currentWidget() is code_page
            self.target = code_page.dictation if on_code_page else None
            chat_in_view = self.main.chat_on_screen()
            self.island_draft = (
                not on_code_page
                and not chat_in_view
                and self.main.island.isVisible()
                and not self.main.input.toPlainText()
            )
            greeting = self.greeting()
            self.say(greeting)
            page = getattr(self.main, "minecraft_page", None)
            playing = page is not None and page.playing()  # the pill alone shows it is listening
            quiet = live_control(self.main)
            if self.main.island.isVisible() and not chat_in_view and not playing and not quiet:
                self.main.island.expand(True)
            # Speaking the greeting keeps the microphone shut for seconds (the voice loads, then it talks),
            # so it is only done when the user chose it. By default Fairy listens at once, after the chime.
            if (
                speaks(self.main)
                and self.main.store.preference("voice_greet") == "1"
            ):
                self.write("speak", self.speech(greeting))
        elif event == "begin":
            if (
                getattr(self.main, "_live_session_active", False)
                and not getattr(self.main, "control_only", False)  # Control mode takes orders, not questions
                and self.main.profile.local
                and self.window_target is None
                and self.target is None
                and not self.main.attachments
                and self.main.store.preference("screen_auto", "1") == "1"
            ):
                allowed = displays.choice(self.main.store.preference("desktop_displays", "all"))
                frame = screen_ask.grab_pointed(allowed)
                if frame:
                    self.pointed_frame = (self.main.conversation, self.main.profile, *frame)
                    self.frame_timer.start(COMMAND_LIMIT)
            self.original = self.preview = self.draft_text()
            self.split = self.caret_split()  # The next words go where the cursor is, not always at the end
            self.pending = False
        elif (
            event == "final" and value and self.target is None
            and getattr(self.main, "_live_session_active", False)
            and not QApplication.activeModalWidget()
        ):
            # Live speech is a request even when the composer already has a draft,
            # focus changed, or the recognizer did not send a begin event.
            self.cancel_draft()
            if not self.submit_live(value):
                if getattr(self.main, "control_only", False):
                    self.pending = False
                    self.after_phrase(True)
                    return
                draft = self.draft_text()
                self.write_draft(draft + (" " if draft else "") + value)
                self.pending = True
                self.say(self.main.t("voice_review"))
                self.after_phrase(True)
        elif event in ("partial", "final"):
            if event == "partial":
                self.open_early(value)
            if self.original is not None and self.draft_text() == self.preview:
                self.preview, caret = self.join_speech(self.split[0], value, self.split[1])
                self.write_draft(self.preview, caret)
                self.pending = event == "final" and bool(value)
            if event == "final":
                typed = self.original
                auto = (
                    self.pending
                    and self.target is None  # A request to change code is always read first
                    and (self.called or not typed and self.main.store.preference("voice_auto") == "1")
                    and not QApplication.activeModalWidget()
                    and self.main.worker is None
                    and (self.main.profile.model or self.main.model_free_prompt(value))
                )
                self.original = self.preview = None
                if not value:  # Never let a spoken sentence vanish without a word
                    self.tell("voice_unclear")
                elif self.pending and not auto:
                    self.say(self.main.t("voice_review"))
                if auto:
                    if typed:
                        self.send_beside(typed, value)
                    elif self.island_draft:
                        self.main.island.submit()
                    else:
                        self.main.send()
                if self.main.worker is None and not self.main.capturing:
                    self.after_phrase(bool(value))
        elif event == "calibration":
            text = self.calibration_text(value)
            self.main.status.setText(text)
            if self.calibration_listener is not None:
                self.calibration_listener(text)
        elif event in ("notice", "error"):
            if event == "error" and value == "voice_device_error" and not self.read_only:
                self.mic_lost = self.armed
            if value in ("voice_overflow", "voice_long"):
                self.cancel_draft()
            if value == "voice_quiet":
                self.tell(value)
            else:
                self.say(self.main.t(value))

    def tell(self, key):
        """Why nothing was typed, where the user is looking: the status line and the Island."""
        self.say(self.main.t(key))
        if self.target is None:
            self.main.island.say_notice(self.main.t(key))

    def clear_window(self):
        self.window_target = self.window_endpoint = None
        self.window_turns.clear()

    def calibration_text(self, value):
        t = self.main.t
        if "/" in value:
            done, total = value.split("/")
            return t(
                "voice_calibrate_step", done=int(done) + 1 if done != total else total, total=total
            )
        return t("voice_calibrate_" + value)

    def calibrate(self):
        """Teach Fairy how this user says the name. Opens the microphone if it is not open."""
        if self.process is None or not self.armed:
            self.start(True)
        self.write("calibrate")

    def forget_voice(self):
        if self.process is None or not self.armed:
            from .wake_voice import PersonalWake

            PersonalWake.forget()
            self.handle_event("calibration", "cleared")
        else:
            self.write("forget_voice")

    def greeting(self):
        t = self.main.t
        title = self.main.persona.title(t.language)
        return t("voice_greeting_address", title=title) if title else t("voice_greeting")

    def after_phrase(self, spoke=True):
        if self.armed:
            if self.main.store.preference("voice_follow", "1") == "1":
                # Keep the conversation going: something said starts the minute of quiet again, noise does not
                self.restart_count = spoke
                self.write("listen", {} if spoke else {"resume": True})
            else:
                # The request is in. Go back to waiting for the name, not to listening to the room.
                self.write("arm")
        else:
            pending = self.pending
            self.stop()
            self.pending = pending

    def submitted(self, from_input):
        self.voice_turn = self.pending and (
            from_input != self.island_draft or getattr(self, "live_submission", False)
        )
        self.pending = False
        self.original = self.preview = None
        self.sentence_stream.reset()
        self.streamed_speech = False
        if self.process and not self.armed:
            is_voice = self.voice_turn
            self.stop()
            self.voice_turn = is_voice
        elif self.process and not (self.commanding or self.stopped):
            if self.duplex_enabled() and self.main.store.preference("copilot_mode", "0") == "1":
                self.write("listen")  # Stay open for hands-free mid-task Co-Pilot steering
            else:
                self.write("arm")  # Still listening for the name while the answer is made

    def follow_up(self):
        """After a spoken request and its answer, keep listening for a short while without the name."""
        return bool(getattr(self.main, "_live_session_active", False)) or (
            self.voice_turn and self.main.store.preference("voice_follow", "1") == "1"
        )

    def finished(self):
        if self.queue:
            QTimer.singleShot(300, self.run_next)  # By then the voice process has said that it speaks
        if self.interrupt is not None:
            self.end_command()
            self.finish_due = False
            island, self.interrupt = self.interrupt, None
            self.turn_result = None
            self.voice_turn = False
            self.press(island=island)
            return
        if self.commanding:
            self.finish_due = True  # Do not cut the user off; this runs after the command
            return
        if self.stopped:
            self.stopped = self.voice_turn = False
            self.turn_result = None
            if getattr(self.main, "_live_session_active", False) and self.process and self.armed:
                self.write("listen")
            return
        if self.streamed_speech:
            if self.process and self.armed and self.turn_result:
                for tail in self.sentence_stream.flush():
                    spoken = self.speech(tail)
                    if self.follow_up():
                        self.restart_count = True
                        spoken["then"] = "listen"
                    self.write("speak_chunk", spoken)
            self.sentence_stream.reset()
            self.streamed_speech = False
            self.turn_result = None
            self.voice_turn = False
            return
        self.sentence_stream.reset()
        if self.turn_result and self.should_speak_reply():
            if self.process and self.armed:
                spoken = self.speech(self.turn_result)
                if self.follow_up():
                    self.restart_count = True
                    spoken["then"] = (
                        "listen"  # Back to listening after the answer, not to waiting for the name
                    )
                self.write("speak_reply", spoken)
            else:
                self.start(False, reply=self.speech(self.turn_result))
        elif self.process and self.armed:
            self.restart_count = True
            self.write("listen" if self.follow_up() else "arm")
        self.turn_result = None
        self.voice_turn = False

    def options(self):
        self.sync()
        dialog = VoiceOptions(self)
        dialog.exec()
        dialog.deleteLater()


class VoiceOptions(QDialog):
    def showEvent(self, event):
        super().showEvent(event)
        style_titlebar(self, self.colors)

    def __init__(self, voice):
        main = voice.main
        super().__init__(main)
        t, store = main.t, main.store
        self.setWindowTitle(t("voice_options"))
        self.colors = main.colors
        self.motion_enabled = main.motion_enabled
        self.setObjectName("voiceOptions")
        self.setMinimumWidth(480)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        area, body = scroll_body(self, 540, 1000)  # Scrolls on a short or scaled screen
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(area)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)
        layout.addWidget(
            dialog_header(
                "voice",
                t("voice_options"),
                t("voice_privacy"),
                self.colors,
                main.devicePixelRatioF(),
            )
        )
        on = Toggle(t("voice_arm"))
        on.setChecked(bool(voice.process and voice.armed) or getattr(main, "_live_session_cloud", False))
        layout.addWidget(on)
        device, sensitivity = Select(), Select()
        device.setAccessibleName(t("voice_device"))
        sensitivity.setAccessibleName(t("voice_sensitivity"))
        device.addItem(t("voice_default"), "")
        saved = store.preference("voice_device", "")
        if saved:
            device.addItem(saved, saved)
            device.setCurrentIndex(1)
        for key in ("low", "normal", "high"):
            sensitivity.addItem(t("voice_" + key), key)
        sensitivity.setCurrentIndex(
            max(0, sensitivity.findData(store.preference("voice_sensitivity", "normal")))
        )
        self.devices = probe = QProcess(self)

        def available():
            while probe.canReadLine():
                kind, values = json.loads(bytes(probe.readLine()))
                if kind == "devices":
                    for name in values:
                        if device.findData(name) < 0:
                            device.addItem(name, name)

        probe.readyReadStandardOutput.connect(available)
        launch(probe, "--devices")

        def end_probe(*_):
            if probe.state() != QProcess.ProcessState.NotRunning:
                probe.kill()
                probe.waitForFinished(1000)

        self.finished.connect(end_probe)
        style = Select()
        style.setAccessibleName(t("voice_style"))
        for key in ("natural", "calm", "bright", *voice_fx.STYLES):
            style.addItem(t("voice_style_" + key), key)
        style.setCurrentIndex(max(0, style.findData(store.preference("voice_style", "natural"))))
        pace = Select()
        pace.setAccessibleName(t("voice_speed"))
        for number, key in zip(
            (0.7, 0.85, 1.0, 1.2, 1.5), ("slowest", "slow", "normal", "fast", "fastest")
        ):
            pace.addItem(t("voice_speed_" + key), number)
        saved_pace = store.preference("voice_speed", "1.0")
        pace.setCurrentIndex(
            max(
                0,
                pace.findData(
                    float(saved_pace) if saved_pace.replace(".", "", 1).isdigit() else 1.0
                ),
            )
        )
        style_form = QFormLayout()
        hear = button(t("voice_try"))
        hear.clicked.connect(
            lambda: voice.say_aloud(
                {
                    "text": t("voice_try_words"),
                    "style": style.currentData(),
                    "speed": pace.currentData(),
                    "clear": clear.isChecked(),
                    **({"online": region} if (region := voice.online_region()) else {}),
                }
            )
        )
        style_row = QHBoxLayout()
        style_row.addWidget(style, 1)
        style_row.addWidget(hear)
        style_form.addRow(t("voice_style"), style_row)
        style_form.addRow(t("voice_speed"), pace)
        style_form.addRow(t("voice_device"), device)
        style_form.addRow(t("voice_sensitivity"), sensitivity)
        center_labels(style_form)
        auto = Toggle(t("voice_auto"))
        speak = Toggle(t("voice_read"))
        speak_all = Toggle(t("voice_read_all"))
        speak_all.setChecked(speaks_typed(main))
        greet = Toggle(t("voice_greet"))
        follow = Toggle(t("voice_follow"))
        duplex = Toggle(t("voice_duplex"))
        fast_endpoint = Toggle(t("voice_fast_endpoint"))
        fast_endpoint.setChecked(store.preference("voice_fast_endpoint", "1") == "1")
        duck = Toggle(t("voice_duck"))
        auto.setChecked(store.preference("voice_auto") == "1")
        speak.setChecked(speaks(main))
        speak_all.setEnabled(speak.isChecked() and not live_session_active(main))
        speak.toggled.connect(lambda on: speak_all.setEnabled(on and not live_session_active(main)))
        greet.setChecked(store.preference("voice_greet") == "1")
        follow.setChecked(store.preference("voice_follow", "1") == "1")
        duplex.setChecked(store.preference("voice_duplex", "0") == "1")
        duck.setChecked(store.preference("voice_duck", "1") == "1")
        # Her voice first: what is changed most often. The rest is folded away.
        layout.addWidget(speak)
        layout.addWidget(speak_all)
        layout.addLayout(style_form)
        layout.addWidget(follow)
        layout.addWidget(auto)
        more_title, more = QLabel(), QWidget()
        layout.addWidget(more_title)
        layout.addWidget(more)
        layout = QVBoxLayout(more)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        for item in (greet, duplex, fast_endpoint, duck):
            layout.addWidget(item)
        clear = Toggle(t("voice_clear"))
        here = clear_voice.folder() is not None
        clear.setChecked(here and store.preference("voice_clear", "1") == "1")
        layout.addWidget(clear)
        online = Toggle(t("voice_online"))
        online.setChecked(store.preference("voice_online") == "1")
        warning = QLabel(t("voice_online_note") + " " + t("voice_online_try"))
        warning.setWordWrap(True)
        region = QLineEdit(store.preference("voice_online_region", ""))
        region.setPlaceholderText("southeastasia")
        region.setAccessibleName(t("voice_online_region"))
        secret = QLineEdit()
        secret.setEchoMode(QLineEdit.EchoMode.Password)
        secret.setAccessibleName(t("voice_online_key"))
        forget_key = button(t("voice_online_forget"), flat=True)

        def saved_key():
            name = region.text().strip().lower()
            try:
                return bool(name) and bool(main.credentials.read(online_voice.key_slot(name)))
            except FairyError:
                return False

        def show_key():
            have = saved_key()
            secret.setPlaceholderText(t("voice_online_kept") if have else "")
            forget_key.setEnabled(have)

        def drop_key():
            try:
                main.credentials.delete(online_voice.key_slot(region.text().strip().lower()))
            except FairyError as error:
                main.say_error(error)
                return
            store.set_preference("voice_online", "0")
            online.setChecked(False)
            show_key()

        forget_key.clicked.connect(drop_key)
        region.textChanged.connect(show_key)
        show_key()
        fields = QWidget()
        online_form = QFormLayout(fields)
        online_form.setContentsMargins(0, 0, 0, 0)
        online_form.addRow(t("voice_online_region"), region)
        key_row = QHBoxLayout()
        key_row.addWidget(secret, 1)
        key_row.addWidget(forget_key)
        online_form.addRow(t("voice_online_key"), key_row)
        center_labels(online_form)
        layout.addWidget(online)
        layout.addWidget(warning)
        layout.addWidget(fields)
        for part in (warning, fields):  # Out of the way until it is wanted
            part.setVisible(online.isChecked())
            online.toggled.connect(part.setVisible)

        def save_online() -> bool:
            """False keeps the dialog open: the region or key is missing, or the user said no."""
            name = region.text().strip().lower()
            if not online.isChecked():
                store.set_preference("voice_online", "0")
                return True
            if not online_voice.REGION.fullmatch(name) or not (secret.text() or saved_key()):
                warning.setText(t("voice_online_missing"))
                return False
            if store.preference("voice_online") != "1" and not main.confirm(
                t("voice_online"), t("voice_online_note"), t("allow")
            ):
                return False
            if secret.text():
                try:
                    main.credentials.write(online_voice.key_slot(name), secret.text().strip())
                except FairyError:
                    warning.setText(t("voice_online_missing"))
                    return False
            store.set_preference("voice_online_region", name)
            store.set_preference("voice_online", "1")
            return True

        learn = QHBoxLayout()
        teach = button(t("voice_calibrate"))
        forget = button(t("voice_forget"))
        progress = QLabel(t("voice_calibrate_hint"))
        progress.setWordWrap(True)

        def start_teaching():
            voice.calibration_listener = progress.setText
            voice.calibrate()

        def clear_teaching():
            voice.calibration_listener = progress.setText
            voice.forget_voice()

        teach.clicked.connect(start_teaching)
        forget.clicked.connect(clear_teaching)
        self.finished.connect(lambda *_: setattr(voice, "calibration_listener", None))
        learn.addWidget(teach)
        learn.addWidget(forget)
        learn.addStretch()
        layout.addLayout(learn)
        layout.addWidget(progress)
        Fold(more_title, more, t("voice_more"))
        layout = body.layout()
        row = QHBoxLayout()
        row.addStretch()
        cancel = button(t("cancel"))
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        apply = button(t("voice_apply"), primary=True)

        def save():
            if not save_online():
                return
            for key, value in (
                ("device", device.currentData()),
                ("sensitivity", sensitivity.currentData()),
                ("auto", str(int(auto.isChecked()))),
                ("greet", str(int(greet.isChecked()))),
                ("follow", str(int(follow.isChecked()))),
                ("duplex", str(int(duplex.isChecked()))),
                ("fast_endpoint", str(int(fast_endpoint.isChecked()))),
                ("duck", str(int(duck.isChecked()))),
                ("clear", str(int(clear.isChecked() or not here))),
                ("style", style.currentData()),
                ("speed", str(pace.currentData())),
            ):
                store.set_preference("voice_" + key, value)
            set_speech(main, speak.isChecked(), speak_all.isChecked())
            if on.isChecked():
                voice.start(True)
            else:
                if getattr(main, "_live_session_active", False):
                    main._toggle_live_session()
                voice.stop()
            self.accept()
            if clear.isChecked() and not here:
                main.downloads.reading()

        apply.clicked.connect(save)
        row.addWidget(apply)
        layout.addLayout(row)
