"""The rest of Fairy working with a model that Fairy runs itself."""

import asyncio
import json
import unittest
from contextlib import aclosing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx

from fairy.core import DEFAULT_ENDPOINTS, Failure, FairyError, Message, Profile, Provider
from fairy.local_llm import server_args
from fairy.local_settings import EngineSettings
from fairy.model_files import Installed
from fairy.providers import ChatProvider
from fairy.strings import Strings
from fairy.worker import ChatWorker

MODEL = Installed("one", Path("one.gguf"), None, False)
OVERFLOW = {"error": {"code": 400, "type": "exceed_context_size_error", "message": "too long"}}


def fairy_api(route, ensure=None, model=MODEL):
    engine = SimpleNamespace(
        library=SimpleNamespace(find=lambda _: model),
        ensure=ensure
        or (lambda name, cancel: SimpleNamespace(url="http://127.0.0.1:5/v1", key="k")),
        note_timings=lambda _: None,
    )
    profile = Profile.checked(Provider.FAIRY, DEFAULT_ENDPOINTS[Provider.FAIRY], "one")
    return ChatProvider(profile, transport=httpx.MockTransport(route), engine=engine)


def says(word):
    body = {"choices": [{"delta": {"content": word}, "finish_reason": "stop"}]}
    return lambda _: httpx.Response(200, text=f"data: {json.dumps(body)}\n\ndata: [DONE]\n\n")


class SlowLoadTests(unittest.IsolatedAsyncioTestCase):
    def slow(self, word, seconds):
        self.cancelled = []

        def ensure(name, cancel):
            if not self.loaded:
                self.cancelled.append(cancel.wait(seconds))
                self.loaded = True
            return SimpleNamespace(url="http://127.0.0.1:5/v1", key="k")

        self.loaded = False
        return fairy_api(says(word), ensure)

    async def test_a_short_time_limit_does_not_cancel_the_model_load(self):
        real = asyncio.timeout
        for call, word in (
            (lambda api: ChatWorker.needs_evidence(api, "ข่าววันนี้"), "WEB"),
            (lambda api: ChatWorker.control_intent(api, "เปิดโน้ตแพด"), "CONTROL"),
        ):
            api = self.slow(word, 0.4)
            # The time limits are for the answer; the load takes longer than these shortened ones.
            with patch("fairy.worker.asyncio.timeout", lambda _: real(0.25)):
                self.assertTrue(await call(api))
            self.assertEqual(self.cancelled, [False])

    async def test_a_model_that_cannot_load_just_means_no_extra_step(self):
        def ensure(name, cancel):
            from fairy.local_llm import EngineError

            raise EngineError("start")

        api = fairy_api(says("WEB"), ensure)
        self.assertFalse(await ChatWorker.needs_evidence(api, "x"))
        self.assertFalse(await ChatWorker.control_intent(api, "x"))


class SamplingTests(unittest.IsolatedAsyncioTestCase):
    async def sent(self, kind):
        bodies = []

        def route(request):
            bodies.append(json.loads(request.content))
            return says("a")(request)

        api = fairy_api(route)
        api.kind = kind
        async for _ in api.stream([Message("user", "x")]):
            pass
        return bodies[0]

    async def test_sampling_follows_what_the_request_is_for(self):
        for kind, expected in (
            ("control", (0.15, 0.85)),
            ("code", (0.15, 0.85)),
            ("translate", (0.15, 0.85)),
            ("search", (0.25, 0.90)),
            ("files", (0.25, 0.90)),
            ("chat", (0.65, 0.95)),
            ("companion", (0.65, 0.95)),
        ):
            body = await self.sent(kind)
            self.assertEqual((body["temperature"], body["top_p"]), expected, kind)
            self.assertTrue(body["cache_prompt"])


class ContextTooLongTests(unittest.IsolatedAsyncioTestCase):
    async def test_stream_says_the_chat_is_too_long(self):
        calls = []

        def route(request):
            calls.append(request)
            return httpx.Response(400, json=OVERFLOW)

        api = fairy_api(route)
        with self.assertRaises(FairyError) as caught:
            async with aclosing(api.stream([Message("user", "x")])) as stream:
                async for _ in stream:
                    pass
        self.assertEqual(caught.exception.code, Failure.CONTEXT)
        self.assertEqual(len(calls), 1)
        self.assertTrue(api.ask_usage)

    async def test_act_does_not_decide_tools_are_unsupported(self):
        api = fairy_api(lambda _: httpx.Response(400, json=OVERFLOW))
        with self.assertRaises(FairyError) as caught:
            await api.act([Message("user", "x")], system="s", schema={}, description="d")
        self.assertEqual(caught.exception.code, Failure.CONTEXT)
        self.assertIsNone(api.tools_ok)

    def test_it_has_words(self):
        for language in ("th", "en"):
            self.assertTrue(Strings(language).error(Failure.CONTEXT))


class SightAndMemoryTests(unittest.TestCase):
    def test_sees_only_with_a_vision_file(self):
        self.assertFalse(fairy_api(says("a")).sees())
        seeing = Installed("one", Path("one.gguf"), Path("eyes.gguf"), False)
        self.assertTrue(fairy_api(says("a"), model=seeing).sees())
        other = Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234", "m")
        self.assertTrue(ChatProvider(other).sees())

    def test_the_prompt_cache_in_ram_is_bounded_by_mode(self):
        for mode, size in (("saving", "256"), ("balanced", "1024"), ("fast", "2048")):
            args = server_args(Path("s.exe"), MODEL, 1, None, False, EngineSettings(mode))
            self.assertEqual(args[args.index("--cache-ram") + 1], size)


if __name__ == "__main__":
    unittest.main()
