"""Synthesizer styles for Fairy's read-aloud voice: the same words, or only game-like beeps."""

import numpy as np

# How far the pitch moves; the voice is asked to speak that much slower so the pace stays the same.
PITCH = {"tiny": 1.4, "deep": 0.76, "pixel": 1.12}
STYLES = ("fairy", "pixel", "robot", "tiny", "deep", "blip")
BLIP_RATE = 22_050


def speed(style: str, value: float) -> float:
    """The pace to ask the voice for, before `change` raises or lowers its pitch."""
    return value / PITCH.get(style, 1.0)


def change(style: str, samples: np.ndarray, rate: int) -> np.ndarray:
    """The voice's samples (-1..1) in a style; any other style name leaves them as they are."""
    if style not in STYLES or not len(samples):
        return samples
    out = samples.astype(np.float32)
    if style == "fairy":
        return shine(out, rate)
    if style in PITCH:
        steps = np.arange(0, len(out) - 1, PITCH[style])
        out = np.interp(steps, np.arange(len(out)), out).astype(np.float32)
    if style == "pixel":  # An old game console: few samples a second and few loudness steps
        hold = max(1, round(rate / 5500))
        out = np.round(np.repeat(out[::hold], hold)[: len(out)] * 14) / 14
    if style == "robot":
        t = np.arange(len(out)) / rate
        out = out * (0.45 + 0.55 * np.sign(np.sin(2 * np.pi * 70 * t)))
        late = round(rate * 0.012)
        if len(out) > late:
            echo = np.zeros_like(out)
            echo[late:] = out[:-late]
            out = out + 0.5 * echo
    return out.clip(-0.95, 0.95).astype(np.float32)


def shine(x: np.ndarray, rate: int) -> np.ndarray:
    """A voice out of a machine that stays easy to follow: two very near copies of it, less boom and more edge."""
    n, near = len(x), round(rate * 0.005)
    t = np.arange(n)
    late = np.interp(t - rate * (0.009 + 0.0012 * np.sin(2 * np.pi * 0.6 * t / rate)), t, x, left=0)
    out = x + 0.35 * late
    out[near:] += 0.2 * x[: max(0, n - near)]
    pitch = np.maximum(np.fft.rfftfreq(n, 1 / rate), 1)
    edge = 1 + 0.6 * np.exp(-((np.log2(pitch / 3500) / 0.8) ** 2))
    out = np.fft.irfft(np.fft.rfft(out) * edge / (1 + (150 / pitch) ** 4), n)
    loud = np.sqrt((x**2).mean() / max((out**2).mean(), 1e-12))  # As loud as it came
    return (out * loud).clip(-0.95, 0.95).astype(np.float32)


def blips(text: str, pace: float = 1.0) -> tuple[np.ndarray, int]:
    """Speech like a game character's: one short beep a letter, the same letter always the same note."""
    notes = 220 * 2 ** (np.array([0, 2, 4, 7, 9, 12, 14, 16]) / 12)
    size = round(BLIP_RATE * 0.062 / pace)
    t = np.arange(size) / BLIP_RATE
    shape = np.minimum(1, np.minimum(t / 0.004, np.maximum(0, (t[-1] - t) / 0.02)))
    parts = []
    for char in text[:2000]:
        # Thai marks above and below sit on the letter before them, so they get no beep of their own
        if char.isspace():
            parts.append(np.zeros(size, np.float32))
        elif char.isalnum():
            phase = 2 * np.pi * notes[ord(char) % len(notes)] * 1.6 * t
            parts.append((0.22 * np.sign(np.sin(phase)) * shape).astype(np.float32))
    return (np.concatenate(parts) if parts else np.zeros(1, np.float32)), BLIP_RATE
