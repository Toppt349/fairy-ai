"""An online chat model that is out of requests or silent: the model on this PC answers, and no request is wasted."""

import asyncio
import json
import tempfile
import unittest
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx

from fairy import control_model, providers, worker
from fairy.core import DEFAULT_ENDPOINTS, Failure, FairyError, Message, Profile, Provider
from fairy.local_llm import Running
from fairy.providers import ChatProvider
from fairy.research import decide, worth_checking
from fairy.usage import Call
from fairy.worker import ChatWorker
from tests import test_desktop as desktop
from tests.test_control_model import FakeLibrary

ONLINE = Profile.checked(Provider.GEMINI, DEFAULT_ENDPOINTS[Provider.GEMINI], "gem")
ASK = [Message("user", "ช่วยแต่งคำอวยพรสั้น ๆ")]


def day_is_used_up():
    body = [{"error": {"code": 429, "details": [{"retryDelay": "75494s"}]}}]  # As Google sent it on 2026-12-24
    return httpx.Response(429, json=body)


def says(*words):
    events = [{"choices": [{"delta": {"content": word}}]} for word in words]
    events.append({"choices": [{"delta": {}, "finish_reason": "stop"}]})
    return httpx.Response(200, text="".join(f"data: {json.dumps(e)}\n\n" for e in events))


class Net:
    """Both models behind one stand-in network: `online` answers for the cloud, this PC always says the same."""

    def __init__(self, online):
        self.online, self.cloud, self.pc = online, [], []
        self.transport = httpx.MockTransport(self.reply)

    async def reply(self, request):
        body = json.loads(request.content)
        if request.url.host == "127.0.0.1":
            self.pc.append(body)
            return says("จาก", "เครื่องนี้")
        self.cloud.append(body)
        answer = self.online()
        return await answer if asyncio.iscoroutine(answer) else answer


def fake_engine(folder, **sizes):
    library = FakeLibrary(folder, **sizes)
    library.engine_exe = lambda engine: Path("llama-server.exe")
    return SimpleNamespace(
        library=library,
        catalog=SimpleNamespace(engine=None),
        card_memory=lambda: 100,
        ensure=lambda name, cancel=None: Running("http://127.0.0.1:9/v1", "key", "CPU", 8192),
        running=lambda name: True,
        status=lambda: None,
        stats=lambda: None,
        close=lambda: None,
    )


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.engine = fake_engine(folder.name, **{"Holo-3.1-4B": 70, "small": 20, "fits": 60, "huge": 90})
        for stand_in in (
            patch.dict(providers.RESTING, clear=True),
            patch("fairy.control_model.screen_covered", return_value=False),
        ):
            stand_in.start()
            self.addCleanup(stand_in.stop)

    def online(self, net, effort="none", secret="test"):
        api = ChatProvider(ONLINE, secret, net.transport, memory_context="ชอบชาเขียว")
        api.effort = effort
        return api

    def ask(self, net, context=ASK, spare=True, **options):
        """Run one chat turn; (worker, steps shown, state)."""
        job = ChatWorker(self.online(net, **options), context)
        if spare:
            pick = partial(control_model.spare, [], self.engine)

            def with_transport(asked):
                other = pick(asked)
                if other:
                    other.transport = net.transport
                return other

            job.spare = with_transport
        steps, ended = [], []
        job.research_step.connect(steps.append)
        job.outcome.connect(lambda state, result: ended.append((state, result)))
        with patch("fairy.worker.errorlog.note"):
            job.run()  # In this thread
        return job, steps, ended[0]


class Thinking(Base):
    def test_the_model_on_this_pc_thinks_as_hard_as_the_online_one_was_asked_to(self):
        for effort, tokens in (("high", 1536), ("none", None)):
            net = Net(day_is_used_up)
            self.ask(net, effort=effort)
            self.assertEqual(net.pc[0].get("thinking_budget_tokens"), tokens)


class Quota(Base):
    def test_a_used_up_day_is_not_asked_again_but_a_short_pause_is(self):
        async def ask(api):
            return [part async for part in api.stream(ASK)]

        net = Net(day_is_used_up)
        for _ in range(3):
            with self.assertRaises(FairyError) as caught:
                asyncio.run(ask(self.online(net)))
            self.assertIs(caught.exception.code, Failure.RATE_LIMIT)
        self.assertEqual(len(net.cloud), 1)
        with self.assertRaises(FairyError):
            asyncio.run(ask(self.online(net, secret="another")))  # A new key has requests of its own
        self.assertEqual(len(net.cloud), 2)
        with patch("fairy.providers.time.monotonic", return_value=providers.time.monotonic() + 3700):
            net.online = lambda: says("กลับมาแล้ว")
            self.assertEqual(asyncio.run(ask(self.online(net))), ["กลับมาแล้ว"])

        providers.RESTING.clear()
        net = Net(lambda: httpx.Response(429, headers={"Retry-After": "20"}))
        for _ in range(2):
            with self.assertRaises(FairyError):
                asyncio.run(ask(self.online(net)))
        self.assertEqual(len(net.cloud), 2)


