import json
from collections.abc import AsyncIterator
from contextlib import contextmanager

import httpx

from .core import CLOUD_PROVIDERS, Failure, FairyError, Message, Profile, Provider

SYSTEM_PROMPT = (
    "คุณคือ Fairy ผู้ช่วย AI ตอบเป็นภาษาไทยอย่างเป็นธรรมชาติ เว้นแต่ผู้ใช้ขอภาษาอื่น หากข้อมูลไม่พอให้บอกตรง ๆ"
)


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
        self, profile: Profile, secret: str = "", transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self.profile = Profile.checked(profile.provider, profile.endpoint, profile.model)
        self.secret = secret
        self.transport = transport
        if self.profile.provider in CLOUD_PROVIDERS and not secret:
            raise FairyError(Failure.KEY)

    @property
    def ollama(self) -> bool:
        return self.profile.provider is Provider.OLLAMA

    def client(self, read_timeout: float, *, google_catalog: bool = False) -> httpx.AsyncClient:
        headers = {"Authorization": f"Bearer {self.secret}"} if self.secret else {}
        if google_catalog:
            headers = {"x-goog-api-key": self.secret}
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

    async def stream(self, messages: list[Message]) -> AsyncIterator[str]:
        if not self.profile.model:
            raise FairyError(Failure.MODEL)
        payload = {
            "model": self.profile.model,
            "stream": True,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                *({"role": item.role, "content": item.content} for item in messages),
            ],
        }
        has_text = False
        with safe_errors():
            async with self.client(120) as client:
                path = "api/chat" if self.ollama else "chat/completions"
                if self.profile.provider is Provider.GEMINI:
                    path = "openai/chat/completions"
                async with client.stream("POST", path, json=payload) as response:
                    response.raise_for_status()
                    async for content in self._events(response):
                        if content:
                            has_text = True
                            yield content
        if not has_text:
            raise FairyError(Failure.EMPTY)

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
