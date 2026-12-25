import asyncio
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from fairy import deck_agent, deck_layout, deck_model, deck_pptx, deck_sources, deck_store
from fairy.charts import Chart
from fairy.deck_model import Brief, Deck, Slide
from fairy.deck_preview import contact_sheet, render, slides_images
from fairy.deck_sources import Dataset, Evidence, Photo, Reference

RAW = {
    "title": "พลังงานแสงอาทิตย์",
    "slides": [
        {"layout": "title", "title": "พลังงานแสงอาทิตย์", "subtitle": "โอกาสและความท้าทาย"},
        {
            "layout": "bullets",
            "title": "ทำไมต้องแสงอาทิตย์",
            "bullets": ["1. แดดแรงตลอดปี", "- ต้นทุนแผงลดลง", "ลดการนำเข้าเชื้อเพลิง"],
            "notes": "เล่าเรื่องแดด",
        },
        {
            "layout": "stats",
            "title": "ตัวเลข",
            "stats": [
                {"value": "2,000+", "label": "ชั่วโมงแดดต่อปี"},
                {"value": "80%", "label": "ต้นทุนที่ลดลง"},
            ],
        },
        {
            "layout": "chart",
            "title": "กำลังผลิต",
            "chart": {
                "type": "bar",
                "unit": "MW",
                "labels": ["2565", "2566"],
                "series": [{"values": [4100, 5000]}],
            },
            "takeaway": "เพิ่มขึ้น",
        },
        {
            "layout": "compare",
            "title": "A กับ B",
            "left": {"heading": "A", "bullets": ["หนึ่ง", "สอง"]},
            "right": {"heading": "B", "bullets": ["สาม", "สี่"]},
        },
        {
            "layout": "table",
            "title": "ตาราง",
            "table": {"columns": ["ชนิด", "อายุ"], "rows": [["Mono", "25 ปี"], ["Poly", "20 ปี"]]},
        },
        {
            "layout": "steps",
            "title": "ขั้นตอน",
            "steps": [{"title": "สำรวจ", "text": "ตรวจหลังคา"}, {"title": "ติดตั้ง", "text": "ติดแผง"}],
        },
        {"layout": "quote", "quote": "แดดฟรีทุกวัน", "by": "ใครสักคน"},
        {"layout": "section", "title": "ส่วนที่สอง", "subtitle": "รายละเอียด"},
        {
            "layout": "two_column",
            "title": "สองฝั่ง",
            "left": {"heading": "ซ้าย", "bullets": ["ก"]},
            "right": {"heading": "ขวา", "bullets": ["ข"]},
        },
        {"layout": "closing", "title": "ขอบคุณค่ะ", "subtitle": "ถามตอบ"},
    ],
}


def deck(theme="clean", sources=(), raw=RAW):
    return deck_model.deck_from(raw, Brief("พลังงานแสงอาทิตย์", theme=theme), sources)


def solid_jpeg() -> bytes:
    from PySide6.QtCore import QBuffer, QIODevice

    image = QImage(400, 300, QImage.Format.Format_RGB32)
    image.fill(QColor("#3377cc"))
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "JPEG")
    return bytes(buffer.data())


class QtCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])


class ModelTests(QtCase):
    def test_a_slide_is_cleaned_and_its_layout_matches_what_it_really_holds(self):
        slide = deck_model.clean_slide(
            {
                "layout": "Bullet",
                "title": "  หัวข้อ  ",
                "bullets": ["1. หนึ่ง", "- สอง", "• สาม", "", "ก" * 300] + ["x"] * 10,
            }
        )
        self.assertEqual((slide.layout, slide.title), ("bullets", "หัวข้อ"))
        self.assertEqual(slide.bullets[:3], ("หนึ่ง", "สอง", "สาม"))
        self.assertLessEqual(len(slide.bullets), 6)
        self.assertTrue(all(len(b) <= 120 for b in slide.bullets))
        # A chart with nothing to draw, labelled "chart", becomes its bullets; with nothing at all it is dropped.
        fixed = deck_model.clean_slide(
            {"layout": "chart", "title": "x", "bullets": ["a"], "chart": {"type": "bar"}}
        )
        self.assertEqual(fixed.layout, "bullets")
        self.assertIsNone(deck_model.clean_slide({"layout": "stats", "title": "x"}))
        self.assertIsNone(deck_model.clean_slide("not a slide"))
        self.assertEqual(
            deck_model.clean_slide({"layout": "list", "title": "t", "points": ["a"]}).layout,
            "bullets",
        )
        self.assertEqual(
            deck_model.clean_slide(
                {
                    "layout": "columns",
                    "left": {"heading": "a", "bullets": ["x"]},
                    "right": {"heading": "b", "bullets": ["y"]},
                    "title": "t",
                }
            ).layout,
            "two_column",
        )

    def test_a_deck_always_starts_with_a_title_and_ends_with_a_closing_slide(self):
        made = deck_model.deck_from(
            {
                "title": "ชื่อ",
                "slides": [
                    {"layout": "bullets", "title": "a", "bullets": ["x"]},
                    {"layout": "bullets", "title": "b", "bullets": ["y"]},
                ],
            },
            Brief("หัวข้อ"),
        )
        self.assertEqual((made.slides[0].layout, made.slides[-1].layout), ("title", "closing"))
        self.assertEqual(made.slides[0].title, "ชื่อ")
        self.assertIsNone(deck_model.deck_from({"slides": []}, Brief("x")))
        self.assertIsNone(deck_model.deck_from({"slides": "no"}, Brief("x")))
        many = deck_model.deck_from(
            {
                "slides": [
                    {"layout": "bullets", "title": str(i), "bullets": ["x"]} for i in range(40)
                ]
            },
            Brief("x"),
        )
        self.assertLessEqual(len(many.slides), deck_model.MAX_SLIDES)

    def test_a_deck_survives_being_saved_as_json_and_read_back(self):
        original = deck(sources=[("แหล่ง", "https://th.wikipedia.org/wiki/x", "CC BY-SA 4.0")])
        again = deck_model.from_json(
            json.loads(json.dumps(deck_model.to_json(original), ensure_ascii=False))
        )
        self.assertEqual([s.layout for s in again.slides], [s.layout for s in original.slides])
        self.assertEqual(again.slides[3].chart.series, original.slides[3].chart.series)
        self.assertEqual(again.slides[5].table, original.slides[5].table)
        self.assertEqual(again.sources, original.sources)

    def test_style_words_and_page_counts_in_a_request(self):
        for text, theme in (
            ("ทำแบบทางการ", "corporate"),
            ("แนวมินิมอล", "mono"),
            ("สนุกๆ สำหรับเด็ก", "candy"),
            ("make it minimal", "mono"),
            ("ธรรมชาติ", "forest"),
        ):
            self.assertEqual(deck_model.pick_theme(text), theme, text)
        self.assertIsNone(deck_model.pick_theme("พลังงานแสงอาทิตย์"))
        self.assertIsNone(deck_model.pick_theme("AI ในการศึกษา"))  # A topic is not a style
        self.assertEqual(deck_model.pick_count("8 หน้า"), 8)
        self.assertEqual(deck_model.pick_count("ห้าสไลด์"), 5)
        self.assertEqual(deck_model.pick_count("100 slides"), deck_model.MAX_SLIDES)
        self.assertEqual(deck_model.pick_count("1 หน้า"), deck_model.MIN_SLIDES)
        self.assertIsNone(deck_model.pick_count("ไม่มีตัวเลข"))

    def test_every_theme_is_complete_and_readable(self):
        for theme in deck_model.THEMES.values():
            for field in (
                "background",
                "background2",
                "surface",
                "text",
                "muted",
                "accent",
                "accent2",
                "line",
                "on_accent",
            ):
                self.assertRegex(
                    getattr(theme, field), r"^#[0-9A-Fa-f]{6}$", f"{theme.key}.{field}"
                )
            light = lambda c: QColor(c).lightnessF()  # noqa: E731
            self.assertGreater(
                abs(light(theme.text) - light(theme.background)), 0.5, theme.key
            )  # Text stands out
            self.assertEqual(theme.dark, light(theme.background) < 0.5, theme.key)


