"""The Fairy side of the Fabric mod bridge: a WebSocket server on this computer only, with pairing.

The mod is the hands and eyes; every decision stays here. Protocol: docs/superpowers/plans/2026-12-07-minecraft-fabric-mod.md
"""

import asyncio
import hmac
import ipaddress
import json
import logging
import os
import re
import secrets
import time
import uuid
from http import HTTPStatus
from pathlib import Path

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from . import minecraft_items

LOG = logging.getLogger(__name__)
PROTOCOL = 1
DEFAULT_PORT = 38617
PAIR_SECONDS = 120
HELLO_SECONDS = 5
CALL_SECONDS = 10
LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]"}


class BridgeError(Exception):
    """`code` is a short machine word: not_connected, timeout, bad_host, ..."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def folder() -> Path:
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Fairy AI" / "minecraft-mod"


class Pairing:
    """A long token the mod keeps after typing a short code once; the token is stored here, never in the repository."""

    def __init__(self, directory: Path | None = None, clock=time.monotonic):
        self.file = (directory or folder()) / "token"
        self.clock, self.code, self.until = clock, None, 0.0

    def token(self) -> str | None:
        try:
            return self.file.read_text(encoding="ascii").strip() or None
        except OSError:
            return None

    def new_code(self) -> str:
        self.code, self.until = f"{secrets.randbelow(10**6):06d}", self.clock() + PAIR_SECONDS
        return self.code

    def check(self, token: str | None, code: str | None) -> str | None:
        """The token to give the mod, or None when neither a known token nor a live code was shown."""
        known = self.token()
        if known and isinstance(token, str) and hmac.compare_digest(known.encode(), token.encode()):
            return known
        if (
            self.code
            and isinstance(code, str)
            and self.clock() < self.until
            and hmac.compare_digest(self.code.encode(), code.encode())
        ):
            self.code = None  # one use
            fresh = secrets.token_urlsafe(32)
            self.file.parent.mkdir(parents=True, exist_ok=True)
            self.file.write_text(fresh, encoding="ascii")
            return fresh
        return None


CHEST_WORD = r"กล่อง|หีบ|ถังไม้|chests?|barrels?"
CHEST_ASK = r"หา|มี|ดู|เช็ค|เช็ก|ค้น|แถวนี้|อยู่ไหน|เท่าไร|เท่าไหร่|กี่|find|what|any|check|look|where|how many"
RADIUS = 56  # blocks; the mod only sees chunks the game has loaded
DIRECTIONS = (
    "ทิศเหนือ",
    "ทิศตะวันออกเฉียงเหนือ",
    "ทิศตะวันออก",
    "ทิศตะวันออกเฉียงใต้",
    "ทิศใต้",
    "ทิศตะวันตกเฉียงใต้",
    "ทิศตะวันตก",
    "ทิศตะวันตกเฉียงเหนือ",
)
ASK = r"หยุด|เลิก|เปลี่ยน|ทำให้|ตั้ง|ขอ|อยากให้|เปิด|set|make|change|time|weather"
CLEAR = r"หยุดฝน|ฝน(?:หยุด|เลิก|ไป)|เลิกฝน|ไม่ให้ฝน|หายฝน|ฟ้าใส|ฟ้าแจ่ม|แดดออก|clear|sunny|stop(?: the)? (?:rain|storm)"
TIMES = (  # longest first: "เที่ยงคืน" must win over "เที่ยง" and "กลางคืน"
    ("midnight", "เที่ยงคืน", r"เที่ยงคืน|midnight"),
    ("night", "กลางคืน", r"กลางคืน|ตอนค่ำ|ค่ำ|night"),
    ("noon", "เที่ยง", r"เที่ยง|noon"),
    ("day", "กลางวัน", r"กลางวัน|ตอนเช้า|เช้า|\bday\b"),
)
WEATHERS = (
    ("clear", "ฟ้าโปร่ง", CLEAR),
    ("thunder", "พายุฟ้าคะนอง", r"พายุ|ฟ้าร้อง|ฟ้าผ่า|thunder|storm"),
    ("rain", "ฝนตก", r"ฝน|rain"),
)
SORRY = {
    "no_permission": "ทำไม่ได้: ไม่มีสิทธิ์ใช้คำสั่งในโลกนี้ (ต้องเปิดโกงหรือเป็น OP)",
    "not_in_world": "ทำไม่ได้: ยังไม่ได้อยู่ในโลก",
    "busy": "ยังทำคำสั่งก่อนหน้าไม่เสร็จ รอแป๊บ",
    "busy_screen": "จัดของไม่ได้: มีหน้าต่างอื่นเปิดอยู่ในเกม (หีบ โต๊ะคราฟต์ ฯลฯ) ปิดก่อนนะ",
    "busy_carried": "จัดของไม่ได้: มีของค้างอยู่บนเมาส์ วางลงก่อนนะ",
    "not_changed": "สั่งไปแล้วแต่ในเกมไม่เปลี่ยนตามที่ขอ",
    "bad_value": "ค่าที่ขอไม่ถูกต้อง",
    "left_world": "ออกจากโลกก่อนทำเสร็จ",
    "timeout": "เกมไม่ตอบกลับ",
    "recipes_not_here": "ดูสูตรได้เฉพาะโลกที่เราเปิดเอง (เซิร์ฟเวอร์อื่นไม่บอกสูตร)",
    "no_recipe": "ของชิ้นนี้ไม่มีสูตรคราฟต์หรือเผา ต้องหาในโลกเอา",
    "no_monsters": "ไม่มีมอนสเตอร์ในรัศมี 16 บล็อก",
    "not_connected": "ยังไม่ได้เชื่อมกับเกม",
    "server_not_allowed": "เดินให้ไม่ได้ในเซิร์ฟเวอร์ของคนอื่น (เดินให้ได้เฉพาะโลกที่เราเปิดเอง)",
    "blocked": "เดินไปไม่ได้ มีอะไรขวางอยู่ ลองเดินเข้าไปใกล้อีกหน่อยนะ",
    "hurt": "หยุดเดินเพราะโดนโจมตี",
    "interrupted": "หยุดแล้ว เพราะมีการเปิดหน้าต่างหรือปิดหน้าต่างระหว่างทำ",
    "stopped": "หยุดให้แล้ว",
    "replaced": "เปลี่ยนไปทำคำสั่งใหม่แล้ว",
    "not_opened": "เปิดหน้าต่างช่องเก็บของไม่ได้",
}
RECIPE_WORD = r"คราฟ|สูตร|วิธี(?:ทำ|สร้าง)|(?:ทำ|สร้าง).{0,30}?(?:ยังไง|อย่างไร|ยังงัย)|\bcraft|\brecipe|how (?:do i|to) make"
# What voice typing has really written for game words (seen in the chat history)
MISHEARD = (
    ("จัดข้อ", "จัดของ"),
    ("จัดค่อง", "จัดของ"),
    ("ออปซิ", "ออบซิ"),
    ("คราบโต๊ะ", "คราฟต์โต๊ะ"),
    ("ครับต์", "คราฟต์"),
    ("วิธีครับ", "วิธีคราฟต์"),
    ("ครบเพลิง", "คบเพลิง"),
    ("ต้นกลางวัน", "ตอนกลางวัน"),
)


def heard(text: str) -> str:
    for wrong, right in MISHEARD:
        text = text.replace(wrong, right)
    return text


def named_item(text: str) -> str | None:
    """The item a sentence talks about: the game's own names, everyday names, then the nearest name."""
    from .minecraft import ITEMS

    official = minecraft_items.find(text)
    alias = next(
        (
            (item, found[0])
            for item, pattern in GIVE_NAMES
            if (found := re.search(pattern, text, re.IGNORECASE))
        ),
        None,
    )
    if official and (not alias or official[1] > len(minecraft_items.loose(alias[1]))):
        return official[0]
    if alias:
        return alias[0]
    for item in sorted(ITEMS, key=lambda key: -len(ITEMS[key][0])):
        if re.search(ITEMS[item][1], text):
            return FAMILIES.get(item, (None, item))[1]
    return minecraft_items.guess(text)


