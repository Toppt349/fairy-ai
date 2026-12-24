"""Unit tests for Drop-to-Island Magic (fairy/drop_magic.py)."""

from __future__ import annotations

import ast
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

from fairy.drop_magic import (
    CODE_SUFFIXES,
    DOCUMENT_SUFFIXES,
    IMAGE_SUFFIXES,
    DropAction,
    classify_files,
    suggest_actions,
)


class DropMagicTests(unittest.TestCase):
    def test_module_is_qt_free(self):
        source = Path("fairy/drop_magic.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertFalse(alias.name.startswith("PySide6"))
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.assertFalse(node.module.startswith("PySide6"))

    def test_drop_action_is_frozen(self):
        action = DropAction(label="Test", prompt="Do it", glyph="spark")
        with self.assertRaises(FrozenInstanceError):
            action.label = "Changed"  # type: ignore[misc]

    def test_classify_images(self):
        for ext in IMAGE_SUFFIXES:
            self.assertEqual(classify_files([f"photo{ext}"]), "image")
            self.assertEqual(classify_files([Path(f"PHOTO{ext.upper()}")]), "image")
        self.assertEqual(classify_files(["a.png", Path("dir/b.JPG")]), "image")

    def test_classify_documents(self):
        for ext in DOCUMENT_SUFFIXES:
            self.assertEqual(classify_files([f"report{ext}"]), "document")
        self.assertEqual(classify_files(["notes.md", Path("spec.PDF")]), "document")

    def test_classify_code(self):
        for ext in CODE_SUFFIXES:
            self.assertEqual(classify_files([f"app{ext}"]), "code")
        self.assertEqual(classify_files(["main.py", "config.yaml", "init.ps1"]), "code")

    def test_classify_mixed_unknown_and_empty(self):
        self.assertEqual(classify_files([]), "mixed")
        self.assertEqual(classify_files(["archive.zip"]), "mixed")
        self.assertEqual(classify_files(["README"]), "mixed")
        self.assertEqual(classify_files(["photo.png", "report.pdf"]), "mixed")
        self.assertEqual(classify_files(["report.pdf", "main.py"]), "mixed")
        self.assertEqual(classify_files(["photo.jpg", "app.ts"]), "mixed")

    def test_suggest_actions_empty(self):
        self.assertEqual(suggest_actions([]), [])
        self.assertEqual(suggest_actions([], language="en"), [])

    def test_suggest_actions_thai_labels_and_counts(self):
        img = suggest_actions(["a.png"], language="th")
        self.assertEqual([a.label for a in img], ["อธิบายภาพนี้", "แปลข้อความในภาพนี้เป็นไทย"])

        doc = suggest_actions(["a.pdf"], language="th")
        self.assertEqual(
            [a.label for a in doc],
            ["สรุป 5 ประเด็นสำคัญ", "ทำสไลด์จากไฟล์นี้ 6 หน้า", "แปลเนื้อหาเป็นไทย"],
        )

        code = suggest_actions(["a.py"], language="th")
        self.assertEqual(
            [a.label for a in code],
            ["ตรวจหาบั๊กและจุดเสี่ยง", "อธิบายการทำงานของโค้ดนี้"],
        )

        mixed = suggest_actions(["a.png", "b.py"], language="th")
        self.assertEqual(
            [a.label for a in mixed],
            ["สรุปไฟล์ที่แนบทั้งหมด", "เปรียบเทียบข้อมูลในไฟล์เหล่านี้"],
        )

        for group in (img, doc, code, mixed):
            self.assertIn(len(group), (2, 3))
            for action in group:
                self.assertTrue(action.prompt.strip())
                self.assertTrue(action.glyph.strip())

    def test_suggest_actions_english_translations(self):
        for paths in (["a.png"], ["a.pdf"], ["a.py"], ["a.png", "b.py"]):
            th = suggest_actions(paths, language="th")
            en = suggest_actions(paths, language="en")
            self.assertEqual(len(th), len(en))
            for a_th, a_en in zip(th, en, strict=True):
                self.assertEqual(a_th.glyph, a_en.glyph)
                self.assertNotEqual(a_th.label, a_en.label)
                self.assertNotEqual(a_th.prompt, a_en.prompt)
                self.assertTrue(a_en.label.isascii())
                self.assertTrue(a_en.prompt.isascii())


if __name__ == "__main__":
    unittest.main()
