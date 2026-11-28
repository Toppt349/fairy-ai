import os
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from fairy.core import Failure, FairyError, Message, Profile, Provider, chat_context
from fairy.credentials import Credentials
from fairy.storage import Storage


class CoreTests(unittest.TestCase):
    def test_endpoints_validate_transport_and_scope(self):
        local = Profile.checked(Provider.LM_STUDIO, " http://LOCALHOST:1234/v1/ ")
        self.assertTrue(local.local)
        self.assertEqual(local.endpoint, "http://127.0.0.1:1234/v1")
        self.assertFalse(Profile.checked(Provider.COMPATIBLE, "https://example.test/v1").local)
        self.assertTrue(Profile.checked(Provider.COMPATIBLE, "http://[::1]:8000/v1").local)
        for provider, endpoint in [
            (Provider.COMPATIBLE, "http://192.168.0.1/v1"),
            (Provider.COMPATIBLE, "https://user:pass@example.test/v1"),
            (Provider.COMPATIBLE, "https://example.test/v1?token=secret"),
            (Provider.COMPATIBLE, "https://example.test:0/v1"),
            (Provider.COMPATIBLE, "https://example.test/v1#"),
            (Provider.COMPATIBLE, "http://127.0.0.1\\@example.test/v1"),
            (Provider.OLLAMA, "https://example.test"),
            (Provider.OPENAI, "https://example.test/v1"),
        ]:
            with self.subTest(endpoint=endpoint), self.assertRaises(FairyError) as error:
                Profile.checked(provider, endpoint)
            self.assertEqual(error.exception.code, Failure.ENDPOINT)

    def test_context_keeps_recent_whole_turn_and_omits_partial_answers(self):
        messages = [
            Message("user", "x" * 12000),
            Message("assistant", "old reply"),
            Message("user", "คำถามแรก"),
            Message("assistant", "partial", "cancelled"),
            Message("user", "คำถามถัดไป"),
            Message("assistant", "คำตอบ"),
        ]
        context = chat_context(messages, "แล้วทำยังไงต่อ")
        self.assertEqual(
            [m.content for m in context], ["คำถามแรก", "คำถามถัดไป", "คำตอบ", "แล้วทำยังไงต่อ"]
        )

    def test_context_keeps_what_fairy_said_first_and_two_remarks_in_a_row(self):
        messages = [
            Message("assistant", "ทักทาย"),
            Message("assistant", "ทักอีกที"),
            Message("user", "ว่าไง"),
            Message("assistant", "ค่ะ"),
        ]
        context = chat_context(messages, "ต่อ")
        self.assertEqual([m.content for m in context], ["ทักทาย", "ทักอีกที", "ว่าไง", "ค่ะ", "ต่อ"])

    def test_cutting_a_long_history_never_leaves_a_reply_without_its_question(self):
        messages = [Message("assistant", "ทัก")] + [
            Message(role, "ก" * 3000) for _ in range(5) for role in ("user", "assistant")
        ]
        context = chat_context(messages, "ถาม")
        self.assertEqual(context[0].role, "user")
        self.assertEqual(context[-1].content, "ถาม")
        self.assertNotIn("ทัก", [m.content for m in context])

    def test_the_latest_unfinished_reply_stays_so_it_can_be_continued(self):
        for status in ("cancelled", "error", "interrupted"):
            messages = [Message("user", "เล่านิทาน"), Message("assistant", "กาลครั้งหนึ่ง", status)]
            context = chat_context(messages, "เล่าต่อ")
            self.assertEqual([m.role for m in context], ["user", "assistant", "user"], status)
            self.assertTrue(context[1].content.startswith("กาลครั้งหนึ่ง"))
            self.assertIn("ยังไม่จบ", context[1].content)  # The model is told it was cut off
        empty = [Message("user", "ถาม"), Message("assistant", "", "error")]
        self.assertEqual([m.content for m in chat_context(empty, "ต่อ")], ["ถาม", "ต่อ"])

    def test_a_very_long_last_reply_keeps_its_end_instead_of_emptying_the_history(self):
        messages = [Message("user", "เขียนโค้ด"), Message("assistant", "ต้น" + "ก" * 20000 + "ท้ายสุด")]
        context = chat_context(messages, "ทำต่อ")
        self.assertEqual([m.role for m in context], ["user", "assistant", "user"])
        self.assertEqual(context[0].content, "เขียนโค้ด")
        self.assertTrue(context[1].content.startswith("…"))
        self.assertTrue(context[1].content.endswith("ท้ายสุด"))
        self.assertLessEqual(sum(len(m.content) for m in context), 12_000)

    def test_storage_reopens_recovers_and_deletes(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "fairy.sqlite3"
            store = Storage(database)
            convo, response = store.begin_turn(None, "สวัสดี Fairy")
            store.finish_turn(response, "พบข้อความนี้", "complete")
            store.begin_turn(convo, "ต่อเลย")
            profile = Profile.checked(Provider.LM_STUDIO, "http://localhost:1234/v1", "model-a")
            store.save_settings(profile, "en", "light")
            store.close()
            reopened = Storage(database)
            try:
                self.assertEqual(reopened.profile(Provider.LM_STUDIO), profile)
                self.assertEqual(reopened.preference("language"), "en")
                self.assertEqual(reopened.preference("theme"), "light")
                self.assertEqual(reopened.conversations("ข้อความ")[0].id, convo)
                self.assertEqual(reopened.messages(convo)[-1].status, "interrupted")
                reopened.delete(convo)
                self.assertEqual(reopened.messages(convo), [])
                self.assertEqual(reopened.conversations(), [])
                new_convo, _ = reopened.begin_turn(None, "ใหม่")
                self.assertGreater(new_convo, convo)
            finally:
                reopened.close()

    @unittest.skipUnless(os.name == "nt", "Windows Credential Manager required")
    def test_credential_scoped_by_endpoint_and_removable(self):
        vault = Credentials(f"FairyAI-Test-{uuid4()}")
        first = Profile.checked(Provider.COMPATIBLE, "https://one.example.test/v1", "model-a")
        second = Profile.checked(Provider.COMPATIBLE, "https://two.example.test/v1")
        try:
            self.assertEqual(vault.read(first), "")
            vault.write(first, "test-credential-value")
            self.assertEqual(vault.read(first), "test-credential-value")
            self.assertEqual(vault.read(second), "")
        finally:
            vault.delete(first)
        self.assertEqual(vault.read(first), "")
