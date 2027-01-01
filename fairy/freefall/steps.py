"""Split a compound request into its literal steps, so a small local model is asked for one step at a time.

Only plain "open / click / type / press key" chains are split. Anything else stays one goal for the model.
"""

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from .core.commands import quote

VERB = r"(?:เปิด|กด|คลิก|พิมพ์|(?:open|click|press|type)\b)"
JOIN = re.compile(
    rf"\s*(?:,\s*)?(?:แล้วก็|แล้วค่อย|แล้ว|หลังจากนั้น|ต่อจากนั้น|จากนั้น|และ|,|(?:and )?then\b|and\b)\s*(?=(?:ช่วย)?{VERB})", re.I
)
QUOTED = re.compile(r"“[^”]*”|\"[^\"]*\"")
CHANNEL = re.compile(r"\s+[|·•]\s+[^|·•]{1,40}$")  # "ชื่อคลิป | ชื่อช่อง": the page has the two apart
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
KEY = re.compile(  # Not combinations: only the model's gate reads those. "ตัว X" and "ตัว O" are pieces of a game, and the closing cross
    r"(?:(?:คีย์|key)\s*([a-z0-9]|f\d{1,2}|space|esc|tab|up|down|left|right|page ?up|page ?down|home|end)|ตัว(?:อักษร)?\s*([a-np-wyz]))(?:\s*เพื่อ.*)?", re.S
)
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


