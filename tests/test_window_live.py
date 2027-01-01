"""Regression tests for fairy.window_live (Gemini Live controller + Chat MCP wiring)."""

from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from PySide6.QtWidgets import QApplication

from fairy import mcp_client, window_live
from fairy.core import Failure, FairyError, Profile, Provider


class _FakeTranslator:
    def __init__(self, language: str = "th") -> None:
        self.language = language

    def __call__(self, key: str, **kwargs) -> str:
        return key


def _make_fake_window(*, language: str = "th", island_visible: bool = True, has_ask_confirm: bool = True):
    status = MagicMock()
    island = MagicMock()
    island.isVisible.return_value = island_visible
    if not has_ask_confirm:
        del island.ask_confirmation
    voice = MagicMock()
    overlay = MagicMock()
    return SimpleNamespace(
        t=_FakeTranslator(language),
        status=status,
        island=island,
        voice=voice,
        copilot_overlay=overlay,
        draw_ar=MagicMock(),
        clear_ar=MagicMock(),
        gemini_live_worker=None,
        _gemini_live_buf=[],
        closing=False,
        confirm=MagicMock(return_value=True),
        colors=SimpleNamespace(accent="#38bdf8", violet="#a78bfa"),
        motion_enabled=False,
        store=MagicMock(),
        credentials=MagicMock(),
        mcp_registry=None,
    )


class WindowLiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_confirm_prefers_visible_island_and_resolves_worker(self) -> None:
        win = _make_fake_window(language="th", island_visible=True, has_ask_confirm=True)
        worker = MagicMock()
        win.gemini_live_worker = worker

        captured = {}

        def fake_ask(summary, *, risk_level, callback):
            captured["summary"] = summary
            captured["risk_level"] = risk_level
            captured["callback"] = callback

        win.island.ask_confirmation.side_effect = fake_ask

        window_live.on_gemini_live_confirm(win, "ลบไฟล์รายงาน.docx", "high")

        win.confirm.assert_not_called()
        win.island.ask_confirmation.assert_called_once()
        self.assertEqual(captured["summary"], "ลบไฟล์รายงาน.docx")
        self.assertEqual(captured["risk_level"], "high")

        # Invoking the Island callback resolves the worker confirmation gate cleanly
        captured["callback"](True)
        worker.resolve_confirmation.assert_called_once_with(True)

    def test_confirm_falls_back_to_modal_when_island_hidden_or_unavailable(self) -> None:
        # Case 1: Island is hidden -> falls back to window.confirm
        win_hidden = _make_fake_window(language="en", island_visible=False, has_ask_confirm=True)
        worker1 = MagicMock()
        win_hidden.gemini_live_worker = worker1
        win_hidden.confirm.return_value = False

        window_live.on_gemini_live_confirm(win_hidden, "Send email to client", "high")

        win_hidden.island.ask_confirmation.assert_not_called()
        win_hidden.confirm.assert_called_once()
        worker1.resolve_confirmation.assert_called_once_with(False)

        # Case 2: Island has no ask_confirmation method -> falls back to window.confirm
        win_no_bar = _make_fake_window(language="th", island_visible=True, has_ask_confirm=False)
        worker2 = MagicMock()
        win_no_bar.gemini_live_worker = worker2
        win_no_bar.confirm.return_value = True

        window_live.on_gemini_live_confirm(win_no_bar, "กดปุ่มยืนยัน", "medium")

        win_no_bar.confirm.assert_called_once()
        worker2.resolve_confirmation.assert_called_once_with(True)

        # Case 3: Closing window or no worker -> safe no-op
        win_closing = _make_fake_window(island_visible=True)
        win_closing.closing = True
        win_closing.gemini_live_worker = MagicMock()
        window_live.on_gemini_live_confirm(win_closing, "noop", "low")
        win_closing.island.ask_confirmation.assert_not_called()
        win_closing.confirm.assert_not_called()

    def test_failed_redacts_credentials_and_stops_worker_cleanly(self) -> None:
        win = _make_fake_window()
        secret_key = "AIzaSyTestSecretKey1234567890abcd"
        bearer_tok = "eyJhbGciOiJIUzI1NiJ9.supersecretpayload"
        sk_key = "sk-live-9876543210abcdef"
        worker = MagicMock()
        worker._api_key = secret_key
        win.gemini_live_worker = worker
        win._gemini_live_buf = ["partial"]

        raw_err = (
            f"WebSocket failed at wss://example.test/ws?key={secret_key} "
            f"Authorization: Bearer {bearer_tok} backup={sk_key}"
        )
        window_live.on_gemini_live_failed(win, raw_err)

        # Worker stopped and cleared cleanly
        worker.stop.assert_called_once()
        worker.wait.assert_called_once_with(1500)
        self.assertIsNone(win.gemini_live_worker)
        self.assertEqual(win._gemini_live_buf, [])
        win.copilot_overlay.clear.assert_called_once()
        win.island.clear_confirmation.assert_called_once()

        # No credential strings leaked to status or island
        status_msg = win.status.setText.call_args[0][0]
        island_msg = win.island.say_notice.call_args[0][0]
        for msg in (status_msg, island_msg):
            self.assertIn("Gemini Live:", msg)
            self.assertNotIn(secret_key, msg)
            self.assertNotIn(bearer_tok, msg)
            self.assertNotIn(sk_key, msg)
            self.assertIn("***", msg)

    def test_delta_turn_done_ready_overlay_and_stop(self) -> None:
        win = _make_fake_window()
        window_live.on_gemini_live_ready(win)
        win.status.setText.assert_called_with("mode_chat_hint")  # Live chat does not touch the screen
        win.control_only = True
        window_live.on_gemini_live_ready(win)
        win.status.setText.assert_called_with("gemini_live_on")

        window_live.on_gemini_live_delta(win, "สวัสดี ")
        window_live.on_gemini_live_delta(win, "ค่ะ")
        self.assertEqual(win.voice.stream_delta.call_count, 2)

        window_live.on_gemini_live_turn_done(win)
        self.assertEqual(win._gemini_live_buf, [])
        win.status.setText.assert_called_with("สวัสดี ค่ะ")
        win.island.say_notice.assert_called_with("สวัสดี ค่ะ")

        # Overlay rendering
        window_live.on_gemini_live_overlay(win, "arrow", 500, 500, 0, 0, 200, 200, "ชี้ตรงนี้")
        win.copilot_overlay.show_callouts.assert_called_once()
        target = SimpleNamespace(name="Save")
        window_live.on_gemini_live_found(win, target)
        win.copilot_overlay.clear.assert_called_once()  # One ring at a time
        win.draw_ar.assert_called_once_with([target], "Save")

        # Stop when running
        worker = MagicMock()
        win.gemini_live_worker = worker
        self.assertFalse(window_live.toggle_gemini_live(win))
        worker.stop.assert_called_once()
        self.assertIsNone(win.gemini_live_worker)

        # Missing key refuses cleanly
        win.store.profile.return_value = Profile(Provider.GEMINI, "https://example.test", "gemini-2.5-flash")
        win.credentials.read.side_effect = FairyError(Failure.AUTH)
        self.assertFalse(window_live.toggle_gemini_live(win))

    def test_wire_chat_mcp_attaches_registry_and_approval_gate_only_when_enabled(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            reg = mcp_client.McpRegistry(Path(tmp) / "mcp_servers.json")

            # 1. No mcp_registry on window -> safe no-op
            win = _make_fake_window()
            worker = SimpleNamespace(mcp_registry=None, mcp_approve=None, ask_user=AsyncMock(return_value=True))
            self.assertFalse(window_live.wire_chat_mcp(win, worker))
            self.assertIsNone(worker.mcp_registry)
            self.assertIsNone(worker.mcp_approve)

            # 2. Registry exists, but all servers disabled -> safe no-op
            reg.save([mcp_client.McpServer("fs", "npx", ("-y", "server-fs"), enabled=False)])
            win.mcp_registry = reg
            self.assertFalse(window_live.wire_chat_mcp(win, worker))
            self.assertIsNone(worker.mcp_registry)
            self.assertIsNone(worker.mcp_approve)

            # 3. Registry has at least one enabled server -> wires registry + approval gate
            reg.set_enabled("fs", True)
            self.assertTrue(window_live.wire_chat_mcp(win, worker))
            self.assertIs(worker.mcp_registry, reg)
            self.assertTrue(callable(worker.mcp_approve))

            # Offline means offline: a tool of another program may go online
            offline = SimpleNamespace(mcp_registry=None, mcp_approve=None, offline=True)
            self.assertFalse(window_live.wire_chat_mcp(win, offline))
            self.assertIsNone(offline.mcp_registry)

            # Approval gate delegates to worker.ask_user with warn=True and redacts credentials
            secret = "sk-secret-token-123456789"
            allowed = asyncio.run(
                worker.mcp_approve("mcp", "fs.read_file", f'{{"token": "{secret}", "path": "a.txt"}}', False)
            )
            self.assertTrue(allowed)
            worker.ask_user.assert_awaited_once()
            kind, title, detail, warn = worker.ask_user.await_args.args
            self.assertEqual(kind, "mcp")
            self.assertEqual(title, "fs.read_file")
            self.assertTrue(warn)
            self.assertNotIn(secret, detail)
            self.assertIn("***", detail)

            # Denied approval returns False
            worker.ask_user = AsyncMock(return_value=False)
            self.assertFalse(asyncio.run(worker.mcp_approve("mcp", "fs.write", "{}", True)))

            # Fail-closed when worker lacks ask_user
            bare_worker = SimpleNamespace(mcp_registry=None, mcp_approve=None)
            self.assertTrue(window_live.wire_chat_mcp(win, bare_worker))
            self.assertFalse(asyncio.run(bare_worker.mcp_approve("mcp", "fs.write", "{}", True)))


class LocalLiveSendRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def _make_real_window(self):
        from uuid import uuid4

        from PySide6.QtTest import QTest

        from fairy.credentials import Credentials
        from fairy.storage import Storage
        from fairy.window import MainWindow

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        store = Storage(base / "f.sqlite3")
        self.addCleanup(store.close)
        store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        store.set_preference("desktop_control", "1")
        store.set_preference("live_engine", "")
        store.set_preference("screen_auto", "1")
        store.set_preference("reply_sound", "0")
        store.set_preference("music_island", "0")
        store.set_preference("auto_title", "0")
        store.set_preference("web_mode", "offline")
        patcher = unittest.mock.patch.object(
            MainWindow, "code_data_dir", staticmethod(lambda: base / "code")
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        win = MainWindow(store, Credentials(f"FairyAI-LocalLive-{uuid4()}"))
        win.show()
        self.addCleanup(win.close)
        QTest.qWait(30)
        return win, store

    def test_chess_voice_final_reaches_desktop_once_with_draft(self):
        from unittest.mock import patch

        from fairy import window_tools
        from fairy.freefall import steps
        from fairy.worker import ChatWorker
        from tests import test_desktop as desktop

        win, store = self._make_real_window()
        store.set_preference("voice_auto", "1")
        store.set_preference("desktop_prompt", "0")
        store.set_preference("plan_preview", "0")
        win.select_input_mode(True)
        seen = []

        async def collect(worker, provider):
            seen.append(worker.desktop[0])

        with patch.object(ChatWorker, "run_desktop", collect), patch.object(win.voice, "reply"):
            for count in (1, 2):
                if count == 2:
                    self.assertTrue(window_tools.toggle_live_session(win, start_mic=False, control=True))
                win.input.setPlainText("ข้อความที่พิมพ์ไว้")
                win.voice.handle_event("begin", "")
                win.voice.handle_event("partial", "เล่นหมากลุก")
                self.assertEqual(len(seen), count-1)
                win.voice.handle_event("final", "งั้นเล่นหมากลุกหน้านี้ให้หน่อย")
                desktop.until(lambda: win.worker is None)
                self.assertEqual(len(seen), count)
                self.assertEqual(seen[-1].action, "agent")
                self.assertEqual(steps.going_on(seen[-1].target), ("game", "chess", ""))
                self.assertEqual(win.prompt(), "ข้อความที่พิมพ์ไว้")

    def test_local_live_control_default_and_chat_switch_send(self) -> None:
        from unittest.mock import patch

        from fairy import window_tools
        from fairy.providers import ChatProvider
        from tests import test_desktop as desktop

        win, store = self._make_real_window()
        self.assertFalse(win.control_only)
        # Default Live Co-Pilot with desktop_control='1' enters Control mode (separate from Chat)
        self.assertTrue(window_tools.toggle_live_session(win, start_mic=False))
        self.assertTrue(window_tools.live_session_active(win))
        self.assertTrue(win.control_only)

        # Switching to Chat during Live Co-Pilot keeps voice & manual send working
        window_tools.move_live_session(win, False)
        self.assertTrue(window_tools.live_session_active(win))
        self.assertFalse(win.control_only)

        seen: list[str] = []

        async def fake_stream(provider, messages, **kwargs):
            seen.append(messages[-1].content)
            yield "ตอบกลับปกติค่ะ"

        with patch.object(ChatProvider, "stream", fake_stream):
            # 1) Spoken message via local mic while Local Live Co-Pilot is ON
            win.voice.handle_event("begin", "")
            win.voice.handle_event("final", "สวัสดี ช่วยอธิบายเรื่องนี้หน่อย")
            desktop.until(lambda: win.worker is None and len(seen) == 1)

            # 2) Manual typed message + Send while Local Live Co-Pilot is ON
            win.input.setPlainText("สรุปสั้น ๆ หน่อย")
            self.assertTrue(win.send())
            desktop.until(lambda: win.worker is None and len(seen) == 2)

        self.assertEqual(len(seen), 2)
        self.assertTrue(seen[0].startswith("สวัสดี ช่วยอธิบายเรื่องนี้หน่อย"))
        self.assertTrue(seen[1].startswith("สรุปสั้น ๆ หน่อย"))
        msgs = [m.content for m in store.messages(win.conversation)]
        self.assertIn("สวัสดี ช่วยอธิบายเรื่องนี้หน่อย", msgs)
        self.assertIn("สรุปสั้น ๆ หน่อย", msgs)
        self.assertEqual(sum("ตอบกลับปกติค่ะ" in m for m in msgs), 2)

        # 3) Turning Local Live Co-Pilot OFF cleanly resets state and keeps Send working
        self.assertFalse(window_tools.toggle_live_session(win))
        self.assertFalse(window_tools.live_session_active(win))
        self.assertFalse(win.capturing)
        self.assertFalse(win.voice.pending)

    def test_local_live_finish_voice_window_does_not_drop_quick_prompt(self) -> None:
        from unittest.mock import patch

        from PySide6.QtGui import QImage

        from fairy import screen_ask, window_tools
        from fairy.providers import ChatProvider
        from fairy.screen_ask import WindowTarget
        from tests import test_desktop as desktop

        win, store = self._make_real_window()
        self.assertTrue(window_tools.toggle_live_session(win, start_mic=False, control=False))
        self.assertFalse(win.control_only)
        win.island.entry.clear()
        win.voice.window_target = WindowTarget(101, "demo.exe", "Demo Window")
        win.voice.window_endpoint = win.profile.endpoint

        img = QImage(320, 200, QImage.Format.Format_RGB32)
        img.fill(0xFFEEEEEE)

        async def fake_capture(target):
            return img

        seen: list[str] = []

        async def fake_stream(provider, messages, **kwargs):
            seen.append(messages[-1].content)
            yield "เห็นหน้าต่าง Demo แล้วค่ะ"

        with (
            patch.object(screen_ask, "capture_window", fake_capture),
            patch.object(ChatProvider, "stream", fake_stream),
        ):
            win.voice.handle_event("begin", "")
            win.voice.handle_event("final", "หน้าจอนี้คืออะไร")
            desktop.until(lambda: win.voice_window_worker is None and win.worker is None and len(seen) == 1)

        self.assertEqual(len(seen), 1)
        self.assertTrue(seen[0].startswith("หน้าจอนี้คืออะไร"))
        self.assertFalse(win.capturing)
        self.assertFalse(win.voice.pending)
        msgs = [m.content for m in store.messages(win.conversation)]
        self.assertTrue(any(m.startswith("หน้าจอนี้คืออะไร") for m in msgs))
        self.assertTrue(any("เห็นหน้าต่าง Demo แล้วค่ะ" in m for m in msgs))

    def test_local_live_ignores_own_echo_and_recovers_stuck_capture_on_toggle_off(self) -> None:
        from unittest.mock import patch

        from fairy import window_tools

        win, _store = self._make_real_window()
        self.assertTrue(window_tools.toggle_live_session(win, start_mic=False, control=False))
        win.voice.process = MagicMock()
        win.voice.armed = True
        self.addCleanup(lambda: (setattr(win.voice, "process", None), setattr(win.voice, "armed", False)))

        # Own spoken echo must not cancel an active chat worker
        fake_worker = MagicMock(desktop=None)
        win.worker = fake_worker
        self.addCleanup(setattr, win, "worker", None)
        win.voice.own_words = "สวัสดีค่ะ พร้อมช่วยแล้วค่ะ"
        win.voice.handle_event("final", "พร้อมช่วยแล้วค่ะ")
        fake_worker.cancel.assert_not_called()
        self.assertIsNone(win.pending_steer)
        win.worker = None

        # send_live resets voice.pending when MainWindow.send refuses
        with patch.object(win, "send", return_value=False):
            self.assertFalse(win.voice.send_live("ทดสอบ"))
        self.assertFalse(win.voice.pending)

        # Turning Live OFF clears any stuck capture worker/flags so Send works without restart
        stuck = MagicMock()
        win.voice_window_worker = stuck
        win.capturing = True
        win.voice.pending = True
        win.voice.loosely = "ค้าง"
        self.assertFalse(window_tools.toggle_live_session(win))
        stuck.cancel.assert_called_once()
        self.assertIsNone(win.voice_window_worker)
        self.assertFalse(win.capturing)
        self.assertFalse(win.voice.pending)
        self.assertEqual(win.voice.loosely, "")

    def test_local_live_control_typed_chat_send_switches_to_live_chat_and_partial_keeps_draft(self) -> None:
        from unittest.mock import patch

        from fairy import window_tools
        from fairy.providers import ChatProvider
        from tests import test_desktop as desktop

        win, store = self._make_real_window()
        self.assertTrue(window_tools.toggle_live_session(win, start_mic=False))
        self.assertTrue(win.control_only)

        # Partial speech in live control must not clobber what the user typed in the chat box
        win.input.setPlainText("คำถามที่พิมพ์ไว้")
        win.voice.handle_event("begin", "")
        win.voice.handle_event("partial", "เสียงรบกวนในห้อง")
        self.assertEqual(win.prompt(), "คำถามที่พิมพ์ไว้")

        # Unrecognized loose speech shows clear notice instead of vanishing silently
        win.voice.loosely = "วันนี้อากาศดีจัง"
        win.voice.carry_out("วันนี้อากาศดีจัง", "")
        self.assertIn("วันนี้อากาศดีจัง", win.status.text())

        # Pressing Send on a typed chat message during Live Control switches Live to Chat and sends it
        seen: list[str] = []

        async def fake_stream(provider, messages, **kwargs):
            seen.append(messages[-1].content)
            yield "ตอบคำถามให้แล้วค่ะ"

        with patch.object(ChatProvider, "stream", fake_stream):
            self.assertTrue(win.send())
            desktop.until(lambda: win.worker is None and len(seen) == 1)

        self.assertTrue(window_tools.live_session_active(win))
        self.assertFalse(win.control_only)
        self.assertTrue(seen[0].startswith("คำถามที่พิมพ์ไว้"))
        msgs = [m.content for m in store.messages(win.conversation)]
        self.assertIn("คำถามที่พิมพ์ไว้", msgs)
        self.assertTrue(any("ตอบคำถามให้แล้วค่ะ" in m for m in msgs))


if __name__ == "__main__":
    unittest.main()
