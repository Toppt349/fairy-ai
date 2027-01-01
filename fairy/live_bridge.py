"""Qt thread bridge for Gemini Multimodal Live API (720p screen-change streaming + tool dispatch).

All signals are emitted from the worker thread and MUST be connected to bound QObject slots on
MainWindow. Never logs or surfaces the API key in error strings.
"""

from __future__ import annotations

import asyncio
import os
import re
import threading

from PySide6.QtCore import QThread, Signal

from . import (
    apps,
    ar_screen,
    copilot_overlay,
    desktop_control,
    displays,
    gemini_live,
    live_audio,
    live_stream,
    routing,
    screen_ask,
)
from .agent import RISKY, SECRET, goal_tokens, screen_state
from .freefall import steps, targeting
from .freefall.core.commands import parse_line, quote
from .freefall.core.safety.gate import SafetyGate
from .freefall.drive import PLAY, read_track

ACTS = {"click_screen", "click_control", "type_text", "press_hotkey", "scroll_screen", "drag_screen",
        "open_url", "open_app", "chain_actions"}  # fmt: skip
OBSERVE = "Observe the updated screen before the next action."
WAITING = 10  # Jobs
STOP_WAIT = 0.5  # Seconds
PAUSE_MEDIA = re.compile(r"หยุด\s*(?:เล่น|เพลง|วิดีโอ|วีดีโอ|คลิป|หนัง)")
RUNNING = "The screen task is still running. Wait for its [Fairy] note, or call screen_task with op 'stop'."


