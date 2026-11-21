import io
import sys
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from fairy.reply_sound import chime_wave, play_wake_sound, wake_wave


def samples(data):
    with wave.open(io.BytesIO(data)) as wav:
        assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, 24_000)
        return np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(np.float32)


class WakeSoundTests(unittest.TestCase):
    def test_the_blip_is_short_clearly_audible_and_starts_and_ends_without_a_click(self):
        audio = samples(wake_wave())
        self.assertAlmostEqual(len(audio) / 24_000, 0.2, delta=0.01)
        peak = np.abs(audio).max() / 32767
        self.assertTrue(0.45 < peak < 0.55, peak)  # Clearly audible, well below clipping
        self.assertGreater(
            peak, 4 * np.abs(samples(chime_wave())).max() / 32767
        )  # Louder than the chime
        self.assertLess(np.abs(audio[:8]).max(), 600)
        self.assertLess(np.abs(audio[-8:]).max(), 600)

    def test_it_rises_from_g5_to_d6_and_differs_from_the_reply_chime(self):
        audio = samples(wake_wave())
        rate = 24_000

        def pitch(part):
            spectrum = np.abs(np.fft.rfft(part * np.hanning(len(part)), 8192))
            return np.fft.rfftfreq(8192, 1 / rate)[spectrum.argmax()]

        self.assertAlmostEqual(pitch(audio[: int(rate * 0.07)]), 784, delta=40)
        self.assertAlmostEqual(pitch(audio[int(rate * 0.075) : int(rate * 0.13)]), 1175, delta=60)
        self.assertNotEqual(wake_wave(), chime_wave())

    def test_playing_is_asynchronous_from_memory_and_safe_without_audio(self):
        calls = []
        fake = SimpleNamespace(
            SND_MEMORY=4, SND_NODEFAULT=2, SND_NOSTOP=16, PlaySound=lambda *a: calls.append(a)
        )
        with patch.dict(sys.modules, {"winsound": fake}):
            play_wake_sound()
            for thread in __import__("threading").enumerate():
                if thread.name == "Fairy wake blip":
                    thread.join(2)
        self.assertEqual(calls[0][0], wake_wave())
        self.assertEqual(calls[0][1], 4 | 2 | 16)

        def broken(*args):
            raise RuntimeError("no audio device")

        broken_module = SimpleNamespace(
            SND_MEMORY=4, SND_NODEFAULT=2, SND_NOSTOP=16, PlaySound=broken
        )
        with patch.dict(sys.modules, {"winsound": broken_module}):
            play_wake_sound()  # Must not raise


if __name__ == "__main__":
    unittest.main()