def recipe_order(text: str):
    """("recipe", item, name) for "how do I craft a …"."""
    if not re.search(RECIPE_WORD, text, re.IGNORECASE):
        return None
    asking = r"คราฟต์|คราฟ|สูตร|วิธี|อยากรู้|บอก|สอน|ช่วย|หน่อย|ยังไง|อย่างไร|ยังงัย|ครับ|ค่ะ|ได้ไหม|ทำ|สร้าง|how (?:do i|to) make|craft|recipe"
    rest = re.sub(asking, " ", text, flags=re.IGNORECASE)
    item = named_item(rest)
    # a name that itself holds an asking word (the crafting table, the cartography table) was cut apart above
    whole = minecraft_items.find(text)
    if whole and whole[1] > (minecraft_items.find(rest) or (None, 0))[1]:
        item = whole[0]
    return ("recipe", item, item_name(item)) if item else None


async def recipe_run(bridge, item: str, name: str) -> str:
    try:
        result = await bridge.call("recipe", item=item)
    except BridgeError as error:
        result = {"ok": False, "error": error.code}
    if not result.get("ok"):
        return f"{name}: " + reply_for(name, result)
    data = result.get("data") or {}
    needs = ", ".join(f"{item_name(i)} {n}" for i, n in (data.get("needs") or {}).items())
    how = {
        "furnace": "เผาในเตา",
        "stonecutter": "ตัดในเครื่องตัดหิน",
        "smithing": "ใช้โต๊ะตีเหล็ก",
    }.get(data.get("station"), "วางตามตารางทางขวา")
    return f"สูตร{name} ({how}) ใช้ {needs} ได้ {data.get('makes', 1)} ชิ้น"


WALK_WORD = r"เดิน|พา(?:ไป|ฉัน|ผม)|พาเดิน|walk|go to|take me|lead me"
SORT_WORD = (
    r"จัด(?:ของ|เรียง|กระเป๋า|ช่องเก็บ)|เรียง(?:ของ|กระเป๋า)|ทำความสะอาดกระเป๋า|sort|organi[sz]e|tidy"
)
WALK_SECONDS = 75


# The admin commands the mod will build (it checks them again): kind, value, the Thai name, the words that ask for it
ADMIN_WORDS = (
    ("gamemode", "creative", "โหมดสร้างสรรค์", r"ครีเอ(?:ทีฟ|ตีฟ)|creative|โหมดสร้าง"),
    ("gamemode", "survival", "โหมดเอาชีวิตรอด", r"เอาชีวิตรอด|เซอร์ไว|survival"),
    ("gamemode", "spectator", "โหมดผู้ชม", r"โหมดผู้ชม|สเปกเต|สเปคเต|spectator"),
    ("gamemode", "adventure", "โหมดผจญภัย", r"โหมดผจญภัย|adventure"),
    ("effect", "heal", "ฮีลเลือด", r"ฮีล|เติมเลือด|เพิ่มเลือด|รักษาฉัน|\bheal\b"),
    ("effect", "feed", "เติมความอิ่ม", r"เติมอาหาร|หายหิว|ให้อิ่ม|\bfeed\b"),
    ("effect", "night_vision", "มองเห็นในที่มืด", r"มอง(?:เห็น)?(?:กลางคืน|ในที่มืด)|night ?vision"),
    ("effect", "speed", "วิ่งเร็ว", r"วิ่งเร็ว|เพิ่มความเร็ว|\bspeed\b"),
    ("effect", "jump_boost", "กระโดดสูง", r"กระโดดสูง|jump boost"),
    ("effect", "water_breathing", "หายใจใต้น้ำ", r"หายใจใต้น้ำ|water breathing"),
    ("effect", "fire_resistance", "กันไฟ", r"กันไฟ|fire resist"),
    ("effect", "clear", "ล้างเอฟเฟกต์", r"(?:ล้าง|ลบ)เอฟเฟกต์|clear effects?"),
    ("keep_inventory", "off", "ตายแล้วของหล่น", r"(?<!เ)ปิด(?:ของไม่หาย|keep ?inventory)|ตายแล้วของหล่น"),
    ("keep_inventory", "on", "ตายแล้วของไม่หาย", r"ของไม่หาย|ของไม่หล่น|keep ?inventory"),
    ("advance_time", "off", "หยุดเวลา", r"หยุดเวลา|เวลาไม่เดิน|freeze time"),
    ("advance_time", "on", "ให้เวลาเดินต่อ", r"ให้เวลาเดิน|เวลาเดินต่อ|unfreeze time"),
    ("advance_weather", "off", "ล็อกอากาศ", r"ล็อ[กค]อากาศ|อากาศคงที่|หยุดอากาศ"),
    ("spawn_monsters", "off", "ปิดมอนสเตอร์", r"(?:(?<!เ)ปิด|ไม่(?:เอา|ให้มี))มอน|no monsters"),
    ("spawn_monsters", "on", "เปิดมอนสเตอร์", r"เปิดมอน|เอามอนกลับ"),
    (
        "kill_monsters",
        "near",
        "กำจัดมอนรอบตัว",
        r"(?:ฆ่า|กำจัด|จัดการ|ลบ).{0,12}(?:มอน|ซอมบี้|ครีปเปอร์|สเกลเลตัน|แมงมุม|สัตว์ประหลาด|ปีศาจ|ศัตรู)|kill (?:the )?(?:mobs|monsters)",
    ),
    ("spawnpoint", "here", "ตั้งจุดเกิดตรงนี้", r"ตั้งจุดเกิด|จุดเกิดตรงนี้|set ?spawn"),
)
DIFFICULTIES = (
    ("peaceful", "สงบ", r"สงบ|peaceful"),
    ("easy", "ง่าย", r"ง่าย|easy"),
    ("normal", "ปกติ", r"ปกติ|ธรรมดา|normal"),
    ("hard", "ยาก", r"ยาก|hard"),
)


