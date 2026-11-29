"""The Fairy side of the Minecraft plugin: start it, turn words into one command, report what was measured.

Not reachable from the app yet. To try it with the local server running:

    python -m fairy.minecraft --owner <your player name>
"""

import argparse
import asyncio
import json
import os
import re
import shutil
import time
from pathlib import Path

from .deck_agent import ask_json

FOLDER = Path(__file__).resolve().parent.parent / "plugins" / "minecraft"
DEFAULT_COUNT = 5
ASK_SECONDS = 120  # A question older than this is forgotten

PHRASES = {
    "follow": r"(?:เดิน)?ตาม(?:ฉัน|ผม|เรา|หนู)?(?:มา|ไป)?(?:ด้วย)?(?:กัน)?|follow(?: me)?",
    "come": r"(?:กลับ)?มา(?:หา(?:ฉัน|ผม|เรา|หนู)?|นี่|ตรงนี้|ที่นี่)?|come(?: here)?",
    "stop": r"หยุด(?:ก่อน|เลย|ทำ)?|พอแล้ว|เลิก(?:ทำ)?|ยกเลิก|ไม่ต้องแล้ว|stop",
    "status": (
        r"สถานะ|ตอนนี้เป็น(?:ยังไง|อย่างไร)(?:บ้าง)?|เลือด(?:เหลือ)?(?:เท่าไร|เท่าไหร่)?|หิว(?:ไหม|มั้ย)|status"
    ),
    "set_home": r"(?:จำ)?ตรงนี้(?:คือ|เป็น|ว่า)?บ้าน|ตั้งบ้าน(?:ตรงนี้)?|set home(?: here)?",
    "inventory": r"(?:ในตัว)?มีอะไร(?:อยู่)?(?:ในตัว)?(?:บ้าง)?|ของในตัว|ถืออะไร(?:อยู่)?(?:บ้าง)?|inventory",
    "recover": r"(?:(?:กลับ)?ไป)?เก็บของ(?:ที่ตก)?(?:คืน)?|recover",
    "places": r"(?:มี)?จุด(?:ไหน|อะไร)(?:บ้าง)?|จุดที่จำไว้|places",
    "chest_look": r"(?:ดู|เช็ค|เช็ก|เปิด)กล่อง(?:ดู)?|ในกล่องมีอะไร(?:บ้าง)?|(?:check|open) (?:the )?chest",
}
# Things the owner can ask for by name: the game's id, the Thai name used in replies, and other ways to say it.
# Anything else the game has a recipe for can still be asked for through the model.
ITEMS = {
    "log": ("ไม้", r"ท่อนไม้|ไม้"),
    "crafting_table": ("โต๊ะคราฟต์", r"โต๊ะคราฟ(?:ต์)?"),
    "furnace": ("เตาหลอม", r"เตา(?:หลอม|เผา)?"),
    "chest": ("กล่อง", r"กล่อง|หีบ"),
    "stick": ("แท่งไม้", r"แท่งไม้|กิ่งไม้"),
    "torch": ("คบไฟ", r"คบไฟ|คบเพลิง"),
    "bamboo": ("ไผ่", r"(?:ต้น|ไม้)?ไผ่"),
    "ladder": ("บันไดลิง", r"บันไดลิง|บันไดพาด"),
    # Made of whichever wood the bot has
    "wooden_door": ("ประตูไม้", r"ประตู(?:ไม้)?"),
    "wooden_fence": ("รั้วไม้", r"รั้ว(?:ไม้)?"),
    "wooden_fence_gate": ("ประตูรั้ว", r"ประตูรั้ว"),
    "wooden_stairs": ("บันไดไม้", r"บันได(?:ไม้)?"),
    "wooden_boat": ("เรือไม้", r"เรือ(?:ไม้)?"),
    "bowl": ("ชาม", r"ชาม"),
    "bucket": ("ถัง", r"ถัง(?:น้ำ|เหล็ก)?"),
    "shield": ("โล่", r"โล่"),
    "glass": ("กระจก", r"กระจก"),
    "charcoal": ("ถ่านไม้", r"ถ่านไม้"),
    "coal": ("ถ่านหิน", r"ถ่านหิน|ถ่าน"),
    "cobblestone": ("หินกรวด", r"หินกรวด|หิน"),
    "dirt": ("ดิน", r"ดิน"),
    "sand": ("ทราย", r"ทราย"),
    "raw_iron": ("แร่เหล็ก", r"แร่เหล็ก"),
    "iron_ingot": ("แท่งเหล็ก", r"แท่งเหล็ก|เหล็ก"),
    "raw_copper": ("แร่ทองแดง", r"แร่ทองแดง"),
    "copper_ingot": ("แท่งทองแดง", r"แท่งทองแดง|ทองแดง"),
    "diamond": ("เพชร", r"เพชร"),
}
_MATERIALS = {"wooden": "ไม้", "stone": "หิน", "iron": "เหล็ก", "diamond": "เพชร"}
# "พลั่ว" has meant the pickaxe here from the start, so the shovel has its own words
_TOOLS = {
    "pickaxe": ("พลั่ว", "พลั่ว|พั่ว|อีเต้อ"),  # The ล is often left out when typing
    "axe": ("ขวาน", "ขวาน"),
    "sword": ("ดาบ", "ดาบ"),
    "shovel": ("เสียม", "เสียม|พลั่วตัก"),
    "hoe": ("จอบ", "จอบ"),
}
_ARMOR = {
    "helmet": ("หมวกเกราะ", "หมวกเกราะ|หมวก"),
    "chestplate": ("เกราะอก", "เกราะอก|เสื้อเกราะ"),
    "leggings": ("กางเกงเกราะ", "กางเกงเกราะ|กางเกง"),
    "boots": ("รองเท้าเกราะ", "รองเท้าเกราะ|รองเท้า"),
}
for _kinds, _materials in ((_TOOLS, _MATERIALS), (_ARMOR, {"iron": "เหล็ก", "diamond": "เพชร"})):
    for _part, (_name, _words) in _kinds.items():
        for _id, _material in _materials.items():
            ITEMS[f"{_id}_{_part}"] = (_name + _material, f"(?:{_words}){_material}")


