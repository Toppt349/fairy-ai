"""Regression tests for local audio file decoding, chunked transcription, and easy-to-understand summaries."""

import math
import tempfile
import unittest
import wave
from array import array
from pathlib import Path
from unittest.mock import patch

from fairy import attachments, audio_summary, documents, drop_magic


def write_test_wav(path: Path, duration_s: float = 2.0, freq_hz: float = 440.0) -> None:
    rate = 16000
    n = int(rate * duration_s)
    samples = array("h", (int(3000 * math.sin(2 * math.pi * freq_hz * i / rate)) for i in range(n)))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(samples.tobytes())


class AudioSummaryTests(unittest.TestCase):
    def test_decode_wav_fast_path_and_format_timestamp(self):
        self.assertEqual(audio_summary.format_timestamp(0), "00:00")
        self.assertEqual(audio_summary.format_timestamp(125), "02:05")
        self.assertEqual(audio_summary.format_timestamp(3665), "01:01:05")

        with tempfile.TemporaryDirectory() as td:
            wav_path = Path(td) / "sample.wav"
            write_test_wav(wav_path, duration_s=1.5)
            pcm, dur = audio_summary.decode_audio_to_pcm16k(wav_path)
            self.assertAlmostEqual(dur, 1.5, places=1)
            self.assertEqual(len(pcm), int(1.5 * 16000) * 2)

    def test_split_pcm_chunks_prefers_quiet_valley_without_dropping_bytes(self):
        rate = 16000
        loud = array("h", [3000] * (rate * 26)).tobytes()
        quiet = array("h", [0] * (rate * 2)).tobytes()  # Quiet valley at 26..28s
        loud2 = array("h", [3000] * (rate * 20)).tobytes()
        full = loud + quiet + loud2
        chunks = audio_summary.split_pcm_chunks(full, target_s=28.0, search_window_s=4.0)
        self.assertEqual(len(chunks), 2)
        self.assertEqual(sum(len(c[2]) for c in chunks), len(full))
        # Cut should land inside the quiet valley (26.0 .. 28.0s)
        self.assertGreaterEqual(chunks[0][1], 25.9)
        self.assertLessEqual(chunks[0][1], 28.1)

    def test_transcribe_and_format_document_includes_timestamps_and_simple_guide(self):
        with tempfile.TemporaryDirectory() as td:
            wav_path = Path(td) / "meeting.wav"
            write_test_wav(wav_path, duration_s=2.0)
            text, count = audio_summary.read_audio_for_document(
                wav_path,
                "meeting.wav",
                transcriber=lambda _pcm: "วันนี้เราจะเปิดตัวฟีเจอร์ใหม่วันศุกร์นี้ครับ",
            )
            self.assertEqual(count, 1)
            self.assertIn("meeting.wav", text)
            self.assertIn("[00:00–00:02]", text)
            self.assertIn("เปิดตัวฟีเจอร์ใหม่", text)
            self.assertIn("สรุปใจความสั้น ๆ", text)

    def test_attachments_documents_and_drop_magic_support_audio_files(self):
        self.assertEqual(drop_magic.classify_files(["lecture.mp3"]), "audio")
        self.assertEqual(drop_magic.classify_files(["note.m4a", "clip.wav"]), "audio")
        chips_th = drop_magic.suggest_actions(["meeting.mp3"], "th")
        self.assertEqual(len(chips_th), 3)
        self.assertIn("สรุปให้เข้าใจง่าย", chips_th[0].label)

        with tempfile.TemporaryDirectory() as td:
            wav_path = Path(td) / "voice_note.wav"
            write_test_wav(wav_path, duration_s=1.0)
            att = attachments.load(wav_path)
            self.assertEqual(att.kind, "audio")
            self.assertTrue(att.deferred)

            with patch.object(
                audio_summary,
                "read_audio_for_document",
                return_value=("[ไฟล์เสียง: voice_note.wav]\n[00:00–00:01] ทดสอบระบบสรุปเสียง", 1),
            ):
                reading = documents.read_pieces(att, local_model=True)
                self.assertEqual(reading.covered, 1.0)
                self.assertTrue(any("ทดสอบระบบสรุปเสียง" in p for p in reading.chunks))


if __name__ == "__main__":
    unittest.main()
