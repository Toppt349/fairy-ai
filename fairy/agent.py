"""Screen-control agent: any chat model drives Windows one checked step at a time.

The model needs no native tool calling. Each turn it gets a short text view of the screen and
replies with one JSON action. Fairy runs the action through Windows-MCP, reads the screen again
and feeds that back. Fairy, not the model, reports what was really done.
"""

import asyncio
import json
import os
import re
from dataclasses import dataclass

from .apps import installed, resolve
from .apps import launch as launch_app
from .core import Message
from .desktop_control import (
    Command,
    ControlError,
    DesktopError,
    focused_window,
    initial_control,
    open_app,
    shared,
    snapshot_text,
)
from .research import public_url

MAX_STEPS = 14
MAX_ELEMENTS = 50
MODEL_TIMEOUT = 120
TOTAL_TIMEOUT = 420
SETTLE = 0.9

SYSTEM = """You control a Windows PC for the user. You see the screen as text and reply with ONE JSON object per turn, nothing else.

Actions:
{"do":"open_app","name":"Spotify"}                  open an installed app by name
{"do":"open_url","url":"https://www.youtube.com/"}  open a website (https only)
{"do":"switch","name":"Chrome"}                     bring an open window to the front
{"do":"click","id":3}                               click element 3 (add "double":true or "right":true)
{"do":"type","id":5,"text":"hello","enter":true}    click element 5, type, optional Enter. Omit "id" to type where the cursor already is. Add "clear":true to replace old text
{"do":"key","keys":"ctrl+l"}                        press a shortcut: ctrl+l, ctrl+t, enter, tab, esc, alt+left, win ...
{"do":"scroll","dir":"down","id":4}                 scroll up/down/left/right (id optional)
{"do":"wait","seconds":2}                           wait for a page or app to load
{"do":"done","say":"short message to the user"}     the goal is reached AND you can see it on screen
{"do":"stuck","say":"why you cannot continue"}      you cannot do it or need the user's help

Rules:
- Use only ids from the latest "Elements" list. Ids change every turn.
- Do one small step, then look at the new screen. Never claim success before you see it.
- Prefer open_app / open_url over clicking around. To search a site, open its search URL, e.g. https://www.youtube.com/results?search_query=mister+beat then click the result.
- Never delete, buy, pay, send messages, change settings or enter passwords. Reply stuck instead.
- Write "say" in the same language as the user's request.

Example
Goal: open Chrome and search for coffee
{"do":"open_url","url":"https://www.google.com/search?q=coffee"}
(screen now shows Google results for coffee)
{"do":"done","say":"Opened Google results for coffee."}"""

RISKY = re.compile(
    r"\b(?:delete|remove|erase|format|uninstall|pay|purchase|buy|checkout|place order|send|"
    r"submit|confirm|sign out|log ?out|empty|reset|transfer|donate)\b|"
    r"ลบ|ถอนการติดตั้ง|ชำระ|จ่าย|ซื้อ|สั่งซื้อ|ยืนยัน|ส่ง|ออกจากระบบ|ล้าง|รีเซ็ต|โอน|บริจาค",
    re.I,
)
SECRET = re.compile(r"password|passcode|pin\b|cvv|card number|รหัสผ่าน|รหัส|บัตร|พาสเวิร์ด", re.I)
BLOCKED_KEYS = {
    "win+r",
    "win+l",
    "ctrl+alt+delete",
    "ctrl+shift+delete",
    "alt+f4",
    "delete",
    "shift+delete",
}
ELEMENT = re.compile(r"^[\s│]*[├└]── \((\d+),(\d+)\) (.+?) \"(.*?)\"(.*)$")
WINDOW = re.compile(r"^[\s│]*[├└]── window \"(.*)\"")
INVISIBLE = re.compile("[​-‏⁠﻿]")
SKIP_ROLES = {"group", "pane", "image", "separator", "scroll bar", "thumb"}