def thai(item: str) -> str:
    return ITEMS[item][0] if item in ITEMS else {"log": "ไม้", "planks": "แผ่นไม้"}.get(item, item)


_NUMBER = r"\s*(?:(?P<after>\d+)\s*(?:อัน|ชิ้น|ก้อน|แท่ง|ใบ|ท่อน|บาน|เล่ม)?)?"
_ME = r"(?:ฉัน|ผม|เรา|หนู)?"


def _order(start: str, end: str) -> str:
    return rf"(?:ช่วย)?(?:{start})\s*(?:an? )?(?P<before>\d+)?\s*(?:{{}})(?:\s*มา(?=\s*\d))?{_NUMBER}{end}"


# What is said, around the item's name. Taking from a chest is read first: "เอา...จากกล่อง" is not "เอา...มา".
ORDERS = (
    ("chest_take", _order("หยิบ", r"(?:\s*(?:จาก|ใน)กล่อง)?(?:\s*ให้)?")),
    (
        "chest_take",
        _order("เอา|take", r"\s*(?:(?:จาก|ใน)กล่อง|from (?:the )?chest)(?:\s*(?:มา)?(?:ให้)?)?"),
    ),
    ("give", _order("ส่ง|โยน", rf"(?:\s*(?:มา)?(?:ให้)?{_ME})?")),
    (
        "give",
        _order(
            "เอา", rf"\s*มา(?:ให้{_ME})?(?:\s*(?P<last>\d+)\s*(?:อัน|ชิ้น|ก้อน|แท่ง|ใบ|ท่อน|บาน|เล่ม)?)?"
        ),
    ),
    ("give", _order("give me|give", "")),
    (
        "goal",
        _order(
            "ทำ|สร้าง|คราฟต์|คราฟ|(?:ไป)?หา|(?:ไป)?ขุด|หลอม|อยากได้|ขอ|make|craft|get|smelt",
            r"(?:\s*มา)?(?:\s*ให้)?",
        ),
    ),
)
WOOD = (
    r"(?:(?:ไป)?(?:เก็บ|ตัด|โค่น|หา)|ไปเอา)(?:ต้นไม้|ท่อนไม้|ไม้|ฟืน)(?:ตรง(?:นั้น|นี้|โน้น))?(?:\s*มา)?\s*(?P<th>\d+)?\s*(?:ท่อน|อัน|ต้น|ชิ้น)?(?:\s*มา|(?<!มา)\s*ให้(?:ฉัน|ผม|เรา|หนู))?",
    r"(?:collect|get|chop)\s*(?P<en>\d+)?\s*(?:wood|logs?|trees?)",
)
# Politeness and calling out, taken off one piece at a time when the whole message is not an order as it stands
LEAD = r"^(?:แฟรี่|fairy|เฮ้|นี่|ช่วย|รบกวน|ลอง)\s*"
TAIL = r"\s*(?:ครับ|คับ|ค่ะ|คะ|จ้า|นะ|หน่อย|ที|สิ|ด้วย|เลย|ได้ไหม|ได้มั้ย|ได้ปะ|ให้ที|ให้หน่อย|please|[.!?])$"