class LayoutTests(QtCase):
    def test_every_layout_in_every_theme_stays_inside_the_slide_and_its_text_inside_its_box(self):
        for key in deck_model.THEMES:
            for number, scene in enumerate(
                deck_layout.scenes_for(deck(key, [("s", "https://x.org/a", "CC0")])), 1
            ):
                for item in scene.items:
                    if isinstance(item, deck_layout.Text):
                        self.assertLessEqual(item.x + item.w, deck_layout.WIDTH + 1, (key, number))
                        total = sum(
                            deck_layout.text_height(p.text, p.size, item.w, p.bold) + p.after
                            for p in item.paras
                        )
                        self.assertLessEqual(total, item.h + 6, (key, number, item.paras[0].text))

    def test_long_thai_text_gets_smaller_rather_than_overflowing(self):
        long = "การเปลี่ยนผ่านสู่พลังงานสะอาดต้องอาศัยความร่วมมือของทุกภาคส่วนทั้งภาครัฐเอกชนและประชาชน" * 2
        raw = {
            "slides": [
                {"layout": "bullets", "title": long, "bullets": [long, long, long, long, long]}
            ]
        }
        made = deck_model.deck_from(raw, Brief("x"))
        scene = deck_layout.scenes_for(made)[1]
        title = next(i for i in scene.items if isinstance(i, deck_layout.Text) and i.paras[0].bold)
        self.assertLess(title.paras[0].size, 46)
        for item in scene.items:
            if isinstance(item, deck_layout.Text):
                self.assertLessEqual(item.y + item.h, deck_layout.HEIGHT + 1)

    def test_a_sources_slide_is_added_before_the_closing_slide_when_there_are_sources(self):
        without = deck_layout.with_sources_slide(deck())
        self.assertNotIn("sources", [s.layout for s in without.slides])
        with_sources = deck_layout.with_sources_slide(
            deck(sources=[("Wikipedia", "https://th.wikipedia.org/wiki/x", "CC BY-SA 4.0")])
        )
        layouts = [s.layout for s in with_sources.slides]
        self.assertEqual(layouts[-2:], ["sources", "closing"])
        scene = deck_layout.scenes_for(with_sources)[-2]
        texts = [p.text for i in scene.items if isinstance(i, deck_layout.Text) for p in i.paras]
        self.assertTrue(any("Wikipedia" in t and "CC BY-SA 4.0" in t for t in texts))

    def test_a_picture_goes_on_the_title_and_on_a_bullet_slide_with_its_credit(self):
        data = solid_jpeg()
        slides = [
            Slide("title", title="ชื่อ", image=data, credit="A / CC BY 4.0"),
            Slide("bullets", title="หัวข้อ", bullets=("ก", "ข"), image=data, credit="B / CC0"),
            Slide("closing", title="จบ"),
        ]
        scenes = deck_layout.scenes_for(Deck("ชื่อ", "aurora", "th", tuple(slides)))
        for scene, credit in zip(scenes[:2], ("A / CC BY 4.0", "B / CC0"), strict=True):
            self.assertTrue(any(isinstance(i, deck_layout.Picture) for i in scene.items))
            self.assertTrue(
                any(
                    isinstance(i, deck_layout.Text) and credit in i.paras[0].text
                    for i in scene.items
                )
            )

    def test_the_footer_numbers_the_content_slides_and_the_cover_has_none(self):
        scenes = deck_layout.scenes_for(deck())

        def texts(scene):
            return [p.text for i in scene.items if isinstance(i, deck_layout.Text) for p in i.paras]

        self.assertNotIn("1", texts(scenes[0]))
        self.assertIn("2", texts(scenes[1]))


