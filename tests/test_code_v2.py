"""Regression tests for CodeAgent web tool & images, CodePage /compact & image paste, and McpDialog UI."""

import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import mcp_client, window_tools
from fairy.code_tools import Workspace
from fairy.code_ui import Approval
from fairy.coder import CodeAgent
from fairy.core import Profile, Provider
from fairy.credentials import Credentials
from fairy.mcp_ui import McpDialog
from fairy.providers import ChatProvider
from fairy.storage import Storage
from fairy.widgets import label
from fairy.window import MainWindow
from tests.test_mcp_client import FAKE_SERVER


class FakeProvider:
    def __init__(self, replies):
        self.replies = list(replies)
        self.seen_images = []

    async def stream(self, history, *, system=None):
        if history and history[0].images:
            self.seen_images.append(history[0].images)
        text = self.replies.pop(0) if self.replies else '{"do":"done","answer":"ok"}'
        yield text


class CodeV2Tests(unittest.TestCase):
    def test_coder_web_action_fences_results_and_forwards_images(self):
        with tempfile.TemporaryDirectory() as folder:
            ws = Workspace(Path(folder), Path(folder) / ".data")
            fake = FakeProvider(
                [
                    json.dumps({"do": "web", "query": "python 3.12 release"}),
                    json.dumps({"do": "done", "say": "checked"}),
                ]
            )
            seen_queries = []

            async def web_search(q):
                seen_queries.append(q)
                return "- Python 3.12 (https://python.org): released"

            async def approve(*_):
                return True

            events = []
            agent = CodeAgent(
                "check python version",
                fake,
                ws,
                approve,
                lambda *_: None,
                emit=events.append,
                images=(b"\xff\xd8\xff\xe0test",),
                web_search=web_search,
            )
            out = asyncio.run(agent.run())
            self.assertIn("checked", out)
            self.assertEqual(seen_queries, ["python 3.12 release"])
            self.assertGreaterEqual(len(fake.seen_images), 1)
            results = [e for e in events if e.get("type") == "result"]
            self.assertTrue(any("Untrusted web results" in e.get("output", "") for e in results))

    def test_coder_web_action_refused_when_disabled(self):
        with tempfile.TemporaryDirectory() as folder:
            ws = Workspace(Path(folder), Path(folder) / ".data")
            fake = FakeProvider(
                [
                    json.dumps({"do": "web", "query": "test"}),
                    json.dumps({"do": "done", "answer": "ok"}),
                ]
            )
            events = []
            agent = CodeAgent("x", fake, ws, lambda *_: True, lambda *_: None, emit=events.append, web_search=None)
            asyncio.run(agent.run())
            results = [e for e in events if e.get("type") == "result"]
            self.assertTrue(any(not e.get("ok") for e in results))


class CodePageAndMcpUiTests(unittest.TestCase):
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
        self.window = MainWindow(self.store, Credentials(f"FairyAI-V2-{uuid4()}"))
        self.window.show()
        self.addCleanup(self.window.close)
        QTest.qWait(30)

    def test_code_page_compact_and_paste_image(self):
        page = self.window.code_page
        page.session["turns"] = [
            {"task": "first", "events": [], "answer": "done 1", "state": "complete", "mode": "ask"},
            {"task": "second", "events": [], "answer": "done 2", "state": "complete", "mode": "ask"},
        ]
        page.command("/compact")
        self.assertEqual(len(page.session["turns"]), 1)
        self.assertIn("first", page.session["turns"][0]["answer"])

        img = QImage(32, 32, QImage.Format.Format_RGB32)
        img.fill(QColor("#3aa0ff"))
        self.assertTrue(page.paste_image(img))
        self.assertEqual(len(page.pasted_images), 1)
        self.assertTrue(page.pasted_images[0].startswith(b"\xff\xd8\xff"))

    def test_mcp_dialog_add_toggle_remove_and_window_briefing(self):
        reg = mcp_client.McpRegistry(Path(self.base.name) / "mcp.json")
        dlg = McpDialog(self.window, registry=reg)
        dlg.show()
        self.addCleanup(dlg.close)
        dlg.name_input.setText("demo")
        dlg.cmd_input.setText("python")
        dlg.args_input.setText(r'-V D:\docs "D:\my docs"')
        dlg.add_server()
        self.assertEqual([s.args for s in reg.load()], [("-V", r"D:\docs", r"D:\my docs")])
        dlg.toggle_server("demo", True)
        self.assertTrue(reg.find("demo").enabled)
        dlg.remove_server("demo")
        self.assertEqual(reg.load(), [])

        text = window_tools.briefing_text(self.window)
        self.assertIn("สรุปประจำวัน", text)

    def wait(self, done):
        for _ in range(1500):
            if done():
                return
            QTest.qWait(10)
        self.fail("never came")

    def test_a_tool_switched_on_in_the_window_is_used_by_the_chat_after_a_yes(self):
        script = Path(self.base.name) / "fake_mcp.py"
        script.write_text(FAKE_SERVER, encoding="utf-8")
        reg = self.window.mcp_registry = mcp_client.McpRegistry(Path(self.base.name) / "mcp.json")
        for name in ("one", "two"):
            reg.upsert(mcp_client.McpServer(name, sys.executable, (str(script),)))
        dlg = McpDialog(self.window, registry=reg)
        dlg.toggle_server("one", True)
        dlg.toggle_server("two", True)  # While the first is still being asked
        self.wait(lambda: all(s.tools for s in reg.load()))
        self.wait(lambda: not dlg.probe_worker)

        told, asked = [], []

        async def reply(provider, messages, **_):
            told.append((provider.desktop_context, messages[-1].content))
            yield '[[MCP: two.echo {"msg": "สวัสดี"}]]' if len(told) == 1 else "เสร็จแล้ว"

        def yes(box):
            asked.append([w.text() for w in box.findChildren(type(label("")))])
            return Approval.DialogCode.Accepted

        self.store.set_preference("web_mode", "off")
        with patch.object(ChatProvider, "stream", reply), patch.object(Approval, "exec", yes):
            self.window.send(quick_prompt="ใช้ two ทักทายหน่อย")
            self.wait(lambda: self.window.worker is None)
        self.assertIn("two.echo", told[0][0])
        self.assertIn("ECHO:สวัสดี", told[1][1])
        self.assertIn("two.echo", " ".join(asked[0]))
        self.assertNotIn("โฟลเดอร์โปรเจกต์", " ".join(asked[0]))
        said = self.store.messages(self.window.conversation)[-1].content
        self.assertTrue(said.startswith("เสร็จแล้ว"), said)  # At times she adds a line of her own
        self.assertEqual(self.window.last_route.kind, "mcp")

        # Off, or offline: the chat hears of no tool
        told.clear()
        for name in ("one", "two"):
            reg.set_enabled(name, False)
        with patch.object(ChatProvider, "stream", reply):
            told.append(None)
            self.window.send(quick_prompt="สวัสดี")
            self.wait(lambda: self.window.worker is None)
        self.assertNotIn("two.echo", told[1][0])


if __name__ == "__main__":
    unittest.main()
