"""Regression tests for STT speed and accuracy optimizations (local_asr, prepare_speech_pcm)."""

import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from fairy import local_asr, voice_audio
from fairy.tolerant import mend_heard
from fairy.voice_worker import Conversation


class VoiceSpeedAndAccuracyTests(unittest.TestCase):
    def test_asr_threads_scales_within_4_to_8(self):
        with patch("os.cpu_count", return_value=16):
            self.assertEqual(local_asr.asr_threads(), 8)
        with patch("os.cpu_count", return_value=8):
            self.assertEqual(local_asr.asr_threads(), 4)
        with patch("os.cpu_count", return_value=32):
            self.assertEqual(local_asr.asr_threads(), 8)

    def test_vocabulary_contains_core_thai_and_english_fairy_commands(self):
        for word in ("แฟรี่", "Fairy", "หยุด", "ถึงไหนแล้ว", "สรุปวันนี้", "วาดรูป", "YouTube", "MCP"):
            self.assertIn(word, local_asr.VOCABULARY)

    def test_slips_in_spoken_screen_orders_are_put_right(self):
        for heard, meant in (
            ("เปิดเพลนแล้วเลือกดินศอ", "เปิด Paint แล้วเลือกดินสอ"),
            ("ปิดเพ้นท์", "ปิด Paint"),
            ("เลือกหน้าจอลงแล้วกดปุ่มย้อนกลับ", "เลื่อนหน้าจอลงแล้วกดปุ่มย้อนกลับ"),
            ("เลือกขึ้นอีกนิดนึง", "เลื่อนขึ้นอีกนิดนึง"),
            ("เปิดการตั้งค่าแล้วไปที่บรูทูธ", "เปิดการตั้งค่าแล้วไปที่บลูทูธ"),
        ):
            self.assertEqual(mend_heard(heard), meant)
        for right in (
            "เปิดเพลงที่ถูกใจ", "เปิดเพลย์ลิสต์", "เลือกหน้าลงทะเบียน", "เลือกหน้าจอที่สอง", "เลือกดินสอ", "เลือกลงทุนอะไรดี",
            "ดินสองกอง", "เพลนมาก", "เปิดเพนกวินให้ดู", 'พิมพ์ว่า เลือกหน้าจอลง ดินศอ', "ช่วยเขียนว่าเปิดเพลน", " เว้นวรรค ", "",
        ):
            self.assertEqual(mend_heard(right), right)

    def test_the_voice_worker_passes_on_the_mended_words(self):
        job = MagicMock()
        job.result.return_value = (3, "เลือกหน้าจอลง")
        self.assertEqual(Conversation.heard(MagicMock(), job), (3, "เลื่อนหน้าจอลง"))

    def test_more_words_than_the_sound_can_hold_are_nothing_said(self):
        """Half a second of breath once became 394 characters and kept the next sentence waiting for 20 s."""
        asr = local_asr.LocalASR(None, None, None)
        answer = {"choices": [{"finish_reason": "length", "message": {"content": "language Thai<asr_text>แฟรี่ หยุด"}}]}
        asr.client = MagicMock()
        asr.client.post.return_value.json.return_value = answer
        with patch.object(asr, "start"):
            for sound, limit in ((bytes(16000), 44), (bytes(96000), 144)):
                self.assertEqual(asr.transcribe(sound), "")
                self.assertEqual(asr.client.post.call_args.kwargs["json"]["max_tokens"], limit)
            for sound, partial, limit in ((bytes(96000), True, 128), (bytes(640000), False, 384)):
                with self.assertRaises(ValueError):  # Speech that did not fit is no proof of noise
                    asr.transcribe(sound, partial)
                self.assertEqual(asr.client.post.call_args.kwargs["json"]["max_tokens"], limit)

    def test_local_asr_transcribe_enables_cache_prompt(self):
        asr = local_asr.LocalASR(None, None, None)
        fake_resp = MagicMock()
        fake_resp.json.return_value = {
            "choices": [{"finish_reason": "stop", "message": {"content": "language Thai<asr_text>เปิดยูทูป"}}]
        }
        asr.client = MagicMock()
        asr.client.post.return_value = fake_resp
        with patch.object(asr, "start"):
            out = asr.transcribe(b"\x01\x02" * 4000, partial=False)
        self.assertEqual(out, "เปิดยูทูป")
        payload = asr.client.post.call_args.kwargs["json"]
        self.assertTrue(payload["cache_prompt"])

    def test_prepare_speech_pcm_trims_long_silence_and_boosts_quiet_voice(self):
        rate = voice_audio.RATE
        silence = np.zeros(rate, dtype=np.int16)  # 1.0 s silence
        t = np.arange(rate // 2) / rate  # 0.5 s quiet tone (~1500 peak)
        speech = (1500.0 * np.sin(2 * np.pi * 300 * t)).astype(np.int16)
        raw = np.concatenate([silence, speech, silence]).tobytes()  # 2.5 s total

        cleaned = voice_audio.prepare_speech_pcm(raw, ambient=50.0, pad_ms=140)
        # Should be much shorter than 2.5 s (around ~0.8 s with 140 ms padding on both sides)
        self.assertLess(len(cleaned), len(raw) * 0.5)
        self.assertGreaterEqual(len(cleaned), (rate // 2) * 2)
        # Quiet voice (1500 peak) should be gently boosted without clipping
        arr = np.frombuffer(cleaned, dtype="<i2")
        peak = int(np.max(np.abs(arr)))
        self.assertGreater(peak, 3000)
        self.assertLessEqual(peak, 32767)

    def test_prepare_speech_pcm_never_clips_very_short_word(self):
        rate = voice_audio.RATE
        short_clip = (2000 * np.ones(int(rate * 0.3), dtype=np.int16)).tobytes()
        cleaned = voice_audio.prepare_speech_pcm(short_clip, ambient=50.0)
        self.assertEqual(len(cleaned), len(short_clip))

    def test_quiet_room_usb_mic_speech_passes_without_holding_to_mouth(self):
        rate = voice_audio.RATE
        t = np.arange(rate) / rate  # 1.0 s desk-distance speech (~460 peak, ~325 RMS)
        speech = (460.0 * np.sin(2 * np.pi * 300 * t)).astype(np.int16).tobytes()
        # With measured quiet USB mic room floor (ambient=53), normal desk-distance speech must pass
        self.assertTrue(voice_audio.plausible_speech(speech, ambient=53.0))
        # Distant background/room noise (~180 peak, ~127 RMS) must be rejected
        noise = (180.0 * np.sin(2 * np.pi * 120 * t)).astype(np.int16).tobytes()
        self.assertFalse(voice_audio.plausible_speech(noise, ambient=53.0))
        # And prepare_speech_pcm should cleanly boost that quiet speech for ASR
        boosted = np.frombuffer(voice_audio.prepare_speech_pcm(speech, ambient=53.0), dtype="<i2")
        self.assertGreater(int(np.max(np.abs(boosted))), 1800)


if __name__ == "__main__":
    unittest.main()
