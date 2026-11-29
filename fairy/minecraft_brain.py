"""Where a model helps the Minecraft bot: orders with several steps, and choosing what to try when it is stuck.

The model only picks from what the bot can already do. It writes no code, and it can neither move the home nor take
from a chest: those two need the owner's own words.
"""

import re
from difflib import SequenceMatcher
from functools import lru_cache

from .deck_agent import ask_json
from .minecraft import ITEMS, bare_item, digits, parse, translate, unadorned

MAX_STEPS = 10
HELPS = 5  # How many times it may be advised about one order before the owner is asked
# Problems that trying somewhere else, or again, may solve. Danger, health, the home rule being unset and things
# there is no way to get are the owner's business.
HELPABLE = {
    "no_tree", "no_stone", "not_found", "stuck", "craft_failed", "no_spot", "no_table", "too_far", "timeout", "in_home",
}  # fmt: skip
OPTIONS = ["explore_north", "explore_south", "explore_east", "explore_west", "retry", "ask"]

_JOINS = (
    r"\s*(?:(?:พอ)?เสร็จแล้ว(?:ก็|ค่อย)?|พอเสร็จ|แล้วก็|แล้วค่อย|หลังจากนั้น|จากนั้น|ต่อจากนั้น|ต่อด้วย|ต่อไป"
    r"|แล้ว|และ|and then|then|and|,)\s*"
)
# Where a new order can begin when nothing joins them, as speech comes out. "มา" alone is too common to cut at.
_VERBS = (
    r"(?=ช่วย|ไป|ตาม|ตัด|โค่น|หา|เก็บ|ทำ|สร้าง|คราฟ|ขุด|หลอม|ขอ|เอา|ส่ง|โยน|หยิบ|ดู|เช็ค|หยุด|กลับ|ตรงนี้|สถานะ"
    r"|มาหา|มานี่)"
)
# Done at once even when it was a model's reading: nothing is dug, used up or handed over
HARMLESS = {"follow", "come", "stop", "status", "inventory", "chest_look", "places"}
_NO = r"ไม่(?:ใช่|เอา|ต้อง)?|ยกเลิก|ผิด|no"
_YES = r"ใช่(?:แล้ว)?|ถูก(?:ต้อง|แล้ว)?|ตกลง|โอเค|ได้|เอา|อือ|อืม|yes|ok(?:ay)?"
# "bring it to me", about whatever the step before it made
_BRING = (
    r"(?:ช่วย)?(?:(?:เอา|ส่ง)(?:มัน)?(?:มา)?(?:ให้)?(?:ฉัน|ผม|เรา|หนู)?|give (?:it|them)(?: to)?(?: me)?)"
)
_WOOD_FOR_ME = (
    r"((?:ตัด|โค่น|หา|เก็บ|ไปเอา)\s*(?:ต้นไม้|ท่อนไม้|ไม้|ฟืน)(?:\s*\d+\s*(?:ท่อน|อัน|ต้น)?)?)"
    r"\s*มา\s*ให้(?=\s*(?:ฉัน|ผม|เรา|หนู))"
)

ADVICE = """A helper bot in Minecraft could not finish its job. Choose what it should try next, from the options only.
explore_* = walk about 30 blocks that way and try again; retry = try again from here; ask = ask the player for help.
Reply with JSON only: {"action":"one of the options"}"""
# "smelt it", about the ore the step before it fetched
_SMELT = r"(?:แล้ว)?(?:ช่วย)?(?:เอาไป)?หลอม(?:มัน)?(?:ให้)?(?:เป็นแท่ง)?(?:ให้)?"
_INGOTS = {"raw_iron": "iron_ingot", "raw_copper": "copper_ingot"}


def split(text: str) -> list[str]:
    """The parts of a message. "กับ" separates only when an item's name follows, as in "ดาบหินกับพลั่วหิน"."""
    names = "|".join(words for _, words in ITEMS.values())
    parts = re.split(_JOINS + rf"|\s*กับ\s*(?=(?:{names}))", text.strip())
    return [p for p in parts if p and p.strip()]


