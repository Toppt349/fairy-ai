import json
import unittest

import httpx

from fairy.core import DEFAULT_ENDPOINTS, Failure, FairyError, Message, Profile, Provider
from fairy.persona import Persona
from fairy.providers import ChatProvider


class ProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_openai_discovery_and_sse(self):
        def route(request):
            self.assertEqual(request.headers["authorization"], "Bearer test-key")
            if request.method == "GET":
                self.assertEqual(request.url.path, "/v1/models")
                return httpx.Response(200, json={"data": [{"id": "model-b"}, {"id": "model-a"}]})
            self.assertEqual(request.url.path, "/v1/chat/completions")
            payload = json.loads(request.content)
            self.assertEqual(payload["model"], "model-b")
            self.assertTrue(payload["stream"])
            self.assertEqual(
                payload["messages"][0], {"role": "system", "content": Persona().instructions()}
            )
            self.assertEqual(payload["messages"][-1]["content"], "ช่วยหน่อย")
            return httpx.Response(
                200,
                text=': ping\n\ndata: {"choices":[{"delta":{"content":"ได้"}}]}\n\n'
                'data: {"choices":[{"delta":{"content":"เลย"},"finish_reason":"stop"}]}\n\n'
                'data: {"choices":[]}\n\ndata: [DONE]\n\n',
            )

        profile = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "model-b")
        api = ChatProvider(profile, "test-key", httpx.MockTransport(route))
        self.assertEqual(await api.models(), ["model-a", "model-b"])
        self.assertEqual(
            [part async for part in api.stream([Message("user", "ช่วยหน่อย")])], ["ได้", "เลย"]
        )

    async def test_cloud_presets_catalog_and_stream(self):
        for provider in (Provider.NVIDIA, Provider.GROQ, Provider.GEMINI):
            base = DEFAULT_ENDPOINTS[provider]
            profile = Profile.checked(provider, base, "demo")
            with self.assertRaises(FairyError):
                ChatProvider(profile)
            with self.assertRaises(FairyError):
                Profile.checked(provider, "https://example.test")

            def route(request):
                if request.method == "GET" and provider is Provider.GEMINI:
                    self.assertEqual(request.headers["x-goog-api-key"], "test")
                    self.assertEqual(request.url.path, "/v1beta/models")
                    if "pageToken" not in request.url.params:
                        return httpx.Response(
                            200,
                            json={
                                "models": [
                                    {
                                        "name": "models/embed",
                                        "supportedGenerationMethods": ["embedContent"],
                                    }
                                ],
                                "nextPageToken": "next",
                            },
                        )
                    return httpx.Response(
                        200,
                        json={
                            "models": [
                                {
                                    "name": "models/demo",
                                    "supportedGenerationMethods": ["generateContent"],
                                }
                            ]
                        },
                    )
                self.assertEqual(request.headers["authorization"], "Bearer test")
                if request.method == "GET":
                    self.assertEqual(str(request.url), base + "/models")
                    return httpx.Response(200, json={"data": [{"id": "demo"}]})
                path = (
                    "/openai/chat/completions"
                    if provider is Provider.GEMINI
                    else "/chat/completions"
                )
                self.assertEqual(str(request.url), base + path)
                self.assertEqual(json.loads(request.content)["messages"][0]["role"], "system")
                return httpx.Response(
                    200,
                    text='data: {"choices":[{"delta":{"content":"hello"}}]}\n\ndata: [DONE]\n\n',
                )

            api = ChatProvider(profile, "test", httpx.MockTransport(route))
            self.assertEqual(await api.models(), ["demo"])
            self.assertEqual([part async for part in api.stream([])], ["hello"])

    async def test_groq_vision_chat_sends_image_and_bearer_key(self):
        import base64

        from fairy.core import Message

        picture = b"test-image"

        def route(request):
            self.assertEqual(str(request.url), "https://api.groq.com/openai/v1/chat/completions")
            self.assertEqual(request.headers["authorization"], "Bearer test-key")
            content = json.loads(request.content)["messages"][-1]["content"]
            self.assertEqual(
                content[1]["image_url"]["url"],
                "data:image/jpeg;base64," + base64.b64encode(picture).decode(),
            )
            return httpx.Response(
                200,
                text='data: {"choices":[{"delta":{"content":"click 10 20"}}]}\n\ndata: [DONE]\n\n',
            )

        api = ChatProvider(
            Profile.checked(Provider.GROQ, DEFAULT_ENDPOINTS[Provider.GROQ], "vision-test"),
            "test-key",
            httpx.MockTransport(route),
        )
        self.assertEqual(
            [s async for s in api.stream([Message("user", "click", images=(picture,))])],
            ["click 10 20"],
        )

    async def test_lm_studio_server_address_uses_versioned_routes(self):
        expected_paths = ["/v1/models", "/v1/chat/completions"]

        def route(request):
            self.assertEqual(request.url.path, expected_paths.pop(0))
            self.assertEqual(request.headers["authorization"], "Bearer local-token")
            if request.method == "GET":
                return httpx.Response(200, json={"data": [{"id": "local-model"}]})
            return httpx.Response(
                200, text='data: {"choices":[{"delta":{"content":"สวัสดี"}}]}\n\ndata: [DONE]\n\n'
            )

        api = ChatProvider(
            Profile(Provider.LM_STUDIO, "http://127.0.0.1:1234/", "local-model"),
            "local-token",
            httpx.MockTransport(route),
        )
        self.assertEqual(await api.models(), ["local-model"])
        self.assertEqual([part async for part in api.stream([])], ["สวัสดี"])
        self.assertEqual(expected_paths, [])

    async def test_local_action_output_format(self):
        for provider in (Provider.OLLAMA, Provider.LM_STUDIO):

            def route(request):
                data = json.loads(request.content)
                if provider == Provider.OLLAMA:
                    self.assertEqual(data["format"], "json")
                    self.assertEqual(data["options"]["temperature"], 0)
                    return httpx.Response(200, text='{"message":{"content":"{}"},"done":true}\n')
                self.assertEqual(data["response_format"], {"type": "json_object"})
                self.assertEqual(data["temperature"], 0)
                return httpx.Response(
                    200, text='data: {"choices":[{"delta":{"content":"{}"}}]}\n\ndata: [DONE]\n\n'
                )

            api = ChatProvider(
                Profile.checked(provider, "http://localhost:1234", "test"),
                transport=httpx.MockTransport(route),
            )
            self.assertEqual(
                [s async for s in api.stream([], system="test", action_json=True)], ["{}"]
            )

    async def test_ollama_ndjson_and_model_listing(self):
        def route(request):
            if request.method == "GET":
                self.assertEqual(request.url.path, "/api/tags")
                return httpx.Response(200, json={"models": [{"name": "local-model"}]})
            self.assertEqual(request.url.path, "/api/chat")
            self.assertEqual(json.loads(request.content)["messages"][0]["role"], "system")
            return httpx.Response(
                200, text='{"message":{"content":"สวัสดี"},"done":false}\n{"done":true}\n'
            )

        profile = Profile.checked(Provider.OLLAMA, "http://127.0.0.1:11434", "local-model")
        api = ChatProvider(profile, transport=httpx.MockTransport(route))
        self.assertEqual(await api.models(), ["local-model"])
        self.assertEqual([part async for part in api.stream([])], ["สวัสดี"])

    async def test_claude_discovery_persona_and_stream(self):
        persona = Persona(address="boss", humor="off")
        profile = Profile.checked(Provider.CLAUDE, DEFAULT_ENDPOINTS[Provider.CLAUDE], "demo")
        self.assertFalse(profile.local)
        with self.assertRaises(FairyError):
            Profile.checked(Provider.CLAUDE, "https://example.test/v1")
        with self.assertRaises(FairyError):
            ChatProvider(profile)

        def route(request):
            self.assertEqual(request.url.host, "api.anthropic.com")
            self.assertEqual(request.headers["x-api-key"], "claude-test")
            self.assertEqual(request.headers["anthropic-version"], "2023-06-01")
            self.assertNotIn("authorization", request.headers)
            if request.method == "GET":
                self.assertEqual(request.url.path, "/v1/models")
                if request.url.params.get("after_id") == "first":
                    return httpx.Response(200, json={"data": [{"id": "demo"}], "has_more": False})
                return httpx.Response(
                    200, json={"data": [{"id": "first"}], "has_more": True, "last_id": "first"}
                )
            self.assertEqual(request.url.path, "/v1/messages")
            payload = json.loads(request.content)
            self.assertEqual(payload["system"], persona.instructions())
            self.assertEqual(payload["messages"], [{"role": "user", "content": "ช่วย Debug Python"}])
            self.assertGreater(payload["max_tokens"], 0)
            self.assertTrue(payload["stream"])
            return httpx.Response(
                200,
                text='data: {"type":"content_block_delta","delta":{"type":"thinking_delta"}}\n\n'
                'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"ได้ค่ะ"}}\n\n'
                'data: {"type":"message_delta","delta":{"stop_reason":"end_turn"}}\n\n'
                'data: {"type":"message_stop"}\n\n',
            )

        api = ChatProvider(profile, "claude-test", httpx.MockTransport(route), persona=persona)
        self.assertEqual(await api.models(), ["demo", "first"])
        self.assertEqual(
            [part async for part in api.stream([Message("user", "ช่วย Debug Python")])],
            ["ได้ค่ะ"],
        )

    async def test_claude_requires_successful_stream_stop(self):
        profile = Profile(Provider.CLAUDE, DEFAULT_ENDPOINTS[Provider.CLAUDE], "demo")
        for events, code in (
            ([], Failure.INCOMPLETE),
            (
                [
                    {"type": "message_delta", "delta": {"stop_reason": "max_tokens"}},
                    {"type": "message_stop"},
                ],
                Failure.INCOMPLETE,
            ),
            ([{"type": "error", "error": {"type": "rate_limit_error"}}], Failure.RATE_LIMIT),
        ):
            wire = [
                {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "ร่าง"}},
                *events,
            ]
            body = "".join("data: " + json.dumps(event) + "\n\n" for event in wire)
            api = ChatProvider(
                profile,
                "claude-test",
                httpx.MockTransport(lambda _: httpx.Response(200, text=body)),
            )
            parts = []
            with self.assertRaises(FairyError) as error:
                async for part in api.stream([Message("user", "ขอรายละเอียด")]):
                    parts.append(part)
            self.assertEqual(parts, ["ร่าง"])
            self.assertEqual(error.exception.code, code)

    async def test_incomplete_stream_is_not_success(self):
        profile = Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "local-model")
        api = ChatProvider(
            profile,
            transport=httpx.MockTransport(
                lambda _: httpx.Response(
                    200, text='data: {"choices":[{"delta":{"content":"partial"}}]}\n\n'
                )
            ),
        )
        parts = []
        with self.assertRaises(FairyError) as error:
            async for part in api.stream([]):
                parts.append(part)
        self.assertEqual(parts, ["partial"])
        self.assertEqual(error.exception.code, Failure.INCOMPLETE)

    async def test_rejects_redirect_without_sending_key_to_another_host(self):
        requests = []

        def route(request):
            requests.append(str(request.url))
            return httpx.Response(307, headers={"location": "https://other.example.test/v1/models"})

        profile = Profile.checked(Provider.COMPATIBLE, "https://example.test/v1")
        api = ChatProvider(profile, "test-secret", httpx.MockTransport(route))
        with self.assertRaises(FairyError):
            await api.models()
        self.assertEqual(requests, ["https://example.test/v1/models"])

    async def test_provider_errors_omit_response_body(self):
        profile = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "cloud-model")
        api = ChatProvider(
            profile, "test-key", httpx.MockTransport(lambda _: httpx.Response(401, text="secret"))
        )
        with self.assertRaises(FairyError) as error:
            await api.models()
        self.assertEqual(error.exception.code, Failure.AUTH)
        self.assertNotIn("secret", str(error.exception))


