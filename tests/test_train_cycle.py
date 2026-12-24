import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from fairy import desktop_trainer
from fairy.core import Profile, Provider
from fairy.storage import Storage
from tools import train_cycle


class TrainCycleTests(unittest.TestCase):
    def test_active_profile_and_export_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            store = Storage(data_dir / "fairy.sqlite3")
            try:
                store.save_settings(
                    Profile(Provider.OLLAMA, "http://127.0.0.1:11434", "qwen3.5:4b"),
                    "th",
                    "dark",
                )
                pb = desktop_trainer.build_playbook(
                    "เปิด Notepad แล้วพิมพ์ว่า สวัสดี",
                    [({"do": "open_app", "name": "Notepad"}, "Opened Notepad")],
                    verified=True,
                    seconds=1.5,
                )
                store.save_desktop_playbook(pb)
            finally:
                store.close()

            profile = train_cycle.active_profile(data_dir)
            self.assertEqual(profile.provider, Provider.OLLAMA)
            self.assertEqual(profile.model, "qwen3.5:4b")

            out = io.StringIO()
            with redirect_stdout(out):
                code = train_cycle.main(["--data", str(data_dir), "--export-only"])
            self.assertEqual(code, 0)
            export_file = data_dir / "exports" / "desktop_sft.jsonl"
            self.assertTrue(export_file.is_file())
            lines = export_file.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(lines), 1)
            row = json.loads(lines[0])
            self.assertEqual([m["role"] for m in row["messages"]], ["system", "user", "assistant"])

    def test_cloud_requires_consent_before_running(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            store = Storage(data_dir / "fairy.sqlite3")
            try:
                store.save_settings(
                    Profile(
                        Provider.GEMINI,
                        "https://generativelanguage.googleapis.com",
                        "gemini-2.5-flash",
                    ),
                    "th",
                    "dark",
                )
            finally:
                store.close()

            with mock.patch.object(train_cycle.control_bench, "main") as bench_mock:
                code = train_cycle.main(
                    ["--data", str(data_dir)],
                    input_fn=lambda _prompt: "n",
                )
            self.assertEqual(code, 2)
            bench_mock.assert_not_called()

            with mock.patch.object(train_cycle.control_bench, "main", return_value=0) as bench_mock:
                code = train_cycle.main(
                    ["--data", str(data_dir), "--cloud", "--level", "complex"],
                )
            self.assertEqual(code, 0)
            bench_mock.assert_called_once()
            argv = bench_mock.call_args.args[0]
            self.assertIn("--cloud", argv)
            self.assertIn("--train", argv)
            self.assertIn("complex", argv)

    def test_saturate_flags_forwarded(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            store = Storage(data_dir / "fairy.sqlite3")
            try:
                store.save_settings(
                    Profile(Provider.OLLAMA, "http://127.0.0.1:11434", "qwen3.5:4b"),
                    "th",
                    "dark",
                )
            finally:
                store.close()

            with mock.patch.object(train_cycle.control_bench, "main", return_value=0) as bench_mock:
                code = train_cycle.main(
                    ["--data", str(data_dir), "--saturate", "--skip-trained", "--cooldown", "5", "--max-rounds", "4"]
                )
            self.assertEqual(code, 0)
            argv = bench_mock.call_args.args[0]
            self.assertIn("--until-saturated", argv)
            self.assertIn("--skip-trained", argv)
            self.assertIn("--cooldown", argv)
            self.assertIn("5.0", argv)
            self.assertIn("--max-rounds", argv)
            self.assertIn("4", argv)

    def test_colab_notebook_is_valid_nbformat_v4(self):
        nb_path = Path(__file__).resolve().parent.parent / "tools" / "colab_qlora_trainer.ipynb"
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        self.assertEqual(nb["nbformat"], 4)
        self.assertGreaterEqual(len(nb["cells"]), 5)
        joined = "\n".join("".join(c["source"]) for c in nb["cells"])
        self.assertIn("FastLanguageModel", joined)
        self.assertIn("save_pretrained_gguf", joined)


if __name__ == "__main__":
    unittest.main()