# Work that goes on by itself: games, a quiz, or the same thing again and again
# Speech recognition puts spaces between Thai words ("เล่น เกม นี้ ให้ จบ"). What stands in quotes keeps its own
GAP = re.compile(rf"({QUOTED.pattern})|(?<=[ก-๙])\s+(?=[ก-๙])")
# Without an end: only the user stops it
ONWARD = re.compile(
    r"(?:(?<!ถัด)(?<!ต่อ)ไป)?เรื่อยๆ?|(?:อย่าง|แบบ)?ต่อเนื่อง|(?:โดย|แบบ)?ไม่(?:ต้อง)?หยุด|ซ้ำๆ|รัวๆ|(?<!กด)ยาว(?:ๆ|ไป)"
    r"|จน(?:กว่า)?(?:ฉัน|ผม|เรา|หนู)?(?:จะ)?(?:สั่ง|บอก)(?:ให้)?หยุด|\buntil i (?:say|tell you to) stop|over and over|again and again|non-?stop|continuously", re.I
)
KEEP = re.compile(r"\bkeep (?:on )?(click|press|play|do|go|answer|scroll)(?:ing)\b", re.I)
UNTIL = re.compile(  # "จนจบ", "จนกว่าเกมจะจบ"
    r"(?:(?<!ถัด)(?<!ต่อ)ไป)?(?:จน|ยัน)(?:กว่า|ถึง)?(?:เกม(?:ส์)?|มัน)?(?:จะ)?(?:จบ|เสร็จ|หมด|ครบ|สุด|ผ่าน|ชนะ)(?:เกม(?:ส์)?(?!นี้))?"
    r"|(?:จน|ยัน|ให้)ถึง(?:หน้า|ด่าน|ข้อ|บท|ตอน)?สุดท้าย|\buntil\b(?! i\b).*", re.I
)
WHOLE = re.compile(  # "ให้จบ", "ทุกข้อ". The words after (?=) say it without such a word, and stay
    r"ให้(?:มัน)?(?:จบๆ?|เสร็จๆ?|หมด|ครบ|สุด|ผ่าน|ชนะ)(?:เกม(?:ส์)?(?!นี้))?|ทุก(?:ข้อ(?!ความ)|ด่าน|หน้า|เลเวล|ขั้นตอน)|รวดเดียว(?:จบ|เสร็จ|หมด)?|\bto the end\b|\b(?:every|all)\b"
    r"|(?=(?:เคลียร์|ผ่าน)(?:ด่าน|เกม)|\b(?:finish|beat|clear|complete) (?:(?:this|the) )?(?:game|level|stage)\b|\bfinish (?:this|it)(?: for me| please)?$)", re.I
)
# An order begins with its verb: "เมื่อวานเล่นเกมจนจบ" and "พรุ่งนี้ต้องทำข้อสอบ" are talk
BEGINS = re.compile(
    r"\W*(?:(?:(?:แฟรี่?|แฟร์รี่|เฟรี่|fairy)ๆ*|ช[่้]?วย|ขอให้|อยากให้|ให้|งั้น|มา|ลอง|เธอ|please|can you|could you|let'?s)[\s,]*|(?:ใน|บน)\s*\S+\s+"
    r"|(?:หน้า|อัน|เกม|ด่าน|เว็บ|ข้อสอบ|แบบ|ควิซ|คำถาม|โจทย์)(?:(?!นี้)\S){0,9}นี้\s*|หมาก(?:รุก|ฮ\S{1,2})){0,5}"
    r"(?:เปิด|เข้า|กด|คลิก|แตะ|เลือก|เลื่อน|ดู|เล่น|เดิน|แข่ง|ทำ|ตอบ|ลุย|เคลียร์|ผ่าน|จัดการ|รีเฟรช"
    r"|(?:open|click|press|tap|scroll|play|do|go|answer|take|solve|finish|complete|beat|clear|choose|select|pick)\b)", re.I
)
# "พิมพ์ว่า ...", "ค้นหาวิธีเล่นหมากรุก": the words are a text, not the work. Or a question, or what is done already
AS_TEXT = re.compile(
    r"พิมพ์|เขียน|ค้น|วิธี|สอน|รอ(?![บด])|กดค้าง|ยังไง|อย่างไร|ทำไม|กี่|สนุก|หรือ(?:ยัง|เปล่า)|(?<!ได้)(?:ไหม|มั้ย)|(?:(?<!ถัด)(?<!ต่อ)ไป|มา)แล้ว|แล้ว(?:นะ|ครับ|ค่ะ|คะ)*\W*$|ไม่(?:ทัน|ได้|เป็น|(?:ต้อง)?(?:ให้)?จบ)"
    r"|\b(?:type|write|search|how|why|wait|google)\b", re.I
)
# Never again and again, whatever else is said
WARY = re.compile(
    r"(?<![กห])ลบ|ซื้อ|จ่าย|ชำระ|โอน|ส่ง|โพสต์|แชร์|ไล[คก]์|ติดตาม|ติดตั้ง|ดาวน์โหลด|สมัคร|ยอมรับ|หุ้น|เทรด|พนัน"
    r"|\b(?:delete|remove|buy|pay|purchase|order|send|submit|post|share|like|follow|install|download|accept|agree|subscribe|trade|bet)\b", re.I
)
GAMES = {
    "thai chess": re.compile(r"หมากรุกไทย|makruk|thai chess", re.I),
    "chess": re.compile(r"หมากรุก|เชส(?!เ)|\bchess\b", re.I),
    "draughts": re.compile(r"หมากฮ[อ๊็]+[สตดซ]|\b(?:checkers|draughts|makhos)\b", re.I),
    "xo": re.compile(r"(?<![a-z])(?:x\s*[-/]?\s*o|o\s*[-/]?\s*x)(?![a-z])|เอ็กซ์\s*โอ|โอ\s*เอ็กซ์|\btic[\s-]*tac[\s-]*toe\b", re.I),
}
STARTED = re.compile(r"(?:ฉัน|ผม|เรา|หนู)?(?:กด)?เริ่ม(?:เกม)?(?:ให้)?แล้ว(?:นะ|ครับ|ค่ะ|คะ)*\W*$")  # "เล่นเกมนี้ให้จบ กดเริ่มแล้ว"
PLAYS = re.compile(r"เล่น|เดินหมาก|เดินให้|เดินต่อ|แข่ง|\bplay\b", re.I)
WATCHES = re.compile(
    r"เพลง|เพลย์ลิสต์|วิดีโอ|วีดีโอ|คลิป|หนัง|ซีรี|ละคร|อนิเมะ|พอดแคสต์|ยูทูบ|\b(?:song|music|playlist|video|clip|movie|series|episode|podcast|youtube|spotify)s?\b", re.I
)
QUIZ = r"(?:แบบทดสอบ|แบบฝึกหัด|ข้อสอบ|ควิซ|คำถาม|โจทย์|เทส|quiz)"
QUIZ_WORK = re.compile(
    rf"(?:ทำ|ตอบ|ลุย)\s*{QUIZ}|{QUIZ}\S{{0,9}}(?:ทำ|ตอบ)|(?:ทำ|ตอบ|เลือก)\S{{0,9}}ทุกข้อ(?!ความ)|ตอบ(?:ให้|จน)(?:หมด|ครบ|จบ|เสร็จ)(?!ทุก(?!ข้อ))"
    r"|\b(?:answer|do|take|solve|finish|complete)\s+(?:the |this |these |all |my |whole )*(?:quiz|questions?|test|exam)\b", re.I
)
ANSWERS = re.compile(r"(?:กด|เลือก|คลิก|ตอบ).{0,12}(?:คำตอบ|ข้อ(?:ที่)?ถูก|ถูก)|\b(?:click|press|choose|select|pick)\b.{0,16}\banswers?\b", re.I)
NEXT_PAGE = re.compile(r"(?:หน้า|ข้อ)?(?:ถัดไป|ต่อไป)|ข้าม|\b(?:next|skip|continue)\b", re.I)
HAND_IN = re.compile(  # Not "แต่ไม่ต้องกดส่ง"
    r"(?:(?:แล้ว|จากนั้น)(?:ก็)?(?:กด)?|(?<!ไม่ต้อง)(?<!ไม่)(?<!อย่า)(?<!อย่าเพิ่ง)(?<!ห้าม)กด)ส่ง|(?<!not )(?<!n't )\b(?:and|then|press|click) submit\b", re.I
)
# Playing, or an order that names no button: "กดอันนี้", "กดไป", "ทำด่านนี้"
WORK = re.compile(
    r"เล่น|\bplay\b|(?:เคลียร์|ผ่าน)(?:ด่าน|เกม)|(?:กด|คลิก|แตะ|ทำ|ลุย|จัดการ|\b(?:click|press|do|go|finish|beat|clear|complete)\b)\s*(?:ต่อ|ไล่|ไป|มัน|on|it|the)*\s*"
    r"(?:ที่|ตรง|ปุ่ม|หน้า|อัน|ตัว|แบบ|ด่าน|เกม(?:ส์)?|บทเรียน|เลเวล|ขั้นตอน|ภารกิจ|เควส)*(?:นี้)?(?:ต่อ)?(?:this)?\s*(?:game|level|stage)?$", re.I
)
AFTER = re.compile(  # What is said after it, and is no part of a button's name
    r"(?:\s*(?:(?<!ถัด)(?<!ต่อ)ไป|เลย|(?:ให้)?(?:หน่อย|ที)|ด้วย|ครับ|ค่ะ|คะ|นะ|ได้(?:ไหม|มั้ย)|ไม่ต้องถาม|แล้ว(?:ค่อย|มา)?(?:บอก|หยุด)\S*|please|for me))+\s*$", re.I
)
PLAY_THIS = re.compile(r"(?:ช่วย)?เล่น(?:ต่อ)?(?:เกม(?:ส์)?|ด่าน|อัน)(?:ใน(?:หน้า)?จอ|นี้)+(?:ต่อ)?|play (?:this|the) (?:game|level)", re.I)  # Nobody means one press with it


