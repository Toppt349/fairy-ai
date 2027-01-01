"""Optional online TTS voices (Azure Speech and ElevenLabs).

Only used when the user explicitly switched online voice on and stored a key in
Windows Credential Manager. Text to be read leaves this PC, so nothing here runs
without that choice.
"""

import atexit
import io
import re
import wave
from collections import deque
from queue import Queue
from threading import Event, Lock, Thread
from types import SimpleNamespace
from xml.sax.saxutils import escape

from . import thai_speech
from .core import FairyError
from .credentials import Credentials

AZURE_PROVIDER = "azure"
VOICE = "th-TH-PremwadeeNeural"
REGION = re.compile(r"[a-z0-9]{2,30}")  # Part of the host name, so nothing else may get in
PIECE = 400  # Characters per request, so speaking starts soon and stopping wastes little
LIMIT = 6000  # Characters of one reply that are sent, so a huge one cannot use up the user's quota

ELEVENLABS_PROVIDER = "elevenlabs"
ELEVENLABS_ENDPOINT = "https://api.elevenlabs.io"
ELEVENLABS_API_BASE = "https://api.elevenlabs.io/v1/text-to-speech"
ELEVENLABS_SAMPLE_RATE = 24000
ELEVENLABS_OUTPUT_FORMAT = "pcm_24000"
ELEVENLABS_DEFAULT_MODEL = "eleven_v3"
ELEVENLABS_SUGGESTED_MODELS = ("eleven_v3", "eleven_flash_v2_5", "eleven_multilingual_v2")
ELEVENLABS_FIRST_PIECE = 220  # Smaller initial chunk so streaming audio begins quickly
ELEVENLABS_SLICE_SAMPLES = ELEVENLABS_SAMPLE_RATE // 20  # 50 ms (1200 samples at 24 kHz)
ELEVENLABS_SLICE_BYTES = ELEVENLABS_SLICE_SAMPLES * 2  # 2400 bytes of 16-bit mono PCM
_THAI_CHAR = re.compile(r"[\u0E00-\u0E7F]")
_HTTP_LOCK = Lock()
_ELEVENLABS_HTTP = None


def _close_elevenlabs_client() -> None:
    global _ELEVENLABS_HTTP
    with _HTTP_LOCK:
        client, _ELEVENLABS_HTTP = _ELEVENLABS_HTTP, None
    if client is not None:
        try:
            client.close()
        except Exception:
            pass


def _elevenlabs_client(timeout: float = 20.0):
    """Persistent keep-alive httpx.Client for low-latency continuous ElevenLabs streaming."""
    global _ELEVENLABS_HTTP
    with _HTTP_LOCK:
        if _ELEVENLABS_HTTP is None or _ELEVENLABS_HTTP.is_closed:
            import httpx

            from . import tls

            _ELEVENLABS_HTTP = httpx.Client(
                trust_env=False,
                verify=tls.trusted(),
                timeout=timeout,
                follow_redirects=False,
            )
            atexit.register(_close_elevenlabs_client)
        return _ELEVENLABS_HTTP
_SENTENCE_BREAK = re.compile(r"(?:[.!?…]+(?=\s|$)|[。\n])")
ELEVENLABS_VOICE_ID = re.compile(r"^[A-Za-z0-9]{10,64}$")
ELEVENLABS_MODEL_ID = re.compile(r"^[A-Za-z0-9._-]{3,64}$")
ELEVENLABS_SPEED_MIN = 0.7
ELEVENLABS_SPEED_MAX = 1.2


def key_slot(region: str):
    """Where the Credential Manager keeps the Azure Speech key for this region."""
    return SimpleNamespace(provider="azure-speech", endpoint=region)


def elevenlabs_key_slot():
    """Where the Credential Manager keeps the ElevenLabs API key."""
    return SimpleNamespace(provider=ELEVENLABS_PROVIDER, endpoint=ELEVENLABS_ENDPOINT)


