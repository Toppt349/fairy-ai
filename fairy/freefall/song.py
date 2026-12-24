"""“เปิด Spotify แล้วเล่นเพลง …”: Spotify's own search, then the play button that names the song. No model."""

import asyncio
import os
import re
import time
from urllib.parse import quote

from ..agent import screen_state
from ..desktop_control import MORE_STEPS, snapshot_text
from ..desktop_errors import DesktopError
from ..play_media import NOT_A_NAME

APP = r"(?:spotify|สปอ(?:ต)?ติฟาย)"
WANTED = (
    re.compile(r"(?:ค้นหา|search(?:\s+for)?)\s*(?:เพลง|(?:the\s+)?song\b)?\s*(?P<name>.+?)\s*(?:แล้ว(?:ก็)?|and|then)\s*(?:กด)?\s*(?:เล่น|play)(?:เพลง)?$", re.I),
    re.compile(r"(?:เล่น|เปิด|ฟัง)\s*เพลง\s*(?:ชื่อ(?:ว่า)?\s*)?(?P<name>.+)$", re.I),
    re.compile(r"\bplay\s+(?:the\s+)?song\s+(?P<name>.+)$", re.I),
)
ENDING = re.compile(rf"\s*(?:(?:ใน|บน|จาก|\bin|\bon)\s*{APP}|ให้(?:หน่อย|ที)|หน่อย|ที|ด้วย|นะ|ครับ|ค่ะ|คะ|please)$", re.I)
OWN = re.compile(r"ถูกใจ|โปรด|liked|favou?rite|เพลย์ลิส|playlist|อะไรก็ได้", re.I)  # A list of the user's, not a title
BUTTON = re.compile(r"^(?:play|เล่น)\s+(.+)$", re.I)
PAUSE = re.compile(r"^(?:pause|หยุด(?:ชั่วคราว)?)\s+(.+)$", re.I)


def wanted(goal):
    """The song to look for in Spotify, or ""."""
    if not re.search(APP, goal, re.I):
        return ""
    text = goal.strip()
    while (short := ENDING.sub("", text)) != text:
        text = short
    match = next((m for p in WANTED if (m := p.search(text))), None)
    name = match["name"].strip(" \"'“”") if match else ""
    if not name or len(name) > 200 or NOT_A_NAME.search(name) or OWN.search(name) or MORE_STEPS.search(name):
        return ""
    return name


def pick(elements, name, pattern=BUTTON):
    """(element, title) of Spotify's top result if it is that title, else the first result with it, else the first with all its words."""
    for link in elements:  # The top result is a link with the title and, in the same row, a button without it
        if link.role == "hyperlink" and link.name.casefold().startswith(name.casefold()):
            for e in elements:
                if e.role == "button" and e.x > link.x and abs(e.y - link.y) < 25 and pattern.match(e.name + " x") and " " not in e.name:
                    return e, link.name
    words = name.casefold().split()
    found = [(e, m[1]) for e in elements if e.role == "button" and (m := pattern.match(e.name))]
    exact = [f for f in found if f[1].casefold() == name.casefold()]
    return next(iter(exact or [f for f in found if all(w in f[1].casefold() for w in words)]), None)


def same(track, title):
    a, b = track.title.casefold(), title.casefold()
    return track.playing and bool(a) and (a.startswith(b) or b.startswith(a))


async def play(agent, session, name, read_track):
    """Search, press, and confirm. None: no such button came up. read_track: what plays now, or None."""

    async def seen():
        return screen_state(snapshot_text(await session.call("Snapshot", use_ui_tree=True)), name)[2]

    agent.notify("desktop_acting")
    session.check()
    os.startfile("spotify:search:" + quote(name))
    deadline = time.monotonic() + 15  # Just started, Spotify needs several seconds
    while True:
        await asyncio.sleep(0.4)
        elements = await seen()
        if hit := pick(elements, name):
            break
        if playing := pick(elements, name, PAUSE):
            return "spotify_play_result", playing[1]  # It plays already
        if time.monotonic() > deadline:
            return None
    button, title = hit
    await session.call("Click", loc=[button.x, button.y])
    agent.notify("desktop_verifying")
    for _ in range(12):
        await asyncio.sleep(0.4)
        track = await read_track()
        if track and same(track, title):
            return "spotify_play_result", track.title
        if pick(await seen(), title, PAUSE):
            return "spotify_play_result", title
    raise DesktopError("desktop_unverified")