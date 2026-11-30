"""A wake word learned from the user's own voice: short MFCC templates compared with DTW.

The built-in keyword spotter knows an English pronunciation of "Fairy". A person's own way of
saying "แฟรี่" can differ with accent, microphone and room, so Fairy can also learn it from a few
spoken samples. Only small feature templates are stored, never audio.
"""

import os
from pathlib import Path

import numpy as np

RATE = 16000
FRAME, HOP, FFT = 400, 160, 512
MELS, COEFFS = 26, 12
MIN_SECONDS, MAX_SECONDS = 0.2, 2.0
SAMPLES_NEEDED = 4
MARGIN = 1.3  # How far past the user's own spread a new utterance may be and still count
MIN_THRESHOLD = 0.25  # Even very steady takes must leave room for tomorrow's slightly different one
MAX_THRESHOLD = 0.7  # Other speech sits near 0.65 to 1.0, so looser samples cannot be trusted
CLOSE_FACTOR = 1.25  # A take up to this many times the threshold away is a close call, not a wake
CLOSE_LIMIT = 0.6  # ...but never as far as ordinary speech (it starts near 0.63)
MAX_TEMPLATES = 12
PITCHES = (1.25, 1.45)  # Higher voices were the ones missed; copies of the taught takes cover them


def storage_path():
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "Fairy AI" / "wake-voice.npz"


