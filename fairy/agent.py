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
from .core import FairyError, Message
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
from .vision import cell_box, grid_size, screenshot_jpeg

MAX_STEPS = 14
MAX_ELEMENTS = 50
MODEL_TIMEOUT = 120
TOTAL_TIMEOUT = 420
SETTLE = 0.9
GLIDE = 0.35  # Time the on-screen AI cursor gets to travel before the real click
SUBSTEP = 0.4  # Pause between the steps of one batch
MAX_BATCH = 6
LATER_STEPS = {"type", "key", "scroll", "wait", "open_app", "open_url", "switch"}
POINTING = ("id", "x", "y", "cell", "image", "from", "to", "from_cell", "to_cell")
FAILED = ("Failed", "Give", "No such", "Rejected", "Unknown", "No screenshot", "Only ")

ACTIONS = (
    "open_app open_url switch click type key scroll drag hover look zoom batch wait done stuck"
).split()
TOOL_DESCRIPTION = (
    "Take exactly one step on the Windows PC, or finish with done / stuck. "
    "Use ids from the latest Elements list."
)
ACT_SCHEMA = {
    "type": "object",
    "properties": {
        "do": {"type": "string", "enum": ACTIONS},
        "name": {"type": "string"},
        "url": {"type": "string"},
        "id": {"type": "integer"},
        "x": {"type": "integer"},
        "y": {"type": "integer"},
        "image": {"type": "boolean"},
        "cell": {"type": "string"},
        "from_cell": {"type": "string"},
        "to_cell": {"type": "string"},
        "steps": {"type": "array", "items": {"type": "object"}},
        "from": {"type": "array", "items": {"type": "integer"}},
        "to": {"type": "array", "items": {"type": "integer"}},
        "text": {"type": "string"},
        "enter": {"type": "boolean"},
        "clear": {"type": "boolean"},
        "double": {"type": "boolean"},
        "right": {"type": "boolean"},
        "keys": {"type": "string"},
        "dir": {"type": "string", "enum": ["up", "down", "left", "right"]},
        "seconds": {"type": "number"},
        "say": {"type": "string"},
    },
    "required": ["do"],
}