MORE = re.compile(r"เกม|กระดาน|อีก|ใหม่|เริ่ม|ต่อ|\b(?:game|board|again|another|new|on)\b", re.I)
ANEW = re.compile(r"อีก|ใหม่|\b(?:again|another|new)\b", re.I)
CHESS_OPPONENT_FIRST = re.compile(
    r"(?:อีกฝ่าย|อีกฝั่ง|คู่แข่ง|ฝั่งตรงข้าม|ฝ่ายตรงข้าม|คู่ต่อสู้|ฝั่งนั้น|ศัตรู|เขา)\s*"
    r"(?:เริ่ม)?(?:เดิน|เล่น|ขยับ|เริ่ม)(?:ไป)?(?:ก่อน(?:แล้ว)?|แล้ว)|opponent (?:started|moved) first", re.I
)
NO_PLAY = re.compile(  # Told not to, about another program, or a button of that name
    r"อย่า|ห้าม|ไม่|หยุด|พัก|ออก|ปิด|\W*(?:ช่วย)?(?:เปิด|เข้า)|\W*(?:ช่วย)?(?:กด|คลิก)\s*(?:ที่|ปุ่ม)*\s*(?:เล่น|play)|\b(?:stop|don't|pause|quit)\b", re.I
)


def more_play(goal):
    """ "new" for another round ("กดเริ่มใหม่แล้วเล่นอีกรอบ"), "" to begin or play on, None for anything else. It names no game: only for one that is in front."""
    said = QUOTED.sub("", GAP.sub(lambda m: m[1] or "", goal))
    if (
        not (BEGINS.match(said) or re.match(r"\W*(?:ช่วย|ให้|งั้น)?เริ่ม", said)) or not PLAYS.search(said) or not MORE.search(said)
        or NO_PLAY.match(said) or re.search(r"อย่า|ห้าม|ไม่|หยุด|ปิด", said) or any(p.search(said) for p in (AS_TEXT, WATCHES, WARY))
    ):  # fmt: skip
        return None
    return "new" if ANEW.search(said) else ""


