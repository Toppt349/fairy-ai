"""A guess at a mistyped "open …" or "close …" command, to be asked back and never done unasked.

Only a short message whose start is one slip from the verb and whose rest is one slip from the name of
an installed app or a known website counts, and only when a single reading is the closest.
"""

import re
from dataclasses import dataclass

from .apps import ALIASES, key, resolve
from .desktop_control import POLITE, WEBSITES
from .desktop_control import command as desktop_command
from .tolerant import skeleton, within_one

MAX_TYPED = 40
VERBS = ("เปิด", "ปิด")
SURE = {"launch", "website", "agent", "switch"}
KIND = re.compile(r"^(?:โปรแกรม|แอปพลิเคชัน|แอป|แอพ)\s*")


@dataclass(frozen=True)
class Guess:
    heard: str  # What was typed, taught after a yes; "" when Fairy is offering on her own
    phrase: str
    ask: str = ""  # The question, when it is not about a typing slip
    habit: str = ""  # The habit being offered, so a no is counted

    @property
    def question(self) -> str:
        return self.ask or f"หมายถึง “{self.phrase}” ใช่ไหมคะ"


def distance(seen: str, wanted: str) -> int | None:
    """0 for the same word without its marks, 1 for one slip, None for anything further."""
    seen, wanted = skeleton(seen), skeleton(wanted)
    if seen == wanted:
        return 0
    return 1 if len(wanted) >= 2 and within_one(seen, wanted) else None


def names(apps):
    """(spoken or written name, what it stands for) for websites and installed apps."""
    for spoken, (site, _) in WEBSITES.items():
        yield spoken, site
    for app in apps:
        yield key(app.name), app.name
    for spoken, wanted in ALIASES.items():
        if app := resolve(wanted, apps)[0]:
            yield key(spoken), app.name


def read(text: str, apps) -> Guess | None:
    text = text.strip()
    if not 3 <= len(text) <= MAX_TYPED or "\n" in text:
        return None
    plan = desktop_command(text)
    if plan is not None and plan.action != "maybe":
        return None  # Understood as it is
    known = list(names(apps))
    found = {}
    for verb in VERBS:
        for length in range(1, len(verb) + 3):
            slip = distance(text[:length], verb)
            if slip is None:
                continue
            rest = key(KIND.sub("", POLITE.sub("", text[length:].strip()).strip()))
            if not rest:
                continue
            for spoken, target in known:
                miss = distance(rest, spoken)
                # A slip in a name of one or two letters could be anything.
                if miss is None or miss and len(skeleton(spoken)) < 3:
                    continue
                phrase = f"{verb} {target}"
                found[phrase] = min(slip + miss, found.get(phrase, 9))
    if not found:
        return None
    best = min(found.values())
    closest = [phrase for phrase, score in found.items() if score == best]
    if len(closest) != 1:
        return None
    meant = desktop_command(closest[0])
    return Guess(text, closest[0]) if meant is not None and meant.action in SURE else None
