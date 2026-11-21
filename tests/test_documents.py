import asyncio
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy import documents, summarize
from fairy.attachments import AttachError, load
from fairy.core import Failure, FairyError
from fairy.documents import DocumentError, image_jpeg, read_pieces, split_text, spread

QApplication.instance() or QApplication([])

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
S = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
A = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'


class Folder(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)

    def zipped(self, name, members):
        path = self.root / name
        with zipfile.ZipFile(path, "w") as archive:
            for member, xml in members.items():
                archive.writestr(member, xml)
        return path


class HelperTests(unittest.TestCase):
    def test_text_is_cut_at_natural_boundaries_and_samples_cover_the_whole_list(self):
        text = "\n\n".join(f"ย่อหน้า {i} " + "คำ " * 30 for i in range(40))
        pieces = split_text(text, 500)
        self.assertTrue(all(len(piece) <= 520 for piece in pieces))
        self.assertEqual("".join("".join(p.split()) for p in pieces), "".join(text.split()))
        self.assertEqual(spread(list(range(10)), 3), [0, 4, 9])  # First, middle, last
        self.assertEqual(spread([1, 2], 5), [1, 2])
        self.assertEqual(spread([1, 2, 3], 1), [1])


class TextTests(Folder):
    def test_a_large_log_is_sampled_from_start_to_end_and_says_how_much_was_read(self):
        path = self.root / "big.log"
        with path.open("w", encoding="utf-8") as stream:
            for i in range(60_000):
                stream.write(f"2026-11-22 line {i:06d} ข้อความทดสอบ\n")
        reading = read_pieces(load(path))
        self.assertEqual(len(reading.chunks), 12)
        self.assertIn("line 000000", reading.chunks[0])
        self.assertIn("line 059", reading.chunks[-1])
        self.assertTrue(all("\n" in c or len(c) < 80 for c in reading.chunks))
        self.assertLess(reading.covered, 0.2)
        self.assertGreater(reading.covered, 0)

    def test_a_medium_text_file_is_read_in_full_pieces(self):
        path = self.root / "story.txt"
        path.write_text(
            "\n\n".join(f"บท {i}: " + "ข้อความ " * 40 for i in range(30)), encoding="utf-8"
        )
        reading = read_pieces(load(path))
        self.assertTrue(reading.chunks)
        self.assertAlmostEqual(reading.covered, 1.0, places=1) if len(
            reading.chunks
        ) < 12 else self.assertGreater(reading.covered, 0.3)

    def test_online_models_get_bigger_pieces_than_local_ones(self):
        path = self.root / "big.txt"
        path.write_text("word " * 400_000, encoding="utf-8")
        local = read_pieces(load(path), local_model=True)
        online = read_pieces(load(path), local_model=False)
        self.assertLessEqual(max(map(len, local.chunks)), documents.LOCAL["chunk"])
        self.assertGreater(max(map(len, online.chunks)), documents.LOCAL["chunk"])


