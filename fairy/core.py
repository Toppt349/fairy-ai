from dataclasses import dataclass, field
from enum import StrEnum
from urllib.parse import urlsplit, urlunsplit


class Provider(StrEnum):
    LM_STUDIO = "LM Studio"
    OLLAMA = "Ollama"
    OPENAI = "OpenAI"
    NVIDIA = "NVIDIA"
    GEMINI = "Google Gemini"
    CLAUDE = "Anthropic Claude"
    COMPATIBLE = "OpenAI-compatible"


DEFAULT_ENDPOINTS = {
    Provider.LM_STUDIO: "http://127.0.0.1:1234/v1",
    Provider.OLLAMA: "http://127.0.0.1:11434",
    Provider.OPENAI: "https://api.openai.com/v1",
    Provider.NVIDIA: "https://integrate.api.nvidia.com/v1",
    Provider.GEMINI: "https://generativelanguage.googleapis.com/v1beta",
    Provider.CLAUDE: "https://api.anthropic.com/v1",
    Provider.COMPATIBLE: "",
}
LISTEN_WINDOW = 12  # Seconds Fairy waits for a request after hearing its name
CLOUD_PROVIDERS = frozenset({Provider.OPENAI, Provider.NVIDIA, Provider.GEMINI, Provider.CLAUDE})
LOOPBACK = {"127.0.0.1", "::1"}


class Failure(StrEnum):
    ENDPOINT = "endpoint"
    KEY = "key"
    AUTH = "auth"
    UNAVAILABLE = "unavailable"
    TIMEOUT = "timeout"
    RATE_LIMIT = "rate_limit"
    MODEL = "model"
    PROTOCOL = "protocol"
    INCOMPLETE = "incomplete"
    EMPTY = "empty"
    STORAGE = "storage"


class FairyError(Exception):
    def __init__(self, code: Failure) -> None:
        super().__init__(code.value)
        self.code = code


@dataclass(frozen=True)
class Profile:
    provider: Provider
    endpoint: str
    model: str = ""

    @property
    def local(self) -> bool:
        return urlsplit(self.endpoint).hostname in LOOPBACK

    @property
    def api_endpoint(self) -> str:
        # LM Studio accepts the server address in settings. Its compatible
        # routes live under /v1. Keep the saved address for credential lookup.
        if self.provider is Provider.LM_STUDIO and not urlsplit(self.endpoint).path:
            return f"{self.endpoint}/v1"
        return self.endpoint

    @classmethod
    def checked(cls, provider: Provider, endpoint: str, model: str = "") -> "Profile":
        endpoint = endpoint.strip()
        if any(ord(ch) < 33 or ch == "\\" for ch in endpoint):
            raise FairyError(Failure.ENDPOINT)
        try:
            parts = urlsplit(endpoint)
            port = parts.port
        except ValueError:
            raise FairyError(Failure.ENDPOINT) from None
        host = parts.hostname
        if (
            not host
            or parts.scheme not in {"http", "https"}
            or parts.username is not None
            or parts.password is not None
            or "?" in endpoint
            or "#" in endpoint
            or port == 0
        ):
            raise FairyError(Failure.ENDPOINT)
        if host == "localhost":
            host = "127.0.0.1"
        local = host in LOOPBACK
        if (not local and parts.scheme != "https") or (
            provider in {Provider.OLLAMA, Provider.LM_STUDIO} and not local
        ):
            raise FairyError(Failure.ENDPOINT)
        authority = f"[{host}]" if ":" in host else host
        if port is not None:
            authority += f":{port}"
        normalized = urlunsplit((parts.scheme, authority, parts.path.rstrip("/"), "", ""))
        if provider in CLOUD_PROVIDERS and normalized != DEFAULT_ENDPOINTS[provider]:
            raise FairyError(Failure.ENDPOINT)
        return cls(provider, normalized, model.strip())


@dataclass(frozen=True)
class Message:
    role: str
    content: str
    status: str = "complete"
    sources: tuple[tuple[str, str, str, str], ...] = ()
    # JPEG screenshots for vision-capable models; never stored in history.
    images: tuple[bytes, ...] = ()
    # (tokens in, tokens out, seconds, exact) for a reply that was counted; not part of equality.
    usage: tuple = field(default=(), compare=False)


@dataclass(frozen=True)
class Conversation:
    id: int
    title: str


def chat_context(messages: list[Message], prompt: str) -> list[Message]:
    """Bound history without dropping the current question or splitting a prior turn."""
    history: list[Message] = []
    budget = 12_000 - len(prompt)
    turn: list[Message] = []
    for message in reversed(messages[-30:]):
        if message.role == "assistant":
            if message.status == "complete":
                turn = [message]
            continue
        turn.insert(0, message)
        size = sum(len(item.content) for item in turn)
        if size > budget:
            break
        history[0:0] = turn
        budget -= size
        turn = []
    return [*history, Message("user", prompt)]
