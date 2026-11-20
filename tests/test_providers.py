import json
import unittest

import httpx

from fairy.core import DEFAULT_ENDPOINTS, Failure, FairyError, Message, Profile, Provider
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
        for provider in (Provider.NVIDIA, Provider.GEMINI):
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
                return httpx.Response(
                    200,
                    text='data: {"choices":[{"delta":{"content":"hello"}}]}\n\ndata: [DONE]\n\n',
                )

            api = ChatProvider(profile, "test", httpx.MockTransport(route))
            self.assertEqual(await api.models(), ["demo"])
            self.assertEqual([part async for part in api.stream([])], ["hello"])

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

    async def test_ollama_ndjson_and_model_listing(self):
        def route(request):
            if request.method == "GET":
                self.assertEqual(request.url.path, "/api/tags")
                return httpx.Response(200, json={"models": [{"name": "local-model"}]})
            self.assertEqual(request.url.path, "/api/chat")
            return httpx.Response(
                200, text='{"message":{"content":"สวัสดี"},"done":false}\n{"done":true}\n'
            )

        profile = Profile.checked(Provider.OLLAMA, "http://127.0.0.1:11434", "local-model")
        api = ChatProvider(profile, transport=httpx.MockTransport(route))
        self.assertEqual(await api.models(), ["local-model"])
        self.assertEqual([part async for part in api.stream([])], ["สวัสดี"])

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
