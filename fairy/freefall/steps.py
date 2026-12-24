"""Split a compound request into its literal steps, so a small local model is asked for one step at a time.

Only plain "open / click / type / press key" chains are split. Anything else stays one goal for the model.
"""

import re
from dataclasses import dataclass

from .core.commands import quote

VERB = r"(?:เปิด|กด|คลิก|พิมพ์|(?:open|click|press|type)\b)"
JOIN = re.compile(
    rf"\s*(?:,\s*)?(?:แล้วก็|แล้วค่อย|แล้ว|หลังจากนั้น|ต่อจากนั้น|จากนั้น|และ|,|(?:and )?then\b|and\b)\s*(?=(?:ช่วย)?{VERB})", re.I
)
QUOTED = re.compile(r"“[^”]*”|\"[^\"]*\"")
STEP = re.compile(rf"(?:ช่วย|please )?\s*({VERB})\s*(.+)", re.I | re.S)
ENDING = re.compile(r"\s*(?:หน่อย|ให้หน่อย|ให้ที|ด้วย|ครับ|ค่ะ|คะ|นะ|please)+\s*$", re.I)
LINK = r"ลิ้?ง[กค]์|ลิ้ง"
NO_ADDRESS = r"(?!.*(?:://|\w\.\w))"
# What kind of control it is, and words such as "ที่ชื่อ", are no part of its name
TARGET = re.compile(
    rf"^(?:เข้า(?:ไป)?(?:ที่|ใน)?(?=\s*(?:{LINK}))|ที่|ตรง|(?:on )?the |on )?"
    rf"\s*(?:ปุ่ม|เมนู|แท็บ|ช่อง|{LINK}|link\b(?!\s+(?:button|tab|menu|box)$))?"
    r"\s*(?:ที่ชื่อ(?:ว่า)?|(?:ที่)?(?:ชื่อ|เขียน|มีคำ)ว่า|คำว่า)?\s*(.+?)(?:\s+(?:button|tab|menu|box|link))?$", re.I
)
# "เปิดลิงก์ ข่าว" presses a link. With an address, or for the program "Link to Windows", it is still opening
OPEN_LINK = re.compile(rf"(?:{LINK}|the link\b|the .+ link$){NO_ADDRESS}", re.I)
# "เปิด YouTube ค้างไว้: กด..." tells where things are, and "เปิด Spotify กด..." leaves out the joining word.
ALREADY_OPEN = re.compile(r"^(?:ช่วย)?เปิด.{1,40}?(?:ค้างไว้|อยู่แล้ว|ไว้แล้ว)\s*[:,]?\s*(?:แล้ว)?\s*(?=กด|คลิก|พิมพ์)|^(?:ใน|บน)\s*[A-Za-z][\w.]*\s*[:,]?\s*(?:ให้)?\s*(?=กด|คลิก|พิมพ์)")
# "กดเล่นเพลย์ลิสต์..." names a result, not one button: it may take opening the list first.
RESULT = re.compile(r"^(?:เล่น|ฟัง|play\b)\s*\S", re.I)
OPEN_THEN = re.compile(r"^((?:ช่วย)?เปิด(?:(?!แล้ว|กด|คลิก|พิมพ์).){1,40}?)\s+(?=กด|คลิก|พิมพ์)")
KEYS = {"enter": "return", "เอนเทอร์": "return", "return": "return"}
OTHER_KEYS = re.compile(r"(?:ctrl|alt|shift|win|esc|tab|f\d+|space|delete|backspace|ปุ่มลัด|คีย์)\b", re.I)
KEY = re.compile(r"(?:คีย์|key)\s*([a-z0-9]|f\d{1,2}|space|esc|tab|up|down|left|right|page ?up|page ?down|home|end)")  # Not combinations: only the model's gate reads those
INTO = re.compile(r"^(.+?)\s*(?:ลงใน|ใน|ที่|\binto\b|\bin\b)\s*(?:the )?ช่อง\s*(.+)$|^(.+?)\s+(?:in|into) the (.+?) (?:box|field)$", re.I)
SAYING = re.compile(r"^(?:คำว่า|ข้อความว่า|ข้อความ|ว่า)\s*")
# "พิมพ์ชื่อ สมชาย" asks for สมชาย, not for the word ชื่อ. Without the space only the model can tell.
LABELLED = re.compile(r"^(?:ชื่อ|นามสกุล|อีเมล|เบอร์|ที่อยู่|เมือง|วันที่|รหัส|ราคา|จำนวน|name\b|email\b|address\b)(?:\s+(\S+)$)?", re.I)
EDITABLE = {"edit", "document", "combo box"}
# "กดปุ่ม Back ใน YouTube": where it is, not part of the button's name
PLACE = re.compile(r"\s*(?:ใน|บน)\s*(?:แอป|โปรแกรม|เว็บ|หน้าต่าง)?\s*(?:[A-Za-z][\w .]*|เบราว์เซอร์|โครม|(?:หน้า)?(?:เว็บ|จอ)(?:นี้)?|หน้านี้)$|\s+in (?:the )?(?:google )?(?:chrome|edge|firefox|browser|page)$", re.I)
BY_NAME = re.compile(
    rf"(?:^|แล้ว|จากนั้น|\s)(?:ช่วย)?(?:กด|คลิก|เลือก|สลับ|เปลี่ยน|เปิด(?={LINK}){NO_ADDRESS})|\b(?:click|press|select|choose|open the link{NO_ADDRESS})\b", re.I
)
BY_LOOK = re.compile(  # Where it is, what it looks like, or work that no single control does
    r"ที่\s*\d|(?:อัน|ตัว|รูป|คลิป)(?:ที่|แรก|บน|ล่าง)|(?<!หน้า)แรก|สุดท้าย|ซ้าย|ขวา|ด้าน|มุม|ถัดไป|สี|รูป|วาด|ลาก|เลื่อน|พิมพ์|คีย์|เล่น"
    r"|\b(?:draw|drag|scroll|type|key|play|first|last|left|right|next)\b", re.I
)