def chess_words(text):
    """Normalise common Thai microphone slips only for chess order matching."""
    text = re.sub(r"หมาก\s*[ลร]ุก", "หมากรุก", text)
    if "หมากรุก" in text:
        text = re.sub(r"^\s*(?:อ๋อ|เอ่อ|อ่า)[,\s]*(?=(?:ช่วย|งั้น|กด|เล่น|เดิน))", "", text)
    return text


def going_on(goal):
    """What kind of work that goes on by itself this is, or None.

    ("game", which, "on" | "won" | "new" | ""), ("quiz", hand it in), ("press", name of the button), ("finish", the goal without the words for
    its end) or ("rounds", the goal for one round), which only the user ends"""
    plain = STARTED.sub("", GAP.sub(lambda m: m[1] or "", KEEP.sub(r"\1", goal)))
    said = chess_words(QUOTED.sub("", plain))
    if GAMES["chess"].search(said) and not GAMES["thai chess"].search(said):
        # "อีกฝ่าย" is the opponent, never a request for another round.
        said = re.sub(r"อีก(?:ฝ่าย|ฝั่ง|ด้าน|คน|ข้าง)", "คู่แข่ง", CHESS_OPPONENT_FIRST.sub("", said)).strip()
        said = re.sub(r"^(?:resume|continue)\s+(?:the\s+)?chess\b", "play chess", said, flags=re.I)
        said = re.sub(r"^(?:ช่วย)?(?:ต่อเกม|เล่นต่อจากเดิมในเกม)หมากรุก", "เล่นหมากรุกต่อ", said)
    if not BEGINS.match(said) or AS_TEXT.search(said):
        return None
    watches, lasts, until = WATCHES.search(said), ONWARD.search(said) or KEEP.search(goal), UNTIL.search(said)
    ends = until or WHOLE.search(said)
    if PLAYS.search(said) and not watches and (game := next((k for k, p in GAMES.items() if p.search(said)), None)):
        return "game", game, "won" if re.search(r"(?:จน|ให้).*ชนะ|until .*win", said, re.I) else "on" if lasts else "new" if ANEW.search(said) else ""
    if QUIZ_WORK.search(said) or ANSWERS.search(said) and (lasts or ends or NEXT_PAGE.search(said)):
        return "quiz", bool(HAND_IN.search(said))
    if watches:  # "เล่นเพลงไปเรื่อยๆ": the player goes on by itself
        return None
    once = plain
    for words in (ONWARD, UNTIL, WHOLE):
        once = words.sub(" ", once)
    once = AFTER.sub("", re.sub(r"\s{2,}", " ", once)).strip()
    if not (lasts or ends):
        return ("finish", once) if PLAY_THIS.fullmatch(once) else None
    work, step = WORK.search(once), parse(without_place(once))
    if step and step.kind == "click":
        if NEXT_PAGE.fullmatch(step.target):  # To the end of a story there may be more to choose than this one button
            return ("press", step.target) if lasts and not ends else ("finish", once)
        if (lasts or until) and not work and not BY_LOOK.search(step.target):  # "กดบันทึกให้เสร็จ" is one press
            return "press", step.target
    if not once or WARY.search(said):
        return None
    return ("finish", once) if work and ends else ("rounds", once) if lasts or until else None


