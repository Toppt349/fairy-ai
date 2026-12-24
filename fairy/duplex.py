"""Pure Qt-free Full-Duplex voice helpers: barge-in detection & streaming TTS sentence splitting.

- `BargeInDetector`: detects sustained human speech over Fairy's own TTS playback while rejecting
  startup speaker clicks, brief taps, and room rumble, and preserves the onset PCM so the user's
  first syllable is never clipped.
- `SentenceStream`: incrementally extracts clean speakable Thai/English sentences from streaming
  LLM deltas so TTS can start speaking sentence 1 while the model is still generating.
"""

from __future__ import annotations

import re
from array import array
from collections import deque

from .voice_audio import mostly_rumble

# Strip markdown / internal control markers before speaking a streamed chunk.
_MARKDOWN_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_INLINE_CODE = re.compile(r"`([^`]*)`")
_DECORATION = re.compile(r"[*_~#>]+")
_INTERNAL_MARKER = re.compile(r"\[\[(?:CONTROL|MCP):[^\]]*\]\]", re.I)
_PARTIAL_MARKER = re.compile(r"\[\[(?:CONTROL|MCP):.*$", re.I | re.S)
_SENTENCE_BREAK = re.compile(
    r"(?:(?<=[.!?。！？])\s+|(?<=\n)|(?<=ครับ)\s+|(?<=ค่ะ)\s+|(?<=นะคะ)\s+|(?<=นะ)\s+)"
)


def frame_rms(pcm: bytes) -> float:
    """16-bit mono PCM root-mean-square energy."""
    samples = array("h", pcm)
    if not samples:
        return 0.0
    return (sum(s * s for s in samples) / len(samples)) ** 0.5


def is_low_freq_rumble(pcm: bytes, rate: int = 16000) -> bool:
    """Fast rumble/wind check that works even on short 30 ms frames (low zero-crossing rate < 150 Hz)."""
    samples = array("h", pcm)
    if len(samples) < 64:
        return False
    if len(samples) >= 3200 and mostly_rumble(pcm):
        return True
    crossings = 0
    prev = samples[0]
    for s in samples[1:]:
        if (prev < 0 <= s) or (prev >= 0 > s):
            crossings += 1
        prev = s
    # Each full cycle has 2 zero crossings; < 150 Hz means < 300 crossings/sec
    hz_est = (crossings / 2.0) * (rate / len(samples))
    return hz_est < 150.0


class BargeInDetector:
    """Detect intentional human speech during TTS playback without false-triggering on clicks."""

    GRACE_SECONDS = 0.35
    MIN_CONSECUTIVE = 4  # ~120 ms of sustained speech at 30 ms frames
    MIN_RMS = 1350.0
    AMBIENT_RATIO = 3.0
    MAX_ONSET_BYTES = 16000  # Keep up to 0.5 s of onset PCM

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.streak = 0
        self.triggered = False
        self._onset: deque[bytes] = deque()
        self._onset_bytes = 0

    def _push_onset(self, chunk: bytes) -> None:
        if not chunk:
            return
        self._onset.append(chunk)
        self._onset_bytes += len(chunk)
        while self._onset and self._onset_bytes > self.MAX_ONSET_BYTES:
            removed = self._onset.popleft()
            self._onset_bytes -= len(removed)

    def feed(
        self,
        block: bytes,
        *,
        in_speech: bool,
        elapsed: float,
        ambient: float = 0.0,
    ) -> bool:
        """Feed one raw 16-bit PCM microphone block during TTS playback.

        Returns True on the exact frame where sustained human barge-in is confirmed.
        """
        if self.triggered or elapsed < self.GRACE_SECONDS or not block:
            return False
        threshold = max(self.MIN_RMS, ambient * self.AMBIENT_RATIO)
        rms = frame_rms(block)
        if in_speech and rms >= threshold and not is_low_freq_rumble(block):
            self.streak += 1
            self._push_onset(block)
            if self.streak >= self.MIN_CONSECUTIVE:
                if not mostly_rumble(b"".join(self._onset)):
                    self.triggered = True
                    return True
        else:
            if self.streak > 0:
                self.streak = max(0, self.streak - 1)
            if self.streak == 0:
                self._onset.clear()
                self._onset_bytes = 0
        return False

    def take_onset(self) -> bytes:
        """Return and clear the buffered onset PCM so the user's first syllable is preserved."""
        pcm = b"".join(self._onset)
        self._onset.clear()
        self._onset_bytes = 0
        return pcm


