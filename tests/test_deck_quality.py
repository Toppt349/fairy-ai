"""Three faults seen in a real deck: empty "number" cards, too few slides, and weak evidence with a guessed reading."""

import json
import unittest
from unittest.mock import patch

from fairy import deck_agent, deck_sources
from fairy.deck_model import Brief, clean_slide
from fairy.deck_sources import Dataset, Evidence, Reference
from tests.test_deck import DATASET, WIKI, FakeModel


def dataset(*values):
    labels = tuple(str(2016 + i) for i in range(len(values)))
    return Dataset("ประชากร (Thailand)", "คน", labels, tuple(map(float, values)), DATASET.reference)


class StatsTests(unittest.TestCase):
    def slide(self, *pairs):
        stats = [{"value": v, "label": label} for v, label in pairs]
        return clean_slide({"layout": "stats", "title": "ตัวเลข", "stats": stats})

    def test_cards_without_numbers_become_words(self):
        slide = self.slide(("Population", "Definition of Population"), ("Dynamics", "Field"))
        fixed = deck_agent.numbers_only(slide)
        self.assertEqual(fixed.layout, "bullets")
        self.assertEqual(fixed.stats, ())
        self.assertIn("Definition of Population: Population", fixed.bullets)

    def test_cards_with_numbers_stay_and_wordy_ones_leave(self):
        slide = self.slide(("66 ล้าน", "คน"), ("มาก", "ความหนาแน่น"), ("77", "จังหวัด"))
        fixed = deck_agent.numbers_only(slide)
        self.assertEqual(fixed.layout, "stats")
        self.assertEqual([v for v, _ in fixed.stats], ["66 ล้าน", "77"])

    def test_whole_numbers_lose_their_zero_decimals(self):
        fixed = deck_agent.numbers_only(self.slide(("70,859,841.00", "ก"), ("1.005", "ข")))
        self.assertEqual([v for v, _ in fixed.stats], ["70,859,841", "1.005"])

    def test_other_layouts_are_untouched(self):
        slide = clean_slide({"title": "t", "bullets": ["ก", "ข"]})
        self.assertIs(deck_agent.numbers_only(slide), slide)


class TrendTests(unittest.TestCase):
    def test_a_rise_then_a_fall_is_not_called_slight_swings(self):
        words = deck_agent.trend_words(dataset(70859841, 71500000, 71735329, 71619863), "th")
        for part in ("2016", "70,859,841", "2018", "71,735,329", "2019", "71,619,863", "ลดลง"):
            self.assertIn(part, words)

    def test_rising_falling_dipping_and_flat(self):
        self.assertIn("เพิ่มขึ้น", deck_agent.trend_words(dataset(1, 2, 3), "th"))
        self.assertIn("ลดลง", deck_agent.trend_words(dataset(3, 2, 1), "th"))
        self.assertIn("ต่ำสุด", deck_agent.trend_words(dataset(5, 1, 4), "th"))
        self.assertIn("คงที่", deck_agent.trend_words(dataset(4, 4, 4), "th"))
        self.assertIn("rose", deck_agent.trend_words(dataset(1, 2, 3), "en"))
        self.assertIn("1.5", deck_agent.trend_words(dataset(1.5, 2.25, 3), "en"))

    def test_it_fits_the_slide(self):
        words = deck_agent.trend_words(dataset(70859841, 71735329, 71619863), "th")
        self.assertLessEqual(len(words), 130)


class Short(FakeModel):
    """Plans two slides at first; asked for more, it adds what was requested (or repeats)."""

    def __init__(self, extra):
        super().__init__(None)
        self.extra, self.plans = extra, 0

    async def stream(self, messages, *, system=None):
        user = messages[-1].content
        self.asked.append((system, user))
        if system == deck_agent.QUERIES_SYSTEM:
            reply = {"queries": []}
        elif system == deck_agent.PLAN_SYSTEM:
            self.plans += 1
            titles = ["ก", "ข"] if self.plans == 1 else self.extra
            reply = {"title": "ชุด", "slides": [{"layout": "bullets", "title": t} for t in titles]}
        else:
            reply = {"title": "หน้า", "bullets": ["หนึ่ง", "สอง", "สาม"]}
        yield json.dumps(reply, ensure_ascii=False)


