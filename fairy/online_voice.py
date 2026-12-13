"""The optional online Thai voice (Azure Speech). Only used when the user switched it on and gave a key.

The text to be read leaves this PC, so nothing here runs without that choice.
"""

import io
import re
import wave
from types import SimpleNamespace
from xml.sax.saxutils import escape

from . import thai_speech

VOICE = "th-TH-PremwadeeNeural"
REGION = re.compile(r"[a-z0-9]{2,30}")  # Part of the host name, so nothing else may get in
PIECE = 400  # Characters per request, so speaking starts soon and stopping wastes little
LIMIT = 6000  # Characters of one reply that are sent, so a huge one cannot use up the user's quota


def key_slot(region: str):
    """Where the Credential Manager keeps the key for this region."""
    return SimpleNamespace(provider="azure-speech", endpoint=region)


def pieces(text: str) -> list[str]:
    """The reply without code, links and marks, cut at spaces. Numbers and English are left as written."""
    text = text[:LIMIT]
    for pattern in (thai_speech.CODE_BLOCK, thai_speech.LINK, thai_speech.EMOJI):
        text = pattern.sub(" ", text)
    text = thai_speech.CALLOUT.sub("", text)
    text = thai_speech.TABLE_RULE.sub("", text)
    text = thai_speech.MARKDOWN.sub("", text).replace("|", " ")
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


def audio(text: str, speed: float, region: str, key: str, post=None):
    """(samples, rate) for one piece; raises when the service does not give sound."""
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