def clean_spoken_chunk(text: str) -> str:
    """Clean markdown and internal markers from a chunk before sending to TTS."""
    out = _INTERNAL_MARKER.sub(" ", text)
    out = _MARKDOWN_LINK.sub(r"\1", out)
    out = _INLINE_CODE.sub(r"\1", out)
    out = _DECORATION.sub(" ", out)
    return " ".join(out.split()).strip()


class SentenceStream:
    """Incrementally split streaming LLM text into speakable Thai/English sentences."""

    MIN_CHARS = 18
    MAX_CHARS = 150

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._buf = ""
        self._in_code = False
        self._in_think = False

    def feed(self, delta: str) -> list[str]:
        """Accept a streaming text delta and return any complete speakable sentences."""
        if not delta:
            return []
        self._buf += delta
        return self._drain(final=False)

    def flush(self) -> list[str]:
        """Flush any remaining buffered text when the reply finishes."""
        return self._drain(final=True)

    def _strip_blocks(self, text: str, final: bool) -> tuple[str, str]:
        """Separate speakable text from open code fences, <think> blocks, or [[CONTROL:/[[MCP: markers."""
        out: list[str] = []
        i = 0
        n = len(text)
        while i < n:
            if self._in_code:
                end = text.find("```", i)
                if end < 0:
                    return "".join(out), ""
                self._in_code = False
                i = end + 3
                continue
            if self._in_think:
                end = text.find("</think>", i)
                if end < 0:
                    end = text.find("</thought>", i)
                    if end < 0:
                        return "".join(out), ""
                    self._in_think = False
                    i = end + len("</thought>")
                else:
                    self._in_think = False
                    i = end + len("</think>")
                continue

            # Check for opening code fence or think tag
            fence = text.find("```", i)
            think = text.find("<think>", i)
            thought = text.find("<thought>", i)
            candidates = [pos for pos in (fence, think, thought) if pos >= 0]
            if not candidates:
                chunk = text[i:]
                if not final:
                    # Hold back incomplete trailing [[CONTROL: / [[MCP: or partial opening tag
                    match = _PARTIAL_MARKER.search(chunk)
                    if match:
                        out.append(chunk[: match.start()])
                        return "".join(out), chunk[match.start() :]
                    for prefix in ("<think", "<thought", "``", "[["):
                        tail = chunk[-len(prefix) :]
                        if any(tail.endswith(prefix[:k]) for k in range(1, len(prefix) + 1)):
                            cut = len(chunk) - len(prefix)
                            if cut > 0:
                                out.append(chunk[:cut])
                                return "".join(out), chunk[cut:]
                out.append(chunk)
                return "".join(out), ""

            nxt = min(candidates)
            out.append(text[i:nxt])
            if nxt == fence:
                self._in_code = True
                i = nxt + 3
            elif nxt == think:
                self._in_think = True
                i = nxt + len("<think>")
            else:
                self._in_think = True
                i = nxt + len("<thought>")
        return "".join(out), ""

    def _drain(self, *, final: bool) -> list[str]:
        speakable, held = self._strip_blocks(self._buf, final)
        if not speakable:
            self._buf = held
            return []

        ready: list[str] = []
        parts = _SENTENCE_BREAK.split(speakable)
        if not final:
            tail = parts.pop() if parts else ""
        else:
            tail = ""

        pending = ""
        for part in parts:
            cleaned = clean_spoken_chunk(part)
            if not cleaned:
                continue
            pending = f"{pending} {cleaned}".strip() if pending else cleaned
            if len(pending) >= self.MIN_CHARS:
                ready.append(pending)
                pending = ""

        # Handle long uninterrupted Thai text without punctuation or spaces
        if pending:
            if final or len(pending) >= self.MIN_CHARS:
                ready.append(pending)
            else:
                tail = f"{pending} {tail}".strip()

        while not final and len(tail) >= self.MAX_CHARS:
            cut = tail.rfind(" ", self.MIN_CHARS, self.MAX_CHARS)
            if cut < self.MIN_CHARS:
                cut = self.MAX_CHARS
            cleaned = clean_spoken_chunk(tail[:cut])
            if cleaned:
                ready.append(cleaned)
            tail = tail[cut:].lstrip()

        if final and tail:
            cleaned = clean_spoken_chunk(tail)
            if cleaned:
                ready.append(cleaned)
            tail = ""

        self._buf = (tail + held) if not final else ""
        return ready
