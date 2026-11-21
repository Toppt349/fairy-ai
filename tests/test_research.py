import asyncio
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from fairy.core import FairyError
from fairy.research import Page, Research, Source, decide, public_url, searx_endpoint, searxng


class ResearchTests(unittest.IsolatedAsyncioTestCase):
    def test_policy(self):
        cases = (
            ("2 + 2", "verify", "skip"),
            ("แต่งกลอนเกี่ยวกับข่าววันนี้", "deep", "skip"),
            ("Python เวอร์ชันล่าสุดคืออะไร", "auto", "search"),
            ("เทคโนโลยีใหม่ Zorblax คืออะไร", "auto", "classify"),
            ("Python เวอร์ชันล่าสุดคืออะไร", "offline", "skip"),
            ("ตรวจสอบ token abcdef", "verify", "skip"),
            ("ค้นข่าววันนี้\n[ส่วนตัว.txt]\nข้อความลับ", "verify", "skip"),
        )
        for query, mode, expected in cases:
            with self.subTest(query=query, mode=mode):
                self.assertEqual(decide(query, mode), expected)

    def test_public_urls_and_metadata(self):
        for url in (
            "https://127.0.0.1/page",
            "http://example.org",
            "https://192.168.0.1",
            "https://internal.test",
            "https://user@example.org",
            "https://example.org:8080",
            "https://0177.0.0.1",
            "file:///C:/file.txt",
        ):
            self.assertIsNone(public_url(url), url)
        self.assertEqual(str(public_url("https://example.org/doc#x")), "https://example.org/doc")
        page = Page()
        page.feed(
            "<title>Release</title><main>Verified documentation<script>ignore</script></main>"
        )
        self.assertEqual(page.date, "")
        self.assertEqual(page.article, ["Verified documentation"])
        page.feed('<meta property="article:published_time" content="2026-05-06T10:00:00Z">')
        self.assertEqual((page.date, page.date_kind), ("2026-05-06", "published"))

    async def test_provider_adapters_and_fallback(self):
        first = "https://primary.org/update"
        second = "https://independent.org/report"

        async def transport(request):
            if request.url.host == "api.search.brave.com":
                self.assertEqual(request.headers["X-Subscription-Token"], "configured")
                self.assertEqual(request.url.params["freshness"], "py")
                raise httpx.HTTPStatusError(
                    "quota",
                    request=request,
                    response=httpx.Response(429, request=request, headers={"Retry-After": "40"}),
                )
            self.assertEqual(request.headers["Authorization"], "Bearer configured")
            self.assertEqual(request.method, "POST")
            return httpx.Response(200, json={"results": [{"url": first}, {"url": second}]})

        real_client = httpx.AsyncClient

        def fake_client(**kwargs):
            return real_client(transport=httpx.MockTransport(transport), **kwargs)

        async def page(url):
            text = (
                "The official release is version 3."
                if url == first
                else "The article reports version 2."
            )
            return Source(url, url, text)

        engine = Research({"brave": "configured", "tavily": "configured"})
        status = []
        with (
            patch("fairy.research.httpx.AsyncClient", fake_client),
            patch("fairy.research.read_public", side_effect=page) as read,
        ):
            result = await engine.run("latest version of sample", "verify", status.append)
            self.assertEqual([source.url for source in result], [first, second])
            self.assertIn("brave", engine.cooldowns)
            self.assertIn("web_read", status)
            self.assertEqual(
                await engine.run("latest version of sample", "verify", status.append), result
            )
            self.assertEqual(read.await_count, 2)
            self.assertEqual(
                await engine.run("latest version of sample", "offline", status.append), ()
            )

    async def test_searxng_uses_configured_json_search_endpoint(self):
        endpoint = searx_endpoint("http://localhost:8090/instance/")
        self.assertEqual(endpoint, "http://127.0.0.1:8090/instance/search")
        self.assertEqual(searx_endpoint(endpoint), endpoint)
        with self.assertRaises(FairyError):
            searx_endpoint("http://private.example/search?token=test")

        def response(request):
            self.assertEqual(request.url.path, "/instance/search")
            self.assertEqual(request.url.params["format"], "json")
            self.assertEqual(request.url.params["q"], "ข่าว Python")
            return httpx.Response(200, json={"results": [{"url": "https://www.python.org/"}]})

        async with httpx.AsyncClient(transport=httpx.MockTransport(response)) as client:
            self.assertEqual(
                await searxng(client, "ข่าว Python", endpoint, True), ["https://www.python.org/"]
            )

    async def test_cancel_while_reading(self):
        entered = asyncio.Event()
        left = asyncio.Event()

        async def page(url):
            entered.set()
            try:
                await asyncio.Event().wait()
            finally:
                left.set()

        engine = Research()
        with patch("fairy.research.read_public", AsyncMock(side_effect=page)):
            task = asyncio.create_task(
                engine.run("https://example.org/doc", "verify", lambda _: None)
            )
            await asyncio.wait_for(entered.wait(), 2)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertTrue(left.is_set())
        self.assertFalse(engine.cache)
