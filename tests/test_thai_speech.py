import sys
import threading
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from fairy import thai_speech, voice_audio


class ReadingTests(unittest.TestCase):
    def test_names(self):
        self.assertEqual(thai_speech.prepare("Roblox ChatGPT Gemini Freefall"),
                         "โรบล็อกซ์ แชตจีพีที เจมิไน ฟรีฟอล")

    def test_long_text(self):
        first = "วันนี้" * 10 + "ค่ะ"
        self.assertEqual(thai_speech.cut(first + "อีกนิด" * 8)[0], first)
        self.assertEqual(thai_speech.cut("ก" * 89 + "เก่ง")[1], "เก่ง")


class NumberTests(unittest.TestCase):
    def test_whole_numbers_are_read_as_thai_words(self):
        cases = {
            "0": "ศูนย์",
            "7": "เจ็ด",
            "10": "สิบ",
            "11": "สิบเอ็ด",
            "20": "ยี่สิบ",
            "21": "ยี่สิบเอ็ด",
            "101": "หนึ่งร้อยเอ็ด",
            "110": "หนึ่งร้อยสิบ",
            "1000": "หนึ่งพัน",
            "2026": "สองพันยี่สิบหก",
            "35500": "สามหมื่นห้าพันห้าร้อย",
            "100000": "หนึ่งแสน",
            "1000001": "หนึ่งล้านเอ็ด",
            "2500000": "สองล้านห้าแสน",
        }
        for digits, words in cases.items():
            with self.subTest(digits):
                self.assertEqual(thai_speech.read_integer(digits), words)

    def test_numbers_in_text_decimals_clock_and_phone_numbers(self):
        said = thai_speech.prepare(
            "ปี 2026 ราคา 35,500 บาท Python 3.12 เวลา 10:30 โทร 0812345678 ลด 50%"
        )
        self.assertIn("สองพันยี่สิบหก", said)
        self.assertIn("สามหมื่นห้าพันห้าร้อย", said)
        self.assertIn("สาม จุด หนึ่ง สอง", said)  # A version number is not a time
        self.assertIn("สิบนาฬิกา สามสิบนาที", said)
        self.assertIn("ศูนย์ แปด หนึ่ง สอง สาม สี่ ห้า หก เจ็ด แปด", said)  # Digit by digit
        self.assertIn("ห้าสิบ เปอร์เซ็นต์", said)
        self.assertEqual(thai_speech.prepare("เวลา 10:30 นาฬิกา"), "เวลา สิบนาฬิกา สามสิบนาที")
        self.assertEqual(thai_speech.prepare("๑๒"), "สิบสอง")  # Thai digits are numbers too
        self.assertFalse(any(ch.isdigit() for ch in said))

    def test_english_known_words_and_acronyms_become_thai_and_others_are_kept(self):
        said = thai_speech.prepare("ใช้ GPU กับ Chrome และ API ของ Fairy ใน RTX กับ hello")
        for thai in ("จีพียู", "โครม", "เอพีไอ", "แฟรี่"):
            self.assertIn(thai, said)
        self.assertIn("อาร์ ที เอ็กซ์", said)  # An unknown acronym is spelled
        self.assertIn("hello", said)  # An ordinary English word is left for an English voice

    def test_markdown_links_code_emoji_and_symbols_are_cleaned(self):
        said = thai_speech.prepare(
            "## หัวข้อ\n- **ตัวหนา** ดูที่ https://example.com ✅\n```python\nprint(1)\n```\nสวัสดี & ลาก่อน"
        )
        self.assertNotIn("http", said)
        self.assertNotIn("print", said)
        self.assertNotIn("*", said)
        self.assertNotIn("#", said)
        self.assertNotIn("✅", said)
        self.assertIn("และ", said)
        self.assertIn("ตัวหนา", said)


class PieceTests(unittest.TestCase):
    def test_pieces_follow_sentences_with_pauses_and_script(self):
        out = thai_speech.pieces(thai_speech.prepare("สวัสดีค่ะ. วันนี้เป็นยังไงบ้าง? Hello world!\nจบแล้ว"))
        self.assertEqual([language for _, _, language in out], ["th", "th", "en", "th"])
        pauses = [pause for _, pause, _ in out]
        self.assertGreater(
            pauses[1], pauses[0] - 0.01
        )  # A question pauses at least as long as a full stop
        self.assertGreaterEqual(pauses[2], 0.28)
        self.assertEqual(out[2][0], "Hello world")

    def test_long_text_is_cut_short_and_never_in_front_of_a_tone_mark(self):
        text = "ก" * 40 + " " + "ข้อ" * 60  # No sentence marks, a long run
        for chunk, _, _ in thai_speech.pieces(text):
            self.assertLessEqual(len(chunk), thai_speech.MAX_PIECE)
            self.assertFalse("ั" <= chunk[0] <= "๎" and chunk[0] not in "าำ")
        self.assertEqual(
            "".join(c for c, _, _ in thai_speech.pieces(text)).replace(" ", ""),
            text.replace(" ", ""),
        )

    def test_commas_pause_less_than_full_stops_and_the_calm_style_stretches_pauses(self):
        self.assertLess(thai_speech.PAUSES[","], thai_speech.PAUSES["."])
        self.assertGreater(thai_speech.timing("calm"), thai_speech.timing("natural"))
        self.assertLess(thai_speech.timing("bright"), thai_speech.timing("natural"))
        self.assertEqual(thai_speech.pieces(""), [])