# Fairy's item words that name a family, not one Minecraft item: (what a chest may hold, what is given)
FAMILIES = {
    "log": ("_log", "oak_log"),
    "wooden_door": ("_door", "oak_door"),
    "wooden_fence": ("_fence", "oak_fence"),
    "wooden_fence_gate": ("_fence_gate", "oak_fence_gate"),
    "wooden_stairs": ("_stairs", "oak_stairs"),
    "wooden_boat": ("_boat", "oak_boat"),
}


def is_item(held: str, wanted: str) -> bool:
    return held == wanted or (wanted in FAMILIES and held.endswith(FAMILIES[wanted][0]))


THAI_NUMBERS = (
    ("สิบ", 10),
    ("เก้า", 9),
    ("แปด", 8),
    ("เจ็ด", 7),
    ("หก", 6),
    ("ห้า", 5),
    ("สี่", 4),
    ("สาม", 3),
    ("สอง", 2),
    ("หนึ่ง", 1),
)


# The speech model often writes "เสก" as "เศษ" or "เสด", so those count at the start of a sentence
GIVE_WORD = re.compile(
    r"เสก|^\s*(?:ช่วย)?(?:เศษ|เสด|เส็ก|ขอ(?!โหมด))|\bgive\b|\bspawn me\b", re.IGNORECASE
)
STACK_WORD = r"ส(?:แต|ตั)\S?[กค]?|stack|กอง"
# Names players say that are not in Fairy's short item list, longest first
GIVE_NAMES = (
    ("enchanted_golden_apple", r"แอปเปิ้?ลทองเอน"),
    ("golden_apple", r"แอปเปิ้?ลทอง"),
    ("totem_of_undying", r"โทเท็ม|totem"),
    ("ender_pearl", r"ไข่มุกเอนเดอร์|เอนเดอร์เพิร์ล"),
    ("netherite_ingot", r"แท่งเนเธอ\S{0,2}ไร"),
    ("diamond", r"ไดม่?อนด?์?|ดิมอน"),
    ("cooked_beef", r"สเต็?ก|เนื้อย่าง|เนื้อสุก"),
    ("gold_ingot", r"แท่งทอง|ทองคำ"),
    ("emerald", r"มรกต|เอมเมอ"),
    ("obsidian", r"ออบซิเดียน|หินออบ"),
    ("experience_bottle", r"ขวด(?:xp|ประสบการณ์)"),
    ("water_bucket", r"ถังน้ำ"),
    ("lava_bucket", r"ถังลาวา"),
    ("elytra", r"ปีก|อีไลตร้า"),
    ("firework_rocket", r"พลุ|จรวด"),
    ("flint_and_steel", r"ไฟแช็ก|หินเหล็กไฟ"),
    ("ender_chest", r"กล่องเอนเดอร์"),
    ("redstone", r"เรดสโตน"),
    ("lapis_lazuli", r"ลาพิส"),
    ("string", r"เส้นด้าย|ใยแมงมุม"),
    ("feather", r"ขนนก"),
    ("leather", r"หนังสัตว์"),
    ("bone", r"กระดูก"),
    ("gunpowder", r"ดินปืน"),
    ("oak_planks", r"ไม้กระดาน|แผ่นไม้"),
    ("arrow", r"ลูกธนู"),
    ("bow", r"ธนู"),
    ("bread", r"ขนมปัง"),
    ("apple", r"แอปเปิ้?ล"),
    ("tnt", r"ระเบิด|tnt"),
    ("saddle", r"อานม้า"),
    ("white_bed", r"เตียง"),
    ("wheat", r"ข้าวสาลี"),
)


def how_many(text: str) -> int:
    count = re.search(r"\d+", text)
    n = int(count[0]) if count else next((v for word, v in THAI_NUMBERS if word in text), 1)
    if re.search(STACK_WORD, text, re.IGNORECASE):
        n *= 64
    return max(1, min(n, 640))


def item_name(item: str) -> str:
    from .minecraft import thai

    return minecraft_items.name(item) or thai(item)


def give(item: str, n: int, name: str):
    return "admin", ("give", f"{item} {n}"), f"เสก {name} {n} ชิ้น"


