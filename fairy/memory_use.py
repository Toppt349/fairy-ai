"""One short line under a reply naming the memories that shaped it, so the user can see and correct what Fairy used."""

SHOWN = 3
CHARS = 24


def line(rows, language: str = "th", limit: int = SHOWN) -> str:
    """`rows` are (id, text) pairs in the order they were brought forward; "" when there are none."""
    texts = [" ".join(text.split()) for _, text in rows if text and text.strip()]
    if not texts:
        return ""
    names = ", ".join(
        f"“{text[:CHARS]}{'…' if len(text) > CHARS else ''}”" for text in texts[:limit]
    )
    more = f" (+{len(texts) - limit})" if len(texts) > limit else ""
    return ("ใช้ความจำ: " if language.startswith("th") else "Used memories: ") + names + more
