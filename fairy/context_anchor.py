"""Pure Qt-free context-retention helpers for Fairy AI.

Helps both small local models (2B-4B) and larger models stay grounded in conversation context:
1. `compact_local_turn`: preserves concise summaries of local tool turns (screen ask, tasks, home IoT)
   instead of dropping them from history.
2. `rolling_anchor`: when long chats exceed the history budget, builds a short summary of dropped
   earlier turns so the model never forgets the original goal.
3. `followup_anchor`: when the user sends a short deictic/elliptical follow-up ('อันนั้น', 'ทำต่อ',
   'fix it', 'that one'), pins the immediate prior topic right next to the question.
4. `history_budget`: tunes history char budget for small local models so context does not overflow
   typical 4K-8K local windows.
"""

from __future__ import annotations

import re

from .core import HISTORY_CHARS, Message

SMALL_MODEL_RE = re.compile(
    r"(?:^|[-_:/\s.])(?:[0-4](?:\.\d+)?b|tiny|mini|nano|micro|small)(?:$|[-_:/\s.])",
    re.I,
)

DEICTIC_RE = re.compile(
    r"(?:อันนั้น|อันนี้|อันเดิม|อันเก่า|ตรงนั้น|ตรงนี้|เรื่องนั้น|เรื่องนี้|แบบนั้น|แบบนี้|แบบเดิม|"
    r"เมื่อกี้|ตะกี้|ก่อนหน้านี้|ทำต่อ|ต่อเลย|ต่อจาก|เล่าต่อ|อธิบายเพิ่ม|ขยายความ|แก้ตรงนี้|แก้ให้หน่อย|"
    r"แล้วอีกอัน|แล้วมัน|มันคือ|หมายถึงอะไร|"
    r"\b(?:that one|this one|the same|previous one|above|go on|continue|keep going|"
    r"fix it|fix that|explain that|explain it|do that|do it|what about it|elaborate)\b)",
    re.I,
)

LOCAL_SUMMARY_MAX = 260


def history_budget(model_name: str, local: bool) -> int:
    """Return an appropriate history character budget for the active model."""
    if not local:
        return HISTORY_CHARS
    if SMALL_MODEL_RE.search(model_name or ""):
        return 6_500
    return 10_000


def compact_local_turn(role: str, content: str, kind: str = "") -> str:
    """Compress a local tool turn (screen ask, tasks, smart home) into a brief context-safe line."""
    clean = " ".join((content or "").split())
    if not clean:
        return ""
    if role == "user":
        return clean[:LOCAL_SUMMARY_MAX]
    clipped = clean[:LOCAL_SUMMARY_MAX] + ("…" if len(clean) > LOCAL_SUMMARY_MAX else "")
    tag = f"[{kind}] " if kind else ""
    return f"{tag}{clipped}"


def rolling_anchor(all_turns: list[Message], kept_turns: list[Message], max_chars: int = 420) -> str:
    """Build a concise rolling summary when earlier turns were trimmed from the active window."""
    if not all_turns:
        return ""
    # `kept_turns` includes the trailing current user prompt at index -1; compare against history portion.
    kept_history = kept_turns[:-1] if kept_turns else []
    dropped_count = len(all_turns) - len(kept_history)
    if dropped_count <= 0:
        return ""
    dropped = all_turns[:dropped_count]
    user_lines = [" ".join(m.content.split()) for m in dropped if m.role == "user" and m.content.strip()]
    if not user_lines:
        return ""

    picked: list[str] = []
    # Always pin the opening topic/goal, plus up to 2 most recent dropped user turns.
    first = user_lines[0][:110] + ("…" if len(user_lines[0]) > 110 else "")
    picked.append(first)
    for line in user_lines[-2:]:
        short = line[:110] + ("…" if len(line) > 110 else "")
        if short not in picked:
            picked.append(short)

    body = " | ".join(picked)
    if len(body) > max_chars:
        body = body[: max_chars - 1].rstrip() + "…"
    return (
        "Earlier in this conversation (trimmed to save context — keep these topics in mind): "
        f"{body}"
    )


def needs_followup_anchor(prompt: str) -> bool:
    """True when the prompt is a short follow-up that relies on the previous turn's context."""
    clean = " ".join((prompt or "").split())
    if not clean or len(clean) > 95:
        return False
    return bool(DEICTIC_RE.search(clean))


def followup_anchor(prompt: str, kept_turns: list[Message]) -> str:
    """Return a compact model-only context pin for short deictic follow-ups ('อันนั้น', 'ทำต่อ', 'fix it')."""
    if not needs_followup_anchor(prompt):
        return ""
    # Exclude the trailing current user prompt itself
    prior = kept_turns[:-1] if kept_turns else []
    if not prior:
        return ""
    last_user = next((" ".join(m.content.split()) for m in reversed(prior) if m.role == "user" and m.content.strip()), "")
    last_assistant = next(
        (" ".join(m.content.split()) for m in reversed(prior) if m.role == "assistant" and m.content.strip()),
        "",
    )
    if not last_user and not last_assistant:
        return ""
    parts = []
    if last_user:
        parts.append(f"Previous user turn: {last_user[:140]}")
    if last_assistant:
        parts.append(f"Previous reply excerpt: {last_assistant[:180]}")
    return "\n\n[Context for this short follow-up — " + " | ".join(parts) + "]"
