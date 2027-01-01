"""Fairy's own lines. A small model seldom plays a character, so the app adds one after an ordinary answer."""

import hashlib
import json
import re
from collections import deque
from pathlib import Path
from random import Random

BUNDLED = Path(__file__).parent / "assets" / "character_lines.json"
# Checked in this order; the first topic the question speaks of wins.
TOPICS = (
    ("thanks", r"ขอบคุณ|ขอบใจ"),
    ("done", r"เสร็จแล้ว|สำเร็จแล้ว|ทำได้แล้ว|ผ่านแล้ว"),
    ("math", r"\d\s*(คูณ|บวก|ลบ|หาร|[x×+*/÷-])\s*\d"),
    ("late", r"นอน|ตี(หนึ่ง|สอง|สาม|สี่|ห้า|\s?[1-5])|ดึก|ง่วง"),
    ("power", r"เปิดคอม|เปิดเครื่อง|ค่าไฟ|ทิ้งไว้|ชาร์จ|แบต"),
    ("food", r"กินอะไร|กินข้าว|หิว|เมนู|อาหาร|มื้อ"),
    ("rival", r"(?:ผู้ช่วย|เอไอ|AI)ตัวอื่น|ใครเก่งกว่า|เก่งกว่า(?:เธอ|แฟร์รี่|Fairy)"),
    ("praise", r"เก่ง|ฉลาด|สุดยอด|เยี่ยม|น่ารัก"),
    ("greet", r"^\s*(สวัสดี|หวัดดี|ดีจ้า|ดีค่ะ|ดีครับ|ฮัลโหล|อรุณสวัสดิ์|ราตรีสวัสดิ์)"),
)
# Trouble, health, loss and danger; code and exact words: the answer is left as it is.
SERIOUS = re.compile(
    r"เครียด|เศร้า|เสียใจ|กังวล|ร้องไห้|ท้อ(?!ง)|ซึมเศร้า|ตาย|ป่วย|เจ็บ|ปวด|หมอ|โรงพยาบาล|อุบัติเหตุ|ช่วยด้วย|ด่วน"
    r"|ฉุกเฉิน|อันตราย|กลัว|โกรธ|หงุดหงิด|โกง|ขโมย|เงินหาย|ไล่ออก|ตกงาน|เลิกกับ|หนี้|พังหมด"
    r"|โค้ด|ตรงตัว|คำเดียว|อย่างเดียว|พิมพ์ตาม|พูดตาม|```"
)
# A reaction is a local hint. Never copy the user's words into a style instruction.
CORRECTION = re.compile(
    r"ไม่(?:ได้|ค่อย|เห็น|เลย|จริง|มี)?\s*(?:เก่ง|ฉลาด|เยี่ยม|น่ารัก|สำเร็จ|ถูกต้อง)"
    r"|ยัง(?:ทำ)?ไม่ได้|ยังไม่(?:ได้|เห็น|ทำงาน|เสร็จ)|ผิดอีก|ตอบผิด|มั่ว|ใช้ไม่ได้|ทำพลาด|ไม่ตรง|แก้ด้วย"
    r"|ไม่ได้เรื่อง|ทำไม.{0,16}ไม่ได้|\b(?:wrong|not working|still broken|not smart)\b", re.I
)
PRAISE = re.compile(r"เก่ง|ฉลาด|สุดยอด|เยี่ยม|น่ารัก|\bgood job\b|well done|awesome", re.I)
THANKS = re.compile(r"ขอบคุณ|ขอบใจ|\bthanks?\b|thank you", re.I)
RIVAL = re.compile(dict(TOPICS)["rival"], re.I)
DISTRESS = re.compile(r"เครียด|เศร้า|เสียใจ|กังวล|ร้องไห้|ท้อ(?!ง)|กลัว|หงุดหงิด|ขอระบาย|เหนื่อยมาก|ไม่ไหว|ใจเสีย")
INQUIRY = re.compile(r"ไหม|หรือเปล่า|มั้ย|ยังไง|แค่ไหน|กี่|หรือไม่|[?？]|\b(?:how|why|what)\b", re.I)


