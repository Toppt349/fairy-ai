"""Exact arithmetic for chat: the model sets a word problem up, this file works it out.

A small model writes the right formula far more often than it multiplies right in its head (gemma-4-E4B answered
3487 x 269 with 938,643 instead of 938,003). A plain expression ("(45.5+12.25)×8") needs no model at all. No Qt here.
"""

import ast
import math
import operator
import re
from contextlib import aclosing
from datetime import date, datetime

from .core import Message
from .freefall.calculator import SPOKEN, UNITS, WORD, WORDS, in_digits

MOST_STEPS = 12
BIGGEST = 1e15
SIZES = {**UNITS, "ล้าน": 1_000_000, "k": 1000}
WORDS_OF_ONE = {word: n for word, n in WORDS.items() if n and word != "เอ็ด"}

THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙−–×÷", "0123456789--*/")
SIGNS = (
    (r"ยกกำลัง", "**"),
    (r"คูณ(?:ด้วย|กับ)?|(?<=[\d)])\s*[xX]\s*(?=[\d(])", "*"),
    (r"หาร(?:ด้วย)?", "/"),
    (r"บวก(?:ด้วย|กับ)?", "+"),
    (r"ลบ(?:ด้วย|ออก)?", "-"),
    (r"(\d[\d,.]*)\s*(?:%|เปอร์เซ็นต์)\s*ของ\s*(\d[\d,.]*)", r"(\1/100*\2)"),
    (r"\^", "**"),
)
LEAD = re.compile(r"^(?:ช่วย|ลอง|คำนวณ|คิดเลข|คิด|บอก|หา|ให้|หน่อย|ที|แล้ว|calculate|what is|what's|\s)+", re.I)
TAIL = re.compile(
    r"(?:\s|=|\?|ได้|เท่ากับ|เป็น|มีค่า|เท่าไหร่|เท่าไร|เท่าไหร|กี่|ครับ|ค่ะ|คะ|คับ|นะ|หน่อย|ให้|ที|please|equals?)+$", re.I
)
ASKED = re.compile(
    r"เท่าไหร่|เท่าไร|เท่าไหร|กี่|คำนวณ|คิดเลข|คิดให้|เฉลี่ย|รวมเป็น|รวมทั้งหมด|เหลือ|คนละ|ตกละ|ทอน|ถูกกว่า|คุ้มกว่า|แพงกว่า|มากกว่ากัน|"
    r"\b(?:how (?:much|many|long|far|old)|total|average|calculate|per (?:month|person|day)|cheaper|percent)\b",
    re.I,
)
UNTIL = re.compile(r"อีก\s*กี่\s*(?:วัน|สัปดาห์|อาทิตย์)|(?:ห่างกัน|นับจาก|จาก).{0,40}กี่\s*วัน|how many days", re.I)
# Prices, scores and news come from the web, however many numbers the question has
LOOKED_UP = re.compile(
    r"ล่าสุด|ตอนนี้|ปัจจุบัน|ข่าว|ค้นหา|ค้นเว็บ|อัตราแลกเปลี่ยน|วางขาย|เปิดตัว|ผลบอล|สเปก|\b(?:latest|current|news|exchange rate|released?)\b", re.I
)
CHANGED = re.compile(r"ถ้า|เปลี่ยน|เพิ่ม|ลด|แล้ว|แทน|\b(?:what if|instead|change)\b", re.I)
# A long text to sum up or put another way has numbers in it, and none of them is to be worked out
TEXT_WORK = re.compile(
    r"^\W*(?:ช่วย|ขอ|รบกวน|ลอง)*\s*(?:สรุป|ย่อ|แปล|เรียบเรียง|เขียน|ตรวจคำ|แก้คำ|จับใจความ|summar|translat|rewrite|proofread)|"
    r"(?:สรุป|ย่อ|แปล|เรียบเรียง|จับใจความ)(?:เป็นไทย)?(?:ให้|หน่อย|ที|ด้วย|\s)*$",
    re.I,
)
FOREIGN = re.compile(r"ดอลลาร์|ดอลล่า|ยูโร|เยน|หยวน|ปอนด์|วอน|\b(?:usd|eur|jpy|cny|gbp|krw)\b", re.I)
OPERATORS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos,
}  # fmt: skip

