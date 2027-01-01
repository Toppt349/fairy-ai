"""Regression tests for Gemini Live WebSocket client, 720p screen-change streamer, shapes, and Double-Esc."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from PIL import Image
from PySide6.QtCore import QPoint
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import copilot_guide, copilot_overlay, gemini_live, live_audio, live_stream
from fairy.core import DEFAULT_ENDPOINTS, Profile, Provider
from fairy.credentials import Credentials
from fairy.storage import Storage
from fairy.window import MainWindow


class LiveKeepsGoing(unittest.IsolatedAsyncioTestCase):
    def worker(self, playing):
        from types import SimpleNamespace

        from fairy import live_bridge

        async def track():
            return SimpleNamespace(playing=playing, line=lambda: "Song")

        self.enterContext(patch.object(live_bridge, "read_track", track))
        self.enterContext(patch.object(live_bridge.asyncio, "sleep", AsyncMock()))
        return live_bridge, live_bridge.GeminiLiveWorker("k", "m", allow_control=True, audio_live=False, check_music=True)

    async def test_gemini_is_never_told_to_go_on_by_itself(self):
        """Notes after every turn made it talk and act with nobody speaking."""
        import asyncio

        _, worker = self.worker(False)
        client = MagicMock(send_text=AsyncMock())

        async def events():
            yield gemini_live.LiveEvent("user_transcript", text="สวัสดี")
            for _ in range(3):
                yield gemini_live.LiveEvent("turn_complete")

        client.events = events
        await worker._recv_loop(client, asyncio.Event())
        client.send_text.assert_not_awaited()

    def test_gemini_cannot_press_anything_itself(self):
        tools = gemini_live.build_setup_message("m")["setup"]["tools"][0]["functionDeclarations"]
        self.assertEqual({t["name"] for t in tools}, {"screen_task", "draw_overlay", "clear_overlay"})

    async def test_music_is_done_only_when_windows_says_it_plays(self):
        done = gemini_live.ToolCall("1", "task_done", {"summary": "playing"})
        for playing in (False, True):
            _, worker = self.worker(playing)
            await worker._begin("กดเล่นเพลย์ลิสต์ที่ถูกใจ")
            self.assertEqual((await worker._handle_tool(done))["ok"], playing)
            self.assertEqual(bool(worker._goal), not playing)


class LiveModelChoice(unittest.TestCase):
    def test_the_newest_model_that_sees_and_acts_is_chosen(self):
        import asyncio

        import httpx

        names = ("gemini-3.5-transcribe-live", "gemini-transcribe-live-1", "gemini-3.8-live", "gemini-4-live",
                 "gemini-4-live-translate", "gemini-5-live-preview")  # fmt: skip
        reply = {"models": [{"name": f"models/{n}", "supportedGenerationMethods": ["bidiGenerateContent"]} for n in names]}
        real = httpx.AsyncClient
        fake = httpx.MockTransport(lambda request: httpx.Response(200, json=reply))
        with patch.object(gemini_live.httpx, "AsyncClient", lambda **kw: real(transport=fake, **kw)):
            self.assertEqual(asyncio.run(gemini_live.discover_live_model("k")), "models/gemini-4-live")
            reply["models"] += [{"name": "models/gemini-live-1"}, {"name": "models/gemini-live-duplex-1"}]
            self.assertEqual(asyncio.run(gemini_live.discover_live_model("k")), "models/gemini-live-1")

    def test_messages_have_the_form_the_live_api_takes(self):
        self.assertIn("video", gemini_live.build_image_chunk(b"x")["realtimeInput"])
        self.assertIn("audio", gemini_live.build_audio_chunk(b"x")["realtimeInput"])
        setup = gemini_live.build_setup_message("m")["setup"]
        self.assertEqual(setup["generationConfig"]["responseModalities"], ["AUDIO"])
        self.assertIn("contextWindowCompression", setup)
        self.assertEqual(setup["realtimeInputConfig"]["automaticActivityDetection"], {"silenceDurationMs": 500})
        self.assertNotIn("realtimeInputConfig", gemini_live.build_setup_message("m", chat_only=True)["setup"])  # A talk has pauses

class GeminiLivePureTests(unittest.TestCase):
    def test_open_discussion_in_chat_and_live_does_not_enable_tools(self):
        from fairy.persona import OPEN_DISCUSSION, Persona

        self.assertIn(OPEN_DISCUSSION["th"], Persona().instructions())
        for language in ("th", "en"):
            for chat_only in (True, False):
                setup = gemini_live.build_setup_message("m", language=language, chat_only=chat_only)["setup"]
                prompt = setup["systemInstruction"]["parts"][0]["text"]
                self.assertIn(OPEN_DISCUSSION[language], prompt)
                self.assertEqual("tools" in setup, not chat_only)
                if chat_only:
                    self.assertIn("cannot see or control", prompt)

    def test_norm_to_screen_and_norm_callout_clamping(self):
        self.assertEqual(copilot_overlay.norm_to_screen(500, 500, 1920, 1080), (960, 540))
        self.assertEqual(copilot_overlay.norm_to_screen(-50, 1500, 1920, 1080), (0, 1080))
        box = copilot_overlay.norm_callout(
            "box", 500, 500, "ปุ่มบันทึก", screen_w=1000, screen_h=1000, nw=200, nh=100
        )
        self.assertEqual(box.shape, "box")
        self.assertEqual((box.x, box.y, box.width, box.height), (500, 500, 200, 100))

        arrow = copilot_overlay.norm_callout(
            "arrow", 250, 250, "ดูตรงนี้", screen_w=1000, screen_h=1000
        )
        self.assertEqual(arrow.shape, "arrow")

    def test_double_esc_detector(self):
        det = copilot_guide.DoubleEscDetector(window_s=1.0)
        self.assertFalse(det.press(10.0))
        self.assertFalse(det.press(11.5))  # > 1.0s apart
        self.assertTrue(det.press(12.1))  # 0.6s after 11.5 -> triggers!
        self.assertFalse(det.press(12.2))  # reset after trigger

    def test_screen_change_streamer_skips_unchanged_and_sends_on_change_or_heartbeat(self):
        img_dark = Image.new("RGB", (1920, 1080), (20, 24, 32))
        img_bright = Image.new("RGB", (1920, 1080), (220, 230, 240))
        frames = [img_dark, img_dark, img_bright, img_bright]
        idx = {"i": 0}

        def grab():
            img = frames[idx["i"]]
            idx["i"] = min(len(frames) - 1, idx["i"] + 1)
            return img

        streamer = live_stream.ScreenChangeStreamer(
            max_width=1280, change_threshold=0.02, heartbeat_s=8.0, grabber=grab
        )
        f1 = streamer.poll(now=1.0)
        self.assertIsNotNone(f1)
        self.assertEqual(f1.width, 1280)
        self.assertEqual(f1.screen_width, 1920)

        # Identical frame within heartbeat -> skipped!
        self.assertIsNone(streamer.poll(now=2.0))
        # Changed frame -> emitted!
        f3 = streamer.poll(now=3.0)
        self.assertIsNotNone(f3)
        # Same frame after heartbeat (>= 8s) -> emitted!
        f4 = streamer.poll(now=12.0)
        self.assertIsNotNone(f4)

    def test_gemini_live_protocol_setup_validation_and_parsing(self):
        setup = gemini_live.build_setup_message("gemini-2.5-flash", language="th")
        self.assertEqual(setup["setup"]["model"], "models/gemini-2.5-flash")
        tool_names = {d["name"] for d in setup["setup"]["tools"][0]["functionDeclarations"]}
        self.assertIn("draw_overlay", tool_names)
        self.assertNotIn("click_screen", tool_names)  # Every press goes through screen_task

        ok, args = gemini_live.validate_tool_call(
            "draw_overlay",
            {"shape": "box", "x": 1500, "y": -10, "width": 200, "height": 80, "label": "Save"},
        )
        self.assertTrue(ok)
        self.assertEqual((args["x"], args["y"]), (1000.0, 0.0))

        ok_bad, err = gemini_live.validate_tool_call("press_hotkey", {"keys": "alt+f4"})
        self.assertFalse(ok_bad)
        self.assertIn("Blocked", err)

        ok_unk, _ = gemini_live.validate_tool_call("rm_rf", {})
        self.assertFalse(ok_unk)

        ok_drag, d_args = gemini_live.validate_tool_call(
            "drag_screen", {"start_x": -10, "start_y": 200, "end_x": 1200, "end_y": 800}
        )
        self.assertTrue(ok_drag)
        self.assertEqual((d_args["start_x"], d_args["end_x"]), (0.0, 1000.0))

        ok_conf, c_args = gemini_live.validate_tool_call(
            "request_confirmation", {"action_summary": "ส่งอีเมลถึงลูกค้า", "risk_level": "high"}
        )
        self.assertTrue(ok_conf)
        self.assertEqual(c_args["risk_level"], "high")
        self.assertFalse(
            gemini_live.validate_tool_call("request_confirmation", {"action_summary": ""})[0]
        )

        # Full desktop-control tools: open_url, open_app, chain_actions
        ok_url, url_args = gemini_live.validate_tool_call(
            "open_url", {"url": "https://youtube.com"}
        )
        self.assertTrue(ok_url)
        self.assertEqual(url_args["url"], "https://youtube.com")
        self.assertFalse(
            gemini_live.validate_tool_call("open_url", {"url": "file:///C:/win.ini"})[0]
        )

        ok_app, app_args = gemini_live.validate_tool_call("open_app", {"name": "Notepad"})
        self.assertTrue(ok_app)
        self.assertEqual(app_args["name"], "Notepad")

        ok_chain, chain_args = gemini_live.validate_tool_call(
            "chain_actions",
            {
                "steps": [
                    {"tool": "press_hotkey", "args": {"keys": "ctrl+l"}},
                    {"tool": "type_text", "args": {"text": "youtube.com", "enter": True}},
                ]
            },
        )
        self.assertTrue(ok_chain)
        self.assertEqual(len(chain_args["steps"]), 2)
        self.assertFalse(
            gemini_live.validate_tool_call(
                "chain_actions", {"steps": [{"tool": "press_hotkey", "args": {"keys": "alt+f4"}}]}
            )[0]
        )

        # Skydive real-time upgrades: click_control, 5-step chain with open_app, and playbook_context setup
        ok_ctrl, ctrl_args = gemini_live.validate_tool_call("click_control", {"name": "Equals"})
        self.assertTrue(ok_ctrl)
        self.assertEqual(ctrl_args["name"], "Equals")
        ok_5, chain5 = gemini_live.validate_tool_call(
            "chain_actions",
            {
                "steps": [
                    {"tool": "open_app", "args": {"name": "Notepad"}},
                    {"tool": "click_control", "args": {"name": "Text editor"}},
                    {"tool": "type_text", "args": {"text": "hello", "enter": False}},
                    {"tool": "press_hotkey", "args": {"keys": "ctrl+a"}},
                    {"tool": "scroll_screen", "args": {"direction": "down"}},
                ]
            },
        )
        self.assertTrue(ok_5)
        self.assertEqual(len(chain5["steps"]), 5)
        self.assertFalse(
            gemini_live.validate_tool_call(
                "chain_actions",
                {"steps": [{"tool": "scroll_screen", "args": {"direction": "down"}}] * 6},
            )[0]
        )
        setup_pb = gemini_live.build_setup_message(
            "gemini-2.5-flash", language="th", playbook_context="Proven playbooks:\n- open Notepad"
        )
        self.assertIn(
            "Proven playbooks", setup_pb["setup"]["systemInstruction"]["parts"][0]["text"]
        )

        # LiveAudioIO queue + barge-in flush lifecycle (no hardware needed)
        io = live_audio.LiveAudioIO()
        io.play_output(b"\x00\x01" * 100)
        self.assertFalse(io._out_queue.empty())
        io.flush_output()
        self.assertTrue(io._out_queue.empty())
        io.close()

        raw = json.dumps(
            {
                "serverContent": {
                    "modelTurn": {"parts": [{"text": "สวัสดี"}]},
                    "turnComplete": True,
                },
                "toolCall": {
                    "functionCalls": [
                        {
                            "id": "c1",
                            "name": "draw_overlay",
                            "args": {"shape": "arrow", "x": 400, "y": 300, "label": "นี่"},
                        }
                    ]
                },
            }
        )
        events = gemini_live.parse_server_message(raw)
        kinds = [e.kind for e in events]
        self.assertEqual(kinds, ["text", "turn_complete", "tool_call"])
        self.assertEqual(events[2].tool_calls[0].name, "draw_overlay")


class GeminiLiveWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def setUp(self):
        self.base = tempfile.TemporaryDirectory()
        self.addCleanup(self.base.cleanup)
        base = Path(self.base.name)
        self.store = Storage(base / "f.sqlite3")
        self.addCleanup(self.store.close)
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        self.store.set_preference("reply_sound", "0")
        self.store.set_preference("music_island", "0")
        self.store.set_preference("auto_title", "0")
        folder = patch.object(MainWindow, "code_data_dir", staticmethod(lambda: base / "code"))
        folder.start()
        self.addCleanup(folder.stop)
        self.window = MainWindow(self.store, Credentials(f"FairyAI-GemLive-{uuid4()}"))
        self.window.show()
        self.addCleanup(self.window.close)
        QTest.qWait(30)

    def test_overlay_renders_box_and_arrow_shapes_offscreen(self):
        ov = copilot_overlay.CopilotOverlay(motion=False)
        self.addCleanup(ov.shutdown)
        ov.setGeometry(0, 0, 800, 600)
        ov.show_callouts(
            [
                copilot_overlay.Callout(
                    250, 200, "กล่องไฮไลต์", step=1, kind="guide", shape="box", width=160, height=56
                ),
                copilot_overlay.Callout(500, 350, "ลูกศรชี้", step=2, kind="guide", shape="arrow"),
            ],
            duration_ms=4000,
        )
        img = QImage(800, 600, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(QColor(20, 24, 32))
        painter = QPainter(img)
        ov.render(painter, QPoint(0, 0))
        painter.end()
        ov.clear()

    def test_live_copilot_uses_audio_session_instead_of_local_phrase_worker(self):
        from fairy import window_live, window_tools

        profile = Profile.checked(
            Provider.GEMINI, DEFAULT_ENDPOINTS[Provider.GEMINI], "gemini-helium"
        )
        self.store.save_settings(profile, "th", "dark")
        self.window.profile = profile
        self.store.set_preference("web_mode", "auto")
        self.store.set_preference("desktop_control", "1")
        with (
            patch.object(self.window.credentials, "read", return_value="fake-key"),
            patch.object(self.window, "confirm", return_value=True),
            patch.object(window_live.live_bridge, "GeminiLiveWorker") as factory,
            patch.object(self.window.voice, "start") as phrase_start,
            patch.object(self.window.voice, "stop") as phrase_stop,
        ):
            self.assertTrue(window_tools.toggle_live_session(self.window, control=False))
            self.assertTrue(self.window._live_session_cloud)
            self.assertEqual(factory.call_args.args[1], "")
            self.assertTrue(factory.call_args.kwargs["require_audio"])
            phrase_stop.assert_called_once()
            phrase_start.assert_not_called()
            factory.return_value.start.assert_called_once()
            self.assertFalse(window_tools.toggle_live_session(self.window))
            factory.return_value.stop.assert_called_once()

    def test_toggle_gemini_live_requires_key_and_explicit_consent(self):
        # Missing API key -> refuses cleanly
        self.assertFalse(self.window.toggle_gemini_live())
        self.assertIsNone(self.window.gemini_live_worker)

        # With key + model, declining consent -> refuses cleanly
        self.store.save_settings(
            Profile.checked(
                Provider.GEMINI, DEFAULT_ENDPOINTS[Provider.GEMINI], "gemini-2.5-flash"
            ),
            "th",
            "dark",
        )
        with patch.object(self.window.credentials, "read", return_value="fake-test-key"):
            with patch.object(self.window, "confirm", return_value=False) as mock_confirm:
                self.assertFalse(self.window.toggle_gemini_live())
                mock_confirm.assert_called_once()
                self.assertIsNone(self.window.gemini_live_worker)

    def test_gemini_live_draw_and_double_esc_emergency_stop(self):
        self.window._on_gemini_live_draw("arrow", 500, 500, 0, 0, 200, 200, "ชี้ตรงนี้")
        self.assertIsNotNone(self.window.copilot_overlay)
        self.assertEqual(len(self.window.copilot_overlay.callouts), 1)
        callout = self.window.copilot_overlay.callouts[0]
        self.assertEqual(callout.shape, "arrow")
        self.assertIsNotNone(callout.from_x)
        self.assertIsNotNone(callout.from_y)

        # Confirmation slot uses inline Island bar when visible and resolves worker gate cleanly
        fake_live = MagicMock()
        self.window.gemini_live_worker = fake_live
        self.window._on_gemini_live_confirm("ลบไฟล์ทดสอบ", "high")
        if self.window.island.isVisible() and self.window.island.confirm_bar.isVisible():
            self.window.island.approve_btn.click()
        else:
            with patch.object(self.window, "confirm", return_value=True):
                self.window._on_gemini_live_confirm("ลบไฟล์ทดสอบ", "high")
        fake_live.resolve_confirmation.assert_called_once_with(True)
        self.window.gemini_live_worker = None

        fake_worker = MagicMock()
        self.window.worker = fake_worker
        self.window._emergency_stop_all()
        fake_worker.cancel.assert_called_once()
        self.assertEqual(self.window.copilot_overlay.callouts, [])
        self.assertIn("Esc 2 ครั้ง", self.window.status.text())
        self.window.worker = None

        # Speed-coupled FPS: normal=1.0 FPS, fast=2.0 FPS
        self.window.copilot_speed = "normal"
        self.assertEqual(self.window._gemini_live_fps(), 1.0)
        self.window.copilot_speed = "fast"
        self.assertEqual(self.window._gemini_live_fps(), 2.0)


if __name__ == "__main__":
    unittest.main()
