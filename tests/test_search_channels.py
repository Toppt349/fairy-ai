import unittest
from unittest.mock import patch

import httpx

from fairy import research
from fairy.research import (
    KEY_PROFILES,
    SEARCH_TOOLS,
    Research,
    Source,
    abstract_text,
    decide,
    exa,
    github_repos,
    hackernews,
    jina,
    keyless,
    openalex,
    serper,
    stackexchange,
)


def client_for(handler):
    return httpx.AsyncClient(
        transport=httpx.MockTransport(handler), headers={"Accept-Encoding": "identity"}
    )


def reply(data):
    return httpx.Response(200, json=data)


class ChannelTests(unittest.IsolatedAsyncioTestCase):
    async def test_hacker_news_gives_the_stories_that_have_an_address(self):
        async def handler(request):
            self.assertEqual(request.url.host, "hn.algolia.com")
            return reply(
                {"hits": [{"url": "https://blog.example.org/a"}, {"url": None}, {"title": "x"}]}
            )

        async with client_for(handler) as client:
            self.assertEqual(
                await hackernews(client, "python", True, False), ["https://blog.example.org/a"]
            )

    async def test_stack_overflow_excerpts_become_evidence_without_the_markup(self):
        async def handler(request):
            self.assertEqual(request.url.params["site"], "stackoverflow")
            return reply(
                {
                    "items": [
                        {
                            "question_id": 7,
                            "title": "How to <b>time out</b>",
                            "excerpt": "Use <em>asyncio.timeout</em> &amp; wait",
                        },
                        {"question_id": "x", "title": "bad", "excerpt": "bad"},
                        {"question_id": 8, "title": "", "excerpt": "no title"},
                    ]
                }
            )

        async with client_for(handler) as client:
            found = await stackexchange(client, "asyncio timeout", True, False)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].url, "https://stackoverflow.com/questions/7")
        self.assertEqual(found[0].title, "Stack Overflow · How to time out")
        self.assertEqual(found[0].text, "Use asyncio.timeout & wait")

    async def test_github_repositories_become_evidence_with_their_facts(self):
        async def handler(request):
            return reply(
                {
                    "items": [
                        {
                            "full_name": "a/b",
                            "html_url": "https://github.com/a/b",
                            "description": "A tiny tool",
                            "stargazers_count": 12,
                            "language": "Python",
                            "license": {"spdx_id": "MIT"},
                            "topics": ["qt", "ai"],
                            "pushed_at": "2026-03-04T10:00:00Z",
                        },
                        {
                            "full_name": "c/d",
                            "html_url": "https://github.com/c/d",
                            "description": None,
                        },
                        {
                            "full_name": "e/f",
                            "html_url": "https://evil.example/e/f",
                            "description": "x",
                        },
                    ]
                }
            )

        async with client_for(handler) as client:
            found = await github_repos(client, "tiny tool", True, False)
        self.assertEqual([s.url for s in found], ["https://github.com/a/b"])
        self.assertIn("Stars: 12", found[0].text)
        self.assertIn("Licence: MIT", found[0].text)
        self.assertEqual((found[0].date, found[0].date_kind), ("2026-03-04", "updated"))

    async def test_openalex_puts_the_abstract_back_in_order(self):
        index = {
            "Hands": [0],
            "can": [1],
            "be": [2],
            "tracked": [3],
            "well": [4, 9],
            "with": [5],
            "small": [6],
            "models": [7],
            "that": [8],
        }
        self.assertEqual(
            abstract_text(index), "Hands can be tracked well with small models that well"
        )
        self.assertEqual(abstract_text(None), "")
        long = " ".join(f"word{n}" for n in range(30)) + " "

        async def handler(request):
            return reply(
                {
                    "results": [
                        {
                            "display_name": "Hand tracking",
                            "doi": "https://doi.org/10.1/x",
                            "abstract_inverted_index": {
                                w: [i] for i, w in enumerate(long.split() + ["end"])
                            },
                            "primary_location": {"source": {"display_name": "A Journal"}},
                            "publication_year": 2024,
                            "publication_date": "2024-05-06",
                            "cited_by_count": 9,
                        },
                        {
                            "display_name": "No abstract",
                            "doi": "https://doi.org/10.1/y",
                            "abstract_inverted_index": None,
                        },
                    ]
                }
            )

        async with client_for(handler) as client:
            found = await openalex(client, "hand tracking", True, False)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].title, "Hand tracking")
        self.assertIn("A Journal, 2024", found[0].text)
        self.assertEqual((found[0].date, found[0].date_kind), ("2024-05-06", "published"))

    async def test_keyed_adapters_send_their_keys_and_read_their_results(self):
        seen = {}

        async def handler(request):
            seen[request.url.host] = request
            if request.url.host == "google.serper.dev":
                return reply({"organic": [{"link": "https://one.example/a"}, {"title": "x"}]})
            if request.url.host == "api.exa.ai":
                return reply({"results": [{"url": "https://two.example/b"}]})
            return reply({"data": [{"url": "https://three.example/c"}]})

        async with client_for(handler) as client:
            self.assertEqual(await serper(client, "ราคาทอง", "K1", True), ["https://one.example/a"])
            self.assertEqual(await exa(client, "gold", "K2", False), ["https://two.example/b"])
            self.assertEqual(await jina(client, "gold", "K3", False), ["https://three.example/c"])
        self.assertEqual(seen["google.serper.dev"].headers["X-API-KEY"], "K1")
        self.assertIn(b'"gl":"th"', seen["google.serper.dev"].content.replace(b" ", b""))
        self.assertEqual(seen["api.exa.ai"].headers["x-api-key"], "K2")
        self.assertEqual(seen["s.jina.ai"].headers["Authorization"], "Bearer K3")

    def test_every_keyed_engine_has_a_settings_key_and_an_adapter(self):
        self.assertEqual(set(SEARCH_TOOLS), set(KEY_PROFILES))
        self.assertTrue({"brave", "tavily", "serper", "exa", "jina"} <= set(SEARCH_TOOLS))
        endpoints = [profile.endpoint for profile in KEY_PROFILES.values()]
        self.assertEqual(len(endpoints), len(set(endpoints)))  # One stored key each

    async def test_specialist_channels_join_only_when_the_question_calls_for_them(self):
        called = []

        def fake(name):
            async def engine(client, query, configuration, fresh):
                called.append(name)
                return []

            return engine

        names = (
            "duckduckgo",
            "bing",
            "bing_news",
            "stackexchange",
            "github_repos",
            "hackernews",
            "openalex",
            "encyclopedia",
        )
        with patch.multiple(research, **{name: fake(name) for name in names}):
            await keyless(None, "python asyncio timeout error", True, False)
            self.assertEqual(
                sorted(called),
                sorted(
                    [
                        "duckduckgo",
                        "bing",
                        "stackexchange",
                        "github_repos",
                        "hackernews",
                        "encyclopedia",
                    ]
                ),
            )
            called.clear()
            await keyless(None, "งานวิจัย hand gesture", True, False)
            self.assertIn("openalex", called)
            self.assertNotIn("stackexchange", called)
            called.clear()
            await keyless(None, "ราคาทองวันนี้", True, True)  # Fresh: news first, no encyclopedia
            self.assertEqual(sorted(called), sorted(["bing_news", "duckduckgo", "bing"]))

    async def test_a_failing_channel_does_not_stop_the_others(self):
        async def broken(client, query, configuration, fresh):
            raise httpx.ConnectTimeout("slow")

        async def works(client, query, configuration, fresh):
            return ["https://ok.example/page"]

        with patch.multiple(research, duckduckgo=broken, bing=works):
            found = await keyless(None, "anything about gardens", True, False)
        self.assertIn("https://ok.example/page", found)

    async def test_sources_that_come_back_ready_are_used_and_the_rest_are_opened(self):
        ready = Source(
            "Stack Overflow · timeouts",
            "https://stackoverflow.com/questions/1",
            "Use asyncio timeout for the python error",
        )

        async def channel(client, query, configuration, fresh):
            return [ready, "https://docs.example.org/asyncio"]

        async def page(url):
            return Source(
                "Docs", url, "The python asyncio timeout error is raised when the time is up."
            )

        engine = Research()
        with (
            patch.dict(research.SEARCH_TOOLS, {}, clear=True),
            patch.object(research, "keyless", channel),
            patch.object(research, "read_public", side_effect=page) as read,
            patch.object(research, "searxng", side_effect=AssertionError),
        ):
            found = await engine.run("ค้นหา python asyncio timeout error", "verify", lambda _: None)
        self.assertEqual(
            [s.url for s in found],
            ["https://stackoverflow.com/questions/1", "https://docs.example.org/asyncio"],
        )
        self.assertEqual(read.await_count, 1)  # The excerpt needed no page read

    def test_more_ways_of_asking_to_search(self):
        for text in (
            "ค้นให้หน่อยว่าร้านนี้เปิดกี่โมง",
            "ลองค้นดูหน่อย Python 3.14",
            "find me a good ramen place",
        ):
            with self.subTest(text):
                self.assertEqual(decide(text, "auto"), "search")
        # Everyday talk is still not a search.
        self.assertEqual(decide("ช่วยหาวิธีทำใจให้สงบหน่อย", "auto"), "skip")


if __name__ == "__main__":
    unittest.main()
