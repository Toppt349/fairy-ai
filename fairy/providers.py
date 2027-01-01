import asyncio
import base64
import json
import math
import re
import threading
import time
from collections.abc import AsyncIterator
from contextlib import contextmanager

import httpx

from .core import CLOUD_PROVIDERS, Failure, FairyError, Message, Profile, Provider
from .local_llm import EngineError, LocalEngine, shared
from .persona import Persona
from .tls import trusted
from .usage import Call, estimate_turns, reported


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


# Sampling for Fairy's own small models, by what the request is for: (temperature, top_p).
SAMPLING = {
    **dict.fromkeys(
        ("code", "control", "translate", "other"), (0.15, 0.85)
    ),  # Exact work; "other" is a one-word routing answer
    **dict.fromkeys(("search", "files"), (0.25, 0.90)),  # Answers kept to the sources
}
CHAT_SAMPLING = (0.65, 0.95)

QUICK_KINDS = ("chat", "other", "search", "memory", "control", "desktop")  # Requests whose thinking can be chosen
EFFORTS = ("none", "low", "medium", "high", "xhigh")
# Tokens Fairy's own models may think before they answer. Three sums that gemma-4-E4B got wrong at once took it 470 to
# 690: at 256 it got one right, at 768 all three.
THINKING = {"low": 256, "medium": 768, "high": 1536, "xhigh": 3072}
ANSWER_ROOM = 1024  # Tokens kept free for the answer itself
ALWAYS_THINK = ("gemini-3", "gemini-4")  # Google: "none" is not taken here, and without a level they think at length
NOT_MINIMAL: set[str] = set()  # Models that refused the smallest level: low is the least they take
RESTING: dict[tuple, float] = {}  # (endpoint, model, key) out of requests, and when to ask it again


class _CutOff(FairyError):
    """The stream ended early or hit its output limit, independently of any filter."""


class _LengthCut(_CutOff):
    """Explicit length stop, distinct from a network interruption or a filter."""