class PreviewTests(QtCase):
    def test_each_slide_draws_at_the_asked_size_in_both_kinds_of_theme(self):
        for key in ("aurora", "clean"):
            for image in slides_images(deck(key), 640):
                self.assertEqual((image.width(), image.height()), (640, 360))
                corner = image.pixelColor(2, image.height() - 3)
                self.assertEqual(corner.alpha(), 255)  # The background covers it all

    def test_a_chart_a_table_and_a_picture_really_appear(self):
        images = slides_images(deck("clean"), 640)
        background = images[0].pixelColor(630, 5)

        def distinct(image, x0, y0, x1, y1):
            return len(
                {image.pixelColor(x, y).rgb() for x in range(x0, x1, 5) for y in range(y0, y1, 5)}
            )

        self.assertGreater(distinct(images[3], 40, 90, 420, 320), 6)  # The bars and labels
        self.assertGreater(distinct(images[5], 40, 90, 600, 250), 4)  # The table's bands
        data = solid_jpeg()
        pictured = deck_model.deck_from(
            {
                "slides": [
                    {"layout": "title", "title": "ก"},
                    {"layout": "bullets", "title": "ข", "bullets": ["ค"]},
                ]
            },
            Brief("x"),
        )
        pictured = Deck(
            pictured.title,
            "clean",
            "th",
            (Slide("title", title="ก", image=data), *pictured.slides[1:]),
        )
        cover = slides_images(pictured, 640)[0]
        self.assertAlmostEqual(
            cover.pixelColor(500, 200).red(), 0x33, delta=12
        )  # Picture colour on the right half
        self.assertNotEqual(cover.pixelColor(500, 200), background)

    def test_the_contact_sheet_holds_every_slide(self):
        images = slides_images(deck(), 320)
        sheet = contact_sheet(images, 2, 300, 10)
        rows = -(-len(images) // 2)
        self.assertEqual(
            (sheet.width(), sheet.height()), (2 * 300 + 30, rows * 169 + (rows + 1) * 10)
        )
        self.assertTrue(contact_sheet([]).isNull())
        self.assertEqual(
            render(deck_layout.scenes_for(deck())[0], deck().theme_data(), 320).width(), 320
        )


class PptxTests(QtCase):
    def build(self, made):
        folder = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(folder, ignore_errors=True))
        path = Path(folder) / "d.pptx"
        deck_pptx.write(made, str(path))
        return path

    def test_the_file_is_a_real_presentation_with_the_slides_charts_tables_and_notes(self):
        path = self.build(
            deck("aurora", [("Wikipedia", "https://th.wikipedia.org/wiki/x", "CC BY-SA 4.0")])
        )
        self.assertTrue(zipfile.is_zipfile(path))
        info = deck_pptx.read_back(str(path))
        self.assertEqual(
            len(info),
            len(
                deck_layout.with_sources_slide(deck(sources=[("a", "https://x.org/a", "")])).slides
            ),
        )
        self.assertEqual([i["charts"] for i in info].count(1), 1)
        self.assertEqual([i["tables"] for i in info].count(1), 1)
        self.assertIn("พลังงานแสงอาทิตย์", info[0]["texts"][0])
        self.assertEqual(info[1]["notes"], "เล่าเรื่องแดด")
        self.assertTrue(any("Wikipedia" in " ".join(i["texts"]) for i in info))  # The sources slide
        from pptx import Presentation

        presentation = Presentation(str(path))
        self.assertEqual(
            (presentation.slide_width, presentation.slide_height), (12192000, 6858000)
        )  # 16:9
        self.assertEqual(presentation.core_properties.title, "พลังงานแสงอาทิตย์")

    def test_text_is_editable_text_in_a_thai_font_with_thai_language_marks(self):
        path = self.build(deck())
        from pptx import Presentation

        slide = Presentation(str(path)).slides[1]
        runs = [
            r
            for s in slide.shapes
            if s.has_text_frame
            for p in s.text_frame.paragraphs
            for r in p.runs
        ]
        self.assertTrue(runs)
        xml = runs[0]._r.xml
        self.assertIn('typeface="Leelawadee UI"', xml)
        self.assertIn('lang="th-TH"', xml)
        self.assertIn("a:cs", xml)

    def test_a_picture_is_placed_and_cropped_to_fill_its_box(self):
        data = solid_jpeg()
        made = Deck(
            "ก",
            "clean",
            "th",
            (
                Slide("title", title="ก", image=data, credit="x / CC0"),
                Slide("bullets", title="ข", bullets=("ค", "ง")),
                Slide("closing", title="จบ"),
            ),
        )
        info = deck_pptx.read_back(str(self.build(made)))
        self.assertEqual(info[0]["pictures"], 1)
        from pptx import Presentation

        picture = next(
            s for s in Presentation(str(self.build(made))).slides[0].shapes if s.shape_type == 13
        )
        self.assertGreater(
            picture.crop_left + picture.crop_right + picture.crop_top + picture.crop_bottom, 0
        )

    def test_every_chart_kind_and_awkward_numbers_are_written(self):
        for kind in ("bar", "line", "area", "pie", "donut"):
            chart = Chart(
                kind,
                "ชื่อ",
                "หน่วย",
                ["a", "b", "c"],
                [("s", [1.0, None, 3.5])]
                if kind in {"bar", "line", "area"}
                else [("s", [1.0, 2.0, 3.5])],
            )
            made = Deck(
                "ก",
                "forest",
                "th",
                (
                    Slide("title", title="ก"),
                    Slide("chart", title="ข", chart=chart, takeaway="สรุป"),
                    Slide("closing", title="จบ"),
                ),
            )
            with self.subTest(kind):
                self.assertEqual(deck_pptx.read_back(str(self.build(made)))[1]["charts"], 1)

    def test_every_theme_writes_and_the_files_own_reader_can_read_them(self):
        from fairy import documents  # The app's own .pptx reader (zip and XML only)

        for key in deck_model.THEMES:
            path = self.build(deck(key))
            with self.subTest(key):
                text = " ".join(str(unit) for unit in documents.pptx_units(str(path)))
                self.assertIn("ทำไมต้องแสงอาทิตย์", text)


