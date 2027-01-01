"""Freefall's live parts in the live assistant: jobs go to the screen agent, named steps run in a row, long sessions go on."""

import asyncio
import json
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from fairy import (
    ar_screen,
    gemini_live,
    live_audio,
    live_bridge,
    voice_audio,
    window_live,
    window_tools,
)
from fairy.agent import STEPS
from fairy.core import Provider
from fairy.gemini_live import LiveEvent, ToolCall
from fairy.providers import ChatProvider
from fairy.screen_ask import WindowTarget
from fairy.settings import Settings
from tests import test_desktop as desktop
from tests import test_freefall_brain as brain


def update(handle):
    return {"sessionResumptionUpdate": {"newHandle": handle, "resumable": True} if handle else {"resumable": False}}


class Google:
    """Stands in for the Live API on this computer: one script for each connection."""

    def __init__(self, *scripts):
        self.scripts, self.setups, self.got = list(scripts), [], []

    async def handle(self, ws):
        script = self.scripts.pop(0)
        self.setups.append(json.loads(await ws.recv())["setup"])
        await self.say(ws, {"setupComplete": {}})
        await script(self, ws)

    async def say(self, ws, *messages):
        for message in messages:
            await ws.send(json.dumps(message))

    async def listen(self, ws, connection):
        async for raw in ws:
            self.got.append((connection, json.loads(raw)))


class MicrophoneTests(unittest.IsolatedAsyncioTestCase):
    async def test_the_chosen_microphone_is_opened_like_the_local_voice_opens_it(self):
        """Windows lists one microphone several times; by its name alone the live session could not open it."""
        heard, got = [], asyncio.Event()

        async def take(chunk):
            heard.append(chunk)
            got.set()

        with patch.object(voice_audio, "open_input") as opened:
            io = live_audio.LiveAudioIO("Microphone (USB)")
            self.addCleanup(io.close)
            self.assertTrue(io.start_input(asyncio.get_running_loop(), take))
            device, callback = opened.call_args.args
            callback(None)  # An overflow brings no sound
            callback(b"ab")
            await asyncio.wait_for(got.wait(), 2)
        self.assertEqual((device, heard), ("Microphone (USB)", [b"ab"]))
        opened.return_value.start.assert_called_once()


class SpeakerTests(unittest.IsolatedAsyncioTestCase):
    async def test_gemini_does_not_hear_itself_and_no_word_of_a_long_answer_is_dropped(self):
        heard = []

        async def take(chunk):
            heard.append(chunk)

        with patch.object(voice_audio, "open_input") as opened, patch.object(live_audio, "monotonic", return_value=10.0) as now:
            io = live_audio.LiveAudioIO()
            self.addCleanup(io.close)
            io.start_input(asyncio.get_running_loop(), take)
            hear = opened.call_args.args[1]
            for _ in range(100):
                io.play_output(b"\1\1" * 2400)  # 0.1 s each, sent faster than it plays
            self.assertEqual(io._out_queue.qsize(), 100)
            for at in (12.0, 20.1, 21.0):  # Speaking until 20.0
                now.return_value = at
                hear(b"ab")
            await asyncio.sleep(0.05)
            self.assertEqual(heard, [b"\0\0", b"\0\0", b"ab"])
            now.return_value = 30.0
            io.play_output(b"\1\1" * 24000)
            io.flush_output()  # Interrupted: it listens again at once
            hear(b"cd")
            now.return_value = 30.6
            hear(b"ef")
            await asyncio.sleep(0.05)
            self.assertEqual(heard[-2:], [b"\0\0", b"ef"])


