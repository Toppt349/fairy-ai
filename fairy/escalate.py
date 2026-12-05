"""When a small local model's reply looks weak, offer (never force) one click to try a stronger cloud model.

Switching to a cloud model sends the conversation to a third party, so this only suggests: the existing consent
dialog still decides, and the weak reply stays in the chat.
"""

import re

REFUSED = re.compile(
    r"^\W*(?:ขอโทษ|ขออภัย|ไม่สามารถ|ทำไม่ได้|sorry|i(?:'m| am) sorry|i can(?:'|no)t|i cannot|i am unable|i'm unable)",
    re.I,
)
UNSURE = re.compile(
    r"ไม่แน่ใจ|ไม่ทราบ|ไม่รู้|ไม่มีข้อมูล|i(?:'m| am) not sure|i don't know|i do not know", re.I
)
SHORT = 300  # A long answer that says "not sure" somewhere is still an answer
TIMEOUT_SECONDS = 100
CUT_OFF = {"length", "truncated", "incomplete"}


def weak(reply: str, status: str, seconds: float, tokens_out: int, local: bool) -> str | None:
    """Why the reply looks weak ("empty", "refused", "timeout", "unsure", "too_long_for_local"), or None."""
    text = (reply or "").strip()
    if status == "timeout" or seconds >= TIMEOUT_SECONDS:
        return "timeout"
    if status in CUT_OFF and local:
        return "too_long_for_local"
    if status not in {"complete", "", None}:
        return (
            None  # Stopped by the user or failed some other way: nothing to improve by asking again
        )
    if len(text) < 2:
        return "empty"
    if len(text) < SHORT and REFUSED.match(text):
        return "refused"
    if len(text) < SHORT and UNSURE.search(text):
        return "unsure"
    return None


def target(profiles, current, has_key):
    """The first cloud profile other than the current one that already has a stored key, or None.

    `profiles` are Profile objects, `has_key(profile) -> bool` says whether a credential is stored for it.
    """
    for profile in profiles:
        if profile.local or (profile.provider, profile.endpoint) == (
            current.provider,
            current.endpoint,
        ):
            continue
        if profile.model and has_key(profile):
            return profile
    return None