def without_place(goal):
    """The request without the program it happens in and without polite endings."""
    return PLACE.sub("", ENDING.sub("", ALREADY_OPEN.sub("", goal.strip()))).strip()


def translated(goal, marks, words):
    """The one control whose name is the usual English one of the Thai word the request ends with, else None.

    words: {Thai: English names}. The longest word counts: ยางลบ is an eraser, not ลบ."""
    said = without_place(goal)
    if not (thai := max((w for w in words if said.endswith(w)), key=len, default="")):
        return None
    for name in words[thai]:
        found = [n for n, e in marks.items() if e.name.casefold() == name] or [
            n for n, e in marks.items() if e.name.casefold().startswith(name + " ")
        ]
        if found:
            return found[0] if len(found) == 1 else None
    return None


def by_name(goal):
    """One control does it, and the request says which by its name: no picture is needed to choose it."""
    return bool(BY_NAME.search(goal)) and not BY_LOOK.search(goal) and len(JOIN.split(goal)) <= 2


@dataclass(frozen=True)
class Step:
    kind: str  # open | click | type | press: also the command that completes it
    text: str  # The user's words for this step
    target: str = ""  # Control to click, or box to type in
    value: str = ""  # Text, key, or the click's words as said; empty when only the model can work it out
    # Set when the name comes from a model that knows the app: the start of one control's name will do, but not of
    # these, which it saw and passed over
    loose: frozenset | None = None


