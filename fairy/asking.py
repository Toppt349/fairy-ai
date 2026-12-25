"""Questions Fairy asks the user when it truly does not know, with buttons for the likely answers.

A model (any model, no tool calling needed) asks by replying with

    ASK: <the question>
    - <first likely answer>
    - <second likely answer>

Fairy turns that into a question card in the chat and on the island. The buttons only send the
chosen text as the user's next message, so the answer is an ordinary turn that sees the earlier
turns. A reply that is not in this shape is simply shown as text.
"""

import re
from dataclasses import dataclass

MAX_QUESTION = 240
MAX_OPTION = 60
MAX_OPTIONS = 5
MARK = re.compile(r"^\s*ASK\s*[:：]\s*(?P<rest>.*)$", re.I)
OPTION = re.compile(r"^\s*(?:[-•*·]|\d{1,2}[.)])\s+(?P<text>\S.*?)\s*$")
YES = re.compile(
    r"(?:เออ[ ,]*)?(?:ใช่(?:เลย|แล้ว|ครับ|ค่ะ|คะ)?|ถูกต้อง|เอา(?:เลย|ครับ|ค่ะ|อันนี้(?:แหละ|เลย)?)?|ได้(?:เลย|ครับ|ค่ะ|คะ)?|ตกลง|ทำเลย|ทำต่อ(?:เลย)?|โอเค(?:ครับ|ค่ะ)?|yes|yeah|yep|sure|ok(?:ay)?|go ahead)",
    re.I,
)
NO = re.compile(
    r"(?:ไม่(?:ใช่|เอา|ต้อง|ทำ|ครับ|ค่ะ|คะ)?|ยังไม่ต้อง|หยุด(?:เลย|ได้เลย)?|พอแล้ว|ไม่ต้องแล้ว|ไม่ต้องทำ(?:แล้ว)?|ยกเลิก|no|nope|cancel|don't)",
    re.I,
)
CONFIRMATION = re.compile(
    r"(?:ใช่(?:ไหม|มั้ย|หรือเปล่า)|(?:ให้|ต้องการ|อยากให้).{1,120}(?:ไหม|มั้ย|หรือเปล่า))\s*[?？]?\s*$|"
    r"(?:^|[.?!]\s+)(?:should i|shall i|do you want me to|would you like me to)\b",
    re.I,
)


@dataclass(frozen=True)
class Question:
    text: str
    options: tuple[str, ...]
    note: str = ""  # Anything the model wrote after the options, shown beneath


def parse(reply: str) -> Question | None:
    """The question in a reply, or None when the reply is not a well-formed question."""
    lines = reply.strip().splitlines()
    if not lines:
        return None
    found = MARK.match(lines[0])
    before = ""
    if not found:
        # A small model first explains why it asks. Only with choices below: "ASK:" in a text is no question.
        at = next((n for n, line in enumerate(lines) if MARK.match(line)), 0)
        if not at or "```" in reply or sum(bool(OPTION.match(line)) for line in lines[at + 1 :]) < 2:
            return None
        before, lines = "\n".join(lines[:at]).strip(), lines[at:]
        found = MARK.match(lines[0])
    question = [found.group("rest").strip()]
    options: list[str] = []
    note: list[str] = []
    index = 1
    # More question text can follow on the next lines, until the first option.
    while index < len(lines) and not OPTION.match(lines[index]) and lines[index].strip():
        question.append(lines[index].strip())
        index += 1
    while index < len(lines):
        line = lines[index]
        index += 1
        if (found := OPTION.match(line)) and not note:
            options.append(found.group("text"))
        elif line.strip() or note:
            note.append(line)
    text = " ".join(part for part in question if part).strip()
    if not text or len(text) > MAX_QUESTION:
        return None
    seen, kept = set(), []
    for option in options:
        option = option.strip(" \t\"'“”")
        if option and len(option) <= MAX_OPTION and option.casefold() not in seen:
            seen.add(option.casefold())
            kept.append(option)
    if options and not 2 <= len(kept) <= MAX_OPTIONS:
        # One option is no choice, and a long list is not a question: show it as text instead.
        return None
    return Question(text, tuple(kept), "\n\n".join(filter(None, (before, "\n".join(note).strip()))))