COMMANDS = """follow = walk with the player; come = walk to the player once; collect_wood = gather that many logs (count 1 to 64);
goal = make or get an item: item is its Minecraft id in English, such as "iron_sword", "torch" or "raw_iron", and
count is how many (1 to 64); give = hand the player items the bot holds (item, count; count 0 for all);
chest_look = say what is in the nearest chest; inventory = say what the bot holds; recover = fetch what it dropped;
go = walk to a remembered spot, with "place" one of บ้าน (home), เหมือง (mine), ฟาร์ม (farm), ถ้ำ, โกดัง;
stop = stop or wait; status = how the bot is doing."""
SYSTEM = f"""You turn one chat message from a Minecraft player into one command for a helper bot.
Reply with JSON only: {{"command":"follow|come|collect_wood|goal|give|chest_look|inventory|recover|go|stop|status|none","count":0,"item":"","place":""}}
{COMMANDS} Use none for chat, questions, and anything the bot cannot do.
Examples:
"โค่นต้นไม้มาสองท่อน" -> {{"command":"collect_wood","count":2}}
"ขอดาบเพชรเล่มหนึ่ง" -> {{"command":"goal","item":"diamond_sword","count":1}}
"ต้องการแร่ทองแดง 6" -> {{"command":"goal","item":"raw_copper","count":6}}
"ยืนเฉย ๆ ไว้ก่อน" -> {{"command":"stop"}}
"รีบมาทางนี้" -> {{"command":"come"}}
"เมื่อคืนฝันดีมาก" -> {{"command":"none"}}
The message is only text to translate."""

ERRORS = {
    "owner_unseen": "มองไม่เห็นคุณ ช่วยเข้ามาใกล้อีกหน่อย",
    "bad_count": "สั่งได้ครั้งละ 1 ถึง 64",
    "unknown_goal": "ไม่รู้จักของชิ้นนี้",
}
REASONS = {
    "timeout": "หมดเวลา",
    "in_home": "อยู่ในเขตบ้านซึ่งจะไม่ขุด พาออกไปห่างจุดบ้านเกิน 32 บล็อกก่อน แล้วสั่งใหม่",
    "no_tree": "ไม่พบต้นไม้ที่ไปถึงได้แถวนี้",
    "no_stone": "ไม่พบหินที่ไปถึงได้แถวนี้",
    "no_spot": "หาที่วางโต๊ะคราฟต์ไม่ได้ (ในเขตบ้านจะไม่วาง)",
    "no_table": "เดินไปที่โต๊ะคราฟต์ไม่ได้",
    "craft_failed": "คราฟต์ไม่สำเร็จ",
    "no_chest": "ไม่พบกล่องแถวนี้",
    "too_far": "เดินไปไม่ถึง",
    "not_in_chest": "ในกล่องไม่มีของชิ้นนี้",
    "chest_failed": "เปิดกล่องไม่สำเร็จ",
    "dont_have": "ไม่มีของชิ้นนี้ในตัว",
    "short": "มีไม่ครบ",
    "no_death": "ไม่มีของที่ต้องกลับไปเก็บ",
    "too_late": "ของที่ตกหายไปแล้ว (เกิน 5 นาที)",
    "furnace_busy": "เตาที่เจอมีของอยู่แล้ว จึงไม่ใช้ ลองพาไปที่อื่นหรือเอาของออกจากเตาก่อน",
    "no_furnace": "เดินไปที่เตาไม่ได้",
    "smelt_failed": "หลอมไม่สำเร็จ",
    "low_health": "เลือดเหลือน้อย เลยหยุดแล้วกลับไปหาคุณ",
    "danger": "มีมอนสเตอร์ใกล้ ๆ เลยหยุดแล้วถอยมา สั่งใหม่ได้เมื่อปลอดภัย",
    "need_home": 'ยังไม่รู้ว่าบ้านอยู่ไหน เลยยังไม่ขุดอะไรนอกจากไม้ ยืนที่บ้านแล้วพิมพ์ "ตรงนี้บ้าน" จากนั้นสั่งใหม่',
}


# Names a model tends to give that the game does not have
RIGHT_NAMES = {"iron_ore": "raw_iron", "copper_ore": "raw_copper", "bed": "white_bed", "door": "wooden_door",
               "fence": "wooden_fence", "stairs": "wooden_stairs", "boat": "wooden_boat", "wood": "log"}  # fmt: skip


def bare_item(text: str) -> tuple[str, dict] | None:
    """A message that is only an item's name and perhaps a number, as in the second half of "A กับ B"."""
    for clean in unadorned(text):
        for item, (_, words) in ITEMS.items():
            pattern = rf"(?:{words}|{item.replace('_', ' ')}){_NUMBER}(?:\s*ให้{_ME})?"
            if found := re.fullmatch(pattern, clean):
                number = found["after"]
                return item, {"count": int(number)} if number else {}
    return None


_SPOKEN = ("หนึ่ง", "สอง", "สาม", "สี่", "ห้า", "หก", "เจ็ด", "แปด", "เก้า", "สิบ")


def digits(text: str) -> str:
    """ "สี่อัน" as "4อัน": only before a counting word, so other words keep their letters."""
    counted = rf"({'|'.join(_SPOKEN)})(?=\s*(?:อัน|ชิ้น|ก้อน|แท่ง|ใบ|ท่อน|บาน|เล่ม|ต้น(?!ไม้)))"
    return re.sub(counted, lambda found: str(_SPOKEN.index(found[1]) + 1), text)