def give_order(text: str):
    """The give order for an item the tables know or an English id, else None (the model may name the item)."""
    from .minecraft import ITEMS

    n = how_many(text)
    alias = next(
        (
            (item, found)
            for item, pattern in GIVE_NAMES
            if (found := re.search(pattern, text, re.IGNORECASE))
        ),
        None,
    )
    official = minecraft_items.find(text)
    # the longer match wins: "แอปเปิลทอง" must not become the official "แอปเปิล"
    if official and (not alias or official[1] > len(minecraft_items.loose(alias[1][0]))):
        return give(official[0], n, item_name(official[0]))
    if alias:
        return give(alias[0], n, item_name(alias[0]))
    for item in sorted(ITEMS, key=lambda key: -len(ITEMS[key][0])):
        if re.search(ITEMS[item][1], text):
            return give(FAMILIES.get(item, (None, item))[1], n, ITEMS[item][0])
    english = re.search(
        r"(?:เสก|\bgive(?: me)?)\s*(?:\d+\s*)?([a-z]+(?:_[a-z]+)*)", text, re.IGNORECASE
    )
    if english and ADMIN_KINDS["give"].fullmatch(f"{english[1].lower()} {n}"):
        return give(english[1].lower(), n, english[1].lower())
    return None


async def name_the_item(provider, text: str, state: dict | None = None):
    """The model turns a spoken item name into a Minecraft id. The mod checks the item really arrived."""
    from .deck_agent import ask_json

    system = (
        "The player of Minecraft asks for an item, maybe in Thai or misheard by voice typing. Reply with JSON only: "
        '{"item": "<the Minecraft item id in English, such as golden_carrot>"} or {"item": null} if it is no item.'
    )
    try:
        data = await asyncio.wait_for(
            ask_json(provider, system, recent_text(state or {}) + text[:200], tries=2, limit=200),
            MODEL_SECONDS,
        )
    except Exception as error:  # a model that is off must not stop the bridge
        LOG.warning("local model failed: %s", error)
        return None
    item = data.get("item") if isinstance(data, dict) else None
    if isinstance(item, str):
        item = item.removeprefix("minecraft:")
        if re.fullmatch(r"[a-z][a-z_]{1,39}", item):
            return give(item, how_many(text), item)
    return None


# What makes a sentence about the game. Anything else goes to Fairy as usual (open apps, music, questions, ...)
OUTSIDE_WORDS = r"youtube|ยูทู|เว็บ|โปรแกรม|แอ[ปพ](?!เปิ)|chrome|โครม|notepad|ไฟล์|google|กูเกิ|เพลง|ตั้งเตือน|เตือนฉัน|ข่าว|พรุ่งนี้|วันนี้|line|ไลน์|อีเมล"
GAME_WORDS = (
    r"มายคราฟ|minecraft|ในเกม|ในตัว|กระเป๋า|ช่องเก็บของ|กล่อง|หีบ|บล็อก|มอน(?!ิ)|วาร์ป|โหมด|เลเวล|เลือด|หิว|"
    r"กลางวัน|กลางคืน|ตอนเช้า|เที่ยง|มืด|สว่าง|ฝน|พายุ|ฟ้า(?:ใส|ร้อง|ผ่า|โปร่ง)|อากาศ|ความยาก|จุดเกิด|ในโลก|เพชร|ท่อนไม้|แร่"
)


WEB_WORDS = r"ค้นหา|ค้นข้อมูล|หาข้อมูล|สรุป|\bsearch\b"
IN_GAME_PLACES = r"กล่อง|หีบ|chest|กระเป๋า|ในตัว"


def about_game(text: str) -> bool:
    """Whether a message with no "เกม" in front is about Minecraft (only asked while the mod is connected)."""
    if re.search(OUTSIDE_WORDS, text, re.IGNORECASE):
        return False
    if re.search(WEB_WORDS, text, re.IGNORECASE) and not re.search(
        IN_GAME_PLACES, text, re.IGNORECASE
    ):
        return False
    text = heard(text)
    if re.search(r"คราฟ|สูตร|\bcraft|\brecipe", text, re.IGNORECASE) or recipe_order(text):
        return True
    if sort_order(text) or walk_order(text) or admin_order(text) or chest_order(text):
        return True
    if GIVE_WORD.search(text) and "ขอ" not in text[:8]:
        return True
    if re.search(GAME_WORDS, text, re.IGNORECASE):
        return True
    return False


def admin_order(text: str):
    """("admin", (kind, value), name) for an admin request the fixed phrases can read, else None (the model may)."""

    found = re.search(
        r"(?:วาร์ป|เทเลพอร์ต|teleport|\btp\b)\D*?(-?\d+)[ ,]+(-?\d+)[ ,]+(-?\d+)", text, re.IGNORECASE
    )
    if found:
        place = " ".join(found.groups())
        return "admin", ("teleport", place), f"วาร์ปไป {place}"
    if re.search(r"ความยาก|difficulty|โหมด(?=ง่าย|ยาก|สงบ)", text, re.IGNORECASE):
        rest = re.sub(r"ความยาก|difficulty", "", text, flags=re.IGNORECASE)
        for value, name, pattern in DIFFICULTIES:
            if re.search(pattern, rest, re.IGNORECASE):
                return "admin", ("difficulty", value), f"ความยาก{name}"
        return None
    found = re.search(r"(?:xp|เลเวล|ประสบการณ์)\D{0,8}?(\d+)", text, re.IGNORECASE)
    if found and re.search(r"เพิ่ม|ให้|เสก|add|give", text, re.IGNORECASE):
        return "admin", ("xp", found[1]), f"เพิ่ม {found[1]} เลเวล"
    if GIVE_WORD.search(text) and not re.search(CHEST_WORD, text, re.IGNORECASE):
        if order := give_order(text):
            return order
    for kind, value, name, pattern in ADMIN_WORDS:
        if re.search(pattern, text, re.IGNORECASE):
            return "admin", (kind, value), name
    return None


async def admin_run(bridge, kind: str, value: str, name: str) -> str:
    try:
        result = await bridge.call("admin", kind=kind, value=value)
    except BridgeError as error:
        result = {"ok": False, "error": error.code}
    if not result.get("ok"):
        return reply_for(name, result)
    if (result.get("data") or {}).get("verified"):
        return f"เรียบร้อย: {name}แล้ว"
    return f"ส่งคำสั่ง{name}ให้แล้ว (เกมไม่แจ้งผลให้ตรวจ ลองดูในเกมนะ)"


def sort_order(text: str):
    """("sort_inventory", None, name) for a request to tidy the player's backpack."""
    if re.search(SORT_WORD, text, re.IGNORECASE) and not re.search(CHEST_WORD, text, re.IGNORECASE):
        return "sort_inventory", None, "จัดของ"
    return None


