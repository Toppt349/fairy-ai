"""Tables, folders and videos given to Fairy, and questions that go on about them."""

import asyncio
import tempfile
import unittest
from pathlib import Path

from fairy import asking, brevity, folder_files, tables, video_files
from fairy.attachments import load
from fairy.core import Message
from fairy.documents import read_pieces
from fairy.providers import lighter
from fairy.research import enough_of, follows, plain_query, promising
from fairy.summarize import final_prompt, summarize_files
from fairy.worker import ChatWorker, Files


class Folder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path


class Tables(Folder):
    def test_totals_come_from_every_row(self):
        path = self.write("s.csv", "วันที่,สินค้า,ราคา,จำนวน\n2026-11-01,เสื้อ,250,2\n2026-11-04,หมวก,100,3\n2026-12-01,เสื้อ,250,1\n")
        told = tables.facts(str(path), "s.csv")
        self.assertIn("ราคา × จำนวน: รวม 1,050", told)
        self.assertIn("เสื้อ 750; หมวก 300", told)
        self.assertIn("2026-11 800; 2026-12 250", told)
        self.assertNotIn("ราคา: รวม", told)  # Prices added up mean nothing

    def test_a_line_of_totals_is_not_counted_twice_and_ids_are_not_added(self):
        path = self.write("b.csv", "รหัส,รายการ,บาท\n1,ข้าว,\"1,200\"\n2,น้ำ,300\n,รวม,1500\n")
        told = tables.facts(str(path), "b.csv")
        self.assertIn("บาท: รวม 1,500", told)
        self.assertNotIn("- รหัส", told)

    def test_text_that_is_no_table_has_no_totals(self):
        self.assertEqual(tables.facts(str(self.write("n.csv", "hello\n")), "n.csv"), "")
        self.assertEqual(tables.facts(str(self.write("n.txt", "a,b\n1,2\n")), "n.txt"), "")
        self.assertEqual(tables.facts(str(self.root / "missing.csv"), "missing.csv"), "")

    def test_a_short_file_reaches_the_model_whole_without_a_request(self):
        class Never:
            def stream(self, *_, **__):
                raise AssertionError("no model is needed for a short file")

        item = load(self.write("s.csv", "รายการ,บาท\nข้าว,100\nน้ำ,20\n"))
        self.assertTrue(item.deferred)  # A table is added up when the message is sent
        notes, coverage = asyncio.run(summarize_files(Never(), [item], lambda *_: None, local_model=True))
        self.assertIn("ข้าว,100", notes)
        self.assertIn("รวม 120", notes)
        self.assertEqual(coverage[0][3], 1.0)


class Folders(Folder):
    def test_a_folder_is_counted_listed_and_read_for_the_question(self):
        self.write("trip/notes.txt", "ที่พัก: บ้านไม้ เช็กอินบ่ายสอง")
        self.write("trip/a/big.log", "x\n" * 5000)
        self.write("trip/passwords.txt", "hunter2")
        self.write("trip/node_modules/x.js", "skip")
        item = load(self.root / "trip")
        self.assertEqual((item.kind, item.deferred), ("folder", True))
        text = read_pieces(item, question="ที่พักเช็กอินกี่โมง").chunks[0]
        self.assertIn("3 ไฟล์", text)
        self.assertIn("ไฟล์ใหญ่สุด: " + str(Path("a/big.log")), text)
        self.assertIn("บ้านไม้", text)
        self.assertIn("passwords.txt", text)
        self.assertNotIn("hunter2", text)  # Listed, never opened

    def test_an_empty_folder_says_so(self):
        (self.root / "e").mkdir()
        self.assertIn("ไม่มีไฟล์", folder_files.folder_text(str(self.root / "e"), "e"))


class Videos(Folder):
    def film(self):
        import av
        import numpy

        path = self.root / "clip.mp4"
        with av.open(str(path), "w") as film:
            stream = film.add_stream("mpeg4", rate=5)
            stream.width, stream.height, stream.pix_fmt = 64, 48, "yuv420p"
            for shade in (0, 200):
                for _ in range(10):
                    picture = numpy.full((48, 64, 3), shade, numpy.uint8)
                    film.mux(stream.encode(av.VideoFrame.from_ndarray(picture, format="rgb24")))
            film.mux(stream.encode())
        return path

    def test_a_video_is_told_by_pictures_and_words(self):
        item = load(self.film())
        self.assertEqual(item.kind, "video")
        stills = video_files.frames(item.path, 2)
        self.assertEqual(len(stills), 2)
        self.assertTrue(all(picture.startswith(b"\xff\xd8") for _, picture in stills))
        self.assertIn("ไม่มีเสียง", video_files.video_text(item.path, item.name))

    def test_the_pictures_travel_with_the_question_and_the_next_one(self):
        item = load(self.film())
        worker = ChatWorker(object(), [], files=Files((item,), (), str, True))
        self.addCleanup(worker.operation.close)
        context = asyncio.run(worker.attach_context(object(), [Message("user", "มีอะไรในวิดีโอ")]))
        self.assertEqual(len(context[-1].images), video_files.FRAMES["local"])
        self.assertIn("the attached pictures", context[-1].content)
        self.assertEqual(worker.file_pictures, context[-1].images)

    def test_a_broken_video_gives_no_pictures(self):
        self.assertEqual(video_files.frames(str(self.write("x.mp4", "nonsense")), 2), [])


