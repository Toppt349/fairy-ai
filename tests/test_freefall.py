"""Controlled Freefall regression tests. No input is sent to the host."""

import asyncio
import base64
import io
import threading
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image

from fairy import desktop_control, gemini_live
from fairy.agent import Agent, Element, parse_displays, screen_state
from fairy.desktop_errors import ControlError
from fairy.displays import Display
from fairy.freefall import session
from fairy.freefall.events import OSEvent
from fairy.freefall.input import Monitor, chord, dispatch
from fairy.freefall.windows import WindowsBackend, normalize_absolute
from fairy.live_bridge import GeminiLiveWorker

BOXES = [(-800, 0, 0, 600), (0, 0, 800, 600)]


class InputTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.events = []
        self.backend = SimpleNamespace(post=self.events.append, max_type_chars=1000)

    async def send(self, action, **args):
        await dispatch(self.backend, lambda: None, BOXES, action, args)

    async def test_click_and_unicode(self):
        await self.send("Click", loc=(-1, 8), clicks=2, button="right")
        self.assertEqual([e.kind for e in self.events], ["mouse_down", "mouse_up"] * 2)
        self.assertTrue(all(e.button == "right" for e in self.events))
        await self.send("Type", text="ไทย🌙", clear=True, press_enter=True)
        self.assertEqual("".join(e.text or "" for e in self.events), "ไทย🌙")
        self.assertEqual(
            [e.key for e in self.events if e.key],
            ["control", "a", "a", "control", "return", "return"],
        )

    async def test_rejected_before_input(self):
        for tool, options in [
            ("Click", {"loc": [True, 1]}),
            ("Click", {"loc": [800, 599]}),
            ("Type", {"text": "x" * 1001, "loc": [1, 1]}),
            ("Type", {"text": "x", "enter": True}),
            ("Move", {"loc": [0, 1], "from_loc": [-1, 2], "drag": True}),
            ("Scroll", {"direction": "up", "wheel_times": -1}),
            ("Shortcut", {"shortcut": "alt+f4"}),
            ("Shortcut", {"shortcut": "cmd+r"}),
            ("Shortcut", {"shortcut": "ctrl+alt+delete"}),
        ]:
            with self.subTest(tool=tool), self.assertRaises(ValueError):
                await self.send(tool, **options)
        self.assertEqual(self.events, [])
        self.assertEqual(chord("Win+Up"), ["cmd", "up"])

    async def test_long_drag_tracks_end_without_large_jumps(self):
        with patch("fairy.freefall.input.asyncio.sleep", new_callable=AsyncMock):
            await self.send("Drag", from_loc=[790, 590], to_loc=[2, 3])
        path = [(e.x, e.y) for e in self.events if e.kind != "mouse_up"]
        self.assertEqual(path[-1], (2, 3))
        self.assertTrue(all(abs(a - b) <= 24 for p, q in zip(path, path[1:]) for a, b in zip(p, q)))
        self.assertEqual(self.events[-1].kind, "mouse_up")

    async def test_drag_cancel_releases_button(self):
        task = asyncio.create_task(self.send("Drag", from_loc=[1, 1], to_loc=[55, 55]))
        await asyncio.sleep(0)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual([e.kind for e in self.events], ["mouse_down", "mouse_up"])

    async def test_takeover_while_typing(self):
        def check():
            if self.events:
                raise ControlError("desktop_takeover")

        with self.assertRaises(ControlError):
            await dispatch(self.backend, check, BOXES, "Type", {"text": "abc", "press_enter": True})
        self.assertEqual([e.text for e in self.events], ["a"])

    async def test_release_modifier_when_key_fails(self):
        def fail(event):
            if event.key == "c":
                raise OSError
            self.events.append(event)

        self.backend.post = fail
        with self.assertRaises(OSError):
            await self.send("Shortcut", shortcut="ctrl+c")
        self.assertEqual([e.kind for e in self.events], ["key_down", "key_up"])

    def test_user_activity_is_distinct_from_own_events(self):
        shared = Monitor(shared_mouse=True)
        shared.handle("mouse_move", None, False)
        self.assertFalse(shared.stopped.is_set())
        shared.handle("mouse_down", None, False)
        self.assertTrue(shared.stopped.is_set())
        monitor = Monitor()
        monitor.handle("mouse_move", None, True)
        self.assertFalse(monitor.stopped.is_set())
        monitor.handle("mouse_move", None, False)
        self.assertTrue(monitor.stopped.is_set())

    def test_virtual_desktop_round_trip_for_every_pixel(self):
        for span in (1, 600, 1600, 1920, 3840, 7680, 65535, 65536):
            for pixel in range(span):
                x, y = normalize_absolute(pixel - 1920, pixel - 200, -1920, -200, span, span)
                self.assertEqual((x * span // 65536, y * span // 65536), (pixel, pixel))

    def test_stale_point_is_rejected_before_pointer_dispatch(self):
        backend = WindowsBackend.__new__(WindowsBackend)
        backend._virtual_screen = lambda: (0, 0, 1920, 1080)
        backend._dispatch = Mock()
        with self.assertRaises(ValueError):
            backend.post(OSEvent("mouse_down", -1, 500))
        backend._dispatch.assert_not_called()

    async def test_real_windows_encoder_with_mocked_dispatch(self):
        backend = WindowsBackend.__new__(WindowsBackend)
        backend._dispatch = Mock()
        await dispatch(backend, lambda: None, BOXES, "Type", {"text": "ก🌙"})
        calls = backend._dispatch.call_args_list
        self.assertEqual([len(c.args[0]) for c in calls], [2, 4])
        self.assertEqual(calls[0].args[0][0].ki.wScan, ord("ก"))


class SessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_serialization_cancel_and_cleanup(self):
        host = session.Host()
        with (
            patch.object(session, "Session") as factory,
            patch.object(desktop_control, "start_tool_log"),
        ):
            with self.assertRaises(asyncio.CancelledError):
                async with host.connection():
                    with self.assertRaises(ControlError):
                        async with host.connection():
                            self.fail()
                    host.shutdown()
                    factory.return_value.cancelled.set.assert_called_once()
                    raise asyncio.CancelledError
            factory.return_value.release.assert_called_once()
            self.assertFalse(host.lock.locked())

    async def test_denied_confirmation(self):
        with (
            patch.object(session, "Session"),
            patch.object(desktop_control, "start_tool_log"),
            patch.object(desktop_control, "CONSENT_COUNTDOWN", 10),
            patch.object(session, "confirm", return_value=False),
        ):
            with self.assertRaises(ControlError):
                async with session.Host().connection():
                    self.fail()

    def test_contiguous_displays_capture_one_region(self):
        region = (-20, 10, 20, 30)
        pixels = Image.new("RGB", (40, 20))
        with patch("PIL.ImageGrab.grab", return_value=pixels) as capture:
            self.assertIs(session.grab(list(reversed(BOXES)), region), pixels)
        capture.assert_called_once_with(bbox=region, all_screens=True)

    async def test_live_model_discovery_only_selects_bidirectional_audio_models(self):
        import httpx

        real_client = httpx.AsyncClient

        def route(request):
            self.assertEqual(request.headers.get("x-goog-api-key"), "test")
            self.assertNotIn("key=", str(request.url))
            return httpx.Response(
                200,
                json={
                    "models": [
                        {
                            "name": "models/gemini-test-chat",
                            "supportedGenerationMethods": ["generateContent"],
                        },
                        {
                            "name": "models/gemini-live-translate",
                            "supportedGenerationMethods": ["bidiGenerateContent"],
                        },
                        {
                            "name": "models/gemini-live-test",
                            "supportedGenerationMethods": ["bidiGenerateContent"],
                        },
                    ]
                },
            )

        with patch.object(
            gemini_live.httpx,
            "AsyncClient",
            side_effect=lambda **kwargs: real_client(
                transport=httpx.MockTransport(route), **kwargs
            ),
        ):
            self.assertEqual(
                await gemini_live.discover_live_model("test"), "models/gemini-live-test"
            )

    async def test_live_interruption_cancels_pending_action_without_waiting_for_result(self):
        worker = GeminiLiveWorker("test", "test", audio_live=False)
        started, cancelled, finished = asyncio.Event(), asyncio.Event(), asyncio.Event()
        first = gemini_live.ToolCall("old", "type_text", {"text": "old"})
        second = gemini_live.ToolCall("new", "open_app", {"name": "Calculator"})

        async def handle(call):
            if call.call_id == "old":
                started.set()
                try:
                    await asyncio.Future()
                finally:
                    cancelled.set()
            return {"ok": True}

        async def events():
            yield gemini_live.LiveEvent("tool_call", tool_calls=(first,))
            await started.wait()
            yield gemini_live.LiveEvent("interrupted")
            self.assertTrue(cancelled.is_set())
            yield gemini_live.LiveEvent("tool_call", tool_calls=(second,))
            await finished.wait()

        client = Mock()
        client.events = events

        async def respond(*args):
            self.assertEqual(args[0], "new")
            finished.set()

        client.send_tool_response = AsyncMock(side_effect=respond)
        with patch.object(worker, "_handle_tool", side_effect=handle):
            await asyncio.wait_for(worker._recv_loop(client, asyncio.Event()), 2)
        client.send_tool_response.assert_awaited_once()

    async def test_live_discards_frame_when_focus_changes_during_capture(self):
        worker = GeminiLiveWorker("test", "test", audio_live=False)
        client = AsyncMock()
        stop = asyncio.Event()

        def poll(**kwargs):
            stop.set()
            return SimpleNamespace(jpeg=b"unused")

        with (
            patch("fairy.live_bridge.apps.foreground", side_effect=[1, 2]),
            patch("fairy.live_bridge.live_stream.ScreenChangeStreamer") as factory,
        ):
            factory.return_value.poll.side_effect = poll
            await worker._screen_loop(client, stop)
        client.send_image.assert_not_awaited()
        self.assertIsNone(worker._frame_target)

    async def test_interrupted_live_upload_cannot_reauthorize_old_frame(self):
        worker = GeminiLiveWorker("test", "test", audio_live=False)
        client = AsyncMock()
        stop = asyncio.Event()

        async def interrupt(_):
            worker._frame_epoch += 1
            stop.set()

        client.send_image.side_effect = interrupt
        with (
            patch("fairy.live_bridge.apps.foreground", return_value=77),
            patch("fairy.live_bridge.live_stream.ScreenChangeStreamer") as factory,
        ):
            factory.return_value.poll.return_value = SimpleNamespace(
                jpeg=b"test", screen_width=800, screen_height=600
            )
            await worker._screen_loop(client, stop)
        self.assertIsNone(worker._frame_target)
        self.assertEqual(worker._last_screen_size, (0, 0))

    def test_mask_gap(self):
        with patch("PIL.ImageGrab.grab", return_value=Image.new("RGB", (40, 40), "white")) as grab:
            result = session.capture([(0, 0, 40, 40), (80, 0, 120, 40)], None)
        image = Image.open(io.BytesIO(base64.b64decode(result["content"][0]["data"])))
        self.assertEqual(grab.call_count, 2)
        self.assertEqual(image.getpixel((60, 20)), (0, 0, 0))
        self.assertEqual(image.getpixel((10, 20)), (255, 255, 255))

    async def test_real_adapter_observe_focus_and_takeover(self):
        screens = [Display("left", -800, 0, 0, 600, False), Display("main", 0, 0, 800, 600, True)]
        with (
            patch.object(session, "WindowsBackend"),
            patch.object(session.displays, "list_displays", return_value=screens),
            patch.object(session.apps, "foreground", return_value=7) as focus,
        ):
            native = session.Session()
            native.monitor = SimpleNamespace(stopped=threading.Event())
            native.reader.snapshot = AsyncMock(
                return_value='Focused Window:\nDemo  0  Normal  400  200  7\nOpened Windows:\nUI Tree:\n ├── window "Demo"\n │ ├── (-40,90) button "OK"'
            )
            text = desktop_control.snapshot_text(await native.call("Snapshot"))
            self.assertEqual(screen_state(text)[2][0].x, -40)
            self.assertEqual(parse_displays(text)[0], (0, "left", BOXES[0]))
            focus.return_value = 8
            with self.assertRaises(ControlError):
                await native.call("Click", loc=[10, 10])
            native.backend.post.assert_not_called()
            native.monitor.stopped.set()
            with self.assertRaises(ControlError):
                await native.call("Snapshot")

    async def test_repeated_digits_require_stable_button_positions(self):
        native = session.Session.__new__(session.Session)
        native.status = AsyncMock()
        native.call = AsyncMock()
        agent = Agent("99", None, lambda _: None, launcher=Mock())
        agent.bounds = BOXES
        tree = 'Focused Window:\nCalc  0  Normal  400  200  7\nOpened Windows:\nUI Tree:\n ├── window "Calc"\n │ ├── (40,90) button "Nine"'
        controls = [Element(40, 90, "button", "Nine")]
        agent.observe = AsyncMock(side_effect=[tree, tree, tree.replace("(40,90)", "(41,90)")])
        outcome = await agent.click_many(native, [1, 1, 1], controls, "Calc")
        self.assertIn("Stopped after 2 clicks", outcome)
        self.assertEqual(native.call.await_count, 2)

    async def test_live_fails_closed_on_missing_control(self):
        worker = GeminiLiveWorker("", "", allow_control=True, audio_live=False)
        worker._frame_target = 7
        worker._last_screen_size = (800, 600)
        worker._force_frame = asyncio.Event()
        lease = SimpleNamespace(
            status=AsyncMock(), call=AsyncMock(return_value=session.content(""))
        )

        @asynccontextmanager
        async def connect():
            yield lease

        call = gemini_live.ToolCall(
            "a",
            "chain_actions",
            {
                "steps": [
                    {"tool": "click_control", "args": {"name": "Test"}},
                    {"tool": "type_text", "args": {"text": "unwanted", "enter": False}},
                ]
            },
        )
        with (
            patch.object(desktop_control.shared, "connection", connect),
            patch.object(session.apps, "foreground", return_value=7),
        ):
            result = await worker._handle_tool(call)
        self.assertFalse(result["ok"])
        self.assertTrue(worker._force_frame.is_set())
        lease.call.assert_awaited_once_with("Snapshot", use_ui_tree=True)