def walk_order(text: str):
    """("walk_chest", item or None, name) for "walk me to the chest (with diamonds)"."""
    if not (
        re.search(WALK_WORD, text, re.IGNORECASE) and re.search(CHEST_WORD, text, re.IGNORECASE)
    ):
        return None
    # the walking word is taken out first: "เดิน" contains the item word "ดิน"
    scan = chest_order(re.sub(WALK_WORD + "|ไป|หา", "", text, flags=re.IGNORECASE) + " หา")
    return "walk_chest", scan[1] if scan else None, "เดินไปกล่อง"


def world_order(text: str):
    """(command, value, Thai name) for a time or weather order, or None. Fixed phrases first; the model comes later."""
    if not re.search(ASK, text, re.IGNORECASE):
        return None
    for value, name, pattern in WEATHERS:
        if re.search(pattern, text, re.IGNORECASE):
            return "set_weather", value, name
    for value, name, pattern in TIMES:
        if re.search(pattern, text, re.IGNORECASE):
            return "set_time", value, name
    return None


def chest_order(text: str):
    """("scan_chests", item id or None) for a chest question the fixed phrases can read, else None.

    A chest word and an asking word are both needed. A named item is looked up in the known item names (the chest
    itself never counts as the item); an item the phrases do not know is left to the model.
    """
    if not (
        re.search(CHEST_WORD, text, re.IGNORECASE) and re.search(CHEST_ASK, text, re.IGNORECASE)
    ):
        return None
    said = re.sub(
        CHEST_WORD + "|" + WALK_WORD + r"|ในตัว|ช่วย|หน่อย|อยู่ไหน|ไหน", " ", text, flags=re.IGNORECASE
    )
    if (official := minecraft_items.find(said)) and official[0] not in ("chest", "barrel"):
        return "scan_chests", official[0]
    if alias := next(
        (item for item, pattern in GIVE_NAMES if re.search(pattern, said, re.IGNORECASE)), None
    ):
        return "scan_chests", alias
    from .minecraft import ITEMS

    # Longest known name first, so "ดาบเพชร" is not read as "เพชร"
    for item in sorted(ITEMS, key=lambda key: -len(ITEMS[key][0])):
        if item != "chest" and re.search(ITEMS[item][1], text):
            return "scan_chests", item
    leftover = re.sub(
        CHEST_WORD
        + "|"
        + CHEST_ASK
        + r"|ใน|ที่|บ้าง|ไหม|มั้ย|อะไร|ของ|ใบ|นี้|ฉัน|ผม|ครับ|ค่ะ|คะ|นะ|หน่อย|the|nearby|around|here|in|is|there|are|my|me|please|\s",
        "",
        text,
        flags=re.IGNORECASE,
    )
    return ("scan_chests", None) if len(leftover) <= 1 else None


def compass(dx: float, dz: float) -> str:
    """Which way a chest lies. Minecraft: east is +x, south is +z."""
    from math import atan2, degrees

    return DIRECTIONS[round((degrees(atan2(dx, -dz)) % 360) / 45) % 8]


def chest_report(data: dict, query: str | None, mine: dict) -> str:
    """Say what the scan found, and say plainly what is not known: a chest nobody opened is not looked into."""
    chests = data.get("chests") or []
    radius = data.get("radius", RADIUS)
    if not chests:
        return f"ไม่เจอกล่องในรัศมี {radius} บล็อก (เท่าที่เกมโหลดไว้)"
    unknown = [c for c in chests if not c.get("known")]
    known = [c for c in chests if c.get("known")]
    tail = f" · มีอีก {len(unknown)} กล่องที่ยังไม่เคยเปิดดู เลยไม่รู้ว่ามีอะไร" if unknown else ""
    if query:
        hits = [
            (c, sum(i["count"] for i in c.get("contents", []) if is_item(i["item"], query)))
            for c in known
        ]
        hits = [(c, n) for c, n in hits if n]
        name = item_name(query)
        if not hits:
            return f"ในกล่องที่เคยเปิดดูไม่มี{name}" + tail
        near, _ = min(hits, key=lambda row: row[0]["distance"])
        way = compass(
            near["x"] + 0.5 - mine.get("x", near["x"]), near["z"] + 0.5 - mine.get("z", near["z"])
        )
        spots = sorted(
            n
            for held, places in (near.get("slots") or {}).items()
            if is_item(held, query)
            for n in places
        )
        where = (
            " อยู่ช่อง " + ", ".join(f"แถว {i // 9 + 1} ช่อง {i % 9 + 1}" for i in spots[:3])
            if spots
            else ""
        )
        return (
            f"เจอ{name} {sum(n for _, n in hits)} ชิ้น ใน {len(hits)} กล่อง ใกล้สุดห่าง {round(near['distance'])} บล็อก{way}{where}"
            + tail
        )
    totals: dict[str, int] = {}
    for c in known:
        for i in c.get("contents", []):
            totals[i["item"]] = totals.get(i["item"], 0) + i["count"]
    head = f"แถวนี้มีกล่อง {len(chests)} ใบ"
    if not known:
        return head + " ยังไม่เคยเปิดดูเลย เลยไม่รู้ว่ามีอะไร"
    top = sorted(totals.items(), key=lambda row: -row[1])
    listed = ", ".join(f"{item_name(item)} {n}" for item, n in top[:5]) or "ว่างเปล่า"
    more = f" (+อีก {len(top) - 5} อย่าง)" if len(top) > 5 else ""
    return f"{head} เคยเปิดดู {len(known)} ใบ มี: {listed}{more}" + tail


def reply_for(name: str, result: dict) -> str:
    if result.get("ok"):
        return f"เรียบร้อย: ตอนนี้{name}แล้ว"
    return SORRY.get(result.get("error"), "ทำไม่ได้ (" + str(result.get("error")) + ")")