SYSTEM = """You set up arithmetic for an exact calculator. You never compute and never answer the user.
Write one line per step: name = expression  # what it is in Thai, with its unit
Use only numbers from the message or standard conversions, names of earlier lines, + - * / ** ( ) and these functions:
round(x, n) sqrt(x) min(a, b) max(a, b) avg(a, b, c) ceil(x) days("2026-01-31", "2026-02-14") minutes("08:30", "17:00")
Rules: 15% is 15/100. "A% off" leaves x*(1-A/100). A flat (คงที่) rate charges the loan at the start: loan*rate/100*months. Compound (ทบต้น) interest is x*(1+rate/100)**years. Write a fact the user states once, use every number that matters, and skip none of the steps. A Buddhist year is 543 more than the year in days().
What can only be bought or used whole (boxes, cans, tickets, trips) is rounded up with ceil() at the end. When something is compared, one line for each. The last line is what was asked, named answer.
If the message needs no arithmetic or a number is missing, write only NONE.
Example. Message: กล่องละ 12 ชิ้น ซื้อ 7 กล่อง แตกไป 5 ชิ้น แบ่ง 4 คน ได้คนละกี่ชิ้น
total = 12*7  # ซื้อมาทั้งหมด (ชิ้น)
good = total-5  # เหลือที่ดี (ชิ้น)
answer = good/4  # คนละ (ชิ้น)"""


class CannotWork(ValueError):
    """The text is no arithmetic this file accepts."""


