"""Screen steps worth repeating: what is safe to keep, how a saved routine is read back, the chat commands.

Only steps that name what they touch are kept (an app, a button by its name, a shortcut, typed text). A step that
points at an element number or a screen position would hit the wrong thing on another day, so such a routine is
not saved at all. A replay never claims the goal was reached: it reports how many steps ran.
"""

import difflib
import json
import re
from dataclasses import dataclass

FAILED = ("Failed", "Skipped", "Rejected", "No ", "Cannot", "Unknown", "Error")
SAVE_CMD = re.compile(
    r"^\s*(?:บันทึกขั้นตอน(?:เป็น|ชื่อ)?|save (?:the )?(?:steps|routine) as)\s+(.+?)\s*$", re.I
)
RUN_CMD = re.compile(r"^\s*(?:ทำขั้นตอน|run routine)\s+(.+?)\s*$", re.I)
LIST_CMD = re.compile(r"^\s*(?:ดูขั้นตอนที่บันทึก|list routines)\s*$", re.I)
DELETE_CMD = re.compile(r"^\s*(?:ลบขั้นตอน|delete routine)\s+(.+?)\s*$", re.I)
NAME = re.compile(r"[\w ก-๙\-]{1,40}")


@dataclass(frozen=True)
class Routine:
    name: str
    goal: str
    steps: list


def keep(step: dict, outcome: str, risky=None) -> dict | None:
    """The step as it can be repeated, or None. `risky(text)` says a text must never be stored (passwords, payments)."""
    if not isinstance(step, dict) or outcome.startswith(FAILED):
        return None
    kind = step.get("do")
    if any(k in step for k in ("id", "x", "y", "cell", "from_cell", "to_cell", "image")):
        return None  # Points at a number or a place, not at a name
    if kind == "click" and isinstance(step.get("names"), list) and step["names"]:
        kept = {"do": "click", "names": [str(n) for n in step["names"]]}
    elif kind == "click" and isinstance(step.get("name"), str) and step["name"].strip():
        kept = {"do": "click", "name": step["name"].strip()}
    elif kind in {"open_app", "switch"} and step.get("name"):
        kept = {"do": kind, "name": str(step["name"])}
    elif kind == "open_url" and isinstance(step.get("url"), str) and step["url"].startswith("https://"):
        kept = {"do": "open_url", "url": step["url"]}
    elif kind == "key" and step.get("keys"):
        kept = {"do": "key", "keys": str(step["keys"])}
    elif kind == "scroll" and step.get("dir") in {"up", "down", "left", "right"}:
        kept = {"do": "scroll", "dir": step["dir"]}
    elif kind == "wait":
        kept = {"do": "wait", "seconds": step.get("seconds", 2)}
    elif kind == "type" and isinstance(step.get("text"), str) and step["text"]:
        kept = {
            "do": "type",
            "text": step["text"],
            **{k: True for k in ("enter", "clear") if step.get(k) is True},
        }
    else:
        return None
    if risky is not None and risky(json.dumps(kept, ensure_ascii=False)):
        return None
    return kept


def from_log(pairs, risky=None) -> list | None:
    """Every executed (step, outcome) pair as repeatable steps, or None if even one cannot be repeated or none ran."""
    kept = [keep(step, outcome, risky) for step, outcome in pairs]
    return kept if kept and all(kept) else None


def describe(step: dict) -> str:
    kind = step["do"]
    if kind == "click":
        if "names" in step:
            return "กด " + " ▸ ".join(step["names"])
        return "กด " + str(step.get("name", ""))
    if kind == "type":
        return "พิมพ์ “" + step["text"][:40] + "”"
    if kind == "key":
        return "กดปุ่ม " + step["keys"]
    if kind == "scroll":
        return "เลื่อนหน้าจอ " + step.get("dir", "down")
    if kind == "open_url":
        return "เปิดเว็บ " + step["url"][:50]
    if kind == "wait":
        return "รอสักครู่"
    return ("เปิด " if kind == "open_app" else "สลับไป ") + step["name"]


def dumps(steps) -> str:
    return json.dumps(steps, ensure_ascii=False)


def loads(text: str) -> list | None:
    """Saved steps read back; anything that no longer passes `keep` makes the whole routine unusable."""
    try:
        steps = json.loads(text)
    except ValueError:
        return None
    if not isinstance(steps, list) or not steps:
        return None
    return steps if all(keep(step, "ok") == step for step in steps) else None


def command(text: str):
    """("save"|"run"|"delete", name) or ("list", "") for the chat commands, else None."""
    for kind, pattern in (("save", SAVE_CMD), ("run", RUN_CMD), ("delete", DELETE_CMD)):
        if match := pattern.match(text or ""):
            name = match[1].strip().strip("\"“”'")
            return (kind, name) if NAME.fullmatch(name) else None
    return ("list", "") if LIST_CMD.match(text or "") else None


_POLITE_TAIL = re.compile(r"(?:\s*(?:หน่อย|ที|ด้วย|นะ|ครับ|ค่ะ|คะ|สิ|please))+[!！.\s]*$", re.I)


def _norm_goal(text: str) -> str:
    clean = " ".join((text or "").strip().lower().split())
    clean = re.sub(r"^(?:ช่วย|ลอง|ขอ)\s*", "", clean)
    return _POLITE_TAIL.sub("", clean).strip()


def match_saved(prompt: str, rows, *, min_ratio: float = 0.86):
    """Return the best matching saved routine tuple `(name, goal, steps)` for `prompt`, or None."""
    needle = _norm_goal(prompt)
    if len(needle) < 3 or not rows:
        return None
    best, best_score = None, 0.0
    for row in rows:
        if not row or len(row) < 3 or not row[2]:
            continue
        name, goal, _steps = row[0], row[1], row[2]
        for candidate in (_norm_goal(str(name)), _norm_goal(str(goal))):
            if not candidate:
                continue
            if candidate == needle:
                return row
            score = difflib.SequenceMatcher(None, needle, candidate).ratio()
            if score >= min_ratio and score > best_score:
                best, best_score = row, score
    return best