class Switching(Base):
    def test_the_model_on_this_pc_answers_when_the_day_is_used_up(self):
        net = Net(day_is_used_up)
        long = [Message("user", "ก" * 4000), Message("assistant", "ข" * 4000)] * 2
        job, steps, (state, _) = self.ask(net, [*long, *ASK])
        self.assertEqual((state, job.answer(), steps), ("complete", "จากเครื่องนี้", ["chat_spare"]))
        self.assertEqual(job.switched.model, "fits")  # The biggest that fits the card, and no screen model
        self.assertEqual([call.model for call in job.provider.calls], ["fits"])
        sent = net.pc[0]["messages"]
        self.assertIn("ชอบชาเขียว", sent[0]["content"])
        self.assertEqual(sent[-1]["content"], ASK[0].content)
        self.assertLess(sum(len(m["content"]) for m in sent[1:]), 10_100)  # Cut to what a small model reads
        self.ask(net)
        self.assertEqual((len(net.cloud), len(net.pc)), (1, 2))  # The second question went straight to this PC

    def test_silence_is_not_waited_out(self):
        async def silent():
            await asyncio.sleep(30)

        with patch.object(worker, "FIRST_WORD_SECONDS", 0.05):
            job, _, (state, _) = self.ask(Net(silent))
            self.assertEqual((state, job.answer()), ("complete", "จากเครื่องนี้"))

            async def slow_but_there():
                async def body():
                    yield b'data: {"choices": [{"delta": {"content": "one "}}]}\n\n'
                    await asyncio.sleep(0.2)
                    yield b'data: {"choices": [{"delta": {"content": "two"}, "finish_reason": "stop"}]}\n\n'

                return httpx.Response(200, content=body())

            job, steps, _ = self.ask(Net(slow_but_there))
            self.assertEqual((job.answer(), steps), ("one two", []))

            async def thinking():
                await asyncio.sleep(0.2)
                return says("คิดแล้ว")

            self.assertEqual(self.ask(Net(thinking), effort="high")[0].answer(), "คิดแล้ว")

    def test_what_does_not_switch(self):
        refused = Net(lambda: httpx.Response(401))
        self.assertEqual(self.ask(refused)[2], ("error", Failure.AUTH))  # The user has to mend the key
        self.assertEqual(self.ask(Net(day_is_used_up), spare=False)[2], ("error", Failure.RATE_LIMIT))
        providers.RESTING.clear()

        def cut():
            return httpx.Response(200, text='data: {"choices": [{"delta": {"content": "ครึ่ง"}}]}\n\ndata: {"error": 1}\n\n')

        job, steps, ended = self.ask(Net(cut))
        self.assertEqual((job.answer(), steps, ended), ("ครึ่ง", [], ("error", Failure.UNAVAILABLE)))
        with patch("fairy.control_model.screen_covered", return_value=True):
            net = Net(day_is_used_up)
            self.assertEqual(self.ask(net)[2], ("error", Failure.FULL_SCREEN))
            self.assertEqual(net.pc, [])  # Nothing is loaded over a game
        self.engine.library.items.clear()
        self.assertEqual(self.ask(Net(day_is_used_up))[2], ("error", Failure.RATE_LIMIT))

    def test_the_model_the_user_chats_with_comes_first(self):
        asked = self.online(Net(day_is_used_up))

        def pick(*liked):
            return control_model.spare(liked, self.engine, asked).profile.model

        self.assertEqual((pick("Holo-3.1-4B", "deleted", "huge", "small"), pick("deleted")), ("huge", "fits"))
        self.engine.card_memory = lambda: None
        self.assertEqual(pick(), "small")
        self.engine.library.engine_exe = lambda engine: None
        self.assertIsNone(control_model.spare([], self.engine, asked))


