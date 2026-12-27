"""Pure Qt-free Full-Duplex voice helpers: barge-in detection & streaming TTS sentence splitting.

- `BargeInDetector`: detects sustained human speech over Fairy's own TTS playback while rejecting
  startup speaker clicks, brief taps, and room rumble, and preserves the onset PCM so the user's
  first syllable is never clipped.
- `OwnVoice`: what Fairy is playing, to tell her own voice in the microphone from a person's.
- `SentenceStream`: incrementally extracts clean speakable Thai/English sentences from streaming
  LLM deltas so TTS can start speaking sentence 1 while the model is still generating.
"""

from __future__ import annotations

import math
import re
from array import array
from collections import deque
from difflib import SequenceMatcher
from threading import Lock
from time import monotonic

import numpy as np

from .voice_audio import mostly_rumble, plain_text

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
        loud: float | None = None,
    ) -> bool:
        """Feed one raw 16-bit PCM microphone block during TTS playback.

        `loud`: how loud the part is that Fairy's own voice does not explain; without it the whole block counts.
        Returns True on the exact frame where sustained human barge-in is confirmed.
        """
        if self.triggered or elapsed < self.GRACE_SECONDS or not block:
            return False
        threshold = max(self.MIN_RMS, ambient * self.AMBIENT_RATIO)
        rms = frame_rms(block) if loud is None else loud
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


