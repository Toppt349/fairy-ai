"""Controlled unit tests for fairy.mcp_bridge and ChatWorker [[MCP: ...]] wiring."""

import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication

from fairy import mcp_bridge, mcp_client
from fairy.core import Message
from fairy.worker import ChatWorker

FAKE_SERVER = """
import json, sys
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    msg = json.loads(line)
    method = msg.get("method")
    req_id = msg.get("id")
    if method == "initialize":
        resp = {"jsonrpc": "2.0", "id": req_id, "result": {"protocolVersion": "2024-11-05", "capabilities": {}}}
    elif method == "tools/list":
        resp = {"jsonrpc": "2.0", "id": req_id, "result": {"tools": [
            {"name": "echo", "description": "Echo input text", "inputSchema": {"type": "object"}}
        ]}}
    elif method == "tools/call":
        args = msg.get("params", {}).get("arguments", {})
        resp = {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": "ECHO:" + str(args.get("msg", ""))}]}}
    else:
        continue
    sys.stdout.write(json.dumps(resp) + "\\n")
    sys.stdout.flush()
"""


class FakeProvider:
    def __init__(self, responses: list[list[str]]) -> None:
        self.responses = list(responses)
        self.seen_contexts: list[list[Message]] = []

    async def stream(self, context: list[Message], **_kwargs):
        self.seen_contexts.append(list(context))
        chunks = self.responses.pop(0) if self.responses else []
        for chunk in chunks:
            yield chunk


class McpBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.base = tempfile.TemporaryDirectory()
        self.addCleanup(self.base.cleanup)
        self.root = Path(self.base.name)
        self.script = self.root / "fake_mcp.py"
        self.script.write_text(FAKE_SERVER, encoding="utf-8")
        self.registry = mcp_client.McpRegistry(self.root / "mcp_servers.json")

    def test_parse_mcp_call_valid_and_invalid(self):
        # Valid with JSON dict args
        self.assertEqual(
            mcp_bridge.parse_mcp_call('[[MCP: demo.echo {"msg": "สวัสดี", "n": 2}]]'),
            ("demo", "echo", {"msg": "สวัสดี", "n": 2}),
        )
        # Valid with multiline JSON and surrounding whitespace
        self.assertEqual(
            mcp_bridge.parse_mcp_call('  [[MCP: srv_1.tools/run {\n  "a": {"b": true}\n}]]  '),
            ("srv_1", "tools/run", {"a": {"b": True}}),
        )
        # Valid with no args -> defaults to {}
        self.assertEqual(
            mcp_bridge.parse_mcp_call("[[MCP: demo.ping]]"),
            ("demo", "ping", {}),
        )
        # Malformed JSON -> None
        self.assertIsNone(mcp_bridge.parse_mcp_call("[[MCP: demo.echo {not valid json}]]"))
        self.assertIsNone(mcp_bridge.parse_mcp_call('[[MCP: demo.echo {"a": 1]]'))
        # Non-dict args -> None
        self.assertIsNone(mcp_bridge.parse_mcp_call("[[MCP: demo.echo [1, 2, 3]]]"))
        self.assertIsNone(mcp_bridge.parse_mcp_call('[[MCP: demo.echo "hello"]]'))
        self.assertIsNone(mcp_bridge.parse_mcp_call("[[MCP: demo.echo 42]]"))
        # Plain text / empty -> None
        self.assertIsNone(mcp_bridge.parse_mcp_call("สวัสดีค่ะ"))
        self.assertIsNone(mcp_bridge.parse_mcp_call(""))
        self.assertIsNone(mcp_bridge.parse_mcp_call("[[MCP: ../evil.tool]]"))

    def test_capabilities_note(self):
        self.assertEqual(mcp_bridge.capabilities_note([]), "")
        tools = [
            mcp_client.McpTool("demo", "echo", "Echo input text", {"type": "object"}),
            mcp_client.McpTool("notes", "list", "List saved notes", {}),
        ]
        note = mcp_bridge.capabilities_note(tools)
        self.assertIn("demo.echo", note)
        self.assertIn("Echo input text", note)
        self.assertIn("notes.list", note)
        self.assertIn('[[MCP: server.tool {"key":"value"}]]', note)
        self.assertIn("approve", note.lower())
        schema = {"properties": {"path": {}, "head": {}}, "required": ["path"]}
        note = mcp_bridge.capabilities_note([mcp_client.McpTool("fs", "read", "Read a file", schema)])
        self.assertIn("fs.read(path, head?): Read a file", note)  # A model cannot guess what a tool wants

    def test_execute_mcp_call_checks_enabled_and_approval_gate(self):
        srv = mcp_client.McpServer("demo", sys.executable, (str(self.script),), enabled=False)
        self.registry.upsert(srv)

        approval_calls = []

        async def approve_yes(kind, title, detail, warn):
            approval_calls.append((kind, title, detail, warn))
            return True

        async def approve_no(kind, title, detail, warn):
            approval_calls.append((kind, title, detail, warn))
            return False

        # Unknown server -> not_found before asking approval
        missing = asyncio.run(
            mcp_bridge.execute_mcp_call(self.registry, ("ghost", "echo", {}), approve_yes)
        )
        self.assertFalse(missing.ok)
        self.assertEqual(missing.error, "not_found")
        self.assertEqual(approval_calls, [])

        # Disabled server -> disabled before asking approval
        disabled = asyncio.run(
            mcp_bridge.execute_mcp_call(self.registry, ("demo", "echo", {"msg": "hi"}), approve_yes)
        )
        self.assertFalse(disabled.ok)
        self.assertEqual(disabled.error, "disabled")
        self.assertEqual(approval_calls, [])

        # Enable server
        self.registry.set_enabled("demo", True)

        # None approve callback -> approval_required
        no_cb = asyncio.run(
            mcp_bridge.execute_mcp_call(self.registry, ("demo", "echo", {"msg": "hi"}), None)
        )
        self.assertFalse(no_cb.ok)
        self.assertEqual(no_cb.error, "approval_required")

        # Denied approval -> approval_required
        denied = asyncio.run(
            mcp_bridge.execute_mcp_call(self.registry, ("demo", "echo", {"msg": "hi"}), approve_no)
        )
        self.assertFalse(denied.ok)
        self.assertEqual(denied.error, "approval_required")
        self.assertEqual(len(approval_calls), 1)
        self.assertEqual(approval_calls[0][0], "mcp")
        self.assertEqual(approval_calls[0][1], "demo.echo")
        self.assertEqual(json.loads(approval_calls[0][2]), {"msg": "hi"})
        self.assertTrue(approval_calls[0][3])

        # Approved call -> real stdio MCP execution with untrusted fencing
        approval_calls.clear()
        ok_res = asyncio.run(
            mcp_bridge.execute_mcp_call(
                self.registry, ("demo", "echo", {"msg": "สวัสดี"}), approve_yes
            )
        )
        self.assertTrue(ok_res.ok)
        self.assertEqual(len(approval_calls), 1)
        self.assertIn("Untrusted MCP tool output (demo.echo)", ok_res.text)
        self.assertIn("ECHO:สวัสดี", ok_res.text)

    def test_chat_worker_mcp_approved_flow(self):
        srv = mcp_client.McpServer("demo", sys.executable, (str(self.script),), enabled=True)
        self.registry.upsert(srv)

        provider = FakeProvider(
            [
                ["[", "[", "MCP:", ' demo.echo {"msg": "ทดสอบ"}]]'],
                ["ผลลัพธ์จากเครื่องมือคือ ", "ECHO:ทดสอบ ค่ะ"],
            ]
        )
        approvals = []

        async def approve(kind, title, detail, warn):
            approvals.append((kind, title, detail, warn))
            return True

        worker = ChatWorker(
            provider,
            [Message("user", "ช่วยเรียก echo คำว่า ทดสอบ")],
            mcp_registry=self.registry,
            mcp_approve=approve,
        )
        worker.operation.close()  # We drive stream_answer directly in this test
        asyncio.run(worker.stream_answer(provider, [Message("user", "ช่วยเรียก echo คำว่า ทดสอบ")]))

        self.assertEqual(len(approvals), 1)
        self.assertEqual(approvals[0][:2], ("mcp", "demo.echo"))
        self.assertEqual(len(provider.seen_contexts), 2)
        followup_msg = provider.seen_contexts[1][-1].content
        self.assertIn("Untrusted MCP tool output (demo.echo)", followup_msg)
        self.assertIn("ECHO:ทดสอบ", followup_msg)
        self.assertEqual(worker.answer(), "ผลลัพธ์จากเครื่องมือคือ ECHO:ทดสอบ ค่ะ")

    def test_chat_worker_mcp_denied_flow(self):
        srv = mcp_client.McpServer("demo", sys.executable, (str(self.script),), enabled=True)
        self.registry.upsert(srv)

        provider = FakeProvider(
            [
                ['[[MCP: demo.echo {"msg": "secret"}]]'],
                ["should not be called"],
            ]
        )

        async def deny(kind, title, detail, warn):
            return False

        worker = ChatWorker(
            provider,
            [Message("user", "ช่วยเรียก echo")],
            mcp_registry=self.registry,
            mcp_approve=deny,
        )
        worker.operation.close()
        asyncio.run(worker.stream_answer(provider, [Message("user", "ช่วยเรียก echo")]))

        self.assertEqual(len(provider.seen_contexts), 1)
        self.assertIn("demo.echo", worker.answer())
        self.assertIn("ยกเลิก", worker.answer())

    def test_chat_worker_normal_reply_unaffected_by_mcp_registry(self):
        srv = mcp_client.McpServer("demo", sys.executable, (str(self.script),), enabled=True)
        self.registry.upsert(srv)

        provider = FakeProvider([["สวัสดี", "ค่ะ"]])
        called = False

        async def approve(*_args):
            nonlocal called
            called = True
            return True

        worker = ChatWorker(
            provider,
            [Message("user", "ทักทาย")],
            mcp_registry=self.registry,
            mcp_approve=approve,
        )
        worker.operation.close()
        asyncio.run(worker.stream_answer(provider, [Message("user", "ทักทาย")]))

        self.assertFalse(called)
        self.assertEqual(worker.answer(), "สวัสดีค่ะ")


if __name__ == "__main__":
    unittest.main()
