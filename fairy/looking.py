"""When the words themselves say "look at my screen", Fairy can look without being told by a key.

Only clear cases count: asking to see the screen ("ดูหน้าจอ", "what's on my screen"), or pointing at
something on it and asking about it ("ตรงนี้แปลว่าอะไร", "error นี้แก้ยังไง", "translate this").
Vague ones ("อันนี้ดีไหม") are left to the model, which is taught to ask first. Tone marks may be
missing, like in the rest of Fairy's command understanding: the rules and the message are both
matched without tone marks.
"""

import re

from . import tolerant

TONES = str.maketrans("", "", "่้๊๋")  # Tone marks, which people often leave out
MAX_LENGTH = 140  # A long message is a document or a story, not a pointing question

# Things on the screen that "this" can point at.
THING = (
    "ตรงนี้|อันนี้|ข้อความนี้|ข้อความตรงนี้|ข้อผิดพลาดนี้|error ?นี้|เออเร่อนี้|หน้านี้|ปุ่มนี้|รูปนี้|ภาพนี้|"
    "ตารางนี้|กราฟนี้|โค้ดนี้|เมนูนี้|หน้าต่างนี้|ป็อปอัพนี้|ป๊อปอัพนี้|แจ้งเตือนนี้|อีเมลนี้|เมลนี้|ลิงก์นี้|"
    "เว็บนี้|ไฟล์นี้|ข้อความบนจอ|ที่เห็นอยู่|ที่เห็น"
)
# What the user then wants done with it.
ASK = (
    "คืออะไร|แปลว่า|หมายความว่า|หมายถึง|ทำยังไง|ทำไง|แก้ยังไง|แก้ไง|แก้ให้|ใช้ทำอะไร|เกิดจาก|ผิดตรงไหน|"
    "ถูกไหม|ใช่ไหม|ได้ไหม|มีอะไร|เขียนว่า|บอกว่า|ทำอะไร|ปลอดภัยไหม|โอเคไหม|อธิบาย|สรุป|แปล|อ่าน|"
    "ช่วยดู|ดูให้|ดูหน่อย|ดูที"
)
THAI = [
    # Asking to see the screen
    "(?:ดู|อ่าน|เหลือบดู|มอง|เช็ค|ตรวจ)(?:ที่)?(?:หน้าจอ|จอ)",
    "(?:บน|ใน)(?:หน้าจอ|จอ)",
    "หน้าจอ(?:ตอนนี้|นี้|ผม|ฉัน|เรา|หนู)",
    "(?:จอ|หน้าจอ)(?:ของ)?(?:ผม|ฉัน|เรา|หนู)",
    # Pointing at something and asking about it, either way round
    f"(?:{THING}).{{0,14}}(?:{ASK})",
    f"(?:{ASK}).{{0,10}}(?:{THING})",
]
ENGLISH = [
    r"\b(?:look at|read|check|see|view|watch)\s+(?:my|the|this)\s+screen\b",
    r"\b(?:on|in)\s+(?:my|the|this)\s+screen\b",
    r"\bmy screen\b",
    r"\bscreen (?:right now|now)\b",
    r"\bwhat(?:'s| is| does)\s+(?:this|that|it|here)\s+(?:say|mean|show)\b",
    r"\b(?:translate|explain|summari[sz]e|read|fix|debug|check)\s+(?:this|that)\s+"
    r"(?:error|message|page|text|code|table|chart|image|picture|window|popup|dialog|screen|email|menu|button|line)\b",
    r"\b(?:this|the)\s+(?:error|message|page|popup|dialog|window)\b.{0,20}\b(?:say|mean|means|about|why|how|fix|wrong|from)\b",
    r"\bwhat(?:'s| is| does)\s+this\s+(?:error|message|page|button|menu|popup|dialog|window|text|code|table|chart)\b",
    r"\b(?:why|how)\b.{0,14}\b(?:this|that)\s+(?:error|message|popup|dialog|window|page|button)\b",
]
RULES = [re.compile(rule.translate(TONES)) for rule in THAI]
RULES += [re.compile(rule, re.I) for rule in ENGLISH]
NOT_A_REQUEST = re.compile(r"https?://|```|\n\n")
FOLLOW_UP = re.compile(
    r"(?:แล้ว)?(?:ต้อง)?(?:กดตรงไหน|แก้ตรงไหน|ทำยังไงต่อ|ทำไงต่อ|อธิบายเพิ่ม|คืออะไรอีก)|"
    r"(?:and\s+)?(?:what next|where do i click|how do i fix it)[?.!]?$",
    re.I,
)


def folded(text: str) -> str:
    """The message as it is matched: tidy, lower case, and without tone marks."""
    return tolerant.clean(text).casefold().translate(TONES)


def wants_screen(text: str) -> bool:
    """True when the message clearly means something that is on the user's screen."""
    if not text or len(text) > MAX_LENGTH or NOT_A_REQUEST.search(text):
        return False
    seen = folded(text)
    return any(rule.search(seen) for rule in RULES)


def wants_window_follow_up(text: str) -> bool:
    return FOLLOW_UP.fullmatch(tolerant.clean(text).strip(" ?.!").lower()) is not None
