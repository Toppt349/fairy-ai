import json
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path

import httpx

from fairy.core import DEFAULT_ENDPOINTS, Message, Profile, Provider
from fairy.providers import ChatProvider
from fairy.storage import Storage
from fairy.usage import (
    Call,
    calls_usage,
    change_percent,
    estimate_tokens,
    estimate_turns,
    fill_series,
    nice_ceiling,
    period_bounds,
    reported,
    short,
)


def call(
    tokens_in=100, tokens_out=20, *, exact=True, kind="chat", model="m", local=True, seconds=1.0
):
    return Call(tokens_in, tokens_out, exact, seconds, kind, model, local)


class HelperTests(unittest.TestCase):
    def test_estimates_grow_with_text_and_pictures(self):
        self.assertEqual(estimate_tokens(""), 0)
        self.assertEqual(estimate_tokens("a" * 30), 10)
        plain = estimate_turns([{"role": "user", "content": "x" * 30}])
        with_picture = estimate_turns([{"role": "user", "content": "x" * 30, "images": ["a"]}])
        self.assertGreater(with_picture, plain + 600)
        parts = [
            {"role": "user", "content": [{"type": "text", "text": "hi"}, {"type": "image_url"}]}
        ]
        self.assertGreater(estimate_turns(parts, "s" * 30), 700)

    def test_reported_counts_are_read_from_both_wire_formats_and_nonsense_is_ignored(self):
        self.assertEqual(reported({"prompt_tokens": 7, "completion_tokens": 3}), (7, 3))
        self.assertEqual(reported({"input_tokens": 9, "output_tokens": 2}), (9, 2))
        self.assertEqual(reported({"prompt_tokens": True, "completion_tokens": -1}), (None, None))
        self.assertEqual(reported({"prompt_tokens": "7"}), (None, None))
        self.assertEqual(reported(None), (None, None))
        self.assertEqual(reported({"prompt_tokens": 5.0, "completion_tokens": 1e12}), (5, None))

    def test_periods_charts_and_numbers(self):
        today = date(2026, 11, 22)
        self.assertEqual(period_bounds(1, today), ("2026-11-22",) * 2 + ("2026-11-21",) * 2)
        self.assertEqual(
            period_bounds(7, today), ("2026-11-16", "2026-11-22", "2026-11-09", "2026-11-15")
        )
        self.assertEqual(
            fill_series([(1, 5, 6), (3, None, 2)], range(4)),
            [(0, 0, 0), (1, 5, 6), (2, 0, 0), (3, 0, 2)],
        )
        self.assertEqual(change_percent(150, 100), 50)
        self.assertEqual(change_percent(50, 100), -50)
        self.assertIsNone(change_percent(5, 0))
        self.assertEqual(
            [nice_ceiling(n) for n in (0, 1, 3, 11, 1240, 20000, 20001)],
            [10, 1, 5, 20, 2000, 20000, 50000],
        )
        self.assertEqual((short(999), short(12345), short(2_500_000)), ("999", "12,345", "2.5M"))
        self.assertEqual(calls_usage([]), ())
        self.assertEqual(
            calls_usage([call(10, 2, seconds=1), call(5, 1, exact=False, seconds=2)]),
            (15, 3, 3.0, False),
        )


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = Storage(Path(self.directory.name) / "fairy.sqlite3")
        self.addCleanup(self.store.close)

    def at(self, year, month, day, hour):
        return time.mktime((year, month, day, hour, 30, 0, 0, 0, -1))

    def test_totals_series_models_and_kinds(self):
        self.store.record_usage(
            [call(100, 20, model="a"), call(50, 5, kind="files", model="b", local=False)],
            now=self.at(2026, 11, 22, 9),
        )
        self.store.record_usage(
            [call(10, 1, model="a", exact=False)], now=self.at(2026, 11, 22, 14)
        )
        self.store.record_usage(
            [call(1000, 100, kind="control", model="a")], now=self.at(2026, 11, 20, 9)
        )
        today = self.store.usage_totals("2026-11-22", "2026-11-22")
        self.assertEqual(
            (today["tokens_in"], today["tokens_out"], today["calls"], today["exact"]),
            (160, 26, 3, 2),
        )
        week = self.store.usage_totals("2026-11-16", "2026-11-22")
        self.assertEqual((week["tokens_in"] + week["tokens_out"], week["calls"]), (1286, 4))
        self.assertEqual(
            self.store.usage_series("2026-11-22", "2026-11-22", hourly=True),
            [(9, 150, 25), (14, 10, 1)],
        )
        self.assertEqual(
            [r[0] for r in self.store.usage_series("2026-11-16", "2026-11-22")],
            ["2026-11-20", "2026-11-22"],
        )
        models = self.store.usage_models("2026-11-16", "2026-11-22")
        self.assertEqual(
            [(m[0], m[1], m[2] + m[3]) for m in models], [("a", 1, 1231), ("b", 0, 55)]
        )
        self.assertEqual(
            [k[0] for k in self.store.usage_kinds("2026-11-16", "2026-11-22")],
            ["control", "chat", "files"],
        )
        self.assertEqual(self.store.usage_totals("2026-01-01", "2026-01-02")["calls"], 0)
        self.store.clear_usage()
        self.assertEqual(self.store.usage_totals("2026-01-01", "2026-12-31")["calls"], 0)

    def test_a_reply_carries_its_usage_and_deleting_the_chat_keeps_the_numbers(self):
        conversation, response = self.store.begin_turn(None, "hello")
        self.store.finish_turn(response, "hi", "complete")
        self.store.record_usage(
            [call(10, 2, seconds=1.5), call(5, 1, exact=False, seconds=0.5)], response
        )
        user, reply = self.store.messages(conversation)
        self.assertEqual(user.usage, ())
        self.assertEqual(reply.usage, (15, 3, 2.0, False))
        self.assertEqual(reply, Message("assistant", "hi"))  # Usage is not part of equality
        self.store.delete(conversation)
        self.assertEqual(self.store.usage_totals("2000-01-01", "2999-01-01")["calls"], 2)

    def test_old_counts_are_dropped_when_the_store_opens(self):
        self.store.record_usage([call()], now=time.time() - 500 * 86400)
        self.store.record_usage([call()])
        self.store.close()
        again = Storage(Path(self.directory.name) / "fairy.sqlite3")
        self.addCleanup(again.close)
        self.assertEqual(again.usage_totals("2000-01-01", "2999-12-31")["calls"], 1)
        self.store = again


