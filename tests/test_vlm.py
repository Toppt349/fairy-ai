import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from fairy.camera import models, router, vlm
from fairy.camera.models import MODELS, VLM_KEYS, ModelStore, host_allowed


class ModelFilesTests(unittest.TestCase):
    def test_the_four_files_come_from_the_official_repo_with_pinned_checksums(self):
        self.assertEqual(len(VLM_KEYS), 4)
        for key in VLM_KEYS:
            model = MODELS[key]
            self.assertTrue(
                model.url.startswith(
                    "https://huggingface.co/HuggingFaceTB/SmolVLM2-256M-Video-Instruct/resolve/main/"
                )
            )
            self.assertEqual(len(model.sha256), 64)
            self.assertIn("Apache-2.0", model.licence)
            self.assertIn("HuggingFaceTB", model.origin)
        self.assertEqual(models.total_megabytes(VLM_KEYS), 263.7)

    def test_only_hugging_face_and_its_own_content_network_are_allowed_hosts(self):
        for host in ("huggingface.co", "us.aws.cdn.hf.co", "cas-bridge.xethub.hf.co", "github.com"):
            self.assertTrue(host_allowed(host), host)
        for host in (
            "evil.example",
            "hf.co.evil.example",
            "nothf.co",
            "huggingface.co.evil.example",
            "",
            None,
        ):
            self.assertFalse(host_allowed(host), host)

    def test_a_file_that_does_not_match_its_checksum_is_refused(self):
        class Reply:
            headers = {"Content-Length": "2000000"}

            def __init__(self):
                self.data = os.urandom(2_000_000)

            def read(self, size):
                chunk, self.data = self.data[:size], self.data[size:]
                return chunk

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def geturl(self):
                return "https://us.aws.cdn.hf.co/xet-bridge-us/abc"

        with tempfile.TemporaryDirectory() as folder:
            store = ModelStore(folder, lambda request, timeout=0: Reply())
            with self.assertRaises(OSError) as caught:
                store.download("vlm_embed")
            self.assertIn("checksum", str(caught.exception))
            self.assertFalse(store.has("vlm_embed"))
            self.assertEqual(list(Path(folder).glob("*")), [])

    def test_missing_files_are_reported_by_the_model_loader(self):
        from fairy.camera.trackers import ModelMissing

        with tempfile.TemporaryDirectory() as folder, self.assertRaises(ModelMissing):
            vlm.VisionLanguageModel(ModelStore(folder))


class PromptTests(unittest.TestCase):
    def test_the_prompt_has_one_picture_of_64_tokens_in_the_trained_format(self):
        text = vlm.prompt_text("  What is this? ")
        self.assertTrue(text.startswith("<|im_start|>User:<fake_token_around_image><global-img>"))
        self.assertEqual(text.count("<image>"), 64)
        self.assertTrue(text.endswith("What is this?<end_of_utterance>\nAssistant:"))

    def test_a_picture_is_fitted_into_512_square_and_padded_with_a_mask(self):
        pixels, mask = vlm.prepare(np.full((480, 640, 3), 255, np.uint8))
        self.assertEqual(pixels.shape, (1, 1, 3, 512, 512))
        self.assertEqual(mask.shape, (1, 1, 512, 512))
        self.assertEqual(mask.dtype, bool)
        self.assertEqual(int(mask[0, 0].sum()), 512 * 384)  # 640x480 becomes 512x384
        self.assertAlmostEqual(float(pixels[0, 0, 0, 100, 100]), 1.0, places=3)  # White is +1
        self.assertEqual(float(pixels[0, 0, 0, 500, 100]), 0.0)  # The padding is neutral
        tall, tall_mask = vlm.prepare(np.zeros((600, 300, 3), np.uint8))
        self.assertEqual(int(tall_mask[0, 0].sum()), 256 * 512)
        self.assertAlmostEqual(float(tall[0, 0, 0, 10, 10]), -1.0, places=3)


class FakeVision:
    def __init__(self, on=True, models_store=None):
        self.on, self.models = on, models_store

    def vlm_on(self):
        return self.on


class FakeCamera:
    def __init__(self, on=True, frame=True):
        self.vision = FakeVision(on)
        self.entries = []
        self.frame = np.zeros((48, 64, 3), np.uint8) if frame else None
        self.state = "live"

    def latest_frame(self, max_age=1.0):
        return self.frame

    def log(self, action, source, detail):
        self.entries.append((action, source, detail))