ACTIONS = {
    "set_time": {"day": "กลางวัน", "noon": "เที่ยง", "night": "กลางคืน", "midnight": "เที่ยงคืน"},
    "set_weather": {"clear": "ฟ้าโปร่ง", "rain": "ฝนตก", "thunder": "พายุฟ้าคะนอง"},
}
ADMIN_KINDS = {
    kind: re.compile(pattern)
    for kind, pattern in {
        "gamemode": r"survival|creative|adventure|spectator",
        "difficulty": r"peaceful|easy|normal|hard",
        "effect": r"heal|feed|night_vision|speed|jump_boost|water_breathing|fire_resistance|clear",
        "give": r"[a-z][a-z_]{1,39} [1-9]\d{0,2}",
        "xp": r"[1-9]\d{0,2}",
        "teleport": r"-?\d{1,8} -?\d{1,3} -?\d{1,8}",
        "spawnpoint": r"here",
        "kill_monsters": r"near",
        **{
            rule: r"on|off"
            for rule in (
                "keep_inventory",
                "advance_time",
                "advance_weather",
                "mob_griefing",
                "spawn_monsters",
            )
        },
    }.items()
}
CLAIMS = r"ได้เลย|เรียบร้อย|ให้แล้ว|แล้วนะ|แล้วค่ะ|นี่คือ|เดี๋ยว|จัดให้|กำลัง|done|here (?:is|you)"
MODEL_SECONDS = 60
CHAT_SYSTEM = """You are Fairy, a small friendly helper living in the player's Minecraft game. Answer in the player's language
(usually Thai), warmly, in at most two short sentences. You can change the time and the weather and look up the chests the player has opened. Reply with JSON only:
{"say": "<your answer>", "action": null}
or, only when the player clearly asks for it, {"say": "<short answer>", "action": {"set_time": "day|noon|night|midnight"}}
or {"say": "<short answer>", "action": {"set_weather": "clear|rain|thunder"}}
or, when the player asks what is in the chests nearby or where an item is, {"say": "<short answer>", "action": {"find_in_chests": "<Minecraft item id in English such as diamond or oak_log, or all>"}}
or, when the player asks to be walked to a chest, {"say": "<short answer>", "action": {"walk_to_chest": "<item id or all>"}}
or, when the player asks to tidy or sort their inventory, {"say": "<short answer>", "action": {"sort_inventory": "yes"}}
or, when the player asks how to craft or make something, {"say": "", "action": {"recipe": "<item id>"}}
Examples: "ทำคบไฟยังไง" -> {"say": "", "action": {"recipe": "torch"}}; "ขอแอปเปิ้ลทองหน่อย" -> {"say": "", "action": {"admin": {"give": "golden_apple 1"}}}; "มืดจัง" -> {"say": "", "action": {"set_time": "day"}}.
Never write that you did something unless you also give the action for it.
Under "Recent" are the last exchanges: use them for "it", "more", "again" and "take me there". If you cannot tell what the
player means (which item, which chest), do not guess: ask one short question in "say" and give no action.
or, for an admin request, {"say": "<short answer>", "action": {"admin": {"<kind>": "<value>"}}} with one of: gamemode survival|creative|adventure|spectator; difficulty peaceful|easy|normal|hard; effect heal|feed|night_vision|speed|jump_boost|water_breathing|fire_resistance|clear; give "<item id> <count>"; xp "<levels>"; teleport "<x> <y> <z>"; spawnpoint here; keep_inventory|advance_time|advance_weather|mob_griefing|spawn_monsters on|off.
Never invent facts about the game state; use only what is given under "State"."""


RECENT_SECONDS = 600  # an old exchange says nothing about what "it" is now
FOLLOW_UP_SECONDS = 90  # after Fairy asks a question, the next words are the answer


def recent_text(state: dict) -> str:
    """The last few exchanges for the model; the bridge keeps them in state["recent"] as (time, player, fairy)."""
    now = time.monotonic()
    lines = [
        f"Player: {said[:150]}\nFairy: {answer[:150]}"
        for when, said, answer in state.get("recent", [])[-4:]
        if now - when < RECENT_SECONDS
    ]
    return "Recent:\n" + "\n".join(lines) + "\n" if lines else ""


def state_line(state: dict) -> str:
    keys = ("health", "food", "dim", "day_time", "raining", "thundering", "held")
    return ", ".join(f"{key}={state[key]}" for key in keys if key in state)


def read_model_answer(data) -> tuple[str, tuple[str, str, str] | None]:
    """(what to say, an allowed action or None) from the model's JSON. Anything outside the allowed list is dropped."""
    if not isinstance(data, dict):
        return "", None
    spoken = data.get("say")
    spoken = " ".join(spoken.split())[:200] if isinstance(spoken, str) else ""
    action = data.get("action")
    if isinstance(action, dict) and len(action) == 1:
        ((command, value),) = action.items()
        if (
            command == "find_in_chests"
            and isinstance(value, str)
            and re.fullmatch(r"[a-z][a-z_]{1,39}", value)
        ):
            return spoken, ("scan_chests", None if value == "all" else value, "")
        if (
            command == "walk_to_chest"
            and isinstance(value, str)
            and re.fullmatch(r"[a-z][a-z_]{1,39}", value)
        ):
            return spoken, ("walk_chest", None if value == "all" else value, "เดินไปกล่อง")
        if command == "admin" and isinstance(value, dict) and len(value) == 1:
            ((kind, wanted),) = value.items()
            if (
                kind in ADMIN_KINDS
                and isinstance(wanted, str)
                and ADMIN_KINDS[kind].fullmatch(wanted)
            ):
                return spoken, ("admin", (kind, wanted), f"{kind} {wanted}")
            return spoken, None
        if (
            command == "recipe"
            and isinstance(value, str)
            and re.fullmatch(r"[a-z][a-z_]{1,39}", value)
        ):
            return spoken, ("recipe", value, item_name(value))
        if command == "sort_inventory" and value == "yes":
            return spoken, ("sort_inventory", None, "จัดของ")
        names = ACTIONS.get(command)
        if names and isinstance(value, str) and value in names:
            return spoken, (command, value, names[value])
    # Small models say "done!" without asking for anything to be done: never pass that on
    if re.search(CLAIMS, spoken):
        spoken = "ฉันยังไม่เข้าใจว่าให้ทำอะไร เลยยังไม่ได้ทำอะไรนะ ลองพูดเช่น “เสกเพชร” หรือ “วิธีคราฟต์คบไฟ”"
    return spoken, None


