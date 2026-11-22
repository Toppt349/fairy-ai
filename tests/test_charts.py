import json
import unittest

from PySide6.QtGui import QTextCursor, QTextDocument, QTextFormat
from PySide6.QtWidgets import QApplication

from fairy.appearance import DARK, LIGHT
from fairy.charts import (
    ChartError,
    draw_chart,
    draw_flow,
    number,
    parse_chart,
    parse_flow,
    short,
)
from fairy.persona import DRAWINGS, Persona, drawing_hint, wants_drawing
from fairy.rich_text import show_markdown
from fairy.thai_speech import prepare

BAR = {
    "type": "bar",
    "title": "ยอดขาย",
    "unit": "บาท",
    "labels": ["ม.ค.", "ก.พ.", "มี.ค."],
    "series": [{"name": "2568", "values": [100, 150, 90]}],
}


def block(language, body):
    text = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)
    return f"```{language}\n{text}\n```"


def pictures(document):
    """How many pictures the document holds."""
    count, cursor = 0, QTextCursor(document)
    found = document.find("￼", cursor)
    while not found.isNull():
        count += 1
        found = document.find("￼", found)
    return count


class ParseTests(unittest.TestCase):
    def test_every_kind_and_its_aliases_are_read(self):
        for name, kind in (
            ("bar", "bar"),
            ("column", "bar"),
            ("line", "line"),
            ("area", "area"),
            ("pie", "pie"),
            ("doughnut", "donut"),
        ):
            with self.subTest(name):
                self.assertEqual(parse_chart(json.dumps({**BAR, "type": name})).kind, kind)

    def test_the_shortcut_forms_a_model_may_write_are_accepted(self):
        pie = parse_chart('{"type":"pie","labels":["a","b"],"values":[3,1]}')
        self.assertEqual((pie.labels, pie.series[0][1]), (["a", "b"], [3.0, 1.0]))
        mapping = parse_chart('{"type":"bar","data":{"x":1,"y":2}}')
        self.assertEqual((mapping.labels, mapping.series[0][1]), (["x", "y"], [1.0, 2.0]))
        rows = parse_chart(
            '{"type":"bar","data":[{"label":"a","value":"1,200"},{"name":"b","value":"35%"}]}'
        )
        self.assertEqual((rows.labels, rows.series[0][1]), (["a", "b"], [1200.0, 35.0]))

    def test_numbers_are_checked_and_missing_ones_are_left_out(self):
        chart = parse_chart(
            '{"type":"line","labels":["a","b","c"],"series":[{"name":"s","values":[1,"x",true]}]}'
        )
        self.assertEqual(chart.series[0][1], [1.0, None, None])
        short_series = parse_chart(
            '{"type":"bar","labels":["a","b","c"],"series":[{"values":[1]}]}'
        )
        self.assertEqual(short_series.series[0][1], [1.0, None, None])
        long_series = parse_chart('{"type":"bar","labels":["a"],"series":[{"values":[1,2,3]}]}')
        self.assertEqual(long_series.series[0][1], [1.0])

    def test_blocks_that_cannot_be_drawn_are_refused(self):
        bad = [
            "not json",
            "[1, 2]",
            json.dumps({**BAR, "type": "radar"}),
            json.dumps({**BAR, "labels": []}),
            json.dumps({**BAR, "series": []}),
            json.dumps({**BAR, "series": [{"values": ["a", "b", "c"]}]}),
            json.dumps(
                {**BAR, "labels": [str(i) for i in range(41)], "series": [{"values": [1] * 41}]}
            ),
            json.dumps({**BAR, "series": [{"values": [1, 2, 3]}] * 7}),
            json.dumps({"type": "pie", "labels": ["a", "b"], "values": [-1, 0]}),
            '{"type":"bar","labels":["a"],"series":[{"values":[1e999]}]}',
        ]
        for text in bad:
            with self.subTest(text[:50]):
                with self.assertRaises(ChartError):
                    parse_chart(text)

    def test_a_pie_keeps_the_biggest_slices_and_groups_the_rest(self):
        labels = [f"s{i}" for i in range(14)]
        pie = parse_chart(
            json.dumps({"type": "pie", "labels": labels, "values": list(range(1, 15))})
        )
        self.assertEqual(len(pie.labels), 10)
        self.assertEqual(pie.labels[0], "s13")
        self.assertEqual(pie.labels[-1], "อื่น ๆ")
        self.assertEqual(sum(pie.series[0][1]), sum(range(1, 15)))

    def test_a_chart_can_be_told_in_words(self):
        words = parse_chart(json.dumps(BAR)).summary()
        self.assertIn("กราฟแท่ง: ยอดขาย", words)
        self.assertIn("(บาท)", words)
        self.assertIn("ม.ค. 100", words)
        self.assertIn("ก.พ. 150", words)

    def test_number_formats(self):
        self.assertEqual(
            (number(1234567), number(0.5), number(12.0), number(0.126)),
            ("1,234,567", "0.5", "12", "0.13"),
        )
        self.assertEqual(
            (short(950), short(12000), short(1500000), short(-2500)),
            ("950", "12k", "1.5M", "-2.5k"),
        )


