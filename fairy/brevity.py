"""Keep answers to small talk short, whatever the model likes to write.

The limit is enforced while the answer arrives: past it, the answer ends at the next sentence and the
model is asked for no more. Anything that asks for content (explaining, writing, steps) is never cut.
"""

import re

SMALL_TALK, SHORT_SETTING = 200, 500  # Characters before the answer is brought to an end
MAX_PROMPT = 80
CHAT = re.compile(
    r"สวัสดี|หวัดดี|ดีจ้า|ดีค่ะ|ดีครับ|ฮัลโหล|อรุณสวัสดิ์|ราตรีสวัสดิ์|ฝันดี|บาย|ลาก่อน|ขอบคุณ|ขอบใจ|"
    r"กินข้าว|กินอะไรยัง|ทำอะไรอยู่|ทำไรอยู่|สบายดี|เป็นไง|เหนื่อย|ง่วง|เบื่อ|หิว|ดีใจ|สนุก|ร้อนจัง|หนาวจัง|"
    r"โอเค|เก่ง|น่ารัก|รักนะ|คิดถึง|ฮ่า|555|"
    r"^\s*(?:hi|hey|hello|thanks|thank you|bye|good (?:morning|night)|ok(?:ay)?)\b",
    re.I,
)
WANTS_MORE = re.compile(
    r"อธิบาย|ทำไม|ยังไง|อย่างไร|วิธี|สรุป|เปรียบเทียบ|รายการ|ลิสต์|ขั้นตอน|แนะนำ|เขียน|แต่ง|แปล|เล่า|สูตร|"
    r"โค้ด|กราฟ|สไลด์|ตาราง|ละเอียด|ยาว|หลาย|บอก|สอน|ช่วย|ขอ(?!บ|ง|โทษ)|คิด(?:ให้|ไอเดีย)|ไฟล์|รูป|ข้อ|"
    r"ฟีเจอร์|ความสามารถ|เครื่องมือ|ทำ(?:อะไร|ไร)ได้|"
    r"explain|how|why|list|write|code|summar|compare|steps|detail|translate|recipe|idea|help|tell|"
    r"features?|capabilit|what can you do",
    re.I,
)
ENDING = re.compile(r"(?:[.!?…]|ค่ะ|คะ|ครับ|นะคะ|จ้า|จ้ะ)(?=\s|$)|\n")


IN_FULL = re.compile(r"อธิบาย|ละเอียด|ยาว ?ๆ|ทีละขั้น|\bexplain\b|in detail|step by step", re.I)
FULL_HINT = "\n\n(ผู้ใช้ขอคำอธิบาย ตอบให้ละเอียดครบถ้วน ยาวได้เท่าที่จำเป็น)"


def full_hint(prompt: str) -> str:
    """A reminder for the model, not stored, when the user asks outright for a full explanation."""
    return FULL_HINT if IN_FULL.search(prompt or "") else ""


EXACT = re.compile(
    r"(?:ไม่เกิน|แค่|เพียง|สั้น ?ๆ ?|ใน|เป็น|เอา|ขอ)?\s*(?:\d+|หนึ่ง|สอง|สาม|สี่|ห้า)\s*(?:ประโยค|บรรทัด|ย่อหน้า|คำ(?!ถาม|ตอบ|สั่ง|นวณ))"
    r"(?:เดียว)?|(?:ประโยค|บรรทัด|คำ|ย่อหน้า)เดียว|\b(?:in|at most|only|max)\s+(?:\d+|one|two|three)\s+(?:sentences?|lines?|words?)\b",
    re.I,
)


def exact_hint(prompt: str) -> str:
    """A reminder for the model, not stored, when the user says how long the answer may be."""
    found = EXACT.search(prompt or "")
    if not found:
        return ""
    return f"\n\n(ความยาวที่ผู้ใช้กำหนดคือ “{found[0].strip()}” ทำตามนั้นพอดี ไม่มีหัวข้อ คำนำ หรือประโยคปิดท้ายเพิ่ม)"


def limit_for(prompt: str, detail: str) -> int:
    """How many characters an answer to this may run to before it is wound up; 0 means no limit."""
    text = " ".join(prompt.split())
    if detail == "detailed" or len(text) > MAX_PROMPT or WANTS_MORE.search(text):
        return 0
    if CHAT.search(text):
        return SMALL_TALK
    return SHORT_SETTING if detail == "short" else 0


class Brake:
    """Passes an arriving answer through until it is long enough, then ends it tidily."""

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.said = ""

    def take(self, piece: str) -> tuple[str, bool]:
        """(what to show of this piece, whether the answer ends here)."""
        before = len(self.said)
        self.said += piece
        if not self.limit or "```" in self.said or len(self.said) <= self.limit:
            return piece, False
        for found in ENDING.finditer(self.said, max(before - 6, self.limit * 3 // 5)):
            # A word at the very end may still be growing, so wait for what follows it.
            if found.end() < len(self.said) and found.end() >= before:
                return self.said[before : found.end()].rstrip(), True
        if len(self.said) < 2 * self.limit:
            return piece, False
        space = self.said.rfind(" ", before, 2 * self.limit)
        return self.said[before : space if space > before else before].rstrip() + " …", True