class RouterTests(unittest.TestCase):
    def test_a_description_from_the_local_model_is_given_as_a_note_and_the_questions_differ(self):
        camera = FakeCamera()
        asked = []

        def fake(store, rgb, question, timeout=45.0):
            asked.append((rgb.shape, question))
            return "A cup on a table.", ""

        with patch.object(vlm, "ask_in_background", fake):
            self.assertEqual(router.vlm_answer(camera, "ทดสอบ", False), "A cup on a table.")
            router.vlm_answer(camera, "ทดสอบ", True)
        self.assertEqual(asked[0], ((48, 64, 3), vlm.DEFAULT_QUESTION))
        self.assertEqual(asked[1][1], vlm.HOLDING_QUESTION)
        self.assertIn("ไม่ออกจากเครื่อง", camera.entries[0][2])

    def test_when_it_is_off_has_no_picture_or_fails_the_answer_is_empty_and_the_picture_route_is_used(
        self,
    ):
        with patch.object(vlm, "ask_in_background", side_effect=AssertionError("asked")):
            self.assertEqual(router.vlm_answer(FakeCamera(on=False), "ทดสอบ", False), "")
            self.assertEqual(router.vlm_answer(FakeCamera(frame=False), "ทดสอบ", False), "")
        camera = FakeCamera()
        with patch.object(vlm, "ask_in_background", lambda *a, **k: ("", "RuntimeError")):
            self.assertEqual(router.vlm_answer(camera, "ทดสอบ", False), "")
        self.assertEqual(camera.entries[0][0], "error")
        self.assertIn("ส่งภาพให้โมเดลแชตแทน", camera.entries[0][2])

    def test_run_prefers_the_local_model_before_sending_a_picture_anywhere(self):
        camera = FakeCamera()
        with (
            patch.object(router, "ensure_live", return_value=""),
            patch.object(router, "holding_answer", return_value=None),
            patch.object(vlm, "ask_in_background", lambda *a, **k: ("A phone.", "")),
        ):
            answer = router.run(router.CameraIntent("describe", holding=True), camera, "แชต")
        self.assertEqual((answer.note, answer.picture, answer.text), ("A phone.", False, ""))
        with (
            patch.object(router, "ensure_live", return_value=""),
            patch.object(router, "holding_answer", return_value=None),
            patch.object(vlm, "ask_in_background", lambda *a, **k: ("", "timeout")),
        ):
            answer = router.run(router.CameraIntent("describe"), camera, "แชต")
        self.assertTrue(answer.picture)


def real_files() -> Path | None:
    """A folder holding the real SmolVLM2 files (FAIRY_TEST_SMOLVLM, laid out as on Hugging Face), if any."""
    given = os.environ.get("FAIRY_TEST_SMOLVLM")
    try:
        import onnxruntime  # noqa: F401
        import tokenizers  # noqa: F401
    except ImportError:
        return None
    return Path(given) if given and (Path(given) / "onnx").is_dir() else None


@unittest.skipUnless(
    real_files(), "Set FAIRY_TEST_SMOLVLM to a folder with the downloaded SmolVLM2 files"
)
class RealModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = real_files()
        cls.folder = Path(tempfile.mkdtemp())
        for key, relative in (
            ("vlm_vision", "onnx/vision_encoder_int8.onnx"),
            ("vlm_decoder", "onnx/decoder_model_merged_int8.onnx"),
            ("vlm_embed", "onnx/embed_tokens_int8.onnx"),
            ("vlm_tokenizer", "tokenizer.json"),
        ):
            shutil.copy(source / relative, cls.folder / MODELS[key].filename)
        cls.store = ModelStore(cls.folder)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.folder, ignore_errors=True)

    def test_the_files_on_disk_match_the_pinned_checksums(self):
        import hashlib

        for key in VLM_KEYS:
            digest = hashlib.sha256(self.store.path(key).read_bytes()).hexdigest()
            self.assertEqual(digest, MODELS[key].sha256, key)

    def test_the_real_model_describes_a_drawn_picture_in_a_few_seconds(self):
        import time

        from PIL import Image, ImageDraw

        picture = Image.new("RGB", (640, 480), (200, 220, 255))
        draw = ImageDraw.Draw(picture)
        draw.rectangle((0, 330, 640, 480), fill=(120, 80, 40))
        draw.rectangle((250, 200, 340, 340), fill=(220, 30, 30))
        model = vlm.VisionLanguageModel(self.store)
        try:
            started = time.perf_counter()
            answer = model.ask(np.asarray(picture), vlm.DEFAULT_QUESTION)
            seconds = time.perf_counter() - started
            again = model.ask(np.asarray(picture), vlm.DEFAULT_QUESTION)
        finally:
            model.close()
        self.assertTrue(answer)
        self.assertIn("red", answer.lower())
        self.assertEqual(answer, again)  # Greedy decoding: the same picture gives the same words
        self.assertLess(seconds, 20)

    def test_it_runs_off_the_window_thread_and_gives_the_answer_back(self):
        from PySide6.QtWidgets import QApplication

        QApplication.instance() or QApplication([])
        answer, error = vlm.ask_in_background(
            self.store, np.full((60, 80, 3), 200, np.uint8), "What color is the picture?"
        )
        self.assertEqual(error, "")
        self.assertTrue(answer)


if __name__ == "__main__":
    unittest.main()