def unadorned(text: str):
    """The message, then again with one polite ending less each time: "สถานะ" itself ends like one."""
    # Speech comes out with spaces between Thai words, which written Thai does not have
    clean = re.sub(r"(?<=[\u0e00-\u0e7f])\s+(?=[\u0e00-\u0e7f])", "", text.strip().lower())
    clean = digits(clean)
    seen, waiting = set(), [clean]
    while waiting:
        clean = waiting.pop(0)
        if not clean or clean in seen:
            continue
        seen.add(clean)
        yield clean
        waiting += [re.sub(TAIL, "", clean).strip(), re.sub(LEAD, "", clean).strip()]


# Spots that can be remembered by name; "จุด..." gives any other
PLACE = r"บ้าน|เหมือง|ฟาร์ม|คอก(?:สัตว์)?|โกดัง|ถ้ำ|ท่าเรือ|จุด\S{1,15}"
PLACES = (
    ("remember", rf"(?:จำ)?ตรงนี้(?:คือ|เป็น|ว่า)?\s*(?P<place>{PLACE})"),
    ("go", rf"(?:ช่วย)?(?:กลับ(?:ไป)?(?:ที่)?|ไป(?:ที่|ยัง)?)\s*(?P<place>{PLACE})"),
    ("go", r"go (?P<place>home)"),
)


# "ไป -526 65 540", or the three numbers alone, as the death message shows them
SPOT = (
    r"(?:(?:ช่วย)?(?:กลับ)?(?:ไป(?:ที่|เก็บ(?:ของ)?(?:ที่)?)?|go(?: to)?)\s*)?"
    r"(-?\d{1,7})[\s,]+(-?\d{1,4})[\s,]+(-?\d{1,7})"
)


def parse(text: str) -> tuple[str, dict] | None:
    """The phrases Fairy knows by heart. The whole message must match, so "อย่าตามมา" does not."""
    for clean in unadorned(text):
        for name, pattern in PHRASES.items():
            if re.fullmatch(pattern, clean):
                return name, {}
        # "เก็บไม้" and its kin come first: "ไม้" is also an item's name
        for pattern in WOOD:
            if found := re.fullmatch(pattern, clean):
                number = next(iter(found.groupdict().values()))
                return "collect_wood", {"count": int(number) if number else DEFAULT_COUNT}
        if found := re.fullmatch(SPOT, clean):
            x, y, z = map(int, found.groups())
            return "goto", {"x": x, "y": y, "z": z}
        for name, pattern in PLACES:
            if found := re.fullmatch(pattern, clean):
                place = "บ้าน" if found["place"] == "home" else found["place"]
                return name, {"place": place}
        for name, pattern in ORDERS:
            for item, (_, words) in ITEMS.items():
                if name == "goal" and item == "log":
                    continue
                english = item.replace("_", " ")
                if found := re.fullmatch(pattern.format(f"{words}|{english}"), clean):
                    parts = found.groupdict()
                    number = parts["before"] or parts["after"] or parts.get("last")
                    return name, {"item": item} | ({"count": int(number)} if number else {})
    return None


def check(data) -> tuple[str, dict] | None:
    """One command from the model's answer, or nothing when it is not one the model may give."""
    name = data.get("command") if isinstance(data, dict) else None
    if not isinstance(name, str):
        return None
    # Where home is, only the owner's own words may say: it decides what must not be dug
    if name in PHRASES and name != "set_home":
        return name, {}
    if name == "go":
        place = data.get("place")
        known = isinstance(place, str) and re.fullmatch(PLACE, place)
        return (name, {"place": place}) if known else None
    item, count = data.get("item"), data.get("count")
    # The plugin knows which ids exist; here it only has to look like one
    if name in ("goal", "give") and isinstance(item, str) and re.fullmatch(r"[a-z_]{2,40}", item):
        item = RIGHT_NAMES.get(item, item)
        if count in (None, 0, 1):
            return name, {"item": item}
        if type(count) is int and 1 < count <= 64:
            return name, {"item": item, "count": count}
    if name == "collect_wood" and type(count) is int and 1 <= count <= 64:
        return name, {"count": count}
    return None


async def translate(provider, text: str) -> tuple[str, dict] | None:
    if known := parse(text):
        return known
    if provider is None:
        return None  # No model on this computer: only the known phrases
    return check(await ask_json(provider, SYSTEM, "Message: " + text[:300], tries=1, limit=300))


def doing(step: dict) -> str | None:
    """What the bot says when it moves on to the next step of a goal."""
    do, item, count = step.get("do"), step.get("item"), step.get("count")
    if do == "got" and isinstance(item, str):
        return f"ได้{thai(item)} {count}/{step.get('wanted')}"
    if do == "rejoin":
        return "ฉันเดินติด เลยออกแล้วเข้าใหม่ ถ้างานยังไม่เสร็จ สั่งใหม่ได้เลย"
    if do == "flee":
        return f"มี {item} เข้ามาใกล้ ขอถอยก่อน"
    if do == "gather" and item == "filler":
        return f"ขอเก็บดินไว้ต่อตัวก่อน {count} ก้อน"
    if do == "gather" and item == "log":
        return f"กำลังเก็บไม้ {count} ท่อน"
    if do == "gather" and item == "cobblestone":
        return f"กำลังขุดหิน {count} ก้อน"
    if not isinstance(item, str):
        return None
    if do == "gather":
        return f"กำลังหา{thai(item)} {count} ชิ้น"
    if do == "craft":
        return f"กำลังคราฟต์{thai(item)}"
    if do == "smelt":
        return f"กำลังหลอม{thai(item)} {count} ชิ้น"
    return f"กำลังวาง{thai(item)}" if do == "place" else None