class LongSessionTests(unittest.IsolatedAsyncioTestCase):
    async def connect(self, *scripts):
        google = Google(*scripts)
        server = await self.enterAsyncContext(serve(google.handle, "127.0.0.1", 0))
        port = server.sockets[0].getsockname()[1]
        client = gemini_live.GeminiLiveClient("k", "m", ws_url=f"ws://127.0.0.1:{port}")
        self.addAsyncCleanup(client.close)
        await client.connect()
        return google, client

    async def read(self, client, until):
        kinds = []
        async with asyncio.timeout(5):
            async for ev in client.events():
                kinds.append(ev.text or ev.kind)
                if ev.text == until:
                    return kinds

    async def second(self, google, ws):
        await google.say(ws, {"serverContent": {"modelTurn": {"parts": [{"text": "after"}]}}})
        await google.listen(ws, 2)

    async def test_the_session_goes_on_in_a_new_connection_when_google_ends_the_old_one(self):
        async def first(google, ws):
            await google.say(ws, update("h1"), {"goAway": {"timeLeft": "10s"}})
            await google.listen(ws, 1)

        with patch.object(gemini_live, "SHORTEST", 0):
            google, client = await self.connect(first, self.second)
            self.assertEqual(await self.read(client, "after"), ["setup_complete", "after"])
        self.assertEqual([s["sessionResumption"] for s in google.setups], [{}, {"handle": "h1"}])

    async def test_the_move_waits_for_the_answer_to_a_running_tool(self):
        async def first(google, ws):
            call = {"toolCall": {"functionCalls": [{"id": "a", "name": "task_done", "args": {}}]}}
            await google.say(ws, update("h1"), update(""), {"goAway": {}}, call)
            google.got.append((1, json.loads(await ws.recv())))
            await google.say(ws, update("h2"))
            await google.listen(ws, 1)

        with patch.object(gemini_live, "SHORTEST", 0):
            google, client = await self.connect(first, self.second)
            async with asyncio.timeout(5):
                async for ev in client.events():
                    if ev.kind == "tool_call":
                        await client.send_tool_response("a", "task_done", {"ok": True})
                    if ev.text == "after":
                        break
        self.assertEqual(google.setups[1]["sessionResumption"], {"handle": "h2"})
        self.assertEqual([(n, "toolResponse" in m) for n, m in google.got], [(1, True)])

    async def test_words_sent_while_the_connection_drops_arrive_once(self):
        drop = asyncio.Event()

        async def first(google, ws):
            await google.say(ws, update("h1"))
            await drop.wait()
            await ws.close(1011)

        with patch.object(gemini_live, "SHORTEST", 0):
            google, client = await self.connect(first, self.second)
            reading = asyncio.create_task(self.read(client, "after"))
            async with asyncio.timeout(5):
                while not client._handle:
                    await asyncio.sleep(0.01)
                drop.set()
                await asyncio.sleep(0.05)
                await client.send_text("hello")
                await reading
                while not google.got:
                    await asyncio.sleep(0.01)
        self.assertEqual([(n, m["clientContent"]["turns"][0]["parts"][0]["text"]) for n, m in google.got], [(2, "hello")])

    async def test_a_refused_session_ends_instead_of_connecting_for_ever(self):
        async def refuse(google, ws):
            await ws.close(1011)

        async def known_then_refuse(google, ws):
            await google.say(ws, update("h1"))
            await ws.close(1011, "You exceeded your current quota")

        _, client = await self.connect(refuse)
        with self.assertRaises(ConnectionClosed):
            await self.read(client, "after")
        google, client = await self.connect(known_then_refuse)
        with self.assertRaisesRegex(RuntimeError, "quota"):  # The reason decides whether the local model takes over
            await self.read(client, "after")
        self.assertEqual(len(google.setups), 1)


class LiveToolTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.worker = live_bridge.GeminiLiveWorker("k", "m", allow_control=True, audio_live=False)
        self.client = self.worker._client = MagicMock(send_text=AsyncMock(), send_tool_response=AsyncMock())
        self.jobs, self.stops = [], []
        self.worker.task_requested.connect(self.jobs.append)
        self.worker.task_stop.connect(lambda: self.stops.append(True))
        self.enterContext(patch.object(live_bridge.asyncio, "sleep", AsyncMock()))

    async def receive(self, *events):
        async def stream():
            for event in events:
                yield event
                while self.worker._tool_task and not self.worker._tool_task.done():
                    await self.worker._tool_task

        self.client.events = stream
        await self.worker._recv_loop(self.client, asyncio.Event())

    def answers(self):
        return [call.args[2] for call in self.client.send_tool_response.await_args_list]

    async def test_a_job_goes_to_the_screen_agent_and_live_keeps_its_hands_off(self):
        start = ToolCall("1", "screen_task", {"op": "start", "text": "เปิด Spotify แล้วเล่นเพลง sunflower"})
        click = ToolCall("2", "click_control", {"name": "OK"})
        again = ToolCall("3", "screen_task", {"op": "start", "text": "อีกงาน"})
        await self.receive(
            LiveEvent("user_transcript", text="เปิด Spotify แล้วเล่นเพลง sunflower"),
            LiveEvent("tool_call", tool_calls=(start,)),
            LiveEvent("user_transcript", text=" ให้หน่อย"),
            LiveEvent("turn_complete"),
            LiveEvent("tool_call", tool_calls=(click,)),
            LiveEvent("tool_call", tool_calls=(again,)),
        )
        self.assertEqual(self.jobs, ["เปิด Spotify แล้วเล่นเพลง sunflower"])
        self.assertEqual([a.get("error") for a in self.answers()], [None, live_bridge.RUNNING, None])
        self.client.send_text.assert_not_awaited()  # Nothing is pushed on while the agent works
        await self.worker._report("The screen task ended: เล่นแล้วค่ะ")
        self.assertEqual(self.jobs[1:], ["อีกงาน"])  # Given while the first ran
        self.assertIn("เล่นแล้วค่ะ", self.client.send_text.await_args.args[0])
        self.assertIn("อีกงาน", self.client.send_text.await_args.args[0])
        self.assertTrue(self.worker._task)
        await self.worker._report("The screen task ended: เสร็จแล้วค่ะ")
        self.client.send_text.assert_awaited_with("[Fairy] The screen task ended: เสร็จแล้วค่ะ")
        self.assertEqual(len(self.jobs), 2)
        self.assertEqual((self.worker._task, self.worker._goal), (False, ""))

    async def give(self, *texts):
        """What the screen agent is given to do, and "stop"."""
        for text in texts:
            args = {"op": "stop"} if text == "stop" else {"op": "start", "text": text}
            self.assertTrue((await self.worker._handle_tool(ToolCall("x", "screen_task", args)))["ok"], text)

    async def test_waiting_jobs_are_dropped_when_one_fails_or_is_stopped(self):
        for note in ("The screen task failed: ไม่แน่ใจ", "The screen task was stopped: หยุดแล้ว", "The screen task did not start: busy"):
            self.jobs.clear()
            await self.give("ก", "ข", "ค")
            await self.worker._report(note)  # Also the stop button in the window
            self.assertEqual((self.jobs, self.worker._task), (["ก"], False), note)
            self.assertIn("ข; ค", self.client.send_text.await_args.args[0])
        self.worker._allow_control = True
        await self.give("ก", "ข")
        self.worker.revoke_control()
        await self.worker._report("The screen task ended: ok")
        self.assertEqual(self.jobs[-1], "ก")

    async def test_stop_empties_the_queue_but_what_is_asked_after_it_is_done(self):
        await self.give("ก", "ข", "stop", "ค")
        self.assertEqual((self.jobs, self.stops), (["ก"], [True]))
        await self.worker._report("The screen task was stopped: หยุดแล้ว")
        self.assertEqual(self.jobs, ["ก", "ค"])
        await self.give("ง")
        await self.receive(LiveEvent("user_transcript", text="หยุด"))
        await self.worker._report("The screen task was stopped: หยุดแล้ว")
        self.assertEqual((self.jobs, self.worker._task), (["ก", "ค"], False))

    async def test_the_same_job_sent_twice_is_done_once(self):
        await self.give("กดคีย์ f", "กดคีย์ f", "ข", "ข")
        await self.worker._report("The screen task ended: ok")
        await self.worker._report("The screen task ended: ok")
        self.assertEqual((self.jobs, self.worker._task), (["กดคีย์ f", "ข"], False))

    async def test_a_game_is_handed_over_whole_also_when_the_model_makes_single_presses_of_it(self):
        ids = iter("abcdef")

        def press(text):
            return LiveEvent("tool_call", tool_calls=(ToolCall(next(ids), "screen_task", {"op": "start", "text": text}),))

        await self.receive(*(LiveEvent("user_transcript", text=t) for t in ("เล่นเกม", "นี้ให้", "จบ")), press("กด “Start”"), press("กด “A”"))
        self.assertEqual((self.jobs, self.worker._queue), (["เล่นเกมนี้ให้จบ"], []))
        await self.receive(LiveEvent("turn_complete"))
        await self.worker._report("The screen task ended: จบแล้ว")
        await self.receive(LiveEvent("user_transcript", text="กดปุ่ม Start"), press("กด “Start”"), LiveEvent("turn_complete"))
        self.assertEqual(self.jobs[1:], ["กด “Start”"])  # One press stays one press
        await self.worker._report("The screen task ended: ok")
        await self.worker._begin("ทำแบบทดสอบนี้ให้เสร็จ")  # Typed
        await self.receive(press("กด “ข้อ 1”"))
        self.assertEqual(self.jobs[2:], ["ทำแบบทดสอบนี้ให้เสร็จ"])
        await self.worker._report("The screen task ended: ok")
        await self.receive(LiveEvent("user_transcript", text="เล่นเกมนี้ให้จบ"), press("เล่น tic tac toe ให้จบ"))
        self.assertEqual(self.jobs[3:], ["เล่น tic tac toe ให้จบ"])  # Already whole, and it names the game

    async def test_a_spoken_stop_does_not_wait_for_the_model(self):
        await self.receive(LiveEvent("user_transcript", text="หยุด"))
        self.assertEqual(self.stops, [])  # Nothing runs
        self.worker._task = True
        await self.receive(LiveEvent("user_transcript", text="หยุดเพลง"))
        self.assertEqual(self.stops, [])
        for pieces in (("หยุด",), ("เล่นเพลงนี้", " หยุด"), ("หยุ", "ด"), ("หยุด", " เดี๋ยวนี้"), ("หยุด", "ทำไมยังกดอยู่")):
            self.stops.clear()
            await self.receive(LiveEvent("turn_complete"), *(LiveEvent("user_transcript", text=p) for p in pieces))
            self.assertEqual(self.stops, [True], pieces)
        self.stops.clear()  # The start of "stop the music" once ended the job that was to do it
        await self.receive(LiveEvent("turn_complete"), *(LiveEvent("user_transcript", text=p) for p in ("หยุด", "เพลง", "ใน Spotify")))
        self.assertEqual(self.stops, [])

    async def test_no_job_without_permission_and_a_bad_call_is_refused(self):
        self.worker._allow_control = False
        self.assertFalse((await self.worker._handle_tool(ToolCall("1", "screen_task", {"op": "start", "text": "x"})))["ok"])
        for args in ({"op": "start"}, {"op": "delete", "text": "x"}, {"op": "start", "text": "x" * 501}):
            self.assertFalse(gemini_live.validate_tool_call("screen_task", args)[0], args)
        self.assertEqual(self.jobs, [])

    async def test_a_call_that_is_sent_again_is_answered_but_not_done_again(self):
        ran = []

        async def handle(call):
            ran.append(call.call_id)
            return {"ok": True, "n": len(ran)}

        call = LiveEvent("tool_call", tool_calls=(ToolCall("a", "scroll_screen", {}),))
        with patch.object(self.worker, "_handle_tool", handle), patch.object(self.worker, "_fresh_frame", AsyncMock()):
            await self.receive(call, call)
        self.assertEqual((ran, self.answers()), (["a"], [{"ok": True, "n": 1}] * 2))

    async def test_gemini_points_and_the_real_button_is_circled(self):
        guesses, rings = [], []
        self.worker.overlay_draw.connect(lambda *drawn: guesses.append(drawn[:3]))
        self.worker.overlay_found.connect(rings.append)
        self.worker._last_screen_size = 1920, 1080
        controls = [ar_screen.Target(400, 300, 80, 30, "Save", "button"), ar_screen.Target(2500, 40, 90, 30, "Mute (m)", "button")]
        with (
            patch.object(live_bridge.screen_ask, "window_targets", return_value=[WindowTarget(5, 9, "Notes")]),
            patch.object(ar_screen, "scan_window", return_value=controls),
            patch.object(ar_screen, "window_box", return_value=None),
            patch.object(ar_screen, "main_screen_text", return_value=[]),
        ):
            async def draw(**args):
                ok, checked = gemini_live.validate_tool_call("draw_overlay", args)
                return await self.worker._handle_tool(ToolCall("1", "draw_overlay", checked))

            near = await draw(shape="ring", x=260, y=330, name="Save", label="ตรงนี้")
            other = await draw(shape="ring", x=500, y=500, name="Mute", label="ปิดเสียง")
            lost = await draw(shape="ring", x=700, y=700, name="Disk", label="ตรงนี้")
            with patch.object(ar_screen, "scan_window", side_effect=OSError):
                self.assertTrue((await draw(shape="ring", x=700, y=700, name="Save", label="x"))["ok"])
        self.assertEqual(rings, controls)
        self.assertEqual((near["on"], "other screen" in other["note"], "Mute" in str(other)), ("Save", True, False))
        self.assertEqual(guesses, [("ring", 700, 700)] * 2)  # Only then its own point, and it is told so
        self.assertIn("estimate", lost["note"])

    async def chain(self, *steps, fronts=7):
        done, lease = [], SimpleNamespace(status=AsyncMock(), target=None)

        @asynccontextmanager
        async def connection():
            yield lease

        async def act(session, name, args, sw, sh):
            done.append(name)
            return {"ok": args.get("name") != "Missing", "did": name}

        self.worker._frame_target = 7
        front = {"side_effect": fronts} if isinstance(fronts, list) else {"return_value": fronts}
        with (
            patch.object(live_bridge.desktop_control.shared, "connection", connection),
            patch.object(live_bridge.apps, "foreground", **front),
            patch.object(self.worker, "_exec_native", act),
        ):
            return done, await self.worker._handle_tool(ToolCall("c", "chain_actions", {"steps": list(steps)}))

    async def test_named_steps_run_in_a_row(self):
        field = {"tool": "click_control", "args": {"name": "Search"}}
        text = {"tool": "type_text", "args": {"text": "coffee", "enter": True}}
        done, result = await self.chain(field, text, field)
        self.assertEqual((done, result["ok"]), (["click_control", "type_text", "click_control"], True))

    async def test_a_chain_stops_at_a_point_an_unknown_name_or_another_window(self):
        field = {"tool": "click_control", "args": {"name": "Search"}}
        point = {"tool": "click_screen", "args": {"x": 1, "y": 1}}
        missing = {"tool": "click_control", "args": {"name": "Missing"}}
        for steps, fronts in (((field, point), 7), ((field, missing), 7), ((field, field), [7, 8, 8, 8])):
            done, result = await self.chain(*steps, fronts=fronts)
            self.assertFalse(result["ok"])
            self.assertEqual([r["did"] for r in result["completed"]], ["click_control"], steps)  # Not to be done twice