class VoiceEngineTests(unittest.TestCase):
    def test_the_older_projects_voice_is_used_when_the_download_cache_has_none(self):
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "model.onnx").write_bytes(b"x")
            (Path(folder) / "model.onnx.json").write_text("{}")
            fake = types.SimpleNamespace(
                hf_hub_download=lambda *a, **k: (_ for _ in ()).throw(OSError("no cache"))
            )
            with (
                patch.dict(sys.modules, {"huggingface_hub": fake}),
                patch.object(voice_audio, "OLD_PROJECT_VOICE", Path(folder)),
            ):
                found = voice_audio.voice_files(local=True)
                self.assertEqual([Path(p).name for p in found], ["model.onnx", "model.onnx.json"])
                with self.assertRaises(OSError):
                    voice_audio.voice_files(
                        local=False
                    )  # Downloading is not replaced by a local copy
            with (
                patch.dict(sys.modules, {"huggingface_hub": fake}),
                patch.object(voice_audio, "OLD_PROJECT_VOICE", Path(folder) / "missing"),
                self.assertRaises(OSError),
            ):
                voice_audio.voice_files(local=True)

    def test_styles_change_the_models_scales_and_unknown_styles_fall_back(self):
        self.assertEqual(set(voice_audio.STYLES), {"natural", "calm", "bright", "fairy"})
        natural, calm, bright = (voice_audio.STYLES[k] for k in ("natural", "calm", "bright"))
        self.assertGreater(calm[1], natural[1])  # Slower
        self.assertLess(bright[1], natural[1])  # Quicker
        self.assertLess(calm[0], natural[0])  # Steadier

    def test_speak_says_pieces_in_order_pauses_and_gives_up_quickly_when_stopped(self):
        played, rendered = [], []

        class Stream:
            def __init__(self, **kw):
                self.rate = kw["samplerate"]

            def start(self):
                pass

            def write(self, data):
                played.append(len(data))

            def stop(self):
                pass

            def abort(self):
                played.append("abort")

            def close(self):
                pass

        def thai(piece, style, speed=1.0):
            rendered.append(("th", piece, style, speed))
            return np.ones(2205, np.float32) * 0.1, 22050

        async def windows(piece, language, speed=1.0):
            rendered.append((language, piece, None, speed))
            return (np.ones(1600, np.float32) * 0.1, 16000) if language == "en" else None

        stopper = threading.Event()
        sounddevice = types.SimpleNamespace(OutputStream=Stream)
        with (
            patch.dict(sys.modules, {"sounddevice": sounddevice}),
            patch.object(voice_audio, "thai_audio", thai),
            patch.object(voice_audio, "windows_audio", windows),
            patch.object(voice_audio, "clear_audio", lambda *a: None),
            patch.object(voice_audio, "release_soon", lambda *a: None),
        ):
            voice_audio.speak("ราคา 5 บาท. Hello world", stopper, "calm", 1.5)
            self.assertEqual(
                rendered,
                [("th", "ราคา ห้า บาท", "calm", 1.5), ("en", "Hello world", None, 1.5)],
            )
            self.assertGreater(len(played), 3)
            before = len(played)
            stopper.set()
            voice_audio.speak("สวัสดีค่ะ", stopper)
            self.assertEqual(len(played), before)  # Stopped before saying anything

    def test_speed_shortens_or_lengthens_the_models_length_scale_within_limits(self):
        natural = voice_audio.scales("natural", 1.0)
        self.assertAlmostEqual(
            float(voice_audio.scales("natural", 1.5)[1]), float(natural[1]) / 1.5, places=5
        )
        self.assertGreater(voice_audio.scales("natural", 0.7)[1], natural[1])
        self.assertEqual(voice_audio.clamp_speed(99), 2.0)
        self.assertEqual(voice_audio.clamp_speed(0), 0.5)
        self.assertEqual(voice_audio.clamp_speed("fast"), 1.0)
        self.assertEqual(voice_audio.SPEEDS, (0.7, 0.85, 1.0, 1.2, 1.5))
        # The calm style at normal speed is slower than natural, and a quicker pace undoes that.
        self.assertGreater(voice_audio.scales("calm", 1.0)[1], natural[1])
        self.assertLess(voice_audio.scales("calm", 1.2)[1], natural[1])

    def test_a_missing_english_voice_skips_the_word_but_a_missing_thai_voice_is_an_error(self):
        class Stream:
            def __init__(self, **kw):
                pass

            start = stop = close = abort = lambda self, *a: None

            def write(self, data):
                pass

        async def nothing(piece, language, speed=1.0):
            return None

        with (
            patch.dict(sys.modules, {"sounddevice": types.SimpleNamespace(OutputStream=Stream)}),
            patch.object(voice_audio, "thai_audio", lambda piece, style, speed=1.0: None),
            patch.object(voice_audio, "windows_audio", nothing),
            patch.object(voice_audio, "clear_audio", lambda *a: None),
            patch.object(voice_audio, "release_soon", lambda *a: None),
        ):
            voice_audio.speak("Hello", threading.Event())  # Skipped, no error
            with self.assertRaises(RuntimeError):
                voice_audio.speak("สวัสดี", threading.Event())


if __name__ == "__main__":
    unittest.main()
