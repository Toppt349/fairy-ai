"""Joins the phone's web server to the app. The database and the window are used on their own thread.

A phone message goes to the chat model. A device the user allowed on the PC also gets memories, web
search and opening apps or known websites. Over an encrypted connection a device may also be given
control: its message then runs exactly like typing on the PC. Questions that need a yes on the PC (code
changes, sending data online) stay on the PC.
"""

import ctypes
import queue
import re
import secrets
import shutil
import threading
import time
from dataclasses import replace
from datetime import datetime
from functools import partial

from PySide6.QtCore import QObject, QThread, QTimer, Signal
from PySide6.QtWidgets import QApplication

from . import auto_chart, errorlog, home_iot, ponder, routing, screen_ask, sysfast, window_tools
from . import memory as remembered
from .attachments import MAX_FILES, AttachError
from .attachments import load as load_attachment
from .brevity import limit_for
from .companion import jpeg_bytes
from .context_anchor import with_dropped
from .core import FairyError, Profile, chat_context
from .desktop_control import WEBSITES, DesktopError, execute
from .desktop_control import command as desktop_command
from .local_asr import LocalASR, asr_root
from .persona import clock_note
from .phone_auth import Pairing
from .phone_server import PORT, Busy, PhoneServer, Refused, home_address
from .phone_tls import certificate
from .providers import ChatProvider
from .research import decide
from .worker import ChatWorker, Files, RequestWorker

SHOWN = 50  # Messages the phone is given
IDLE_SECONDS = 30 * 60  # Unused this long, the connection is switched off
UNSAFE = re.compile(r'[<>:"|?*\x00-\x1f]')
# What belongs to the chat open on the PC, swapped out while a controlling phone's message runs
PC_STATE = (
    "conversation",
    "ask_goal",
    "ask_context",
    "code_goal",
    "deck_goal",
    "guessed",
    "attachments",
)
WAIT = 15  # Seconds a request waits for the interface thread
TITLE = "มือถือ"
REMOTE = (*sysfast.MEDIA_KEYS, "lock")  # The buttons of the phone's remote