def save_elevenlabs_key(api_key: str, store=None) -> None:
    """Store the ElevenLabs API key in Windows Credential Manager."""
    cleaned = api_key.strip() if isinstance(api_key, str) else ""
    if not cleaned:
        raise ValueError("ElevenLabs API key is empty")
    (store or Credentials()).write(elevenlabs_key_slot(), cleaned)


def read_elevenlabs_key(store=None) -> str:
    """Read the ElevenLabs API key from Windows Credential Manager (or '' if absent)."""
    return (store or Credentials()).read(elevenlabs_key_slot())


def delete_elevenlabs_key(store=None) -> None:
    """Remove the ElevenLabs API key from Windows Credential Manager."""
    (store or Credentials()).delete(elevenlabs_key_slot())


def has_elevenlabs_key(store=None) -> bool:
    """Return True when an ElevenLabs API key is stored in Windows Credential Manager."""
    try:
        return bool(read_elevenlabs_key(store=store))
    except FairyError:
        return False


def validate_elevenlabs_voice_id(voice_id: str) -> str:
    """Validate and return a strict alphanumeric ElevenLabs voice_id."""
    cleaned = voice_id.strip() if isinstance(voice_id, str) else ""
    if not ELEVENLABS_VOICE_ID.fullmatch(cleaned):
        raise ValueError("Invalid ElevenLabs voice_id")
    return cleaned


def validate_elevenlabs_model_id(model_id: str) -> str:
    """Validate and return a safe ElevenLabs model_id."""
    cleaned = model_id.strip() if isinstance(model_id, str) else ""
    if not ELEVENLABS_MODEL_ID.fullmatch(cleaned):
        raise ValueError("Invalid ElevenLabs model_id")
    return cleaned


def clamp_elevenlabs_speed(speed: float) -> float:
    """Clamp speech speed to the range accepted by ElevenLabs voice_settings.speed."""
    try:
        value = float(speed)
    except (TypeError, ValueError):
        value = 1.0
    return max(ELEVENLABS_SPEED_MIN, min(ELEVENLABS_SPEED_MAX, value))


def _scrub_secret(message: str, secret: str) -> str:
    if secret and secret in message:
        return message.replace(secret, "[redacted]")
    return message


def _clean_text(text: str) -> str:
    text = text[:LIMIT]
    for pattern in (thai_speech.CODE_BLOCK, thai_speech.LINK, thai_speech.EMOJI):
        text = pattern.sub(" ", text)
    text = thai_speech.CALLOUT.sub("", text)
    text = thai_speech.TABLE_RULE.sub("", text)
    return thai_speech.MARKDOWN.sub("", text).replace("|", " ")


def pieces(text: str) -> list[str]:
    """The reply without code, links and marks, cut at spaces. Numbers and English are left as written."""
    text = _clean_text(text)
    out, line = [], ""
    for word in text.split():
        while len(word) > PIECE:  # Thai often has no spaces
            out, line = [*out, *([line] if line else []), word[:PIECE]], ""
            word = word[PIECE:]
        if line and len(line) + 1 + len(word) > PIECE:
            out, line = [*out, line], word
        else:
            line = f"{line} {word}".strip()
    return [*out, line] if line else out


def _elevenlabs_pieces(text: str) -> list[str]:
    """Split text for low-latency ElevenLabs streaming: smaller first chunk, then up to PIECE."""
    cleaned = _clean_text(text).replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r" *\n *", "\n", cleaned).strip()
    if not cleaned:
        return []

    out: list[str] = []
    rest = cleaned
    while rest:
        limit = ELEVENLABS_FIRST_PIECE if not out else PIECE
        if len(rest) <= limit:
            piece = " ".join(rest.split())
            if piece:
                out.append(piece)
            break

        window = rest[: limit + 1]
        cut = 0
        min_sentence = 16 if not out else 80
        for match in _SENTENCE_BREAK.finditer(window):
            end = match.end()
            if min_sentence <= end <= limit:
                cut = end
                if not out:
                    break

        if not cut:
            space_idx = max(window.rfind(" ", 0, limit + 1), window.rfind("\n", 0, limit + 1))
            cut = space_idx if space_idx > 0 else limit

        piece = " ".join(rest[:cut].split())
        if piece:
            out.append(piece)
        rest = rest[cut:].lstrip()
    return out