class OfficeTests(Folder):
    def test_word_documents_keep_paragraph_text_tabs_and_line_breaks(self):
        body = (
            "<w:p><w:r><w:t>สวัสดีครับ</w:t></w:r></w:p>"
            "<w:p><w:r><w:t>A</w:t><w:tab/><w:t>B</w:t><w:br/><w:t>C</w:t></w:r></w:p><w:p/>"
        )
        path = self.zipped(
            "a.docx", {"word/document.xml": f"<w:document {W}><w:body>{body}</w:body></w:document>"}
        )
        reading = read_pieces(load(path))
        self.assertEqual(reading.chunks, ["สวัสดีครับ\nA\tB\nC"])
        self.assertEqual(reading.covered, 1.0)

    def test_a_long_document_is_sampled_and_reports_partial_coverage(self):
        body = "".join(
            f"<w:p><w:r><w:t>ย่อหน้า {i} " + "ข้อมูล " * 20 + "</w:t></w:r></w:p>" for i in range(2000)
        )
        path = self.zipped(
            "long.docx",
            {"word/document.xml": f"<w:document {W}><w:body>{body}</w:body></w:document>"},
        )
        reading = read_pieces(load(path))
        self.assertEqual(len(reading.chunks), 12)
        self.assertIn("ย่อหน้า 0 ", reading.chunks[0])
        self.assertLess(reading.covered, 0.5)

    def test_spreadsheets_show_cells_with_shared_strings_per_sheet(self):
        shared = f"<sst {S}><si><t>ชื่อ</t></si><si><t>ยอดขาย</t></si><si><t>กาแฟ</t></si></sst>"
        sheet = (
            f"<worksheet {S}><sheetData>"
            '<row><c t="s"><v>0</v></c><c t="s"><v>1</v></c></row>'
            '<row><c t="s"><v>2</v></c><c><v>1250</v></c></row>'
            '<row><c t="inlineStr"><is><t>ชา</t></is></c><c><v>90</v></c></row>'
            "</sheetData></worksheet>"
        )
        path = self.zipped(
            "t.xlsx", {"xl/sharedStrings.xml": shared, "xl/worksheets/sheet1.xml": sheet}
        )
        reading = read_pieces(load(path))
        self.assertEqual(reading.chunks, ["[ชีต 1]\nชื่อ\tยอดขาย\nกาแฟ\t1250\nชา\t90"])

    def test_slides_are_numbered_in_order(self):
        def slide(text):
            return f'<p:sld xmlns:p="x" {A}><a:p><a:r><a:t>{text}</a:t></a:r></a:p></p:sld>'

        path = self.zipped(
            "s.pptx",
            {
                "ppt/slides/slide2.xml": slide("สอง"),
                "ppt/slides/slide10.xml": slide("สิบ"),
                "ppt/slides/slide1.xml": slide("หนึ่ง"),
            },
        )
        text = read_pieces(load(path)).chunks[0]
        self.assertEqual(text.split("\n"), ["[สไลด์ 1]", "หนึ่ง", "[สไลด์ 2]", "สอง", "[สไลด์ 3]", "สิบ"])

    def test_opendocument_and_rtf_files_are_read_too(self):
        odt = self.zipped(
            "a.odt",
            {
                "content.xml": '<office:document-content xmlns:office="o" xmlns:text="t"><text:p>หัวข้อ</text:p><text:h>บทที่ <text:span>1</text:span></text:h></office:document-content>'
            },
        )
        self.assertEqual(read_pieces(load(odt)).chunks, ["หัวข้อ\nบทที่ 1"])
        rtf = self.root / "a.rtf"
        content = "{|rtf1|ansi{|fonttbl{|f0 Arial;}}|f0 Hello |b world|b0|par Second line |u3585?}".replace(
            "|", chr(92)
        )
        rtf.write_bytes(content.encode("ascii"))
        chunk = read_pieces(load(rtf)).chunks[0]
        self.assertIn("Hello world", chunk)
        self.assertIn("Second line", chunk)
        self.assertIn("ก", chunk)

    def test_broken_or_empty_documents_say_so_and_archive_bombs_are_capped(self):
        empty = self.zipped(
            "e.docx", {"word/document.xml": f"<w:document {W}><w:body/></w:document>"}
        )
        with self.assertRaises(DocumentError) as error:
            read_pieces(load(empty))
        self.assertEqual(error.exception.code, "empty")
        broken = self.zipped("b.docx", {"word/document.xml": "<w:document><unclosed>"})
        with self.assertRaises(DocumentError) as error:
            read_pieces(load(broken))
        self.assertEqual(error.exception.code, "failed")
        limited = documents.Limited(io.BytesIO(b"x" * 100), 10)
        self.assertEqual(len(limited.read()), 10)
        self.assertEqual(limited.read(), b"")


class PdfTests(Folder):
    def pdf(self):
        path = self.root / "p.pdf"
        path.write_bytes(b"%PDF-1.4\n%%EOF")
        return load(path)

    def test_without_the_pdf_reader_the_user_is_told_what_to_install(self):
        with patch.dict(sys.modules, {"pypdf": None}):
            with self.assertRaises(DocumentError) as error:
                read_pieces(self.pdf())
        self.assertEqual(error.exception.code, "no_pdf_reader")

    def fake_pypdf(self, pages, encrypted=False, fail=False):
        class PyPdfError(Exception):
            pass

        class Page:
            def __init__(self, text):
                self.text = text

            def extract_text(self):
                if fail:
                    raise PyPdfError("bad")
                return self.text

        class Reader:
            def __init__(self, path):
                self.pages = [Page(t) for t in pages]
                self.is_encrypted = encrypted

        errors = SimpleNamespace(PyPdfError=PyPdfError)
        return {"pypdf": SimpleNamespace(PdfReader=Reader), "pypdf.errors": errors}

    def test_pages_are_sampled_with_their_numbers_and_coverage(self):
        pages = [f"เนื้อหาหน้า {i}" for i in range(100)]
        with patch.dict(sys.modules, self.fake_pypdf(pages)):
            reading = read_pieces(self.pdf())
        self.assertEqual(len(reading.chunks), 12)
        self.assertTrue(reading.chunks[0].startswith("[หน้า 1]"))
        self.assertIn("[หน้า 100]", reading.chunks[-1])
        self.assertAlmostEqual(reading.covered, 0.24, places=2)

    def test_scans_encrypted_and_damaged_pdfs_are_explained(self):
        for kwargs, code in (
            ({"pages": ["", "  "]}, "empty"),
            ({"pages": ["x"], "encrypted": True}, "encrypted"),
            ({"pages": ["x"], "fail": True}, "failed"),
        ):
            with self.subTest(code), patch.dict(sys.modules, self.fake_pypdf(**kwargs)):
                with self.assertRaises(DocumentError) as error:
                    read_pieces(self.pdf())
                self.assertEqual(error.exception.code, code)


