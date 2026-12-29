"""Mocked unit tests for Qt-free Chrome/Edge CDP browser automation (`fairy.browser_cdp`)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

from fairy import browser_cdp
from fairy.browser_cdp import (
    DEFAULT_PORT,
    CDPClient,
    CDPError,
    CDPSecurityError,
    discover_tabs,
    is_loopback_ws_url,
    parse_elements,
    validate_loopback_ws_url,
)
from fairy.tls import trusted


class FakeWebSocket:
    """In-memory mock WebSocket recording outbound CDP JSON-RPC messages."""

    def __init__(self, responses: list[dict] | None = None) -> None:
        self.sent: list[dict] = []
        self._queue: list[dict] = list(responses or [])
        self.closed = False

    async def send(self, raw: str) -> None:
        msg = json.loads(raw)
        self.sent.append(msg)

    async def recv(self) -> str:
        if self._queue:
            item = self._queue.pop(0)
            return json.dumps(item)
        # Default: echo an empty successful result for the latest sent id
        last_id = self.sent[-1]["id"] if self.sent else 1
        return json.dumps({"id": last_id, "result": {}})

    async def close(self) -> None:
        self.closed = True


class LoopbackAndSecurityTests(unittest.TestCase):
    def test_module_is_qt_free(self) -> None:
        # Importing fairy.browser_cdp must never require PySide6
        self.assertNotIn("PySide6", browser_cdp.__dict__)
        src = Path(browser_cdp.__file__).read_text(encoding="utf-8")
        self.assertNotIn("PySide6", src)
        self.assertNotIn("PyQt", src)

    def test_loopback_ws_url_enforcement(self) -> None:
        valid = f"ws://127.0.0.1:{DEFAULT_PORT}/devtools/page/TAB123"
        self.assertEqual(validate_loopback_ws_url(valid), valid)
        self.assertTrue(is_loopback_ws_url(valid))

        rejected = [
            "",
            "wss://127.0.0.1:9222/devtools/page/1",
            "http://127.0.0.1:9222/json/list",
            "ws://localhost:9222/devtools/page/1",
            "ws://[::1]:9222/devtools/page/1",
            "ws://127.0.0.2:9222/devtools/page/1",
            "ws://192.168.1.50:9222/devtools/page/1",
            "ws://evil.example.com:9222/devtools/page/1",
            "ws://user:pass@127.0.0.1:9222/devtools/page/1",
            "ws://127.0.0.1/devtools/page/1",  # missing port
            "ws://127.0.0.1:9222/devtools/../secret",
            "ws://127.0.0.1:9222/devtools/page/1\nX-Inject: 1",
        ]
        for bad in rejected:
            with self.subTest(ws_url=bad):
                self.assertFalse(is_loopback_ws_url(bad))
                with self.assertRaises(ValueError):
                    CDPClient(bad)

    def test_parse_elements_youtube_priority_and_secret_detection(self) -> None:
        raw = [
            # Sidebar nav link (top-left, not in main)
            {
                "tag": "a",
                "role": "link",
                "name": "Subscriptions",
                "x": 80,
                "y": 160,
                "is_secret": False,
                "in_main": False,
            },
            # YouTube video card #2 (lower row in main)
            {
                "tag": "a",
                "role": "link",
                "name": "Lo-fi\x00 Chill\u202e Beats 2026",
                "x": 640,
                "y": 420,
                "is_secret": False,
                "in_main": True,
            },
            # YouTube video card #1 (upper row in main)
            {
                "tag": "a",
                "role": "link",
                "name": "First Main Video Title",
                "x": 360,
                "y": 240,
                "is_secret": False,
                "in_main": True,
            },
            # Password input (even if JS didn't set is_secret, Python catches it!)
            {
                "tag": "input",
                "role": "textbox",
                "name": "Enter your password",
                "input_type": "password",
                "x": 500,
                "y": 300,
                "is_secret": False,
                "in_main": True,
            },
            # Thai OTP / credit card field
            {
                "tag": "input",
                "role": "textbox",
                "name": "กรอกรหัสยืนยัน OTP",
                "x": 500,
                "y": 350,
                "is_secret": False,
                "in_main": True,
            },
            {
                "tag": "input",
                "role": "textbox",
                "name": "เลขบัตรเครดิต",
                "autocomplete": "cc-number",
                "x": 500,
                "y": 380,
                "is_secret": False,
                "in_main": True,
            },
        ]
        parsed = parse_elements(raw, limit=40)
        self.assertEqual(len(parsed), 6)
        # Main content comes before sidebar nav
        self.assertEqual(parsed[0]["index"], 1)
        self.assertEqual(parsed[0]["name"], "First Main Video Title")
        self.assertFalse(parsed[0]["is_secret"])
        # Control chars & bidi override stripped from untrusted DOM text
        lofi = next(e for e in parsed if "Lo-fi" in e["name"])
        self.assertEqual(lofi["name"], "Lo-fi Chill Beats 2026")
        # Sidebar nav is placed after all main content elements
        self.assertEqual(parsed[-1]["name"], "Subscriptions")
        self.assertEqual(parsed[-1]["index"], 6)
        # Secret fields flagged
        secrets = {e["name"]: e["is_secret"] for e in parsed}
        self.assertTrue(secrets["Enter your password"])
        self.assertTrue(secrets["กรอกรหัสยืนยัน OTP"])
        self.assertTrue(secrets["เลขบัตรเครดิต"])


class DiscoverTabsTests(unittest.IsolatedAsyncioTestCase):
    async def test_direct_browser_click_rechecks_document_before_using_css_point(self):
        from fairy.agent import Element

        rect = (-1500, 200, -300, 1100)
        binding = (7, rect, "ws://127.0.0.1:9222/devtools/page/1", "Demo", "https://example.org/", 1)
        raw = dict(title="Demo", width=800, height=600, scale=1.5, href=binding[4], epoch=1,
                   items=[dict(role="button", name="OK", x=100, y=80)])
        hit = Element(-1350, 320, "button", "OK")
        with (
            patch("fairy.apps.foreground", return_value=7),
            patch.object(browser_cdp, "_viewport_rect", return_value=rect),
            patch.object(browser_cdp, "_focused_page", return_value=raw),
            patch.object(CDPClient, "connect", AsyncMock()),
            patch.object(CDPClient, "click", AsyncMock()) as click,
        ):
            self.assertTrue(await browser_cdp.click_verified(binding, hit, lambda: None))
            raw["epoch"] = 2
            self.assertFalse(await browser_cdp.click_verified(binding, hit, lambda: None))
            click.assert_awaited_once_with(100, 80)

    async def test_snapshot_rejects_ambiguous_or_unmatched_tab(self):
        tab = dict(title="Demo", ws_url="ws://127.0.0.1:9222/devtools/page/1")
        with (
            patch.object(browser_cdp, "_CDP_MISS_UNTIL", 0),
            patch.object(browser_cdp, "discover_tabs", return_value=[tab, tab]),
            patch.object(browser_cdp, "CDPClient") as client,
        ):
            self.assertIsNone(await browser_cdp.cdp_snapshot("Demo - Google Chrome"))
            self.assertIsNone(await browser_cdp.cdp_snapshot("Missing - Google Chrome"))
            client.assert_not_called()

    def test_browser_snapshot_maps_css_to_physical_pixels(self):
        raw = dict(title="Demo", width=800, height=600, scale=1.5,
                   items=[dict(role="button", name="OK", x=100, y=80)])
        rect = (-1500, 200, -300, 1100)
        item, = browser_cdp._desktop_elements(raw, rect, "Demo")
        self.assertEqual((item["x"], item["y"]), (-1350, 320))
        self.assertFalse(browser_cdp._desktop_elements(raw, rect, "Other"))
        self.assertFalse(browser_cdp._desktop_elements(raw | {"scale": 1}, rect, "Demo"))

    async def test_discover_tabs_filters_pages_and_loopback_only(self) -> None:
        sample = [
            {
                "id": "PAGE-1",
                "type": "page",
                "title": "YouTube\x07 - Music",
                "url": "https://www.youtube.com/",
                "webSocketDebuggerUrl": "ws://127.0.0.1:9222/devtools/page/PAGE-1",
            },
            {
                "id": "SW-1",
                "type": "service_worker",
                "title": "sw.js",
                "url": "https://www.youtube.com/sw.js",
                "webSocketDebuggerUrl": "ws://127.0.0.1:9222/devtools/worker/SW-1",
            },
            {
                "id": "REMOTE-BAD",
                "type": "page",
                "title": "Spoofed Remote",
                "url": "https://evil.example/",
                "webSocketDebuggerUrl": "ws://192.168.1.9:9222/devtools/page/REMOTE-BAD",
            },
        ]

        fake_resp = MagicMock()
        fake_resp.status_code = 200
        fake_resp.json.return_value = sample

        fake_client = AsyncMock()
        fake_client.get.return_value = fake_resp
        fake_client.__aenter__.return_value = fake_client
        fake_client.__aexit__.return_value = None

        with patch("fairy.browser_cdp.httpx.AsyncClient", return_value=fake_client) as mock_cls:
            tabs = await discover_tabs(port=9222, timeout=0.6)

        mock_cls.assert_called_once_with(timeout=0.6, trust_env=False, verify=trusted(), follow_redirects=False)
        fake_client.get.assert_awaited_once_with("http://127.0.0.1:9222/json/list")
        self.assertEqual(
            tabs,
            [
                {
                    "id": "PAGE-1",
                    "title": "YouTube - Music",
                    "url": "https://www.youtube.com/",
                    "ws_url": "ws://127.0.0.1:9222/devtools/page/PAGE-1",
                }
            ],
        )

    async def test_discover_tabs_offline_and_timeout_fallback(self) -> None:
        for exc in (httpx.ConnectError("Connection refused"), httpx.ReadTimeout("Timed out")):
            fake_client = AsyncMock()
            fake_client.get.side_effect = exc
            fake_client.__aenter__.return_value = fake_client
            fake_client.__aexit__.return_value = None

            with patch("fairy.browser_cdp.httpx.AsyncClient", return_value=fake_client):
                tabs = await discover_tabs(port=9222, timeout=0.2)
            self.assertEqual(tabs, [])

    async def test_discover_tabs_rejects_invalid_port(self) -> None:
        for bad_port in (0, -1, 70000, True):
            with self.assertRaises(ValueError):
                await discover_tabs(port=bad_port)  # type: ignore[arg-type]


class CDPClientTests(unittest.IsolatedAsyncioTestCase):
    WS_URL = "ws://127.0.0.1:9222/devtools/page/TESTTAB"

    async def _connected_client(self, responses: list[dict] | None = None) -> tuple[CDPClient, FakeWebSocket]:
        fake_ws = FakeWebSocket(responses)
        client = CDPClient(self.WS_URL)
        with patch("websockets.connect", new=AsyncMock(return_value=fake_ws)):
            await client.connect()
        return client, fake_ws

    async def test_list_elements_and_secret_click_blocked(self) -> None:
        responses = [
            # Interleaved CDP event that must be skipped
            {"method": "Runtime.consoleAPICalled", "params": {}},
            {
                "id": 1,
                "result": {
                    "result": {
                        "type": "object",
                        "value": [
                            {
                                "tag": "a",
                                "role": "link",
                                "name": "Video 1",
                                "x": 400,
                                "y": 250,
                                "is_secret": False,
                                "in_main": True,
                            },
                            {
                                "tag": "input",
                                "role": "textbox",
                                "name": "Password",
                                "input_type": "password",
                                "x": 520,
                                "y": 310,
                                "is_secret": True,
                                "in_main": True,
                            },
                        ],
                    }
                },
            },
        ]
        client, fake_ws = await self._connected_client(responses)
        elements = await client.list_elements(limit=20)
        self.assertEqual(len(elements), 2)
        self.assertEqual(fake_ws.sent[0]["method"], "Runtime.evaluate")
        self.assertTrue(fake_ws.sent[0]["params"]["returnByValue"])

        secret_el = elements[1]
        self.assertTrue(secret_el["is_secret"])

        # Attempting to click secret coordinates or element raises CDPSecurityError
        with self.assertRaises(CDPSecurityError):
            await client.click(secret_el["x"], secret_el["y"])
        with self.assertRaises(CDPSecurityError):
            await client.click_element(secret_el)
        with self.assertRaises(CDPSecurityError):
            await client.type_text("hunter2", target=secret_el)

        # No input events were sent to the WebSocket
        self.assertEqual(len(fake_ws.sent), 1)
        await client.close()
        self.assertTrue(fake_ws.closed)

    async def test_click_dispatches_mouse_pressed_and_released(self) -> None:
        client, fake_ws = await self._connected_client()
        res = await client.click(320, 240)
        self.assertEqual(res, {"ok": True, "action": "click", "x": 320, "y": 240})
        self.assertEqual(len(fake_ws.sent), 2)
        self.assertEqual(fake_ws.sent[0]["method"], "Input.dispatchMouseEvent")
        self.assertEqual(
            fake_ws.sent[0]["params"],
            {"type": "mousePressed", "x": 320, "y": 240, "button": "left", "clickCount": 1},
        )
        self.assertEqual(fake_ws.sent[1]["method"], "Input.dispatchMouseEvent")
        self.assertEqual(
            fake_ws.sent[1]["params"],
            {"type": "mouseReleased", "x": 320, "y": 240, "button": "left", "clickCount": 1},
        )
        with self.assertRaises(ValueError):
            await client.click(-5, 10)
        with self.assertRaises(ValueError):
            await client.click(True, 10)  # type: ignore[arg-type]

    async def test_type_text_payloads_and_validation(self) -> None:
        client, fake_ws = await self._connected_client()
        res1 = await client.type_text("เพลงชิล ๆ")
        self.assertEqual(res1, {"ok": True, "action": "type_text", "length": 9, "enter": False})
        self.assertEqual(len(fake_ws.sent), 1)
        self.assertEqual(fake_ws.sent[0]["method"], "Input.insertText")
        self.assertEqual(fake_ws.sent[0]["params"], {"text": "เพลงชิล ๆ"})

        res2 = await client.type_text("lofi", enter=True)
        self.assertTrue(res2["enter"])
        self.assertEqual(len(fake_ws.sent), 4)
        self.assertEqual(fake_ws.sent[1]["method"], "Input.insertText")
        self.assertEqual(fake_ws.sent[2]["method"], "Input.dispatchKeyEvent")
        self.assertEqual(fake_ws.sent[2]["params"]["type"], "keyDown")
        self.assertEqual(fake_ws.sent[2]["params"]["key"], "Enter")
        self.assertEqual(fake_ws.sent[3]["method"], "Input.dispatchKeyEvent")
        self.assertEqual(fake_ws.sent[3]["params"]["type"], "keyUp")

        for bad in ("", "x" * 1001, "abc\x00def"):
            with self.assertRaises(ValueError):
                await client.type_text(bad)

    async def test_navigate_validates_public_url_and_rejects_local_or_file(self) -> None:
        client, fake_ws = await self._connected_client(
            [{"id": 1, "result": {"frameId": "FRAME-1"}}]
        )
        res = await client.navigate("https://www.youtube.com/watch?v=dQw4w9WgXcQ#t=10")
        self.assertEqual(
            res,
            {
                "ok": True,
                "action": "navigate",
                "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "frameId": "FRAME-1",
            },
        )
        self.assertEqual(fake_ws.sent[0]["method"], "Page.navigate")
        self.assertEqual(
            fake_ws.sent[0]["params"],
            {"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
        )

        blocked_urls = [
            "file:///C:/Windows/win.ini",
            "http://127.0.0.1:9222/json",
            "https://127.0.0.1/secret",
            "http://example.com/insecure",
            "javascript:alert(1)",
            "https://192.168.1.1/router",
            "https://internal.local/dashboard",
        ]
        for bad_url in blocked_urls:
            with self.subTest(url=bad_url):
                with self.assertRaises(ValueError):
                    await client.navigate(bad_url)
        # None of the blocked URLs were sent
        self.assertEqual(len(fake_ws.sent), 1)

    async def test_scroll_payloads_and_validation(self) -> None:
        client, fake_ws = await self._connected_client()
        r_down = await client.scroll("down", 500)
        self.assertEqual(r_down["deltaY"], 500)
        self.assertEqual(fake_ws.sent[0]["method"], "Input.dispatchMouseEvent")
        self.assertEqual(fake_ws.sent[0]["params"]["type"], "mouseWheel")
        self.assertEqual(fake_ws.sent[0]["params"]["deltaX"], 0)
        self.assertEqual(fake_ws.sent[0]["params"]["deltaY"], 500)

        r_up = await client.scroll("up", 300)
        self.assertEqual(r_up["deltaY"], -300)
        self.assertEqual(fake_ws.sent[1]["params"]["deltaY"], -300)

        r_left = await client.scroll("left", 150)
        self.assertEqual(r_left["deltaX"], -150)

        r_right = await client.scroll("right", 200)
        self.assertEqual(r_right["deltaX"], 200)

        with self.assertRaises(ValueError):
            await client.scroll("diagonal", 100)
        with self.assertRaises(ValueError):
            await client.scroll("down", 0)
        with self.assertRaises(ValueError):
            await client.scroll("down", 99999)

    async def test_cdp_error_raises_cdp_error(self) -> None:
        client, _ = await self._connected_client(
            [{"id": 1, "error": {"code": -32000, "message": "Cannot find context"}}]
        )
        with self.assertRaises(CDPError):
            await client.list_elements()


if __name__ == "__main__":
    unittest.main()
