import unittest
from urllib.parse import parse_qs, unquote, urlsplit

from fairy import drafts


class Parse(unittest.TestCase):
    def test_a_draft_block_is_read(self):
        reply = "นี่ค่ะ\n```draft\nto: boss@example.com\nsubject: ขอลาพัก\n\nเรียนคุณสมชาย\nขอลาวันศุกร์ครับ\n```\nแก้ได้นะคะ"
        draft = drafts.parse(reply)
        self.assertEqual(
            draft, drafts.Draft("boss@example.com", "ขอลาพัก", "เรียนคุณสมชาย\nขอลาวันศุกร์ครับ")
        )

    def test_no_block_or_a_block_without_headers(self):
        self.assertIsNone(drafts.parse("ไม่มีร่าง"))
        self.assertIsNone(drafts.parse(""))
        draft = drafts.parse("```draft\nสวัสดีครับ\nยินดีที่ได้รู้จัก\n```")
        self.assertEqual((draft.to, draft.subject, draft.body), ("", "", "สวัสดีครับ\nยินดีที่ได้รู้จัก"))

    def test_the_first_of_two_blocks_wins(self):
        reply = "```draft\nto: a@b.co\nsubject: one\n\nx\n```\n```draft\nto: c@d.co\nsubject: two\n\ny\n```"
        self.assertEqual(drafts.parse(reply).subject, "one")

    def test_wanted(self):
        for text in (
            "ช่วยร่างอีเมลขอลาหน่อย",
            "เขียนจดหมายถึงเจ้าของบ้าน",
            "draft an email to my boss",
            "write a letter",
        ):
            self.assertTrue(drafts.wanted(text), text)
        for text in ("อีเมลของฉันคืออะไร", "สวัสดี", "write a function"):
            self.assertFalse(drafts.wanted(text), text)


class Mailto(unittest.TestCase):
    def test_the_link_round_trips_thai_and_newlines(self):
        draft = drafts.Draft("boss@example.com", "ขอลาพัก & พักผ่อน", "บรรทัดหนึ่ง\nบรรทัดสอง")
        link = drafts.mailto(draft)
        self.assertTrue(link.startswith("mailto:boss@example.com?"))
        query = parse_qs(urlsplit(link).query)
        self.assertEqual(query["subject"], ["ขอลาพัก & พักผ่อน"])
        self.assertEqual(query["body"], ["บรรทัดหนึ่ง\r\nบรรทัดสอง"])

    def test_a_header_injection_in_the_recipient_is_not_passed_on(self):
        for bad in (
            "a@b.co,evil@x.co",
            "a@b.co\nbcc: evil@x.co",
            "a@b.co;c@d.co",
            "a@b.co?cc=evil@x.co&",
            "<a@b.co>",
        ):
            link = drafts.mailto(drafts.Draft(bad, "s", "b"))
            self.assertTrue(link.startswith("mailto:?subject="), (bad, link))
            self.assertIn("recipient", drafts.warnings(drafts.Draft(bad, "s", "b")))
        self.assertEqual(
            unquote(drafts.mailto(drafts.Draft("", "s", "b"))).split("?")[0], "mailto:"
        )

    def test_a_long_body_is_cut_and_warned(self):
        draft = drafts.Draft("a@b.co", "s", "x" * 5000)
        self.assertLess(len(drafts.mailto(draft)), 1700)
        self.assertIn("long", drafts.warnings(draft))


class Warnings(unittest.TestCase):
    def test_a_link_the_user_did_not_mention_is_flagged(self):
        draft = drafts.Draft("a@b.co", "s", "ดูที่ https://evil.example/pay")
        self.assertIn("link", drafts.warnings(draft, "ขอให้ร่างเมลถึงลูกค้า"))
        self.assertNotIn("link", drafts.warnings(draft, "แนบลิงก์ https://evil.example/pay ด้วย"))
        self.assertEqual(drafts.warnings(drafts.Draft("a@b.co", "s", "ไม่มีลิงก์")), [])

    def test_there_is_no_sending_code(self):
        import inspect

        source = inspect.getsource(drafts).lower()
        for word in ("smtplib", "sendmail", "send_message", "requests.post", "urlopen"):
            self.assertNotIn(word, source)


if __name__ == "__main__":
    unittest.main()