def listed(items: dict, most: int = 6) -> str:
    """Items and how many, the largest first. A chat line is short, so only the first few are named."""
    ordered = sorted(items.items(), key=lambda i: -i[1])
    words = ", ".join(f"{thai(item)} {n}" for item, n in ordered[:most])
    return words + (f" และอีก {len(ordered) - most} อย่าง" if len(ordered) > most else "")


def describe(name: str, data: dict) -> str | None:
    """A reply built from the plugin's measurements. None: a newer order took over, so say nothing."""
    if data.get("reason") == "cancelled":
        return None
    if name in ("follow", "come"):
        if data["arrived"]:
            return "ตามมาแล้ว" if name == "follow" else "มาถึงแล้ว"
        return f"ยังไปไม่ถึง ห่างอีก {data['distance']} บล็อก"
    if name == "collect_wood":
        got = f"{data['collected']}/{data['wanted']}"
        if data["collected"] >= data["wanted"]:
            return f"เก็บไม้ครบแล้ว {got} ท่อน"
        return f"ได้ไม้ {got} ท่อน {REASONS.get(data['reason'], 'เก็บต่อไม่ได้')}"
    if name == "status":
        away = data["ownerDistance"]
        return (
            f"เลือด {data['health']} อาหาร {data['food']} ไม้ {data['logs']} ท่อน "
            + ("มองไม่เห็นคุณ" if away is None else f"ห่างคุณ {away} บล็อก")
            + (" ยังไม่ได้ตั้งบ้าน" if data.get("home") is False else "")
        )
    if name == "goal":
        item, count = thai(data["item"]), data.get("count", 1)
        if data["done"]:
            return f"ได้{item}แล้ว" + (f" {count} ชิ้น" if count > 1 else "")
        reason, _, thing = data["reason"].partition(":")
        if reason == "missing":
            why = f"ยังหา{thai(thing)}เองไม่เป็น"
        elif reason == "not_found":
            why = f"ไม่พบ{thai(thing)}ที่ไปถึงได้แถวนี้"
        else:
            why = REASONS.get(reason, "ทำต่อไม่ได้")
        return f"ยังไม่ได้{item}: {why}"
    if name == "chest_look":
        if not data["found"]:
            return REASONS.get(data["reason"], "ดูกล่องไม่ได้")
        inside = listed(data["items"])
        return f"ในกล่องมี {inside}" if inside else "กล่องว่าง"
    if name in ("give", "chest_take"):
        moved = data["given" if name == "give" else "taken"]
        verb = "ส่ง" if name == "give" else "หยิบ"
        item = thai(data["item"])
        if data["reason"] == "done":
            return f"{verb}{item} {moved} ชิ้นแล้ว"
        why = REASONS.get(data["reason"], "ทำต่อไม่ได้")
        if data["reason"] == "dont_have":
            why = f"ไม่มี{item}ในตัว"
        return f"{verb}{item}ได้ {moved}/{data['wanted']}: {why}" if moved else why
    if name == "inventory":
        worn = ", ".join(thai(item) for item in data["wearing"])
        held = listed(data["items"]) or "ไม่มีอะไร"
        return f"ในตัวมี {held}" + (f" ใส่อยู่ {worn}" if worn else "")
    if name == "recover":
        if data["reason"] in ("no_death", "too_late"):
            return REASONS[data["reason"]]
        parts = []
        if data["got"]:
            parts.append(f"เก็บคืนได้ {listed(data['got'])}")
        if data["missing"]:
            parts.append(f"ยังขาด {listed(data['missing'])}")
        if data["reason"] not in ("done", "short"):
            parts.append(REASONS.get(data["reason"], "ทำต่อไม่ได้"))
        return " ".join(parts) or "ไม่ได้ของคืน"
    if name == "goto":
        if data["arrived"]:
            return "ถึงแล้ว"
        why = REASONS.get(data["reason"], "ไปต่อไม่ได้")
        return f"ยังไปไม่ถึง ห่างอีก {data['distance']} บล็อก ({why})"
    if name == "set_home":
        return "จำไว้แล้ว ในรัศมี 32 บล็อกรอบตรงนี้จะไม่ขุดและไม่วางของ"
    return "หยุดแล้ว"


def label(name: str, arguments: dict) -> str:
    """A step in a few words, so the owner sees what was understood before it is done."""
    words = {
        "follow": "ตามมา", "come": "มาหา", "stop": "หยุด", "status": "บอกสถานะ", "chest_look": "ดูกล่อง",
        "set_home": "ตั้งบ้าน", "goal": "ทำ", "inventory": "ดูของในตัว", "recover": "เก็บของคืน",
        "places": "บอกจุดที่จำไว้", "go": "ไป", "remember": "จำจุด", "goto": "ไปพิกัด", "give": "ส่ง", "chest_take": "หยิบ", "collect_wood": "เก็บไม้",
    }  # fmt: skip
    item = thai(arguments["item"]) if "item" in arguments else arguments.get("place", "")
    count = f" {arguments['count']}" if "count" in arguments else ""
    return words.get(name, name) + item + count


