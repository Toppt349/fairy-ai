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
from pathlib import Path

from .deck_agent import ask_json

FOLDER = Path(__file__).resolve().parent.parent / "plugins" / "minecraft"
DEFAULT_COUNT = 5

PHRASES = {
    "follow": r"ตาม(?:ฉัน|ผม|เรา|หนู)?มา|เดินตาม(?:ฉัน|ผม|เรา|หนู)?(?:มา)?|follow(?: me)?",
    "come": r"มาหา(?:ฉัน|ผม|เรา|หนู)?|มานี่|come(?: here)?",
    "stop": r"หยุด|stop",
    "status": r"สถานะ|ตอนนี้เป็น(?:ยังไง|อย่างไร)(?:บ้าง)?|status",
    "set_home": r"ตรงนี้(?:คือ)?บ้าน|ตั้งบ้าน(?:ตรงนี้)?|set home(?: here)?",
}
# Things the owner can ask for by name: the game's id, the Thai name used in replies, and other ways to say it.
# Anything else the game has a recipe for can still be asked for through the model.
ITEMS = {
    "crafting_table": ("โต๊ะคราฟต์", r"โต๊ะคราฟ(?:ต์)?"),
    "furnace": ("เตาหลอม", r"เตา(?:หลอม|เผา)?"),
    "chest": ("กล่อง", r"กล่อง|หีบ"),
    "stick": ("แท่งไม้", r"แท่งไม้|กิ่งไม้"),
    "torch": ("คบไฟ", r"คบไฟ|คบเพลิง"),
    "ladder": ("บันไดลิง", r"บันไดลิง|บันไดพาด"),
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


MAKE = (
    r"(?:ช่วย)?(?:ทำ|สร้าง|คราฟต์|คราฟ|หา|หลอม|ขุด|เอา|make|craft|get|smelt)\s*(?:an? )?(?P<before>\d+)?\s*"
    r"(?:{})\s*(?:(?P<after>\d+)\s*(?:อัน|ชิ้น|ก้อน|แท่ง|ใบ)?)?(?:\s*ให้)?"
)
WOOD = (
    r"(?:ช่วย)?(?:ไป)?(?:เก็บ|ตัด)ไม้\s*(?:มา)?\s*(?P<th>\d+)?\s*(?:ท่อน|อัน)?(?:มา)?",
    r"(?:collect|get|chop)\s*(?P<en>\d+)?\s*(?:wood|logs?)",
)
TAIL = r"\s*(?:ครับ|คับ|ค่ะ|คะ|จ้า|นะ|หน่อย|ที|สิ|ด้วย|please|[.!?])$"

SYSTEM = """You turn one chat message from a Minecraft player into one command for a helper bot.
Reply with JSON only: {"command":"follow|come|collect_wood|goal|stop|status|none","count":0,"item":""}
follow = walk with the player; come = walk to the player once; collect_wood = gather that many logs (count 1 to 64);
goal = make or get an item: item is its Minecraft id in English, such as "iron_sword", "torch" or "raw_iron", and
count is how many (1 to 64);
stop = stop or wait; status = how the bot is doing. Use none for chat, questions, and anything the bot cannot do.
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
    "furnace_busy": "เตาที่เจอมีของอยู่แล้ว จึงไม่ใช้ ลองพาไปที่อื่นหรือเอาของออกจากเตาก่อน",
    "no_furnace": "เดินไปที่เตาไม่ได้",
    "smelt_failed": "หลอมไม่สำเร็จ",
    "low_health": "เลือดเหลือน้อย เลยหยุดแล้วกลับไปหาคุณ",
    "danger": "มีมอนสเตอร์ใกล้ ๆ เลยหยุดแล้วถอยมา สั่งใหม่ได้เมื่อปลอดภัย",
    "need_home": 'ยังไม่รู้ว่าบ้านอยู่ไหน เลยยังไม่ขุดอะไรนอกจากไม้ ยืนที่บ้านแล้วพิมพ์ "ตรงนี้บ้าน" จากนั้นสั่งใหม่',
}


def parse(text: str) -> tuple[str, dict] | None:
    """The phrases Fairy knows by heart. The whole message must match, so "อย่าตามมา" does not."""
    clean = text.strip().lower()
    while clean:
        for name, pattern in PHRASES.items():
            if re.fullmatch(pattern, clean):
                return name, {}
        for item, (_, words) in ITEMS.items():
            english = item.replace("_", " ")
            if found := re.fullmatch(MAKE.format(f"{words}|{english}"), clean):
                number = found["before"] or found["after"]
                return "goal", {"item": item} | ({"count": int(number)} if number else {})
        for pattern in WOOD:
            if found := re.fullmatch(pattern, clean):
                number = next(iter(found.groupdict().values()))
                return "collect_wood", {"count": int(number) if number else DEFAULT_COUNT}
        # One polite ending at a time: "สถานะ" itself ends like one
        shorter = re.sub(TAIL, "", clean).strip()
        if shorter == clean:
            break
        clean = shorter
    return None


async def translate(provider, text: str) -> tuple[str, dict] | None:
    if known := parse(text):
        return known
    if provider is None:
        return None  # No model on this computer: only the known phrases
    data = await ask_json(provider, SYSTEM, "Message: " + text[:300], tries=1, limit=300)
    name = data.get("command") if isinstance(data, dict) else None
    if not isinstance(name, str):
        return None
    # Where home is, only the owner's own words may say: it decides what must not be dug
    if name in PHRASES and name != "set_home":
        return name, {}
    item = data.get("item")
    # The plugin knows which ids exist; here it only has to look like one
    if name == "goal" and isinstance(item, str) and re.fullmatch(r"[a-z_]{2,40}", item):
        count = data.get("count")
        if count in (None, 0, 1):
            return name, {"item": item}
        if type(count) is int and 1 < count <= 64:
            return name, {"item": item, "count": count}
    count = data.get("count")
    if name == "collect_wood" and type(count) is int and 1 <= count <= 64:
        return name, {"count": count}
    return None


def doing(step: dict) -> str | None:
    """What the bot says when it moves on to the next step of a goal."""
    do, item, count = step.get("do"), step.get("item"), step.get("count")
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
    if name == "set_home":
        return "จำไว้แล้ว ในรัศมี 32 บล็อกรอบตรงนี้จะไม่ขุดและไม่วางของ"
    return "หยุดแล้ว"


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
        timeout = 660 if name == "collect_wood" else 90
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

    def __init__(self, plugin, provider, log=lambda *_: None, on_home=lambda _: None):
        self.plugin, self.provider, self.log = plugin, provider, log
        self.on_home = on_home
        self.latest = 0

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
        try:
            await self.plugin.call("stop")
        except PluginError as error:
            return await self.say(f"สั่งหยุดไม่สำเร็จ ({error})")
        await self.say("หยุดแล้ว")

    async def heard(self, text: str, stopped: bool, source: str = "owner"):
        self.latest += 1
        mine = self.latest
        self.log(source, text)
        if stopped:
            return await self.say("หยุดแล้ว")
        try:
            order = await translate(self.provider, text)
        except Exception as error:  # A model that is down must not take the session with it
            self.log("model failed", type(error).__name__)
            return await self.say("ตอนนี้โมเดลตอบไม่ได้ ลองคำสั่งสั้น ๆ เช่น ตามมา หรือ หยุด")
        if mine != self.latest:
            return  # Something newer was said while the model was thinking
        if order is None:
            return await self.say(
                "ยังทำเรื่องนี้ไม่ได้ สั่งได้: ตามมา มาหา เก็บไม้ ทำ(ของ) เช่น ทำดาบเหล็ก ตรงนี้บ้าน หยุด สถานะ"
            )
        name, arguments = order
        self.log("command", f"{name} {arguments}")
        if name in ("collect_wood", "goal"):
            # It takes a while: without an answer the order gets repeated, which starts it over
            if name == "goal":
                await self.say(f"จะทำ{thai(arguments['item'])}ให้")
            else:
                await self.say(f"กำลังไปเก็บไม้ {arguments['count']} ท่อน")
            if mine != self.latest:
                return
        try:
            data = await self.plugin.call(name, **arguments)
        except PluginError as error:
            return await self.say(ERRORS.get(str(error), f"ทำไม่สำเร็จ ({error})"))
        self.log("result", json.dumps(data, ensure_ascii=False))
        if name == "set_home":
            self.on_home(data["home"])
        if reply := describe(name, data):
            await self.say(reply)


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

    try:
        await plugin.start()
        await plugin.call("join", port=port, owner=owner, **({"home": home} if home else {}))
        log("joined", f"127.0.0.1:{port}")
        session = Session(plugin, provider, log, keep)
        while True:
            name, params = await plugin.events.get()
            if name == "bot_end":
                log("ended", params.get("reason", ""))
                return
            if name == "progress":
                start(session.progress(params))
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