class SourcesTests(QtCase):
    def run_async(self, coroutine):
        return asyncio.run(coroutine)

    def test_only_freely_licensed_pictures_are_accepted(self):
        for ok in ("CC BY-SA 4.0", "CC BY 2.0", "CC0", "Public domain", "CC-BY-SA-3.0", "PD-old"):
            self.assertTrue(deck_sources.free_license(ok), ok)
        for bad in (
            "CC BY-NC 4.0",
            "CC BY-ND 2.0",
            "Fair use",
            "All rights reserved",
            "Non-free logo",
            "",
        ):
            self.assertFalse(deck_sources.free_license(bad), bad)

    def test_commons_files_are_checked_for_type_licence_and_host(self):
        def reply(
            license_name,
            mime="image/jpeg",
            url="https://upload.wikimedia.org/x/thumb.jpg",
            nonfree="",
        ):
            async def fake(_url, _params):
                return {
                    "query": {
                        "pages": [
                            {
                                "imageinfo": [
                                    {
                                        "mime": mime,
                                        "thumburl": url,
                                        "descriptionurl": "https://commons.wikimedia.org/wiki/File:A.jpg",
                                        "extmetadata": {
                                            "LicenseShortName": {"value": license_name},
                                            "Artist": {"value": "<a>Jane</a>"},
                                            "NonFree": {"value": nonfree},
                                        },
                                    }
                                ]
                            }
                        ]
                    }
                }

            return fake

        async def look(fake):
            with patch.object(deck_sources, "wikimedia_json", fake):
                return await deck_sources.commons_info(None, "A.jpg")

        found = self.run_async(look(reply("CC BY-SA 4.0")))
        self.assertEqual(found[0], "https://upload.wikimedia.org/x/thumb.jpg")
        self.assertEqual(found[1], "Jane / CC BY-SA 4.0")
        for fake in (
            reply("CC BY-NC 4.0"),
            reply("CC0", mime="image/svg+xml"),
            reply("CC0", url="https://evil.example/x.jpg"),
            reply("CC0", nonfree="true"),
        ):
            self.assertIsNone(self.run_async(look(fake)))

    def test_wikipedia_pages_come_back_with_their_licence_and_picture_name(self):
        async def fake(url, params):
            self.assertTrue(url.startswith("https://th.wikipedia.org/"))
            return {
                "query": {
                    "pages": [
                        {
                            "index": 2,
                            "title": "ข",
                            "fullurl": "https://th.wikipedia.org/wiki/B",
                            "extract": "เนื้อหา B",
                        },
                        {
                            "index": 1,
                            "title": "ก",
                            "fullurl": "https://th.wikipedia.org/wiki/A",
                            "extract": "เนื้อหา A",
                            "pageimage": "A.jpg",
                        },
                        {
                            "index": 3,
                            "title": "ค",
                            "fullurl": "https://evil.example/C",
                            "extract": "x",
                        },
                    ]
                }
            }

        async def go():
            with (
                patch.object(deck_sources, "wikipedia_pages", deck_sources.wikipedia_pages),
                patch.object(deck_sources, "wikimedia_json", fake),
            ):
                return await deck_sources.wikipedia_pages(None, "พลังงาน", limit=2)

        found = self.run_async(go())
        self.assertEqual([r.title for r, _ in found], ["ก — Wikipedia", "ข — Wikipedia"])
        self.assertEqual(found[0][1], "A.jpg")
        self.assertEqual(found[0][0].license, "CC BY-SA 4.0")

    def test_a_picture_is_fetched_only_from_wikimedia_and_must_be_small_and_an_image(self):
        data = solid_jpeg()
        seen = []

        def fake(url, kinds, limit=0, timeout=0):
            seen.append(url)
            return data

        async def go(url):
            with patch.object(deck_sources, "wikimedia_bytes", fake):
                return await deck_sources.fetch_photo(None, url)

        self.assertTrue(
            self.run_async(go("https://upload.wikimedia.org/a.jpg")).startswith(b"\xff\xd8")
        )
        from fairy.research import wikimedia_bytes

        for bad in (
            "http://upload.wikimedia.org/a.jpg",
            "https://evil.example/a.jpg",
            "https://upload.wikimedia.org.evil.example/a.jpg",
            "file:///c:/x",
        ):
            with self.subTest(bad), self.assertRaises(ValueError):
                wikimedia_bytes(bad, {"image/jpeg"})

    def test_the_world_bank_gives_a_dataset_with_its_licence_and_a_missing_one_gives_none(self):
        import httpx

        def handler(request):
            code = request.url.path.split("/")[-1]
            if code == "SP.POP.TOTL":
                rows = [
                    {"date": str(y), "value": 70_000_000 + y, "country": {"value": "Thailand"}}
                    for y in range(2016, 2026)
                ]
                return httpx.Response(
                    200, json=[{"page": 1}, rows], headers={"content-type": "application/json"}
                )
            return httpx.Response(
                200,
                json=[
                    {"page": 1},
                    [{"date": "2020", "value": None, "country": {"value": "Thailand"}}],
                ],
                headers={"content-type": "application/json"},
            )

        async def go(row):
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                return await deck_sources.world_bank(client, "THA", row)

        found = self.run_async(go(deck_sources.INDICATORS[0]))
        self.assertEqual(
            (found.labels[0], found.labels[-1], len(found.values)), ("2016", "2025", 10)
        )
        self.assertEqual(found.reference.license, "CC BY 4.0")
        self.assertIn("worldbank.org", found.reference.url)
        self.assertIsNone(self.run_async(go(deck_sources.INDICATORS[2])))

    def test_a_country_and_a_measure_in_the_request_point_at_data(self):
        self.assertEqual(
            [c for c, _ in deck_sources.wanted_datasets("ประชากรของประเทศไทย")], ["THA"]
        )
        self.assertEqual(
            deck_sources.wanted_datasets("population of Japan and China")[0][1][1], "SP.POP.TOTL"
        )
        self.assertEqual(deck_sources.wanted_datasets("ประวัติศาสตร์กรุงเทพ"), [])  # No measure named
        self.assertEqual(deck_sources.wanted_datasets("ประชากรรัสเซีย")[0][0], "RUS")

    def test_openalex_abstracts_are_put_back_in_order(self):
        text = deck_sources.abstract_of({"world": [1], "Hello": [0], "again": [2]})
        self.assertEqual(text, "Hello world again")
        self.assertEqual(deck_sources.abstract_of(None), "")

    def test_gathering_survives_a_failing_source_and_keeps_the_good_ones_without_repeats(self):
        async def pages(client, term, *, limit=2):
            if term == "ล้ม":
                raise OSError("down")
            ref = Reference(
                "บทความ — Wikipedia",
                "https://th.wikipedia.org/wiki/A",
                "เนื้อหา",
                "CC BY-SA 4.0",
                "wikipedia",
            )
            return [(ref, "A.jpg")]

        async def no_photo(client, ref, name):
            return Photo(
                solid_jpeg(),
                "Jane / CC0",
                Reference(
                    "Commons: A.jpg",
                    "https://commons.wikimedia.org/wiki/File:A.jpg",
                    "Jane / CC0",
                    "CC0",
                    "photo",
                ),
            )

        async def go():
            with (
                patch.object(deck_sources, "wikipedia_pages", pages),
                patch.object(deck_sources, "wikipedia_photo", no_photo),
            ):
                return await deck_sources.gather("หัวข้อ", ["ล้ม", "อีกคำ"], None, lambda *a: None)

        evidence = self.run_async(go())
        self.assertEqual(len(evidence.photos), 1)
        urls = [r.url for r in evidence.references]
        self.assertEqual(len(urls), len(set(urls)))
        self.assertIn("https://th.wikipedia.org/wiki/A", urls)