def mel_filters():
    def mel(hz):
        return 2595 * np.log10(1 + hz / 700)

    def hz(m):
        return 700 * (10 ** (m / 2595) - 1)

    points = hz(np.linspace(mel(80), mel(RATE / 2 - 200), MELS + 2))
    bins = np.floor((FFT + 1) * points / RATE).astype(int)
    bank = np.zeros((MELS, FFT // 2 + 1))
    for i in range(MELS):
        left, centre, right = bins[i], bins[i + 1], bins[i + 2]
        for k in range(left, centre):
            bank[i, k] = (k - left) / max(1, centre - left)
        for k in range(centre, right):
            bank[i, k] = (right - k) / max(1, right - centre)
    return bank


def dct_matrix():
    n = np.arange(MELS)
    return np.cos(np.pi / MELS * (n + 0.5)[None, :] * np.arange(1, COEFFS + 1)[:, None])


FILTERS, DCT = mel_filters(), dct_matrix()
WINDOW = np.hamming(FRAME)


def features(pcm):
    """Per-utterance normalised MFCCs of the voiced part, or None when there is too little speech."""
    samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32)
    if len(samples) < RATE * 0.15:
        return None
    peak = np.abs(samples).max()
    if peak < 60:
        return None
    samples = np.append(samples[0], samples[1:] - 0.97 * samples[:-1]) / peak
    count = 1 + (len(samples) - FRAME) // HOP
    if count < 15:
        return None
    index = np.arange(FRAME)[None, :] + HOP * np.arange(count)[:, None]
    frames = samples[index] * WINDOW
    level = np.sqrt(np.mean(frames**2, axis=1))
    voiced = np.flatnonzero(level > max(0.02, level.max() * 0.12))
    if len(voiced) < 12:
        return None
    first, last = max(0, voiced[0] - 2), min(count, voiced[-1] + 3)
    power = np.abs(np.fft.rfft(frames[first:last], FFT)) ** 2
    coefficients = np.log(power @ FILTERS.T + 1e-8) @ DCT.T
    coefficients -= coefficients.mean(axis=0)
    coefficients /= coefficients.std(axis=0) + 1e-3
    return coefficients.astype(np.float32)


def raised(pcm, factor):
    """The same take said higher (and quicker): the samples played back faster."""
    samples = np.frombuffer(pcm, dtype="<i2")
    positions = np.arange(int(len(samples) / factor)) * factor
    return np.interp(positions, np.arange(len(samples)), samples).astype("<i2").tobytes()


def distance(a, b):
    """Length-normalised dynamic time warping distance between two feature sequences."""
    cost = np.sqrt(((a[:, None, :] - b[None, :, :]) ** 2).sum(axis=2)) / np.sqrt(a.shape[1])
    rows, columns = cost.shape
    best = np.full((rows + 1, columns + 1), np.inf)
    best[0, 0] = 0.0
    for i in range(1, rows + 1):
        previous, row = best[i - 1], best[i]
        for j in range(1, columns + 1):
            row[j] = cost[i - 1, j - 1] + min(previous[j], row[j - 1], previous[j - 1])
    return float(best[rows, columns] / (rows + columns))


def spread(templates):
    """The user's own variation: the largest average distance from one take to the others."""
    return max(
        sum(distance(a, b) for j, b in enumerate(templates) if j != i) / (len(templates) - 1)
        for i, a in enumerate(templates)
    )


class PersonalWake:
    def __init__(self, templates, threshold, pitched=()):
        self.templates = templates
        # Only for matching: left out of the spread, so they never loosen the limit.
        self.pitched = list(pitched)
        self.threshold = threshold

    @classmethod
    def learn(cls, utterances):
        """Templates from the recorded samples, or None if there are too few or they disagree."""
        templates = [f for f in (features(u) for u in utterances) if f is not None]
        if len(templates) < 3:
            return None
        threshold = max(MIN_THRESHOLD, spread(templates) * MARGIN)
        if threshold > MAX_THRESHOLD:
            return None
        pitched = [features(raised(u, f)) for u in utterances for f in PITCHES]
        return cls(templates, threshold, [p for p in pitched if p is not None])

    @classmethod
    def load(cls, path=None):
        try:
            with np.load(path or storage_path()) as data:
                templates = [data[name] for name in sorted(data.files) if name.startswith("take")]
                pitched = [data[name] for name in sorted(data.files) if name.startswith("pitch")]
                return cls(templates, float(data["threshold"]), pitched) if templates else None
        except (OSError, ValueError, KeyError):
            return None

    def save(self, path=None):
        path = Path(path or storage_path())
        path.parent.mkdir(parents=True, exist_ok=True)
        arrays = {f"take{i}": template for i, template in enumerate(self.templates)}
        arrays |= {f"pitch{i}": template for i, template in enumerate(self.pitched)}
        np.savez(path, threshold=np.float64(self.threshold), **arrays)

    @staticmethod
    def forget(path=None):
        try:
            Path(path or storage_path()).unlink()
        except OSError:
            pass

    def score(self, pcm):
        found = features(pcm)
        if found is None:
            return None
        return min(distance(found, template) for template in self.templates + self.pitched)

    def matches(self, pcm):
        """True for a short, isolated utterance that sounds like the learned name."""
        return self.verdict(pcm) == "yes"

    def verdict(self, pcm):
        """ "yes" for a close match, "maybe" for a take that is only a little too far (said casually, or a
        quieter room cut a syllable), "no" for anything else.

        Searching for the name inside a longer sentence was tried and left out: with real speech it could not tell
        the name from other words (the same distances for both), so it would only have added false wake-ups."""
        if not MIN_SECONDS * RATE * 2 <= len(pcm) <= (MAX_SECONDS + 0.6) * RATE * 2:
            return "no"
        score = self.score(pcm)
        if score is None:
            return "no"
        if score <= self.threshold and len(pcm) <= MAX_SECONDS * RATE * 2:
            return "yes"
        return "maybe" if score <= min(CLOSE_LIMIT, self.threshold * CLOSE_FACTOR) else "no"

    def add(self, found, path=None) -> bool:
        """Remember one more way the user says the name (from a call they repeated).

        False when it is full, or when the sound is too unlike the name already taught: a repeat alone does
        not prove it was the name, and learning it would let ordinary speech wake Fairy.
        """
        limit = min(CLOSE_LIMIT, self.threshold * CLOSE_FACTOR)
        if (
            len(self.templates) >= MAX_TEMPLATES
            or min(distance(found, template) for template in self.templates) > limit
        ):
            return False
        self.templates.append(found)
        # More takes show more of the user's own variation, so the limit may widen a little but never narrows.
        self.threshold = max(self.threshold, min(CLOSE_LIMIT, spread(self.templates) * MARGIN))
        try:
            self.save(path)
        except OSError:
            pass  # Not being able to save only means it is forgotten at the next start
        return True
