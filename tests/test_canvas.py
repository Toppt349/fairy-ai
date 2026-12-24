"""Unit tests for Fairy Live Canvas (`fairy/canvas.py`)."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from fairy import canvas


class ExtractArtifactTests(unittest.TestCase):
    def test_extracts_html_with_title(self):
        reply = (
            "นี่คือหน้าเว็บตัวอย่าง:\n"
            "```html\n"
            "<!DOCTYPE html>\n"
            "<html><head><title>  Fairy &amp; Friends  </title></head>\n"
            "<body><h1>Hello Fairy</h1></body></html>\n"
            "```\n"
        )
        art = canvas.extract_artifact(reply)
        self.assertIsNotNone(art)
        assert art is not None
        self.assertEqual(art.kind, "html")
        self.assertEqual(art.title, "Fairy & Friends")
        self.assertIn("<h1>Hello Fairy</h1>", art.code)

    def test_extracts_htm_and_defaults_title(self):
        reply = "```htm\n<div class='card'><h2>Dashboard Widget</h2><p>Ready</p></div>\n```"
        art = canvas.extract_artifact(reply)
        self.assertIsNotNone(art)
        assert art is not None
        self.assertEqual(art.kind, "html")
        self.assertEqual(art.title, "HTML Preview")

    def test_extracts_svg_with_and_without_title(self):
        svg_plain = (
            "```svg\n"
            '<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">'
            '<circle cx="50" cy="50" r="40" fill="#62E6FF"/></svg>\n'
            "```"
        )
        art = canvas.extract_artifact(svg_plain)
        self.assertIsNotNone(art)
        assert art is not None
        self.assertEqual(art.kind, "svg")
        self.assertEqual(art.title, "SVG Preview")

        svg_titled = (
            "```SVG\n"
            '<svg viewBox="0 0 100 100"><title>Neon Circle</title>'
            '<circle cx="50" cy="50" r="40"/></svg>\n'
            "```"
        )
        art2 = canvas.extract_artifact(svg_titled)
        self.assertIsNotNone(art2)
        assert art2 is not None
        self.assertEqual(art2.kind, "svg")
        self.assertEqual(art2.title, "Neon Circle")

    def test_ignores_python_and_tiny_blocks(self):
        python_only = "```python\ndef greet(name: str) -> str:\n    return f'hello {name}'\n```"
        self.assertIsNone(canvas.extract_artifact(python_only))

        tiny_html = "```html\n<b>hi</b>\n```"
        self.assertIsNone(canvas.extract_artifact(tiny_html))

        self.assertIsNone(canvas.extract_artifact(""))
        self.assertIsNone(canvas.extract_artifact("plain text without fences"))

    def test_picks_last_valid_html_or_svg_block(self):
        reply = (
            "```html\n<section><h1>First Preview Block</h1></section>\n```\n"
            "Then updated:\n"
            "```svg\n"
            '<svg viewBox="0 0 200 100"><title>Final Chart</title>'
            '<rect width="180" height="80" fill="#3FB67A"/></svg>\n'
            "```\n"
            "And a tiny snippet after:\n"
            "```html\n<p>tiny</p>\n```\n"
            "And python:\n"
            "```python\nprint('hello world from python')\n```\n"
        )
        art = canvas.extract_artifact(reply)
        self.assertIsNotNone(art)
        assert art is not None
        self.assertEqual(art.kind, "svg")
        self.assertEqual(art.title, "Final Chart")


class BuildDocumentTests(unittest.TestCase):
    def test_fragment_wrapped_with_strict_csp(self):
        art = canvas.Artifact(kind="html", title="Demo <Card>", code="<div id='app'><h1>Hello</h1></div>")
        doc = canvas.build_document(art)
        self.assertIn("<!DOCTYPE html>", doc)
        self.assertIn(canvas.CSP_META, doc)
        self.assertIn("<title>Demo &lt;Card&gt;</title>", doc)
        self.assertIn("<div id='app'><h1>Hello</h1></div>", doc)

    def test_full_html_document_injects_csp_in_head(self):
        art = canvas.Artifact(
            kind="html",
            title="Full Page",
            code="<!DOCTYPE html><html><head><title>Full Page</title></head><body><p>Body</p></body></html>",
        )
        doc = canvas.build_document(art)
        self.assertIn(canvas.CSP_META, doc)
        self.assertLess(doc.index(canvas.CSP_META), doc.index("<title>Full Page</title>"))

    def test_full_html_without_head_creates_head_with_csp(self):
        art = canvas.Artifact(
            kind="html",
            title="No Head",
            code="<html><body><h1>Hi without head</h1></body></html>",
        )
        doc = canvas.build_document(art)
        self.assertIn(canvas.CSP_META, doc)
        self.assertIn("<head>", doc)

    def test_svg_wrapped_with_strict_csp(self):
        art = canvas.Artifact(
            kind="svg",
            title="Star",
            code='<svg viewBox="0 0 10 10"><circle cx="5" cy="5" r="4"/></svg>',
        )
        doc = canvas.build_document(art)
        self.assertIn("<!DOCTYPE html>", doc)
        self.assertIn(canvas.CSP_META, doc)
        self.assertIn('class="fairy-canvas-svg"', doc)
        self.assertIn('<circle cx="5" cy="5" r="4"/>', doc)

    def test_url_allowlist_blocks_external_and_local_schemes(self):
        self.assertTrue(canvas._is_allowed_url("about:blank"))
        self.assertTrue(canvas._is_allowed_url("data:text/html;charset=utf-8,<h1>ok</h1>"))
        self.assertFalse(canvas._is_allowed_url("https://example.com"))
        self.assertFalse(canvas._is_allowed_url("http://127.0.0.1:8080/"))
        self.assertFalse(canvas._is_allowed_url("file:///C:/Windows/win.ini"))
        self.assertFalse(canvas._is_allowed_url("javascript:alert(1)"))
        self.assertFalse(canvas._is_allowed_url("about:srcdoc"))


@unittest.skipUnless(canvas.QT_AVAILABLE, "PySide6 is not installed")
class CanvasDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def _sample_artifact(self) -> canvas.Artifact:
        return canvas.Artifact(
            kind="html",
            title="Live Test",
            code="<section><h1>Fairy Live Canvas</h1><button>Click</button></section>",
        )

    def test_dialog_create_copy_save_and_close_offscreen(self):
        from PySide6.QtWidgets import QApplication

        art = self._sample_artifact()
        dlg = canvas.CanvasDialog(None, art)
        try:
            # Thai default labels when parent is None
            self.assertEqual(dlg.reload_btn.text(), "รีโหลด")
            self.assertEqual(dlg.copy_btn.text(), "คัดลอกโค้ด")
            self.assertEqual(dlg.save_btn.text(), "บันทึก .html")
            self.assertEqual(dlg.close_btn.text(), "ปิด")

            # Navigation guard when WebEngine is active
            if canvas.WEBENGINE_AVAILABLE and dlg.page is not None:
                from PySide6.QtCore import QUrl
                from PySide6.QtWebEngineCore import QWebEnginePage

                nav = QWebEnginePage.NavigationType.NavigationTypeLinkClicked
                self.assertTrue(dlg.page.acceptNavigationRequest(QUrl("about:blank"), nav, True))
                self.assertTrue(
                    dlg.page.acceptNavigationRequest(QUrl("data:text/html,<b>ok</b>"), nav, True)
                )
                self.assertFalse(
                    dlg.page.acceptNavigationRequest(QUrl("https://example.com"), nav, True)
                )
                self.assertFalse(
                    dlg.page.acceptNavigationRequest(QUrl("file:///C:/Windows/win.ini"), nav, True)
                )

            # Copy code
            copied = dlg.copy_code()
            self.assertEqual(copied, art.code)
            self.assertEqual(QApplication.clipboard().text(), art.code)

            # Save .html
            with tempfile.TemporaryDirectory() as tmp:
                out_path = Path(tmp) / "preview.html"
                saved = dlg.save_html(out_path)
                self.assertEqual(saved, out_path)
                content = out_path.read_text(encoding="utf-8")
                self.assertIn(canvas.CSP_META, content)
                self.assertIn("Fairy Live Canvas", content)

            # Reload
            dlg.reload_preview()
        finally:
            dlg.close()
            # Idempotent shutdown
            dlg.shutdown()
            self.app.processEvents()

        self.assertTrue(dlg._shut_down)
        self.assertIsNone(dlg.page)
        self.assertIsNone(dlg.profile)

    def test_dialog_fallback_without_webengine(self):
        art = self._sample_artifact()
        with patch.object(canvas, "WEBENGINE_AVAILABLE", False):
            dlg = canvas.CanvasDialog(None, art)
            try:
                self.assertIsNone(dlg.view)
                self.assertIsNotNone(dlg.fallback_view)
                assert dlg.fallback_view is not None
                self.assertTrue(dlg.fallback_view.isReadOnly())
                self.assertEqual(dlg.fallback_view.toPlainText(), art.code)
                dlg.reload_preview()
            finally:
                dlg.close()
                self.app.processEvents()

    def test_dialog_english_labels_from_parent(self):
        from PySide6.QtWidgets import QWidget

        parent = QWidget()
        parent.t = SimpleNamespace(language="en")
        dlg = canvas.CanvasDialog(parent, self._sample_artifact())
        try:
            self.assertEqual(dlg.reload_btn.text(), "Reload")
            self.assertEqual(dlg.copy_btn.text(), "Copy Code")
            self.assertEqual(dlg.save_btn.text(), "Save .html")
            self.assertEqual(dlg.close_btn.text(), "Close")
        finally:
            dlg.close()
            parent.close()
            self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