@dataclass
class Element:
    x: int
    y: int
    role: str
    name: str
    note: str = ""


def screen_state(snapshot):
    """The front window, the other windows and numbered elements of the front window."""
    front = focused_window(snapshot)
    others = []
    block = snapshot.partition("Opened Windows:")[2].partition("UI Tree:")[0]
    for line in block.splitlines():
        if match := re.match(r"^\s*(.+?)\s{2,}\d+\s{2,}\S+\s+\d+\s+\d+\s+\d+\s*$", line):
            title = match[1].strip()
            if title and title != "Name" and not set(title) <= {"-"}:
                others.append(title[:60])
    elements, current, seen = [], None, set()
    for line in snapshot.partition("UI Tree:")[2].splitlines():
        if window := WINDOW.match(line):
            current = window[1]
            continue
        if current is None or not (match := ELEMENT.match(line)):
            continue
        if front and not (front.startswith(current[:40]) or current.startswith(front[:40])):
            continue
        x, y, role, name, rest = match.groups()
        name = INVISIBLE.sub("", name).strip()
        role = role.strip()
        if role in SKIP_ROLES or (not name and "edit" not in role and "document" not in role):
            continue
        note = ""
        if value := re.search(r"\[value:\"(.*?)\"\]", rest):
            note = value[1][:40]
        key = (role, name, x, y)
        if key in seen:
            continue
        seen.add(key)
        elements.append(Element(int(x), int(y), role, name[:60] or "(no label)", note))
        if len(elements) >= MAX_ELEMENTS:
            break
    return front, others, elements


def describe(front, others, elements):
    lines = [f"Window in front: {front or '(none)'}"]
    if others:
        lines.append("Other windows: " + " | ".join(others[:8]))
    lines.append("Elements:")
    for number, item in enumerate(elements, 1):
        note = f' value="{item.note}"' if item.note else ""
        lines.append(f'{number}. {item.role} "{item.name}"{note}')
    if not elements:
        lines.append("(none visible: use key, wait, open_app or open_url)")
    return "\n".join(lines)


def parse_action(text):
    """The first JSON object in a model reply, tolerating code fences and extra words."""
    text = re.sub(r"```(?:json)?", "", text)
    start = text.find("{")
    while start != -1:
        depth, quoted, escaped = 0, False, False
        for index in range(start, len(text)):
            char = text[index]
            if quoted:
                escaped = not escaped and char == "\\"
                quoted = quoted and (escaped or char != '"')
                continue
            if char == '"':
                quoted = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    candidate = text[start : index + 1]
                    for attempt in (candidate, re.sub(r",\s*}", "}", candidate)):
                        try:
                            data = json.loads(attempt)
                        except ValueError:
                            continue
                        if isinstance(data, dict) and isinstance(data.get("do"), str):
                            return data
                    break
        start = text.find("{", start + 1)
    return None


def label(step, elements):
    """A short human description of a step, for the log shown to the user."""
    kind = step["do"]
    item = pick(step, elements)
    name = f"“{item.name}”" if item else ""
    return {
        "open_app": lambda: f"เปิดแอป “{step.get('name', '')}”",
        "open_url": lambda: f"เปิดเว็บ {step.get('url', '')}",
        "switch": lambda: f"สลับไป “{step.get('name', '')}”",
        "click": lambda: f"คลิก {name}",
        "type": lambda: f"พิมพ์ “{str(step.get('text', ''))[:40]}”" + (f" ใน {name}" if name else ""),
        "key": lambda: f"กดปุ่ม {step.get('keys', '')}",
        "scroll": lambda: f"เลื่อน{'ลง' if step.get('dir') != 'up' else 'ขึ้น'}",
        "wait": lambda: "รอโหลด",
    }.get(kind, lambda: kind)()


def pick(step, elements):
    number = step.get("id")
    if isinstance(number, bool) or not isinstance(number, int):
        return None
    return elements[number - 1] if 1 <= number <= len(elements) else None


