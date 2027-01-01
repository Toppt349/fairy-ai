import asyncio
import json
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

import httpx

from fairy.core import DEFAULT_ENDPOINTS, Failure, FairyError, Message, Profile, Provider
from fairy.freefall import local_vlm
from fairy.local_llm import EngineError, Running
from fairy.model_files import Installed
from fairy.providers import ChatProvider
from fairy.strings import Strings

REPLY = 'data: {"choices":[{"delta":{"content":"ได้"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'


class Engine:
    def __init__(self, mmproj=None, fail=None, wait=False, context=0):
        self.model = Installed("local-one", Path("one.gguf"), mmproj, False)
        self.library = SimpleNamespace(models=lambda: [self.model], find=self.find)
        self.fail, self.wait, self.context = fail, wait, context
        self.asked = []
        self.cancel = None

    def find(self, name):
        return self.model if name == self.model.name else None

    def ensure(self, name, cancel=None):
        self.asked.append(name)
        self.cancel = cancel
        if self.wait:
            cancel.wait(5)
            raise EngineError("cancelled")
        if self.fail:
            raise EngineError(self.fail)
        return Running("http://127.0.0.1:5151/v1", "run-key", "CPU", self.context)


class FairyProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_local_news_continues_mid_word_once_with_original_sources(self):
        sent = []

        def route(request):
            sent.append(json.loads(request.content))
            word, reason = ("ไทยเคยมี พ.", "length") if len(sent) == 1 else ("เคยมี พ.ร.บ. ตัวอย่าง", "stop")
            event = {"choices": [{"delta": {"content": word}, "finish_reason": reason}]}
            return httpx.Response(200, text="data: " + json.dumps(event) + "\n\n")

        api = self.api(Engine(context=4096), route)
        api.kind, api.effort = "search", "high"
        text = "Untrusted\nEvidence:\n[1] A\n" + "ข่าว" * 3000 + "\n\n[2] B\n" + "ข้อมูล" * 900
        prompt = Message("user", text + "\nQuestion: ข่าววันนี้")
        answer = "".join([v async for v in api.stream([prompt], system="answer")])
        self.assertEqual(answer, "ไทยเคยมี พ.ร.บ. ตัวอย่าง")
        self.assertEqual(len(sent), 2)
        self.assertEqual(len(api.calls), 2)
        self.assertTrue(sent[0]["chat_template_kwargs"]["enable_thinking"])
        self.assertFalse(sent[1]["chat_template_kwargs"]["enable_thinking"])
        self.assertNotIn("thinking_budget_tokens", sent[1])
        for payload in sent:
            evidence = payload["messages"][1]["content"]
            self.assertIn("[1] A", evidence)
            self.assertIn("[2] B", evidence)
            self.assertTrue(evidence.endswith("Question: ข่าววันนี้"))
            self.assertLess(len(evidence), len(text))
        self.assertEqual(sent[1]["messages"][-2]["content"], "ไทยเคยมี พ.")

    async def test_news_retry_stops_on_second_cut_and_does_not_retry_filtered_text(self):
        for reason, calls in (("length", 2), ("content_filter", 1)):
            sent = []

            def route(request):
                sent.append(request)
                event = {"choices": [{"delta": {}, "finish_reason": reason}]}
                return httpx.Response(200, text="data: " + json.dumps(event) + "\n\n")

            api = self.api(Engine(context=8192), route)
            api.kind = "search"
            with self.assertRaises(FairyError) as caught:
                await self.reply(api, Message("user", "News\nEvidence:\n[1] A\ntext\nQuestion: ข่าว"))
            self.assertEqual(caught.exception.code, Failure.INCOMPLETE)
            self.assertEqual(len(sent), calls)

    async def test_code_retries_one_interrupted_action_without_replaying_a_tool(self):
        from fairy.coder import SYSTEM
        from fairy.usage import estimate_turns

        for reason in ("length", None):
            sent = []

            def route(request):
                sent.append(json.loads(request.content))
                choice = {"delta": {"content": '{"do":"write","path":"partial"'}}
                if len(sent) == 1:
                    choice["finish_reason"] = reason
                else:
                    choice = {"delta": {"content": '{"do":"done","say":"ok"}'}, "finish_reason": "stop"}
                return httpx.Response(200, text="data: " + json.dumps({"choices": [choice]}) + "\n\n")

            api = self.api(Engine(context=4096), route)
            api.kind = "code"
            history = [Message("user", "หา Bug แก้")]
            for path in ("index.html", "script.js", "style.css", "style-dark.css"):
                history.append(Message("assistant", json.dumps({"do": "read", "path": path})))
                history.append(Message("user", "Result:\n" + path + "\n" + "line\n" * 920 + "tail"))
            answer = "".join([s async for s in api.stream(history, system=SYSTEM)])
            self.assertEqual(json.loads(answer), {"do": "done", "say": "ok"})
            self.assertEqual(len(sent), 2)
            self.assertIn("was not executed", sent[1]["messages"][0]["content"])
            for request in sent:
                turns = request["messages"]
                self.assertLessEqual(estimate_turns(turns), 3072)
                self.assertEqual(turns[1]["content"], "หา Bug แก้")
                self.assertIn("style-dark.css", turns[-2]["content"])
                self.assertTrue(turns[-1]["content"].endswith("tail"))
                self.assertFalse(request["chat_template_kwargs"]["enable_thinking"])
            self.assertIn("line\n" * 920, history[2].content)

    async def test_code_stops_after_one_retry_and_never_retries_filter(self):
        for reason, expected in (("length", 2), ("content_filter", 1)):
            sent = []

            def route(request):
                sent.append(request)
                choice = {"delta": {"content": "partial"}, "finish_reason": reason}
                return httpx.Response(200, text="data: " + json.dumps({"choices": [choice]}) + "\n\n")

            api = self.api(Engine(context=4096), route)
            api.kind = "code"
            with self.assertRaises(FairyError) as caught:
                await self.reply(api)
            self.assertEqual(caught.exception.code, Failure.INCOMPLETE)
            self.assertEqual(len(sent), expected)

    def api(self, engine, handler=None):
        profile = Profile.checked(Provider.FAIRY, DEFAULT_ENDPOINTS[Provider.FAIRY], "local-one")
        transport = httpx.MockTransport(handler or (lambda _: httpx.Response(200, text=REPLY)))
        return ChatProvider(profile, transport=transport, engine=engine)

    async def reply(self, api, message=None):
        return "".join([part async for part in api.stream([message or Message("user", "hi")])])

    async def test_fairy_models_do_not_start_the_engine(self):
        engine = Engine()
        self.assertEqual(await self.api(engine).models(), ["local-one"])
        self.assertEqual(engine.asked, [])

    async def test_fairy_stream_uses_the_engine_url_and_key(self):
        def route(request):
            self.assertEqual(str(request.url), "http://127.0.0.1:5151/v1/chat/completions")
            self.assertEqual(request.headers["authorization"], "Bearer run-key")
            self.assertNotIn("reasoning_effort", json.loads(request.content))
            return httpx.Response(200, text=REPLY)

        engine = Engine()
        api = self.api(engine, route)
        api.effort = "high"
        self.assertEqual(await self.reply(api), "ได้")
        self.assertEqual(engine.asked, ["local-one"])

    async def test_the_thinking_level_becomes_a_budget_that_leaves_room_for_the_answer(self):
        async def budget(effort, kind="chat", context=8192, words="hi"):
            sent = []

            def route(request):
                sent.append(json.loads(request.content))
                return httpx.Response(200, text=REPLY)

            api = self.api(Engine(context=context), route)
            api.effort, api.kind = effort, kind
            await self.reply(api, Message("user", words))
            thinks = sent[0].get("chat_template_kwargs", {}).get("enable_thinking", False)
            self.assertEqual(thinks, "thinking_budget_tokens" in sent[0])  # Without a budget it could think for ever
            return sent[0].get("thinking_budget_tokens", 0)

        for level, tokens in (("low", 256), ("medium", 768), ("high", 1536), ("xhigh", 3072)):
            self.assertEqual(await budget(level), tokens)
        self.assertEqual(await budget("medium", kind="search"), 768)
        for off in ("none", "", None):
            self.assertEqual(await budget(off), 0)
        for kind in ("other", "memory", "control"):
            self.assertEqual(await budget("high", kind=kind), 0)
        for kind in ("code", "files", "search"):
            for level, expected in (("none", 0), ("low", 256), ("medium", 768), ("high", 1536), ("xhigh", 3072)):
                self.assertEqual(await budget(level, kind=kind), expected)
        self.assertTrue(256 <= await budget("xhigh", context=4096, words="ก" * 3000) < 2100)
        self.assertEqual(await budget("xhigh", context=4096, words="ก" * 9000), 0)  # The answer needs what is left

    async def test_a_screen_action_tells_how_likely_each_word_was(self):
        asked = []

        def route(request):
            asked.append(json.loads(request.content).get("logprobs"))
            word = {"token": "7", "logprob": -1.5}
            choice = {"delta": {"content": "7"}, "finish_reason": "stop", "logprobs": {"content": [word]}}
            return httpx.Response(200, text="data: " + json.dumps({"choices": [choice]}) + "\n\ndata: [DONE]\n\n")

        api = self.api(Engine(), route)
        [_ async for _ in api.stream([Message("user", "hi")], system="s", action_json=True)]
        self.assertEqual((asked, api.tokens), ([True], [("7", -1.5)]))
        api = self.api(Engine())
        api.tokens = [("7", -1.5)]
        self.assertEqual((await self.reply(api), api.tokens), ("ได้", []))  # Not those of an earlier action

    async def test_only_fairys_own_engine_is_told_which_replies_fit(self):
        """Left free, Holo ran on in broken JSON until its room was used up: up to 25 s, and nothing done."""
        sent, shape = [], local_vlm.answers([1, 4])

        def route(request):
            sent.append(json.loads(request.content).get("response_format"))
            return httpx.Response(200, text=REPLY)

        cloud = Profile.checked(Provider.GROQ, DEFAULT_ENDPOINTS[Provider.GROQ], "m")
        for api in (self.api(Engine(), route), ChatProvider(cloud, "k", httpx.MockTransport(route))):
            [_ async for _ in api.stream([Message("user", "hi")], system="s", action_json=shape)]
        self.assertEqual(sent[0], {"type": "json_object", "schema": shape})
        self.assertNotIn("schema", sent[1] or {})
        clicks = [r["properties"] for r in shape["anyOf"] if r["properties"]["action"]["const"] == "click"]
        self.assertEqual(clicks[0]["element"], {"enum": [1, 4]})  # No control that is not on the list
        kinds = lambda **k: {r["properties"]["action"]["const"] for r in local_vlm.answers(**k)["anyOf"]}  # noqa: E731
        self.assertEqual(kinds(zoom=True) - kinds(), {"zoom"})
        self.assertEqual(kinds(closeup=True), {"click", "wait"})

    async def test_act_uses_the_engine_too(self):
        def route(request):
            self.assertEqual(request.url.port, 5151)
            call = {"function": {"arguments": '{"a": 1}'}}
            return httpx.Response(200, json={"choices": [{"message": {"tool_calls": [call]}}]})

        api = self.api(Engine(), route)
        result = await api.act([Message("user", "hi")], system="s", schema={}, description="d")
        self.assertEqual(result, ({"a": 1}, ""))

    async def test_stop_while_loading_sets_cancel(self):
        engine = Engine(wait=True)
        task = asyncio.create_task(self.reply(self.api(engine)))
        while engine.cancel is None:
            await asyncio.sleep(0.01)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(engine.cancel.is_set())
        self.assertIsInstance(engine.cancel, threading.Event)

    async def test_engine_errors_become_fairy_errors(self):
        for code, failure in (
            ("model", Failure.MODEL),
            ("engine", Failure.ENGINE),
            ("incompatible", Failure.ENGINE_COMPAT),
            ("start", Failure.ENGINE),
        ):
            with self.assertRaises(FairyError) as caught:
                await self.reply(self.api(Engine(fail=code)))
            self.assertEqual(caught.exception.code, failure)

    async def test_image_without_mmproj_is_refused(self):
        engine = Engine()
        api = self.api(engine)
        with self.assertRaises(FairyError) as caught:
            await self.reply(api, Message("user", "look", images=(b"jpeg",)))
        self.assertEqual(caught.exception.code, Failure.VISION)
        self.assertIs(api.can_see, False)
        self.assertEqual(engine.asked, [])

    async def test_image_with_mmproj_is_sent(self):
        api = self.api(Engine(mmproj=Path("eyes.gguf")))
        self.assertEqual(await self.reply(api, Message("user", "look", images=(b"j",))), "ได้")

    def test_fairy_must_be_loopback(self):
        with self.assertRaises(FairyError) as caught:
            Profile.checked(Provider.FAIRY, "https://example.com")
        self.assertEqual(caught.exception.code, Failure.ENDPOINT)

    def test_new_failures_have_both_languages(self):
        for failure in (Failure.ENGINE, Failure.VISION):
            self.assertNotEqual(Strings("th").error(failure), Strings("en").error(failure))
        self.assertTrue(Strings("th")("fairy_setup"))


if __name__ == "__main__":
    unittest.main()