def _elevenlabs_request(
    text: str,
    valid_voice: str,
    key: str,
    valid_model: str,
    speed: float,
    *,
    stream: bool = False,
):
    path = f"{valid_voice}/stream" if stream else valid_voice
    url = f"{ELEVENLABS_API_BASE}/{path}?output_format={ELEVENLABS_OUTPUT_FORMAT}"
    headers = {
        "xi-api-key": key,
        "Content-Type": "application/json",
        "Accept": "application/octet-stream",
        "User-Agent": "FairyAI",
    }
    payload = {
        "text": text,
        "model_id": valid_model,
        "voice_settings": {"speed": clamp_elevenlabs_speed(speed)},
    }
    if _THAI_CHAR.search(text) and valid_model.lower().startswith(("eleven_v3", "eleven_v4")):
        payload["language_code"] = "th"
    return url, headers, payload


def _iter_elevenlabs_pcm(
    text: str,
    valid_voice: str,
    key: str,
    *,
    valid_model: str,
    speed: float = 1.0,
    stop_event: Event | None = None,
    client=None,
    post=None,
    timeout: float = 20.0,
):
    """Yield raw 16-bit LE 24 kHz PCM byte chunks as they arrive from ElevenLabs."""
    if stop_event is not None and stop_event.is_set():
        return

    use_stream = post is None and client is not None and hasattr(client, "stream")
    url, headers, payload = _elevenlabs_request(
        text,
        valid_voice,
        key,
        valid_model,
        speed,
        stream=use_stream,
    )
    try:
        if post is not None:
            response = post(url, json=payload, headers=headers, timeout=timeout)
            response.raise_for_status()
            if stop_event is not None and stop_event.is_set():
                return
            content = getattr(response, "content", b"")
            if content:
                yield content
            return

        if use_stream:
            with client.stream("POST", url, json=payload, headers=headers) as response:
                response.raise_for_status()
                for raw_chunk in response.iter_bytes(chunk_size=ELEVENLABS_SLICE_BYTES):
                    if stop_event is not None and stop_event.is_set():
                        return
                    if raw_chunk:
                        yield raw_chunk
            return

        response = client.post(url, json=payload, headers=headers, timeout=timeout)
        response.raise_for_status()
        if stop_event is not None and stop_event.is_set():
            return
        content = getattr(response, "content", b"")
        if content:
            yield content
    except Exception as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        if status is not None:
            raise RuntimeError(f"ElevenLabs TTS request failed (HTTP {status})") from None
        raise RuntimeError(
            f"ElevenLabs TTS request failed ({_scrub_secret(type(exc).__name__, key)})"
        ) from None


def audio(text: str, speed: float, region: str, key: str, post=None):
    """(samples, rate) for one piece via Azure Speech; raises when the service does not give sound."""
    import numpy as np

    if not REGION.fullmatch(region) or not key:
        raise ValueError("online voice is not set up")
    if post is None:
        import httpx

        post = httpx.post
    body = (
        f"<speak version='1.0' xml:lang='th-TH'><voice name='{VOICE}'>"
        f"<prosody rate='{round((speed - 1) * 100):+d}%'>{escape(text)}</prosody></voice></speak>"
    )
    response = post(
        f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1",
        content=body.encode(),
        headers={
            "Ocp-Apim-Subscription-Key": key,
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": "riff-24khz-16bit-mono-pcm",
            "User-Agent": "FairyAI",
        },
        timeout=15,
    )
    response.raise_for_status()
    with wave.open(io.BytesIO(response.content), "rb") as wav:
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
        return samples.astype(np.float32) / 32768, wav.getframerate()