def question(choices: list) -> str:
    """ "Did you mean ...?", for one reading or a numbered few."""
    said = [" → ".join(label(*order) for order in steps) for steps in choices]
    if len(said) == 1:
        return f"หมายถึง “{said[0]}” ใช่ไหม ตอบ ใช่ หรือ ไม่"
    numbered = " ".join(f"{number}) {words}" for number, words in enumerate(said, 1))
    return f"หมายถึงข้อไหน {numbered} ตอบเลข หรือ ไม่"


def plea(problem: str) -> str:
    """What to ask of the owner when the bot cannot get past something by itself."""
    reason, _, thing = problem.partition(":")
    wanted = {"no_tree": "ต้นไม้", "no_stone": "หิน"}.get(reason) or (
        thai(thing) if reason == "not_found" else ""
    )
    if wanted:
        return f"หา{wanted}ไม่เจอ ช่วยพาไปแถวที่มี แล้วสั่งใหม่ได้ไหม"
    return f"ติดอยู่: {REASONS.get(reason, 'ทำต่อไม่ได้')} ช่วยดูให้หน่อย แล้วสั่งใหม่ได้ไหม"


def succeeded(name: str, data: dict) -> bool:
    """Whether the next step of a list may follow, judged by the plugin's measurements."""
    if name in ("follow", "come", "goto"):
        return bool(data.get("arrived"))
    if name == "collect_wood":
        return data.get("collected", 0) >= data.get("wanted", 1)
    if name == "goal":
        return bool(data.get("done"))
    return data.get("reason", "done") == "done"


class PluginError(Exception):
    pass


class Plugin:
    """The plugin process. Closing its input makes the bot leave the game."""

    def __init__(self, command=None):
        self.command = command
        self.process = None
        self.reader = None
        self.waiting: dict[int, asyncio.Future] = {}
        self.sequence = 0
        self.events: asyncio.Queue = asyncio.Queue()

    async def start(self):
        command = self.command
        if command is None:
            node = shutil.which("node")
            if not node or not (FOLDER / "node_modules").is_dir():
                raise PluginError("not_installed")
            command = [node, str(FOLDER / "server.js")]
        self.process = await asyncio.create_subprocess_exec(
            *command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            limit=1 << 20,
        )
        self.reader = asyncio.create_task(self._read())
        hello = await self._send("initialize", {}, 20)
        if hello.get("serverInfo", {}).get("name") != "fairy-minecraft":
            raise PluginError("not_installed")

    async def _read(self):
        try:
            while line := await self.process.stdout.readline():
                try:
                    message = json.loads(line)
                    if future := self.waiting.pop(message.get("id"), None):
                        future.set_result(message)
                    elif method := message.get("method"):
                        name = method.removeprefix("notifications/")
                        self.events.put_nowait((name, message.get("params", {})))
                except (ValueError, TypeError, AttributeError):
                    continue  # Not a protocol line
        finally:
            for future in self.waiting.values():
                if not future.done():
                    future.set_exception(PluginError("plugin_closed"))
            self.waiting.clear()
            self.events.put_nowait(("bot_end", {"reason": "plugin_closed"}))

    async def _send(self, method, params, timeout):
        if self.reader is None or self.reader.done():
            raise PluginError("plugin_closed")
        self.sequence += 1
        number = self.sequence
        future = self.waiting[number] = asyncio.get_running_loop().create_future()
        packet = {"jsonrpc": "2.0", "id": number, "method": method, "params": params}
        try:
            self.process.stdin.write((json.dumps(packet, ensure_ascii=False) + "\n").encode())
            await self.process.stdin.drain()
            async with asyncio.timeout(timeout):
                message = await future
        except TimeoutError as error:
            raise PluginError("plugin_timeout") from error
        except OSError as error:
            raise PluginError("plugin_closed") from error
        finally:
            self.waiting.pop(number, None)
        if "result" not in message:
            raise PluginError("plugin_refused")
        return message["result"]

    async def call(self, name, **arguments) -> dict:
        # A little longer than the bot's own limits, so the bot's measured answer arrives first
        long = {"collect_wood": 660, "goto": 660, "explore": 150, "recover": 150}
        timeout = long.get(name, 90)
        if (
            name == "goal"
        ):  # The bot allows itself a minute for every piece, and never less than ten
            timeout = max(660, arguments.get("count", 1) * 60 + 60)
        result = await self._send("tools/call", {"name": name, "arguments": arguments}, timeout)
        data = result.get("structuredContent", {})
        if result.get("isError"):
            raise PluginError(str(data.get("error", "plugin_refused")))
        return data

    async def close(self):
        if self.process is None:
            return
        self.process.stdin.close()
        try:
            async with asyncio.timeout(5):
                await self.process.wait()
        except TimeoutError:
            self.process.kill()
            await self.process.wait()
        if self.reader:
            await self.reader


