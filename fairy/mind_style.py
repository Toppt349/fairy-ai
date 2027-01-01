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


CUES = {
    "care": "รับฟังสิ่งที่ผู้ใช้กำลังเจอ งดมุกและคำชมตัวเอง ถ้าเขาอยากระบายให้ฟังก่อน ถ้าขอให้แก้ให้ช่วยทีละจุด",
    "repair": "ตรวจข้อทักท้วงกับหลักฐาน ถ้าพลาดให้รับผิดตรงจุด บอกว่าต้องแก้อะไรและตรวจผลอย่างไร งดแซวและแก้ตัว",
    "rival": "เปรียบเทียบจากงานจริงและข้อจำกัด ให้เครดิตวิธีที่ดีกว่า ห้ามอ้างว่าตัวเองชนะโดยไม่มีผลทดสอบ",
    "praise": "รับคำชมอย่างนิ่งและมั่นใจ สั้นเพียงครั้งเดียว ยกเครดิตให้ผู้ใช้ถ้าเขามีส่วนช่วยจริง",
    "thanks": "รับคำขอบคุณสั้น ๆ ด้วยความเป็นกันเอง ไม่ทวนคำตอบทั้งชุด",
}


def style_note(feeling, traits: dict | None = None, *, cue="", humor="balanced") -> str:
    """One or two plain sentences for the model; "" when there is nothing to add. Only tone and length."""
    notes = []
    if feeling.closeness >= CLOSE:
        notes.append(STYLE["close"])
    elif feeling.closeness >= NEAR:
        notes.append(STYLE["near"])
    mood = feeling.mood
    if cue in ("care", "repair"):
        notes.append(CUES[cue])
    elif mood != "focused":
        if cue in CUES:
            notes.append(CUES[cue])
        if mood == "happy" and humor != "off":
            notes.append("อารมณ์ดีขึ้นเล็กน้อย พูดสดใสแต่ยังสุขุม ไม่ต้องใส่มุกทุกครั้ง")
        nature = traits or {}
        if nature.get("warmth", 0) >= 0.6:
            notes.append("ให้กำลังใจด้วยรายละเอียดที่เขาทำได้จริง")
        if nature.get("curiosity", 0) >= 0.6 and not cue:
            notes.append("ถ้าเห็นจุดน่าสงสัยที่เปลี่ยนคำตอบได้ ชี้ให้เห็นสั้น ๆ โดยไม่ถามยืดเยื้อ")
        if nature.get("playfulness", 0) >= 0.6 and humor == "balanced" and not cue:
            notes.append("เมื่อคุยเล่น ใช้มุกหน้าตายจากสิ่งที่เพิ่งคุยเพียงจังหวะเดียว")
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