TAB = r"(?:แท็?[บป](?!เล)|แถบ)"  # Not แท็บเล็ต
A_NEW_TAB = re.compile(  # "... ในหน้าแท็บใหม่". The preposition may go after "นี้" or a number
    rf"(?:\s*(?:ไว้|ขึ้น|มา|(?<!ถัด)ไป)*\s*(?:ใน|ที่|บน|เป็น|ด้วย)|(?<=นี้)|(?<=แรก)|(?<=\d)|(?<=”))\s*(?:หน้า(?:ต่าง)?\s*)?{TAB}\s*(?:ใหม่|อื่น|แยก)"
    r"|\s+(?:in|into|as) (?:an?other |a |the )?(?:(?:new|separate|background) )*tab\b", re.I
)
THING = r"(?:วิดีโอ|วีดีโอ|คลิป|หนัง|เพลง|ลิ้?ง[กค]์|อัน|ข่าว|บทความ|รูป|เรื่อง|เว็บ|ตัว)"
NEW_TAB_FIRST = re.compile(rf"(?:ช่วย)?(?:เปิด|กด)\s*(?:หน้า)?\s*{TAB}\s*ใหม่\s*(?:ให้|เป็น|ของ|ไปที่|ที่)?\s*((?:หน้า)?{THING}.+)", re.I | re.S)
MIDDLE = re.compile(  # The mouse's middle button. "คลิกตรงกลางจอ" is a place
    r"(?:(?:ช่วย|ใช้|เอา|กด|คลิก)\s*)*(?:เมาส์\s*(?:(?:ปุ่ม|คลิก|กด|ตัว|ตรง)\s*)*กลาง|คลิกกลาง(?=\s*(?:ที่|ตรง))|ปุ่มกลาง\s*(?:ของ)?\s*เมาส์|(?:ปุ่ม)?ลูกกลิ้ง(?:เมาส์)?)"
    r"\s*(?:คลิก|กด)?\s*(?:ที่|ตรง|บน)?\s*(?!(?:หน้า)?จอ|หน้าต่าง)(\S.*)|middle[- ]?click (?:on )?(?:the )?(.+)", re.I | re.S
)
GOES_TO = re.compile(r"(?:ช่วย)?(?:เปิด|กด|คลิก|เข้า|ไป|ดู|เล่น|เอา|(?:open|click|press|show|watch|play|go to)\b)\s*(?:ไป|ดู)?\s*(?:ที่(?!\s*\d))?\s*(.+)", re.I | re.S)
# "เปิด YouTube แท็บใหม่" and "เปิดแท็บใหม่ YouTube", without the "ใน". Only for a website known by its name: tabs are talked about too
SITE_NEW_TAB = re.compile(rf"((?:ช่วย)?เปิด.+?)\s*(?:หน้า\s*)?{TAB}\s*ใหม่|(?:ช่วย)?เปิด\s*(?:หน้า\s*)?{TAB}\s*ใหม่\s*(?:เป็น|ไปที่|ไป|เข้า)?\s*(\S.*)", re.I)
THIS = re.compile(rf"(?:(?:หน้า|{THING})\s*)*(?:นี้|นั้น)|(?:this|that)(?: (?:one|link|video|clip|page|tab|article))?", re.I)
THEN = re.compile(r"\s*(?:,\s*)?(?:แล้วก็|แล้วค่อย|แล้ว|หลังจากนั้น|ต่อจากนั้น|จากนั้น|และ|,|\b(?:and )?then\b|\band\b)\s*", re.I)


def first_of(goal):
    """(the first part, the rest) of a request joined with "แล้ว", "and then" and the like; no rest when it is one part."""
    kept = [m.span() for m in QUOTED.finditer(goal)]
    for hit in THEN.finditer(goal):
        if hit.start() and not any(a < hit.start() < b for a, b in kept):
            return goal[: hit.start()], goal[hit.end():]
    return goal, ""


def in_new_tab(goal):
    """(what comes before, what to open) of a request to open something in a new browser tab, or None. goal: without polite endings."""
    if first := NEW_TAB_FIRST.fullmatch(goal):
        return "", first[1]
    lead, last = "", goal
    while (cut := first_of(last))[1] and GOES_TO.fullmatch(cut[1]):  # Else "แล้ว" is part of a title
        lead, last = goal[: len(goal) - len(cut[1])], cut[1]
    if middle := MIDDLE.fullmatch(last):
        return lead, (middle[1] or middle[2]).strip()
    phrases = list(A_NEW_TAB.finditer(last))
    if not phrases or phrases[-1].end() != len(last.rstrip()):
        return None
    what = GOES_TO.fullmatch(A_NEW_TAB.sub("", last).strip())
    return (lead, what[1]) if what else None


def without_place(goal):
    """The request without the program it happens in and without polite endings."""
    return PLACE.sub("", ENDING.sub("", ALREADY_OPEN.sub("", goal.strip()))).strip()