def _run_together(part: str) -> list[str] | None:
    """ "cut wood make a sword follow me" with nothing between: cut so that every piece is a phrase Fairy knows."""
    text = next(unadorned(part), "")
    if not 0 < len(text) <= 200:
        return None
    cuts = [m.start() for m in re.finditer(_VERBS, text) if m.start()] + [len(text)]

    @lru_cache(maxsize=None)
    def rest(start: int) -> tuple | None:
        if start == len(text):
            return ()
        for end in reversed([c for c in cuts if c > start]):  # The longest phrase first
            piece = text[start:end].strip()
            if (parse(piece) or re.fullmatch(_BRING, piece)) and (after := rest(end)) is not None:
                return (piece, *after)
        return None

    found = rest(0)
    return list(found) if found else None


def _parts(text: str) -> list[str]:
    return [
        piece
        for part in split(_bringing(text))
        for piece in ([part] if parse(part) else _run_together(part) or [part])
    ]


def _bringing(text: str) -> str:
    """ "cut wood and bring it to me", said as one phrase, written as its two steps."""
    return re.sub(_WOOD_FOR_ME, r"\1 แล้วเอามาให้", digits(text))


def _about_before(part: str, steps: list, made: dict | None):
    """A part that only makes sense after the one before it."""
    if made and any(re.fullmatch(_BRING, p) for p in unadorned(part)):
        return "give", dict(made)
    if made and made["item"] in _INGOTS and any(re.fullmatch(_SMELT, p) for p in unadorned(part)):
        return "goal", {**made, "item": _INGOTS[made["item"]]}
    # "...and a stone pickaxe": the same thing asked of another item
    if steps and steps[-1][0] in ("goal", "give", "chest_take") and (named := bare_item(part)):
        return steps[-1][0], {"item": named[0], **named[1]}
    return None


def _add(steps: list, order: tuple) -> dict | None:
    """Adds a step, and says what it makes for a later "bring it to me"."""
    name, arguments = order
    if not steps or steps[-1] != order:  # A small model sometimes reads two parts as the same thing
        steps.append(order)
    if name == "collect_wood":
        return {"item": "log", "count": arguments["count"]}
    return dict(arguments) if name in ("goal", "chest_take") else None


def by_heart(text: str) -> list[tuple[str, dict]] | None:
    """The steps when every part is a phrase Fairy knows, with no model at all."""
    if single := parse(text):
        return [single]
    parts = _parts(text)
    if not 0 < len(parts) <= MAX_STEPS:
        return None
    steps, made = [], None
    for part in parts:
        order = parse(part) or _about_before(part, steps, made)
        if order is None:
            return None
        made = _add(steps, order) or made
    return steps


@lru_cache(maxsize=1)
def _candidates() -> list[str]:
    said = [
        "ตามมา", "ตามฉันมา", "มาหา", "มานี่", "หยุด", "สถานะ", "ตัดต้นไม้", "ไปตัดต้นไม้", "เก็บไม้", "ดูกล่อง",
        "มีอะไรในตัว", "เก็บของคืน", "ตรงนี้บ้าน", "กลับบ้าน", "ไปเหมือง", "ไปฟาร์ม",
    ]  # fmt: skip
    for _, (name, _words) in ITEMS.items():
        said += [f"ทำ{name}", f"ขุด{name}", f"หา{name}", f"หยิบ{name}", f"เอา{name}มาให้ฉัน"]
    return [phrase for phrase in said if parse(phrase)]


