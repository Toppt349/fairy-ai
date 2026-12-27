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


SUM_UP = re.compile(
    r"สรุป(?!ว่า|แล้ว|คือ|กำไร|ราคา|ยอด)|ย่อ(?:ความ|ให้|หน่อย)|จับใจความ|ใจความสำคัญ|ประเด็นสำคัญ|\bsummar(?:y|i[sz]e)|\btl;?dr\b", re.I
)
LEAD = "ประโยคแรกบอกผลลัพธ์หรือปัญหาที่ใหญ่ที่สุดเลย แล้วตามด้วยข้อ ๆ ไม่เกิน 6 ข้อ"
SUM_UP_HINT = (
    f"\n\n(วิธีสรุป: {LEAD} เรียงจากสำคัญมากไปน้อย แต่ละข้อเป็นประโยคเดียวที่รวมเรื่องที่เกี่ยวกันไว้ด้วยกัน "
    "อ่านเนื้อหาให้จบก่อน แล้วเก็บให้ครบทั้งผลลัพธ์ ปัญหา ตัวเลข วันที่ คนรับผิดชอบ ข้อควรระวัง และเรื่องที่ยังค้าง "
    "ถ้าคนเสนอหลายทาง ให้บอกทางที่ตกลงกันสุดท้าย เรื่องปกติที่ไม่มีผลอะไรให้ข้าม พูดแต่ละเรื่องครั้งเดียว "
    "ใส่เฉพาะสิ่งที่มีในเนื้อหา ตัวเลขให้ลอกมาตรง ๆ ห้ามบวกลบเอง งานที่ไม่ได้บอกว่าใครทำห้ามเดาชื่อ "
    "ไม่ต้องมีคำนำ หัวข้อ หรือประโยคปิดท้าย)"
)


ITEMS = re.compile(r"(\d+|หนึ่ง|สอง|สาม|สี่|ห้า)\s*(?:ข้อ|ประเด็น|หัวข้อ)|\b(\d+|two|three|four|five)\s+(?:points|bullets|items)\b", re.I)


def sum_up_hint(prompt: str) -> str:
    """How to sum up, for the model only: small ones list trifles first and say the same thing twice."""
    if not SUM_UP.search(prompt or ""):
        return ""
    count = ITEMS.search(prompt[:80]) or ITEMS.search(prompt[-80:])  # The order, not the text it is about
    if not count:
        return SUM_UP_HINT
    return SUM_UP_HINT.replace(LEAD, f"ตอบ {count[1] or count[2]} ข้อพอดีตามที่ผู้ใช้สั่ง ไม่มีประโยคนำ")


THINK_FIRST = re.compile(r"คิด(?:ให้)?(?:ดี|รอบคอบ|ละเอียด|ก่อนตอบ|หนัก)|ใช้ความคิด|\bthink (?:hard|carefully|it through|first)", re.I)
REASONING = re.compile(
    r"วิเคราะห์|เปรียบเทียบ|ข้อดี.{0,8}ข้อเสีย|วางแผน|จัดตาราง|จัดลำดับ|ก่อนหลัง|เงื่อนไข|ตรรกะ|ปริศนา|ปัญหาเชาวน์|พูดจริง|โกหก|"
    r"สาเหตุ|เพราะอะไร|น่าจะ(?:เป็น|เกิด)|ทำไม(?!เธอ|คุณ)|ถ้า.{4,}(?:ไหม|อะไร|เท่า|กี่|ใคร|ยังไง|อย่างไร)|"
    r"ควร.{0,40}(?:หรือ|ไหม|ไหน|เมื่อไ|กี่|ก่อน|ดี)|เลือก.{0,30}(?:ไหน|ให้|ดี)|อันไหน|ตัวไหน|คุ้ม|(?:สูง|เตี้ย|มาก|น้อย|เร็ว|ช้า|หนัก|เบา|แก่|เด็ก)กว่า|"
    r"(?:ติดกับ|ทางซ้าย|ทางขวา|คนที่|อันดับ).{0,60}ใคร|"
    r"\b(?:analy[sz]e|compare|pros and cons|trade-?offs?|which (?:one|is)|why|what if|should i|logic|puzzle|plan)\b",
    re.I,
)


# "นิยายอยู่บนสุด การ์ตูนอยู่ใต้ตำรา พจนานุกรมอยู่ล่างสุด ชั้นที่สามเป็นอะไร": three things told, then asked about
FACTS_THEN_QUESTION = re.compile(r"^(?:[^\s?]{6,}\s+){3,}[^?]*(?:ใคร|อะไร|ไหน|กี่|เท่าไ|ยังไง)[^\s]{0,12}\??$")


def thinks_first(prompt: str) -> bool:
    """Whether the user asks outright for thinking."""
    return bool(THINK_FIRST.search(prompt or ""))


def takes_thought(prompt: str) -> bool:
    """Whether an answer gets better when a local model thinks before it: conditions, choices, causes, puzzles."""
    text = " ".join((prompt or "").split())
    if thinks_first(text):
        return True
    return len(text) >= 25 and not SUM_UP.search(text) and bool(REASONING.search(text) or FACTS_THEN_QUESTION.search(text))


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