def parse(text):
    match = STEP.fullmatch(text.strip())
    if not match:
        return None
    verb, whole = match[1].casefold(), match[2].strip()
    rest = ENDING.sub("", whole)
    if verb in ("เปิด", "open") and not OPEN_LINK.match(rest):
        return Step("open", text)
    if verb in ("พิมพ์", "type"):
        into = INTO.match(rest)
        body, box = ((into[1] or into[3]), (into[2] or into[4])) if into else (rest, "")
        body = SAYING.sub("", body).strip()
        quoted = QUOTED.fullmatch(body)
        # Without quotes, a polite ending may belong to the text or to the request.
        label = LABELLED.match(body)
        word = label[1] if label else body if not re.search(r"\s", body) else ""
        value = body[1:-1] if quoted else (word or "") if rest == whole else ""
        return Step("type", text, box.strip(' “”"'), value)
    bare = re.sub(r"^(?:ปุ่ม|the )\s*", "", rest).casefold()
    if bare in KEYS:
        return Step("press", text, value=KEYS[bare])
    if key := KEY.fullmatch(bare):
        return Step("press", text, value=key[1].replace(" ", ""))
    if OTHER_KEYS.match(bare):
        return Step("press", text)
    if RESULT.match(rest):
        return None
    if QUOTED.fullmatch(bare):  # The label as it stands on the screen; the start of it will do
        return Step("click", text, bare[1:-1], bare[1:-1], loose=frozenset())
    return Step("click", text, TARGET.match(rest)[1].strip(' “”"'), rest.casefold())


def asks_only_for(goal, item, words):
    """The request is one press, and the name it gives is this control's: pressing it is all there is to do."""
    if len(JOIN.split(goal)) > 1:
        return False
    for said in (goal.strip(), without_place(goal)):
        step = parse(re.sub(r"^(?:ช่วย)?(?:เลือก|select\b|choose\b)", "กด", said, flags=re.I))
        if not step or step.kind != "click":
            continue
        name, target = item.name.casefold(), step.target.casefold()
        if name in (target, step.value):
            return True
        # A link is often a whole headline, and people say a part of it
        if item.role == "hyperlink" and len(target) > 2 and target in name and not BY_LOOK.search(target):
            return True
    return bool(step and step.kind == "click" and translated(goal, {1: item}, words))


def split(goal):
    """The steps of a plain chain in order, or [] when any part is something else or there is only one."""
    kept = []

    def hide(match):  # Text to type may hold the joining words
        kept.append(match[0])
        return f"\x00{len(kept) - 1}\x00"

    text = OPEN_THEN.sub(r"\1 แล้ว", ALREADY_OPEN.sub("", QUOTED.sub(hide, goal.strip())))
    parts = JOIN.split(text)
    parts = [re.sub(r"\x00(\d+)\x00", lambda m: kept[int(m[1])], part) for part in parts]
    steps = [parse(part) for part in parts]
    if len(steps) == 1 and steps[0] and (
        steps[0].loose is not None or KEY.search(text.casefold()) or (steps[0].kind == "type" and steps[0].value and kept)
    ):
        return steps  # One control or key, named exactly, or a text in quotes
    # Later on, "open" may mean a switch or a menu: no single command would tell that it is complete.
    return steps if len(steps) > 1 and all(steps) and all(s.kind != "open" for s in steps[1:]) else []


NEXT_APP = re.compile(r"\s*(?:,\s*)?(?:แล้วก็|แล้วค่อย|แล้ว|หลังจากนั้น|ต่อจากนั้น|จากนั้น|และ|,|(?:and )?then\b|and\b)\s*(?=(?:ช่วย)?(?:เปิด|open\b))", re.I)
OUTCOME = re.compile(  # "พิมพ์ผล" asks for the result; "ผล" inside other words does not
    r"\s*(?:(?:แล้ว)?ตามด้วย|followed by)?\s*(?:ผลลัพธ์|(?<=พิมพ์)\s*(?:ผล|คำตอบ)(?=\s*(?:ที่ได้\s*)?$)|\b(?:the )?result\b)(?:\s*ที่ได้)?(?:\s*(?:จาก|from (?:the )?)\s*(?:เครื่องคิดเลข|calculator))?(?:\s*ที่ได้)?", re.I
)
NEW_TAB_TEXT = re.compile(
    r"(?:(?:สร้าง|เปิด)แท็บใหม่|(?:open |create )?(?:a )?new tab)?\s*(?:,|แล้ว|and)?\s*(?:พิมพ์|type\b)\s*(?:คำว่า|ข้อความว่า|ข้อความ|ว่า)?\s*(.+)", re.I | re.S
)