class VisionAndToolTests(unittest.IsolatedAsyncioTestCase):
    SCHEMA = {"type": "object", "properties": {"do": {"type": "string"}}, "required": ["do"]}

    def provider(self, kind, route):
        endpoints = {
            Provider.OPENAI: "https://api.openai.com/v1",
            Provider.CLAUDE: "https://api.anthropic.com/v1",
            Provider.OLLAMA: "http://127.0.0.1:11434",
            Provider.LM_STUDIO: "http://127.0.0.1:1234/v1",
        }
        profile = Profile.checked(kind, endpoints[kind], "m")
        secret = "" if kind in {Provider.OLLAMA, Provider.LM_STUDIO} else "k"
        return ChatProvider(profile, secret, httpx.MockTransport(route))

    async def act(self, api):
        shot = Message("user", "look", images=(b"\xff\xd8jpeg",))
        return await api.act([shot], system="sys", schema=self.SCHEMA, description="d")

    async def test_openai_style_tool_call_and_image(self):
        seen = {}

        def route(request):
            seen.update(json.loads(request.content))
            message = {
                "content": None,
                "tool_calls": [{"function": {"name": "act", "arguments": '{"do":"click","id":2}'}}],
            }
            return httpx.Response(200, json={"choices": [{"message": message}]})

        for kind in (Provider.OPENAI, Provider.LM_STUDIO):
            api = self.provider(kind, route)
            self.assertEqual(await self.act(api), ({"do": "click", "id": 2}, ""))
            self.assertTrue(api.tools_ok)
            self.assertEqual(seen["tool_choice"], "required")
            self.assertEqual(seen["tools"][0]["function"]["parameters"], self.SCHEMA)
            image = seen["messages"][1]["content"][1]
            self.assertTrue(image["image_url"]["url"].startswith("data:image/jpeg;base64,"))

    async def test_claude_and_ollama_formats(self):
        def claude(request):
            payload = json.loads(request.content)
            self.assertEqual(payload["tool_choice"], {"type": "tool", "name": "act"})
            self.assertEqual(payload["messages"][0]["content"][0]["type"], "image")
            self.assertEqual(payload["system"], "sys")
            return httpx.Response(
                200, json={"content": [{"type": "tool_use", "input": {"do": "key", "keys": "tab"}}]}
            )

        self.assertEqual(
            await self.act(self.provider(Provider.CLAUDE, claude)),
            ({"do": "key", "keys": "tab"}, ""),
        )

        def ollama(request):
            payload = json.loads(request.content)
            self.assertEqual(request.url.path, "/api/chat")
            self.assertEqual(len(payload["messages"][1]["images"]), 1)
            call = {"function": {"name": "act", "arguments": {"do": "wait"}}}
            return httpx.Response(200, json={"message": {"content": "", "tool_calls": [call]}})

        self.assertEqual(
            await self.act(self.provider(Provider.OLLAMA, ollama)), ({"do": "wait"}, "")
        )

    async def test_unsupported_tools_fall_back_without_raising(self):
        calls = []

        def refuses(request):
            calls.append(request)
            return httpx.Response(400, json={"error": "tools are not supported"})

        api = self.provider(Provider.LM_STUDIO, refuses)
        self.assertEqual(await self.act(api), (None, ""))
        self.assertIs(api.tools_ok, False)

        def text_only(request):
            return httpx.Response(
                200, json={"choices": [{"message": {"content": '{"do":"wait"}'}}]}
            )

        api = self.provider(Provider.LM_STUDIO, text_only)
        self.assertEqual(await self.act(api), (None, '{"do":"wait"}'))
        self.assertIs(api.tools_ok, False)

        def broken(request):
            return httpx.Response(401, json={})

        with self.assertRaises(FairyError) as err:
            await self.act(self.provider(Provider.OPENAI, broken))
        self.assertEqual(err.exception.code, Failure.AUTH)

    async def test_gemini_current_models_use_supported_low_latency_effort(self):
        for model, level in (
            ("gemini-helium", "minimal"),
            ("gemini-4-neon", "low"),
            ("gemini-3.8-flash", "low"),
            ("gemini-2.5-flash", "none"),
        ):
            profile = Profile.checked(
                Provider.GEMINI, "https://generativelanguage.googleapis.com/v1beta", model
            )
            api = ChatProvider(profile, "test")
            api.kind = "control"
            self.assertEqual(api._effort(), level)

    async def test_gemini_control_disables_thinking_and_retries_on_400(self):
        payloads = []

        def route(request):
            body = json.loads(request.content)
            payloads.append(body)
            if "reasoning_effort" in body and len(payloads) == 1:
                return httpx.Response(400, json={"error": "unsupported reasoning_effort"})
            msg = {
                "content": None,
                "tool_calls": [{"function": {"name": "act", "arguments": '{"do":"wait"}'}}],
            }
            return httpx.Response(200, json={"choices": [{"message": msg}]})

        profile = Profile.checked(
            Provider.GEMINI, "https://generativelanguage.googleapis.com/v1beta", "gemini-3.5-flash"
        )
        api = ChatProvider(profile, "k", httpx.MockTransport(route))
        api.kind = "control"
        self.assertEqual(await self.act(api), ({"do": "wait"}, ""))
        self.assertTrue(api.tools_ok)
        self.assertEqual(payloads[0].get("reasoning_effort"), "low")
        self.assertNotIn("reasoning_effort", payloads[1])
