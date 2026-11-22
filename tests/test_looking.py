import unittest

from fairy.looking import wants_screen

LOOK = [
    # Asking to see the screen
    "ดูหน้าจอหน่อย",
    "ดูหน้าจอตอนนี้",
    "ช่วยดูจอผมหน่อย",
    "หน้าจอตอนนี้มีอะไรบ้าง",
    "บนหน้าจอมีอะไร",
    "อ่านหน้าจอให้หน่อย",
    "what's on my screen",
    "look at my screen",
    "can you read my screen",
    "what is on the screen right now",
    # Pointing at something on it
    "ตรงนี้แปลว่าอะไร",
    "ตรงนี้คืออะไร",
    "error นี้แก้ยังไง",
    "ข้อความนี้หมายความว่าอะไร",
    "ช่วยแปลข้อความนี้หน่อย",
    "ปุ่มนี้ใช้ทำอะไร",
    "อธิบายตารางนี้ให้หน่อย",
    "สรุปหน้านี้ให้หน่อย",
    "อ่านอีเมลนี้ให้หน่อย",
    "โค้ดนี้ผิดตรงไหน",
    "แจ้งเตือนนี้ปลอดภัยไหม",
    "what does this error say",
    "what does this mean here",
    "translate this message",
    "explain this error",
    "why is this popup showing",
    "what's this button",
    # Missing tone marks and slips
    "ตรงนีแปลวาอะไร",
    "ดูหนาจอหนอย",
    "errorนี้แกยังไง",
    "ขอความนีหมายความวาอะไร",
]
NOT_LOOK = [
    # Ordinary conversation, including words that look similar
    "วันนี้อากาศดีมาก",
    "ตอนนี้กี่โมงแล้ว",
    "ช่วยอธิบายเรื่อง API หน่อย",
    "แนะนำเพลงหน่อย",
    "ปีนี้มีเทศกาลอะไรบ้าง",
    "คืนนี้กินอะไรดี",
    "อันนี้ดีไหม",  # Too vague: the model is taught to ask first
    "ตรงนี้",
    "แปลประโยคนี้เป็นอังกฤษ: ฉันหิวข้าว",
    "ช่วยดูโค้ดที่ฉันวางให้หน่อย",
    "จอคอมราคาเท่าไหร่",
    "ซื้อจอใหม่ดีไหม",
    "หน้าจอมือถือรุ่นไหนสวย",
    "what is a screen reader",
    "I love this song",
    "how do I translate text in Excel",
    "screen time limits for kids",
    "the error rate is 5 percent",
    # Not a pointing question at all
    "https://example.com/page ตรงนี้แปลว่าอะไร",
    "ตรงนี้แปลว่าอะไร " + "ก" * 200,
    "",
]


class LookingTests(unittest.TestCase):
    def test_words_that_mean_the_screen_are_recognised(self):
        missed = [text for text in LOOK if not wants_screen(text)]
        self.assertEqual(missed, [])

    def test_ordinary_sentences_and_vague_ones_are_left_alone(self):
        wrong = [text for text in NOT_LOOK if wants_screen(text)]
        self.assertEqual(wrong, [])


if __name__ == "__main__":
    unittest.main()