class WhenToSearch(Base):
    def test_a_sum_is_worked_out_and_a_price_is_looked_up(self):
        for text in (
            "ซื้อเสื้อ 3 ตัว ตัวละ 129 บาท ร้านลดให้ 15% แล้วบวก VAT 7% จากราคาหลังลด ต้องจ่ายทั้งหมดกี่บาท",
            "ค่าไฟ 300 หน่วย หน่วยละ 4.2 บาท ต้องจ่ายกี่บาท",
        ):
            self.assertNotEqual(decide(text, "auto"), "search", text)
            self.assertFalse(worth_checking(text), text)
        for text in (
            "iPhone 17 256GB ราคากี่บาท",
            "MacBook ราคา 40000 ลด 10% ตอนนี้กี่บาท",
            "ร้านอาหาร 2 ร้านนี้ราคาต่างกัน 100 หรือเปล่า",
            "24/12/2026 ใครชนะ",
        ):
            self.assertEqual(decide(text, "auto"), "search", text)

    def test_the_rule_for_online_models(self):
        for text in (
            "ใครได้รางวัลโนเบลสาขาวรรณกรรมปี 2026",
            "ภูเขาที่สูงที่สุดในโลกสูงกี่เมตร",
            "คอนเสิร์ตใหญ่ปีนี้จัดที่ไหน",
            "When does the new Dune film come out",
        ):
            self.assertTrue(worth_checking(text), text)
        for text in (
            "การสังเคราะห์ด้วยแสงคืออะไร อธิบายสั้น ๆ",
            "มะลิอายุมากกว่าก้อง 4 ปี อีก 6 ปีข้างหน้าสองคนอายุรวมกัน 40 ปี ตอนนี้มะลิอายุเท่าไร",
            "แล้วดอยที่สูงที่สุดของที่นั่นชื่ออะไร สูงกี่เมตร",
            "ใครเป็นผู้กำกับเรื่องนี้",
            "ไม่มีใครเข้าใจฉันเลย",
            "เมื่อไหร่จะได้พัก",
            "ควรนอนกี่ชั่วโมง",
        ):
            self.assertFalse(worth_checking(text), text)

    def test_the_online_model_is_not_asked_and_an_empty_search_still_gets_an_answer(self):
        searched = []

        class Search:
            async def run(self, prompt, *_):
                searched.append(prompt)
                return ()

        def ask(question):
            net = Net(lambda: says("ตอบ"))
            job = ChatWorker(self.online(net), [Message("user", question)])
            job.research = (Search(), "auto", "classify", 16, "ยืนยันไม่ได้")
            job.run()
            self.assertEqual((job.answer(), len(net.cloud)), ("ตอบ", 1))  # One request for one question
            return net.cloud[0]["messages"][-1]["content"]

        self.assertEqual(ask("การสังเคราะห์ด้วยแสงคืออะไร"), "การสังเคราะห์ด้วยแสงคืออะไร")
        self.assertEqual(searched, [])
        self.assertIn(worker.UNCONFIRMED, ask("ใครได้รางวัลโนเบลสาขาวรรณกรรมปี 2026"))
        self.assertEqual(len(searched), 1)


class InTheWindow(Base):
    setUpClass = classmethod(desktop.DesktopTests.setUpClass.__func__)
    window = desktop.DesktopTests.window

    def chat(self, net, question, used=()):
        desktop.DesktopTests.setUp(self)
        self.store.record_usage(used)
        self.store.save_settings(ONLINE, "th", "dark")
        for name, value in (("auto_title", "1"), ("think_effort", "none")):
            self.store.set_preference(name, value)
        connect = partial(ChatProvider, transport=net.transport)
        for stand_in in (
            patch("fairy.window.ChatProvider", connect),
            patch("fairy.control_model.ChatProvider", connect),
            patch("fairy.window.shared", return_value=self.engine),
            patch("fairy.providers.shared", return_value=self.engine),
            patch("fairy.worker.errorlog.note"),
            patch.object(self.vault, "read", lambda profile: "" if profile.local else "test"),
        ):
            stand_in.start()
            self.addCleanup(stand_in.stop)
        window = self.window()
        with patch.object(window, "confirm", return_value=True):
            window.input.setPlainText(question)
            window.send()
        desktop.until(lambda: window.worker is None)
        return window

    def test_the_user_sees_which_model_answered_and_the_chat_is_named_here(self):
        net = Net(day_is_used_up)
        used = [Call(1, 1, True, 1.0, "control", "small", True)] * 5
        used += [Call(1, 1, True, 1.0, "chat", name, local) for name, local in
                 (("small", True), ("huge", True), ("huge", True), *[("fits", False)] * 9)]  # fmt: skip
        window = self.chat(net, "ช่วยแต่งคำอวยพรสั้น ๆ", used)
        desktop.until(lambda: self.store.conversations()[0].title == "จากเครื่องนี้")
        self.assertEqual(self.store.messages(window.conversation)[-1].content, "จากเครื่องนี้")
        self.assertIn(window.t("chat_spare_by", model="huge"), window.last_reply.usage_line.text())
        self.assertEqual((len(net.cloud), len(net.pc)), (1, 2))  # The answer, and the chat's name

    def test_an_online_chat_costs_one_request(self):
        net = Net(lambda: says("สุขสันต์ค่ะ"))
        window = self.chat(net, "ช่วยแต่งคำอวยพรสั้น ๆ")
        desktop.QTest.qWait(200)
        self.assertEqual((len(net.cloud), len(net.pc)), (1, 0))
        self.assertEqual(self.store.conversations()[0].title, "ช่วยแต่งคำอวยพรสั้น ๆ")
        self.assertNotIn("เครื่อง", window.last_reply.usage_line.text())

    def test_the_chat_says_why_there_is_no_answer(self):
        self.engine.library.items.clear()
        window = self.chat(Net(day_is_used_up), "ช่วยแต่งคำอวยพรสั้น ๆ")
        self.assertIn(window.t.error(Failure.RATE_LIMIT), window.last_reply.toPlainText().replace("\u200b", ""))


if __name__ == "__main__":
    unittest.main()