def legs(goal, names_app):
    """The request cut where it goes on to another program, or [goal]. names_app(text): it starts by opening an app."""
    kept = []

    def hide(match):
        kept.append(match[0])
        return f"\x00{len(kept) - 1}\x00"

    found = []
    for part in NEXT_APP.split(QUOTED.sub(hide, goal.strip())):
        part = re.sub(r"\x00(\d+)\x00", lambda m: kept[int(m[1])], part)
        if found and not names_app(part):
            return [goal]  # "แล้วเปิดเมนู ..." is a step in the same program
        found.append(part)
    return found


PLAY_WHAT = re.compile(r"(?:เล่น|ฟัง|\bplay\b)\s*(.+)$", re.I | re.S)
PLAY_BUTTON = re.compile(r"^(?:play|เล่น)(?:\s|$)", re.I)
ANY_MEDIA = {"play", "playlist", "song", "songs", "music", "video", "เพลง", "เพลย์ลิสต์", "เพลย์ลิส", "วิดีโอ"}


def play_button(goal, marks, tokens):
    """("play" | "open", number) of the one control that plays or opens what the goal names, else None.

    tokens: words of a request, with the English names of Thai ones (agent.goal_tokens)."""
    said = PLAY_WHAT.search(goal)
    names = [t for t in tokens(said[1].replace('"', " ")) if t not in ANY_MEDIA] if said else []
    names = [t for t in names if t.isascii()] or names  # "ถูกใจ" is there as "liked" too
    if not names:
        return None

    def told(text):
        return all(name in text.casefold() for name in names)

    buttons = [n for n, e in marks.items() if e.role == "button" and PLAY_BUTTON.match(e.name) and told(f"{e.name} {e.near}")]
    if buttons:
        return ("play", buttons[0]) if len(buttons) == 1 else None
    # Not list items: a filter chip may carry the name too. "Chill" and "Chill Playlist • me" are one thing.
    lists = {
        n: re.split(r"\s+(?:pinned\s+)?(?:playlist|เพลย์ลิส)", e.name.casefold())[0]
        for n, e in marks.items()
        if e.role in ("button", "hyperlink") and told(e.name) and e.name.casefold().startswith(names[0])
    }
    return ("open", next(iter(lists))) if len(set(lists.values())) == 1 else None


def direct(step, marks, typing=False, ready=False):
    """The command for a step the screen answers by name, or None: ask the model. marks: {number: element}.

    typing: text comes next, so of a box and a button with the same name the box is meant.
    ready: the keyboard is in a text area that is no control on the list, such as Notepad's page."""

    def named(name, roles=None):
        name = name.casefold()
        found = [
            n for n, e in marks.items()
            if (roles is None or e.role in roles) and e.name.casefold() in (name, "ช่อง" + name)
        ] or [
            n for n, e in marks.items()
            if step.loose is not None and e.name.casefold().startswith(name + " ") and e.name not in step.loose
        ]
        if typing and len(found) > 1:
            found = [n for n in found if marks[n].role in EDITABLE]
        return found[0] if len(found) == 1 else None

    if step.kind == "press" and step.value:
        return f"press {step.value}"
    if step.kind == "click" and (number := named(step.value) or named(step.target)):
        return f"click E{number}"
    if step.kind == "type" and step.value:
        if step.target:
            number = named(step.target, EDITABLE)
            if number and not marks[number].focused:
                return f"click E{number}"
            return f"type {quote(step.value)}" if number else None
        if ready or any(e.focused and e.role in EDITABLE for e in marks.values()):
            return f"type {quote(step.value)}"
    return None
