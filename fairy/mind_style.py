"""How the simulated mind shows in what Fairy says: a short style note for the model, a speaking pace, and her own
short messages. Pure text; it never changes a fact, a permission or whether she helps."""

NEAR, CLOSE = 0.2, 0.6  # Closeness at which she gets more relaxed
PACE = {"sleepy": 0.95, "happy": 1.05}

STYLE = {
    "near": "ตอนนี้คุณคุ้นเคยกับผู้ใช้พอสมควร พูดเป็นกันเองขึ้นเล็กน้อย",
    "close": "คุณสนิทกับผู้ใช้มาก พูดผ่อนคลายเป็นกันเองได้ แต่ยังบอกความจริงและความไม่แน่ใจตรง ๆ",
    "sleepy": "ตอนนี้ดึกหรือพลังงานต่ำ ตอบสั้นและนุ่มนวลลง แต่ข้อมูลและขั้นตอนที่จำเป็นต้องครบและถูกต้องเสมอ",
    "focused": "ตอนนี้กำลังโฟกัสงาน ตอบตรงประเด็น ไม่เล่นมุก",
    "direct": "ผู้ใช้ชอบคำตอบตรงประเด็น เริ่มด้วยคำตอบเลย ตัดคำนำและคำพูดอ้อมค้อม แต่ยังคงข้อมูลสำคัญครบ",
}
DIRECT_AT = 0.6  # A nature this direct is shown in the style note

NUDGES = {
    "social": (
        "ไม่ได้คุยกันนานเลย มีอะไรให้ช่วยบอกได้นะคะ",
        "It has been a while. Tell me if I can help.",
    ),
    "curious": (
        "เรื่องเมื่อกี้ยังติดใจ เล่าต่อได้ถ้าสะดวกค่ะ",
        "I am still curious about that. Tell me more if you like.",
    ),
    "helpful": (
        "งานเมื่อกี้ยังไม่สำเร็จ ให้ลองอีกครั้งไหมคะ",
        "That job did not work out. Shall I try again?",
    ),
}


def style_note(feeling, traits: dict | None = None) -> str:
    """One or two plain sentences for the model; "" when there is nothing to add. Only tone and length."""
    notes = []
    if feeling.closeness >= CLOSE:
        notes.append(STYLE["close"])
    elif feeling.closeness >= NEAR:
        notes.append(STYLE["near"])
    mood = feeling.mood
    if mood in ("sleepy", "focused"):
        notes.append(STYLE[mood])
    if (traits or {}).get("directness", 0.0) >= DIRECT_AT:
        notes.append(STYLE["direct"])
    return "\n".join(notes)


def pace(feeling, base: float = 1.0) -> float:
    """The speaking speed a little slower when sleepy and a little quicker when cheerful."""
    return max(0.5, min(2.0, base * PACE.get(feeling.mood, 1.0)))


def nudge(kind: str, language: str) -> str:
    thai, english = NUDGES[kind]
    return english if language == "en" else thai