class ProviderUsageTests(unittest.IsolatedAsyncioTestCase):
    def provider(self, kind, route, key=""):
        endpoints = {
            Provider.LM_STUDIO: "http://127.0.0.1:1234/v1",
            Provider.OLLAMA: "http://127.0.0.1:11434",
            Provider.CLAUDE: DEFAULT_ENDPOINTS[Provider.CLAUDE],
        }
        profile = Profile.checked(kind, endpoints[kind], "demo")
        return ChatProvider(profile, key, httpx.MockTransport(route))

    async def run_stream(self, api, text="ช่วยหน่อย"):
        return [part async for part in api.stream([Message("user", text)])]

    async def test_a_local_server_that_reports_counts_gives_exact_numbers(self):
        seen = []

        def route(request):
            seen.append(json.loads(request.content))
            return httpx.Response(
                200,
                text='data: {"choices":[{"delta":{"content":"ได้"}}]}\n\n'
                'data: {"choices":[{"delta":{"content":"เลย"},"finish_reason":"stop"}]}\n\n'
                'data: {"choices":[],"usage":{"prompt_tokens":812,"completion_tokens":6}}\n\n'
                "data: [DONE]\n\n",
            )

        api = self.provider(Provider.LM_STUDIO, route)
        api.kind = "files"
        self.assertEqual(await self.run_stream(api), ["ได้", "เลย"])
        self.assertEqual(seen[0]["stream_options"], {"include_usage": True})
        (item,) = api.calls
        self.assertEqual((item.tokens_in, item.tokens_out, item.exact), (812, 6, True))
        self.assertEqual((item.kind, item.model, item.local), ("files", "demo", True))
        self.assertGreaterEqual(item.seconds, 0)

    async def test_a_server_that_reports_nothing_gets_a_marked_estimate(self):
        def route(request):
            return httpx.Response(
                200,
                text='data: {"choices":[{"delta":{"content":"เก้า"},"finish_reason":"stop"}]}\n\n',
            )

        api = self.provider(Provider.LM_STUDIO, route)
        await self.run_stream(api, "x" * 300)
        (item,) = api.calls
        self.assertFalse(item.exact)
        self.assertGreater(item.tokens_in, 100)
        self.assertEqual(item.tokens_out, 2)  # Four characters, three to a token

    async def test_a_server_that_rejects_the_usage_option_is_asked_again_without_it(self):
        bodies = []

        def route(request):
            body = json.loads(request.content)
            bodies.append(body)
            if "stream_options" in body:
                return httpx.Response(400, json={"error": "unknown field"})
            return httpx.Response(
                200,
                text='data: {"choices":[{"delta":{"content":"ok"},"finish_reason":"stop"}]}\n\n',
            )

        api = self.provider(Provider.LM_STUDIO, route)
        self.assertEqual(await self.run_stream(api), ["ok"])
        self.assertEqual(await self.run_stream(api), ["ok"])
        self.assertEqual(["stream_options" in b for b in bodies], [True, False, False])
        self.assertFalse(api.ask_usage)
        self.assertEqual(len(api.calls), 2)

    async def test_ollama_and_claude_counts(self):
        def ollama(request):
            return httpx.Response(
                200,
                text='{"message":{"content":"สวัสดี"},"done":false}\n'
                '{"done":true,"prompt_eval_count":40,"eval_count":9}\n',
            )

        api = self.provider(Provider.OLLAMA, ollama)
        await self.run_stream(api)
        self.assertEqual(
            (api.calls[0].tokens_in, api.calls[0].tokens_out, api.calls[0].exact), (40, 9, True)
        )

        def claude(request):
            return httpx.Response(
                200,
                text='data: {"type":"message_start","message":{"usage":{"input_tokens":25,'
                '"cache_read_input_tokens":100,"output_tokens":1}}}\n\n'
                'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"ได้"}}\n\n'
                'data: {"type":"message_delta","delta":{"stop_reason":"end_turn"},'
                '"usage":{"output_tokens":14}}\n\n'
                'data: {"type":"message_stop"}\n\n',
            )

        api = self.provider(Provider.CLAUDE, claude, "key")
        await self.run_stream(api)
        item = api.calls[0]
        self.assertEqual(
            (item.tokens_in, item.tokens_out, item.exact, item.local), (125, 14, True, False)
        )

    async def test_a_stream_that_stops_early_still_counts_what_was_written(self):
        def route(request):
            return httpx.Response(
                200,
                text='data: {"choices":[{"delta":{"content":"abcdefghi"}}]}\n\n'
                'data: {"choices":[{"delta":{"content":"jkl"},"finish_reason":"stop"}]}\n\n',
            )

        api = self.provider(Provider.LM_STUDIO, route)
        stream = api.stream([Message("user", "hi")])
        self.assertEqual(await anext(stream), "abcdefghi")
        await stream.aclose()  # The reader walked away
        self.assertEqual(api.calls[0].tokens_out, 3)
        self.assertFalse(api.calls[0].exact)

    async def test_tool_call_requests_are_counted_too(self):
        def route(request):
            call = {"function": {"name": "act", "arguments": '{"do": "wait"}'}}
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": "", "tool_calls": [call]}}],
                    "usage": {"prompt_tokens": 300, "completion_tokens": 11},
                },
            )

        api = self.provider(Provider.LM_STUDIO, route)
        api.kind = "control"
        arguments, _ = await api.act(
            [Message("user", "go")], system="s", schema={"type": "object"}, description="d"
        )
        self.assertEqual(arguments, {"do": "wait"})
        item = api.calls[0]
        self.assertEqual(
            (item.tokens_in, item.tokens_out, item.exact, item.kind), (300, 11, True, "control")
        )


if __name__ == "__main__":
    unittest.main()
