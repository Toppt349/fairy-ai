import base64
import json
from collections.abc import AsyncIterator
from contextlib import contextmanager

import httpx

from .core import CLOUD_PROVIDERS, Failure, FairyError, Message, Profile, Provider
from .persona import Persona


@contextmanager
def safe_errors():
    try:
        yield
    except httpx.HTTPStatusError as exc:
        code = {
            401: Failure.AUTH,
            403: Failure.AUTH,
            404: Failure.MODEL,
            429: Failure.RATE_LIMIT,
        }.get(exc.response.status_code, Failure.UNAVAILABLE)
        raise FairyError(code) from None
    except httpx.TimeoutException:
        raise FairyError(Failure.TIMEOUT) from None
    except (httpx.HTTPError, httpx.InvalidURL):
        raise FairyError(Failure.UNAVAILABLE) from None
    except (ValueError, TypeError, KeyError, AttributeError):
        raise FairyError(Failure.PROTOCOL) from None


class ChatProvider:
    def __init__(
        self,
        profile: Profile,
        secret: str = "",
        transport: httpx.AsyncBaseTransport | None = None,
        *,
        persona: Persona = Persona(),
        desktop_context: str = "",
    ) -> None:
        self.profile = Profile.checked(profile.provider, profile.endpoint, profile.model)
        self.secret = secret
        self.transport = transport
        self.persona = persona
        self.desktop_context = desktop_context
        # None until tried: whether this model accepts images and native tool calls.
        self.can_see: bool | None = None
        self.tools_ok: bool | None = None
        if self.profile.provider in CLOUD_PROVIDERS and not secret:
            raise FairyError(Failure.KEY)

    @property
    def ollama(self) -> bool:
        return self.profile.provider is Provider.OLLAMA

    def client(self, read_timeout: float, *, google_catalog: bool = False) -> httpx.AsyncClient:
        headers = {"Authorization": f"Bearer {self.secret}"} if self.secret else {}
        if google_catalog:
            headers = {"x-goog-api-key": self.secret}
        elif self.profile.provider is Provider.CLAUDE:
            headers = {"x-api-key": self.secret, "anthropic-version": "2023-06-01"}
        return httpx.AsyncClient(
            base_url=self.profile.api_endpoint + "/",
            headers=headers,
            timeout=httpx.Timeout(read_timeout, connect=5),
            follow_redirects=False,
            trust_env=False,
            transport=self.transport,
        )

    async def models(self) -> list[str]:
        with safe_errors():
            google = self.profile.provider is Provider.GEMINI
            async with self.client(10, google_catalog=google) as client:
                if google:
                    return await self._gemini_models(client)
                if self.profile.provider is Provider.CLAUDE:
                    return await self._claude_models(client)
                response = await client.get("api/tags" if self.ollama else "models")
                response.raise_for_status()
                records = response.json()["models" if self.ollama else "data"]
                if not isinstance(records, list):
                    raise FairyError(Failure.PROTOCOL)
                key = "name" if self.ollama else "id"
                return sorted({m[key] for m in records if isinstance(m.get(key), str) and m[key]})

    async def _gemini_models(self, client: httpx.AsyncClient) -> list[str]:
        names = set()
        params = {"pageSize": "1000"}
        seen = set()
        while True:
            response = await client.get("models", params=params)
            response.raise_for_status()
            page = response.json()
            for record in page.get("models", []):
                if "generateContent" in record.get("supportedGenerationMethods", []):
                    names.add(record["name"].removeprefix("models/"))
            token = page.get("nextPageToken")
            if not token:
                return sorted(names)
            if token in seen:
                raise FairyError(Failure.PROTOCOL)
            seen.add(token)
            params["pageToken"] = token

    async def _claude_models(self, client: httpx.AsyncClient) -> list[str]:
        names = set()
        cursors = set()
        params = {}
        while True:
            response = await client.get("models", params=params)
            response.raise_for_status()
            page = response.json()
            records = page["data"]
            if not isinstance(records, list):
                raise FairyError(Failure.PROTOCOL)
            names.update(item["id"] for item in records if isinstance(item.get("id"), str))
            if not page.get("has_more"):
                return sorted(names)
            cursor = page["last_id"]
            if not isinstance(cursor, str) or not cursor or cursor in cursors:
                raise FairyError(Failure.PROTOCOL)
            cursors.add(cursor)
            params["after_id"] = cursor

    async def stream(
        self, messages: list[Message], *, system: str | None = None
    ) -> AsyncIterator[str]:
        if not self.profile.model:
            raise FairyError(Failure.MODEL)
        if system is None:
            system = self.persona.instructions()
            if self.desktop_context:
                system += "\n\n" + self.desktop_context
        turns = self._turns(messages)
        payload = {"model": self.profile.model, "stream": True, "messages": turns}
        claude = self.profile.provider is Provider.CLAUDE
        if claude:
            payload.update(system=system, max_tokens=4096)
            path = "messages"
        else:
            turns.insert(0, {"role": "system", "content": system})
            path = "api/chat" if self.ollama else "chat/completions"
            if self.profile.provider is Provider.GEMINI:
                path = "openai/chat/completions"
        has_text = False
        with safe_errors():
            async with self.client(120) as client:
                async with client.stream("POST", path, json=payload) as response:
                    response.raise_for_status()
                    events = self._claude_events(response) if claude else self._events(response)
                    async for content in events:
                        if content:
                            has_text = True
                            yield content
        if not has_text:
            raise FairyError(Failure.EMPTY)

    def _turns(self, messages: list[Message]) -> list[dict]:
        """Chat turns in this provider's wire format, with any screenshots attached."""
        turns = []
        for item in messages:
            if not item.images:
                turns.append({"role": item.role, "content": item.content})
                continue
            pictures = [base64.b64encode(image).decode() for image in item.images]
            if self.profile.provider is Provider.CLAUDE:
                parts = [
                    {
                        "type": "image",
                        "source": {"type": "base64", "media_type": "image/jpeg", "data": data},
                    }
                    for data in pictures
                ] + [{"type": "text", "text": item.content}]
                turns.append({"role": item.role, "content": parts})
            elif self.ollama:
                turns.append({"role": item.role, "content": item.content, "images": pictures})
            else:
                parts = [{"type": "text", "text": item.content}] + [
                    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + data}}
                    for data in pictures
                ]
                turns.append({"role": item.role, "content": parts})
        return turns

    async def act(
        self, messages: list[Message], *, system: str, schema: dict, description: str
    ) -> tuple[dict | None, str]:
        """Ask for one action through the provider's native tool calling.

        Returns (arguments, text). arguments is None when the model or server does not do
        tool calls, in which case later turns should use plain streamed JSON instead.
        """
        if not self.profile.model:
            raise FairyError(Failure.MODEL)
        turns = self._turns(messages)
        claude = self.profile.provider is Provider.CLAUDE
        if claude:
            payload = {
                "model": self.profile.model,
                "max_tokens": 1024,
                "system": system,
                "messages": turns,
                "tools": [{"name": "act", "description": description, "input_schema": schema}],
                "tool_choice": {"type": "tool", "name": "act"},
            }
            path = "messages"
        else:
            turns.insert(0, {"role": "system", "content": system})
            tool = {
                "type": "function",
                "function": {"name": "act", "description": description, "parameters": schema},
            }
            payload = {
                "model": self.profile.model,
                "stream": False,
                "messages": turns,
                "tools": [tool],
            }
            if not self.ollama:
                payload["tool_choice"] = "required"
            path = "api/chat" if self.ollama else "chat/completions"
            if self.profile.provider is Provider.GEMINI:
                path = "openai/chat/completions"
        with safe_errors():
            async with self.client(120) as client:
                response = await client.post(path, json=payload)
                if response.status_code in {400, 404, 405, 422, 501}:
                    self.tools_ok = False
                    return None, ""
                response.raise_for_status()
                data = response.json()
        call, text = self._tool_call(data, claude)
        self.tools_ok = call is not None
        return call, text

    def _tool_call(self, data: dict, claude: bool) -> tuple[dict | None, str]:
        try:
            if claude:
                text = ""
                for block in data.get("content", []):
                    if block.get("type") == "tool_use" and isinstance(block.get("input"), dict):
                        return block["input"], ""
                    if block.get("type") == "text":
                        text += block.get("text", "")
                return None, text
            message = data["message"] if self.ollama else data["choices"][0]["message"]
            text = message.get("content") or ""
            for call in message.get("tool_calls") or []:
                arguments = call["function"]["arguments"]
                if isinstance(arguments, str):
                    arguments = json.loads(arguments)
                if isinstance(arguments, dict):
                    return arguments, text
            return None, text
        except (ValueError, TypeError, KeyError, IndexError, AttributeError):
            return None, ""

    async def _claude_events(self, response: httpx.Response) -> AsyncIterator[str]:
        stop_reason = None
        async for data in self._sse(response):
            event = json.loads(data)
            kind = event.get("type")
            if kind == "error":
                code = (
                    Failure.RATE_LIMIT
                    if event.get("error", {}).get("type") == "rate_limit_error"
                    else Failure.UNAVAILABLE
                )
                raise FairyError(code)
            if kind == "content_block_delta" and event["delta"]["type"] == "text_delta":
                yield event["delta"]["text"]
            if kind == "message_delta":
                stop_reason = event["delta"].get("stop_reason") or stop_reason
            if kind == "message_stop" and stop_reason in {"end_turn", "stop_sequence", "refusal"}:
                return
        raise FairyError(Failure.INCOMPLETE)

    async def _events(self, response: httpx.Response) -> AsyncIterator[str]:
        if self.ollama:
            lines = (line async for line in response.aiter_lines() if line.strip())
        else:
            lines = self._sse(response)
        finished = False
        async for data in lines:
            if not self.ollama and data == "[DONE]":
                return
            event = json.loads(data)
            if event.get("error"):
                raise FairyError(Failure.UNAVAILABLE)
            if self.ollama:
                yield event.get("message", {}).get("content") or ""
                if event.get("done") is True:
                    if event.get("done_reason") == "length":
                        raise FairyError(Failure.INCOMPLETE)
                    return
            else:
                choices = event.get("choices", [])
                if choices:
                    choice = choices[0]
                    yield choice.get("delta", {}).get("content") or ""
                    reason = choice.get("finish_reason")
                    if reason in {"length", "content_filter"}:
                        raise FairyError(Failure.INCOMPLETE)
                    finished = finished or reason is not None
        if not finished:
            raise FairyError(Failure.INCOMPLETE)

    @staticmethod
    async def _sse(response: httpx.Response) -> AsyncIterator[str]:
        data: list[str] = []
        async for line in response.aiter_lines():
            if not line and data:
                yield "\n".join(data)
                data.clear()
            elif line.startswith("data:"):
                data.append(line[5:].lstrip(" "))
        if data:
            yield "\n".join(data)
