import unittest

import numpy as np

from fairy import voice_fx


class VoiceStyleTests(unittest.TestCase):
    def test_each_style_changes_the_voice_and_stays_in_range(self):
        rate = 22_050
        voice = (0.9 * np.sin(2 * np.pi * 220 * np.arange(rate) / rate)).astype(np.float32)
        for style in ("pixel", "robot", "tiny", "deep"):
            out = voice_fx.change(style, voice, rate)
            self.assertLessEqual(np.abs(out).max(), 0.951, style)
            wanted = rate / voice_fx.PITCH.get(style, 1)
            self.assertAlmostEqual(len(out), wanted, delta=3, msg=style)
            self.assertEqual(out.dtype, np.float32)
        self.assertIs(voice_fx.change("natural", voice, rate), voice)
        self.assertEqual(len(voice_fx.change("robot", np.zeros(1, np.float32), rate)), 1)

    def test_pace_is_kept_when_the_pitch_moves(self):
        self.assertAlmostEqual(voice_fx.speed("tiny", 1.4), 1.0)
        self.assertEqual(voice_fx.speed("calm", 1.2), 1.2)

    def test_beeps_one_a_letter_and_marks_make_none(self):
        one, _ = voice_fx.blips("ก")
        self.assertEqual(len(voice_fx.blips("กิ่ง")[0]), 2 * len(one))
        self.assertEqual(len(voice_fx.blips("!")[0]), 1)


if __name__ == "__main__":
    unittest.main()