class RealModelSlipTests(unittest.TestCase):
    """Shapes a real small model (gemma-3-4b-it) actually wrote instead of the one it was told."""

    def test_a_pie_written_as_one_series_per_slice_is_read(self):
        text = '{"type":"pie","title":"เวลา","series":[{"name":"นอน","values":[8]},{"name":"ทำงาน","values":[9]}]}'
        chart = parse_chart(text)
        self.assertEqual(
            (chart.labels, chart.series[0][1]), (["ทำงาน", "นอน"], [9.0, 8.0])
        )  # Biggest first

    def test_labels_with_matching_one_number_series_are_read_as_a_single_series(self):
        chart = parse_chart(
            '{"type":"bar","labels":["a","b"],"series":[{"name":"a","value":3},{"name":"b","value":"4"}]}'
        )
        self.assertEqual((chart.labels, chart.series[0][1]), (["a", "b"], [3.0, 4.0]))

    def test_rows_under_other_names_and_other_keys_are_read(self):
        for key in ("data", "items", "slices", "rows", "points"):
            with self.subTest(key):
                chart = parse_chart(
                    json.dumps(
                        {
                            "type": "bar",
                            key: [{"name": "a", "amount": "1,200"}, {"category": "b", "y": 3}],
                        }
                    )
                )
                self.assertEqual(chart.series[0][1], [1200.0, 3.0])
                self.assertEqual(chart.labels, ["a", "b"])

    def test_a_flow_written_as_a_numbered_list_with_links_is_read_as_steps_in_order(self):
        flow = parse_flow(
            "1. ดาวน์โหลด LM Studio: [https://lmstudio.ai/](https://lmstudio.ai/)\n"
            "2. ติดตั้งโปรแกรมบน Windows ตามคำแนะนำบนหน้าจอให้เรียบร้อยทุกขั้นตอน\n"
            "- เปิดโปรแกรม\n"
        )
        self.assertEqual(len(flow.nodes), 3)
        self.assertEqual(flow.edges, [(0, 1), (1, 2)])
        self.assertNotIn("https", flow.nodes[0])
        self.assertNotRegex(flow.nodes[0], r"^\d")
        self.assertLessEqual(max(len(n) for n in flow.nodes), 38)
        with self.assertRaises(ChartError):
            parse_flow("\n".join(f"ขั้น {i}" for i in range(20)))
        with self.assertRaises(ChartError):
            parse_flow("ขั้นเดียว")


class HintTests(unittest.TestCase):
    def test_a_reminder_is_added_only_when_the_words_ask_for_a_chart_or_a_diagram(self):
        self.assertIn("```chart", drawing_hint("ทำกราฟยอดขายให้หน่อย"))
        self.assertIn("```chart", drawing_hint("draw a bar chart"))
        self.assertIn("```flow", drawing_hint("ขอแผนผังขั้นตอนติดตั้ง"))
        for plain in ("สวัสดีค่ะ", "เปรียบเทียบสองโมเดลแบบตาราง", "อธิบายขั้นตอนติดตั้ง", "", None):
            with self.subTest(plain):
                self.assertEqual(drawing_hint(plain), "")


class DrawTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def painted(self, image):
        """Whether anything but the transparent background was drawn."""
        return any(
            image.pixelColor(x, y).alpha()
            for x in range(0, image.width(), 7)
            for y in range(0, image.height(), 7)
        )

    def test_each_kind_draws_in_both_themes_at_the_asked_size_and_density(self):
        for kind in ("bar", "line", "area", "pie", "donut"):
            for colors in (DARK, LIGHT):
                with self.subTest(kind, colors=colors.text):
                    chart = parse_chart(json.dumps({**BAR, "type": kind}))
                    image = draw_chart(chart, colors, 600, 1.5)
                    self.assertEqual(image.devicePixelRatio(), 1.5)
                    self.assertEqual(image.width(), 900)
                    self.assertTrue(self.painted(image))

    def test_awkward_data_does_not_break_the_drawing(self):
        cases = [
            {**BAR, "series": [{"values": [0, 0, 0]}]},  # Everything zero
            {**BAR, "series": [{"values": [5, 5, 5]}], "type": "line"},  # A flat line
            {**BAR, "series": [{"values": [-5, 3, -1]}]},  # Below zero
            {**BAR, "series": [{"values": [1e9, 2e9, 5e8]}]},  # Huge
            {**BAR, "labels": ["x"], "series": [{"values": [7]}]},  # One point
            {
                **BAR,
                "labels": [f"ป้ายกำกับยาวมากหมายเลข {i}" for i in range(40)],
                "series": [{"values": list(range(40))}],
            },
            {**BAR, "series": [{"name": f"s{i}", "values": [i, 2, 3]} for i in range(6)]},
            {**BAR, "title": "", "unit": ""},
        ]
        for spec in cases:
            for width in (280, 640):
                with self.subTest(json.dumps(spec, ensure_ascii=False)[:60], width=width):
                    image = draw_chart(parse_chart(json.dumps(spec)), DARK, width, 1.0)
                    self.assertEqual(image.width(), width)
                    self.assertTrue(self.painted(image))

    def test_flow_lines_become_steps_that_can_share_names_and_loops_do_not_hang(self):
        flow = parse_flow("A -> B -> C\nB -> D -> C\nflowchart LR\n→ E")
        self.assertEqual(flow.nodes, ["A", "B", "C", "D", "E"][: len(flow.nodes)])
        self.assertIn((0, 1), flow.edges)
        self.assertIn("A → B", flow.summary())
        loop = parse_flow("A -> B\nB -> C\nC -> A")
        for width in (280, 640):
            self.assertTrue(self.painted(draw_flow(loop, LIGHT, width, 1.0)))
        long = parse_flow(" -> ".join(f"ขั้น {i}" for i in range(10)))
        tall = draw_flow(long, DARK, 640, 1.0)
        wide = draw_flow(parse_flow("A -> B -> C"), DARK, 640, 1.0)
        self.assertGreater(tall.height(), wide.height())  # A long chain goes down the page

    def test_a_flow_needs_arrows_and_stays_small(self):
        for text in ("", "just words", "A", "A -> A"):
            with self.subTest(text):
                with self.assertRaises(ChartError):
                    parse_flow(text)
        with self.assertRaises(ChartError):
            parse_flow(" -> ".join(str(i) for i in range(17)))


class InReplyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def show(self, content, streaming=False, width=600):
        document = QTextDocument()
        notes = show_markdown(document, content, DARK, width, streaming, 1.0)
        return document, notes

    def test_blocks_next_to_each_other_each_become_their_own_picture_in_order(self):
        content = f"สรุป\n\n{block('chart', BAR)}\n\n{block('chart', {**BAR, 'type': 'line'})}\n\n{block('flow', 'A -> B')}\n\nจบ"
        document, notes = self.show(content)
        self.assertEqual(pictures(document), 3)
        self.assertEqual(len(notes), 3)
        self.assertTrue(notes[0].startswith("กราฟแท่ง"))
        self.assertTrue(notes[1].startswith("กราฟเส้น"))
        self.assertTrue(notes[2].startswith("แผนผังขั้นตอน"))
        text = document.toPlainText()
        self.assertIn("สรุป", text)
        self.assertTrue(text.rstrip().endswith("จบ"))
        self.assertNotIn('"type"', text)  # The JSON is not shown

    def test_a_block_that_cannot_be_read_stays_as_code_and_other_code_is_left_alone(self):
        content = f"{block('chart', 'not json')}\n\n{block('python', 'print(1)')}\n"
        document, notes = self.show(content)
        self.assertEqual((pictures(document), notes), (0, []))
        self.assertIn("not json", document.toPlainText())
        self.assertIn("print(1)", document.toPlainText())

    def test_while_a_reply_is_arriving_an_unfinished_block_shows_a_waiting_note(self):
        partial = '```chart\n{"type":"bar","title":"ยอด","labels":["a","b"],"series":[{"values":[1,'
        document, notes = self.show("ก่อนหน้า\n\n" + partial, streaming=True)
        self.assertEqual((pictures(document), notes), (0, []))
        self.assertIn("กำลังวาดภาพ", document.toPlainText())
        self.assertNotIn('"type"', document.toPlainText())
        done, notes = self.show("ก่อนหน้า\n\n" + block("chart", BAR), streaming=True)
        self.assertEqual((pictures(done), len(notes)), (1, 1))

    def test_an_unfinished_flow_is_drawn_as_far_as_it_goes(self):
        document, notes = self.show("```flow\nA -> B\nB -> C ->", streaming=True)
        self.assertEqual(pictures(document), 1)
        self.assertIn("B → C", notes[0])

    def test_thai_word_breaks_never_reach_the_data(self):
        content = block("chart", {**BAR, "title": "ยอดขายประจำเดือนของร้านค้า"})
        document, notes = self.show(content + "\n\nข้อความภาษาไทยที่ยาวพอสมควรเพื่อทดสอบ")
        self.assertIn("ยอดขายประจำเดือนของร้านค้า", notes[0])
        self.assertNotIn("​", notes[0])

    def test_call_out_quotes_become_boxes_with_a_label_in_both_forms(self):
        content = "> [!TIP]\n> กดปุ่มพูดได้เลย\n\n> [!WARNING] ตรวจให้ดีก่อน\n\n> คำพูดธรรมดา\n"
        document, _ = self.show(content)
        text = document.toPlainText().replace("\u200b", "")
        self.assertIn("เคล็ดลับ", text)
        self.assertIn("ระวัง", text)
        self.assertIn("กดปุ่มพูดได้เลย", text)
        self.assertNotIn("[!", text)
        self.assertIn("คำพูดธรรมดา", text)
        boxes = []
        block_ = document.begin()
        while block_.isValid():
            fmt = block_.blockFormat()
            if fmt.hasProperty(QTextFormat.Property.BlockQuoteLevel):
                boxes.append((block_.text(), fmt.background().style().value))
            block_ = block_.next()
        self.assertEqual(len(boxes), 3)
        self.assertTrue(all(style != 0 for _, style in boxes))

    def test_a_message_keeps_its_drawings_redraws_them_for_a_new_width_and_copies_them_as_words(
        self,
    ):
        from fairy.widgets import RenderedMessage

        class Host(RenderedMessage):
            colors = DARK

            def window(self):
                return self

        view = Host()
        self.addCleanup(view.deleteLater)
        view.resize(400, 300)
        view.show()
        view.display("ตาราง\n\n" + block("chart", BAR) + "\n\nจบ", markdown=True)
        self.assertEqual(pictures(view.document()), 1)
        self.assertEqual(len(view.drawings), 1)
        first = view.shown[3]
        self.assertEqual(first, view.drawing_width())
        view.resize(300, 300)
        QApplication.processEvents()
        self.assertEqual(view.shown[3], view.drawing_width())
        self.assertNotEqual(view.shown[3], first)
        self.assertEqual(pictures(view.document()), 1)  # Redrawn, not doubled
        copied = view.copy_text()
        self.assertIn("กราฟแท่ง: ยอดขาย", copied)
        self.assertNotIn("￼", copied)
        view.display("ข้อความธรรมดา", markdown=True)
        self.assertEqual(view.drawings, [])


class AskingForDrawingsTests(unittest.TestCase):
    def test_the_guidance_is_given_only_when_a_chart_or_diagram_could_help(self):
        for prompt in (
            "ทำกราฟยอดขายให้หน่อย",
            "ขอแผนภูมิวงกลม",
            "draw a chart of this",
            "เปรียบเทียบ 3 โมเดล",
            "ขั้นตอนติดตั้งเป็นแผนผัง",
        ):
            with self.subTest(prompt):
                self.assertTrue(wants_drawing(prompt))
        for prompt in ("สวัสดีค่ะ", "วันนี้อากาศเป็นไงบ้าง", "", None):
            with self.subTest(prompt):
                self.assertFalse(wants_drawing(prompt))
        self.assertNotIn("```chart", Persona().instructions())  # Not sent with every message
        for word in ("```chart", "```flow", "ห้ามแต่งหรือเดาตัวเลข", "ห้ามทำเป็นตารางข้อความ"):
            self.assertIn(word, DRAWINGS)

    def test_a_chart_block_and_a_call_out_mark_are_not_read_aloud(self):
        spoken = prepare(
            "ดูกราฟนี้ค่ะ\n\n```chart\n"
            + json.dumps(BAR, ensure_ascii=False)
            + "\n```\n\n> [!TIP] กดปุ่มพูด"
        )
        self.assertNotIn("type", spoken)
        self.assertNotIn("TIP", spoken)
        self.assertIn("กดปุ่มพูด", spoken)


if __name__ == "__main__":
    unittest.main()