def elevenlabs_audio(
    text: str,
    voice_id: str,
    api_key: str,
    *,
    model_id: str = ELEVENLABS_DEFAULT_MODEL,
    speed: float = 1.0,
    stop_event: Event | None = None,
    client=None,
    post=None,
    timeout: float = 20.0,
):
    """Synthesize one text piece via ElevenLabs PCM 24kHz; returns (float32_samples, 24000).

    Checks stop_event before and during streamed download. Never includes api_key in errors.
    """
    import numpy as np

    valid_voice = validate_elevenlabs_voice_id(voice_id)
    valid_model = validate_elevenlabs_model_id(
        ELEVENLABS_DEFAULT_MODEL if model_id is None else model_id
    )
    key = api_key.strip() if isinstance(api_key, str) else ""
    if not key:
        raise ValueError("ElevenLabs API key is not configured")
    if stop_event is not None and stop_event.is_set():
        return np.zeros(0, dtype=np.float32), ELEVENLABS_SAMPLE_RATE

    url, headers, payload = _elevenlabs_request(
        text,
        valid_voice,
        key,
        valid_model,
        speed,
        stream=False,
    )

    raw = bytearray()
    try:
        if post is not None:
            response = post(url, json=payload, headers=headers, timeout=timeout)
            response.raise_for_status()
            if stop_event is not None and stop_event.is_set():
                return np.zeros(0, dtype=np.float32), ELEVENLABS_SAMPLE_RATE
            raw.extend(response.content)
        else:
            owned_client = None
            http = client
            if http is None:
                import httpx

                from . import tls

                owned_client = httpx.Client(
                    trust_env=False,
                    verify=tls.trusted(),
                    timeout=timeout,
                    follow_redirects=False,
                )
                http = owned_client
            try:
                if hasattr(http, "stream"):
                    with http.stream("POST", url, json=payload, headers=headers) as response:
                        response.raise_for_status()
                        for chunk in response.iter_bytes(chunk_size=4800):
                            if stop_event is not None and stop_event.is_set():
                                return np.zeros(0, dtype=np.float32), ELEVENLABS_SAMPLE_RATE
                            if chunk:
                                raw.extend(chunk)
                else:
                    response = http.post(url, json=payload, headers=headers, timeout=timeout)
                    response.raise_for_status()
                    if stop_event is not None and stop_event.is_set():
                        return np.zeros(0, dtype=np.float32), ELEVENLABS_SAMPLE_RATE
                    raw.extend(response.content)
            finally:
                if owned_client is not None:
                    owned_client.close()
    except Exception as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        if status is not None:
            raise RuntimeError(f"ElevenLabs TTS request failed (HTTP {status})") from None
        raise RuntimeError(
            f"ElevenLabs TTS request failed ({_scrub_secret(type(exc).__name__, key)})"
        ) from None

    usable = len(raw) - (len(raw) % 2)
    if not usable:
        return np.zeros(0, dtype=np.float32), ELEVENLABS_SAMPLE_RATE
    samples = np.frombuffer(bytes(raw[:usable]), dtype="<i2").astype(np.float32) / 32768.0
    return samples, ELEVENLABS_SAMPLE_RATE