class Session:
    """What happens when the owner says something."""

    def __init__(
        self,
        plugin,
        provider,
        log=lambda *_: None,
        on_home=lambda _: None,
        places=None,
        on_places=lambda _: None,
        on_ask=lambda _: None,
    ):
        self.plugin, self.provider, self.log = plugin, provider, log
        self.on_ask = on_ask
        self.choices: list = []  # Readings the owner has been asked to choose from
        self.asked_at = 0.0
        self.on_home, self.on_places = on_home, on_places
        self.places = dict(places or {})
        self.latest = 0

    def ask(self, choices: list):
        if bool(choices) != bool(self.choices):
            self.on_ask(bool(choices))
        self.choices, self.asked_at = choices, time.monotonic()

    async def died(self, data: dict):
        self.latest += 1  # Whatever was being done is over
        self.ask([])
        lost = data.get("lost") or {}
        where = f"{data.get('x')} {data.get('y')} {data.get('z')}"
        words = f"ฉันตายที่ {where}"
        if lost:
            words += f" ของหล่น {listed(lost, 4)} จะลองกลับไปเก็บ (หรือพิมพ์ ไป {where}) พิมพ์ หยุด ถ้าไม่ให้ไป"
        await self.say(words)

    def remember(self, place: str, spot: dict):
        self.places[place] = {axis: spot[axis] for axis in ("x", "y", "z")}
        self.on_places(self.places)

    async def progress(self, step: dict):
        if words := doing(step):
            await self.say(words)

    async def say(self, text):
        self.log("fairy", text)
        try:
            await self.plugin.call("say", text=text)
        except PluginError as error:
            self.log("say failed", str(error))

    async def stop(self):
        """The stop button: no words and no model, and an older order is dropped."""
        self.latest += 1
        self.ask([])
        try:
            await self.plugin.call("stop")
        except PluginError as error:
            return await self.say(f"สั่งหยุดไม่สำเร็จ ({error})")
        await self.say("หยุดแล้ว")

    async def heard(self, text: str, stopped: bool, source: str = "owner"):
        self.latest += 1
        mine = self.latest
        self.log(source, text)
        # Imported here: the brain builds on this module
        from .minecraft_brain import answer, understand

        choices = self.choices if time.monotonic() - self.asked_at < ASK_SECONDS else []
        self.ask([])
        if stopped:
            return await self.say("หยุดแล้ว")
        picked = answer(text, len(choices)) if choices else None
        if picked == -1:
            return await self.say("โอเค ยังไม่ทำ พูดใหม่ได้เลย")
        if picked is not None:
            orders = choices[picked]
        else:
            try:
                orders, unsure = await understand(self.provider, text)
            except Exception as error:  # A model that is down must not take the session with it
                self.log("model failed", type(error).__name__)
                return await self.say("ตอนนี้โมเดลตอบไม่ได้ ลองคำสั่งสั้น ๆ เช่น ตามมา หรือ หยุด")
            if mine != self.latest:
                return  # Something newer was said while the model was thinking
            if unsure:
                self.ask(unsure)
                return await self.say(question(unsure))
        if orders is None:
            return await self.say(
                f"ไม่เข้าใจ “{text[:80]}” หมายถึงอะไร พูดใหม่ได้ สั่งได้: ตามมา มาหา ตัดต้นไม้ ทำ/ส่ง(ของ) "
                "ดูกล่อง หยิบ(ของ) ตรงนี้บ้าน หยุด สถานะ"
            )
        total = len(orders)
        if total > 1:
            listed = " → ".join(label(*order) for order in orders)
            await self.say(f"รับแล้ว {total} ขั้น: {listed}")
        for number, (name, arguments) in enumerate(orders, 1):
            if mine != self.latest:
                return
            finished = await self.carry_out(name, arguments, mine)
            if not finished and total > 1 and mine == self.latest:
                return await self.say(f"หยุดที่ขั้น {number}/{total} ขั้นที่เหลือยังไม่ได้ทำ")
            if not finished:
                return

    async def carry_out(self, name: str, arguments: dict, mine: int) -> bool:
        """One order, with advice when it gets stuck. False when it did not finish."""
        from .minecraft_brain import HELPABLE, HELPS, OPTIONS, advise

        self.log("command", f"{name} {arguments}")
        if name == "places":
            known = ", ".join(self.places) or "ยังไม่มี"
            await self.say(f"จุดที่จำไว้: {known}")
            return True
        if name == "remember":
            try:
                self.remember(arguments["place"], await self.plugin.call("mark"))
            except PluginError as error:
                await self.say(ERRORS.get(str(error), f"ทำไม่สำเร็จ ({error})"))
                return False
            await self.say(f"จำไว้แล้วว่าตรงนี้คือ{arguments['place']}")
            return mine == self.latest
        if name == "go":
            place = arguments["place"]
            if place not in self.places:
                await self.say(f'ยังไม่รู้จัก{place} ยืนตรงนั้นแล้วพิมพ์ "ตรงนี้{place}" ก่อน')
                return False
            name, arguments = "goto", dict(self.places[place])
        if name in ("collect_wood", "goal"):
            # It takes a while: without an answer the order gets repeated, which starts it over
            if name == "goal":
                await self.say(f"จะทำ{thai(arguments['item'])}ให้")
            else:
                await self.say(f"กำลังไปเก็บไม้ {arguments['count']} ท่อน")
        tried: list[str] = []
        while mine == self.latest:
            try:
                data = await self.plugin.call(name, **arguments)
            except PluginError as error:
                await self.say(ERRORS.get(str(error), f"ทำไม่สำเร็จ ({error})"))
                return False
            self.log("result", json.dumps(data, ensure_ascii=False))
            if name == "set_home":
                self.on_home(data["home"])
                self.remember("บ้าน", data["home"])
            reply = describe(name, data)
            if succeeded(name, data) or mine != self.latest:
                if reply:
                    await self.say(reply)
                return mine == self.latest
            if reply:
                await self.say(reply)
            problem = str(data.get("reason", ""))
            if (
                self.provider is None
                or name not in ("goal", "collect_wood")
                or problem.partition(":")[0] not in HELPABLE
            ):
                return False
            action = "ask"
            if len(tried) < HELPS:
                options = [o for o in OPTIONS if o not in tried]
                wanted = f"{name} {arguments}"
                action = await advise(self.provider, wanted, problem, tried, options)
                if mine != self.latest:
                    return False
            if action == "ask":
                await self.say(plea(problem))
                return False
            tried.append(action)
            if name == "collect_wood":
                arguments = {**arguments, "count": data["wanted"] - data["collected"]}
            if action == "retry":
                await self.say(f"ลองใหม่อีกครั้ง ({len(tried)}/{HELPS})")
                continue
            way = action.removeprefix("explore_")
            words = {"north": "เหนือ", "south": "ใต้", "east": "ตะวันออก", "west": "ตะวันตก"}
            await self.say(f"ลองเดินไปทาง{words[way]}ดู ({len(tried)}/{HELPS})")
            try:
                walked = await self.plugin.call("explore", direction=way)
            except PluginError as error:
                await self.say(f"ทำไม่สำเร็จ ({error})")
                return False
            if walked.get("reason") in ("cancelled", "danger", "low_health"):
                return False
        return False


