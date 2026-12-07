"""“เปิดเพลง …” / “play the song …”: find the first YouTube video for a name and open it, which starts playing.

No screen control and no API key. The name is sent to YouTube, as typing it into its search box would.
"""

import json
import re
from urllib import error, parse, request

SEARCH = "https://www.youtube.com/results?search_query="
WATCH = "https://www.youtube.com/watch?v="
VIDEO = re.compile(
    r'"videoRenderer":\{"videoId":"([\w-]{11})"'
    r'(?:.{0,3000}?"title":\{"runs":\[\{"text":("(?:[^"\x5c]|\x5c.)*"))?',  # \x5c is a backslash
    re.S,
)

THAI = re.compile(
    r"^(?:กด\s*)?(?:(?:เปิด\s*)?(?:ยูทูบ|ยูทูป|youtube)\s*(?:แล้ว\s*)?)?(?:เปิด|เล่น|ฟัง)\s*"
    r"(?:เพลง|คลิป|วิดีโอ|วีดีโอ|เอ็มวี|mv)\s*(?:ชื่อ(?:ว่า)?\s*)?(?P<name>.+)$",
    re.I,
)
ENGLISH = re.compile(
    r"^(?:play|open|put on)\s+(?:me\s+)?(?:the\s+|a\s+)?(?:song|video|clip|music video|mv)\s+(?:called\s+|named\s+)?(?P<name>.+)$",
    re.I,
)
ON_YOUTUBE = re.compile(r"\s*(?:(?:ใน|บน|จาก)\s*(?:ยูทูบ|ยูทูป|youtube)|\s+(?:on|from)\s+youtube)$", re.I)
# Words that point at what is already playing, or at another player: not a name to search for
NOT_A_NAME = re.compile(r"^(?:ต่อ|ต่อไป|ถัดไป|ก่อนหน้า|เดิม|นี้|นั้น|นี่|this|that|next|previous)(?:$|\s)|spotify|สปอติฟาย", re.I)


def wanted(text: str) -> str:
    """The song or clip asked for, or "" when this is not such a request."""
    match = THAI.match(text) or ENGLISH.match(text)
    if not match:
        return ""
    name = ON_YOUTUBE.sub("", match["name"].strip()).strip(" \"'“”")
    if not name or len(name) > 200 or NOT_A_NAME.search(name) or re.match(r"^(?:ใน|บน)", name):
        return ""
    return name


def first_video(page: str):
    """(video id, title) of the first result on a YouTube search page, or None."""
    match = VIDEO.search(page)
    if not match:
        return None
    try:
        title = json.loads(match[2]) if match[2] else ""
    except ValueError:
        title = ""
    return match[1], title


def find(name: str):
    """(address to open, title or "") — the video itself, or the search page when none can be read."""
    search = SEARCH + parse.quote_plus(name)
    try:
        asked = request.Request(search, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "th,en"})
        with request.urlopen(asked, timeout=8) as page:
            found = first_video(page.read(3_000_000).decode("utf-8", "replace"))
    except (error.URLError, OSError):
        found = None
    return (WATCH + found[0], found[1]) if found else (search, "")