async def ask_model(provider, text: str, state: dict):
    from .deck_agent import ask_json

    user = f"State: {state_line(state) or 'unknown'}\n{recent_text(state)}Player: {text[:300]}"
    return read_model_answer(
        await asyncio.wait_for(
            ask_json(provider, CHAT_SYSTEM, user, tries=2, limit=600), MODEL_SECONDS
        )
    )


def chest_targets(data: dict, query: str | None) -> list[dict]:
    """The chests worth pointing at, nearest first: the ones holding the item, or every chest when no item was asked for."""
    chests = data.get("chests") or []
    if query:
        chests = [
            c for c in chests if any(is_item(i["item"], query) for i in c.get("contents", []))
        ]
    near = sorted(chests, key=lambda c: c["distance"])[:3]

    def label(c):
        if query:
            n = sum(i["count"] for i in c.get("contents", []) if is_item(i["item"], query))
            return f"{item_name(query)} {n}"
        top = max(c.get("contents", []), key=lambda i: i["count"], default=None)
        return item_name(top["item"]) if top else "ยังไม่เคยเปิดดู"

    return [{"x": c["x"], "y": c["y"], "z": c["z"], "label": label(c)} for c in near]


async def scan_order(bridge, query: str | None, walk: bool = False) -> str:
    try:
        result = await bridge.call("scan_chests", radius=RADIUS)
    except BridgeError as error:
        result = {"ok": False, "error": error.code}
    if not result.get("ok"):
        return reply_for("", result)
    data = result.get("data") or {}
    report = chest_report(data, query, bridge.state)
    targets = chest_targets(data, query)
    if not targets:
        return report
    try:  # the arrow is a nicety: its failure never hides the answer
        seen = next(
            (
                i["item"]
                for c in data.get("chests") or []
                for i in c.get("contents", [])
                if query and is_item(i["item"], query)
            ),
            "",
        )
        await bridge.call("point", targets=targets, item=seen)
        if walk:
            went = await bridge.call("walk_to", timeout=WALK_SECONDS, targets=targets[:1])
            report += " · " + ("เดินมาถึงกล่องแล้ว" if went.get("ok") else reply_for("", went))
    except BridgeError as error:
        report += " · " + reply_for("", {"error": error.code})
    return report


async def sort_order_run(bridge) -> str:
    try:
        result = await bridge.call("sort_inventory", timeout=WALK_SECONDS)
    except BridgeError as error:
        result = {"ok": False, "error": error.code}
    return "จัดของในกระเป๋าเรียบร้อยแล้ว (ไม่แตะแถบด้านล่าง)" if result.get("ok") else reply_for("", result)


async def run_order(bridge, order) -> str:
    command, value, name = order
    if command == "recipe":
        return await recipe_run(bridge, value, name)
    if command == "admin":
        return await admin_run(bridge, *value, name)
    if command == "scan_chests":
        return await scan_order(bridge, value)
    if command == "walk_chest":
        return await scan_order(bridge, value, walk=True)
    if command == "sort_inventory":
        return await sort_order_run(bridge)
    try:
        # rain takes seconds to fade, and the mod waits to see it
        result = await bridge.call(
            command, timeout=25 if command == "set_weather" else CALL_SECONDS, value=value
        )
    except BridgeError as error:
        result = {"ok": False, "error": error.code}
    return reply_for(name, result)


async def handle_chat(bridge, text: str, provider=None) -> str:
    """Answer a line from the game, and remember the exchange so the next line can lean on it."""
    answer = await answer_chat(bridge, text, provider)
    recent = bridge.state.setdefault("recent", [])
    recent.append((time.monotonic(), text[:300], answer))
    del recent[:-6]
    asking = re.search(r"(\?|ไหม|หรือเปล่า|หรือไม่|หรือ)\s*$", answer.strip())
    bridge.state["follow_up_until"] = time.monotonic() + FOLLOW_UP_SECONDS if asking else 0
    return answer


async def answer_chat(bridge, text: str, provider=None) -> str:
    """Do what a line from the game asks and say what really happened (the mod's own result, never "sent").

    Known phrases are done without a model. Anything else goes to the local model, which may answer or ask for a time or
    weather change; its answer is checked against the allowed list first. Without a model the helper says so.
    """
    text = heard(text)
    order = (
        recipe_order(text)
        or sort_order(text)
        or walk_order(text)
        or admin_order(text)
        or world_order(text)
        or chest_order(text)
    )
    if order is not None:
        return await run_order(bridge, order if len(order) == 3 else (*order, ""))
    if (
        provider is not None
        and GIVE_WORD.search(text)
        and (named := await name_the_item(provider, text, bridge.state))
    ):
        return await run_order(bridge, named)
    if provider is None:
        return "ยังไม่ได้ต่อโมเดลในเครื่อง ตอนนี้ทำได้แค่เปลี่ยนเวลา/อากาศ"
    try:
        spoken, action = await ask_model(provider, text, bridge.state)
    except TimeoutError:
        return "โมเดลในเครื่องตอบช้าเกินไป ลองอีกครั้งนะ"
    except Exception as error:  # a model that is off or broken must not stop the bridge
        LOG.warning("local model failed: %s", error)
        return "โมเดลในเครื่องไม่ตอบ (เปิด LM Studio หรือยัง?)"
    if action is None:
        return spoken or "ขอโทษนะ ฉันไม่เข้าใจ ลองพูดอีกแบบได้ไหม"
    done = await run_order(bridge, action)
    return f"{spoken} {done}".strip()


