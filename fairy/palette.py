"""Command Palette (Ctrl+K) for fast keyboard navigation across commands, pages, and chats."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from PySide6.QtCore import QEvent, QObject, QSize, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import appearance, icons


@dataclass(frozen=True)
class PaletteItem:
    """One selectable entry in the Command Palette."""

    category: str
    title: str
    subtitle: str
    glyph: str
    handler: Callable[[], None]
    keywords: str = ""


def filter_items(items: Sequence[PaletteItem], query: str) -> list[PaletteItem]:
    """Filter and rank palette items by case-insensitive substring/token match.

    Prefix matches on title/category/subtitle/keywords are ranked ahead of mid-string matches.
    Pure Python (no Qt calls).
    """
    q = query.strip().lower()
    if not q:
        return list(items)
    tokens = [tok for tok in q.split() if tok]
    if not tokens:
        return list(items)

    scored: list[tuple[int, int, PaletteItem]] = []
    for index, item in enumerate(items):
        title = item.title.lower()
        subtitle = item.subtitle.lower()
        category = item.category.lower()
        keywords = item.keywords.lower()
        haystack = f"{title} {subtitle} {category} {keywords}"

        if not all(tok in haystack for tok in tokens):
            continue

        title_words = title.split()
        kw_words = keywords.split()
        if title.startswith(q):
            rank = 0
        elif any(w.startswith(q) for w in title_words) or (
            len(tokens) > 1
            and all(any(w.startswith(tok) for w in title_words) for tok in tokens)
        ):
            rank = 1
        elif (
            category.startswith(q)
            or subtitle.startswith(q)
            or any(w.startswith(q) for w in kw_words)
        ):
            rank = 2
        elif q in title:
            rank = 3
        elif q in haystack:
            rank = 4
        else:
            rank = 5

        scored.append((rank, index, item))

    scored.sort(key=lambda entry: (entry[0], entry[1]))
    return [entry[2] for entry in scored]


def _safe_icon(glyph: str, color: str, size: int = 18, dpr: float = 1.0):
    try:
        icons._path(glyph)
    except KeyError:
        glyph = "spark"
    return icons.icon(glyph, color, size, dpr)


class CommandPalette(QDialog):
    """Sleek modal Command Palette with live filtering and full keyboard navigation."""

    def __init__(
        self,
        parent: QWidget | None,
        items: Sequence[PaletteItem],
        *,
        language: str | None = None,
        colors: appearance.Palette | None = None,
    ) -> None:
        super().__init__(parent)
        self._all_items: list[PaletteItem] = list(items)
        self._filtered: list[PaletteItem] = []
        self._triggered = False

        if language is None:
            lang = getattr(getattr(parent, "t", None), "language", "th")
        else:
            lang = language
        self.en = str(lang).lower().startswith("en")

        if colors is None:
            self.colors: appearance.Palette = getattr(parent, "colors", appearance.DARK)
        else:
            self.colors = colors
        self._dpr = parent.devicePixelRatioF() if parent is not None else 1.0

        self.setModal(True)
        self.setWindowTitle("Command Palette" if self.en else "คำสั่งด่วน")
        self.setMinimumSize(520, 420)
        self.resize(560, 460)
        self.setObjectName("commandPalette")

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 14)
        root.setSpacing(10)

        self.search_input = QLineEdit(self)
        self.search_input.setObjectName("paletteSearch")
        placeholder = (
            "Search commands, pages, or chats…"
            if self.en
            else "ค้นหาคำสั่ง หน้า หรือแชต…"
        )
        self.search_input.setPlaceholderText(placeholder)
        self.search_input.setAccessibleName(placeholder)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._refresh_list)
        self.search_input.installEventFilter(self)
        root.addWidget(self.search_input)

        self.results_list = QListWidget(self)
        self.results_list.setObjectName("paletteResults")
        self.results_list.setFrameShape(QFrame.Shape.NoFrame)
        self.results_list.setIconSize(QSize(18, 18))
        self.results_list.setSpacing(2)
        self.results_list.setUniformItemSizes(False)
        self.results_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.results_list.itemClicked.connect(self._activate_item)
        self.results_list.itemActivated.connect(self._activate_item)
        root.addWidget(self.results_list, 1)

        self.empty_label = QLabel(
            "No matching commands" if self.en else "ไม่พบคำสั่งที่ตรงกัน", self
        )
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setObjectName("paletteEmpty")
        self.empty_label.hide()
        root.addWidget(self.empty_label)

        hint_text = (
            "↑↓ Navigate  ·  Enter Run  ·  Esc Close"
            if self.en
            else "↑↓ เลือก  ·  Enter เปิดใช้  ·  Esc ปิด"
        )
        self.hint_label = QLabel(hint_text, self)
        self.hint_label.setObjectName("paletteHint")
        root.addWidget(self.hint_label)

        self._apply_style()
        self._refresh_list("")
        self.search_input.setFocus()

    def _apply_style(self) -> None:
        c = self.colors
        self.setStyleSheet(
            f"""
            QDialog#commandPalette {{
                background: {c.shell};
                color: {c.text};
            }}
            QLineEdit#paletteSearch {{
                background: {c.surface};
                color: {c.text};
                border: 1px solid {c.line};
                border-radius: 10px;
                padding: 10px 14px;
                font-size: 14px;
            }}
            QLineEdit#paletteSearch:focus {{
                border: 1px solid {c.accent};
            }}
            QListWidget#paletteResults {{
                background: {c.surface};
                color: {c.text};
                border: 1px solid {c.line};
                border-radius: 10px;
                padding: 4px;
                outline: none;
            }}
            QListWidget#paletteResults::item {{
                padding: 8px 10px;
                border-radius: 8px;
                color: {c.text};
            }}
            QListWidget#paletteResults::item:hover {{
                background: {c.hover};
            }}
            QListWidget#paletteResults::item:selected {{
                background: {appearance.rgba(c.accent, 0.22)};
                color: {c.text};
            }}
            QLabel#paletteEmpty {{
                color: {c.muted};
                padding: 16px;
                font-size: 13px;
            }}
            QLabel#paletteHint {{
                color: {c.muted};
                font-size: 12px;
                padding: 0 4px;
            }}
            """
        )

    def _refresh_list(self, query: str) -> None:
        self._filtered = filter_items(self._all_items, query)
        self.results_list.clear()
        for item in self._filtered:
            header = f"{item.title}  ·  {item.category}" if item.category else item.title
            text = f"{header}\n{item.subtitle}" if item.subtitle else header
            row = QListWidgetItem(
                _safe_icon(item.glyph, self.colors.accent, 18, self._dpr),
                text,
            )
            row.setData(Qt.ItemDataRole.UserRole, item)
            self.results_list.addItem(row)

        has_rows = self.results_list.count() > 0
        self.results_list.setVisible(has_rows)
        self.empty_label.setVisible(not has_rows)
        if has_rows:
            self.results_list.setCurrentRow(0)

    def _move_selection(self, delta: int) -> None:
        count = self.results_list.count()
        if count <= 0:
            return
        current = self.results_list.currentRow()
        if current < 0:
            nxt = 0
        else:
            nxt = max(0, min(count - 1, current + delta))
        self.results_list.setCurrentRow(nxt)

    def _trigger_current(self) -> None:
        item = self.results_list.currentItem()
        if item is not None:
            self._activate_item(item)

    def _activate_item(self, list_item: QListWidgetItem) -> None:
        if self._triggered:
            return
        palette_item = list_item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(palette_item, PaletteItem):
            return
        self._triggered = True
        self.accept()
        palette_item.handler()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.search_input and event.type() == QEvent.Type.KeyPress:
            key_event = event
            if isinstance(key_event, QKeyEvent):
                key = key_event.key()
                if key == Qt.Key.Key_Down:
                    self._move_selection(1)
                    return True
                if key == Qt.Key.Key_Up:
                    self._move_selection(-1)
                    return True
                if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    self._trigger_current()
                    return True
                if key == Qt.Key.Key_Escape:
                    self.reject()
                    return True
        return super().eventFilter(watched, event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key == Qt.Key.Key_Down:
            self._move_selection(1)
            self.search_input.setFocus()
            return
        if key == Qt.Key.Key_Up:
            self._move_selection(-1)
            self.search_input.setFocus()
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._trigger_current()
            return
        if key == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)
