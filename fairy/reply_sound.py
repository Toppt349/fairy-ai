"""Short, original pixel sounds: a chime for finished replies and a blip when Fairy wakes."""

import io
import struct
import wave
from functools import lru_cache
from math import exp, sin, tau
from threading import Thread


@lru_cache(maxsize=1)
def chime_wave() -> bytes:
    rate = 24_000
    samples = []
    for n in range(round(rate * 0.235)):
        time = n / rate
        signal = 0.0
        for start, pitch, level in ((0.0, 659.25, 0.125), (0.068, 987.77, 0.145)):
            age = time - start
            if age < 0:
                continue
            contour = min(1.0, age / 0.008, (0.235 - time) / 0.022)
            phase = tau * pitch * age
            # A soft odd harmonic gives the notes their pixel character.
            tone = 0.83 * sin(phase) + 0.14 * sin(3 * phase) + 0.03 * sin(5 * phase)
            signal += level * exp(-22 * age) * contour * tone
        samples.append(round(32767 * signal))
    data = io.BytesIO()
    with wave.open(data, "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        wav.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return data.getvalue()


def play_reply_sound():
    from . import effects

    if effects.play("reply"):  # The app's own player follows the volume and the sound switch
        return

    def play():
        try:
            import winsound

            winsound.PlaySound(
                chime_wave(), winsound.SND_MEMORY | winsound.SND_NODEFAULT | winsound.SND_NOSTOP
            )
        except (ImportError, RuntimeError, OSError):
            # Audio may be unavailable on a muted or remote desktop session.
            pass

    Thread(target=play, name="Fairy reply chime", daemon=True).start()


WAKE_PEAK = 0.5  # Fraction of full scale; the reply chime peaks near 0.1


@lru_cache(maxsize=1)
def wake_wave() -> bytes:
    """A soft two-note pixel blip, lower and rounder than the reply chime, so it is easy on the ears."""
    rate = 24_000
    length = 0.2
    samples = []
    # (start, pitch in Hz, level): G5 then D6, with a quiet high sparkle that fades at the end.
    notes = ((0.0, 783.99, 0.10), (0.072, 1174.66, 0.115), (0.135, 1567.98, 0.04))
    for n in range(round(rate * length)):
        time = n / rate
        signal = 0.0
        for start, pitch, level in notes:
            age = time - start
            if age < 0:
                continue
            contour = min(1.0, age / 0.007, (length - time) / 0.03)
            phase = tau * pitch * age
            # Almost a sine with a hint of the third harmonic: pixel character without the buzz.
            tone = 0.9 * sin(phase) + 0.09 * sin(3 * phase) + 0.01 * sin(5 * phase)
            signal += level * exp(-17 * age) * contour * tone
        samples.append(signal)
    # Scaled so the loudest point sits at a fixed, clearly audible level (about -6 dBFS).
    scale = WAKE_PEAK * 32767 / max(abs(value) for value in samples)
    samples = [round(value * scale) for value in samples]
    data = io.BytesIO()
    with wave.open(data, "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        wav.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return data.getvalue()


def play_wake_sound():
    from . import effects

    if effects.play("wake"):  # The app's own player follows the volume and the sound switch
        return

    def play():
        try:
            import winsound

            winsound.PlaySound(
                wake_wave(), winsound.SND_MEMORY | winsound.SND_NODEFAULT | winsound.SND_NOSTOP
            )
        except (ImportError, RuntimeError, OSError):
            pass

    Thread(target=play, name="Fairy wake blip", daemon=True).start()