class OwnVoice:
    """What Fairy is playing, to tell her own voice in the microphone from a person's.

    The sound card, the loudspeaker and the room change when her voice arrives and how loud each pitch band is. Both
    are learned while she speaks: the delay at which the two sounds rise and fall together, then the loudness."""

    LOOK = 0.01  # Seconds from one look at the played sound to the next; each covers the last 30 ms
    KEEP = 512  # Looks kept: 5 s
    DELAYS = np.arange(80)  # Tried, in looks: a Bluetooth loudspeaker is about half a second late
    BANDS = np.unique(np.geomspace(6, 200, 19).round().astype(int))  # Borders in steps of 33 Hz: 200 to 6700 Hz
    NEAR = np.arange(-2, 20)  # Looks around the delay: clocks are not exact, and a room rings on
    RINGS = 0.8 ** np.maximum(0, NEAR)[:, None]
    MARGIN = 4.0  # A person is at least 6 dB above what is expected of her in a band
    HIDDEN = 1.35  # What is taken away with her voice was partly the person's

    def __init__(self) -> None:
        self.guard = Lock()  # The sound is played in a thread of its own
        self.power = np.zeros((self.KEEP, len(self.BANDS) - 1))
        self.heard: deque[tuple[int, np.ndarray]] = deque(maxlen=100)  # 3 s of the microphone
        self.forget()

    def forget(self) -> None:
        """Begin anew: she was interrupted, and if that was a mistake the same must not happen next time."""
        with self.guard:
            self.last = -self.KEEP  # The newest look
            self.end = 0.0  # When all that was played so far is over
            self.rest = np.zeros(0)
            self.blocks = 0
            self.heard.clear()
            self.delay = self.gain = None
            self.unheard = False  # She plays, and the microphone does not hear her: headphones

    def bands(self, sound: np.ndarray) -> np.ndarray:
        """The power in each band of pieces of 30 ms, at any sample rate."""
        size = sound.shape[-1]
        window = np.hanning(size)
        power = np.abs(np.fft.rfft(sound * window)) ** 2 * 2 / (size * (window**2).sum())
        return np.add.reduceat(power[..., : self.BANDS[-1]], self.BANDS[:-1], axis=-1)

    def played(self, samples: np.ndarray, rate: int) -> None:
        """The next samples (-1..1), told just before the sound card gets them."""
        size, now = round(rate * 0.03), monotonic()
        with self.guard:
            begin = max(self.end, now)
            before = self.rest if begin == self.end and len(self.rest) == size else np.zeros(size)
            sound = np.concatenate([before, samples * 32768.0])
            self.end, self.rest = begin + len(samples) / rate, sound[-size:]
            looks = np.arange(math.ceil(begin / self.LOOK), math.ceil(self.end / self.LOOK))
            if len(looks):
                starts = ((looks * self.LOOK - begin) * rate).round().astype(int)
                self.power[np.arange(max(self.last + 1, looks[0] - self.KEEP), looks[0]) % self.KEEP] = 0
                self.power[looks % self.KEEP] = self.bands(sound[starts[:, None] + np.arange(size)])
                self.last = looks[-1]

    def sound(self, looks: np.ndarray) -> np.ndarray:
        kept = (looks <= self.last) & (looks > self.last - self.KEEP)
        return np.where(kept[..., None], self.power[looks % self.KEEP], 0.0)

    def learn(self) -> None:
        looks = np.array([look for look, _ in self.heard])[:, None]
        mic = np.array([power for _, power in self.heard])
        a, b = np.log(mic + 1e3), np.log(self.sound(looks - self.DELAYS) + 1e5)
        a, b = a - a.mean(0), b - b.mean(0)
        alike = (a[:, None] * b).sum((0, 2)) / np.sqrt((a * a).sum() * (b * b).sum((0, 2)) + 1e-9)
        best, long = alike.max(), len(mic) >= 40
        # Measured: her echo 0.66 and more, with a person over it 0.30 to 0.55; a person alone below 0.27 after 1.2 s
        if best >= (0.3 if long and self.gain is None else 0.55):
            self.delay = int(alike.argmax())
        elif long and best < 0.3:
            self.delay = self.gain = None
            self.unheard = True
        if self.delay is not None:
            sound = (self.sound(looks - self.delay - self.NEAR) * self.RINGS).max(1)
            ratio = np.where(sound >= sound.max(0) / 300, mic / (sound + 1e-9), np.nan)
            self.gain = np.nanpercentile(ratio, 80, axis=0)

    def over(self, block: bytes, at: float) -> float | None:
        """How loud the part of a 30 ms microphone block is that her own voice does not explain (16-bit RMS).

        None while she speaks and it is not known yet how her voice arrives. `at`: when the block ended."""
        look = round(at / self.LOOK)
        with self.guard:
            if look - self.last > len(self.DELAYS) + len(self.NEAR):  # Nothing of hers is in the air
                self.heard.clear()
                return frame_rms(block)
            power, rms = self.bands(np.frombuffer(block, dtype="<i2").astype(float)), frame_rms(block)
            self.heard.append((look, power))
            self.blocks += 1
            # The first loud sound after a time without any echo: a person, or the headphones were taken off
            sudden = self.unheard and self.gain is None and rms >= BargeInDetector.MIN_RMS
            if len(self.heard) >= (12 if sudden else 30) and (sudden or self.blocks % 5 == 0):
                self.learn()
            if self.gain is None:
                return rms if self.unheard else None
            looks = np.array([look for look, _ in list(self.heard)[-4:]])[:, None]
            own = self.gain * (self.sound(looks - self.delay - self.NEAR) * self.RINGS).max(1)
            over = float(np.maximum(0, power - self.MARGIN * own[-1]).sum() ** 0.5) * self.HIDDEN
            if over:  # Louder than expected, but with the very rise and fall of her voice: the volume was turned up
                a, b = np.log([power + 1e3 for _, power in list(self.heard)[-4:]]), np.log(own + 1e3)
                a, b = a - a.mean(), b - b.mean()
                if (a * b).sum() >= 0.8 * ((a * a).sum() * (b * b).sum()) ** 0.5:
                    return 0.0
        return over


def repeats(heard: str, said: str) -> bool:
    """Whether what was heard is a piece of what was said, give or take a letter the speech model got wrong."""
    heard, said = ("".join(plain_text(text).split()) for text in (heard, said))
    same = SequenceMatcher(None, said, heard, autojunk=False).find_longest_match()
    start = max(0, same.a - same.b)
    piece = said[start : start + len(heard)]
    return bool(heard) and SequenceMatcher(None, piece, heard, autojunk=False).ratio() >= 0.75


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