def reaction(text: str) -> str:
    if DISTRESS.search(text):
        return "care"
    if CORRECTION.search(text):
        return "repair"
    if len(text) > 120 or SERIOUS.search(text):
        return ""
    if RIVAL.search(text):
        return "rival"
    if THANKS.search(text):
        return "thanks"
    # Separate a compliment from a follow-up question, and avoid credit for other people.
    opening = re.split(r"[!！,。\n]|\s+(?:555|ฮ่า|แล้ว|แต่|ขอ|ช่วย)", text.strip(), maxsplit=1)[0]
    if not INQUIRY.search(opening) and re.match(
        r"^(?:(?:fairy|แฟร์รี่|แฟรี่|เธอ|คุณ|เก่งจริง|วันนี้|โห|ว้าว|ทำได้|ทำงาน)\s*)*"
        r"(?:เก่ง|ฉลาด|สุดยอด|เยี่ยม|น่ารัก|good job|well done|awesome)", opening, re.I,
    ):
        return "praise"
    return ""


THAI = re.compile("[ก-๙]")


# Bundled files of earlier versions: a user's copy that still matches one was never edited
OLD_BUNDLED = {
    "277bd11c9b71c79f06c6dc240f9daa56532cbf21da61635b6cd80367f71c888b",
    "0fd6db060d4291879e3aafdf297af5d37c2203ede63a68246697eda9482cf117",
    "260d390bd9719765497e093afde79e8bef90522a919402427eeb23f092a76760",
    "2d4dab823c1cae72020a17fd6028bad7e2242d75b1ea93f5512c3805ca1c0da4",
}


def _read(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    for lines in data.values():
        if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
            raise ValueError("each topic holds a list of lines")
    return data


def _digest(data: dict) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def load_lines(root: Path | None) -> dict:
    """The bundled lines, replaced topic by topic by the user's own file, which is created for editing."""
    lines = _read(BUNDLED)
    if root is None:
        return lines
    mine = Path(root) / "character_lines.json"
    try:
        if not mine.exists() or _digest(_read(mine)) in OLD_BUNDLED:
            mine.parent.mkdir(parents=True, exist_ok=True)
            mine.write_bytes(BUNDLED.read_bytes())
        lines.update({k: v for k, v in _read(mine).items() if k in lines})
    except (OSError, ValueError, AttributeError):
        pass  # A broken file is the user's to fix; it is never overwritten
    return lines


def pick(
    prompt: str,
    reply: str,
    humor: str,
    lines: dict,
    rng: Random,
    recent: deque | None = None,
    mood: str = "calm",
    closeness: float = 0.0,
    playful: float = 1.0,
    title: str = "มาสเตอร์",
) -> str:
    """A line to add after this answer, or "" when the answer should stay as it is."""
    if humor == "off" or not THAI.search(prompt) or len(prompt) > 120 or SERIOUS.search(prompt):
        return ""
    if not reply.strip() or len(reply) > 600 or re.search(r"```|^ASK:|^\|", reply, re.MULTILINE):
        return ""
    if SERIOUS.search(reply):
        return ""
    cue = reaction(prompt)
    if mood == "focused" or cue in ("care", "repair") or reaction(reply) in ("care", "repair"):
        return ""
    if re.search(r"ไม่เอามุก|อย่าแซว|ไม่ต้องแซว|ห้ามแซว|ไม่เล่นมุก|ขอสั้น|ตอบสั้น|เฉพาะคำตอบ", prompt):
        return ""
    if PRAISE.search(prompt) and not cue:
        return ""
    if cue == "rival" and (INQUIRY.search(prompt) or "เปรียบเทียบ" in prompt):
        return ""
    if re.search(r"ผู้ช่วยอันดับหนึ่ง|ขอแก้ต่าง|ชมต่อได้|ขอรับคำชม", reply):
        return ""
    topic = next((name for name, words in TOPICS if re.search(words, prompt)), "general")
    if cue in ("rival", "praise", "thanks"):
        topic = cue
    if topic == "greet" and closeness >= 0.5 and lines.get("greet_close"):
        topic = "greet_close"
    # A topic of its own always gets a line; other talk only now and then.
    chance = 0.25 if humor == "light" else 0.6 if topic == "general" else 1.0
    if mood == "happy":
        chance *= 1.3
    if topic == "general":
        chance *= playful  # A more playful nature jokes in ordinary talk more often
    if rng.random() >= chance:
        return ""
    fresh = [x for x in lines.get(topic, []) if x not in (recent or ()) and x.replace("{title}", title or "คุณ") not in reply]
    if not fresh:
        return ""
    line = rng.choice(fresh)
    if recent is not None:
        recent.append(line)
    return line.replace("{title}", title or "คุณ")