class Bridge:
    def __init__(self, pairing: Pairing | None = None, on_chat=None, on_event=None, features=()):
        self.pairing = pairing or Pairing()
        self.on_chat, self.on_event, self.features = on_chat, on_event, list(features)
        self.state: dict = {}
        self.hello: dict = {}
        self._link = None
        self._waiting: dict[str, asyncio.Future] = {}
        self._tasks: set[asyncio.Task] = set()
        self._server = None
        self.port = 0

    @property
    def connected(self) -> bool:
        return self._link is not None

    async def start(self, port: int = DEFAULT_PORT, host: str = "127.0.0.1") -> int:
        # Game data never leaves this computer: refuse anything but a loopback address
        try:
            if not ipaddress.ip_address(host).is_loopback:
                raise ValueError
        except ValueError:
            raise BridgeError("bad_host") from None
        self._server = await serve(
            self._handle,
            host,
            port,
            process_request=self._guard,
            max_size=1 << 20,
            ping_interval=5,
            ping_timeout=10,
        )
        self.port = self._server.sockets[0].getsockname()[1]
        return self.port

    async def stop(self):
        if self._server:
            self._server.close()
            try:  # A game that does not answer must not hold up (and then crash) Fairy's own closing
                await asyncio.wait_for(self._server.wait_closed(), 1.5)
            except TimeoutError:
                pass  # The loop ends next and drops the connection
            self._server = None

    @staticmethod
    def _guard(connection, request):
        # A web page in a browser always sends Origin; the mod never does. Host must be this computer (DNS rebinding).
        hosts = request.headers.get_all("Host")
        host = hosts[0].rsplit(":", 1)[0] if len(hosts) == 1 else None
        if "Origin" in request.headers or host not in LOCAL_HOSTS:
            return connection.respond(HTTPStatus.FORBIDDEN, "no\n")
        return None

    async def _send(self, link, **message):
        await link.send(json.dumps({"v": PROTOCOL, **message}, ensure_ascii=False))

    async def _handle(self, link):
        try:
            first = json.loads(await asyncio.wait_for(link.recv(), HELLO_SECONDS))
        except (TimeoutError, ValueError, TypeError):
            return await link.close(1008, "hello")
        if not isinstance(first, dict) or first.get("type") != "hello":
            return await link.close(1008, "hello")
        if first.get("v") != PROTOCOL:
            return await link.close(1008, "version")
        token = self.pairing.check(first.get("token"), first.get("pair"))
        if token is None:
            return await link.close(1008, "auth")
        if self._link is not None:
            await self._link.close(1000, "replaced")
        self._link, self.hello, self.state = link, first, {}
        try:
            await self._send(link, type="welcome", token=token, features=self.features)
            async for raw in link:
                await self._receive(raw)
        except ConnectionClosed:
            pass
        finally:
            if self._link is link:
                self._link, self.state = None, {}
                for future in self._waiting.values():
                    if not future.done():
                        future.set_exception(BridgeError("not_connected"))

    def _guarded(self, work):
        """Run a handler beside the reading loop: a handler that calls the mod (say) needs the loop to read its result."""

        async def run():
            try:
                await work
            except Exception:  # a bug in a handler must not drop the game's connection
                LOG.exception("minecraft mod handler failed")

        task = asyncio.create_task(run())
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _receive(self, raw):
        try:
            message = json.loads(raw)
            kind = message["type"]
        except (ValueError, TypeError, KeyError):
            return
        if kind == "catalog":
            LOG.info("minecraft items learnt: %d", minecraft_items.learn(message.get("items")))
        elif kind == "state" and isinstance(message.get("data"), dict):
            self.state.update(message["data"])
        elif kind == "chat" and self.on_chat and isinstance(message.get("text"), str):
            self._guarded(self.on_chat(message["text"]))
        elif kind == "event" and self.on_event:
            self._guarded(self.on_event(message.get("name"), message.get("data") or {}))
        elif kind == "result":
            future = self._waiting.pop(message.get("id"), None)
            if future and not future.done():
                future.set_result(message)

    async def say(self, text: str, level: str = "info") -> dict:
        """One line in the player's game chat, shown only to them."""
        return await self.call("say", text=text, level=level)

    async def call(self, command: str, /, timeout: float = CALL_SECONDS, **fields) -> dict:
        """Send a command and wait for the mod's own `result`: "sent" is never taken as "done"."""
        link = self._link
        if link is None:
            raise BridgeError("not_connected")
        ident = uuid.uuid4().hex
        future = self._waiting[ident] = asyncio.get_running_loop().create_future()
        try:
            await self._send(link, type=command, id=ident, **fields)
            return await asyncio.wait_for(future, timeout)
        except TimeoutError:
            raise BridgeError("timeout") from None
        finally:
            self._waiting.pop(ident, None)


async def _try(model: str = "gemma-4-e2b-it") -> None:
    """Hand test with the real game: python -m fairy.minecraft_mod. Prints a pairing code and everything the mod sends."""

    async def heard(text):
        print("chat:", text, flush=True)
        answer = await handle_chat(bridge, text, provider)
        print("answer:", answer, "| say result:", (await bridge.say(answer)).get("ok"), flush=True)

    async def event(name, data):
        print("event:", name, data, flush=True)

    os.environ.setdefault(
        "QT_QPA_PLATFORM", "offscreen"
    )  # the eye pictures are cut with Qt, no window is shown
    from PySide6.QtGui import QGuiApplication

    from . import minecraft_eye

    app = QGuiApplication.instance() or QGuiApplication([])
    print("eye layers written:", minecraft_eye.export(), flush=True)
    del app
    provider = None
    if model:
        from .minecraft import local_model

        provider = local_model(model)
    print("model:", model or "none", flush=True)
    bridge = Bridge(on_chat=heard, on_event=event)
    port = await bridge.start()
    paired = "already paired" if bridge.pairing.token() else "not paired"
    print(
        f"listening on 127.0.0.1:{port} ({paired}); pairing code: {bridge.pairing.new_code()}",
        flush=True,
    )
    seen = shown = None
    while True:
        await asyncio.sleep(1)
        if (
            not bridge.connected
            and not bridge.pairing.token()
            and bridge.pairing.clock() >= bridge.pairing.until
        ):
            print("new pairing code:", bridge.pairing.new_code(), flush=True)
        if bridge.state != shown:
            shown = dict(bridge.state)
            print("state:", shown, flush=True)
        if bridge.connected and bridge.hello is not seen:
            seen = bridge.hello
            print(
                "mod connected:",
                {k: v for k, v in seen.items() if k not in ("token", "pair")},
                flush=True,
            )
        elif not bridge.connected and seen is not None:
            seen = None
            print("mod disconnected", flush=True)


if __name__ == "__main__":
    import sys

    asyncio.run(_try(sys.argv[1] if len(sys.argv) > 1 else "gemma-4-e2b-it"))
