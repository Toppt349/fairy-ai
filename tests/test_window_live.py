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


if __name__ == "__main__":
    unittest.main()
