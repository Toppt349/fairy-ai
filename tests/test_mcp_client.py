"""Controlled unit tests for fairy.mcp_client (real JSON-RPC 2.0 stdio against a tiny local fake server)."""

import asyncio
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fairy import mcp_client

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
        args = {"msg": "x" * args["long"]} if "long" in args else args
        resp = {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": "ECHO:" + str(args.get("msg", ""))}]}}
    else:
        continue
    sys.stdout.write(json.dumps(resp) + "\\n")
    sys.stdout.flush()
"""


class McpClientTests(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.TemporaryDirectory()
        self.addCleanup(self.base.cleanup)
        self.root = Path(self.base.name)
        self.script = self.root / "fake_mcp.py"
        self.script.write_text(FAKE_SERVER, encoding="utf-8")
        self.registry = mcp_client.McpRegistry(self.root / "mcp_servers.json")

    def test_registry_validates_and_persists_servers(self):
        for bad_name in ("", "bad name", "../evil", "a" * 41):
            with self.assertRaises(mcp_client.McpError):
                mcp_client.McpServer(bad_name, "python").checked()
        with self.assertRaises(mcp_client.McpError):
            mcp_client.McpServer("ok", "python\nrm -rf").checked()

        srv = mcp_client.McpServer("local-test", sys.executable, (str(self.script),), enabled=False)
        self.registry.upsert(srv)
        loaded = self.registry.load()
        self.assertEqual(len(loaded), 1)
        self.assertFalse(loaded[0].enabled)
        self.registry.set_enabled("local-test", True)
        self.assertTrue(self.registry.find("local-test").enabled)
        self.registry.remove("local-test")
        self.assertEqual(self.registry.load(), [])

    def test_a_cmd_file_such_as_npx_starts_and_a_long_answer_is_read(self):
        (self.root / "fairynpx.cmd").write_text(f'@"{sys.executable}" %*\n')
        server = mcp_client.McpServer("demo", "fairynpx", (str(self.script),), enabled=True)
        self.registry.upsert(server)
        with patch.dict(os.environ, {"PATH": f"{self.root};{os.environ['PATH']}"}):
            asyncio.run(mcp_client.learn(self.registry, server, timeout=15.0))
            result = asyncio.run(
                mcp_client.run_tool(self.registry, "demo", "echo", {"long": 300_000}, approved=True)
            )
        self.assertEqual((result.ok, result.error), (True, ""))
        self.assertGreater(len(result.text), 10_000)
        # What was learned is kept, also when the server is switched off and on
        self.registry.set_enabled("demo", False)
        kept = self.registry.set_enabled("demo", True)
        self.assertEqual([(t.server, t.name) for s in kept for t in s.tools], [("demo", "echo")])
        self.assertEqual(self.registry.load(), kept)

    def test_a_server_that_never_answers_is_ended_with_all_it_started(self):
        held = self.root / "held.txt"  # Windows lets nobody delete it while the program that opened it runs
        (self.root / "child.py").write_text(f"import time\nkeep = open({str(held)!r}, 'w')\ntime.sleep(60)\n")
        self.script.write_text(
            f"import subprocess, sys\nsubprocess.run([sys.executable, {str(self.root / 'child.py')!r}])\n"
        )
        server = mcp_client.McpServer("demo", sys.executable, (str(self.script),))
        with self.assertRaises(mcp_client.McpError) as error:
            asyncio.run(mcp_client.probe_server(server, timeout=3.0))
        self.assertEqual(error.exception.code, "timeout")
        self.assertTrue(held.exists())
        until = time.monotonic() + 5
        while held.exists() and time.monotonic() < until:
            try:
                held.unlink()
            except PermissionError:
                time.sleep(0.05)
        self.assertFalse(held.exists())

    def test_probe_and_permissioned_tool_call_against_real_stdio_server(self):
        srv = mcp_client.McpServer("demo", sys.executable, (str(self.script),), enabled=False)
        self.registry.upsert(srv)

        tools = asyncio.run(mcp_client.probe_server(srv, timeout=5.0))
        self.assertEqual(len(tools), 1)
        self.assertEqual(tools[0].name, "echo")

        # Refused without explicit approval
        no_approval = asyncio.run(mcp_client.run_tool(self.registry, "demo", "echo", {"msg": "hi"}, approved=False))
        self.assertFalse(no_approval.ok)
        self.assertEqual(no_approval.error, "approval_required")

        # Refused while server is disabled
        disabled = asyncio.run(mcp_client.run_tool(self.registry, "demo", "echo", {"msg": "hi"}, approved=True))
        self.assertFalse(disabled.ok)
        self.assertEqual(disabled.error, "disabled")

        # Succeeds once enabled + approved, and fences output as untrusted data
        self.registry.set_enabled("demo", True)
        res = asyncio.run(mcp_client.run_tool(self.registry, "demo", "echo", {"msg": "สวัสดี"}, approved=True))
        self.assertTrue(res.ok)
        self.assertIn("Untrusted MCP tool output", res.text)
        self.assertIn("ECHO:สวัสดี", res.text)


if __name__ == "__main__":
    unittest.main()