def _shorter_evidence(turns):
    """Keep the full question and source labels even when dropping long extracts."""
    first = int(turns[0]["role"] == "system")
    if len(turns) - first > 2:
        return turns[:first] + turns[first + 2:]
    text = turns[-1]["content"]
    intro, _, rest = text.partition("\nEvidence:\n")
    evidence, _, question = rest.rpartition("\nQuestion: ")
    if not evidence or not question:
        return None
    blocks = re.split(r"\n\n(?=\[\d+\] )", evidence)
    shorter = []
    for block in blocks:
        title, sep, body = block.partition("\n")
        if len(body) > 200:
            keep = max(80, len(body) // 3)
            body = body[:keep] + "\n…\n" + body[-keep:]
        shorter.append(title + sep + body)
    joined = "\n\n".join(shorter)
    if len(joined) >= len(evidence):
        return None
    prompt = f"{intro}\nEvidence:\n{joined}\nQuestion: {question}"
    return [*turns[:-1], {**turns[-1], "content": prompt}]


def _mixed_tokens(turns):
    extra = sum(len(re.findall(r"[ก-๛]", t["content"])) for t in turns if isinstance(t["content"], str))
    return estimate_turns(turns) + extra // 3


def _fit_evidence(turns, context):
    # Thai can require substantially more space than the normal estimate of three characters/token.
    budget = context - min(ANSWER_ROOM, context // 4)
    while budget > 0:
        if _mixed_tokens(turns) <= budget:
            break
        smaller = _shorter_evidence(turns)
        if not smaller:
            break
        turns = smaller
    return turns


def _less_code(turns, first):
    """Preserve the original task and the latest tool pair, including any refusal to edit."""
    # History alternates task, action, result. Only shorten tool output, never user instructions.
    for i in range(first + 2, len(turns), 2):
        text = turns[i].get("content")
        if isinstance(text, str) and text.startswith("Result:") and len(text) > 600:
            keep = min(800, len(text) // 4)
            summary = text[:keep] + "\n[... omitted, read specific lines if needed ...]\n" + text[-keep:]
            return [*turns[:i], {**turns[i], "content": summary}, *turns[i + 1:]]
    if len(turns) - first >= 5:
        return turns[:first + 1] + turns[first + 3:]
    return None


def lighter(turns: list[dict], kind: str) -> list[dict] | None:
    """The request with less in it, after the engine said it does not fit: the oldest turns go first, then the middle
    of a long text Fairy added herself. None when only the user's own words are left."""
    first = 1 if turns and turns[0]["role"] == "system" else 0
    if kind == "code":
        return _less_code(turns, first)
    if len(turns) - first > 1:
        return turns[:first] + turns[first + 2 if len(turns) - first > 2 else first + 1 :]
    text = turns[-1]["content"]
    if kind not in ("search", "files") or not isinstance(text, str) or len(text) < 2000:
        return None
    keep = int(len(text) * 0.35)
    return [*turns[:-1], {**turns[-1], "content": f"{text[:keep]}\n…\n{text[-keep:]}"}]


def rest_seconds(header: str, body: bytes) -> int:
    """How long a "too many requests" reply says to wait. Google writes it in the body."""
    found = re.search(rb'"retryDelay":\s*"(\d+)', body) or re.match(rb"(\d+)", header.encode())
    return int(found[1]) if found else 0


class ChatProvider:
    def __init__(
        self,
        profile: Profile,
        secret: str = "",
        transport: httpx.AsyncBaseTransport | None = None,
        *,
        persona: Persona = Persona(),
        desktop_context: str = "",
        memory_context: str = "",
        engine=None,
    ) -> None:
        self.profile = Profile.checked(profile.provider, profile.endpoint, profile.model)
        self.secret = secret
        self.transport = transport
        self.persona = persona
        self.desktop_context = desktop_context
        self.memory_context = memory_context  # What the user asked Fairy to remember
        # None until tried: whether this model accepts images and native tool calls.
        self.can_see: bool | None = None
        self.tools_ok: bool | None = None
        # What each request cost, newest last, and what the next requests are for.
        self.calls: list[Call] = []
        self.tokens: list[tuple[str, float]] = []  # The last screen action in pieces, with the log chance of each
        self.kind = "chat"
        self.ask_usage = True  # Ask a streaming server to report its token counts
        # How hard to think before answering: None sends nothing (tools keep the model's own way), "" is automatic,
        # or one of EFFORTS as the user chose.
        self.effort: str | None = None
        self._effort_unsupported: bool = False
        if self.profile.provider in CLOUD_PROVIDERS and not secret:
            raise FairyError(Failure.KEY)
        self._engine = engine
        self._running = None  # Where Fairy's own engine listens, once started

    @property
    def ollama(self) -> bool:
        return self.profile.provider is Provider.OLLAMA

    @property
    def local_engine(self):
        return self._engine or shared()

    async def ready(self) -> None:
        """Make sure the model can be asked now (only Fairy's own may still need loading)."""
        await self._ready([])

    def sees(self) -> bool:
        """False only when it is certain that this model cannot be given pictures."""
        if self.profile.provider is not Provider.FAIRY:
            return self.can_see is not False
        model = self.local_engine.library.find(self.profile.model)
        return bool(model and model.mmproj)

    @staticmethod
    async def _check_length(response: httpx.Response) -> None:
        """llama.cpp (also inside other servers) names a prompt that does not fit; say so plainly."""
        if response.status_code == 400:
            if b"exceed_context_size_error" in await response.aread():
                raise FairyError(Failure.CONTEXT)

    async def _ready(self, messages: list[Message]) -> None:
        """Start Fairy's own engine before a request; every other provider is already running."""
        if self.profile.provider is not Provider.FAIRY:
            return
        engine = self.local_engine
        model = engine.library.find(self.profile.model)
        if model and not model.mmproj:
            self.can_see = False
            if any(message.images for message in messages):
                raise FairyError(Failure.VISION)
        cancel = threading.Event()
        try:
            workload = self.kind
            if workload == "code" and getattr(self, "code_speed", "") == "turbo":
                workload = "code_turbo"
            options = {"workload": workload} if isinstance(engine, LocalEngine) else {}
            self._running = await asyncio.to_thread(engine.ensure, self.profile.model, cancel, **options)
        except asyncio.CancelledError:
            cancel.set()  # The loading thread stops the process
            raise
        except EngineError as exc:
            failures = {"model": Failure.MODEL, "incompatible": Failure.ENGINE_COMPAT}
            raise FairyError(failures.get(exc.code, Failure.ENGINE)) from None

    def client(self, read_timeout: float, *, google_catalog: bool = False) -> httpx.AsyncClient:
        secret = self._running.key if self._running else self.secret
        base = self._running.url if self._running else self.profile.api_endpoint
        headers = {"Authorization": f"Bearer {secret}"} if secret else {}
        if google_catalog:
            headers = {"x-goog-api-key": self.secret}
        elif self.profile.provider is Provider.CLAUDE:
            headers = {"x-api-key": self.secret, "anthropic-version": "2023-06-01"}
        return httpx.AsyncClient(
            base_url=base + "/",
            headers=headers,
            timeout=httpx.Timeout(read_timeout, connect=5),
            follow_redirects=False,
            trust_env=False,
            verify=trusted(),
            transport=self.transport,
        )

    async def models(self) -> list[str]:
        if self.profile.provider is Provider.FAIRY:
            return sorted(model.name for model in self.local_engine.library.models())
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
        self, messages: list[Message], *, system: str | None = None, action_json: bool | dict = False
    ) -> AsyncIterator[str]:
        if not self.profile.model:
            raise FairyError(Failure.MODEL)
        quota = (self.profile.endpoint, self.profile.model, self.secret)
        if RESTING.get(quota, 0) > time.monotonic():
            raise FairyError(Failure.RATE_LIMIT)
        await self._ready(messages)
        if system is None:
            system = self.persona.instructions()
            if self.desktop_context:
                system += "\n\n" + self.desktop_context
            if self.memory_context:
                system += "\n\n" + self.memory_context
            if self.profile.local:
                messages = self.persona.in_the_chat(messages)
        turns = self._turns(messages)
        payload = {"model": self.profile.model, "stream": True, "messages": turns}
        self.tokens = []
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
        seen: dict[str, int] = {}
        written: list[int] = []
        started = time.monotonic()
        local_code = self.kind == "code" and self.profile.provider is Provider.FAIRY
        evidence = (
            self.kind == "search" and self.profile.provider is Provider.FAIRY
            and isinstance(turns[-1]["content"], str) and "\nEvidence:\n" in turns[-1]["content"]
            and "\nQuestion: " in turns[-1]["content"]
        )
        previous = ""
        continued = False
        if evidence or local_code:
            # Keep enough source material to answer even when extra-high is selected.
            reserve = min(THINKING.get(self.effort, 0), self._running.context // 3)
        if evidence:
            turns = payload["messages"] = _fit_evidence(turns, self._running.context - reserve)
        retried_code = False
        if local_code and self._running.context:
            budget = self._running.context - min(ANSWER_ROOM, self._running.context // 4) - reserve
            while _mixed_tokens(turns) > budget:
                smaller = lighter(turns, "code")
                if smaller is None:
                    break
                turns = payload["messages"] = smaller
        asks = self.ask_usage and not claude and not self.ollama
        if asks:
            payload["stream_options"] = {"include_usage": True}
        if level := self._effort():
            payload["reasoning_effort"] = level
        if self.profile.provider is Provider.FAIRY:
            payload["temperature"], payload["top_p"] = SAMPLING.get(self.kind, CHAT_SAMPLING)
            payload["cache_prompt"] = True  # Keep the persona prompt's cache between turns
            budget = self._thinking(turns)
            if budget:
                payload["chat_template_kwargs"] = {"enable_thinking": True}
                payload["thinking_budget_tokens"] = budget
            elif evidence or self.effort in EFFORTS or self.kind in ("control", "desktop", "code"):
                # Explicit off, insufficient space, and automatic low-latency paths.
                payload["chat_template_kwargs"] = {"enable_thinking": False}
        if self.profile.local and action_json:
            if self.ollama:
                payload.update(format="json", options={"temperature": 0, "num_predict": 256})
            else:
                payload.update(temperature=0, max_tokens=256, response_format={"type": "json_object"})
                if self.profile.provider is Provider.FAIRY:
                    payload.update(logprobs=True, top_logprobs=1)
                    if isinstance(action_json, dict):  # The JSON schema of the answer; other servers may not know it
                        payload["response_format"]["schema"] = action_json
            payload.pop("reasoning_effort", None)
        try:
            with safe_errors():
                async with self.client(120) as client:
                    for _attempt in range(12):
                        async with client.stream("POST", path, json=payload) as response:
                            try:
                                await self._check_length(response)
                            except FairyError:
                                if evidence:
                                    tail = turns[-2:] if previous else []
                                    less = _shorter_evidence(turns[:-2] if previous else turns)
                                    if less:
                                        less += tail
                                else:
                                    less = lighter(turns, self.kind)
                                if less is None:
                                    raise
                                turns = payload["messages"] = less
                                continue
                            if response.status_code in {400, 422}:
                                # A server that does not know an option: ask again without it.
                                if (level := payload.pop("reasoning_effort", None)) == "minimal":
                                    NOT_MINIMAL.add(self.profile.model)
                                    payload["reasoning_effort"] = "low"
                                    continue
                                if level:
                                    self.effort = None
                                    self._effort_unsupported = True
                                    continue
                                if payload.pop("stream_options", None):
                                    self.ask_usage = False
                                    continue
                            if response.status_code == 429:
                                wait = rest_seconds(response.headers.get("retry-after", ""), await response.aread())
                                if wait >= 120:  # Shorter is a limit per minute, which callers may wait out
                                    # Tried again each hour, as the user may have raised the limit
                                    RESTING[quota] = time.monotonic() + min(wait, 3600)
                            response.raise_for_status()
                            events = (
                                self._claude_events(response, seen)
                                if claude
                                else self._events(response, seen)
                            )
                            if local_code:
                                # Buffer one JSON action. A partial tool request must never reach the executor.
                                parts = []
                                size = 0
                                try:
                                    async for content in events:
                                        size += len(content)
                                        if size > 30_000:
                                            raise _CutOff(Failure.INCOMPLETE)
                                        parts.append(content)
                                except _CutOff:
                                    if retried_code or _attempt == 11:
                                        raise
                                    retried_code = True
                                    payload.pop("thinking_budget_tokens", None)
                                    payload["chat_template_kwargs"] = {"enable_thinking": False}
                                    turns = lighter(turns, "code") or list(turns)
                                    turns[0] = {**turns[0], "content": system + (
                                        "\nYour last response was cut off and was not executed. "
                                        "Return one small, complete JSON action. Prefer a short exact edit "
                                        "over rewriting a file. Do not repeat completed actions."
                                    )}
                                    payload["messages"] = turns
                                    seen.clear()
                                    self.tokens.clear()
                                    continue
                                if size:
                                    has_text = True
                                    written.append(size)
                                    yield "".join(parts)
                            elif evidence:
                                parts = []
                                try:
                                    async for content in events:
                                        if content:
                                            parts.append(content)
                                            written.append(len(content))
                                            if not continued:
                                                has_text = True
                                                yield content
                                except _LengthCut:
                                    if continued or _attempt == 11:
                                        raise
                                    self._note(seen, turns, "", sum(written), started)
                                    seen.clear()
                                    written.clear()
                                    started = time.monotonic()
                                    has_text = False
                                    previous = "".join(parts)
                                    turns = _shorter_evidence(turns) or list(turns)
                                    if previous:
                                        turns = _fit_evidence(turns, max(1024, self._running.context - 640))
                                        turns += [
                                            {"role": "assistant", "content": previous[-1200:]},
                                            {"role": "user", "content": (
                                                "Continue exactly from the last character, even mid-word. "
                                                "Finish briefly using the same evidence. Do not repeat any text."
                                            )},
                                        ]
                                    else:
                                        turns = [*turns[:-1], {**turns[-1], "content": turns[-1]["content"] +
                                                 "\nAnswer directly in one short sentence."}]
                                    continued = True
                                    payload.pop("thinking_budget_tokens", None)
                                    payload["chat_template_kwargs"] = {"enable_thinking": False}
                                    payload["messages"] = turns
                                    continue
                                if continued:
                                    rest = "".join(parts)
                                    for n in range(min(len(previous), len(rest)), 3, -1):
                                        if previous.endswith(rest[:n]):
                                            rest = rest[n:]
                                            break
                                    if not rest.strip():
                                        raise FairyError(Failure.INCOMPLETE)
                                    has_text = True
                                    yield rest
                            else:
                                async for content in events:
                                    if content:
                                        has_text = True
                                        written.append(len(content))
                                        yield content
                        break
        finally:
            if has_text or seen:
                self._note(seen, turns, system if claude else "", sum(written), started)
        if not has_text:
            raise FairyError(Failure.EMPTY)

    def _effort(self) -> str:
        """The thinking level to ask for with this request, or "" to send none.

        Code and files use explicit choices. Claude and Ollama use other settings, and Fairy's
        own engine a budget (_thinking). Automatic means no thinking on LM Studio (a thinking model shows nothing for
        many seconds) and the model's own way elsewhere. Routing questions on LM Studio never think: their answer is
        one word.
        """
        provider = self.profile.provider
        explicit_task = self.kind in ("code", "files") and self.effort in EFFORTS
        if self._effort_unsupported or (self.kind not in QUICK_KINDS and not explicit_task):
            return ""
        if provider is Provider.GEMINI and self.kind in ("control", "desktop") and not self.effort:
            model = self.profile.model.casefold().removeprefix("models/")
            if model == "gemini-helium":
                return "minimal"
            if model.startswith(("gemini-3", "gemini-4")):
                return "low"
            return "none"
        if self.effort is None:
            return ""
        if provider in (Provider.CLAUDE, Provider.OLLAMA, Provider.FAIRY):
            return ""
        if provider is Provider.GEMINI and self.effort == "none":
            model = self.profile.model
            if model.casefold().removeprefix("models/").startswith(ALWAYS_THINK):
                return "low" if model in NOT_MINIMAL else "minimal"
        if provider is Provider.LM_STUDIO:
            return "none" if self.kind in ("other", "memory", "control", "desktop") else self.effort or "none"
        return self.effort

    def _thinking(self, turns: list[dict]) -> int:
        """Tokens Fairy's own model may think about these turns: the chosen level, or less in a long chat. 0 is none."""
        wanted = THINKING.get(self.effort)
        if wanted is None or self.kind not in ("chat", "search", "code", "files"):
            return 0
        used = _mixed_tokens(turns) if self.kind in ("search", "code", "files") else estimate_turns(turns)
        budget = min(wanted, self._running.context - used - ANSWER_ROOM)
        return budget if budget >= THINKING["low"] else 0  # Cut any shorter it is only a wait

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
        return self._alternating(turns)

    @staticmethod
    def _alternating(turns: list[dict]) -> list[dict]:
        """Turns that start with the user and alternate, which every chat template accepts.

        Fairy can speak first (companion mode) or twice in a row, so a chat may start with, or hold,
        several assistant messages in a row. Plain-text neighbours of the same role are joined, and a
        chat that starts with Fairy gets a short opening user line.
        """
        merged: list[dict] = []
        for turn in turns:
            last = merged[-1] if merged else None
            if (
                last is not None
                and last["role"] == turn["role"]
                and isinstance(last["content"], str)
                and isinstance(turn["content"], str)
            ):
                last["content"] += "\n\n" + turn["content"]
            else:
                merged.append(dict(turn))
        if merged and merged[0]["role"] == "assistant":
            merged.insert(0, {"role": "user", "content": "(เริ่มบทสนทนา)"})
        return merged

    async def act(
        self, messages: list[Message], *, system: str, schema: dict, description: str
    ) -> tuple[dict | None, str]:
        """Ask for one action through the provider's native tool calling.

        Returns (arguments, text). arguments is None when the model or server does not do
        tool calls, in which case later turns should use plain streamed JSON instead.
        """
        if not self.profile.model:
            raise FairyError(Failure.MODEL)
        await self._ready(messages)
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
            if self.profile.provider is Provider.FAIRY:
                payload["temperature"], payload["top_p"] = SAMPLING.get(self.kind, CHAT_SAMPLING)
                payload["cache_prompt"] = True
                if self.kind in ("control", "desktop"):
                    payload["chat_template_kwargs"] = {"enable_thinking": False}
            if level := self._effort():
                payload["reasoning_effort"] = level
            path = "api/chat" if self.ollama else "chat/completions"
            if self.profile.provider is Provider.GEMINI:
                path = "openai/chat/completions"
        started = time.monotonic()
        with safe_errors():
            async with self.client(120) as client:
                for _attempt in range(3):
                    response = await client.post(path, json=payload)
                    await self._check_length(response)
                    if response.status_code in {400, 422}:
                        if payload.pop("reasoning_effort", None):
                            self.effort = None
                            self._effort_unsupported = True
                            continue
                        if payload.pop("chat_template_kwargs", None):
                            continue
                    break
                if response.status_code in {400, 404, 405, 422, 501}:
                    self.tools_ok = False
                    return None, ""
                response.raise_for_status()
                data = response.json()
        call, text = self._tool_call(data, claude)
        self.tools_ok = call is not None
        seen = {}
        if isinstance(data, dict):
            if self.ollama:
                first, last = reported(
                    {
                        "prompt_tokens": data.get("prompt_eval_count"),
                        "completion_tokens": data.get("eval_count"),
                    }
                )
            else:
                first, last = reported(data.get("usage"))
            if first is not None and last is not None:
                seen = {"in": first, "out": last}
        written = len(text) + (len(json.dumps(call)) if call else 0)
        self._note(seen, turns, system if claude else "", written, started)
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

    def _note(self, seen: dict, turns: list[dict], system: str, written: int, started: float):
        """Remember what a request cost: the model's own counts, else an estimate."""
        guessed = estimate_turns(turns, system)
        spoken = math.ceil(written / 3.0) if written else 0
        tokens_in, tokens_out = seen.get("in"), seen.get("out")
        self.calls.append(
            Call(
                guessed if tokens_in is None else tokens_in,
                spoken if tokens_out is None else tokens_out,
                tokens_in is not None and tokens_out is not None,
                time.monotonic() - started,
                self.kind,
                self.profile.model,
                self.profile.local,
            )
        )

    async def _claude_events(
        self, response: httpx.Response, seen: dict | None = None
    ) -> AsyncIterator[str]:
        seen = {} if seen is None else seen
        stop_reason = None
        async for data in self._sse(response):
            event = json.loads(data)
            kind = event.get("type")
            if kind == "message_start":
                usage = event.get("message", {}).get("usage") or {}
                first, _ = reported(usage)
                extra = sum(
                    value
                    for key in ("cache_creation_input_tokens", "cache_read_input_tokens")
                    if isinstance(value := usage.get(key), int)
                )
                if first is not None:
                    seen["in"] = first + extra
            if kind == "message_delta":
                _, last = reported(event.get("usage"))
                if last is not None:
                    seen["out"] = last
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

    async def _events(
        self, response: httpx.Response, seen: dict | None = None
    ) -> AsyncIterator[str]:
        seen = {} if seen is None else seen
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
                    first, last = reported(
                        {
                            "prompt_tokens": event.get("prompt_eval_count"),
                            "completion_tokens": event.get("eval_count"),
                        }
                    )
                    if first is not None and last is not None:
                        seen.update({"in": first, "out": last})
                    if event.get("done_reason") == "length":
                        raise FairyError(Failure.INCOMPLETE)
                    return
            else:
                first, last = reported(event.get("usage"))
                if first is not None and last is not None:
                    seen.update({"in": first, "out": last})
                if self.profile.provider is Provider.FAIRY:
                    if isinstance(timings := event.get("timings"), dict):
                        self.local_engine.note_timings(timings)
                choices = event.get("choices", [])
                if choices:
                    choice = choices[0]
                    words = (choice.get("logprobs") or {}).get("content") or ()
                    self.tokens += [(word["token"], word["logprob"]) for word in words]
                    yield choice.get("delta", {}).get("content") or ""
                    reason = choice.get("finish_reason")
                    if reason == "length":
                        raise _LengthCut(Failure.INCOMPLETE)
                    if reason == "content_filter":
                        raise FairyError(Failure.INCOMPLETE)
                    finished = finished or reason is not None
        if not finished:
            raise _CutOff(Failure.INCOMPLETE)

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