class Search(unittest.TestCase):
    def test_the_question_is_not_cut_inside_a_word(self):
        self.assertEqual(plain_query("ฟุตบอลโลก 2022 ใครชนะ"), "ฟุตบอลโลก 2022 ใครชนะ")
        self.assertEqual(plain_query("สะพานข้ามแม่น้ำแคว ค้นหาให้หน่อย"), "สะพานข้ามแม่น้ำแคว")

    def test_questions_that_lean_on_the_one_before(self):
        for text in ("แล้วรุ่นโปรล่ะ", "เขาเคยกำกับเรื่องอะไรบ้าง", "มันหนักเท่าไหร่", "what about the pro"):
            self.assertTrue(follows(text), text)
        for text in ("ภูเขาที่สูงที่สุดในไทย", "ราคาทองวันนี้", "ใครแต่งพระอภัยมณี"):
            self.assertFalse(follows(text), text)

    def test_pages_about_something_else_and_closed_sites_are_not_opened(self):
        class Hit(str):
            title = snippet = ""

        good, other, closed = Hit("https://a.example/1"), Hit("https://b.example/2"), Hit("https://www.reddit.com/r/x")
        good.title, other.title, closed.title = "RTX 5080 VRAM", "Cooking pasta", "RTX 5080 VRAM"
        self.assertEqual(promising([other, closed, good], "RTX 5080 VRAM", False), [good])

    def test_a_slow_page_is_not_waited_for(self):
        async def page(seconds, text):
            await asyncio.sleep(seconds)
            return text

        found = asyncio.run(enough_of([page(30, "late"), page(0, "a"), page(0, "b")], 2, bool, grace=0.05))
        self.assertEqual(found, [None, "a", "b"])

    def test_the_words_searched_for_come_from_the_chat(self):
        class Model:
            class profile:
                local = True

            async def stream(self, messages, *, system=None):
                self.asked = messages[-1].content
                yield "iPhone 17 Pro ราคา\nextra"

        context = [Message("user", "iPhone 17 ราคาเท่าไหร่"), Message("assistant", "29,900"), Message("user", "แล้วรุ่นโปรล่ะ")]
        model, worker = Model(), ChatWorker(None, context)
        self.addCleanup(worker.operation.close)
        words = asyncio.run(worker.search_words(model, "แล้วรุ่นโปรล่ะ", context, False))
        self.assertEqual(words, "iPhone 17 Pro ราคา")
        self.assertIn("iPhone 17 ราคาเท่าไหร่", model.asked)
        online = asyncio.run(worker.search_words(None, "แล้วรุ่นโปรล่ะ", context, True))  # Its requests are kept for answers
        self.assertTrue(online.startswith("iPhone 17 ราคาเท่าไหร่"), online)
        self.assertEqual(asyncio.run(worker.search_words(None, "ราคาทองวันนี้", context[:1], False)), "")


class Fitting(unittest.TestCase):
    def test_a_request_that_is_too_long_loses_the_oldest_first(self):
        turns = [{"role": role, "content": text} for role, text in (("system", "s"), ("user", "1"), ("assistant", "2"), ("user", "3"))]
        self.assertEqual([t["content"] for t in lighter(turns, "chat")], ["s", "3"])
        self.assertIsNone(lighter([turns[0], turns[3]], "chat"))
        long = [turns[0], {"role": "user", "content": "a" * 5000 + "question"}]
        self.assertIsNone(lighter(long, "chat"))  # The user's own words are never cut
        cut = lighter(long, "search")[1]["content"]
        self.assertLess(len(cut), 4000)
        self.assertTrue(cut.endswith("question"))

    def test_the_length_a_person_asks_for(self):
        self.assertIn("3 ประโยค", brevity.exact_hint("อธิบายบล็อกเชนไม่เกิน 3 ประโยค"))
        self.assertEqual(brevity.exact_hint("อธิบายบล็อกเชน"), "")
        self.assertIn("the notes and the attached pictures only", final_prompt("q", "n", [], 2))


class AskingBack(unittest.TestCase):
    def test_words_before_a_question_with_choices_are_kept_as_its_note(self):
        found = asking.parse("ขอถามก่อนนะคะ\n\nASK: สัปดาห์ไหนคะ\n- สัปดาห์นี้\n- สัปดาห์หน้า")
        self.assertEqual((found.text, found.options, found.note), ("สัปดาห์ไหนคะ", ("สัปดาห์นี้", "สัปดาห์หน้า"), "ขอถามก่อนนะคะ"))
        self.assertIsNone(asking.parse("รูปแบบคือ\nASK: คำถาม"))

    def answer(self, question, local=True):
        class Model:
            class profile:
                pass

            asked = []

            async def stream(self, messages, *, system=None):
                self.asked.append(messages[-1].content)
                yield "โมจิค่ะ" if asking.ANSWER_NOW in messages[-1].content else "ASK: ชื่อไหนคะ\n- โมจิ\n- มิ้นท์"

        Model.profile.local = local
        model = Model()
        context = [Message("user", question)]
        worker = ChatWorker(model, context)
        self.addCleanup(worker.operation.close)
        worker.question = question
        asyncio.run(worker.stream_answer(model, context))
        return worker.answer(), len(model.asked)

    def test_a_question_gets_an_answer_and_an_unclear_order_may_be_asked_about(self):
        self.assertEqual(self.answer("แมวฉันชื่ออะไรนะ"), ("โมจิค่ะ", 2))
        self.assertEqual(self.answer("ส่งให้เขา")[1], 1)
        self.assertEqual(self.answer("แมวฉันชื่ออะไรนะ", local=False)[1], 1)  # An online request is not spent twice


if __name__ == "__main__":
    unittest.main()