def speak_elevenlabs(
    text: str,
    stop_event: Event,
    voice_id: str,
    *,
    model_id: str = ELEVENLABS_DEFAULT_MODEL,
    style: str = "natural",
    speed: float = 1.0,
    api_key: str | None = None,
    played=None,
    store=None,
    post=None,
    fallback=None,
    output_stream_factory=None,
    next_text=None,
) -> bool:
    """Synthesize and play text via ElevenLabs PCM 24kHz with immediate stop_event cancellation.

    Uses a persistent keep-alive HTTP client, streams 50 ms PCM slices directly into a single
    continuous OutputStream, prefetches the next chunk in the background while the current
    chunk plays, and drains optional ``next_text()`` queued sentences seamlessly without
    closing/reopening the audio device.
    """
    import numpy as np

    from . import voice_fx

    chunks = deque(_elevenlabs_pieces(text))
    if not chunks or stop_event.is_set():
        return True

    try:
        valid_voice = validate_elevenlabs_voice_id(voice_id)
        valid_model = validate_elevenlabs_model_id(
            ELEVENLABS_DEFAULT_MODEL if model_id is None else model_id
        )
        key = (api_key if api_key is not None else read_elevenlabs_key(store=store)).strip()
        if not key:
            raise ValueError("ElevenLabs API key is not configured")
    except Exception:
        if fallback is not None and not stop_event.is_set():
            fallback(text)
        return False

    try:
        base_speed = max(0.5, min(2.0, float(speed)))
    except (TypeError, ValueError):
        base_speed = 1.0
    pace = voice_fx.speed(style, base_speed)
    apply_fx = style in voice_fx.STYLES

    stream = None
    failed = False
    remaining = ""
    http = _elevenlabs_client(timeout=20.0) if post is None else None

    if output_stream_factory is None:
        import sounddevice as sd

        output_stream_factory = sd.OutputStream

    def pull_more() -> None:
        if next_text is None or stop_event.is_set():
            return
        while True:
            extra = next_text()
            if not extra:
                return
            more = _elevenlabs_pieces(extra)
            if more:
                chunks.extend(more)
                return

    def write_slice(pcm_bytes: bytes) -> bool:
        nonlocal stream
        if stop_event.is_set():
            if stream is not None:
                stream.abort()
            return False
        piece = np.frombuffer(pcm_bytes, dtype="<i2").astype(np.float32) / 32768.0
        if apply_fx:
            piece = voice_fx.change(style, piece, ELEVENLABS_SAMPLE_RATE)
        if not len(piece):
            return True
        if stream is None:
            stream = output_stream_factory(
                samplerate=ELEVENLABS_SAMPLE_RATE, channels=1, dtype="float32"
            )
            stream.start()
        if played:
            played(piece, ELEVENLABS_SAMPLE_RATE)
        stream.write(piece)
        if stop_event.is_set():
            stream.abort()
            return False
        return True

    try:
        while chunks:
            if stop_event.is_set():
                if stream is not None:
                    stream.abort()
                return True
            chunk = chunks.popleft()
            pending = bytearray()
            try:
                for raw_chunk in _iter_elevenlabs_pcm(
                    chunk,
                    valid_voice,
                    key,
                    valid_model=valid_model,
                    speed=pace,
                    stop_event=stop_event,
                    client=http,
                    post=post,
                ):
                    if stop_event.is_set():
                        if stream is not None:
                            stream.abort()
                        return True
                    pending.extend(raw_chunk)
                    while len(pending) >= ELEVENLABS_SLICE_BYTES:
                        slice_bytes = bytes(pending[:ELEVENLABS_SLICE_BYTES])
                        del pending[:ELEVENLABS_SLICE_BYTES]
                        if not write_slice(slice_bytes):
                            return True
            except Exception:
                if stop_event.is_set():
                    if stream is not None:
                        stream.abort()
                    return True
                failed = True
                remaining = " ".join([chunk, *chunks])
                break

            if stop_event.is_set():
                if stream is not None:
                    stream.abort()
                return True
            usable = len(pending) - (len(pending) % 2)
            if usable > 0:
                if not write_slice(bytes(pending[:usable])):
                    return True
            if not chunks:
                pull_more()
    finally:
        if stream is not None:
            stream.close()

    if failed and remaining and fallback is not None and not stop_event.is_set():
        fallback(remaining)
    return not failed