def as_text(question: Question) -> str:
    """The question and its options as plain text, for a reader that has no buttons."""
    lines = [question.text, *(f"- {option}" for option in question.options)]
    if question.note:
        lines += ["", question.note]
    return "\n".join(lines)


def compose(text: str, options, note: str = "") -> str:
    """The reply text for a question that Fairy itself asks (from the screen-control agent)."""
    lines = [
        f"ASK: {text.strip()}",
        *(f"- {str(option).strip()}" for option in options if str(option).strip()),
    ]
    if note:
        lines += ["", note]
    return "\n".join(lines)


def answered(previous_reply: str | None) -> bool:
    """True when the message before this one was Fairy's own question: it must not ask again."""
    return bool(previous_reply) and parse(previous_reply) is not None


def decision(answer: str) -> str:
    short = answer.strip().rstrip(".!?。！？").strip()
    if YES.fullmatch(short):
        return "yes"
    if NO.fullmatch(short):
        return "no"
    return ""


def is_confirmation(question: Question) -> bool:
    options = {decision(option) for option in question.options}
    return {"yes", "no"} <= options or bool(CONFIRMATION.search(question.text))


def follow_up_hint(reply: str, answer: str) -> str:
    """Bind brief yes/no answers only to the previous visible question in this chat."""
    choice = decision(answer)
    if not choice:
        return ""
    cleaned = reply.strip().replace("**", "")
    question = parse(cleaned) or Question(cleaned[-MAX_QUESTION:], ())
    if is_confirmation(question):
        return (
            "\n\n[Fairy context: this is a {} answer to the immediately preceding assistant "
            "question in this conversation. Use that question and the user's preceding request "
            "to continue. Any operation still needs its existing permissions.]"
        ).format("positive" if choice == "yes" else "negative")
    if parse(cleaned):
        return (
            "\n\n[Fairy context: this is a short answer to the immediately preceding assistant "
            "question. If it does not select one of the available options, ask which option "
            "the user means before taking an action.]"
        )
    return ""


ASKED = re.compile(
    r"อะไร|ไหน|ใคร|กี่|เมื่อไร|เมื่อไหร่|ยังไง|อย่างไร|ทำไม|เท่าไร|เท่าไหร่|ไหม|มั้ย|[?？]|\b(?:what|who|when|where|why|how|which)\b",
    re.I,
)
ANSWER_NOW = "\n\n(ตอบคำถามนี้เลยจากบทสนทนาและข้อมูลที่มี ห้ามถามกลับ ถ้าไม่แน่ใจให้บอกข้อสมมติสั้น ๆ)"
INSTRUCTIONS = """ถามผู้ใช้กลับได้เมื่อไม่รู้จริง ๆ โดยตอบเฉพาะรูปแบบนี้ (บรรทัดแรกขึ้นต้น ASK:) แล้วหยุด:
ASK: คำถามสั้น ๆ หนึ่งข้อ
- ตัวเลือกที่น่าจะเป็นข้อที่ 1
- ตัวเลือกข้อที่ 2
(ใส่ตัวเลือก 2-4 ข้อที่เป็นไปได้จริง ถ้าไม่มีตัวเลือกที่เหมาะให้เว้นไว้แล้วให้ผู้ใช้พิมพ์ตอบเอง)
ถามเฉพาะเมื่อ (1) ขาดข้อมูลที่จำเป็นต่อการทำต่อ และตอบจากบริบทบทสนทนา ความจำ หรือหน้าจอไม่ได้ และ (2) เดาผิดแล้วเสียเวลาหรือเสียหาย หรือมีหลายความหมายที่ต่างกันจริง
ห้ามถามเรื่องคุยเล่น ความรู้ทั่วไป หรือเรื่องที่ตอบได้เลยโดยบอกข้อสมมติสั้น ๆ ถามได้ครั้งละหนึ่งข้อ และอย่าถามซ้ำถ้าผู้ใช้เพิ่งตอบ
ตัวอย่างที่ควรถาม: ผู้ใช้สั่ง "เปิดไฟล์รายงาน" แต่มีหลายไฟล์ชื่อคล้ายกัน, "ส่งให้เขา" โดยไม่รู้ว่าเขาคือใคร
ตัวอย่างที่ไม่ต้องถาม: "แนะนำเพลงหน่อย" (แนะนำได้เลย), "สรุปให้หน่อย" เมื่อมีไฟล์แนบอยู่แล้ว"""
