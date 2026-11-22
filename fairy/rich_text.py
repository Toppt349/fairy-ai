"""Makes a chat reply look finished: tables with a tinted header and soft lines, code blocks and inline
code on a card, quotes with a bar, headings with room above, and an easy line height for Thai. It also draws
the charts and flow diagrams a reply asks for (`charts.py`) and turns [!NOTE]-style quotes into boxes.

Qt turns Markdown into a document, but with plain defaults (black table borders, tiny code, no spacing).
`polish` restyles that document in place with the app's palette, so it works in both themes.
"""

import json
import re
from dataclasses import astuple

from PySide6.QtCore import QUrl
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QTextBlockFormat,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
    QTextFormat,
    QTextFrameFormat,
    QTextImageFormat,
    QTextLength,
    QTextTableCellFormat,
)

from .charts import ChartError, drawing
from .thai_text import word_breaks

CALLOUT_KIND = 0x100041  # A property of our own on the block of a call-out box
CODE_FONTS = ["Cascadia Mono", "Consolas", "Courier New", "Leelawadee UI", "IBM Plex Sans Thai"]
LINE_HEIGHT = 100.0  # Percent: Thai fonts already carry tall natural line spacing
HEADING_SIZE = {1: 1.45, 2: 1.28, 3: 1.14}  # Times the body size; deeper levels stay at body size


def tint(color: str, alpha: float) -> QColor:
    result = QColor(color)
    result.setAlphaF(alpha)
    return result


def in_code(block) -> bool:
    return block.blockFormat().hasProperty(QTextFormat.Property.BlockCodeFence)


def tables(document):
    """Every table of the document, once each (cells hold blocks, so go through the blocks)."""
    seen, found = set(), []
    block = document.begin()
    while block.isValid():
        table = QTextCursor(block).currentTable()
        if table is not None and (key := table.firstPosition()) not in seen:
            seen.add(key)
            found.append(table)
        block = block.next()
    return found


def style_tables(document, colors) -> None:
    for table in tables(document):
        fmt = table.format()
        fmt.setBorder(1)
        fmt.setBorderStyle(QTextFrameFormat.BorderStyle.BorderStyle_Solid)
        fmt.setBorderBrush(QBrush(tint(colors.line, 1.0)))
        fmt.setBorderCollapse(True)
        fmt.setCellPadding(8)
        fmt.setCellSpacing(0)
        fmt.setHeaderRowCount(1)
        fmt.setWidth(QTextLength(QTextLength.Type.PercentageLength, 100))
        fmt.setTopMargin(6)
        fmt.setBottomMargin(10)
        table.setFormat(fmt)
        for row in range(table.rows()):
            for column in range(table.columns()):
                cell = table.cellAt(row, column)
                cell_format = QTextTableCellFormat(cell.format().toTableCellFormat())
                if row == 0:
                    cell_format.setBackground(tint(colors.accent, 0.16))
                elif row % 2 == 0:
                    cell_format.setBackground(tint(colors.text, 0.045))
                cell.setFormat(cell_format)
                if row == 0:
                    cursor = cell.firstCursorPosition()
                    cursor.setPosition(
                        cell.lastCursorPosition().position(), QTextCursor.MoveMode.KeepAnchor
                    )
                    bold = QTextCharFormat()
                    bold.setFontWeight(QFont.Weight.DemiBold)
                    bold.setForeground(QColor(colors.text))
                    cursor.mergeCharFormat(bold)


def code_format(pixel: int) -> QTextCharFormat:
    char = QTextCharFormat()
    char.setFontFamilies(CODE_FONTS)
    char.setFontStyleHint(QFont.StyleHint.Monospace)
    # Qt's Markdown import gives code a point size, which wins over a pixel size, so set the point size.
    char.setFontPointSize(max(8.0, pixel * 0.9 * 0.75))
    return char