class HandoverTests(unittest.TestCase):
    """Through the real window, worker and control loop; the screen, the input and both models are stand-ins."""

    setUpClass = classmethod(desktop.DesktopTests.setUpClass.__func__)
    window = brain.BrainTests.window

    def setUp(self):
        brain.BrainTests.setUp(self)
        self.verdict = "YES"

        async def stream(provider, messages, *, system=None):
            if system.startswith("Verify"):
                yield self.verdict
            else:
                yield 'done "complete"\n' if self.events else "click 300 205\n"

        self.enterContext(patch.object(ChatProvider, "stream", stream))
        self.main = self.window()
        self.live = self.main.gemini_live_worker = MagicMock()

    def clicks(self):
        return [(e.x, e.y) for e in self.events if e.kind == "mouse_down"]

    def note(self):
        self.live.task_ended.assert_called_once()
        return self.live.task_ended.call_args.args[0]

    def test_the_job_is_done_by_the_screen_agent_and_live_hears_the_checked_result(self):
        self.main._on_gemini_live_task("เปลี่ยนเป็นโหมดวิทยาศาสตร์")
        desktop.until(lambda: self.main.worker is None)
        self.assertEqual(self.clicks(), [(300, 205)])
        self.live.send_text.assert_not_called()  # Not back to where it came from
        answer = self.store.messages(self.main.conversation)[-1].content
        self.assertIn("ขั้นตอนที่", answer)
        self.assertEqual(self.note(), "The screen task ended: complete")  # The steps stay in the chat
        self.assertFalse(self.main.live_handover)

    def test_a_label_or_key_from_gemini_is_pressed_without_asking_the_small_model(self):
        """That model translates badly; Gemini has read the screen."""
        asked = []

        async def stream(provider, messages, *, system=None):
            asked.append(system.startswith("Verify"))
            yield "YES"

        self.enterContext(patch.object(ChatProvider, "stream", stream))
        self.main._on_gemini_live_task("กดคีย์ f")
        desktop.until(lambda: self.main.worker is None)
        self.assertIn("key_down", [event.kind for event in self.events])
        self.assertEqual(asked.count(False), 0, asked)
        self.assertTrue(self.note().startswith("The screen task ended"), self.note())

    def test_two_jobs_given_at_once_are_done_one_after_the_other(self):
        """The queue of the live worker together with the real window, which must be free again when the next job comes."""
        live = live_bridge.GeminiLiveWorker("k", "m", allow_control=True, audio_live=False)
        live._client = MagicMock(send_text=AsyncMock())
        live.task_requested.connect(self.main._on_gemini_live_task)
        live.task_ended = lambda note: asyncio.run(live._report(note))
        self.main.gemini_live_worker = live
        self.addCleanup(setattr, self.main, "gemini_live_worker", None)
        for text in ("กดคีย์ f", "กดคีย์ g"):
            asyncio.run(live._handle_tool(ToolCall(text, "screen_task", {"op": "start", "text": text})))
        desktop.until(lambda: not live._task and self.main.worker is None)
        self.assertEqual(sum(event.kind == "key_down" for event in self.events), 2)
        notes = [call.args[0] for call in live._client.send_text.await_args_list]
        self.assertEqual([note.startswith("[Fairy] The screen task ended") for note in notes], [True, True], notes)

    def test_a_result_that_was_not_confirmed_is_not_told_as_done(self):
        self.verdict = "UNKNOWN"
        self.main._on_gemini_live_task("เปลี่ยนเป็นโหมดวิทยาศาสตร์")
        desktop.until(lambda: self.main.worker is None)
        self.assertTrue(self.note().startswith("The screen task failed: "), self.note())

    def test_a_long_job_still_tells_its_result_or_its_reason(self):
        steps = STEPS + "\n".join(f"{n}. คลิก (1,1) “OK”" for n in range(1, 60))
        for failed, said, told in (
            (False, f"{steps}\n\nเล่นเพลงแล้วค่ะ", "The screen task ended: เล่นเพลงแล้วค่ะ"),
            (True, f"ทำต่อไม่ได้ค่ะ\n\n{steps}", "The screen task failed: ทำต่อไม่ได้ค่ะ"),
            (False, "", "The screen task failed: status"),
        ):
            worker = SimpleNamespace(answer=lambda said=said: said, cancelled=False, desktop_failed=failed)
            self.assertEqual(window_live.task_note(worker, "status"), told)

    def test_one_job_at_a_time_and_stop_ends_it(self):
        self.main._on_gemini_live_task_stop()  # Nothing runs
        self.main._on_gemini_live_task("เปลี่ยนเป็นโหมดวิทยาศาสตร์")
        self.main._on_gemini_live_task("อีกงาน")
        self.assertIn("did not start", self.note())
        self.live.task_ended.reset_mock()
        self.main._on_gemini_live_task_stop()
        desktop.until(lambda: self.main.worker is None)
        self.assertTrue(self.note().startswith("The screen task was stopped: "), self.note())

    def test_nothing_starts_when_windows_control_is_off(self):
        self.store.set_preference("desktop_control", "0")
        self.main._on_gemini_live_task("เปลี่ยนเป็นโหมดวิทยาศาสตร์")
        self.assertIsNone(self.main.worker)
        self.assertIn("did not start", self.note())

    def test_the_live_button_uses_what_the_user_chose(self):
        self.main.gemini_live_worker = None
        self.store.set_preference("web_mode", "auto")
        with patch.object(self.main.voice, "start") as local:
            for engine, agreed, cloud, mic in (("", True, 0, 1), ("gemini", True, 1, 0), ("gemini", False, 1, 1)):
                self.store.set_preference(window_live.ENGINE, engine)
                local.reset_mock()
                with patch.object(window_live, "toggle_gemini_live", return_value=agreed) as gemini:
                    window_tools.toggle_live_session(self.main)
                self.assertEqual((gemini.call_count, local.call_count), (cloud, mic), (engine, agreed))
                window_tools.toggle_live_session(self.main)

    def test_it_says_why_this_pc_listens_when_gemini_live_was_chosen(self):
        self.main.gemini_live_worker = None
        self.store.set_preference(window_live.ENGINE, "gemini")
        self.store.set_preference("web_mode", "auto")
        island = self.main.island
        for key, why in (("", "live_no_key"), ("made-up", "live_no_cloud")):
            with (
                self.subTest(why),
                patch.object(self.main.credentials, "read", return_value=key),
                patch.object(self.main, "confirm", return_value=False) as asked,
                patch.object(self.main.voice, "start") as local,
            ):
                window_tools.toggle_live_session(self.main)
                self.assertEqual((asked.call_count, local.call_count), (int(bool(key)), 1))
                self.assertEqual((island.notice, self.main.status.text()), (self.main.t(why),) * 2)
                self.assertGreaterEqual(island.notice_timer.interval(), 5000)  # Long enough to read
                self.assertEqual(island.summary.text(), self.main.t(why))  # Not cut in the closed Island
                self.main.voice.set_state("listening")  # The microphone opens a moment later
                self.assertEqual(island.notice, self.main.t(why))
                self.main.voice.set_state("off")
                window_tools.toggle_live_session(self.main)

    def test_why_it_did_not_start_stays_on_screen(self):
        self.store.set_preference(window_live.ENGINE, "gemini")
        self.store.set_preference("web_mode", "auto")
        self.main.gemini_live_worker, worker = None, MagicMock()

        def begin(*_, **__):
            self.main.gemini_live_worker, self.main._live_session_cloud = worker, True
            return True

        with patch.object(window_live, "toggle_gemini_live", begin), patch.object(self.main.voice, "start"):
            window_tools.toggle_live_session(self.main)
            self.main._on_gemini_live_failed("Microphone unavailable")
            self.main._on_gemini_live_finished()
        self.assertFalse(window_tools.live_session_active(self.main))
        self.assertIn("Microphone unavailable", self.main.status.text())

    def test_when_the_quota_is_used_up_the_session_goes_on_with_the_local_microphone(self):
        self.store.set_preference(window_live.ENGINE, "gemini")
        self.store.set_preference("web_mode", "auto")
        self.addCleanup(setattr, self.main, "worker", None)
        cloud = []

        def begin(*_, **__):
            self.main.gemini_live_worker, self.main._live_session_cloud = MagicMock(), True
            return True

        for reason in (
            "received 1011 (internal error) You exceeded your current quota, please check your plan and billing details.",
            "received 1011 (internal error) Resource has been exhausted (e.g. check quota).",
            "received 1011 (internal error) Your prepayment credits are depleted.",
            "server rejected WebSocket connection: HTTP 429",
        ):
            with (
                self.subTest(reason),
                patch.object(window_live, "toggle_gemini_live", begin),
                patch.object(self.main.voice, "start", side_effect=lambda armed: cloud.append(self.main._live_session_cloud)) as local,
            ):
                window_tools.toggle_live_session(self.main)
                job = self.main.worker = MagicMock(live_task=True)
                self.main._on_gemini_live_failed(reason)
                self.main._on_gemini_live_finished()  # The end of the cloud thread must not end the session
                local.assert_called_once_with(True)
                self.assertFalse(cloud.pop())  # Else the microphone refuses to start
                self.assertTrue(window_tools.live_session_active(self.main))
                self.assertIn("โควตา Gemini Live หมด", self.main.status.text())
                self.assertIn(self.main.profile.model, self.main.status.text())
                self.assertFalse(job.live_task)  # Its result is told here now
                self.assertTrue(self.main.voice.should_speak_reply())
                job.cancel.assert_not_called()
                self.main.worker = None
                window_tools.toggle_live_session(self.main)

    def local_job(self):
        """A local live session with a job running."""
        self.main.gemini_live_worker = None
        self.main._live_session_active = True
        self.addCleanup(setattr, self.main, "_live_session_active", False)
        self.store.set_preference("copilot_mode", "1")
        job = MagicMock(desktop=(SimpleNamespace(action="agent", target="งานแรก"), self.main.t), desktop_paused=False, live_task=False, alert="")
        job.desktop_failed = False
        self.main.worker = job
        voice = self.main.voice
        voice.process, voice.armed = MagicMock(), True
        self.addCleanup(lambda: (setattr(voice, "process", None), setattr(self.main, "worker", None)))
        return voice, job

    def say(self, voice, words):
        voice.handle_event("begin", "")
        voice.handle_event("final", words)

    def test_live_queue_recovers_from_busy_timer_without_duplicate_submission(self):
        voice, job = self.local_job()
        voice.queue.append("เปิดเครื่องคิดเลข")
        with patch.object(self.main, "send", return_value=True) as send:
            voice.run_next()
            voice.run_next()
            send.assert_not_called()
            self.main.worker = None
            desktop.until(lambda: send.called)
            voice.run_next()
            send.assert_called_once_with(quick_prompt="เปิดเครื่องคิดเลข")
        self.assertFalse(voice.queue_timer.isActive())

    def test_live_final_during_capture_waits_for_send_to_be_ready(self):
        voice, job = self.local_job()
        self.main.worker = None
        self.main.capturing = True
        try:
            with patch.object(self.main, "send", return_value=True) as send:
                voice.handle_event("final", "เปิดเครื่องคิดเลข")
                voice.run_next()
                send.assert_not_called()
                self.main.capturing = False
                desktop.until(lambda: send.called)
                send.assert_called_once_with(quick_prompt="เปิดเครื่องคิดเลข")
        finally:
            self.main.capturing = False

    def test_a_request_during_a_job_waits_for_its_turn(self):
        voice, job = self.local_job()
        with patch.object(self.main.takeover_guard, "fairy_acting", True, create=True):
            self.say(voice, "เปิด Paint แล้วเลือกยางลบ")
        self.say(voice, "")  # Noise in the room
        job.cancel.assert_not_called()
        self.assertEqual(voice.queue, ["เปิด Paint แล้วเลือกยางลบ"])
        with patch.object(self.main, "send", return_value=True) as send:
            self.main.request_finished()
            desktop.until(lambda: send.called)
        send.assert_called_once_with(quick_prompt="เปิด Paint แล้วเลือกยางลบ")
        self.assertEqual(voice.queue, [])

    def test_stop_and_a_failed_job_empty_the_queue(self):
        for end in ("stop", "failed"):
            voice, job = self.local_job()
            self.say(voice, "เปิด Paint แล้วเลือกยางลบ")
            if end == "stop":
                self.say(voice, "หยุด")
                job.cancel.assert_called_once()
            else:
                job.desktop_failed = True
            with patch.object(self.main, "send", return_value=True) as send:
                self.main.request_finished()
                desktop.QTest.qWait(400)
            send.assert_not_called()
            self.assertEqual(voice.queue, [], end)

    def test_the_next_job_waits_until_the_result_is_said(self):
        voice, _ = self.local_job()
        self.main.worker, voice.queue, voice.state = None, ["เปิด Paint"], "speaking"
        with patch.object(self.main, "send", return_value=True) as send:
            voice.run_next()
            send.assert_not_called()
            voice.state = "listening"
            desktop.until(lambda: send.called)
        send.assert_called_once()

    def test_the_stop_button_empties_the_queue(self):
        voice, _ = self.local_job()
        voice.queue = ["เปิด Paint"]
        self.main.stop_response()
        self.assertEqual(voice.queue, [])

    def test_the_local_session_speaks_and_puts_the_setting_back(self):
        self.main.gemini_live_worker = None
        self.store.set_preference("voice_tts", "0")
        window_tools.toggle_live_session(self.main, start_mic=False)
        self.assertEqual(self.store.preference("voice_tts"), "1")
        window_tools.toggle_live_session(self.main)
        self.assertEqual(self.store.preference("voice_tts"), "0")

    def test_the_choices_are_saved_in_settings(self):
        from fairy import control_model

        with (
            patch.object(control_model, "helpers", return_value=[(Provider.GROQ.value, "Groq")]),
            patch.object(control_model, "guides", return_value=[("gemma-4-E4B", "gemma-4-E4B")]),
        ):
            dialog = Settings(self.main, self.store, self.vault, self.store.profile(Provider.LM_STUDIO).provider, self.main.t)
        self.addCleanup(dialog.deleteLater)
        for box, value in ((dialog.live_engine, "gemini"), (dialog.control_helper, Provider.GROQ.value), (dialog.control_guide, "gemma-4-E4B")):
            self.assertEqual(box.currentData(), "")  # Off until chosen
            box.setCurrentIndex(box.findData(value))
        dialog.apply_now()
        self.assertEqual(self.store.preference(window_live.ENGINE), "gemini")
        self.assertEqual(self.store.preference(control_model.HELPER), Provider.GROQ.value)
        self.assertEqual(self.store.preference(control_model.GUIDE), "gemma-4-E4B")


if __name__ == "__main__":
    unittest.main()