class Agent:
    def __init__(
        self, goal, provider, notify, *, pause=None, offline=False, connect=None, launcher=None
    ):
        self.goal = goal
        self.provider = provider
        self.notify = notify
        self.pause = pause
        self.offline = offline
        self.connect = connect or shared.connection
        self.launcher = launcher or launch_app
        self.log = []

    async def ask(self, messages):
        parts, size = [], 0
        stream = self.provider.stream([Message(*item) for item in messages], system=SYSTEM)
        try:
            async with asyncio.timeout(MODEL_TIMEOUT):
                async for chunk in stream:
                    parts.append(chunk)
                    size += len(chunk)
                    if size > 6000:
                        break
        finally:
            await stream.aclose()
        return "".join(parts)

    def report(self, extra=""):
        done = "\n".join(f"{number}. {text}" for number, text in enumerate(self.log, 1))
        return "\n\n".join(
            part for part in (done and "ขั้นตอนที่ Fairy ทำจริง:\n" + done, extra) if part
        )

    async def run(self):
        try:
            return await self.loop()
        except TimeoutError:
            raise DesktopError("desktop_agent_limit", self.report()) from None

    async def loop(self):
        async with asyncio.timeout(TOTAL_TIMEOUT), self.connect() as mcp:
            self.notify("desktop_connecting")
            await initial_control(mcp, self.notify, wait=True)
            history = []
            bad = repeats = 0
            last = None
            for _ in range(MAX_STEPS):
                self.notify("desktop_observing")
                snapshot = snapshot_text(
                    await mcp.call("Snapshot", use_vision=False, use_ui_tree=True)
                )
                front, others, elements = screen_state(snapshot)
                state = describe(front, others, elements)
                # Only the newest screen is kept in full; older ones would crowd a small model.
                for turn in history:
                    if turn[0] == "user" and turn[1].startswith("Screen:"):
                        turn[1] = "Screen: (earlier, omitted)"
                prompt = (
                    f"Goal: {self.goal}\n\nScreen:\n{state}\n\nReply with one JSON action."
                    if not history
                    else f"Screen:\n{state}\n\nReply with one JSON action."
                )
                history.append(["user", prompt])
                self.notify("desktop_agent_thinking")
                reply = await self.ask(history)
                step = parse_action(reply)
                if step is None:
                    bad += 1
                    if bad >= 3:
                        raise DesktopError("desktop_agent_bad_reply", self.report())
                    history.append(["assistant", reply[:300]])
                    history.append(
                        [
                            "user",
                            'Not valid. Reply with exactly one JSON object like {"do":"click","id":1}.',
                        ]
                    )
                    continue
                history.append(["assistant", json.dumps(step, ensure_ascii=False)[:400]])
                kind = step["do"]
                say = str(step.get("say") or "").strip()[:600]
                if kind == "done":
                    if not self.log:
                        history.append(
                            ["user", "You have not done anything yet. Take a step first."]
                        )
                        continue
                    return "desktop_agent_done", "\n\n".join(
                        part
                        for part in (
                            say,
                            f"หน้าต่างสุดท้ายที่เห็นบนจอ: {front}" if front else "",
                            self.report(),
                        )
                        if part
                    )
                if kind in {"stuck", "ask"}:
                    raise DesktopError(
                        "desktop_agent_stuck", "\n\n".join(p for p in (say, self.report()) if p)
                    )
                signature = json.dumps(step, sort_keys=True)
                repeats = repeats + 1 if signature == last else 0
                last = signature
                if repeats >= 2:
                    raise DesktopError(
                        "desktop_agent_stuck", self.report("Fairy หยุดเพราะโมเดลทำขั้นเดิมซ้ำ ๆ")
                    )
                outcome = await self.act(mcp, step, elements, front)
                self.log.append(label(step, elements))
                history.append(["user", f"Result: {outcome}"])
                await asyncio.sleep(SETTLE)
            raise DesktopError("desktop_agent_limit", self.report())

    async def guard(self, mcp):
        if self.pause:
            await self.pause(mcp)
        await mcp.status()

    async def act(self, mcp, step, elements, front):
        kind = step["do"]
        item = pick(step, elements)
        self.notify("desktop_acting")
        if kind == "open_app":
            apps = await asyncio.to_thread(installed.get, 10.0)
            app, others = resolve(str(step.get("name", "")), apps)
            if app is None:
                return "No such installed app" + (
                    f"; similar: {', '.join(others)}" if others else ""
                )
            await open_app(
                Command("launch", app.name, app_id=app.app_id), self.notify, self.launcher
            )
            return f"Opened {app.name}. If it is not the window in front, use switch."
        if kind == "open_url":
            url = public_url(str(step.get("url", "")))
            if url is None:
                return "Rejected: only public https URLs are allowed"
            if self.offline:
                raise DesktopError("desktop_offline_browser")
            os.startfile(str(url))
            await asyncio.sleep(1.5)
            return f"Opened {url}"
        if kind == "wait":
            seconds = step.get("seconds")
            await asyncio.sleep(
                min(
                    5,
                    max(
                        0.5,
                        float(seconds)
                        if isinstance(seconds, (int, float)) and not isinstance(seconds, bool)
                        else 2,
                    ),
                )
            )
            return "Waited"
        await self.guard(mcp)
        if kind == "switch":
            await mcp.call("App", mode="switch", name=str(step.get("name", ""))[:100])
            return "Switched"
        if kind == "key":
            keys = re.sub(r"\s+", "", str(step.get("keys", ""))).lower()
            if not keys or len(keys) > 40 or keys in BLOCKED_KEYS:
                raise DesktopError("desktop_agent_risky", self.report(f"ปุ่มที่โมเดลต้องการกด: {keys}"))
            await mcp.call("Shortcut", shortcut=keys)
            return f"Pressed {keys}"
        if kind in {"click", "type", "scroll"} and "id" in step and item is None:
            return "No such id; use an id from the latest Elements list"
        if kind == "click":
            if RISKY.search(item.name) or SECRET.search(item.name):
                raise DesktopError("desktop_agent_risky", self.report(f"ขั้นที่หยุด: คลิก “{item.name}”"))
            args = {"loc": [item.x, item.y], "clicks": 2 if step.get("double") is True else 1}
            if step.get("right") is True:
                args["button"] = "right"
            await mcp.call("Click", **args)
            return f"Clicked {item.name}"
        if kind == "type":
            text = str(step.get("text", ""))
            if not text or len(text) > 1000:
                return "Rejected: text is empty or too long"
            if item and SECRET.search(item.name):
                raise DesktopError(
                    "desktop_agent_risky", self.report(f"ขั้นที่หยุด: พิมพ์ลงช่อง “{item.name}”")
                )
            args = {"text": text}
            if item:
                args["loc"] = [item.x, item.y]
            if step.get("clear") is True:
                args["clear"] = True
            if step.get("enter") is True:
                args["press_enter"] = True
            await mcp.call("Type", **args)
            return "Typed"
        if kind == "scroll":
            direction = (
                step.get("dir") if step.get("dir") in {"up", "down", "left", "right"} else "down"
            )
            args = {"direction": direction, "wheel_times": 3}
            if item:
                args["loc"] = [item.x, item.y]
            await mcp.call("Scroll", **args)
            return f"Scrolled {direction}"
        return "Unknown action; use one from the list"


async def run_agent(goal, provider, notify, *, pause=None, offline=False):
    try:
        return await Agent(goal, provider, notify, pause=pause, offline=offline).run()
    except ControlError:
        raise
    except (TimeoutError, OSError, ValueError, KeyError, TypeError):
        raise DesktopError("desktop_missing") from None
