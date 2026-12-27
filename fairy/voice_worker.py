"""Isolated voice process. JSON events on stdout; microphone samples stay in memory."""

import json
import os
import re
import sys
from array import array
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from queue import Empty, Full, Queue
from threading import Event, Thread
from time import monotonic

import httpx

from .core import CONVERSATION_WINDOW, LISTEN_WINDOW
from .duplex import BargeInDetector, OwnVoice, frame_rms, repeats
from .local_asr import LocalASR, asr_root
from .tolerant import mend_heard
from .voice_audio import (
    faint_speech,
    junk_transcript,
    mostly_rumble,
    only_noise,
    plausible_speech,
    prepare_speech_pcm,
)
from .wake_judge import WakeJudge, level
from .wake_voice import SAMPLES_NEEDED, PersonalWake, features

# An order that opens something, with no job heard after the name yet ("แล้วคำ" is first heard as "แล้วค่ะ").
# shortcut: past 24 characters a job without "แล้ว" is taken to have begun, use early_launch's words if that is too coarse
# Never taken for her own voice: a job that goes on is worse than one stopped for nothing
STOPS = re.compile(r"(?:แฟรี่|fairy)?[\s,]*(?:หยุด|ยกเลิก|พัก|ไม่|stop|cancel|pause|no)(?:ก่อน|เลย|ค่ะ|ครับ|นะ|\s)*[.!]?", re.I)
JUST_OPENS = re.compile(r"(?:แฟรี่|fairy)?[\s,]*(?:ช่วย)?\s*(?:เปิด|open\b)(?!เพลง|.*แล้ว(?!ค่ะ|ครับ|$)).{0,24}$", re.I)


def emit(event, value=""):
    print(json.dumps([event, value]), flush=True)


