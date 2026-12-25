import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fairy import attachments
from fairy.attachments import (
    INLINE_BYTES,
    INLINE_CHARS,
    AttachError,
    chip_text,
    load,
    size_text,
    total_length,
)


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
        self.assertEqual(item.text, "สวัสดี\nhello")
        self.assertEqual(
            (item.name, item.kind, item.secret, item.deferred), ("notes.md", "text", False, False)
        )
        self.assertEqual(item.block, "\n[notes.md]\nสวัสดี\nhello")
        self.assertEqual(load(self.write("app.PY", "print(1)")).name, "app.PY")
        self.assertEqual(total_length([item, item]), 2 * len(item.block))

    def test_encodings_thai_windows_files_and_a_bom(self):
        self.assertEqual(load(self.write("bom.txt", b"\xef\xbb\xbfhello")).text, "hello")
        thai = "สวัสดีครับ".encode("cp874")
        self.assertEqual(load(self.write("old.txt", thai)).text, "สวัสดีครับ")

    def test_files_that_cannot_be_read_as_text_say_why(self):
        self.assertEqual(self.reason(self.write("setup.exe", b"\x00\x00")), "unsupported")
        self.assertEqual(self.reason(self.write("movie.mp4", b"\x00\x00")), "corrupt")
        self.assertEqual(self.reason(self.write("data.txt", b"a\x00b")), "binary")
        self.assertEqual(self.reason(self.write("empty.txt", b"")), "empty")
        self.assertEqual(self.reason(self.write("old.doc", b"x")), "legacy")
        self.assertEqual(self.reason(self.write("fake.docx", b"not a zip")), "corrupt")
        self.assertEqual(self.reason(self.write("fake.pdf", b"not a pdf")), "corrupt")
        self.assertEqual(self.reason(self.write("fake.rtf", b"plain")), "corrupt")
        edge = load(self.write("edge.txt", "x" * INLINE_CHARS))
        self.assertFalse(edge.deferred)
        # Too long for one message, yet a small file: read in pieces instead of being refused when sent
        self.assertTrue(load(self.write("medium.txt", "x" * (INLINE_CHARS + 1))).deferred)
        self.assertFalse(load(self.write("thai.txt", "ก" * INLINE_CHARS)).deferred)
        self.assertEqual((load(self.root).kind, load(self.root).deferred), ("folder", True))
        self.assertEqual(self.reason(self.root / "missing.txt"), "unreadable")
        # Bytes valid in neither encoding are refused rather than shown as garbage.
        self.assertEqual(self.reason(self.write("junk.txt", b"\xd5\xfe\xff\xfd")), "binary")

    def test_large_files_and_other_kinds_are_checked_now_and_read_later(self):
        big = load(self.write("big.log", "x" * (INLINE_BYTES + 1)))
        self.assertTrue(big.deferred)
        self.assertEqual((big.kind, big.text, big.size), ("text", "", INLINE_BYTES + 1))
        self.assertEqual(big.block, f"\n[big.log · {size_text(INLINE_BYTES + 1)}]")
        import zipfile

        path = self.root / "doc.docx"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("word/document.xml", "<x/>")
        for name, data, kind in (
            ("doc.docx", None, "office"),
            ("paper.pdf", b"%PDF-1.4 ...", "pdf"),
            ("photo.JPG", b"\xff\xd8\xff", "image"),
            ("notes.rtf", b"{\\rtf1 hi}", "office"),
        ):
            with self.subTest(name):
                if data is not None:
                    self.write(name, data)
                item = load(self.root / name)
                self.assertEqual((item.kind, item.deferred), (kind, True))
        # A binary blob that is large is still not text.
        self.assertEqual(self.reason(self.write("blob.txt", b"\x80\x81" * 30000)), "binary")

    def test_one_gigabyte_is_the_largest_file_accepted(self):
        self.assertEqual(attachments.MAX_SIZE, 1 << 30)
        path = self.write("huge.log", "x" * 5000)
        with patch.object(attachments, "MAX_SIZE", 4000):
            self.assertEqual(self.reason(path), "too_big")

    def test_chips_show_sizes_only_for_files_read_later(self):
        small = load(self.write("a.txt", "hi"))
        large = load(self.write("a-very-long-file-name-for-a-log.log", "x" * 40000))
        self.assertEqual(chip_text(small), "a.txt")
        self.assertEqual(chip_text(large, 18), "a-very-long-fil… · 39.1 KB")
        self.assertEqual(
            [size_text(n) for n in (5, 2048, 3 << 20, 1 << 30)],
            ["5 B", "2.0 KB", "3.0 MB", "1.0 GB"],
        )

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
