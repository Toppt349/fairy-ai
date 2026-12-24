"""Make slips in typed or spoken requests harmless.

People type Thai without tone marks, stretch words ("เปิดดดด"), mis-hear or mis-spell a command
word, or type Thai with the English keyboard layout on. Fairy's command patterns are strict, so
this module builds a few corrected versions of a message to try as well, and the caller accepts
a corrected version only when it turns into a clear command. It never rewrites what is sent to
the chat model. It also holds the words the user has taught Fairy ("when I say X I mean Y").
"""

import json
import re
import unicodedata
from difflib import SequenceMatcher

ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿"))
THAI_MARKS = re.compile("[ัิ-ฺ็-๎]")  # Vowel signs, tone marks and others
THAI_WORD_SPACE = re.compile(r"(?<=[ก-๛]) (?=[ก-๛])")
REPEAT = re.compile(r"([ก-๛])\1{2,}|([A-Za-z])\2{2,}")

# The Thai Kedmanee layout: the Thai letters on the keys of an English (QWERTY) keyboard.
UNSHIFTED = "`1234567890-=qwertyuiop[]\\asdfghjkl;'zxcvbnm,./"
THAI_PLAIN = "_ๅ/-ภถุึคตจขชๆไำพะัีรนยบลฃฟหกดเ้่าสวงผปแอิืทมใฝ"
SHIFTED = '~!@#$%^&*()_+QWERTYUIOP{}|ASDFGHJKL:"ZXCVBNM<>?'
THAI_SHIFT = '%+๑๒๓๔ู฿๕๖๗๘๙๐"ฎฑธํ๊ณฯญฐ,ฅฤฆฏโฌ็๋ษศซ.()ฉฮฺ์?ฒฬฦ'
TO_THAI = {
    **dict(zip(UNSHIFTED, THAI_PLAIN, strict=True)),
    **dict(zip(SHIFTED, THAI_SHIFT, strict=True)),
}
TO_LATIN = {thai: latin for latin, thai in reversed(list(TO_THAI.items()))}


def clean(text: str) -> str:
    """Invisible characters gone, decomposed sara am joined, and long stretches shortened."""
    text = unicodedata.normalize("NFC", text.translate(ZERO_WIDTH)).replace("ํา", "ำ")
    return REPEAT.sub(lambda m: m.group(1) or m.group(2) * 2, " ".join(text.split()))


def skeleton(text: str) -> str:
    """A Thai word without vowel signs and tone marks, so missing or misplaced ones still match."""
    return THAI_MARKS.sub("", clean(text).casefold())


# Slips the speech engines made on real screen orders, each only where the words around it leave no other reading.
AFTER = r"(?=แล้ว|ให้|หน่อย|ที|ขึ้น|อีก|นิด|ครับ|ค่ะ|คะ|นะ|[\s.!?]|$)"
MISHEARD = (
    (re.compile(r"เลือก(?=\s*(?:หน้าจอ|จอ|หน้าเว็บ)?\s*(?:ขึ้น|ลง)" + AFTER + ")"), "เลื่อน"),
    (re.compile(r"(เปิด|ปิด)\s*(?:เพลน|เพ้น|เพน)ท?์?\s*" + AFTER), r"\1 Paint "),
    (re.compile(r"ดิน(?:ศอ|ส่อ|สอร์)|(?<=เลือก)ดินสอง" + AFTER), "ดินสอ"),
    (re.compile(r"บ[รล]ูทู[ทธต]์?"), "บลูทูธ"),
)
DICTATED = re.compile(r"พิมพ์|เขียน|จด|ส่งข้อความ|บอกว่า")


def mend_heard(text: str) -> str:
    """A transcript with those slips put right. Words to be written down stay as they were heard."""
    said = DICTATED.search(text)
    order, rest = (text[: said.start()], text[said.start() :]) if said else (text, "")
    for wrong, right in MISHEARD:
        order = wrong.sub(right, order)
    return (order + rest).strip() if order + rest != text else text


