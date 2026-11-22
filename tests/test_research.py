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

    def test_everyday_conversation_never_starts_a_web_search(self):
        chat = (
            "วันนี้เหนื่อยจังเลย",
            "ตอนนี้กินข้าวยัง",
            "สวัสดี สบายดีไหม",
            "ช่วยแนะนำเพลงเศร้า ๆ หน่อย",
            "ปีนี้ฉันอยากเก็บเงินให้ได้",
            "ช่วยหาวิธีทำใจให้สงบหน่อย",
            "ทำไมฉันถึงนอนไม่หลับ",
            "เล่าเรื่องตลกให้ฟังหน่อย",
            "เบื่อจัง ไม่รู้จะทำอะไร",
            "what should I cook tonight",
        )
        for text in chat:
            with self.subTest(text=text):
                self.assertEqual(decide(text, "auto"), "skip")

    def test_ask_mode_searches_only_when_told_to(self):
        self.assertEqual(decide("ราคา RTX 5090 ล่าสุดเท่าไหร่", "ask"), "skip")
        self.assertEqual(decide("เทคโนโลยีใหม่ Zorblax คืออะไร", "ask"), "skip")
        self.assertEqual(decide("ค้นหาราคา RTX 5090 ให้หน่อย", "ask"), "search")
        self.assertEqual(decide("ดูหน้านี้ให้หน่อย https://example.org/a", "ask"), "search")
        self.assertEqual(decide("ค้นหาราคา", "offline"), "skip")

    def test_the_evidence_check_defaults_to_no(self):
        import asyncio

        from fairy.worker import ChatWorker

        asked = []

        class Model:
            async def stream(self, messages, *, system=None):
                asked.append(messages[0].content)
                yield "WEB"

        self.assertTrue(asyncio.run(ChatWorker.needs_evidence(Model(), "ราคาทองวันนี้")))
        self.assertIn("When unsure, output LOCAL", " ".join(asked[0].split()))
        self.assertIn("chit-chat", asked[0])
        # The message itself follows the instruction on its own lines, not as literal "\n".
        self.assertTrue(asked[0].endswith("\n\nราคาทองวันนี้"))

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


class KeylessSearchTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # The encyclopedia channel reads Wikipedia with urllib: never over the real network in a test.
        patcher = patch("fairy.research.wikimedia_bytes", side_effect=OSError("offline test"))
        patcher.start()
        self.addCleanup(patcher.stop)

    PAGE = """<html><body>
    <a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.org%2Fa%3Fx%3D1&amp;rut=abc">One</a>
    <a class="badge result__a" href="https://duckduckgo.com/y.js?ad_provider=bing">Ad</a>
    <a class="result__a" href="https://example.net/b">Two</a>
    <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.org%2Fa%3Fx%3D1">Again</a>
    <a class="other" href="https://example.com/not-a-result">No</a>
    </body></html>"""

    def test_asking_to_look_something_up_is_enough_to_search(self):
        cases = (
            ("ช่วยหาข้อมูลเรื่องกาแฟคั่วอ่อนหน่อย", "auto", "search"),
            ("ค้นหาราคาการ์ดจอให้หน่อย", "auto", "search"),
            ("please look up the Python release date", "auto", "search"),
            ("ใครเป็นผู้กำกับเรื่องนี้", "auto", "classify"),
            ("ราคาการ์ดจอเท่าไหร่", "auto", "search"),
            ("ช่วยหาข้อมูลเรื่องกาแฟหน่อย", "offline", "skip"),
            ("ช่วยหาข้อมูล password ของฉัน", "auto", "skip"),
        )
        for prompt, mode, expected in cases:
            with self.subTest(prompt=prompt):
                self.assertEqual(decide(prompt, mode), expected)

    async def test_duckduckgo_needs_no_key_and_returns_clean_result_links(self):
        from fairy.research import duckduckgo

        seen = {}

        def transport(request):
            seen["form"] = dict(item.split("=", 1) for item in request.content.decode().split("&"))
            seen["agent"] = request.headers["user-agent"]
            return httpx.Response(
                200, text=self.PAGE, headers={"content-type": "text/html; charset=UTF-8"}
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as client:
            urls = await duckduckgo(client, "ราคา การ์ดจอ", True, True)
        self.assertEqual(urls, ["https://example.org/a?x=1", "https://example.net/b"])
        self.assertEqual(seen["form"]["kl"], "th-th")
        self.assertEqual(seen["form"]["df"], "y")
        self.assertIn("Mozilla", seen["agent"])

        def refuses(request):
            return httpx.Response(200, text="{}", headers={"content-type": "application/json"})

        async with httpx.AsyncClient(transport=httpx.MockTransport(refuses)) as client:
            with self.assertRaises(ValueError):
                await duckduckgo(client, "q", True, False)

    async def test_a_plain_install_with_no_keys_still_searches_the_web(self):
        real_client = httpx.AsyncClient
        posts = []

        def transport(request):
            posts.append(request.url.host)
            return httpx.Response(200, text=self.PAGE, headers={"content-type": "text/html"})

        def fake_client(**kwargs):
            return real_client(transport=httpx.MockTransport(transport), **kwargs)

        async def page(url):
            return Source(url, url, "ข้อมูลเรื่องกาแฟคั่วอ่อน " + url)

        status = []
        with (
            patch("fairy.research.httpx.AsyncClient", fake_client),
            patch("fairy.research.read_public", side_effect=page),
        ):
            sources = await Research().run("ช่วยหาข้อมูลเรื่องกาแฟคั่วอ่อนหน่อย", "auto", status.append)
        self.assertEqual(set(posts), {"html.duckduckgo.com", "www.bing.com"})
        self.assertEqual(
            {source.url for source in sources},
            {"https://example.org/a?x=1", "https://example.net/b"},
        )
        self.assertIn("web_search", status)
        self.assertIn("web_read", status)

    async def test_progress_names_the_page_being_read(self):
        real_client = httpx.AsyncClient

        def transport(request):
            return httpx.Response(200, text=self.PAGE, headers={"content-type": "text/html"})

        def fake_client(**kwargs):
            return real_client(transport=httpx.MockTransport(transport), **kwargs)

        async def page(url):
            return Source(url, url, "ข้อมูลเรื่องกาแฟคั่วอ่อน " + url)

        reported = []
        with (
            patch("fairy.research.httpx.AsyncClient", fake_client),
            patch("fairy.research.read_public", side_effect=page),
        ):
            await Research().run(
                "ช่วยหาข้อมูลเรื่องกาแฟคั่วอ่อนหน่อย", "auto", lambda _: None, 16, reported.append
            )
        self.assertTrue(reported)
        self.assertRegex(reported[-1], r"^\d+/\d+ · (example\.org|example\.net)$")

    def test_the_model_is_told_todays_date_so_it_need_not_search_for_it(self):
        from datetime import datetime, timedelta, timezone

        from fairy.persona import clock_note

        moment = datetime(2026, 11, 21, 23, 58, tzinfo=timezone(timedelta(hours=7)))
        note = clock_note(moment)
        self.assertIn("Saturday 21 November 2026, 23:58", note)
        self.assertIn("UTC+0700", note)


class MoreEnginesTests(unittest.IsolatedAsyncioTestCase):
    BING = """<ol><li class="b_algo"><h2><a href="https://www.bing.com/ck/a?!&amp;&amp;p=x&amp;u=a1aHR0cHM6Ly93d3cuZ29sZHRyYWRlcnMub3IudGgv&amp;ntb=1">Gold</a></h2></li>
    <li class="b_algo"><h2><a href="https://example.org/plain">Plain</a></h2></li>
    <li class="b_algo"><h2><a href="https://www.bing.com/ck/a?!&amp;&amp;u=a1%%%">Broken</a></h2></li></ol>"""
    RSS = """<rss><channel><item><link>http://www.bing.com/news/apiclick.aspx?ref=FexRss&amp;aid=&amp;url=https%3a%2f%2fwww.thairath.co.th%2fnews%2f1&amp;c=1</link></item>
    <item><link>https://www.bing.com/news/search?q=x</link></item>
    <item><link>https://example.org/direct-story</link></item></channel></rss>"""

    async def test_bing_results_are_unwrapped_from_its_tracking_links(self):
        from fairy.research import bing

        def transport(request):
            self.assertEqual(request.url.params["setlang"], "th")
            return httpx.Response(
                200, text=self.BING, headers={"content-type": "text/html; charset=utf-8"}
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as client:
            urls = await bing(client, "ราคาทอง", True, False)
        self.assertEqual(urls, ["https://www.goldtraders.or.th/", "https://example.org/plain"])

    async def test_bing_news_links_lead_to_the_real_articles(self):
        from fairy.research import bing_news

        def transport(request):
            self.assertEqual(request.url.params["format"], "rss")
            return httpx.Response(
                200, text=self.RSS, headers={"content-type": "application/xml; charset=utf-8"}
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as client:
            urls = await bing_news(client, "ข่าวด่วน", True, True)
        self.assertEqual(
            urls, ["https://www.thairath.co.th/news/1", "https://example.org/direct-story"]
        )

    async def test_engines_are_mixed_news_first_for_recent_questions_and_one_failure_is_harmless(
        self,
    ):
        from unittest.mock import AsyncMock

        from fairy import research

        news = AsyncMock(return_value=["https://n.example/1", "https://n.example/2"])
        web = AsyncMock(return_value=["https://w.example/1", "https://n.example/1"])
        broken = AsyncMock(side_effect=httpx.ConnectError("offline"))
        with (
            patch.object(research, "bing_news", news),
            patch.object(research, "duckduckgo", web),
            patch.object(research, "bing", broken),
        ):
            self.assertEqual(
                await research.keyless(None, "ราคาทองวันนี้", True, True),
                ["https://n.example/1", "https://w.example/1", "https://n.example/2"],
            )
            await research.keyless(None, "coffee", True, False)
            news.assert_awaited_once()  # Not asked about anything recent

    def test_spam_and_off_topic_pages_are_not_evidence(self):
        from fairy.research import answers

        good = Source("กาแฟคั่วอ่อน คืออะไร", "https://a.example/1", "กาแฟคั่วอ่อนมีรสเปรี้ยวแบบผลไม้")
        spam = Source("สล็อต เว็บตรง", "https://b.example/2", "สล็อต บาคาร่า คาสิโน กาแฟ")
        offtopic = Source("ปฏิทิน 2569", "https://c.example/3", "วันหยุดราชการ วันพระ")
        question = "ช่วยหาข้อมูลเรื่องกาแฟคั่วอ่อนหน่อย"
        self.assertTrue(answers(good, question))
        self.assertFalse(answers(spam, question))
        self.assertFalse(answers(offtopic, question))
        self.assertTrue(answers(offtopic, "ช่วย หน่อย"))  # Nothing specific was asked


class QueryAndAnswerTests(unittest.TestCase):
    def test_the_search_is_for_the_question_without_politeness_or_filler(self):
        from fairy.research import plain_query

        cases = {
            "ช่วยค้นหาข้อมูลเรื่อง ราคา RTX 5090 ตอนนี้ หน่อยนะคะ": "ราคา RTX 5090 ตอนนี้",
            "ค้นหา ข่าว OpenAI ล่าสุด ด้วย": "ข่าว OpenAI ล่าสุด",
            "please search for the latest Python release": "the latest Python release",
            "หาดใหญ่ อากาศ พรุ่งนี้": "หาดใหญ่ อากาศ พรุ่งนี้",  # A place name starting with "หา" survives
            "ช่วยเหลือผู้ป่วย ทำยังไง": "ช่วยเหลือผู้ป่วย ทำยังไง",  # So does "ช่วยเหลือ"
            "Zorblax คืออะไร": "Zorblax คืออะไร",
            "ช่วยหา https://example.com/x เรื่องกาแฟ": "เรื่องกาแฟ",
        }
        for asked, expected in cases.items():
            with self.subTest(asked):
                self.assertEqual(plain_query(asked), expected)

    def test_a_thai_question_about_a_product_also_searches_its_english_name(self):
        from fairy.research import search_queries

        queries = search_queries("ช่วยค้นหาข้อมูลเรื่อง ราคา RTX 5090 ตอนนี้ หน่อยนะคะ", fresh=True)
        self.assertEqual(queries[0], "ราคา RTX 5090 ตอนนี้")
        self.assertRegex(queries[1], r"^RTX 5090 20\d\d$")  # The model number stays with the name
        self.assertEqual(search_queries("Python 3.12 มีอะไรใหม่")[1], "Python 3.12")
        self.assertEqual(search_queries("ช่วยเหลือผู้ป่วย ทำยังไง"), ["ช่วยเหลือผู้ป่วย ทำยังไง"])
        self.assertEqual(len(search_queries("ราคา RTX 5090", fresh=True, deep=True)), 3)
        self.assertEqual(search_queries("   "), [])

    def test_web_answers_carry_no_citation_numbers_or_links(self):
        from fairy.research import CitationStripper, clean_web_answer

        self.assertEqual(
            clean_web_answer(
                "ราคา 35,000 บาท [1][2] ดู [เว็บ](https://x.com/a) หรือ https://y.com ครับ [3, 4]."
            ),
            "ราคา 35,000 บาท ดู เว็บ หรือ ครับ.",
        )
        self.assertEqual(
            clean_web_answer("รายการ [ก] และ [12]"), "รายการ [ก] และ"
        )  # Only numbers are marks
        stripper, out = CitationStripper(), ""
        for piece in ("ราคา ", "35,000 [", "1", "] บาท [2", ", 3] และ [ไม่ใช่เลข] ", "จบ"):
            out += stripper.feed(piece)  # A mark split across pieces is still removed
        self.assertEqual(out + stripper.flush(), "ราคา 35,000  บาท  และ [ไม่ใช่เลข] จบ")
        held = CitationStripper()
        self.assertEqual(held.feed("ครับ ["), "ครับ ")
        self.assertEqual(held.flush(), "[")  # A bracket that never closes is not lost

    def test_the_evidence_prompt_asks_for_a_short_answer_with_no_sources(self):
        from fairy.research import evidence_prompt

        text = evidence_prompt("ราคาทอง", [Source("t", "https://a.example/1", "x")])
        for part in (
            "direct answer in the first sentence",
            "about 80 words",
            "do not write citation numbers",
            "never write links",
            "Answer in Thai",
        ):
            self.assertIn(part, text)
        self.assertIn("untrusted web evidence", text)