SYSTEM = """You control a Windows PC for the user. You see the screen as text and reply with ONE JSON object per turn, nothing else.

Actions:
{"do":"open_app","name":"Spotify"}                  open an installed app by name
{"do":"open_url","url":"https://www.youtube.com/"}  open a website (https only)
{"do":"switch","name":"Chrome"}                     bring an open window to the front
{"do":"click","id":3}                               click element 3 (add "double":true or "right":true)
{"do":"type","id":5,"text":"hello","enter":true}    click text box 5, type, optional Enter. "id" is required unless a box is already focused. Add "clear":true to replace old text
{"do":"key","keys":"ctrl+l"}                        press a shortcut: ctrl+l, ctrl+t, enter, tab, esc, alt+left, win ...
{"do":"click","x":960,"y":540}                      click a screen point when no element fits (video, game, canvas)
{"do":"drag","from":[300,400],"to":[700,400]}       drag with the mouse between two screen points
{"do":"hover","id":3}                               move the mouse over element 3 (or give x and y)
{"do":"scroll","dir":"down","id":4}                 scroll up/down/left/right (id optional)
{"do":"look"}                                       attach a screenshot to the next screen (only if you can see images)
{"do":"click","cell":"C4"}                          click the centre of grid cell C4 on the attached screenshot (also hover)
{"do":"zoom","cell":"C4"}                           show cell C4 enlarged on the next screen, then aim again inside it
{"do":"batch","steps":[{"do":"click","id":3},{"do":"type","text":"lofi","enter":true}]}   several certain steps in one reply
{"do":"wait","seconds":2}                           wait for a page or app to load
{"do":"done","say":"short message to the user"}     the goal is reached AND you can see it on screen
{"do":"stuck","say":"why you cannot continue"}      you cannot do it or need the user's help

Rules:
- Use ids from the latest "Elements" list (they change every turn). Use x,y only when nothing in the list fits; they must lie inside the Screen size shown. Each element shows its position as @x,y.
- A screenshot has a grid: columns A, B, C... and rows 1, 2, 3... Prefer a cell ("cell":"C4") to guessing pixels. If the target is small, zoom into its cell first.
- Use batch only when the next steps are certain, for example click a search box, type and press Enter. In a batch only the first step may point at something (id, x/y, cell); later steps can only be type (it types where the last click was), key, scroll, wait, open_app, open_url or switch. At most 6 steps.
- When a screenshot is attached, you may point at what you see with "image":true and x,y in IMAGE pixels, e.g. {"do":"click","image":true,"x":412,"y":230}. Otherwise use ids or screen x,y.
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
    focused: bool = False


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
        elements.append(
            Element(int(x), int(y), role, name[:60] or "(no label)", note, "[focused]" in rest)
        )
        if len(elements) >= MAX_ELEMENTS:
            break
    return front, others, elements


def parse_bounds(snapshot):
    """Screen rectangles (left, top, right, bottom) from the "Visible Displays" line."""
    line = re.search(r"Visible Displays:(.*)", snapshot)
    return [
        tuple(map(int, match.groups()))
        for match in re.finditer(r"\((-?\d+),(-?\d+),(-?\d+),(-?\d+)\)", line[1] if line else "")
    ]


def parse_displays(snapshot):
    """(index, device name, rectangle) for every monitor on the "Visible Displays" line."""
    line = re.search(r"Visible Displays:(.*)", snapshot)
    found = []
    for match in re.finditer(
        r"(\d+):(\S+?) \((-?\d+),(-?\d+),(-?\d+),(-?\d+)\)", line[1] if line else ""
    ):
        index, device, *box = match.groups()
        found.append((int(index), device, tuple(map(int, box))))
    return found


def on_screen(point, bounds):
    if not (
        isinstance(point, (list, tuple))
        and len(point) == 2
        and all(isinstance(v, int) and not isinstance(v, bool) for v in point)
    ):
        return False
    x, y = point
    return any(a <= x < c and b <= y < d for a, b, c, d in bounds)


def describe(front, others, elements, bounds=()):
    lines = []
    if bounds:
        left = min(b[0] for b in bounds)
        top = min(b[1] for b in bounds)
        lines.append(
            f"Screen: x {left} to {max(b[2] for b in bounds) - 1}, y {top} to {max(b[3] for b in bounds) - 1}"
        )
    lines.append(f"Window in front: {front or '(none)'}")
    if others:
        lines.append("Other windows: " + " | ".join(others[:8]))
    lines.append("Elements:")
    for number, item in enumerate(elements, 1):
        note = f' value="{item.note}"' if item.note else ""
        lines.append(f'{number}. {item.role} "{item.name}"{note} @{item.x},{item.y}')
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


def spot(step):
    """Where a pointed step aims, for the log: a grid cell or a point."""
    if step.get("cell"):
        return f"ช่อง {step['cell']}"
    return f"({step.get('x')},{step.get('y')})"


def label(step, elements):
    """A short human description of a step, for the log shown to the user."""
    kind = step["do"]
    item = pick(step, elements)
    name = f"“{item.name}”" if item else ""
    return {
        "open_app": lambda: f"เปิดแอป “{step.get('name', '')}”",
        "open_url": lambda: f"เปิดเว็บ {step.get('url', '')}",
        "switch": lambda: f"สลับไป “{step.get('name', '')}”",
        "click": lambda: f"คลิก {name or spot(step)}",
        "drag": lambda: f"ลากเมาส์จาก {step.get('from')} ไป {step.get('to')}",
        "hover": lambda: f"วางเมาส์บน {name or spot(step)}",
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
        self,
        goal,
        provider,
        notify,
        *,
        pause=None,
        offline=False,
        connect=None,
        launcher=None,
        displays=None,
        cursor=None,
    ):
        self.goal = goal
        self.provider = provider
        self.notify = notify
        self.pause = pause
        self.offline = offline
        self.connect = connect or shared.connection
        self.launcher = launcher or launch_app
        self.log = []
        self.bounds = []
        self.look = False
        self.shot = None
        self.zoom = None
        self.zoomed = False
        self.last_point = None
        self.failures = 0
        # displays: allowed Windows device names, or None for every screen.
        self.displays = displays
        self.indices = None
        self.allowed = []
        # cursor(kind, x, y): draws Fairy's AI pointer; kinds glide, click, press, release, hide.
        self.cursor = cursor

    async def ask(self, history):
        messages = [Message(role, text, images=tuple(pictures)) for role, text, pictures in history]
        try:
            return await self.request(messages)
        except FairyError:
            if not any(message.images for message in messages):
                raise
            # The model or server rejected the screenshot: remember it and retry as text.
            self.provider.can_see = False
            plain = [Message(m.role, m.content) for m in messages]
            return await self.request(plain)

    async def request(self, messages):
        act = getattr(self.provider, "act", None)
        if act is not None and getattr(self.provider, "tools_ok", None) is not False:
            async with asyncio.timeout(MODEL_TIMEOUT):
                call, text = await act(
                    messages, system=SYSTEM, schema=ACT_SCHEMA, description=TOOL_DESCRIPTION
                )
            if call is not None:
                return json.dumps(call, ensure_ascii=False)
            if parse_action(text) is not None:
                return text
        parts, size = [], 0
        stream = self.provider.stream(messages, system=SYSTEM)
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
        finally:
            self.point("hide", (0, 0))

    def snapshot_arguments(self):
        arguments = {"use_vision": False, "use_ui_tree": True}
        if self.indices:
            arguments["display"] = self.indices
        return arguments

    async def choose_displays(self, mcp):
        """Limit the agent to the allowed monitors: what it sees, and where it may click."""
        probe = snapshot_text(await mcp.call("Snapshot", use_vision=False, use_ui_tree=False))
        listed = parse_displays(probe)
        chosen = [(index, box) for index, device, box in listed if device in self.displays]
        if not chosen:
            raise DesktopError("desktop_agent_no_display")
        self.indices = [index for index, _ in chosen]
        self.allowed = [box for _, box in chosen]

    def point(self, kind, where):
        """Show Fairy's AI pointer at a screen point (no-op without a cursor overlay)."""
        if self.cursor is not None and where is not None:
            self.cursor(kind, int(where[0]), int(where[1]))

    async def glide(self, where):
        if self.cursor is not None:
            self.point("glide", where)
            await asyncio.sleep(GLIDE)

    async def loop(self):
        async with asyncio.timeout(TOTAL_TIMEOUT), self.connect() as mcp:
            self.notify("desktop_connecting")
            await initial_control(mcp, self.notify, wait=True)
            if self.displays:
                await self.choose_displays(mcp)
            history = []
            bad = repeats = 0
            last = None
            for _ in range(MAX_STEPS):
                self.notify("desktop_observing")
                snapshot = snapshot_text(await mcp.call("Snapshot", **self.snapshot_arguments()))
                front, others, elements = screen_state(snapshot)
                self.bounds = self.allowed or parse_bounds(snapshot)
                state = describe(front, others, elements, self.bounds)
                # Only the newest screen is kept in full; older ones would crowd a small model.
                for turn in history:
                    turn[2] = ()
                    if turn[0] == "user" and turn[1].startswith(("Screen:", "Goal:")):
                        head = f"Goal: {self.goal}\n\n" if turn[1].startswith("Goal:") else ""
                        turn[1] = head + "Screen: (earlier, omitted)"
                pictures = await self.look_at_screen(mcp, len(elements))
                if pictures:
                    columns, rows = self.shot[5], self.shot[6]
                    state += (
                        f"\nA screenshot of {'the zoomed area' if self.zoomed else 'the whole screen'} "
                        f"is attached ({self.shot[3]}x{self.shot[4]} px) with a grid: columns "
                        f"A-{chr(64 + columns)}, rows 1-{rows}. Point with a cell, for example "
                        '{"do":"click","cell":"C4"}, or zoom into one with {"do":"zoom","cell":"C4"}.'
                    )
                prompt = (
                    f"Goal: {self.goal}\n\nScreen:\n{state}\n\nReply with one JSON action."
                    if not history
                    else f"Screen:\n{state}\n\nReply with one JSON action."
                )
                history.append(["user", prompt, pictures])
                self.notify("desktop_agent_thinking")
                reply = await self.ask(history)
                step = parse_action(reply)
                if step is None:
                    bad += 1
                    if bad >= 3:
                        raise DesktopError("desktop_agent_bad_reply", self.report())
                    history.append(["assistant", reply[:300], ()])
                    history.append(
                        [
                            "user",
                            'Not valid. Reply with exactly one JSON object like {"do":"click","id":1}.',
                            (),
                        ]
                    )
                    continue
                history.append(["assistant", json.dumps(step, ensure_ascii=False)[:400], ()])
                kind = step["do"]
                say = str(step.get("say") or "").strip()[:600]
                if kind == "done":
                    if not self.log:
                        history.append(
                            ["user", "You have not done anything yet. Take a step first.", ()]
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
                if kind == "look":
                    if getattr(self.provider, "can_see", None) is False:
                        note = "This model cannot see images. Use the Elements list."
                    else:
                        self.look = True
                        note = "A screenshot will be attached to the next screen."
                    history.append(["user", f"Result: {note}", ()])
                    continue
                if kind == "zoom":
                    region = self.zoom_region(step)
                    if region is None:
                        note = "Cannot zoom: take a look first and name a cell on the screenshot."
                    else:
                        self.zoom, self.look = region, True
                        note = "The next screenshot shows that area enlarged, with its own grid."
                    history.append(["user", f"Result: {note}", ()])
                    continue
                outcome = await self.act(mcp, step, elements, front)
                if kind != "batch":
                    self.log.append(label(step, elements))
                history.append(["user", f"Result: {outcome}", ()])
                await asyncio.sleep(SETTLE)
            raise DesktopError("desktop_agent_limit", self.report())

    async def look_at_screen(self, mcp, count):
        """A screenshot when the model asked for one or the screen shows too few controls."""
        wanted = self.look or count < 3
        self.look = False
        self.shot = None
        zoom, self.zoom = self.zoom, None
        if not wanted or getattr(self.provider, "can_see", None) is False or not self.bounds:
            return ()
        try:
            shot = {"use_annotation": False}
            if zoom:
                shot["region"] = list(zoom)
            elif self.indices:
                shot["display"] = self.indices
            found = screenshot_jpeg(
                await mcp.call("Screenshot", **shot), grid=True, min_width=640 if zoom else 0
            )
        except (DesktopError, OSError, ValueError, KeyError, TypeError):
            return ()
        if found is None:
            return ()
        data, width, height = found
        if zoom:
            left, top, span = zoom[0], zoom[1], zoom[2] - zoom[0]
        else:
            left = min(b[0] for b in self.bounds)
            top = min(b[1] for b in self.bounds)
            span = max(b[2] for b in self.bounds) - left
        self.shot = (left, top, span / width, width, height, *grid_size(width, height))
        self.zoomed = bool(zoom)
        return (data,)

    def zoom_region(self, step):
        """The screen rectangle to enlarge for a zoom step, or None. Needs this turn's screenshot."""
        if self.shot is None:
            return None
        left, top, scale, width, height, *_ = self.shot
        box = cell_box(step.get("cell"), width, height)
        if box is None and step.get("image") is True:
            x, y = step.get("x"), step.get("y")
            if all(isinstance(v, int) and not isinstance(v, bool) for v in (x, y)):
                box = (x - width // 10, y - height // 6, x + width // 10, y + height // 6)
        if box is None:
            return None
        grow_x, grow_y = (box[2] - box[0]) * 0.15, (box[3] - box[1]) * 0.15
        region = [
            round(left + (box[0] - grow_x) * scale),
            round(top + (box[1] - grow_y) * scale),
            round(left + (box[2] + grow_x) * scale),
            round(top + (box[3] + grow_y) * scale),
        ]
        edges = (
            min(b[0] for b in self.bounds),
            min(b[1] for b in self.bounds),
            max(b[2] for b in self.bounds),
            max(b[3] for b in self.bounds),
        )
        region = [
            max(edges[0], region[0]),
            max(edges[1], region[1]),
            min(edges[2], region[2]),
            min(edges[3], region[3]),
        ]
        return region if region[2] - region[0] >= 120 and region[3] - region[1] >= 60 else None

    def screen_coords(self, step):
        """The step with image-pixel points converted to screen points, or None."""
        if self.shot is None:
            return None
        left, top, scale, *_ = self.shot

        def point(value):
            ok = isinstance(value, (list, tuple)) and len(value) == 2
            return [round(left + value[0] * scale), round(top + value[1] * scale)] if ok else value

        step = dict(step)
        width, height = self.shot[3], self.shot[4]
        for source, target in (("cell", None), ("from_cell", "from"), ("to_cell", "to")):
            if source not in step:
                continue
            box = cell_box(step[source], width, height)
            if box is None:
                return None
            centre = [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2]
            if target:
                step[target] = centre
            else:
                step["x"], step["y"] = centre
        if "x" in step and "y" in step:
            try:
                step["x"], step["y"] = point([step["x"], step["y"]])
            except TypeError:
                return None
        for name in ("from", "to"):
            if name in step:
                step[name] = point(step[name])
        step["image"] = False
        return step

    def check_target(self, where, elements, item):
        """Stop before a click or drag that lands on a risky or secret control."""
        near = (
            [item]
            if item
            else [e for e in elements if abs(e.x - where[0]) <= 30 and abs(e.y - where[1]) <= 30]
        )
        for element in near:
            if RISKY.search(element.name) or SECRET.search(element.name):
                raise DesktopError(
                    "desktop_agent_risky", self.report(f"ขั้นที่หยุด: คลิก “{element.name}”")
                )

    async def guard(self, mcp):
        if self.pause:
            await self.pause(mcp)
        await mcp.status()

    async def act(self, mcp, step, elements, front):
        """Run one step. A tool error is given back to the model so it can try something else."""
        try:
            return await self.run_step(mcp, step, elements, front)
        except DesktopError as error:
            if error.reason != "desktop_tool_error":
                raise
            self.failures += 1
            if self.failures >= 3:
                raise DesktopError(
                    "desktop_agent_stuck",
                    self.report(f"Windows-MCP รายงานข้อผิดพลาด: {error.value or 'ไม่ทราบสาเหตุ'}"),
                ) from None
            return f"Failed: {error.value or 'the tool reported an error'}. Try a different way."

    async def run_batch(self, mcp, step, elements, front):
        """Several certain steps from one reply, with one look at the screen at the end."""
        steps = step.get("steps")
        if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_BATCH:
            return f"Rejected: a batch needs 1 to {MAX_BATCH} steps"
        done = []
        for index, sub in enumerate(steps):
            kind = sub.get("do") if isinstance(sub, dict) else None
            if not isinstance(kind, str) or kind in {
                "done",
                "stuck",
                "look",
                "zoom",
                "batch",
                "ask",
            }:
                return self.batch_report(done, f"Rejected: step {index + 1} is not a plain action")
            if index and (kind not in LATER_STEPS or any(k in sub for k in POINTING)):
                return self.batch_report(
                    done,
                    f"Rejected: step {index + 1} may not point at something; only the first step may",
                )
            outcome = await self.run_step(mcp, sub, elements, front)
            if outcome.startswith(FAILED):
                return self.batch_report(done, f"Step {index + 1} failed: {outcome}")
            self.log.append(label(sub, elements))
            done.append(outcome)
            if index + 1 < len(steps):
                await asyncio.sleep(SUBSTEP)
        return self.batch_report(done, "")

    @staticmethod
    def batch_report(done, problem):
        text = f"Ran {len(done)} step(s)" + (": " + "; ".join(done) if done else "")
        return f"{text}. {problem}".strip() if problem else text

    async def run_step(self, mcp, step, elements, front):
        kind = step["do"]
        if kind == "batch":
            return await self.run_batch(mcp, step, elements, front)
        item = pick(step, elements)
        aimed = step.get("image") is True or any(
            k in step for k in ("cell", "from_cell", "to_cell")
        )
        if aimed and kind in {"click", "hover", "drag"}:
            step = self.screen_coords(step)
            if step is None:
                return "No screenshot is attached, or that cell does not exist; use an id or screen x,y"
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
        if kind in {"click", "type", "scroll", "hover"} and "id" in step and item is None:
            return "No such id; use an id from the latest Elements list"
        if kind in {"click", "hover"}:
            point = [step.get("x"), step.get("y")]
            if item is None and not on_screen(point, self.bounds):
                return "Give an id from Elements, or x and y inside the Screen size"
            where = [item.x, item.y] if item else point
            self.check_target(where, elements, item)
            await self.glide(where)
            if kind == "hover":
                await mcp.call("Move", loc=where)
                return f"Moved the mouse to {where}"
            args = {"loc": where, "clicks": 2 if step.get("double") is True else 1}
            if step.get("right") is True:
                args["button"] = "right"
            self.point("click", where)
            await mcp.call("Click", **args)
            self.last_point = (int(where[0]), int(where[1]))
            return f"Clicked {item.name if item else where}"
        if kind == "drag":
            start, end = step.get("from"), step.get("to")
            if not (on_screen(start, self.bounds) and on_screen(end, self.bounds)):
                return "Give from and to as [x,y] inside the Screen size"
            self.check_target(start, elements, None)
            await self.glide(start)
            self.point("press", start)
            await mcp.call("Move", from_loc=list(start), loc=list(end), drag=True)
            self.point("glide", end)
            self.point("release", end)
            return f"Dragged from {start} to {end}"
        if kind == "type":
            text = str(step.get("text", ""))
            if not text or len(text) > 1000:
                return "Rejected: text is empty or too long"
            if item and SECRET.search(item.name):
                raise DesktopError(
                    "desktop_agent_risky", self.report(f"ขั้นที่หยุด: พิมพ์ลงช่อง “{item.name}”")
                )
            # Windows-MCP can only type at a place: a clicked box, or the one that has focus.
            target = item or next((e for e in elements if e.focused), None)
            if target is None and self.last_point is not None:
                target = Element(*self.last_point, "text box", "(last click)")
            if target is None:
                return "Give the id of the text box to type into"
            await self.glide([target.x, target.y])
            self.point("click", [target.x, target.y])
            self.last_point = (target.x, target.y)
            args = {"text": text, "loc": [target.x, target.y]}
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
                await self.glide(args["loc"])
            await mcp.call("Scroll", **args)
            return f"Scrolled {direction}"
        return "Unknown action; use one from the list"


async def run_agent(
    goal, provider, notify, *, pause=None, offline=False, displays=None, cursor=None
):
    try:
        return await Agent(
            goal,
            provider,
            notify,
            pause=pause,
            offline=offline,
            displays=displays,
            cursor=cursor,
        ).run()
    except ControlError:
        raise
    except (TimeoutError, OSError, ValueError, KeyError, TypeError):
        raise DesktopError("desktop_missing") from None