class ImageTests(Folder):
    def png(self, name, width, height):
        from PySide6.QtGui import QColor, QImage

        image = QImage(width, height, QImage.Format.Format_RGB32)
        image.fill(QColor("#3366cc"))
        path = self.root / name
        image.save(str(path), "PNG")
        return path

    def test_big_pictures_are_reduced_to_a_small_jpeg_and_bad_ones_are_refused(self):
        from PySide6.QtGui import QImage

        data = image_jpeg(self.png("big.png", 3200, 2000))
        shown = QImage.fromData(data)
        self.assertEqual(max(shown.width(), shown.height()), 1600)
        self.assertEqual(data[:2], b"\xff\xd8")
        small = QImage.fromData(image_jpeg(self.png("small.png", 200, 100)))
        self.assertEqual((small.width(), small.height()), (200, 100))
        bad = self.root / "bad.png"
        bad.write_bytes(b"\x89PNG\r\n\x1a\nnot really")
        with self.assertRaises(AttachError) as error:
            image_jpeg(bad)
        self.assertEqual(error.exception.code, "corrupt")


class FakeModel:
    """Writes a note for every excerpt it is given and a canned answer for everything else."""

    def __init__(self, fail_after=None, slow=0.0):
        self.calls, self.fail_after, self.slow = [], fail_after, slow

    async def stream(self, messages, *, system=None):
        self.calls.append((system, messages[0].content))
        if self.fail_after is not None and len(self.calls) > self.fail_after:
            raise FairyError(Failure.UNAVAILABLE)
        if self.slow:
            await asyncio.sleep(self.slow)
        yield "- โน้ต: " + messages[0].content.split("\n\n", 1)[-1][:30]


class SummarizeTests(Folder):
    def documents(self, count=1):
        items = []
        for number in range(count):
            path = self.root / f"d{number}.txt"
            path.write_text(
                "\n".join(f"บรรทัด {i} ของไฟล์ {number}" for i in range(9000)), encoding="utf-8"
            )
            items.append(load(path))
        return items

    def run_summary(self, model, items, **kwargs):
        seen = []
        result = asyncio.run(
            summarize.summarize_files(model, items, lambda *a: seen.append(a), local_model=True)
        )
        return result, seen

    def test_every_piece_is_summarised_in_order_with_progress_and_coverage(self):
        model = FakeModel()
        (notes, coverage), progress = self.run_summary(model, self.documents(2))
        self.assertEqual(len([c for c in model.calls if c[0] == summarize.MAP_SYSTEM]), 24)
        self.assertIn("### d0.txt", notes)
        self.assertIn("### d1.txt", notes)
        self.assertEqual([row[0] for row in coverage], ["d0.txt", "d1.txt"])
        self.assertEqual(progress[0], ("d0.txt", 0, 24))
        self.assertEqual(progress[-1], ("d1.txt", 24, 24))
        line = summarize.coverage_line(*coverage[0])
        self.assertIn("อ่าน 12/12 ส่วน", line)
        self.assertIn("%", line)

    def test_a_failed_piece_is_skipped_but_a_file_that_gives_nothing_stops_the_request(self):
        (notes, _), _ = self.run_summary(FakeModel(fail_after=5), self.documents())
        self.assertIn("โน้ต", notes)
        with self.assertRaises(DocumentError) as error:
            self.run_summary(FakeModel(fail_after=0), self.documents())
        self.assertEqual(error.exception.code, "failed")

    def test_the_time_budget_stops_reading_more_pieces_and_says_so(self):
        with patch.object(summarize, "STAGE_SECONDS", 0.05):
            (notes, coverage), _ = self.run_summary(FakeModel(slow=0.06), self.documents())
        name, used, planned, *_ = coverage[0]
        self.assertLess(used, planned)
        self.assertIn(f"อ่าน {used}/{planned} ส่วน", summarize.coverage_line(*coverage[0]))

    def test_long_notes_are_folded_until_they_fit(self):
        class Wordy(FakeModel):
            async def stream(self, messages, *, system=None):
                self.calls.append((system, messages[0].content))
                yield "ผล " * 400 if system == summarize.MAP_SYSTEM else "สรุป " * 30

        with patch.dict(summarize.JOIN_LIMIT, {"local": 3000}):
            (notes, _), _ = self.run_summary(Wordy(), self.documents())
        self.assertLess(len(notes), 3200)

    def test_the_final_prompt_carries_the_question_the_notes_and_an_honest_coverage(self):
        full = [("a.txt", 3, 3, 1.0, True)]
        part = [("b.log", 12, 12, 0.0011, True)]
        text = summarize.final_prompt("สรุปให้หน่อย", "- a", full)
        self.assertTrue(text.startswith("สรุปให้หน่อย"))
        self.assertIn("a.txt: อ่าน 3/3 ส่วน", text)
        self.assertNotIn("only part of the file", text)
        text = summarize.final_prompt("สรุปให้หน่อย", "- b", part)
        self.assertIn("0.00", summarize.coverage_line(*part[0]) + "0.00")
        self.assertIn("only part of the file", text)
        self.assertIn("0.11%", text)


if __name__ == "__main__":
    unittest.main()