def _close(part: str, most: int = 3) -> list[tuple[str, dict]]:
    """Known orders that read almost like this one, best first."""
    text = next(unadorned(part), "")
    # Short words are too alike, and a "don't" must never become a "do"
    if not 4 <= len(text) <= 60 or re.search(r"อย่า|ห้าม|ไม่(?!้)|don'?t", text):
        return []
    number = re.search(r"\d+", text)
    bare = re.sub(r"\s*\d+\s*(?:อัน|ชิ้น|ก้อน|แท่ง|ใบ|ท่อน|บาน|เล่ม|ต้น)?", "", text)
    scored = sorted(
        ((SequenceMatcher(None, bare, said).ratio(), said) for said in _candidates()),
        key=lambda pair: -pair[0],
    )
    found = []
    for ratio, said in scored:
        if ratio < 0.8 or (found and ratio < scored[0][0] - 0.08) or len(found) == most:
            break
        name, arguments = parse(said)
        if (
            number
            and name in ("collect_wood", "goal", "give", "chest_take")
            and 0 < int(number[0]) <= 64
        ):
            arguments = {**arguments, "count": int(number[0])}
        if (name, arguments) not in found:
            found.append((name, arguments))
    return found


def suggest(text: str) -> list[list[tuple[str, dict]]]:
    """What a misspoken message may have meant: up to three whole orders to ask about. No model is used."""
    parts = _parts(text)
    if not 0 < len(parts) <= MAX_STEPS:
        return []
    choices, steps, made = [[]], [], None
    for part in parts:
        order = parse(part) or _about_before(part, steps, made)
        near = [order] if order else _close(part)
        if not near:
            return []
        # Only the first unclear part offers several readings; later ones take their best
        if len(choices) == 1 and len(near) > 1:
            choices = [choices[0] + [one] for one in near]
        else:
            choices = [chosen + [near[0]] for chosen in choices]
        made = _add(steps, near[0]) or made
    return choices


def answer(text: str, choices: int) -> int | None:
    """The reply to "did you mean": which choice, -1 for none of them, None when it is not an answer."""
    for clean in unadorned(text):
        if re.fullmatch(_NO, clean):
            return -1
        if re.fullmatch(_YES, clean):
            return 0
        spoken = re.sub(r"^(?:ข้อ|อัน|เบอร์)(?:ที่)?\s*", "", clean)
        spoken = {"หนึ่ง": "1", "แรก": "1", "สอง": "2", "สาม": "3"}.get(spoken, spoken)
        if spoken in ("1", "2", "3"):
            return int(spoken) - 1 if int(spoken) <= choices else None
    return None


async def translate_orders(provider, text: str) -> list[tuple[str, dict]] | None:
    """The commands in a message, in order. Each part is read on its own, which a small model does far better than
    a whole list at once; one part not understood means none of it is done."""
    if known := by_heart(text):
        return known
    parts = _parts(text)
    if not 0 < len(parts) <= MAX_STEPS:
        return None
    steps, made = [], None
    for part in parts:
        order = parse(part) or _about_before(part, steps, made)
        if order is None:
            order = await translate(provider, part)
        if order is None:
            return None
        made = _add(steps, order) or made
    return steps


async def understand(provider, text: str) -> tuple[list | None, list]:
    """(steps to do now, readings to ask about). Only words Fairy knows, and harmless guesses, are done unasked."""
    if known := by_heart(text):
        return known, []
    if near := suggest(text):
        return None, near
    guessed = await translate_orders(provider, text)
    if guessed is None:
        return None, []
    if all(name in HARMLESS for name, _ in guessed):
        return guessed, []
    return None, [guessed]


async def advise(provider, wanted: str, problem: str, tried: list, options: list) -> str:
    """One of `options`; "ask" whenever the answer is anything else."""
    question = (
        f"Wanted: {wanted}\nProblem: {problem}\nAlready tried: {', '.join(tried) or 'nothing'}\n"
        f"Options: {', '.join(options)}"
    )
    try:
        data = await ask_json(provider, ADVICE, question, tries=1, limit=200)
    except Exception:  # A model that is down means the owner is asked
        return "ask"
    action = data.get("action") if isinstance(data, dict) else None
    return action if isinstance(action, str) and action in options else "ask"