class PhoneBridge(QObject):
    knock = Signal(object)  # Work a server thread needs done on the interface thread
    changed = Signal()  # Switched on or off, or a device paired

    def __init__(self, main) -> None:
        super().__init__(main)
        self.main = main
        self.pairing = Pairing(main.store.folder / "phone.json")
        self.server: PhoneServer | None = None
        self.worker: RequestWorker | None = None
        self.turn = None  # (conversation, response id, pieces, queue, provider, message)
        self.phone_state: dict = {}  # The phone chat's own unanswered questions
        self.agreed: set[str] = set()  # Online endpoints the user allowed this run
        self.problem = ""
        self.certificate_folder = main.store.folder / "phone-tls"
        self.files_folder = main.store.folder / "phone-files"
        self.pending: dict[str, list] = {}  # Files each phone sent and has not asked about yet
        self.fingerprint = ""
        self.last_used = 0.0
        self.idle = QTimer(self)
        self.idle.timeout.connect(self.close_if_idle)
        self.remote = None  # A message being run like one typed on the PC
        self.sending = False
        self.press = sysfast.press_media
        self.lock_pc = lambda: ctypes.windll.user32.LockWorkStation()
        # shortcut: the phone has its own speech engine (~1 GB of RAM while in use), not the PC microphone's
        self.find_ear = lambda: LocalASR.installed(asr_root())
        self.ear = None
        self.hearing = threading.Lock()
        self.watch = QTimer(self)
        self.watch.timeout.connect(self.follow)
        self.knock.connect(self.run_job)

    # -- switching -----------------------------------------------------------------------------

    def start(
        self, host: str | None = None, port: int = PORT, secure: bool | None = None
    ) -> str | None:
        """Switch on; the address to type on the phone, or None (then `problem` may say why)."""
        self.problem = ""
        if self.server is not None:
            return self.server.address
        main, profile = self.main, self.main.profile
        if profile.model and not profile.local:
            if not main.confirm(
                main.t("phone_online_title"),
                main.t("phone_online_body", endpoint=profile.endpoint),
                main.t("allow"),
            ):
                return None
            self.agreed.add(profile.endpoint)
        host = host or home_address()
        if host is None:
            self.problem = "phone_no_network"
            return None
        made = None if secure is False else certificate(self.certificate_folder, host)
        if secure and made is None:
            self.problem = "phone_cannot_encrypt"
            return None
        self.fingerprint = made.fingerprint if made else ""
        try:
            self.server = PhoneServer(
                self.pairing, self, host, port, made.context if made else None
            )
        except OSError:
            self.problem = "phone_cannot_listen"
            return None
        shutil.rmtree(self.files_folder, ignore_errors=True)
        self.server.start()
        self.last_used = time.monotonic()
        self.idle.start(60_000)
        self.changed.emit()
        return self.server.address

    def stop(self) -> None:
        server, self.server = self.server, None
        self.idle.stop()
        self.pending.clear()
        shutil.rmtree(self.files_folder, ignore_errors=True)  # What phones sent does not stay
        self.pairing.cancel_code()
        self.cancel()
        ear, self.ear = self.ear, None
        if ear is not None:
            ear.close()
        if server is not None:
            server.stop()
            self.changed.emit()

    @property
    def busy(self) -> bool:
        """The model or the app is working for the phone, so the PC waits."""
        return not self.sending and (self.worker is not None or self.remote is not None)

    def may_control(self, device: str) -> bool:
        server = self.server
        return server is not None and server.secure and self.pairing.may_control(device)

    def allow_control(self, device: str, allowed: bool) -> None:
        self.pairing.allow_control(device, allowed)
        self.changed.emit()

    def controlled(self) -> bool:
        return any(self.may_control(d.id) for d in self.pairing.devices())

    def close_if_idle(self) -> None:
        if self.server and not self.busy and time.monotonic() - self.last_used > IDLE_SECONDS:
            self.stop()

    # -- called from the server's threads ------------------------------------------------------

    def on_main(self, work):
        if QThread.currentThread() is self.thread():
            return work()
        job = {"work": work, "done": threading.Event()}
        self.knock.emit(job)
        if not job["done"].wait(WAIT):
            job["work"] = None  # Too late: it must not run after the phone gave up
            raise Refused(self.main.t("phone_no_answer"))
        if "error" in job:
            raise job["error"]
        return job["result"]

    def run_job(self, job) -> None:
        if job["work"] is None:
            return
        try:
            job["result"] = job["work"]()
        except Exception as error:  # noqa: BLE001 - raised again on the asking thread
            job["error"] = error
        job["done"].set()

    def status(self, device: str) -> dict:
        return self.on_main(lambda: self.read_status(device))

    def ask(self, text: str, device: str):
        pieces: queue.Queue = queue.Queue()
        self.on_main(lambda: self.begin(text, device, pieces))
        while True:
            try:
                piece = pieces.get(timeout=0.5)
            except queue.Empty:
                if self.server is None:
                    return
                continue
            if piece is None:
                return
            if isinstance(piece, Refused):
                raise piece
            yield piece

    def stop_answer(self) -> None:
        self.on_main(self.cancel)

    def screen(self, device: str) -> bytes:
        return self.on_main(lambda: self.picture(device))

    def new_chat(self) -> None:
        self.on_main(self.forget_chat)

    def attach(self, device: str, name: str, data: bytes) -> list[str]:
        return self.on_main(lambda: self.take_file(device, name, data))

    def drop_files(self, device: str) -> None:
        self.on_main(lambda: self.pending.pop(device, None))

    def button(self, device: str, action: str) -> None:
        self.on_main(lambda: self.press_button(device, action))

    def clip(self, device: str, text: str) -> None:
        self.on_main(lambda: self.to_clipboard(device, text))

    def hear(self, device: str, sound: bytes) -> str:
        """What was said, worked out on this PC. Slow, so it stays on the server's thread."""
        t = self.main.t
        if not self.hearing.acquire(blocking=False):
            raise Busy
        try:
            self.last_used = time.monotonic()
            self.ear = self.ear or self.find_ear()
            if self.ear is None:
                raise Refused(t("phone_no_ear"))
            return self.ear.transcribe(sound)
        except Refused:
            raise
        except Exception as error:  # noqa: BLE001 - the engine can fail in many ways
            errorlog.note(error)
            if self.ear is not None:
                self.ear.close()  # The next recording starts it again
            raise Refused(t("phone_hear_failed")) from None
        finally:
            self.hearing.release()

    # -- on the interface thread ---------------------------------------------------------------

    def press_button(self, device: str, action: str) -> None:
        """Music and volume for a device allowed tools; locking the PC only for one that controls it."""
        control = self.may_control(device)
        allowed = control if action == "lock" else control or self.pairing.may_open(device)
        if action not in REMOTE or not allowed:
            raise Refused(self.main.t("phone_not_allowed"))
        self.last_used = time.monotonic()
        if action == "lock":
            self.lock_pc()
        else:
            self.press(action)

    def to_clipboard(self, device: str, text: str) -> None:
        if not self.may_control(device):
            raise Refused(self.main.t("phone_only_open"))
        self.last_used = time.monotonic()
        QApplication.clipboard().setText(text)
        self.main.island.say_notice(self.main.t("phone_clip_got"))


    def conversation(self) -> int | None:
        saved = self.main.store.preference("phone_conversation", "")
        if saved.isdigit() and any(c.id == int(saved) for c in self.main.store.conversations()):
            return int(saved)
        return None

    def take_file(self, device: str, name: str, data: bytes) -> list[str]:
        """Keep a file from the phone until its next question; returns the names waiting."""
        t = self.main.t
        self.last_used = time.monotonic()
        if not (self.may_control(device) or self.pairing.may_open(device)):
            raise Refused(t("phone_not_allowed"))
        waiting = self.pending.get(device, [])
        if len(waiting) >= MAX_FILES:
            raise Refused(t("attach_limit"))
        # Only the last part of whatever was sent, without characters a file name cannot hold.
        last = name.replace("\\", "/").rsplit("/", 1)[-1]
        safe = UNSAFE.sub("_", last).strip(". ")[-100:] or "file"
        folder = self.files_folder / secrets.token_hex(6)
        try:
            folder.mkdir(parents=True)
            (folder / safe).write_bytes(data)
            item = load_attachment(folder / safe)
        except AttachError as error:
            shutil.rmtree(folder, ignore_errors=True)
            raise Refused(t("attach_" + error.code, name=error.name)) from None
        except OSError:
            raise Refused(t("attach_unreadable", name=safe)) from None
        self.pending[device] = [*waiting, item]
        return [file.name for file in self.pending[device]]

    def picture(self, device: str) -> bytes:
        """The main screen as it is now, for a device that controls the PC. Never saved."""
        if not self.may_control(device):
            raise Refused(self.main.t("phone_only_open"))
        self.last_used = time.monotonic()
        image = screen_ask.grab(QApplication.primaryScreen())
        if image is None:
            raise Refused(self.main.t("phone_no_answer"))
        return jpeg_bytes(image, longest=1280, quality=70)

    def read_status(self, device: str) -> dict:
        self.last_used = time.monotonic()
        chat = self.conversation()
        messages = self.main.store.messages(chat, limit=SHOWN) if chat is not None else []
        main = self.main
        return {
            "busy": self.busy or main.worker is not None or main.deck_worker is not None,
            "model": main.profile.model,
            "tools": self.pairing.may_open(device),
            "control": self.may_control(device),
            "remote": self.may_control(device) or self.pairing.may_open(device),
            "playing": " · ".join(x for x in (main.track.title, main.track.artist) if x) if main.track else "",
            "files": [file.name for file in self.pending.get(device, [])],
            "messages": [{"role": m.role, "text": m.content} for m in messages if m.content],
        }

    def forget_chat(self) -> None:
        if self.worker is not None or self.remote is not None:
            raise Busy
        self.main.store.set_preference("phone_conversation", "")

    def begin(self, text: str, device: str, pieces: queue.Queue) -> None:
        main = self.main
        if (
            self.worker is not None
            or self.remote is not None
            or main.worker is not None
            or main.deck_worker is not None
            or main.voice_window_worker is not None
            or main.capturing
        ):
            raise Busy
        if self.server is None or main.closing:
            raise Refused(main.t("phone_no_answer"))
        self.last_used = time.monotonic()
        if self.may_control(device):
            return self.run_like_the_pc(text, pieces, self.pending.pop(device, []))
        allowed = self.pairing.may_open(device)
        files = self.pending.get(device, []) if allowed else []
        try:
            if files:
                self.chat(text, allowed, pieces, files)
                self.pending.pop(device, None)
                return
            plan = desktop_command(text)
            if plan is not None and plan.action != "maybe":
                if allowed:
                    return self.open_on_pc(text, plan, pieces)
                if plan.opens_app:
                    return self.say_now(text, main.t("phone_not_allowed"), pieces)
            topic = remembered.recall_request(text)
            asked = remembered.command(text)
            recalled = main.recall_reply(topic) if allowed and topic is not None else None
            if recalled is not None or asked or topic is not None and not allowed:
                if not allowed:
                    reply = main.t("phone_not_allowed")
                elif recalled is not None:
                    reply = recalled
                else:
                    reply = main.memory_reply(*asked)
                status = remembered.LOCAL_RECALL if topic is not None else "complete"
                return self.say_now(text, reply, pieces, status)
            self.chat(text, allowed, pieces)
        except FairyError as error:
            raise Refused(main.t.error(error.code)) from None

    # -- full control: the message goes the same way as one typed on the PC -------------------

    def run_like_the_pc(self, text: str, pieces: queue.Queue, files: list) -> None:
        store = self.main.store
        chat = self.conversation()
        if chat is None:
            chat = store.new_conversation(TITLE)
            store.set_preference("phone_conversation", str(chat))
        self.remote = {
            "chat": chat,
            "text": text,
            "files": files,
            "pieces": pieces,
            "before": len(store.messages(chat)),
            "sent": "",
            "quiet": 0,
            "ticks": 0,
            "pc": None,
        }
        # Sending may open a question on the PC, so it must not hold up the waiting request.
        QTimer.singleShot(0, self.send_on_pc)

    def wants_control(self, remote: dict, mine: dict) -> bool:
        """The phone has no mode buttons, so a clear order for the PC, or the answer to one, picks control mode."""
        main, text = self.main, remote["text"]
        if mine.get("ask_goal") or mine.get("guessed"):
            return True
        if remote["files"] or home_iot.request(text) or main.project_request(text):
            return False  # Chat mode's own tools
        setting = main.store.preference
        context = replace(
            main.routing_context(text),
            screen_control_on=True,
            attachments=False,  # Those are the PC's
            browser_on=setting("browser_on", "0") == "1",
            image_on=bool(setting("imagegen_backend", "")),
        )
        route = routing.route(text, context)
        return route.kind == "desktop" and route.detail not in {"maybe", "missing"}

    def send_on_pc(self) -> None:
        remote, main = self.remote, self.main
        if remote is None:
            return
        # The PC's open chat, unanswered questions and attached files are set aside meanwhile.
        remote["pc"] = {name: getattr(main, name) for name in PC_STATE}
        remote["page"] = main.stack.currentIndex()
        self.watch.start(200)
        mine = self.phone_state if self.phone_state.get("chat") == remote["chat"] else {}
        control = self.wants_control(remote, mine)
        if control != main.control_only and not (
            window_tools.live_session_active(main) or main.gemini_live_worker
        ):
            remote["mode"] = main.control_only  # The PC's own choice, put back afterwards
            main.select_input_mode(control)
        for name in PC_STATE:
            setattr(main, name, mine.get(name, [] if name == "attachments" else None))
        main.attachments = list(remote["files"])
        for name in ("ask_goal", "ask_context", "code_goal", "deck_goal"):
            setattr(main, name, getattr(main, name) or "")
        main.conversation = remote["chat"]
        self.sending = True
        try:
            main.render_chat()
            main.send(quick_prompt=remote["text"])
        except Exception as error:  # noqa: BLE001 - the phone must hear that it failed
            errorlog.note(error)
        finally:
            self.sending = False

    def follow(self) -> None:
        """Pass on what the PC is saying, and finish once everything it started has ended."""
        remote, main = self.remote, self.main
        if remote is None:
            self.watch.stop()
            return
        if self.sending:
            return
        pieces = remote["pieces"]
        remote["ticks"] += 1
        if remote["ticks"] % 50 == 0:
            pieces.put({})  # Still there
        if main.worker is not None:
            said = main.worker.answer()
            if said.startswith(remote["sent"]) and len(said) > len(remote["sent"]):
                pieces.put(said[len(remote["sent"]) :])
                remote["sent"] = said
        if (
            main.worker is not None
            or main.deck_worker is not None
            or main.voice_window_worker is not None
            or main.capturing
        ):
            remote["quiet"] = 0
            return
        remote["quiet"] += 1
        if remote["quiet"] < 4:
            return
        final = ""
        try:
            later = main.store.messages(remote["chat"])[remote["before"] :]
            final = "\n\n".join(m.content for m in later if m.role == "assistant" and m.content)
        except FairyError as error:
            errorlog.note(error)
        final = final or main.status.text() or main.t("phone_no_answer")
        if final != remote["sent"]:
            pieces.put({"text": final})
        try:
            self.give_back()
        except Exception as error:  # noqa: BLE001 - the phone must still get its answer
            errorlog.note(error)
        finally:
            pieces.put(None)

    def give_back(self) -> None:
        remote, self.remote = self.remote, None
        self.watch.stop()
        main = self.main
        if remote is None or remote["pc"] is None or main.closing:
            return
        self.phone_state = {name: getattr(main, name) for name in PC_STATE}
        self.phone_state["attachments"] = []
        self.phone_state["chat"] = remote["chat"]
        if "mode" in remote:
            main.select_input_mode(remote["mode"])
        for name, value in remote["pc"].items():
            setattr(main, name, value)
        main.island.clear_question()
        main.render_chat()
        main.switch_page(remote["page"])
        main.refresh_history()
        main.refresh_attachments()

    # -- chat and tools without full control ----------------------------------------------------

    def record(self, text: str) -> tuple[int, int, list]:
        """Save the phone's message in its own chat: (chat, reply id, what came before)."""
        store = self.main.store
        chat = self.conversation()
        earlier = store.messages(chat, limit=400) if chat is not None else []
        if chat is None:
            chat = store.new_conversation(TITLE)
            store.set_preference("phone_conversation", str(chat))
        chat, response = store.begin_turn(chat, text)
        return chat, response, earlier

    def say_now(self, text: str, reply: str, pieces: queue.Queue, status="complete") -> None:
        """An answer Fairy gives herself, with no model."""
        chat, response, _ = self.record(text)
        self.main.store.finish_turn(response, reply, status)
        pieces.put(reply)
        pieces.put(None)
        self.show(chat)

    def open_on_pc(self, text: str, plan, pieces: queue.Queue) -> None:
        main = self.main
        known = plan.action == "launch" and plan.opens_app
        if plan.action == "website":  # Only sites Fairy knows by name, never any address sent in
            known = (plan.target, plan.value) in WEBSITES.values()
        if not known:
            return self.say_now(text, main.t("phone_only_open"), pieces)
        preference = main.store.preference
        if preference("desktop_control") != "1" and preference("desktop_launch") != "1":
            return self.say_now(text, main.t("desktop_disabled"), pieces)
        if plan.uses_browser and preference("web_mode", "auto") == "offline":
            return self.say_now(text, main.t("desktop_offline_browser"), pieces)
        chat, response, _ = self.record(text)

        async def work():
            try:
                key, value = await execute(plan, lambda *_: None)
            except DesktopError as error:
                return main.t(error.reason, value=error.value)
            return main.t(key, value="" if isinstance(value, bytes) else value)

        main.island.say_notice(main.t("phone_opening", name=plan.target))
        self.turn = (chat, response, [], pieces, None, text)
        self.start_worker(RequestWorker(work(), self))

    def chat(self, text: str, allowed: bool, pieces: queue.Queue, files=()) -> None:
        main = self.main
        if not main.profile.model:
            raise Refused(main.t("phone_no_model"))
        profile = Profile.checked(main.profile.provider, main.profile.endpoint, main.profile.model)
        mode = main.store.preference("web_mode", "auto")
        if not profile.local:
            if mode == "offline":
                raise Refused(main.t("web_local_only"))
            if profile.endpoint not in self.agreed:
                raise Refused(main.t("phone_confirm_on_pc"))
        images = tuple(f for f in files if f.kind == "image")
        documents = tuple(f for f in files if f.deferred and f.kind != "image")
        if (
            files
            and not profile.local
            and not (len(images) == len(files) and main.images_sent_freely(profile))
        ):
            raise Refused(main.t("phone_files_online"))
        api = ChatProvider(
            profile,
            main.credentials.read(profile),
            persona=main.talking_to(profile) if allowed else main.persona,
            desktop_context=clock_note(),
            memory_context=main.memory_context(text, profile) if allowed else "",
        )
        api.effort = main.store.preference("think_effort", "")
        api.ponders = profile.local and ponder.wanted(text, api.effort)
        research = None
        decision = decide(text, mode)
        if allowed and decision != "skip" and main.store.preference("web_consent", "0") == "1":
            research = main.research_for(decision, mode)
        prompt = text + "".join(file.block for file in files)  # Small text files go inline
        chat, response, earlier = self.record(prompt)
        main.remember_pictures(chat, prompt, files)
        said: list[str] = []
        attached = Files(documents, images, main.t, profile.local) if documents or images else None
        worker = ChatWorker(
            api, with_dropped(earlier, chat_context(earlier, prompt), text), self, research=research, files=attached
        )
        worker.question = text
        worker.spare = main.spare_model(profile)
        worker.limit = limit_for(text, main.persona.detail)
        worker.chart = partial(auto_chart.build, text)
        self.turn = (chat, response, said, pieces, api, text)
        worker.delta.connect(self.heard)
        self.start_worker(worker)

    def start_worker(self, worker) -> None:
        self.worker = worker
        worker.outcome.connect(self.done)
        worker.finished.connect(worker.deleteLater)
        worker.start()
        self.main.refresh_history()

    def heard(self, piece: str) -> None:
        if self.turn is not None:
            self.turn[2].append(piece)
            self.turn[3].put(piece)

    def done(self, state: str, result) -> None:
        if self.turn is None:
            return
        chat, response, said, pieces, api, text = self.turn
        worker, self.worker = self.worker, None
        if worker is not None:
            worker.wait()
        self.turn = None
        main = self.main
        sources: tuple = ()
        reply = "".join(said)
        if isinstance(worker, ChatWorker):
            reply = worker.answer()
            sources = worker.sources if state == "complete" else ()
        elif state == "complete":
            reply = result
            pieces.put(reply)
            main.timeline().goal(text)
            main.timeline().result(reply)
        try:
            main.store.finish_turn(response, reply, state, sources=sources)
            if api is not None:
                main.store.record_usage(list(api.calls), response, now=datetime.now().timestamp())
        except FairyError as error:
            errorlog.note(error)
        if state == "error":
            pieces.put(Refused(main.t.error(result)))
        pieces.put(None)
        self.show(chat)

    def show(self, chat: int) -> None:
        main = self.main
        if not main.closing:
            main.refresh_history()
            if main.conversation == chat and main.worker is None:
                main.render_chat()

    def cancel(self) -> None:
        if self.worker is not None:
            self.worker.cancel()
        if self.remote is not None and self.main.worker is not None:
            self.main.stop_response()