class StoreTests(QtCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        patcher = patch.object(deck_store, "root", lambda: Path(self.folder.name) / "decks")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_saved_deck_has_its_files_and_comes_back_with_its_pictures(self):
        data = solid_jpeg()
        made = Deck(
            "ชื่อ",
            "sunset",
            "th",
            (
                Slide("title", title="ชื่อ", image=data, credit="A / CC0"),
                Slide("bullets", title="ข", bullets=("ก", "ข")),
                Slide("closing", title="จบ"),
            ),
            (("แหล่ง", "https://x.org/a", "CC0"),),
        )
        deck_id = deck_store.save(made)
        self.assertTrue(deck_store.pptx_path(deck_id).is_file())
        self.assertTrue(deck_store.sheet_image(deck_id, 300, 2.0).devicePixelRatio() == 2.0)
        loaded = deck_store.load(deck_id)
        self.assertEqual(
            (loaded.title, loaded.theme, loaded.sources), ("ชื่อ", "sunset", made.sources)
        )
        self.assertEqual(loaded.slides[0].image, data)
        self.assertEqual(loaded.slides[0].credit, "A / CC0")

    def test_an_id_is_never_used_as_a_path(self):
        for bad in ("..", "../x", "a/b", "a\\b", "", "x" * 60, "C:\\Windows", "a b"):
            self.assertIsNone(deck_store.folder(bad), bad)
            self.assertIsNone(deck_store.load(bad))
            self.assertIsNone(deck_store.pptx_path(bad))
            self.assertIsNone(deck_store.sheet_image(bad, 100))

    def test_only_the_newest_decks_are_kept(self):
        made = Deck(
            "ก",
            "clean",
            "th",
            (
                Slide("title", title="ก"),
                Slide("bullets", title="ข", bullets=("ค",)),
                Slide("closing", title="จบ"),
            ),
        )
        ids = []
        with patch.object(deck_store, "new_id", side_effect=[f"2026{n:04d}" for n in range(5)]):
            for _ in range(5):
                ids.append(deck_store.save(made))
        deck_store.prune(keep=2)
        self.assertEqual(
            [deck_store.folder(i) is not None for i in ids], [False, False, False, True, True]
        )


class FakeModel:
    """Answers each kind of request with scripted JSON and keeps what it was asked."""

    def __init__(self, plan, slides=None, queries=None, fail=()):
        self.plan, self.slides, self.queries = (
            plan,
            slides or {},
            queries or {"queries": ["พลังงาน", "solar energy"]},
        )
        self.asked, self.fail = [], set(fail)
        self.kind = ""

    async def stream(self, messages, *, system=None):
        user = messages[-1].content
        self.asked.append((system, user))
        if system == deck_agent.QUERIES_SYSTEM:
            reply = self.queries
        elif system == deck_agent.PLAN_SYSTEM:
            reply = self.plan
        elif system == deck_agent.REVISE_SYSTEM:
            reply = self.slides.get("revise", "ไม่ใช่ JSON")
        else:
            index = int(user.split("Slide ")[1].split(" ")[0])
            reply = (
                "นี่ไม่ใช่ JSON"
                if index in self.fail
                else self.slides.get(index, {"title": "x", "bullets": ["ก"]})
            )
        yield reply if isinstance(reply, str) else json.dumps(reply, ensure_ascii=False)


PLAN = {
    "title": "ประชากรไทย",
    "subtitle": "ภาพรวม",
    "slides": [
        {"layout": "bullets", "title": "ภาพรวม", "goal": "บอกภาพรวม", "needs": "none"},
        {"layout": "chart", "title": "จำนวนประชากร", "goal": "แสดงแนวโน้มประชากร", "needs": "chart"},
        {"layout": "stats", "title": "ตัวเลขเด่น", "goal": "ตัวเลขสำคัญ", "needs": "stats"},
        {"layout": "steps", "title": "ขั้นตอน", "goal": "ขั้นตอน", "needs": "none"},
    ],
}
DATASET = Dataset(
    "ประชากร (Thailand)",
    "คน",
    ("2021", "2022", "2023", "2024"),
    (71_727_332.0, 71_735_329.0, 71_702_435.0, 71_668_011.0),
    Reference(
        "World Bank Open Data: ประชากร",
        "https://data.worldbank.org/indicator/SP.POP.TOTL?locations=TH",
        "ประชากร: 2021 = 71,727,332.00",
        "CC BY 4.0",
        "data",
    ),
)
WIKI = Reference(
    "ประชากรของไทย — Wikipedia",
    "https://th.wikipedia.org/wiki/x",
    "ประเทศไทยมีประชากรประมาณ 66 ล้านคน ในปี 2566 กรุงเทพมหานครมีประชากร 5,500,000 คน",
    "CC BY-SA 4.0",
    "wikipedia",
)


class AgentTests(QtCase):
    def make(self, model, evidence, **kwargs):
        async def fake_gather(topic, queries, research, notify, **options):
            notify("deck_research", "")
            self.queries = queries
            return evidence

        steps = []
        with patch.object(deck_agent, "gather", fake_gather):
            result = asyncio.run(
                deck_agent.make_deck(
                    model,
                    Brief("ประชากรไทย", slides=6, theme="corporate"),
                    None,
                    lambda *a: steps.append(a),
                    web_ok=kwargs.pop("web_ok", True),
                    user_text=kwargs.pop("user_text", ""),
                    **kwargs,
                )
            )
        return result, steps

    def test_requests_are_recognised_and_their_topic_style_and_count_are_found(self):
        cases = {
            "ทำสไลด์เรื่องประชากรของประเทศไทย 7 หน้า สไตล์ทางการ": (
                "ประชากรของประเทศไทย",
                7,
                "corporate",
                "th",
                True,
            ),
            "ช่วยทำ PowerPoint เกี่ยวกับ AI ในการศึกษา": ("AI ในการศึกษา", 8, "clean", "th", False),
            "ขอสไลด์พลังงานนิวเคลียร์ ภาษาอังกฤษ": ("พลังงานนิวเคลียร์", 8, "clean", "en", False),
            "make a presentation about electric cars, 6 slides, minimal": (
                "electric cars",
                6,
                "mono",
                "en",
                True,
            ),
            "ทำสไลด์เรื่องการออมเงิน แนวสนุกๆ 5 หน้า": ("การออมเงิน", 5, "candy", "th", True),
        }
        for text, (topic, count, theme, language, styled) in cases.items():
            with self.subTest(text):
                self.assertTrue(deck_agent.wants_deck(text))
                brief = deck_agent.brief_of(text)
                self.assertEqual(
                    (brief.topic, brief.slides, brief.theme, brief.language, brief.styled),
                    (topic, count, theme, language, styled),
                )
        for none in ("ทำสไลด์หน่อย", "ทำสไลด์อะไรก็ได้", "make a presentation"):
            self.assertIsNone(deck_agent.brief_of(none), none)
        for no in ("สวัสดีค่ะ", "อธิบาย slide ที่แล้วให้หน่อย", "ทำการบ้านหน่อย", ""):
            self.assertFalse(deck_agent.wants_deck(no), no)
        self.assertEqual(
            deck_agent.brief_of("ทำสไลด์เรื่องความรัก", "forest").theme, "forest"
        )  # The saved default theme
        self.assertTrue(deck_agent.question_for_topic().startswith("ASK:"))

    def test_changes_to_a_deck_are_recognised_only_when_they_name_slides_or_a_theme(self):
        for yes in (
            "เพิ่มสไลด์สรุปท้ายเรื่อง",
            "สไลด์ 3 ให้สั้นลง",
            "เปลี่ยนธีมเป็นสีเข้ม",
            "change the theme to dark",
            "remove slide 4",
        ):
            self.assertTrue(deck_agent.wants_revision(yes), yes)
        for no in ("ตอบสั้นลงหน่อย", "ขอบคุณค่ะ", "อธิบายต่อ", ""):
            self.assertFalse(deck_agent.wants_revision(no), no)

    def test_the_first_json_in_an_answer_is_found_however_it_is_wrapped(self):
        for text in ('{"a": 1}', '```json\n{"a": 1}\n```', 'นี่คือผลลัพธ์ {"a": 1} จบ', '[{"a": 1}]'):
            self.assertIn(deck_agent.loads_first(text), ({"a": 1}, [{"a": 1}]))
        for bad in ("", "ไม่มี", "{oops", None):
            self.assertIsNone(deck_agent.loads_first(bad))

    def test_numbers_must_come_from_the_evidence_or_the_users_words(self):
        known = "ประชากร 66 ล้านคน ในปี 2566 และ 5,500,000 คน"
        self.assertTrue(
            deck_agent.grounded(deck_agent.number_tokens("66 ล้าน, 2566, 5,500,000"), known)
        )
        self.assertFalse(
            deck_agent.grounded(deck_agent.number_tokens("99 ล้าน, 2570, 123456"), known)
        )
        self.assertTrue(deck_agent.grounded([], known))  # No numbers, nothing to check
        self.assertEqual(
            deck_agent.number_tokens("ปี 2566 มี 5 คน ราคา 1,200.50 บาท"), ["2566", "1200.50"]
        )
        invented = Slide(
            "stats", title="ตัวเลข", stats=(("99 ล้านคน", "ประชากร"),), bullets=("ข้อความ",)
        )
        self.assertEqual(deck_agent.verified(invented, known).layout, "bullets")
        self.assertIsNone(
            deck_agent.verified(Slide("stats", title="x", stats=(("99", "x"),)), known)
        )
        honest = Slide("stats", title="ตัวเลข", stats=(("66 ล้านคน", "ประชากร"),))
        self.assertEqual(deck_agent.verified(honest, known), honest)

    def test_a_whole_deck_is_researched_planned_and_written_slide_by_slide(self):
        slides = {
            1: {
                "title": "ภาพรวม",
                "bullets": ["ประเทศไทยมีประชากรประมาณ 66 ล้านคน", "กรุงเทพมีประชากรมากที่สุด"],
                "notes": "เล่า",
                "sources": [1],
            },
            2: {"title": "จำนวนประชากร", "takeaway": "ค่อนข้างคงที่", "sources": [2]},
            3: {
                "title": "ตัวเลขเด่น",
                "stats": [
                    {"value": "66 ล้านคน", "label": "ประชากรไทย"},
                    {"value": "999 ล้านคน", "label": "ตัวเลขที่แต่งขึ้น"},
                ],
                "bullets": ["ใช้คำพูดแทน"],
                "sources": [1],
            },
            4: {
                "title": "ขั้นตอน",
                "steps": [{"title": "หนึ่ง", "text": "ก"}, {"title": "สอง", "text": "ข"}],
            },
        }
        model = FakeModel(PLAN, slides)
        photo = Photo(
            solid_jpeg(),
            "Jane / CC0",
            Reference(
                "Commons: A.jpg",
                "https://commons.wikimedia.org/wiki/File:A.jpg",
                "Jane / CC0",
                "CC0",
                "photo",
            ),
        )
        evidence = Evidence([WIKI, DATASET.reference, photo.reference], [DATASET], [photo])
        result, steps = self.make(model, evidence)
        made = result.deck
        layouts = [s.layout for s in made.slides]
        self.assertEqual(layouts[0], "title")
        self.assertEqual(layouts[-1], "closing")
        self.assertEqual(self.queries, ["พลังงาน", "solar energy"])
        chart = made.slides[2]
        self.assertEqual(chart.layout, "chart")
        self.assertEqual(
            chart.chart.series[0][1], list(DATASET.values)
        )  # The real data, not the model's numbers
        self.assertFalse(
            any("โมเดลเขียนไม่ได้" in n for n in result.notes)
        )  # Only words were asked of the model
        self.assertEqual(made.slides[3].layout, "bullets")  # The invented number was cut
        self.assertNotIn("999", json.dumps(deck_model.to_json(made), ensure_ascii=False))
        self.assertTrue(any("ตัวเลขไม่ตรงกับข้อมูล" in n for n in result.notes))
        self.assertIsNotNone(made.slides[0].image)  # The first picture is on the cover
        self.assertEqual(made.slides[0].credit, "Jane / CC0")
        urls = [u for _, u, _ in made.sources]
        self.assertIn("https://th.wikipedia.org/wiki/x", urls)
        self.assertIn(DATASET.reference.url, urls)
        self.assertIn("https://commons.wikimedia.org/wiki/File:A.jpg", urls)
        self.assertEqual({a[0] for a in steps}, {"deck_research", "deck_plan", "deck_write"})
        self.assertIn(("deck_write", "2/4"), steps)
        slide_requests = [u for s, u in model.asked if s and "ONE slide" in s]
        self.assertEqual(len(slide_requests), 6)  # Four slides, and two thin ones asked for again
        self.assertIn(
            "ประเทศไทยมีประชากรประมาณ 66 ล้านคน", slide_requests[0]
        )  # The evidence reaches the slide's request
        self.assertTrue(any("real data" in r for r in slide_requests))
        self.assertTrue(result.searched)

    def test_a_thin_slide_is_asked_for_again_with_what_was_missing_and_the_better_one_is_used(self):
        class Better(FakeModel):
            async def stream(self, messages, *, system=None):
                user = messages[-1].content
                if system and "ONE slide" in system and "too thin" in user:
                    self.asked.append((system, user))
                    yield json.dumps(
                        {"title": "ภาพรวม", "bullets": ["หนึ่ง", "สอง", "สาม", "สี่"]},
                        ensure_ascii=False,
                    )
                    return
                async for piece in super().stream(messages, system=system):
                    yield piece

        plan = {
            "title": "ก",
            "slides": [
                {"layout": "bullets", "title": "ภาพรวม", "goal": "ภาพรวม"},
                {"layout": "bullets", "title": "ต่อไป", "goal": "ต่อไป"},
            ],
        }
        model = Better(
            plan,
            {
                1: {"title": "ภาพรวม", "bullets": ["แค่ข้อเดียว"]},
                2: {"title": "ต่อไป", "bullets": ["ก", "ข", "ค"]},
            },
        )
        result, _ = self.make(model, Evidence([WIKI]))
        first = next(s for s in result.deck.slides if s.title == "ภาพรวม")
        self.assertEqual(len(first.bullets), 4)
        retry = [u for _, u in model.asked if "too thin" in u]
        self.assertEqual(len(retry), 1)
        self.assertIn("Write 3 to 5 bullets", retry[0])

    def test_a_table_that_stays_a_single_row_becomes_words(self):
        table = {"columns": ["ปี", "ประชากร"], "rows": [["2566", "66 ล้าน"]]}
        plan = {"title": "ก", "slides": [{"layout": "table", "title": "สถิติ", "goal": "สถิติ"}]}
        result, _ = self.make(
            FakeModel(plan, {1: {"title": "สถิติ", "table": table}}),
            Evidence([WIKI]),
            user_text="66 ล้าน 2566",
        )
        slide = next(s for s in result.deck.slides if s.title == "สถิติ")
        self.assertEqual(slide.layout, "bullets")
        self.assertIn("ปี: 2566; ประชากร: 66 ล้าน", slide.bullets[0])

    def test_the_outline_is_made_sound_and_a_chart_is_added_when_there_is_data(self):
        raw = [
            {"layout": "section", "title": "เริ่ม"},
            {"layout": "bullets", "title": "ก"},
            {"layout": "bullets", "title": "ก"},  # A repeat
            {"layout": "section", "title": "ส่วนสอง"},  # A second section
            {"layout": "steps", "title": "ข"},
            {"layout": "bullets", "title": "ค"},
            {"layout": "section", "title": "จบส่วน"},  # A section last
        ]
        tidy = deck_agent.tidy_plan(raw, 6, [DATASET])
        titles = [i["title"] for i in tidy]
        self.assertEqual(titles.count("ก"), 1)
        self.assertEqual([i["layout"] for i in tidy].count("section"), 1)
        self.assertNotEqual(tidy[-1]["layout"], "section")
        self.assertEqual(tidy[1]["layout"], "chart")  # Right after the first slide
        self.assertEqual(tidy[1]["title"], DATASET.title)
        short = deck_agent.tidy_plan(raw * 3, 4, [])
        self.assertNotIn("section", [i["layout"] for i in short])  # A short deck has no slide to spare for a heading
        self.assertLessEqual(len(short), 4)

    def test_sections_are_numbered_one_two_three_not_by_their_place(self):
        slides = [
            Slide("title", title="ก"),
            Slide("section", title="หนึ่ง"),
            Slide("bullets", title="ข", bullets=("ค",)),
            Slide("bullets", title="ง", bullets=("จ",)),
            Slide("section", title="สอง"),
            Slide("closing", title="จบ"),
        ]
        scenes = deck_layout.scenes_for(Deck("ก", "clean", "th", tuple(slides)))
        numbers = [
            p.text
            for scene in (scenes[1], scenes[4])
            for i in scene.items
            if isinstance(i, deck_layout.Text)
            for p in i.paras
            if p.size == 190
        ]
        self.assertEqual(numbers, ["01", "02"])

    def test_without_the_web_the_deck_says_so_and_numbers_cannot_be_trusted(self):
        slides = {
            1: {"title": "ภาพรวม", "bullets": ["ก"]},
            3: {"title": "เลข", "stats": [{"value": "500 คน", "label": "x"}], "bullets": ["ก"]},
        }
        result, steps = self.make(FakeModel(PLAN, slides), Evidence(), web_ok=False)
        self.assertTrue(any("ไม่ได้ค้นข้อมูลออนไลน์" in n for n in result.notes))
        self.assertNotIn("deck_research", {a[0] for a in steps})
        self.assertFalse(
            any(s.layout in {"stats", "chart"} for s in result.deck.slides)
        )  # No chart without real data
        self.assertFalse(result.searched)

    def test_a_search_with_no_results_is_reported(self):
        result, _ = self.make(FakeModel(PLAN), Evidence())
        self.assertTrue(any("ค้นข้อมูลไม่เจอ" in n for n in result.notes))

    def test_a_slide_the_model_cannot_write_keeps_its_title_and_is_reported(self):
        result, _ = self.make(FakeModel(PLAN, fail={1}), Evidence([WIKI]))
        self.assertTrue(any("โมเดลเขียนไม่ได้" in n for n in result.notes))
        self.assertIn("ภาพรวม", [s.title for s in result.deck.slides])

    def test_an_unreadable_plan_gives_no_deck(self):
        result, _ = self.make(FakeModel("ไม่ใช่ JSON เลย"), Evidence([WIKI]))
        self.assertIsNone(result)

    def test_a_new_theme_is_applied_without_the_model_and_other_changes_use_it(self):
        base = deck("clean")
        model = FakeModel(PLAN)
        changed, notes = asyncio.run(
            deck_agent.revise_deck(model, base, "เปลี่ยนธีมเป็นแนวมินิมอล", lambda *a: None)
        )
        self.assertEqual(changed.theme, "mono")
        self.assertEqual(model.asked, [])  # Nothing was asked of the model
        edited = deck_model.to_json(base)
        edited["slides"].insert(2, {"layout": "bullets", "title": "สรุป", "bullets": ["จบแล้ว"]})
        model = FakeModel(PLAN, {"revise": edited})
        changed, notes = asyncio.run(
            deck_agent.revise_deck(model, base, "เพิ่มสไลด์สรุป", lambda *a: None)
        )
        self.assertEqual(len(changed.slides), len(base.slides) + 1)
        self.assertIn("สรุป", [s.title for s in changed.slides])
        self.assertEqual(changed.theme, "clean")
        broken, notes = asyncio.run(
            deck_agent.revise_deck(
                FakeModel(PLAN, {"revise": "ไม่ใช่ JSON"}), base, "เพิ่มสไลด์สรุป", lambda *a: None
            )
        )
        self.assertIsNone(broken)
        self.assertTrue(notes)

    def test_a_revision_keeps_the_pictures_of_slides_that_stay(self):
        data = solid_jpeg()
        base = Deck(
            "ก",
            "clean",
            "th",
            (
                Slide("title", title="ก", image=data, credit="x / CC0"),
                Slide("bullets", title="ข", bullets=("ค",)),
                Slide("closing", title="จบ"),
            ),
        )
        edited = deck_model.to_json(base)
        edited["slides"][1]["bullets"] = ["ค", "ง"]
        changed, _ = asyncio.run(
            deck_agent.revise_deck(
                FakeModel(PLAN, {"revise": edited}), base, "แก้สไลด์ 2", lambda *a: None
            )
        )
        self.assertEqual(changed.slides[0].image, data)
        self.assertEqual(changed.slides[1].bullets, ("ค", "ง"))


if __name__ == "__main__":
    unittest.main()
