"""Screen steps worth repeating: what is safe to keep, how a saved routine is read back, the chat commands.

Only steps that name what they touch are kept (an app, a button by its name, a shortcut, typed text). A step that
points at an element number or a screen position would hit the wrong thing on another day, so such a routine is
not saved at all. A replay never claims the goal was reached: it reports how many steps ran.
"""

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
    elif kind in {"open_app", "switch"} and step.get("name"):
        kept = {"do": kind, "name": str(step["name"])}
    elif kind == "key" and step.get("keys"):
        kept = {"do": "key", "keys": str(step["keys"])}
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
        return "กด " + " ▸ ".join(step["names"])
    if kind == "type":
        return "พิมพ์ “" + step["text"][:40] + "”"
    if kind == "key":
        return "กดปุ่ม " + step["keys"]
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
