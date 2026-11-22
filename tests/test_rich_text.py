import unittest

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QTextCursor, QTextDocument, QTextFormat
from PySide6.QtWidgets import QApplication

from fairy.appearance import DARK, LIGHT
from fairy.rich_text import in_code, polish, tables
from fairy.thai_speech import prepare

TABLE = """ต่อไปนี้คือการเปรียบเทียบ

| โมเดล | ขนาด | หมายเหตุ |
|---|---|---|
| gemma | 4B | ใช้ทั่วไป |
| qwen | 8B | เขียนโค้ดดี |
| llama | 70B | หนักเครื่อง |
"""

MIXED = """# หัวข้อใหญ่

ข้อความที่มี `code` อยู่ข้างใน

> คำโปรย

- ข้อหนึ่ง
- ข้อสอง

```python
print(1)
```
"""


def document(text):
    document = QTextDocument()
    features = QTextDocument.MarkdownFeature
    document.setMarkdown(text, features.MarkdownDialectGitHub | features.MarkdownNoHTML)
    return document


class PolishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_a_table_gets_soft_lines_padding_a_tinted_bold_header_and_stripes(self):
        doc = document(TABLE)
        polish(doc, DARK)
        (table,) = tables(doc)
        fmt = table.format()
        self.assertEqual((table.rows(), table.columns()), (4, 3))
        self.assertEqual(QColor(fmt.borderBrush().color()).name(), QColor(DARK.line).name())
        self.assertEqual(fmt.cellPadding(), 8)
        self.assertTrue(fmt.borderCollapse())
        self.assertEqual(fmt.headerRowCount(), 1)
        header = table.cellAt(0, 0).format().background().color()
        self.assertEqual(QColor(header).name(), QColor(DARK.accent).name())
        self.assertLess(header.alphaF(), 0.3)
        self.assertGreater(header.alphaF(), 0.05)
        cursor = table.cellAt(0, 1).firstCursorPosition()
        cursor.movePosition(QTextCursor.MoveOperation.Right)
        self.assertGreaterEqual(cursor.charFormat().fontWeight(), QFont.Weight.DemiBold)
        stripes = [table.cellAt(row, 0).format().background().style() for row in (1, 2, 3)]
        self.assertEqual(
            stripes[0], Qt.BrushStyle.NoBrush
        )  # The first data row is plain; the next is tinted
        self.assertNotEqual(stripes[1], Qt.BrushStyle.NoBrush)

    def test_a_table_is_found_and_styled_once_even_after_the_text_is_set_again(self):
        doc = document(TABLE + "\n\nและอีกตาราง\n\n| a | b |\n|---|---|\n| 1 | 2 |\n")
        self.assertEqual(len(tables(doc)), 2)
        polish(doc, DARK)
        polish(doc, LIGHT)
        self.assertEqual(len(tables(doc)), 2)
        light = tables(doc)[0].cellAt(0, 0).format().background().color()
        self.assertEqual(QColor(light).name(), QColor(LIGHT.accent).name())

    def test_headings_code_quotes_and_inline_code_are_styled(self):
        doc = document(MIXED)
        polish(doc, DARK)
        blocks = []
        block = doc.begin()
        while block.isValid():
            blocks.append(block)
            block = block.next()
        heading = next(b for b in blocks if b.blockFormat().headingLevel() == 1)
        self.assertGreaterEqual(
            heading.begin().fragment().charFormat().fontWeight(), QFont.Weight.Bold
        )
        self.assertEqual(
            QColor(heading.begin().fragment().charFormat().foreground().color()).name(),
            QColor(DARK.accent).name(),
        )
        code = next(b for b in blocks if in_code(b))
        self.assertNotEqual(code.blockFormat().background().style(), Qt.BrushStyle.NoBrush)
        self.assertEqual(code.begin().fragment().charFormat().fontFamilies()[0], "Cascadia Mono")
        quote = next(
            b for b in blocks if b.blockFormat().hasProperty(QTextFormat.Property.BlockQuoteLevel)
        )
        self.assertNotEqual(quote.blockFormat().background().style(), Qt.BrushStyle.NoBrush)
        inline = next(
            item.fragment()
            for b in blocks
            if "code" in b.text() and not in_code(b)
            for item in b
            if item.fragment().text() == "code"
        )
        self.assertEqual(inline.charFormat().fontFamilies()[0], "Cascadia Mono")
        self.assertNotEqual(inline.charFormat().background().style(), Qt.BrushStyle.NoBrush)

    def test_the_text_and_structure_are_unchanged_by_styling(self):
        plain = document(MIXED).toPlainText()
        doc = document(MIXED)
        polish(doc, LIGHT)
        self.assertEqual(doc.toPlainText(), plain)


class RenderedMessageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_a_message_shows_a_styled_table_and_can_be_displayed_again_without_piling_up(self):
        from fairy.widgets import RenderedMessage

        class Host(RenderedMessage):
            colors = DARK

            def window(self):
                return self

        view = Host()
        self.addCleanup(view.deleteLater)
        view.display(TABLE, markdown=True)
        first = view.height()
        for _ in range(3):
            view.display(TABLE, markdown=True)
        self.assertEqual(len(tables(view.document())), 1)
        self.assertEqual(view.height(), first)
        self.assertEqual(
            QColor(tables(view.document())[0].format().borderBrush().color()).name(),
            QColor(DARK.line).name(),
        )
        with_code = "```py\nx = 1\n```\n"
        view.display(with_code, markdown=True)
        highlighter = view.highlighter
        view.display(with_code + "\nอีกที", markdown=True)
        self.assertIs(view.highlighter, highlighter)  # One highlighter, not one per redraw


class SpeechTests(unittest.TestCase):
    def test_a_table_is_read_as_rows_and_rules_are_not_read(self):
        spoken = prepare("ตารางนี้\n\n| โมเดล | ขนาด |\n|---|:-:|\n| ก | ข |\n\n---\n\nจบ")
        self.assertNotIn("|", spoken)
        self.assertNotIn("---", spoken)
        self.assertNotIn(":-:", spoken)
        self.assertIn("โมเดล, ขนาด.", spoken)
        self.assertIn("ก, ข.", spoken)
        self.assertTrue(spoken.endswith("จบ"))


if __name__ == "__main__":
    unittest.main()
