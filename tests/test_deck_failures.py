"""A model that fails halfway must not cost the whole presentation."""

import asyncio
import json
import unittest
from unittest.mock import patch

from fairy import deck_agent
from fairy.core import Failure, FairyError
from fairy.deck_model import Brief

TITLES = ["ก", "ข", "ค", "ง", "จ", "ฉ"]


class Flaky:
    """Fails the slide requests whose running number is listed (counting from 1)."""

    def __init__(self, bad=(), code=Failure.UNAVAILABLE, plan_fails=0):
        self.bad, self.code, self.plan_fails = set(bad), code, plan_fails
        self.slide_calls = self.plan_calls = 0

    async def stream(self, messages, *, system=None):
        if system == deck_agent.PLAN_SYSTEM:
            self.plan_calls += 1
            if self.plan_calls <= self.plan_fails:
                raise FairyError(self.code)
            slides = [{"layout": "bullets", "title": t, "goal": "เป้า " + t} for t in TITLES]
            yield json.dumps({"title": "ชุด", "slides": slides}, ensure_ascii=False)
            return
        self.slide_calls += 1
        if self.slide_calls in self.bad:
            raise FairyError(self.code)
        yield json.dumps({"title": "หน้า", "bullets": ["หนึ่ง", "สอง", "สาม"]}, ensure_ascii=False)


class FailureTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        waiting = patch.object(deck_agent, "RETRY_SECONDS", 0)
        waiting.start()
        self.addCleanup(waiting.stop)

    async def make(self, model):
        brief = Brief("หัวข้อ", 8, "clean", "th")
        return await deck_agent.make_deck(model, brief, None, lambda *_: None, web_ok=False)

    def written(self, result):
        return [s for s in result.deck.slides if len(s.bullets) == 3]

    async def test_one_lost_reply_is_asked_again_and_nothing_is_lost(self):
        model = Flaky(bad={2})
        result = await self.make(model)
        self.assertEqual(len(self.written(result)), 6)
        self.assertEqual(model.slide_calls, 7)
        self.assertFalse(any("โมเดลเขียนไม่ได้" in n for n in result.notes))

    async def test_a_slide_that_keeps_failing_keeps_its_title_and_the_rest_go_on(self):
        result = await self.make(Flaky(bad={2, 3}))
        self.assertEqual(len(result.deck.slides), 8)
        self.assertEqual(len(self.written(result)), 5)
        self.assertEqual(result.deck.slides[2].title, "ข")
        self.assertTrue(any("สไลด์ 3" in n for n in result.notes))

    async def test_a_dead_model_is_not_asked_for_every_remaining_slide(self):
        model = Flaky(bad=set(range(3, 99)))
        result = await self.make(model)
        self.assertEqual(len(result.deck.slides), 8)
        self.assertEqual(len(self.written(result)), 2)
        self.assertEqual(model.slide_calls, 2 + 3 * 2)  # Three slides tried twice, then no more
        self.assertTrue(any("หยุดเรียกโมเดล" in n for n in result.notes))

    async def test_when_nothing_could_be_written_the_error_is_shown(self):
        with self.assertRaises(FairyError) as caught:
            await self.make(Flaky(bad=set(range(1, 99))))
        self.assertEqual(caught.exception.code, Failure.UNAVAILABLE)

    async def test_the_plan_is_retried_once_and_then_the_error_is_shown(self):
        self.assertIsNotNone(await self.make(Flaky(plan_fails=1)))
        model = Flaky(plan_fails=2)
        with self.assertRaises(FairyError):
            await self.make(model)
        self.assertEqual(model.plan_calls, 2)

    async def test_a_wrong_key_is_not_retried(self):
        model = Flaky(plan_fails=9, code=Failure.AUTH)
        with self.assertRaises(FairyError):
            await self.make(model)
        self.assertEqual(model.plan_calls, 1)

    async def test_stop_still_stops(self):
        class Stopped(Flaky):
            async def stream(self, messages, *, system=None):
                if system != deck_agent.PLAN_SYSTEM:
                    raise asyncio.CancelledError
                async for part in super().stream(messages, system=system):
                    yield part

        with self.assertRaises(asyncio.CancelledError):
            await self.make(Stopped())


if __name__ == "__main__":
    unittest.main()
