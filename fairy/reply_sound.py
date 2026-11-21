"""A short, original pixel chime for completed chat replies."""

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