class GeminiLiveWorker(QThread):
    ready = Signal()
    text_delta = Signal(str)
    turn_done = Signal()
    overlay_draw = Signal(str, float, float, float, float, float, float, str)
    overlay_found = Signal(object)  # ar_screen.Target: the real control
    overlay_clear = Signal()
    confirm_requested = Signal(str, str)  # action_summary, risk_level
    status_note = Signal(str)
    user_transcript = Signal(str)
    task_requested = Signal(str)  # A job for the Freefall loop; the window answers with task_ended
    task_stop = Signal()
    failed = Signal(str)

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        language: str = "th",
        allow_control: bool = False,
        chat_only: bool = False,
        allowed_displays=None,
        audio_live: bool = True,
        require_audio: bool = False,
        full_access: bool = False,
        mic_device: str = "",
        fps: float = 1.0,
        fps_fn=None,
        playbook_context: str = "",
        check_music: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._api_key = api_key
        self._model = model
        self._language = language
        self._chat_only = chat_only
        self._allow_control = allow_control and not chat_only
        self.allowed_displays = allowed_displays
        self._audio_live = bool(audio_live and live_audio.available())
        self._require_audio = require_audio
        self._full_access = full_access
        self._gate = SafetyGate(platform="windows")
        self._closing = threading.Event()
        self.input_muted = False
        self._mic_device = mic_device
        self._interval = max(0.5, 1.0 / max(0.2, fps))
        self._fps_fn = fps_fn
        self._playbook_context = playbook_context
        self._check_music = check_music
        self._goal = ""  # The request being worked on; empty when it is done
        self._track = None  # What played before it
        self.silent = False  # Its voice is not played; the words are shown
        self._task = False  # The screen agent works: this worker leaves the screen alone
        self._job = ""  # What it works on
        self._queue: list[str] = []  # Jobs given meanwhile
        self._stop_soon = None  # Timer of a heard "หยุด" that may still become "หยุดเพลง"
        self._stopping = False  # A stop came from here: what is asked after it still counts
        self._heard = ""  # The user's words in this turn
        self._calls: dict[str, dict | None] = {}  # Answers by call id, None while it runs
        self._loop: asyncio.AbstractEventLoop | None = None
        self._client: gemini_live.GeminiLiveClient | None = None
        self._audio_io: live_audio.LiveAudioIO | None = None
        self._stop_event: asyncio.Event | None = None
        self._force_frame: asyncio.Event | None = None
        self._frame_target = None
        self._frame_epoch = 0
        self._active_session = None
        self._tool_task = None
        self._setup_ready = None
        self._main_task = None
        self._confirm_event = threading.Event()
        self._confirm_result = False
        self._last_screen_size: tuple[int, int] = (0, 0)

    def resolve_confirmation(self, approved: bool) -> None:
        self._confirm_result = bool(approved)
        self._confirm_event.set()

    def set_input_muted(self, on: bool) -> None:
        self.input_muted = on
        if self._audio_io is not None:
            self._audio_io.set_muted(on)

    def set_silent(self, on: bool) -> None:
        self.silent = on
        if on and (audio := self._audio_io) is not None:
            audio.flush_output()

    def send_text(self, text: str) -> bool:
        clean = (text or "").strip()
        if not clean or self._loop is None or self._client is None or self._closing.is_set():
            return False
        if self._loop.is_running() and self._setup_ready and self._setup_ready.is_set():
            asyncio.run_coroutine_threadsafe(self._ask(clean), self._loop)
            return True
        return False

    async def _ask(self, text):
        await self._begin(text)
        await self._client.send_text(text)

    def task_ended(self, note: str) -> None:
        """From the window: how the job given to the screen agent ended."""
        if self._loop is not None and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(self._report(note), self._loop)

    async def _report(self, note):
        self._task, self._goal = False, ""
        stopping, self._stopping = self._stopping, False
        go_on = self._allow_control and (stopping or note.startswith("The screen task ended"))
        if self._queue and go_on:
            self._start(self._queue.pop(0))
            note += f"\nNow working on the next job: {self._job}"
        elif self._queue:  # The next one may count on this one
            note += f"\nNot started, ask the user whether to go on with: {'; '.join(self._queue)}"
            self._queue.clear()
        if self._force_frame is not None:
            self._force_frame.set()
        if self._client is not None:
            await self._client.send_text(f"[Fairy] {note}")

    def _whole(self, job):
        """The user's own words when they ask for work that goes on to its end, and the model made single presses of it."""
        said = self._goal or self._heard
        return said.strip() if steps.going_on(said) and not steps.going_on(job) else job

    def _start(self, job):
        self._task, self._goal, self._job = True, "", job
        self.task_requested.emit(job)

    def _stop_task(self):
        self._queue.clear()
        self._stopping = self._task
        self.task_stop.emit()

    def _stop_now(self):
        timer, self._stop_soon = self._stop_soon, None
        if timer:
            timer.cancel()
            if self._task:
                self._stop_task()

    async def _begin(self, goal):
        if self._allow_control:
            self._goal = goal
            self._track = await read_track() if self._wants_play() else None

    def _wants_play(self):
        return self._check_music and bool(PLAY.search(self._goal))

    async def _new_music(self):
        """What plays now, if it was not playing when the request came."""
        track = await read_track()
        return track if track and track.playing and track != self._track else None

    async def _fresh_frame(self):
        """Let the screen settle and send it, so that the model answers from what its action did."""
        if self._force_frame is None:
            return
        await asyncio.sleep(0.6)
        self._frame_target = None
        self._force_frame.set()
        for _ in range(25):
            if self._frame_target:
                return
            await asyncio.sleep(0.1)

    def revoke_control(self) -> None:
        self._allow_control = False
        session = self._active_session
        if session is not None:
            session.cancelled.set()

    def stop(self) -> None:
        self._closing.set()
        self.revoke_control()
        self._confirm_result = False
        self._confirm_event.set()
        if self._loop is not None and self._loop.is_running():
            if self._main_task is not None:
                self._loop.call_soon_threadsafe(self._main_task.cancel)
            elif self._stop_event is not None:
                self._loop.call_soon_threadsafe(self._stop_event.set)

    def run(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._loop = loop
        try:
            self._main_task = loop.create_task(self._main())
            loop.run_until_complete(self._main_task)
        except asyncio.CancelledError:
            pass
        except Exception as exc:  # noqa: BLE001
            # Never leak API key in any error message
            msg = str(exc).replace(self._api_key, "***") if self._api_key else str(exc)
            self.failed.emit(msg[:220])
        finally:
            self._main_task = None
            self._loop = None
            self._client = None
            self._stop_event = None
            try:
                loop.close()
            except Exception:  # noqa: BLE001
                pass

    async def _main(self) -> None:
        stop_ev = asyncio.Event()
        self._stop_event = stop_ev
        self._force_frame = asyncio.Event()
        self._setup_ready = asyncio.Event()
        if self._closing.is_set():
            return
        if self._require_audio and not self._audio_live:
            raise RuntimeError("Realtime microphone dependency unavailable")
        if not self._model:
            self._model = await gemini_live.discover_live_model(self._api_key)
        if stop_ev.is_set() or self._closing.is_set():
            return
        audio_io = live_audio.LiveAudioIO(self._mic_device) if self._audio_live else None
        self._audio_io = audio_io
        if audio_io is not None:
            audio_io.set_muted(self.input_muted)
        audio_out_ok = bool(audio_io is not None and audio_io.start_output())
        client = gemini_live.GeminiLiveClient(
            self._api_key,
            self._model,
            language=self._language,
            playbook_context=self._playbook_context,
            chat_only=self._chat_only,
        )
        self._client = client
        tasks = set()
        try:
            await client.connect()
            if self._closing.is_set():
                return
            if self._require_audio and not audio_out_ok:
                raise RuntimeError("Realtime audio output unavailable")

            async def send_audio(chunk):
                await asyncio.wait_for(self._setup_ready.wait(), timeout=15)
                if not stop_ev.is_set() and not self.input_muted:
                    await client.send_audio(chunk)

            if self._audio_live and (
                audio_io is None
                or self._loop is None
                or not audio_io.start_input(self._loop, send_audio)
            ):
                raise RuntimeError("Microphone unavailable")

            async def screen():
                await asyncio.wait_for(self._setup_ready.wait(), timeout=15)
                await self._screen_loop(client, stop_ev)

            recv_task = asyncio.create_task(self._recv_loop(client, stop_ev))
            tasks = {recv_task, asyncio.create_task(stop_ev.wait())}
            if not self._chat_only:
                tasks.add(asyncio.create_task(screen()))
            if audio_io is not None and audio_io._send_task is not None:
                tasks.add(audio_io._send_task)
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            stop_ev.set()
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            for task in done:
                exc = task.exception() if not task.cancelled() else None
                if exc is not None:
                    raise exc
        finally:
            stop_ev.set()
            for task in tasks:
                if not task.done():
                    task.cancel()
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)
            if audio_io is not None:
                audio_io.close()
            self._audio_io = None
            await client.close()

    def _poll_interval(self) -> float:
        if self._fps_fn is None:
            return self._interval
        try:
            fps = max(0.2, min(1.0, float(self._fps_fn())))  # The Live API takes 1 picture a second
            return 1.0 / fps
        except Exception:  # noqa: BLE001
            return self._interval

    async def _screen_loop(
        self, client: gemini_live.GeminiLiveClient, stop_ev: asyncio.Event
    ) -> None:
        streamer = live_stream.ScreenChangeStreamer(max_width=1280, quality=64)
        first = True
        force_ev = self._force_frame or asyncio.Event()
        while not stop_ev.is_set():
            forced = first or force_ev.is_set()
            force_ev.clear()
            if self.allowed_displays and not any(
                d.primary and d.device in self.allowed_displays for d in displays.list_displays()
            ):
                stop_ev.set()
                return
            epoch = self._frame_epoch
            target = apps.foreground()
            frame = await asyncio.to_thread(
                streamer.poll, force=forced or target != self._frame_target
            )
            if target != apps.foreground() or epoch != self._frame_epoch:
                self._frame_target = None
                first = True
                frame = None
            if frame is not None:
                first = False
                await client.send_image(frame.jpeg)
                if epoch != self._frame_epoch or target != apps.foreground():
                    self._frame_target = None
                    first = True
                    continue
                self._last_screen_size = (frame.screen_width, frame.screen_height)
                self._frame_target = target
            wait_stop = asyncio.create_task(stop_ev.wait())
            wait_force = asyncio.create_task(force_ev.wait())
            try:
                _, pending = await asyncio.wait(
                    {wait_stop, wait_force},
                    timeout=self._poll_interval(),
                    return_when=asyncio.FIRST_COMPLETED,
                )
                for task in pending:
                    task.cancel()
            except Exception:  # noqa: BLE001
                wait_stop.cancel()
                wait_force.cancel()

    async def _recv_loop(
        self, client: gemini_live.GeminiLiveClient, stop_ev: asyncio.Event
    ) -> None:
        async def batch(calls):
            failed = False
            for call in calls:
                self._calls[call.call_id] = None
                result = (
                    {"ok": False, "error": "Previous action failed"}
                    if failed
                    else await self._handle_tool(call)
                )
                if result.get("ok") and call.name in ACTS:
                    await self._fresh_frame()
                    if self._wants_play() and (track := await self._new_music()):
                        result = {**result, "now_playing": track.line()}
                self._calls[call.call_id] = result
                while len(self._calls) > 64:
                    self._calls.pop(next(iter(self._calls)))
                await client.send_tool_response(call.call_id, call.name, result)
                failed = result.get("ok") is False

        try:
            async for ev in client.events():
                if stop_ev.is_set():
                    break
                if self._tool_task and self._tool_task.done():
                    await self._tool_task
                    self._tool_task = None
                if ev.kind == "setup_complete":
                    if self._setup_ready:
                        self._setup_ready.set()
                    self.ready.emit()
                elif ev.kind == "user_transcript":
                    self.user_transcript.emit(ev.text)
                    self._heard += ev.text
                    if self._stop_soon and PAUSE_MEDIA.search(self._heard):  # Any other word leaves the stop standing
                        self._stop_soon.cancel()
                        self._stop_soon = None
                    if self._task and not self._stop_soon and "stop" in map(routing.busy_command, (ev.text, self._heard)):
                        # Without waiting for the model, but words come in pieces: "หยุด" + "เพลง" is a request
                        self._stop_soon = asyncio.get_running_loop().call_later(STOP_WAIT, self._stop_now)
                    if self._goal and self._heard != ev.text:
                        self._goal += ev.text  # The rest of the same sentence
                    else:
                        await self._begin(ev.text)
                elif ev.kind == "text":
                    self.text_delta.emit(ev.text)
                elif ev.kind == "audio" and self._audio_io is not None:
                    if not self.silent:
                        self._audio_io.play_output(ev.audio)
                elif ev.kind in ("interrupted", "tool_cancel"):
                    self._frame_epoch += 1
                    if self._audio_io is not None:
                        self._audio_io.flush_output()
                    await self._cancel_tools()
                    self._frame_target = None
                    if self._force_frame:
                        self._force_frame.set()
                elif ev.kind == "turn_complete":
                    self._stop_now()
                    self.turn_done.emit()
                    self._heard = ""
                elif ev.kind == "tool_call":
                    calls = [c for c in ev.tool_calls if not c.call_id or c.call_id not in self._calls]
                    for call in ev.tool_calls:
                        # Sent again over a new connection: answered again, never done a second time
                        if call not in calls and (answer := self._calls[call.call_id]):
                            await client.send_tool_response(call.call_id, call.name, answer)
                    if not calls:
                        continue
                    if self._tool_task is None:
                        self._tool_task = asyncio.create_task(batch(calls))
                    else:
                        for call in calls:
                            await client.send_tool_response(
                                call.call_id,
                                call.name,
                                {"ok": False, "error": "Wait for the current action"},
                            )
        finally:
            self._stop_now()
            await self._cancel_tools()

    async def _cancel_tools(self):
        session = self._active_session
        if session is not None:
            session.cancelled.set()
        self._confirm_result = False
        self._confirm_event.set()
        task, self._tool_task = self._tool_task, None
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def _handle_tool(self, call: gemini_live.ToolCall) -> dict:
        if self._chat_only:
            return {"ok": False, "error": "Chat mode has no desktop tools"}
        ok, payload = gemini_live.validate_tool_call(call.name, call.args)
        if not ok:
            return {"ok": False, "error": str(payload)}
        args = payload
        if call.name == "task_done":
            if self._wants_play():
                for _ in range(4):  # A song needs a moment to start
                    track = await read_track()
                    if track is None or track.playing:
                        break
                    await asyncio.sleep(0.5)
                else:
                    return {"ok": False, "error": "Windows reports that nothing is playing. Look again and continue."}
            self._goal = ""
            return {"ok": True}
        if call.name == "screen_task":
            if args["op"] == "stop":
                self._stop_task()
                return {"ok": True}
            if not self._allow_control:
                return {"ok": False, "error": "Screen control is disabled in Fairy settings."}
            job = self._whole(args["text"])
            if self._task:
                if job not in (self._queue if self._stopping else [self._job, *self._queue]):
                    if len(self._queue) >= WAITING:
                        return {"ok": False, "error": "Too many jobs are waiting. Tell the user to wait."}
                    self._queue.append(job)
                return {"ok": True, "state": "queued", "note": "It starts by itself after the jobs before it."}
            self._start(job)
            return {"ok": True, "state": "working", "note": "A [Fairy] note will tell how it ended."}
        if call.name == "clear_overlay":
            self.overlay_clear.emit()
            return {"ok": True}
        if call.name == "draw_overlay":
            sw, sh = self._last_screen_size
            try:
                found = sw and await asyncio.to_thread(
                    ar_screen.aim, args["name"], args["label"], (args["x"] * sw / 1000, args["y"] * sh / 1000),
                    screen_ask.window_targets(), ar_screen.main_screen_text,
                )
            except Exception:  # noqa: BLE001 - a window that closed or cannot be read: the model's own point is left
                found = None
            if found:
                self.overlay_found.emit(found)
                if found.x + found.w / 2 >= sw or found.y + found.h / 2 >= sh or min(found.x, found.y) < 0:
                    return {"ok": True, "drawn": "box", "note": "It is on the user's other screen, which you do not see."}
                return {"ok": True, "drawn": "box", "on": "a private name" if SECRET.search(found.name) else found.name}
            self.overlay_draw.emit(
                args["shape"],
                args["x"],
                args["y"],
                args["width"],
                args["height"],
                args["from_x"],
                args["from_y"],
                args["label"],
            )
            return {
                "ok": True, "drawn": args["shape"],
                "note": "Nothing on the screen has that name, so this is only your own estimate: say that it is about there.",
            }
        if call.name == "request_confirmation":
            if self._full_access:
                return {"approved": False, "reason": "Sensitive action stopped in Full Access"}
            self._confirm_result = False
            self._confirm_event.clear()
            self.confirm_requested.emit(args["action_summary"], args["risk_level"])
            await asyncio.to_thread(self._confirm_event.wait, 120.0)
            return {"approved": self._confirm_result}

        if not self._allow_control:
            return {
                "ok": False,
                "error": "Screen control is disabled in Fairy settings. Use draw_overlay to guide the user instead.",
            }
        if self._task:
            return {"ok": False, "error": RUNNING}
        sw, sh = self._last_screen_size
        try:
            async with desktop_control.shared.connection() as session:
                self._active_session = session
                await session.status()
                if not self._frame_target or self._frame_target != apps.foreground():
                    return {"ok": False, "error": "Wait for a current frame"}
                if self.allowed_displays:
                    session.indices = [
                        i
                        for i, d in enumerate(session.displays)
                        if d.primary and d.device in self.allowed_displays
                    ]
                    if not session.indices:
                        return {"ok": False, "error": "Display unavailable"}
                session.target = self._frame_target
                chain = call.name == "chain_actions"
                steps = args["steps"] if chain else [{"tool": call.name, "args": args}]
                results = []
                for sub in steps:
                    if not self._allow_control or (self._stop_event and self._stop_event.is_set()):
                        return {"ok": False, "error": "Stopped"}
                    await session.status()
                    name, data = sub["tool"], sub["args"]
                    if name == "open_url":
                        url = desktop_control.public_url(data["url"])
                        if url is None:
                            return {"ok": False, "error": "Invalid URL"}
                        os.startfile(str(url))
                        res = {"ok": True, "opened": str(url)}
                    elif name == "open_app":
                        res = await self._exec_open_app(data["name"], session)
                    else:
                        res = await self._exec_native(session, name, data, sw, sh)
                    if not res or not res.get("ok"):
                        res = res or {"ok": False, "error": "Unsupported tool"}
                        return {**res, "completed": results} if chain else res
                    results.append(res)
                    if chain and len(results) < len(steps):
                        await asyncio.sleep(0.4)  # The screen follows the action
                        # Named steps are looked up afresh. A point comes from a picture that
                        # an earlier step may have changed, and another window needs a look.
                        if steps[len(results)]["tool"] == "click_screen" or session.target != apps.foreground():
                            return {"ok": False, "completed": results, "error": OBSERVE}
                        self._frame_target = session.target
                return {"ok": True, "results": results} if chain else results[0]
        except desktop_control.DesktopError as exc:
            return {"ok": False, "error": exc.reason}
        except Exception:
            return {"ok": False, "error": "Desktop control interrupted"}
        finally:
            self._active_session = None
            self._frame_epoch += 1
            self._frame_target = None
            if self._force_frame is not None:
                self._force_frame.set()

    async def _exec_open_app(self, name: str, session) -> dict:
        catalog = await asyncio.to_thread(desktop_control.installed.get, 10.0)
        app, others = desktop_control.resolve(name, catalog)
        if not app and not others:
            app, others = await asyncio.to_thread(desktop_control.installed.retry_missing, name)
        if app is None:
            return {"ok": False, "error": f"App not found: {name}", "similar": others[:4]}
        await session.status()
        await desktop_control.open_app(
            desktop_control.Command("launch", app.name, app_id=app.app_id),
            lambda _s: None,
            desktop_control.launch_app,
        )
        session.target = apps.foreground()
        window = apps.app_windows().get(session.target)
        if not window or not apps.window_belongs(app, session.target, *window):
            return {"ok": False, "error": "Application did not get focus"}
        return {"ok": True, "opened": app.name}

    async def _exec_native(self, session, name: str, args: dict, sw: int, sh: int) -> dict | None:
        def pixel(x, y):
            px, py = copilot_overlay.norm_to_screen(x, y, sw, sh)
            return min(sw - 1, px), min(sh - 1, py)

        if name == "click_control":
            target_q = str(args.get("name", "")).strip().casefold()
            snap = desktop_control.snapshot_text(await session.call("Snapshot", use_ui_tree=True))
            if self._frame_target != apps.foreground():
                return {"ok": False, "error": "Window changed during observation"}
            _, _, elems = screen_state(snap, target_q)
            marks = {n: e for n, e in enumerate(elems) if e.role in targeting.INTERACTIVE_ROLES}
            hits = [e for e in marks.values() if target_q in (e.name.casefold(), f"{e.name} {e.near}".casefold())]
            if len(hits) != 1 and (found := steps.play_button(target_q, marks, goal_tokens)):
                hits = [marks[found[1]]]  # "Play Liked Songs": the Play button beside that name
            if SECRET.search(target_q) or RISKY.search(target_q):
                return {"ok": False, "error": "Sensitive target stopped"}
            if len(hits) != 1:
                words = [w for w in target_q.split() if len(w) > 2]
                like = [f"{e.name} {e.near}".strip()[:60] for e in marks.values() if any(w in f"{e.name} {e.near}".casefold() for w in words)]
                return {"ok": False, "error": "Control unavailable or ambiguous", "similar": [x for x in like if not SECRET.search(x)][:8]}
            hit = hits[0]
            if hit.bounds and targeting.bounded_hits(elems, (hit.x, hit.y)) != [hit]:
                return {"ok": False, "error": "Overlapping controls"}
            if not (0 <= hit.x < sw and 0 <= hit.y < sh):
                return {"ok": False, "error": "Control outside shared screen"}
            await session.call("Click", loc=[hit.x, hit.y])
            return {"ok": True, "clicked": [hit.x, hit.y], "control": f"{hit.name} {hit.near}".strip()[:80]}
        if name in ("click_screen", "drag_screen", "type_text", "press_hotkey"):
            pinned = session.target
            snap = desktop_control.snapshot_text(await session.call("Snapshot", use_ui_tree=True))
            if session.target != pinned or apps.foreground() != pinned:
                return {"ok": False, "error": "Window changed during observation"}
            _, _, elems = screen_state(snap)
            points = []
            if name == "click_screen":
                points = [pixel(args["x"], args["y"])]
                candidates = targeting.bounded_hits(elems, points[0])
                if len(candidates) > 1:
                    return {"ok": False, "error": "Overlapping controls"}
                if candidates:
                    hit = candidates[0]
                    if (not (0 <= hit.x < sw and 0 <= hit.y < sh)
                            or targeting.bounded_hits(elems, (hit.x, hit.y)) != [hit]):
                        return {"ok": False, "error": "Ambiguous or off-screen control"}
                    points.append((hit.x, hit.y))
            elif name == "drag_screen":
                points = [
                    pixel(args["start_x"], args["start_y"]),
                    pixel(args["end_x"], args["end_y"]),
                ]
            near = [
                e
                for e in elems
                if (e.focused and not points)
                or any(abs(e.x - x) <= 30 and abs(e.y - y) <= 30 for x, y in points)
            ]
            if any(SECRET.search(e.name) or RISKY.search(e.name) for e in near):
                return {"ok": False, "error": "Sensitive target stopped"}
            line = (
                "type " + quote(args["text"])
                if name == "type_text"
                else "press " + args["keys"]
                if name == "press_hotkey"
                else None
            )
            if line:
                cmd = parse_line(line)
                if (
                    cmd is None
                    or not hasattr(cmd, "args")
                    or self._gate.rule_check(cmd) is not None
                    or self._gate.line_check(cmd) is not None
                ):
                    return {"ok": False, "error": "Sensitive or invalid input stopped"}
                if (
                    name == "type_text"
                    and args.get("enter")
                    and self._gate.text_rules(self._gate.typed_line + args["text"]) is not None
                ):
                    return {"ok": False, "error": "Unsafe text stopped"}
                self._gate.track_line(cmd)
                if name == "type_text" and args.get("enter"):
                    self._gate.track_line(parse_line("press return"))
        if name == "click_screen":
            px, py = points[-1]
            clicks = 2 if args["double"] else 1
            btn = "right" if args["right"] else "left"
            await session.call("Click", loc=[px, py], button=btn, clicks=clicks)
            return {"ok": True, "clicked": [px, py]}
        if name == "drag_screen":
            sx, sy = pixel(args["start_x"], args["start_y"])
            ex, ey = pixel(args["end_x"], args["end_y"])
            await session.call("Drag", from_loc=[sx, sy], to_loc=[ex, ey])
            return {"ok": True, "dragged": [[sx, sy], [ex, ey]]}
        if name == "type_text":
            await session.call("Type", text=args["text"], press_enter=args["enter"])
            return {"ok": True}
        if name == "press_hotkey":
            await session.call("Shortcut", shortcut=args["keys"])
            return {"ok": True}
        if name == "scroll_screen":
            await session.call("Scroll", direction=args["direction"])
            return {"ok": True}
        return None
