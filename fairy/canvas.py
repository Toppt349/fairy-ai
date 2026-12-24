"""Fairy Live Canvas: sandboxed live preview for HTML and SVG code blocks.

Pure helpers (`Artifact`, `extract_artifact`, `build_document`) have zero Qt
dependencies. `CanvasDialog` renders the generated document in a locked-down
`QWebEngineView` (strict CSP, off-the-record profile, external navigation and
downloads blocked), falling back cleanly to a read-only `QPlainTextEdit` when
`PySide6.QtWebEngineWidgets` is unavailable.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from pathlib import Path

try:
    from PySide6.QtCore import QUrl
    from PySide6.QtWidgets import (
        QApplication,
        QDialog,
        QFileDialog,
        QFrame,
        QHBoxLayout,
        QLabel,
        QPlainTextEdit,
        QPushButton,
        QVBoxLayout,
    )

    QT_AVAILABLE = True
except ImportError:
    QT_AVAILABLE = False
    QDialog = object  # type: ignore[misc, assignment]

try:
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView

    WEBENGINE_AVAILABLE = True
except ImportError:
    WEBENGINE_AVAILABLE = False

MIN_ARTIFACT_CHARS = 20
MAX_TITLE_CHARS = 80

CSP_META = (
    '<meta http-equiv="Content-Security-Policy" '
    "content=\"default-src 'none'; script-src 'unsafe-inline'; "
    "style-src 'unsafe-inline'; img-src data:;\">"
)

_FENCE_RE = re.compile(
    r"(?m)^[ \t]*(`{3,})[ \t]*([A-Za-z0-9_+-]+)?[^\n]*\r?\n(.*?)^[ \t]*\1[ \t]*\r?$",
    re.DOTALL,
)
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_FULL_HTML_RE = re.compile(r"<!doctype\s+html\b|<html\b", re.IGNORECASE)
_HEAD_OPEN_RE = re.compile(r"<head\b[^>]*>", re.IGNORECASE)
_HTML_OPEN_RE = re.compile(r"<html\b[^>]*>", re.IGNORECASE)
_DOCTYPE_RE = re.compile(r"<!doctype\b[^>]*>", re.IGNORECASE)
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

_BASE_CSS = (
    "html, body { margin: 0; padding: 0; background: #0f131a; color: #e6edf3; "
    "font-family: 'IBM Plex Sans Thai', 'Leelawadee UI', 'Segoe UI', system-ui, sans-serif; "
    "line-height: 1.5; box-sizing: border-box; }\n"
    "*, *::before, *::after { box-sizing: inherit; }\n"
    "body { padding: 20px; }\n"
)

_SVG_CSS = (
    _BASE_CSS
    + "body { min-height: 100vh; display: flex; align-items: center; justify-content: center; }\n"
    + ".fairy-canvas-svg { width: 100%; display: flex; align-items: center; justify-content: center; }\n"
    + ".fairy-canvas-svg svg { max-width: 100%; max-height: calc(100vh - 40px); height: auto; }\n"
)


@dataclass(frozen=True)
class Artifact:
    """An HTML or SVG artifact extracted from a chat reply."""

    kind: str
    title: str
    code: str


def _extract_title(code: str, kind: str) -> str:
    match = _TITLE_RE.search(code)
    if match:
        cleaned = re.sub(r"\s+", " ", html.unescape(match.group(1))).strip()
        if cleaned:
            return cleaned[:MAX_TITLE_CHARS]
    return "SVG Preview" if kind == "svg" else "HTML Preview"


def extract_artifact(text: str) -> Artifact | None:
    """Return the last substantial HTML/SVG fenced code block in `text`, or None."""
    if not text or not isinstance(text, str):
        return None
    for match in reversed(list(_FENCE_RE.finditer(text))):
        lang = (match.group(2) or "").strip().lower()
        if lang in ("html", "htm"):
            kind = "html"
        elif lang == "svg":
            kind = "svg"
        else:
            continue
        code = match.group(3).strip()
        if len(re.sub(r"\s+", "", code)) < MIN_ARTIFACT_CHARS:
            continue
        return Artifact(kind=kind, title=_extract_title(code, kind), code=code)
    return None


def _inject_csp(document: str) -> str:
    """Inject `CSP_META` at the top of `<head>` (creating `<head>` if absent)."""
    head_match = _HEAD_OPEN_RE.search(document)
    if head_match:
        pos = head_match.end()
        return f"{document[:pos]}\n  {CSP_META}{document[pos:]}"
    html_match = _HTML_OPEN_RE.search(document)
    if html_match:
        pos = html_match.end()
        return f"{document[:pos]}\n<head>\n  {CSP_META}\n</head>{document[pos:]}"
    doctype_match = _DOCTYPE_RE.search(document)
    if doctype_match:
        pos = doctype_match.end()
        return f"{document[:pos]}\n<head>\n  {CSP_META}\n</head>{document[pos:]}"
    return f"<head>\n  {CSP_META}\n</head>\n{document}"


def build_document(artifact: Artifact) -> str:
    """Build a standalone, CSP-sandboxed HTML5 document for `artifact`."""
    safe_title = html.escape(artifact.title or ("SVG Preview" if artifact.kind == "svg" else "HTML Preview"))
    code = artifact.code.strip()

    if artifact.kind == "svg":
        return (
            "<!DOCTYPE html>\n"
            '<html lang="en">\n'
            "<head>\n"
            '  <meta charset="utf-8">\n'
            '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"  {CSP_META}\n"
            f"  <title>{safe_title}</title>\n"
            f"  <style>\n{_SVG_CSS}  </style>\n"
            "</head>\n"
            "<body>\n"
            f'  <div class="fairy-canvas-svg">{code}</div>\n'
            "</body>\n"
            "</html>\n"
        )

    if _FULL_HTML_RE.search(code):
        return _inject_csp(code)

    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"  {CSP_META}\n"
        f"  <title>{safe_title}</title>\n"
        f"  <style>\n{_BASE_CSS}  </style>\n"
        "</head>\n"
        "<body>\n"
        f"{code}\n"
        "</body>\n"
        "</html>\n"
    )


def _safe_filename(title: str) -> str:
    stem = _SAFE_FILENAME_RE.sub("-", title.strip()).strip("-.")
    return f"{stem or 'fairy-canvas'}.html"


def _is_allowed_url(url) -> bool:
    """Allow only `data:` URLs and `about:blank`; block all external/local navigation."""
    if isinstance(url, str):
        lower = url.strip().lower()
        return lower == "about:blank" or lower.startswith("data:")
    scheme = (url.scheme() or "").lower()
    if scheme == "data":
        return True
    if scheme == "about":
        return url.toString().strip().lower() == "about:blank"
    return False


if QT_AVAILABLE and WEBENGINE_AVAILABLE:

    class SandboxPage(QWebEnginePage):
        """Locked-down WebEngine page: no external navigation, popups, or JS dialogs."""

        def acceptNavigationRequest(self, url, nav_type, is_main_frame):  # noqa: N802 - Qt name
            return _is_allowed_url(url)

        def createWindow(self, kind):  # noqa: N802 - Qt name
            return None

        def javaScriptAlert(self, origin, message):  # noqa: N802 - Qt name
            pass

        def javaScriptConfirm(self, origin, message):  # noqa: N802 - Qt name
            return False

        def javaScriptPrompt(self, origin, message, default):  # noqa: N802 - Qt name
            return False, ""


class CanvasDialog(QDialog):
    """Sandboxed live preview dialog for HTML and SVG artifacts."""

    def __init__(self, parent, artifact: Artifact) -> None:
        if not QT_AVAILABLE:
            raise RuntimeError("PySide6 is required to open CanvasDialog")
        super().__init__(parent)
        self.artifact = artifact
        self.document = build_document(artifact)
        self._shut_down = False
        self.en = getattr(getattr(parent, "t", None), "language", "th") == "en"

        self.profile = None
        self.page = None
        self.view = None
        self.fallback_view = None

        self.setWindowTitle(f"{artifact.title} — Fairy Canvas")
        self.setMinimumSize(720, 520)
        self.resize(920, 680)

        colors = getattr(parent, "colors", None)
        if colors is not None:
            try:
                from . import material

                material.style_titlebar(self, colors)
            except Exception:
                pass

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # Header row: title + kind badge + sandbox notice
        header = QHBoxLayout()
        header.setSpacing(8)
        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(2)

        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(8)
        self.title_label = QLabel(artifact.title)
        self.title_label.setObjectName("dialogTitle")
        title_font = self.title_label.font()
        title_font.setPointSize(max(title_font.pointSize() + 2, 12))
        title_font.setBold(True)
        self.title_label.setFont(title_font)

        self.kind_badge = QLabel(artifact.kind.upper())
        self.kind_badge.setObjectName("badge")
        title_row.addWidget(self.title_label)
        title_row.addWidget(self.kind_badge)
        title_row.addStretch(1)

        subtitle_text = (
            "Sandboxed live preview (external network and local files blocked)"
            if self.en
            else "พรีวิวสดแบบแซนด์บ็อกซ์ (บล็อกเครือข่ายภายนอกและไฟล์ในเครื่อง)"
        )
        self.subtitle_label = QLabel(subtitle_text)
        self.subtitle_label.setObjectName("note")
        title_col.addLayout(title_row)
        title_col.addWidget(self.subtitle_label)
        header.addLayout(title_col, 1)
        root.addLayout(header)

        # Action bar
        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.reload_btn = QPushButton("Reload" if self.en else "รีโหลด")
        self.reload_btn.clicked.connect(self.reload_preview)
        self.copy_btn = QPushButton("Copy Code" if self.en else "คัดลอกโค้ด")
        self.copy_btn.clicked.connect(self.copy_code)
        self.save_btn = QPushButton("Save .html" if self.en else "บันทึก .html")
        self.save_btn.clicked.connect(self._on_save_clicked)
        self.status_label = QLabel("")
        self.status_label.setObjectName("note")
        self.close_btn = QPushButton("Close" if self.en else "ปิด")
        self.close_btn.clicked.connect(self.close)

        actions.addWidget(self.reload_btn)
        actions.addWidget(self.copy_btn)
        actions.addWidget(self.save_btn)
        actions.addWidget(self.status_label, 1)
        actions.addWidget(self.close_btn)
        root.addLayout(actions)

        # Preview area
        frame = QFrame(self)
        frame.setFrameShape(QFrame.Shape.StyledPanel)
        frame_layout = QVBoxLayout(frame)
        frame_layout.setContentsMargins(0, 0, 0, 0)
        frame_layout.setSpacing(0)

        if WEBENGINE_AVAILABLE:
            self.profile = QWebEngineProfile(self)
            self.profile.downloadRequested.connect(self._cancel_download)
            self.view = QWebEngineView(frame)
            self.page = SandboxPage(self.profile, self.view)
            self._harden_page(self.page)
            self.view.setPage(self.page)
            frame_layout.addWidget(self.view)
            self.reload_preview()
        else:
            note = QLabel(
                "PySide6 QtWebEngineWidgets is not installed; showing source code."
                if self.en
                else "ยังไม่ได้ติดตั้ง QtWebEngineWidgets จึงแสดงโค้ดต้นฉบับแทน"
            )
            note.setObjectName("note")
            note.setContentsMargins(10, 8, 10, 4)
            self.fallback_view = QPlainTextEdit(frame)
            self.fallback_view.setReadOnly(True)
            self.fallback_view.setPlainText(self.artifact.code)
            frame_layout.addWidget(note)
            frame_layout.addWidget(self.fallback_view, 1)

        root.addWidget(frame, 1)

    @staticmethod
    def _cancel_download(item) -> None:
        item.cancel()

    @staticmethod
    def _deny_permission(permission) -> None:
        permission.deny()

    def _harden_page(self, page) -> None:
        if hasattr(page, "permissionRequested"):
            page.permissionRequested.connect(self._deny_permission)
        settings = page.settings()
        wa = QWebEngineSettings.WebAttribute
        for attr_name in (
            "LocalContentCanAccessRemoteUrls",
            "LocalContentCanAccessFileUrls",
            "PluginsEnabled",
            "AllowRunningInsecureContent",
            "JavascriptCanOpenWindows",
            "JavascriptCanAccessClipboard",
        ):
            attr = getattr(wa, attr_name, None)
            if attr is not None:
                settings.setAttribute(attr, False)

    def reload_preview(self) -> None:
        if self.view is not None and not self._shut_down:
            self.view.setHtml(self.document, QUrl("about:blank"))
            self.status_label.setText("Reloaded" if self.en else "รีโหลดแล้ว")
        elif self.fallback_view is not None:
            self.fallback_view.setPlainText(self.artifact.code)
            self.status_label.setText("Reloaded" if self.en else "รีโหลดแล้ว")

    def copy_code(self) -> str:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self.artifact.code)
        self.status_label.setText("Code copied" if self.en else "คัดลอกโค้ดแล้ว")
        return self.artifact.code

    def _on_save_clicked(self) -> None:
        self.save_html()

    def save_html(self, path: str | Path | None = None) -> Path | None:
        if path is None:
            chosen, _ = QFileDialog.getSaveFileName(
                self,
                "Save HTML" if self.en else "บันทึกไฟล์ .html",
                _safe_filename(self.artifact.title),
                "HTML Files (*.html *.htm)",
            )
            if not chosen:
                return None
            target = Path(chosen)
        else:
            target = Path(path)
        target.write_text(self.document, encoding="utf-8")
        self.status_label.setText(
            f"Saved: {target.name}" if self.en else f"บันทึกแล้ว: {target.name}"
        )
        return target

    def shutdown(self) -> None:
        """Release WebEngine page and profile cleanly (idempotent)."""
        if self._shut_down:
            return
        self._shut_down = True
        if self.view is not None:
            self.view.stop()
            self.view.setPage(None)
        if self.page is not None:
            self.page.deleteLater()
            self.page = None
        if self.profile is not None:
            self.profile.deleteLater()
            self.profile = None

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt name
        self.shutdown()
        super().closeEvent(event)

    def done(self, result: int) -> None:
        self.shutdown()
        super().done(result)
