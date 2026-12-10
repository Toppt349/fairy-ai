"""Fairy's diary and stickers, written from what she really did (counted in the activity notes), with no model call.

A finished day's entry is written once and kept; today's is built fresh each time it is opened.
"""

from collections import Counter
from datetime import date, datetime, timedelta

# key: (colour, Thai title, English title, Thai hint, English hint)
STICKERS = {
    "first_chat": ("#3aa0ff", "คุยครั้งแรก", "First chat", "คุยกับ Fairy ให้จบหนึ่งครั้ง", "Finish one chat with Fairy"),
    "chats_25": ("#2fbf8f", "ช่างคุย", "Chatterbox", "คุยครบ 25 ครั้ง", "Chat 25 times"),
    "chats_100": ("#f5b83d", "เพื่อนสนิท", "Close friend", "คุยครบ 100 ครั้ง", "Chat 100 times"),
    "first_search": ("#8e6bff", "นักสืบเว็บ", "Web detective", "ให้ Fairy ค้นเว็บหนึ่งครั้ง", "Let Fairy search the web once"),
    "searches_20": ("#c46bff", "รู้ไปหมด", "Knows it all", "ค้นเว็บครบ 20 ครั้ง", "Search the web 20 times"),
    "first_desktop": ("#ff8a4c", "มือที่สอง", "Helping hand", "ให้ Fairy ช่วยคุมจอหนึ่งงาน", "Let Fairy control the screen once"),
    "song_lover": ("#ff5d8f", "คอเพลง", "Music lover", "ฟังเพลงด้วยกัน 5 เพลง", "Listen to 5 songs together"),
    "night_owl": ("#4c5cff", "นกฮูกกลางคืน", "Night owl", "ใช้ Fairy ระหว่างตี 0 ถึงตี 4", "Use Fairy between midnight and 4 am"),
    "bounce_back": ("#32c5d2", "ล้มแล้วลุก", "Bounce back", "งานพลาดแล้วทำสำเร็จต่อภายใน 5 นาที", "Recover from an error within 5 minutes"),
}

# Which notes make each line of the diary, in order.
LINES = ("chat", "search", "desktop", "music", "error")


def plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def compose(counts: Counter, songs: list[str], language: str) -> str:
    if not counts:
        return (
            "ไม่มีอะไรเกิดขึ้นเลย วันนี้เงียบสงบ"
            if language == "th"
            else "Nothing happened; it was a quiet day."
        )
    songs = list(dict.fromkeys(songs))[:3]
    if language == "th":
        parts = []
        if counts["chat"]:
            parts.append(f"คุยกับมาสเตอร์ {counts['chat']} ครั้ง")
        if counts["search"]:
            parts.append(f"ค้นเว็บ {counts['search']} ครั้ง")
        if counts["desktop"]:
            parts.append(f"ช่วยคุมจอ {counts['desktop']} งาน")
        if songs:
            parts.append("ฟังเพลง " + " / ".join(songs))
        text = "วันนี้" + " ".join(parts) + "." if parts else "วันนี้เปิดเครื่องไว้เฉยๆ."
        if counts["error"]:
            text += f" มีงานพลาด {counts['error']} ครั้ง ไม่เป็นไร พรุ่งนี้ลองใหม่"
        return text
    parts = []
    if counts["chat"]:
        parts.append(plural(counts["chat"], "chat", "chats"))
    if counts["search"]:
        parts.append(plural(counts["search"], "web search", "web searches"))
    if counts["desktop"]:
        parts.append(plural(counts["desktop"], "screen task", "screen tasks"))
    if songs:
        parts.append("songs: " + " / ".join(songs))
    text = "Today: " + ", ".join(parts) + "." if parts else "Today I was just switched on."
    if counts["error"]:
        text += f" {plural(counts['error'], 'error', 'errors')}; I will try again tomorrow."
    return text


def day_span(day: str) -> tuple[int, int]:
    start = datetime.fromisoformat(day)
    return int(start.timestamp()), int((start + timedelta(days=1)).timestamp())


def entry(store, day: str, today: str | None = None, language: str = "th") -> str:
    """The diary page for `day` (YYYY-MM-DD)."""
    today = today or date.today().isoformat()
    saved = store.diary_entry(day)
    if saved is not None:
        return saved
    first, last = day_span(day)
    rows = store.activities(since=first, limit=500)
    rows = [row for row in rows if row[0] < last]
    counts = Counter(kind for _, kind, _ in rows)
    songs = [detail for _, kind, detail in reversed(rows) if kind == "music" and detail]
    text = compose(counts, songs, language)
    if day < today:
        store.save_diary(day, text)
    return text


def earn(store) -> list[str]:
    """Give every sticker whose condition is now true; returns the keys earned just now."""
    counts = store.activity_counts()
    got = []

    def give(key: str, ok: bool) -> None:
        if ok and store.earn_sticker(key):
            got.append(key)

    give("first_chat", counts.get("chat", 0) >= 1)
    give("chats_25", counts.get("chat", 0) >= 25)
    give("chats_100", counts.get("chat", 0) >= 100)
    give("first_search", counts.get("search", 0) >= 1)
    give("searches_20", counts.get("search", 0) >= 20)
    give("first_desktop", counts.get("desktop", 0) >= 1)
    give("song_lover", counts.get("music", 0) >= 5)
    rows = store.activities(since=0, limit=500)
    give("night_owl", any(datetime.fromtimestamp(at).hour < 4 for at, _, _ in rows))
    ordered = sorted(rows)
    give(
        "bounce_back",
        any(
            kind == "error" and any(k == "chat" and 0 < t - at <= 300 for t, k, _ in ordered)
            for at, kind, _ in ordered
        ),
    )
    return got
