import tempfile
import unittest
from pathlib import Path

from fairy.model_files import find_models


class FindModelsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def put(self, *names, data=b"GGUF"):
        for name in names:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def found(self, *folders):
        picked = [self.root / f for f in folders] or [self.root]
        return {
            model.name: mmproj.name if mmproj else None for model, mmproj in find_models(*picked)
        }

    def test_lm_studio_layout_pairs_the_vision_file_beside_the_model(self):
        self.put(
            "a/E2B/gemma-4-E2B-it-Q4_K_M.gguf",
            "a/E2B/mmproj-gemma-4-E2B-it-BF16.gguf",
            "a/E4B/gemma-4-E4B-it-Q4_K_M.gguf",
            "a/E4B/mmproj-gemma-4-E4B-it-BF16.gguf",
            "b/plain/other-Q8_0.gguf",
        )
        self.assertEqual(
            self.found(),
            {
                "gemma-4-E2B-it-Q4_K_M.gguf": "mmproj-gemma-4-E2B-it-BF16.gguf",
                "gemma-4-E4B-it-Q4_K_M.gguf": "mmproj-gemma-4-E4B-it-BF16.gguf",
                "other-Q8_0.gguf": None,
            },
        )

    def test_vision_files_in_their_own_folder_are_matched_by_name(self):
        self.put(
            "ai/gemma-4-E2B_q4_0-it.gguf",
            "ai/qwen-2b-Q4_K_M.gguf",
            "eyes/gemma-4-E2B-it-mmproj.gguf",
        )
        self.assertEqual(
            self.found("ai", "eyes"),
            {
                "gemma-4-E2B_q4_0-it.gguf": "gemma-4-E2B-it-mmproj.gguf",
                "qwen-2b-Q4_K_M.gguf": None,
            },
        )

    def test_an_unrelated_vision_file_is_not_guessed(self):
        self.put("m/alpha-Q4_0.gguf", "m/beta-Q4_0.gguf", "m/mmproj-gamma-F16.gguf")
        self.assertEqual(set(self.found().values()), {None})

    def test_a_lone_pair_with_a_plain_vision_name_is_paired(self):
        self.put("m/alpha-Q4_0.gguf", "m/mmproj-F16.gguf")
        self.assertEqual(self.found(), {"alpha-Q4_0.gguf": "mmproj-F16.gguf"})

    def test_helpers_later_parts_and_broken_files_are_left_out(self):
        self.put("big-00001-of-00002.gguf", "big-00002-of-00002.gguf", "mtp-x-Q4_0.gguf")
        self.put("broken.gguf", data=b"oops")
        self.put("notes.txt")
        self.assertEqual(self.found(), {"big-00001-of-00002.gguf": None})


if __name__ == "__main__":
    unittest.main()