class Conversation:
    def __init__(self, options, notify=emit):
        from .voice_audio import Keyword

        self.notify = notify
        self.armed = options["armed"]
        self.keyword = Keyword(options["sensitivity"]) if self.armed else None
        # The user's own way of saying the name, if they taught it to Fairy.
        self.personal = PersonalWake.load() if self.armed else None
        self.judge = WakeJudge()  # Clear call, close call, said again: see wake_judge.py
        self.samples = []
        self.next_level = 0.0
        # After a spoken greeting the user answers; after a spoken reply Fairy goes back to waiting.
        self.after_speech = "listening"
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.job = None
        self.early_job = None
        self.partial_job = None
        self.generation = 0
        self.model = None
        root = asr_root()
        self.local_asr = LocalASR.installed(root) if root and root.lower() != "off" else None
        self.asr_failures = 0  # In a row; a second one means the engine is broken for now
        self.asr_retry_at = 0.0  # Whisper answers until then; the main engine is tried again after
        self.deadline = 0
        self.audio = bytearray()
        self.interrupt = Event()
        self.playback = Queue()
        self.speech_queue = deque(maxlen=16)
        self.duplex = bool(options.get("duplex", False))
        self.live_session = bool(options.get("live_session"))
        self.fast_endpoint = self.live_session and bool(options.get("fast_endpoint", True))
        self.orders = self.fast_endpoint and bool(options.get("orders"))
        self.barge = BargeInDetector()
        self.own = OwnVoice()
        self.words, self.words_at = "", 0.0  # What Fairy says, and since when
        self.saying, self.cut_at = "", 0.0  # What she was about to say when someone spoke over her, and when that was
        self.leftover = False  # The phrase just heard was over before her own sound had left the room
        self.speaking_since = 0.0
        self.used_stt = False
        self.mode = ""
        self.part_at = 0
        self.checked = 0  # Bytes heard since the last look for the name while Fairy is talking
        # How long the quiet may last while listening for a request before it waits for the name again.
        self.window = min(CONVERSATION_WINDOW, max(5, int(options.get("window", LISTEN_WINDOW))))
        self.session_deadline = 0.0
        self.ambient = (
            0.0  # The room's usual loudness between sounds (16-bit RMS), learned as it listens
        )
        self.unsure = deque()  # The newest blocks: the room, or the beginning of a word
        self.enter("listening" if self.live_session or not self.armed else "armed")

    def enter(self, mode):
        from pocketsphinx import Endpointer

        if self.live_session and mode == "armed":
            mode = "listening"
        self.interrupt.set()
        if mode != "speaking":
            self.speech_queue.clear()
        self.barge.reset()
        self.generation += 1
        self.discard_early()
        if self.partial_job and self.partial_job.cancel():
            self.partial_job = None
        if self.job and self.job.cancel():
            self.job = None
        self.endpoint = (
            Endpointer(window=0.24, ratio=0.625, vad_mode=0)
            if mode in ("armed", "speaking", "calibrating")
            else Endpointer(window=0.30, ratio=0.75, vad_mode=3 if self.armed else 2)
        )
        self.audio.clear()
        self.quiet_frames = 0
        self.part_at = 1.2 if self.fast_endpoint else 2.6
        self.mode = mode
        self.mute_until = 0.0
        self.checked = 0
        # After the name is heard or a greeting is spoken, wait a short while for the request,
        # then go back to waiting for the name instead of listening to the room.
        self.deadline = (
            float("inf") if self.live_session and mode == "listening"
            else monotonic() + (self.window if mode == "listening" and self.armed else 30)
        )
        if mode == "listening" and self.armed:
            self.session_deadline = self.deadline
        self.notify("state", mode)

    def command(self, action, value=None):
        if action == "listen":
            earlier = self.session_deadline
            self.enter("listening")
            if isinstance(value, dict) and value.get("resume") and earlier > monotonic():
                # Nothing real was said: the quiet already spent still counts
                self.deadline = self.session_deadline = earlier
        elif action == "arm":
            self.enter("armed")
        elif action == "calibrate" and self.armed:
            self.enter("calibrating")
            self.samples = []
            self.deadline = monotonic() + 45
            self.notify("calibration", f"0/{SAMPLES_NEEDED}")
        elif action == "forget_voice":
            PersonalWake.forget()
            self.personal = None
            self.notify("calibration", "cleared")
        elif action == "pause":
            self.enter("paused")
        elif action == "release" and self.mode == "listening":
            for _ in range(24):
                if self.mode == "listening":
                    self.feed(bytes(960), partial=False)
            if self.mode == "listening":
                self.finish()
        elif action == "stop_speaking":
            self.speech_queue.clear()
            if self.mode == "speaking":
                self.enter(self.after_speech)
        elif action in ("speak", "speak_reply", "speak_chunk"):
            then = value.get("then") if isinstance(value, dict) else None
            if action == "speak_chunk" and self.mode == "speaking":
                if then == "listen":
                    self.after_speech = "listening"
                self.speech_queue.append(value)
                return
            self.speech_queue.clear()
            self.after_speech = (
                "listening"
                if then == "listen"
                else "armed"
                if action in ("speak_reply", "speak_chunk") and self.armed
                else "listening"
            )
            self.enter("speaking")
            self.speaking_since = monotonic()
            self._start_speech(value)

    def _start_speech(self, value):
        from .voice_audio import speak

        self.interrupt = token = Event()
        words, *how = (
            (
                value.get("text", ""),
                value.get("style", "natural"),
                value.get("speed", 1.0),
                value.get("online", ""),
                value.get("clear", True),
            )
            if isinstance(value, dict)
            else (value,)
        )

        self.words, self.words_at = words, monotonic()

        def play():
            try:
                heard = speak(words, token, *how, played=self.own.played)
                result = "voice_online_failed" if heard is False else "done"
            except Exception:
                result = "voice_tts_error"
            self.playback.put((token, result))

        Thread(target=play, daemon=True).start()

    def tick(self):
        if self.partial_job and self.partial_job.done():
            preview, self.partial_job = self.partial_job, None
            epoch, value = self.heard(preview)
            if epoch == self.generation and value and not junk_transcript(value):
                self.notify("partial", value)
                if self.orders and JUST_OPENS.match(value):
                    self.part_at = 0  # The app can open as soon as its name is known to be whole
        if self.job and self.job.done():
            job, self.job = self.job, None
            epoch, value = self.heard(job)
            if epoch == self.generation:
                self.enter("review")
                # A second look, by the words
                own = self.leftover and not STOPS.fullmatch(value.strip()) and repeats(value, self.saying)
                self.notify("final", "" if own or junk_transcript(value) else value)
        try:
            token, status = self.playback.get_nowait()
        except Empty:
            pass
        else:
            if token is self.interrupt and not token.is_set():
                if status != "done":
                    self.notify("notice", status)
                if self.speech_queue and self.mode == "speaking":
                    self._start_speech(self.speech_queue.popleft())
                else:
                    self.enter(self.after_speech)
                    self.mute_until = monotonic() + (0.45 if self.duplex else 0.7)
        if self.mode == "calibrating" and monotonic() > self.deadline:
            self.notify("calibration", "timeout")
            self.enter("armed")
        if self.mode == "listening" and not self.audio and monotonic() > self.deadline:
            if not self.armed:
                self.notify("notice", "voice_unclear")
            self.enter("armed" if self.armed else "off")
            if self.armed and self.used_stt and not self.live_session:
                self.notify("standby")
        if (
            self.mode in ("armed", "paused")
            and self.job is None
            and self.partial_job is None
            and (self.mode == "paused" or monotonic() > self.deadline)
        ):
            self.model = None

    def heard(self, job):
        """A finished job's words. One failed phrase must not end the voice process; missing files still do."""
        try:
            epoch, words = job.result()
            return epoch, mend_heard(words)
        except (ImportError, FileNotFoundError):
            raise
        except Exception:
            self.notify("notice", "voice_unclear")
            return self.generation, ""

    def decode(self, pcm, generation, partial):
        from .voice_audio import speech_model, transcript

        self.used_stt = True
        if self.local_asr is not None and monotonic() >= self.asr_retry_at:
            try:
                words = self.local_asr.transcribe(pcm, partial)
                self.asr_failures = 0
                return generation, words
            except ValueError:
                pass  # This one phrase went wrong (too long, say); the engine itself is fine
            except (OSError, httpx.HTTPError):
                self.local_asr.close()  # The next phrase starts it again
                self.asr_failures += 1
                if self.asr_failures >= 2:
                    self.asr_retry_at = monotonic() + 60  # shortcut: a fixed minute, not backoff
            if partial:
                return generation, ""  # Only a preview: never worth loading Whisper for
        if self.model is None:
            self.model = speech_model()
        return generation, transcript(self.model, pcm, partial)

    def close(self):
        self.interrupt.set()
        self.executor.shutdown(cancel_futures=True)
        if self.local_asr is not None:
            self.local_asr.close()

    def discard_early(self):
        if self.early_job is not None:
            self.early_job.cancel()
            self.early_job = None

    def feed(self, block, partial=True, at=None):
        if (
            self.mode not in ("armed", "speaking", "listening", "calibrating")
            or monotonic() < self.mute_until
        ):
            return
        if block is None:
            self.enter(self.mode if self.mode != "speaking" else "listening")
            self.notify("notice", "voice_overflow")
            return
        mixed, over = block, self.own.over(block, at or monotonic())
        if self.mode == "speaking" if over is None else over < 0.5 * frame_rms(block):
            block = bytes(len(block))  # Her own voice from the loudspeaker is as good as silence
        self.report_level(block)
        data = self.endpoint.process(block)
        if data or self.endpoint.in_speech:
            self.unsure.clear()
        elif self.mode in ("armed", "listening"):
            self.unsure.append(block)
            if len(self.unsure) > 10:  # The detector looks at 0.3 s: this block did not become speech
                self.learn_room(self.unsure.popleft())
        if data:
            self.discard_early()
            self.quiet_frames = 0
            if not self.audio and self.mode == "listening":
                self.notify("begin")
                if self.local_asr is not None:
                    # Load while the user is still talking. A failed start is retried, then
                    # falls back to Whisper, in decode().
                    self.used_stt = True
                    self.executor.submit(self.local_asr.start)
            self.audio.extend(data)
        duration = len(self.audio) / 32000
        if self.mode in ("armed", "speaking", "calibrating"):
            # Cap memory on continuous background conversation.
            if self.mode == "speaking":
                if self.duplex and over is not None and self.barge.feed(
                    mixed,
                    in_speech=bool(self.endpoint.in_speech or data or self.own.gain is not None),
                    elapsed=monotonic() - self.speaking_since,
                    ambient=self.ambient,
                    loud=over,
                ):
                    onset = self.barge.take_onset()
                    self.cut_off()
                    self.enter("listening")
                    if onset:
                        self.audio.extend(onset)
                    self.notify("barge_in")
                    self.notify("begin")
                    if self.local_asr is not None:
                        self.used_stt = True
                        self.executor.submit(self.local_asr.start)
                    return
                # Fairy is talking, so the room is mostly its own voice and a call arrives in the middle of it.
                # Keep the newest 3.2 s (not the oldest) and look for the name every 0.4 s.
                if len(self.audio) > 104000:
                    del self.audio[:-104000]
                self.checked += len(data or b"")
                if self.interrupted_by_name():
                    return
            elif (
                len(self.audio) > 104000
            ):  # About 3.2 s: room for "hey Fairy" and a few words after it
                del self.audio[104000:]
            if self.mode == "speaking":
                if self.audio and not self.endpoint.in_speech:
                    heard = bytes(self.audio)
                    self.audio.clear()
                    if self.name_heard(heard):
                        self.call_during_speech()
            elif self.audio and not self.endpoint.in_speech:
                heard = bytes(self.audio)
                self.audio.clear()
                if self.mode == "calibrating":
                    self.take_sample(heard)
                else:
                    decision = self.judge.consider(heard, self.keyword, self.personal)
                    if decision.wake:
                        self.enter("listening")
                        self.notify("wake")
                    elif decision.hint:
                        self.notify("notice", "voice_nearmiss")
        elif duration >= 24:
            self.enter("armed" if self.armed else "off")
            self.notify("notice", "voice_long")
        elif self.audio and not self.endpoint.in_speech:
            # A pause before an English technical term is common in Thai.
            # Allow the VAD time to confirm the next onset before committing.
            self.quiet_frames += 1
            # Opensky speech.js: overlap local decoding with the endpoint pause.
            # Only finish() may publish the result; resumed speech discards it.
            if (
                self.live_session and self.quiet_frames == 2 and self.early_job is None
                and len(self.audio) >= 3840
                and not only_noise(self.audio)
                and (not self.armed or plausible_speech(self.audio, self.ambient))
            ):
                cleaned = prepare_speech_pcm(bytes(self.audio), self.ambient)
                self.early_job = self.executor.submit(self.decode, cleaned, self.generation, False)
            if self.quiet_frames >= (8 if self.fast_endpoint else 14):
                if not self.armed and only_noise(self.audio):
                    self.pass_over()  # A breath or a bump before the words must not close the microphone
                else:
                    self.finish()
        elif (
            partial
            and self.local_asr is not None  # A Whisper preview would only make the final text wait
            and self.partial_job is None
            and duration >= self.part_at
        ):
            self.part_at = duration + 2.5
            self.partial_job = self.executor.submit(
                self.decode, bytes(self.audio), self.generation, True
            )

    def name_heard(self, pcm):
        """Only a clear call counts while Fairy talks: no hints, no second chances, so its own voice cannot wake it."""
        return len(pcm) >= 9600 and any(
            level(detector, pcm) == "yes" for detector in (self.keyword, self.personal) if detector
        )

    def interrupted_by_name(self):
        if self.checked < 12800 or len(self.audio) < 9600:
            return False
        self.checked = 0
        if not self.name_heard(bytes(self.audio[-57600:])):  # The newest 1.8 s
            return False
        self.call_during_speech()
        return True

    def call_during_speech(self):
        """The name was called over Fairy's voice: stop talking at once and listen for what comes next."""
        self.cut_off()
        self.enter("listening")  # Setting the interrupt token stops the playback
        self.notify("wake")

    def cut_off(self):
        """Someone speaks over Fairy: remember about where she was, 10 to 25 letters a second after up to 4 s of loading."""
        self.cut_at = monotonic()
        spoken = self.cut_at - self.words_at
        self.saying = self.words[max(0, int(10 * (spoken - 4))) : int(25 * spoken)]
        self.own.forget()

    def learn_room(self, block):
        """Between sounds, follow how loud the room is, so a request has to stand out from it."""
        samples = array("h", block)
        if samples:
            rms = (sum(s * s for s in samples) / len(samples)) ** 0.5
            self.ambient = rms if not self.ambient else 0.97 * self.ambient + 0.03 * min(rms, 3000)

    def report_level(self, block):
        """Tell the island how loud the room is while Fairy is listening for a request."""
        if self.mode != "listening" or monotonic() < self.next_level:
            return
        self.next_level = monotonic() + 0.1
        samples = array("h", block)
        if samples:
            rms = (sum(s * s for s in samples) / len(samples)) ** 0.5
            self.notify("level", round(min(1.0, rms / 5000), 2))

    def take_sample(self, pcm):
        """One spoken sample of the name while the user is teaching it to Fairy."""
        if not 0.25 * 32000 <= len(pcm) <= 2.0 * 32000 or features(pcm) is None:
            self.notify("calibration", "retry")
            return
        self.samples.append(pcm)
        self.notify("calibration", f"{len(self.samples)}/{SAMPLES_NEEDED}")
        if len(self.samples) < SAMPLES_NEEDED:
            return
        learned = PersonalWake.learn(self.samples)
        self.samples = []
        if learned is None:
            self.notify("calibration", "failed")
        else:
            learned.save()
            self.personal = learned
            self.notify("calibration", "done")
        self.enter("armed")

    def pass_over(self):
        """What was heard was nothing: drop it and go on listening."""
        self.discard_early()
        self.audio.clear()
        self.quiet_frames = 0
        self.notify("passed")

    def finish(self):
        pcm = bytes(self.audio)
        self.leftover = monotonic() - 0.03 * self.quiet_frames - self.cut_at < 0.8
        if (
            self.armed
            and self.mode == "listening"
            and len(pcm) >= 3840
            and (mostly_rumble(pcm) or not plausible_speech(pcm, self.ambient))
        ):
            # Wind, a breath, a click, a chair or a quiet sound far away while waiting for a request: ignore it
            # and keep waiting until the window closes, instead of typing it or giving up.
            if faint_speech(pcm) and not mostly_rumble(pcm):
                self.notify("notice", "voice_quiet")
            self.pass_over()
            return
        if len(pcm) < 3840 or only_noise(pcm):
            # Too short, or noise with no one waiting for a request: nothing to type.
            self.enter("review")
            self.notify("final", "")
            return
        self.audio.clear()
        self.mode = "transcribing"
        self.notify("state", self.mode)
        if self.early_job is not None:
            self.job, self.early_job = self.early_job, None
            return
        cleaned = prepare_speech_pcm(pcm, self.ambient)
        if self.partial_job and self.partial_job.cancel():
            self.partial_job = None
        self.job = self.executor.submit(self.decode, cleaned, self.generation, False)