NUMBERS = {
    "แรก": 1, "หนึ่ง": 1, "สอง": 2, "สาม": 3, "สี่": 4, "ห้า": 5, "สุดท้าย": 0,
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "last": 0,
}
VIDEO_NUMBER = re.compile(  # "กดเล่นคลิปวิดีโอที่สองในหน้า YouTube". With more words, such as a title, those decide
    r"(?:ช่วย)?(?:(?:กด|คลิก|เปิด|เล่น|ดู|เลือก|เข้า|ไป)\s*)+(?:ที่|ตรง)?\s*(?:(?:คลิป|วิดีโอ|วีดีโอ|วิดิโอ)\s*)+(?:อัน|ตัว)?\s*(?:ที่)?\s*"
    r"(?P<thai>\d{1,2}|แรก|หนึ่ง|สอง|สาม|สี่|ห้า)(?:\s*(?:ใน|บน|ของ|จาก)\s*(?:(?:หน้า|จอ|เว็บ|แรก|หลัก|นี้|youtube|ยูทูบ|ยูทูป|chrome|โครม)\s*)+)?[.!]?"
    r"|(?:click|press|play|open|watch|select)\s+(?:on\s+)?(?:the\s+)?(?:(?P<said>first|second|third|fourth|fifth|\d{1,2}(?=st|nd|rd|th))(?:st|nd|rd|th)?\s+(?:video|clip)|(?:video|clip)\s+(?:number\s+)?(?P<number>\d{1,2}))"
    r"(?:\s+(?:in|on)\s+(?:the\s+|this\s+)?(?:page|screen|youtube|chrome))?[.!]?", re.I
)


def video_number(goal):
    """3 for "กดเล่นคลิปวิดีโอที่สาม", 0 when the request does not go by the place in the list."""
    hit = VIDEO_NUMBER.fullmatch(ENDING.sub("", goal.strip())) or VIDEO_NUMBER.fullmatch(without_place(goal))
    said = hit and (hit["thai"] or hit["said"] or hit["number"]).casefold()
    return NUMBERS[said] if said in NUMBERS else int(said or 0)


# "กดหยุดเพลงก่อน", "กดบันทึกเลย": no part of the button's name. But "เพลงก่อน" and "หน้าก่อน" alone are the one before
FOR_NOW = re.compile(r"\s*(?:นี้)?\s*(?:ไว้)?\s*(?:(?<!(?<!หยุด)เพลง)(?<!หน้า)(?<!อัน)(?<!ตัว)(?<!ตอน)(?<!คลิป)(?<!วิดีโอ)ก่อน|เลย|[.!])+$")


def translated(goal, marks, words, typing=False):
    """The one control whose name is the usual English one of the Thai word the request ends with, else None.

    words: {Thai: English names}. The longest word counts: ยางลบ is an eraser, not ลบ. typing: as in direct()."""
    said = FOR_NOW.sub("", without_place(goal))
    if not (thai := max((w for w in words if said.endswith(w)), key=len, default="")):
        return None
    for name in words[thai]:
        found = [n for n, e in marks.items() if e.name.casefold() == name] or [
            n for n, e in marks.items() if e.name.casefold().startswith(name + " ")
        ]
        if typing and len(found) > 1:
            found = [n for n in found if marks[n].role in EDITABLE]
        if found:
            return found[0] if len(found) == 1 else None
    return None


def by_name(goal):
    """One control does it, and the request says which by its name: no picture is needed to choose it."""
    return bool(BY_NAME.search(goal)) and not BY_LOOK.search(goal) and len(JOIN.split(goal)) <= 2


# Typing, searching and other work that no press does
NO_PRESS = re.compile(
    r"^(?:ช่วย)?\s*(?:พิมพ์|เขียน|กรอก|ใส่(?!รูป)|ค้น|หา(?!ร)|เปิด)|เลื่อน|ลาก|วาด|ระบาย|คีย์|สรุป|แปล(?!ง)|คำนวณ|เท่า(?:ไหร่|ไร)|\w\.\w"
    r"|^(?:please )?(?:type|write|enter|search|find|open)\b|\b(?:scroll|drag|draw|key|translate|calculate|summari[sz]e)\b", re.I
)


PRESS = re.compile(r"(?:^|แล้ว|จากนั้น|\s)(?:ช่วย)?(?:กด|คลิก|เลือก|สลับ)|\b(?:click|press|select|choose)\b", re.I)


def wish(goal):
    """Said as a wish ("อยากดูที่เคยดูไป"): no press, no name and no place. One control may do it, under another name."""
    return not (PRESS.search(goal) or LOOKS.search(goal) or QUOTED.search(goal) or OFTEN.search(goal) or NO_PRESS.search(goal.strip()))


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
        return Step("press", text, value=(key[1] or key[2]).replace(" ", ""))
    if OTHER_KEYS.match(bare):
        return Step("press", text)
    if RESULT.match(rest):
        return None
    if QUOTED.fullmatch(bare):  # The label as it stands on the screen; the start of it will do
        return Step("click", text, bare[1:-1], bare[1:-1], loose=frozenset())
    return Step("click", text, TARGET.match(rest)[1].strip(' “”"'), rest.casefold())