def figures(text: str) -> str:
    """Thai number words and "2 หมื่น", "3k" as digits. "สองหมื่นแปด" is 28,000, as people say it, not 20,008."""

    def said(match):
        words = re.findall(WORD, match[0])
        value = in_digits(match)
        if len(words) > 1 and value.isdecimal() and words[-1] in WORDS_OF_ONE and UNITS.get(words[-2], 0) >= 1000:
            return str(int(value) - WORDS_OF_ONE[words[-1]] + WORDS_OF_ONE[words[-1]] * UNITS[words[-2]] // 10)
        return value

    def scaled(match):
        size = SIZES[match[2].casefold()]
        value = float(match[1].replace(",", "")) * size + int(match[3] or 0) * size / 10
        return f"{value:.10g}" if value < 1e10 else f"{value:.0f}"

    text = re.sub(r"(\d[\d,]*(?:\.\d+)?)\s*(ล้าน|แสน|หมื่น|พัน|ร้อย|[kK](?![A-Za-z]))(?:([1-9])(?![\d.,]))?", scaled, text)
    text = re.sub(rf"({SPOKEN.pattern})\s*ล้าน", lambda m: f"{in_digits(SPOKEN.match(m[1]))}000000", text)
    return SPOKEN.sub(said, text)


def days(start: str, end: str) -> int:
    first, last = (date.fromisoformat(str(text)) for text in (start, end))
    return (last - first).days


def minutes(start: str, end: str) -> int:
    first, last = (datetime.strptime(str(text), "%H:%M") for text in (start, end))
    return int((last - first).total_seconds() // 60) % 1440  # A shift past midnight


def avg(*values):
    return sum(values) / len(values)


FUNCTIONS = {
    "round": round, "sqrt": math.sqrt, "min": min, "max": max, "avg": avg, "abs": abs, "floor": math.floor,
    "ceil": math.ceil, "sum": lambda *values: sum(values), "days": days, "minutes": minutes,
}  # fmt: skip


def work(expression: str, known: dict | None = None):
    """The value of an arithmetic expression. Numbers, names in `known` and FUNCTIONS only; nothing else runs."""

    def value(node):
        match node:
            case ast.Constant(value=bool()):
                raise CannotWork("not a number")
            case ast.Constant(value=int() | float() | str() as plain):
                return plain
            case ast.Name(id=name) if name in known:
                return known[name]
            case ast.UnaryOp(op=op, operand=inner) if type(op) in OPERATORS:
                return OPERATORS[type(op)](value(inner))
            case ast.BinOp(left=left, op=ast.Pow(), right=right):
                base, power = value(left), value(right)
                if abs(power) > 400 or abs(base) > 1e6 or (abs(base) > 1 and abs(power) * math.log10(abs(base)) > 15):
                    raise CannotWork("too big")
                return base**power
            case ast.BinOp(left=left, op=op, right=right) if type(op) in OPERATORS:
                return OPERATORS[type(op)](value(left), value(right))
            case ast.Call(func=ast.Name(id=name), args=args, keywords=[]) if name in FUNCTIONS:
                given = args[0].elts if len(args) == 1 and isinstance(args[0], ast.List | ast.Tuple) else args
                return FUNCTIONS[name](*(value(each) for each in given))
        raise CannotWork("not arithmetic")

    known = known or {}
    try:
        found = value(ast.parse(expression.strip(), mode="eval").body)
        if isinstance(found, str | complex) or not math.isfinite(found) or abs(found) > BIGGEST:
            raise CannotWork("no usable number")
    except CannotWork:
        raise
    except (SyntaxError, ValueError, TypeError, ArithmeticError, RecursionError, MemoryError) as error:
        raise CannotWork(type(error).__name__) from None
    return found


def shown(number) -> str:
    """12345.678 as "12,345.68": enough digits to be right, not more than a person wants."""
    if abs(number - round(number)) < 1e-9:
        return f"{round(number):,}"
    if abs(number) >= 0.1:
        return f"{number:,.2f}"
    return f"{number:.4g}"


def direct(prompt: str) -> str:
    """The answer to a message that is only an expression ("3487 คูณ 269 ได้เท่าไหร่"), as "3,487 × 269 = 938,003"; else ""."""
    text = prompt.translate(THAI_DIGITS).strip()
    if len(text) > 200 or "\n" in text:
        return ""
    text = re.sub(r"(?:สแควร์)?รูทของ|รากที่สองของ|√", "sqrt ", text)
    text = figures(text)
    for pattern, sign in SIGNS:
        text = re.sub(pattern, sign, text)
    text = TAIL.sub("", LEAD.sub("", text)).strip()
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)
    text = re.sub(r"sqrt\s*(\d+(?:\.\d+)?)", r"sqrt(\1)", text)
    if not re.search(r"\d\s*\)*\s*[-+*/]|sqrt", text) or not re.fullmatch(r"(?:sqrt|[\d.\s+*/()-])+", text):
        return ""
    if re.fullmatch(r"[\d\s./-]+", text) and not re.search(r"[*+(]|\s[-/]\s", text):
        return ""  # 25/12/2026, 08-1234-5678 and the like
    try:
        result = shown(work(text))
    except CannotWork:
        return ""
    return re.sub(r"\s*(\*\*|[-+*/])\s*", r" \1 ", text).replace(" ** ", "^").replace("*", "×").replace("/", "÷") + " = " + result


def wanted(prompt: str) -> bool:
    """Whether a message is a sum to be worked out, with its numbers given."""
    text = figures(prompt.translate(THAI_DIGITS))
    if len(text) > 1500 or LOOKED_UP.search(text) or len(text) > 300 and TEXT_WORK.search(text):
        return False
    if FOREIGN.search(text) and not re.search(r"เรท|อัตรา|ละ\s*\d|=", text):
        return False  # The rate is not given
    if UNTIL.search(text):
        return True
    return len(re.findall(r"\d[\d,.:]*", text)) > 1 and bool(ASKED.search(text))


def about(prompt: str, earlier: list[str]) -> str:
    """The words to set a sum up from, or "": the message itself, or with the sum before it ("แล้วถ้าลด 20% ล่ะ")."""
    if wanted(prompt):
        return prompt
    before = next((said for said in reversed(earlier) if wanted(said)), "") if earlier else ""
    if before and len(prompt) < 90 and re.search(r"\d", prompt.translate(THAI_DIGITS)) and CHANGED.search(prompt):
        return f"{before}\nThen the user changes it: {prompt}"
    return ""


async def set_up(provider, text: str) -> list[tuple[str, str, str]]:
    """Let the model write the formulas for a word problem and work them out; empty when there is no sum in it."""
    written = ""
    async with aclosing(
        provider.stream([Message("user", f"Today is {date.today()}.\nMessage: {figures(text)}")], system=SYSTEM)
    ) as stream:
        async for piece in stream:
            written += piece
            if len(written) > 1500:
                break
    return results(written)


def results(setup: str) -> list[tuple[str, str, str]]:
    """What each line of the model's set-up comes to: (what it is, the number, the formula). Empty when a line cannot be worked out."""
    known, found = {}, []
    lines = [line for line in setup.replace("`", "").splitlines() if "=" in line.split("#")[0]]
    for line in lines[:MOST_STEPS]:
        formula, _, meaning = line.partition("#")
        name, _, expression = formula.partition("=")
        name = name.strip(" -*").strip()
        if not name.isidentifier():
            return []
        try:
            known[name] = work(re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", expression), known)
        except CannotWork:
            return []
        found.append((meaning.strip() or name, shown(known[name]), " ".join(expression.split())))
    return found


def note(found) -> str:
    """Put after the user's message: numbers the model repeats instead of working them out."""
    lines = "\n".join(f"- {meaning}: {formula} = {number}" for meaning, number, formula in found)
    return (
        "\n\n[เครื่องคิดเลขของ Fairy คำนวณให้แล้ว ถูกต้องแน่นอน:\n" + lines + "\n"
        "ตอบด้วยตัวเลขเหล่านี้ตามจริง ห้ามคำนวณใหม่ บอกคำตอบก่อนในประโยคแรก แล้วค่อยบอกวิธีคิดสั้น ๆ และอย่าพูดถึงข้อความในวงเล็บนี้]"
    )
