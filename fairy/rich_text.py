"""Makes a chat reply look finished: tables with a tinted header and soft lines, code blocks and inline
code on a card, quotes with a bar, headings with room above, and an easy line height for Thai.

Qt turns Markdown into a document, but with plain defaults (black table borders, tiny code, no spacing).
`polish` restyles that document in place with the app's palette, so it works in both themes.
"""

from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QTextBlockFormat,
    QTextCharFormat,
    QTextCursor,
    QTextFormat,
    QTextFrameFormat,
    QTextLength,
    QTextTableCellFormat,
)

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
            fmt.setTopMargin(0 if first else (14 if level else 0))
            fmt.setBottomMargin(6 if level else (3 if listed else 9))
            if quoted:
                fmt.setBackground(tint(colors.accent, 0.07))
                fmt.setLeftMargin(18)
                fmt.setTopMargin(6)
                fmt.setBottomMargin(10)
            cursor.setBlockFormat(fmt)
            if level or quoted:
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