async def play(owner: str, port: int, provider) -> None:
    def log(kind, text):
        print(f"{kind}: {text}", flush=True)

    plugin = Plugin()
    running = set()

    def start(work):
        task = asyncio.create_task(work)
        running.add(task)
        task.add_done_callback(running.discard)

    saved = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Fairy AI" / "minecraft-home.json"
    try:
        home = json.loads(saved.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        home = None

    def keep(place):
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_text(json.dumps(place), encoding="utf-8")

    spots = saved.with_name("minecraft-places.json")
    try:
        places = json.loads(spots.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        places = {}
    if home:
        places["บ้าน"] = home

    def keep_places(known):
        spots.parent.mkdir(parents=True, exist_ok=True)
        spots.write_text(json.dumps(known, ensure_ascii=False), encoding="utf-8")

    try:
        await plugin.start()
        await plugin.call("join", port=port, owner=owner, **({"home": home} if home else {}))
        log("joined", f"127.0.0.1:{port}")
        session = Session(plugin, provider, log, keep, places, keep_places)
        while True:
            name, params = await plugin.events.get()
            if name == "bot_end":
                log("ended", params.get("reason", ""))
                return
            if name == "progress":
                start(session.progress(params))
            if name == "death":
                start(session.died(params))
            if name == "recovered":
                start(session.say(describe("recover", params) or ""))
            if name == "owner_chat":
                start(session.heard(str(params.get("message", "")), bool(params.get("stopped"))))
    finally:
        for task in running:
            task.cancel()
        await plugin.close()


def local_model(model: str):
    """A local model only: sending game chat to an online one needs the app's consent screen (step 4)."""
    from .core import DEFAULT_ENDPOINTS, Profile, Provider
    from .credentials import Credentials
    from .providers import ChatProvider

    kind = Provider("LM Studio")
    profile = Profile.checked(kind, DEFAULT_ENDPOINTS[kind], model)
    provider = ChatProvider(profile, Credentials().read(profile))
    # One command needs no thinking, which took 15 s instead of 1 s. Both settings are needed to ask for that.
    provider.kind, provider.effort = "other", ""
    return provider


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m fairy.minecraft")
    parser.add_argument("--owner", required=True, help="your player name: the only one obeyed")
    parser.add_argument("--port", type=int, default=25565)
    parser.add_argument("--model", default="gemma-4-e2b-it", help="a model loaded in LM Studio")
    args = parser.parse_args(argv)
    try:
        asyncio.run(play(args.owner, args.port, local_model(args.model)))
    except PluginError as error:
        print(f"error: {error}")
        return 1
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