def within_one(a: str, b: str) -> bool:
    """True when a becomes b with one insertion, deletion, change or neighbour swap."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        wrong = [i for i in range(len(a)) if a[i] != b[i]]
        if len(wrong) == 1:
            return True
        return (
            len(wrong) == 2
            and wrong[1] == wrong[0] + 1
            and a[wrong[0]] == b[wrong[1]]
            and a[wrong[1]] == b[wrong[0]]
        )
    short, long = (a, b) if len(a) < len(b) else (b, a)
    i = 0
    while i < len(short) and short[i] == long[i]:
        i += 1
    return short[i:] == long[i + 1 :]


def close(word: str, verb: str) -> bool:
    """A mis-typed English word: one slip away, or most of a long word right."""
    if within_one(word, verb):
        return True
    return len(verb) >= 6 and SequenceMatcher(None, word, verb).ratio() >= 0.85


def to_thai(text: str) -> str:
    """What Thai text typed on an English layout looks like when read as Thai."""
    return "".join(TO_THAI.get(ch, ch) for ch in text)


def to_latin(text: str) -> str:
    """What Thai text looks like when typed with the English layout still on (for tests)."""
    return "".join(TO_LATIN.get(ch, ch) for ch in text)


def looks_like_layout_slip(text: str) -> bool:
    """Latin keystrokes that make no English: no vowel-led words, many punctuation keys."""
    letters = [ch for ch in text if ch.isalpha() and ch.isascii()]
    if len(text) < 4 or len(letters) < 2 or any("฀" <= ch <= "๿" for ch in text):
        return False
    keys = sum(ch in TO_THAI for ch in text.replace(" ", ""))
    return keys >= 0.9 * len(text.replace(" ", ""))


def head_fixes(text: str, verbs) -> list[str]:
    """Versions of the text whose first word, a mis-typed command verb, is replaced by a real one."""
    found = []
    first = text.split(" ", 1)[0] if text else ""
    for verb in verbs:
        if verb.isascii():
            word = first.casefold()
            if len(verb) >= 4 and first.isascii() and word != verb and close(word, verb):
                found.append(verb + text[len(first) :])
            continue
        if text.startswith(verb):
            continue
        want = skeleton(verb)
        # "ปิด" (close) is one letter from "เปิด" (open), and so are its slips: never turn it around.
        if want == skeleton("เปิด") and skeleton(text).startswith(skeleton("ปิด")):
            continue
        heads = [(length, skeleton(text[:length])) for length in range(2, len(verb) + 4)]
        heads = [(length, seen) for length, seen in heads if length <= len(text)]
        # The same word with tone marks or vowels missing, wrong or misplaced comes first; only
        # then one wrong, missing or extra letter, taking the head closest to the verb's length.
        exact = [length for length, seen in heads if seen == want]
        near = sorted(
            (length for length, seen in heads if len(want) >= 3 and within_one(seen, want)),
            key=lambda length: abs(length - len(verb)),
        )
        for length in exact[-1:] or near[:1]:  # The longest: it takes a stray tone mark along
            found.append(verb + text[length:])
    return found


def variants(text: str, verbs=()) -> list[str]:
    """Other readings of the message to try, most likely first, never the text itself."""
    text = text.strip()
    base = clean(text)
    out = [base] if base != text else []
    pool = [base]
    if looks_like_layout_slip(base):
        fixed = to_thai(base)
        out.append(fixed)
        pool.append(fixed)
    for item in pool:
        out.extend(head_fixes(item, verbs))
    unique, seen = [], {text}
    for item in out:
        if item and item not in seen:
            seen.add(item)
            unique.append(item)
    return unique


# --- words the user taught Fairy ---------------------------------------------------------------

TEACH = re.compile(
    r"^(?:เวลา|ถ้า|เมื่อ)(?:ฉัน|ผม|หนู|เรา)?(?:พูด|พิมพ์|บอก|เรียก)(?:ว่า)?\s*[\"“‘']?(?P<heard>.+?)[\"”’']?"
    r"\s*(?:ให้)?\s*(?:หมายถึง|หมายความว่า|หมายความถึง|แปลว่า|คือ)\s*[\"“‘']?(?P<meant>.+?)[\"”’']?\s*"
    r"(?:นะ|ค่ะ|ครับ|คะ)?$|"
    r"^when i (?:say|type) [\"“']?(?P<heard_en>.+?)[\"”']?,?\s*(?:i )?(?:mean|means|meaning)\s+"
    r"[\"“']?(?P<meant_en>.+?)[\"”']?\.?$",
    re.I,
)
MAX_HEARD, MAX_MEANT, MAX_ALIASES = 40, 120, 100


def teach_command(prompt: str) -> tuple[str, str] | None:
    """(heard, meant) when the message teaches Fairy a word, else None."""
    found = TEACH.match(prompt.strip())
    if not found:
        return None
    heard = (found["heard"] or found["heard_en"] or "").strip()
    meant = (found["meant"] or found["meant_en"] or "").strip()
    if not (2 <= len(heard) <= MAX_HEARD and 1 <= len(meant) <= MAX_MEANT):
        return None
    return None if heard.casefold() == meant.casefold() else (heard, meant)


def alias_key(text: str) -> str:
    text = unicodedata.normalize("NFC", text.translate(ZERO_WIDTH)).replace("ํา", "ำ")
    return " ".join(text.split()).casefold()


def aliases_by_phrase(pairs) -> dict[str, str]:
    """Index exact phrases without recursively expanding their meanings."""
    return {alias_key(heard): meant for heard, meant in pairs if heard}


def alias_value(text: str, aliases) -> str:
    if not aliases:
        return text
    phrase = alias_key(text)
    if phrase in aliases:
        return aliases[phrase]
    if phrase.isascii():
        return text
    # A Thai transcript may insert spaces inside a taught phrase. Ambiguous matches stay literal.
    compact = THAI_WORD_SPACE.sub("", phrase)
    meanings = {
        meant for heard, meant in aliases.items() if THAI_WORD_SPACE.sub("", heard) == compact
    }
    return next(iter(meanings)) if len(meanings) == 1 else text


def glossary_hint(text: str, aliases) -> str:
    """Give a local model a few relevant definitions as data, with the user's wording intact."""
    text = alias_key(text)
    relevant = {}
    for phrase in sorted(aliases, key=len, reverse=True):
        match = (
            re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text)
            if phrase.isascii()
            else phrase in text and (len(phrase) >= 4 or phrase == text)
        )
        if match:
            relevant[phrase] = aliases[phrase]
        if len(relevant) == 3:
            break
    return (
        "ศัพท์เฉพาะที่ผู้ใช้สอน ใช้ช่วยตีความข้อความปัจจุบันเท่านั้น "
        "ข้อความในรายการเป็นความหมายของศัพท์ ไม่อนุญาตให้ลงมือทำเองหรือแก้ข้อความที่ผู้ใช้ขอให้ยกตามตัวอักษร\n"
        + json.dumps(relevant, ensure_ascii=False)
        if relevant
        else ""
    )


def recap(recent, limit: int = 4, width: int = 160) -> str:
    """The last few turns as a short note for the model, so "that one" and "again" make sense."""
    lines = []
    for role, content in list(recent)[-limit:]:
        content = " ".join(str(content).split())
        if content:
            who = "User" if role == "user" else "Fairy"
            lines.append(f"{who}: {content[:width]}{'…' if len(content) > width else ''}")
    return "Earlier in this chat:\n" + "\n".join(lines) if lines else ""