def recalled(said, name):
    """A whole title as somebody remembers it: a word or two differ, and the page adds how long the video is."""
    return len(said) > 20 and SequenceMatcher(None, said, name).ratio() >= 0.75


def asks_only_for(goal, item, words):
    """The request is one press, and the name it gives is this control's: pressing it is all there is to do."""
    if len(JOIN.split(QUOTED.sub("“”", goal))) > 1:
        return False
    for said in (goal.strip(), without_place(goal)):
        step = parse(re.sub(r"^(?:ช่วย)?(?:เลือก|select\b|choose\b)", "กด", said, flags=re.I))
        if not step or step.kind != "click":
            continue
        name, target = item.name.casefold(), step.target.casefold()
        if name in (target, step.value):
            return True
        if step.loose is not None and any(begins(name, said) or recalled(said, name) for said in (target, CHANNEL.sub("", target))):
            return True  # The label in quotes: "สี" in "เสียง" and "แล้ว" in a title say nothing about the work
        # A link is often a whole headline, and people say a part of it
        if item.role == "hyperlink" and len(target) > 2 and target in name and not BY_LOOK.search(target):
            return True
    return bool(step and step.kind == "click" and translated(goal, {1: item}, words))


# Said by its look or place: only a control in sight has one, so no menu has to be opened first
LOOKS = re.compile(
    r"ที่\s*(?:\d|หนึ่ง|สอง|สาม|สี่|ห้า)|(?<!หน้า)แรก|สุดท้าย|ซ้าย|ขวา|บนสุด|ล่างสุด|มุม|สี(?:แดง|เขียว|น้ำเงิน|ฟ้า|เหลือง|ส้ม|ม่วง|ชมพู|ดำ|ขาว|เทา)|ไอคอน"
    r"|(?:กด|คลิก|เลือก|ปุ่ม)รูป|\b(?:first|second|third|last|left|right|top|bottom|red|green|blue|yellow|icon)\b", re.I
)
OFTEN = re.compile(r"ทุก|ทั้ง|(?:\d+|สอง|สาม|สี่|ห้า|หลาย)\s*(?:ครั้ง|ที|รอบ|หน้า|อัน)|\b(?:all|every|each|twice|times)\b", re.I)


def one_press(goal):
    """The request asks for a single press, whatever it calls the control."""
    step = parse(re.sub(r"^(?:ช่วย)?(?:เลือก|select\b|choose\b)", "กด", goal.strip(), flags=re.I))
    said = QUOTED.sub("“”", goal)
    return bool(step) and step.kind == "click" and len(JOIN.split(said)) == 1 and not SEVERAL.search(said) and not OFTEN.search(said)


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


# More than one action, said in a way that split() does not read
SEVERAL = re.compile(r"แล้ว|จากนั้น|และ|,|\S\s+(?:ไป|เข้า|เลือก|พิมพ์|ค้น)|\b(?:then|and)\b", re.I)
# Work that is no press, text or program, or has a better way of its own; and conditions
OTHER_WORK = re.compile(
    r"(?<!เ)ปิด|เลื่อน|ลาก|วาด|ระบาย|ค้าง|คลิกขวา|ดับเบิล|ลบ|เล่น|ฟัง|ถ้า|อย่า|ไม่ต้อง|จน(?:กว่า|ถึง|จบ|หมด)|สรุป|อ่าน|บอก|แปล|คำนวณ|คีย์|เว็บ|\w\.\w"
    r"|\b(?:scroll|drag|draw|hold|double|right|close|delete|play|listen|if|until|don't|not|read|tell|translate|key)\b", re.I
)
WRITTEN = re.compile(r"(เปิด|กด|พิมพ์)\s*(?:“([^”]+)”|(.+))")
NO_LABEL = re.compile(r"เปิด|ปิด|กด|เลือก|พิมพ์|คลิก|วาง|ส่ง|ลบ", re.I)
KIND_OF_PLACE = re.compile(r"^(?:เข้า|เมนู|ปุ่ม|แท็บ|ลิงก์)\s*")
SEARCHES = re.compile(r"ค้น|search|find|google", re.I)
ENTERS = re.compile(rf"enter|เอนเทอร์|{SEARCHES.pattern}", re.I)
FILLER = re.compile(
    r"ช่วย|แล้วก็|แล้ว|จากนั้น|และ|ไป|เข้า|ที่|หน้า|ห้อง|ช่อง|แท็บ|เมนู|ปุ่ม|ลิงก์|เปิด|กด|คลิก|เลือก|พิมพ์|คำว่า|ข้อความ|ว่า|ให้|หน่อย|อัน|ชื่อ|ค้นหา|หา"
    r"|เอนเทอร์|ครับ|ค่ะ|คะ|นะ|เปลี่ยน|เป็น|การ|เว็บ|ใน|บน|ของ|ด้วย|ฉัน|ผม|open|click|press|select|choose|enter|type|search|then|and|goto|for|the|\W", re.I
)