class CountTests(unittest.IsolatedAsyncioTestCase):
    async def make(self, model, slides=8):
        brief = Brief("หัวข้อ", slides, "clean", "th")
        return await deck_agent.make_deck(model, brief, None, lambda *_: None, web_ok=False)

    async def test_a_short_plan_is_asked_for_the_rest(self):
        model = Short(["ค", "ง", "จ", "ฉ", "ช", "ซ"])
        result = await self.make(model)
        self.assertEqual(len(result.deck.slides), 8)
        self.assertEqual(model.plans, 2)
        second = [u for s, u in model.asked if s == deck_agent.PLAN_SYSTEM][1]
        self.assertIn("4", second)
        self.assertIn("ก", second)

    async def test_a_model_that_only_repeats_is_not_asked_forever_and_it_is_said(self):
        model = Short(["ก", "ข"])
        result = await self.make(model)
        self.assertEqual(model.plans, 3)
        self.assertEqual(len(result.deck.slides), 4)
        self.assertTrue(any("ได้ 4 จาก 8" in note for note in result.notes))

    async def test_a_slide_with_only_invented_numbers_keeps_its_place(self):
        class Invented(Short):
            async def stream(self, messages, *, system=None):
                if system and "ONE slide" in system:
                    yield json.dumps({"title": "t", "stats": [{"value": "999", "label": "x"}] * 2})
                    return
                async for part in super().stream(messages, system=system):
                    yield part

        model = Invented(["ค", "ง", "จ", "ฉ", "ช", "ซ"])
        original = model.stream

        async def stats_plan(messages, *, system=None):
            async for part in original(messages, system=system):
                if system == deck_agent.PLAN_SYSTEM:
                    part = part.replace('"bullets"', '"stats"')
                yield part

        model.stream = stats_plan
        with patch.object(deck_agent, "gather") as gather:
            gather.return_value = Evidence([WIKI], [], [])
            result = await self.make(model)
        self.assertEqual(len(result.deck.slides), 8)
        self.assertNotIn("999", str(result.deck))


class WikipediaTests(unittest.IsolatedAsyncioTestCase):
    async def test_every_article_comes_with_text_and_lists_come_last(self):
        asked = []

        async def fake(url, params):
            asked.append(params)
            if "titles" in params:
                title = params["titles"]
                return {"query": {"pages": [{"title": title, "extract": title + " ฉบับเต็ม " * 5}]}}
            pages = []
            for index, title in enumerate(
                (
                    "รายชื่อเทศบาลตามประชากร",
                    "ศาสนาในประเทศไทย",
                    "ประชากรของประเทศไทย",
                    "การเปลี่ยนแปลงของภาษา",
                    "ความหนาแน่นประชากร",
                ),
                1,
            ):
                pages.append(
                    {
                        "title": title,
                        "index": index,
                        "fullurl": f"https://th.wikipedia.org/wiki/{index}",
                        "extract": "คำนำ " + title,
                    }
                )
            return {"query": {"pages": pages}}

        with patch.object(deck_sources, "wikimedia_json", fake):
            found = await deck_sources.wikipedia_pages(None, "ประชากรของประเทศไทย", limit=2)
        titles = [ref.title for ref, _ in found]
        self.assertEqual(titles[0], "ประชากรของประเทศไทย — Wikipedia")
        self.assertEqual(titles[1], "ความหนาแน่นประชากร — Wikipedia")
        self.assertNotIn("รายชื่อ", " ".join(titles))
        self.assertEqual(asked[0]["exintro"], 1)  # Otherwise only one article has any text
        self.assertTrue(all("ฉบับเต็ม" in ref.text for ref, _ in found))
        self.assertIsInstance(found[0][0], Reference)


if __name__ == "__main__":
    unittest.main()
