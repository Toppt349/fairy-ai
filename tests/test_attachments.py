import tempfile
import unittest
from pathlib import Path

from fairy.attachments import MAX_BYTES, AttachError, Attachment, load, total_length


class LoadTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)

    def write(self, name, data):
        path = self.root / name
        path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
        return path

    def reason(self, path):
        with self.assertRaises(AttachError) as error:
            load(path)
        return error.exception.code

    def test_text_and_code_files_become_prompt_blocks(self):
        item = load(self.write("notes.md", "สวัสดี\nhello"))
        self.assertEqual(item, Attachment("notes.md", "สวัสดี\nhello", False))
        self.assertEqual(item.block, "\n[notes.md]\nสวัสดี\nhello")
        self.assertEqual(load(self.write("app.PY", "print(1)")).name, "app.PY")
        self.assertEqual(total_length([item, item]), 2 * len(item.block))

    def test_encodings_thai_windows_files_and_a_bom(self):
        self.assertEqual(load(self.write("bom.txt", b"\xef\xbb\xbfhello")).text, "hello")
        thai = "สวัสดีครับ".encode("cp874")
        self.assertEqual(load(self.write("old.txt", thai)).text, "สวัสดีครับ")

    def test_files_that_cannot_be_read_as_text_say_why(self):
        self.assertEqual(self.reason(self.write("pic.png", b"\x89PNG")), "unsupported")
        self.assertEqual(self.reason(self.write("data.txt", b"a\x00b")), "binary")
        self.assertEqual(self.reason(self.write("empty.txt", b"")), "empty")
        self.assertEqual(self.reason(self.write("big.txt", "x" * (MAX_BYTES + 1))), "too_big")
        self.assertEqual(load(self.write("edge.txt", "x" * MAX_BYTES)).name, "edge.txt")
        self.assertEqual(self.reason(self.root), "folder")
        self.assertEqual(self.reason(self.root / "missing.txt"), "unreadable")
        # Bytes valid in neither encoding are refused rather than shown as garbage.
        self.assertEqual(self.reason(self.write("junk.txt", b"\xd5\xfe\xff\xfd")), "binary")

    def test_names_that_look_like_secrets_are_flagged_or_refused(self):
        for name in (
            "secrets.txt",
            "my_password.txt",
            "api_key.json",
            "passwords.csv",
            "credentials.yaml",
        ):
            with self.subTest(name):
                self.assertTrue(load(self.write(name, "x")).secret)
        for name in ("notes.txt", "environment.md", "tokenizer.py", "README.md"):
            with self.subTest(name):
                self.assertFalse(load(self.write(name, "x")).secret)
        # Key and environment files have no text suffix, so they cannot be attached at all.
        for name in (".env", "id_rsa", "server.pem", "vault.kdbx"):
            with self.subTest(name):
                self.assertEqual(self.reason(self.write(name, "x")), "unsupported")


if __name__ == "__main__":
    unittest.main()