def style_blocks(document, colors, pixel) -> None:
    dark = QColor(colors.text).lightness() > 128
    cursor = QTextCursor(document)
    cursor.beginEditBlock()
    first = True
    block = document.begin()
    while block.isValid():
        cursor.setPosition(block.position())
        fmt = QTextBlockFormat(block.blockFormat())
        in_table = QTextCursor(block).currentTable() is not None
        level = fmt.headingLevel()
        if in_code(block):
            fmt.setBackground(tint("#000000", 0.30) if dark else tint(colors.accent, 0.09))
            fmt.setLeftMargin(14)
            fmt.setRightMargin(14)
            fmt.setLineHeight(128.0, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
            before, after = block.previous(), block.next()
            fmt.setTopMargin(0 if before.isValid() and in_code(before) else 8)
            fmt.setBottomMargin(0 if after.isValid() and in_code(after) else 12)
            cursor.setBlockFormat(fmt)
            char = code_format(pixel)
            cursor.setPosition(block.position())
            cursor.setPosition(
                block.position() + max(block.length() - 1, 0), QTextCursor.MoveMode.KeepAnchor
            )
            cursor.mergeCharFormat(char)
        elif in_table:
            fmt.setLineHeight(132.0, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
            cursor.setBlockFormat(fmt)
        else:
            fmt.setLineHeight(
                LINE_HEIGHT, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value
            )
            listed = QTextCursor(block).currentList() is not None
            quoted = fmt.hasProperty(QTextFormat.Property.BlockQuoteLevel)
            boxed = fmt.hasProperty(CALLOUT_KIND)
            fmt.setTopMargin(0 if first else (14 if level else 0))
            fmt.setBottomMargin(6 if level else (3 if listed else 9))
            if quoted:
                if not boxed:
                    fmt.setBackground(tint(colors.accent, 0.07))
                fmt.setLeftMargin(18)
                fmt.setTopMargin(6)
                fmt.setBottomMargin(10)
            cursor.setBlockFormat(fmt)
            if level or (quoted and not boxed):
                char = QTextCharFormat()
                if level:
                    char.setFontWeight(QFont.Weight.Bold)
                    size = HEADING_SIZE.get(level, 1.0)
                    char.setProperty(QTextFormat.Property.FontPixelSize, round(pixel * size))
                    if level <= 2:
                        char.setForeground(QColor(colors.accent))
                else:
                    char.setForeground(QColor(colors.muted))
                cursor.setPosition(block.position())
                cursor.setPosition(
                    block.position() + max(block.length() - 1, 0), QTextCursor.MoveMode.KeepAnchor
                )
                cursor.mergeCharFormat(char)
        first = False
        block = block.next()
    cursor.endEditBlock()


def style_inline_code(document, colors, pixel) -> None:
    """Words in `backticks`: monospace on a soft chip, not the tiny default."""
    cursor = QTextCursor(document)
    block = document.begin()
    while block.isValid():
        if not in_code(block):
            spans = [
                (fragment.position(), fragment.length())
                for fragment in (item.fragment() for item in block)
                if fragment.isValid() and fragment.charFormat().fontFixedPitch()
            ]
            for start, length in spans:
                char = code_format(pixel)
                char.setBackground(tint(colors.accent, 0.14))
                char.setForeground(QColor(colors.text))
                cursor.setPosition(start)
                cursor.setPosition(start + length, QTextCursor.MoveMode.KeepAnchor)
                cursor.mergeCharFormat(char)
        block = block.next()


def polish(document, colors, pixel=15) -> None:
    """Restyle a document made from Markdown (`pixel` is the body text size). Call after `setMarkdown`."""
    style_tables(document, colors)
    style_blocks(document, colors, pixel)
    style_inline_code(document, colors, pixel)


# -- drawings and call-out boxes ------------------------------------------------------------------

CALLOUT = re.compile(r"^\s*\[!(NOTE|TIP|WARNING|IMPORTANT|CAUTION)\][\s ]*", re.I)
CALLOUTS = {
    "NOTE": ("ℹ️", "หมายเหตุ"),
    "TIP": ("💡", "เคล็ดลับ"),
    "WARNING": ("⚠️", "ระวัง"),
    "IMPORTANT": ("❗", "สำคัญ"),
    "CAUTION": ("⛔", "อันตราย"),
}


def callout_color(kind, colors) -> str:
    dark = QColor(colors.text).lightness() > 128
    return {
        "NOTE": colors.accent,
        "TIP": "#3FB67A" if dark else "#1F8A5B",
        "WARNING": "#F5B454" if dark else "#B7791F",
        "IMPORTANT": colors.violet,
        "CAUTION": colors.danger,
    }[kind]


FENCE = re.compile(
    r"(?ms)^[ ]{0,3}(?P<fence>`{3,}|~{3,})[ \t]*(?P<language>chart|flow|deck)[ \t]*\n"
    r"(?P<body>.*?)(?:^[ ]{0,3}(?P=fence)[ \t]*$|\Z)"
)


def deck_sheet(body: str, width: int, ratio: float):
    """The contact sheet of a saved presentation, for a ```deck block that names it."""
    from . import deck_store

    try:
        deck_id = str(json.loads(body)["id"])
    except (ValueError, KeyError, TypeError) as error:
        raise ChartError("not a deck") from error
    image = deck_store.sheet_image(deck_id, min(width, 640), ratio)
    if image is None:
        raise ChartError("the presentation is gone")
    return image, "งานนำเสนอ (ภาพรวมทุกสไลด์)"


def place_drawings(content, colors, width, streaming, ratio):
    """Swap each ```chart / ```flow block of `content` for a marker line; returns (text, pictures).

    A block that cannot be read stays a code block, so the user sees what the model wrote. While the
    reply is still arriving, such a block (usually just not finished) becomes a short "drawing..." line.
    """
    theme, pictures = astuple(colors), {}

    def swap(found):
        body = found.group("body")
        try:
            if found.group("language") == "deck":
                image, summary = deck_sheet(body, width, ratio)
            else:
                image, summary = drawing(found.group("language"), body, theme, width, ratio)
        except ChartError:
            if not streaming:
                return found.group(0)
            image = summary = None
        token = f"FAIRYDRAWING{len(pictures)}X"
        pictures[token] = (image, summary)
        return f"\n\n{token}\n\n"

    return FENCE.sub(swap, content), pictures


def put_drawings(document, colors, pictures) -> list[str]:
    """Replace each marker line by its picture (or a waiting note); returns each picture in words."""
    summaries = []
    for token, (image, summary) in pictures.items():
        cursor = document.find(token)
        if cursor.isNull():
            continue
        cursor.removeSelectedText()
        if image is None:
            wait = QTextCharFormat()
            wait.setForeground(QColor(colors.muted))
            wait.setFontItalic(True)
            cursor.insertText("กำลังวาดภาพ…", wait)
            continue
        name = f"fairy-drawing:{token}:{id(image)}"
        document.addResource(QTextDocument.ResourceType.ImageResource, QUrl(name), image)
        fmt = QTextImageFormat()
        fmt.setName(name)
        fmt.setWidth(image.width() / image.devicePixelRatio())
        fmt.setHeight(image.height() / image.devicePixelRatio())
        cursor.insertImage(fmt)
        summaries.append(summary)
    return summaries


def style_callouts(document, colors) -> None:
    """A quote that starts with [!NOTE], [!TIP], [!WARNING], [!IMPORTANT] or [!CAUTION] becomes a box."""
    cursor = QTextCursor(document)
    block = document.begin()
    while block.isValid():
        found = (
            CALLOUT.match(block.text())
            if block.blockFormat().hasProperty(QTextFormat.Property.BlockQuoteLevel)
            else None
        )
        if found:
            kind = found.group(1).upper()
            icon, name = CALLOUTS[kind]
            ink = QColor(callout_color(kind, colors))
            cursor.setPosition(block.position())
            cursor.setPosition(block.position() + found.end(), QTextCursor.MoveMode.KeepAnchor)
            cursor.removeSelectedText()
            label = QTextCharFormat()
            label.setForeground(ink)
            label.setFontWeight(QFont.Weight.Bold)
            cursor.insertText(f"{icon} {name}", label)
            plain = QTextCharFormat()
            plain.setForeground(QColor(colors.text))
            plain.setFontWeight(QFont.Weight.Normal)
            cursor.insertText(" ", plain)
            fmt = QTextBlockFormat(block.blockFormat())
            fmt.setBackground(tint(ink.name(), 0.13))
            fmt.setProperty(CALLOUT_KIND, kind)
            cursor.setBlockFormat(fmt)
        block = block.next()


def show_markdown(
    document, content, colors, width=620, streaming=False, ratio=2.0, pixel=15
) -> list[str]:
    """Fill `document` from Markdown with the finished look; returns each drawing in words."""
    text, pictures = place_drawings(content, colors, width, streaming, ratio)
    features = QTextDocument.MarkdownFeature
    document.setMarkdown(
        word_breaks(text), features.MarkdownDialectGitHub | features.MarkdownNoHTML
    )
    summaries = put_drawings(document, colors, pictures)
    style_callouts(document, colors)
    polish(document, colors, pixel)
    return summaries