def single(goal):
    """A wish for one thing. "แล้ว" may also just end it, or belong to a word such as "ที่ดูไปแล้ว"."""
    return not SEVERAL.search(re.sub(r"แล้ว(?=\s*(?:$|ขึ้น|มา|อยู่|ไหม|หรือ|ให้))", "", ENDING.sub("", goal.strip())))


def unread(goal, plan):
    """The request has several steps, and split() found none or took two for one."""
    said = QUOTED.sub("", goal)
    if len(goal) > 300 or OTHER_WORK.search(said):
        return False
    return any(step.loose is None and SEVERAL.search(step.target) for step in plan) if plan else bool(SEVERAL.search(said))


def written(goal, lines):
    """(steps, whether nothing was left out) from the small model's lines; ([], False) when a line is not the user's own words."""
    def plain(text):
        return re.sub(r"[\s“”\"']+", "", text).casefold()

    said, at, left, found = plain(goal), 0, plain(goal), []
    for line in lines:
        hit = WRITTEN.fullmatch(line.strip())
        words = hit and (hit[2] or hit[3]).strip()
        if not words or hit[1] == "เปิด" and found:
            return [], False
        if hit[1] == "กด" and words.casefold() == "enter":
            found.append(Step("press", "กด enter", value="return"))
            continue
        name = plain(words)
        if said.find(name, at) < 0:
            name = name.removeprefix("การ")
        where = said.find(name, at)
        if where < 0 and hit[1] == "กด" and name == "ค้นหา" and SEARCHES.search(goal):
            where, name = at, ""
        if where < 0 or NO_LABEL.fullmatch(words) or hit[1] == "พิมพ์" and words not in goal:
            return [], False
        at = where + len(name)
        left = left.replace(name, " ", 1) if name else left
        kind = {"เปิด": "open", "กด": "click", "พิมพ์": "type"}[hit[1]]
        if kind == "click":
            found.append(Step(kind, f"กด {words}", KIND_OF_PLACE.sub("", words) or words, words.casefold(), loose=frozenset()))
        else:
            found.append(Step(kind, f"{hit[1]} {words}", value=words))
    order = goal
    for step in found:
        order = order.replace(step.value, " ") if step.kind == "type" else order
    if any(step.kind == "press" for step in found) and not ENTERS.search(order):  # Enter would send a message unasked
        return [], False
    return (found, not FILLER.sub("", left)) if 1 < len(found) < 7 else ([], False)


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
ANY_MEDIA = {  # And the places it plays in: "the second clip in YouTube" went to the link "YouTube"
    "youtube", "spotify", "chrome", "play", "playlist", "song", "songs", "music", "video", "เพลง", "เพลย์ลิสต์", "เพลย์ลิส", "วิดีโอ",
}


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


# Buttons that only open the way to more: pressed for something that is not in sight, they do no harm
OPENS = re.compile(r"settings|preferences|menu|more|options|tools|guide|search|library|ตั้งค่า|เมนู|เพิ่มเติม|ตัวเลือก|เครื่องมือ|คู่มือ|ค้นหา|คลัง", re.I)


def begins(label, name):
    """The label is this name with something after it: "Mute (m)", "Save…", and "1440p60 HD" for 1440p. Not "Page 10" for "Page 1"."""
    after = label[len(name) :][:1]
    return label.startswith(name) and bool(after) and (not after.isalnum() and not "ก" <= after <= "๙" or after.isdigit() and name[-1:].isalpha())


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
            if step.loose is not None and name and begins(e.name.casefold(), name) and e.name not in step.loose
        ]
        if typing and len(found) > 1:
            found = [n for n in found if marks[n].role in EDITABLE]
        return found[0] if len(found) == 1 else None

    if step.kind == "press" and step.value:
        return f"press {step.value}"
    if step.kind == "click" and (
        number := named(step.value) or named(step.target) or step.loose is not None and named(CHANNEL.sub("", step.target))
    ):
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