def main():
    session = None
    try:
        from .voice_audio import inputs, open_input

        if "--read" in sys.argv:
            from .voice_audio import speak

            try:
                heard = json.loads(sys.stdin.buffer.readline())
                if isinstance(heard, dict):
                    if (
                        speak(
                            heard.get("text", ""),
                            Event(),
                            heard.get("style", "natural"),
                            heard.get("speed", 1.0),
                            heard.get("online", ""),
                            heard.get("clear", True),
                        )
                        is False
                    ):
                        emit("notice", "voice_online_failed")
                else:
                    speak(heard, Event())
            except Exception:
                emit("notice", "voice_tts_error")
            return
        if "--devices" in sys.argv:
            emit("devices", list(inputs()))
            return
        options = json.loads(sys.stdin.buffer.readline())
        frames = Queue(maxsize=640)  # (when it was heard, the block)
        commands = Queue()
        dropped = Event()

        def capture(block):
            try:
                frames.put_nowait((monotonic(), block))
            except Full:
                dropped.set()

        def receive():
            for line in sys.stdin.buffer:
                commands.put(json.loads(line))
            commands.put(("quit", None))

        with open_input(options["device"], capture) as stream:
            session = Conversation(options)
            input_stopped = False
            Thread(target=receive, daemon=True).start()
            while session.mode != "off":
                try:
                    action, value = commands.get_nowait()
                except Empty:
                    pass
                else:
                    if action == "quit":
                        break
                    # Release must consume already captured speech, but never
                    # replay buffered speaker output or old audio after switching mode.
                    queued = frames.qsize()
                    for _ in range(queued):
                        at, block = frames.get_nowait()
                        if action == "release":
                            session.feed(block, partial=False, at=at)
                    session.command(action, value)
                session.tick()
                if (
                    not session.armed
                    and not input_stopped
                    and session.mode in ("review", "transcribing")
                ):
                    # Release the physical device as soon as a push-to-talk phrase ends.
                    stream.stop()
                    input_stopped = True
                if dropped.is_set():
                    dropped.clear()
                    while not frames.empty():
                        frames.get_nowait()
                    session.feed(None)
                try:
                    at, block = frames.get(timeout=0.09)
                except Empty:
                    if not input_stopped and not stream.active:
                        raise OSError("microphone disconnected")
                    continue
                session.feed(block, partial=frames.qsize() < 6, at=at)
    except (ImportError, FileNotFoundError):
        emit("error", "voice_setup")
    except Exception as exc:
        # Offline cache misses can be OSError subclasses. Never echo audio, prompts or paths.
        code = (
            "voice_setup"
            if "cache" in str(exc).lower() or type(exc).__name__ == "LocalEntryNotFoundError"
            else "voice_device_error"
        )
        emit("error", code)
    finally:
        if session is not None:
            session.close()


if __name__ == "__main__":
    os.environ["HF_HUB_OFFLINE"] = "1"
    main()
