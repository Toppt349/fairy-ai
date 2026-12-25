r"""Self-learning playbooks for screen control: keep what worked, hint it next time, export it for training.

A finished screen task's executed steps become a small *playbook*: only steps that succeeded and name what they
touch (an app, a button by its name, a shortcut, typed text) are kept, with screen positions removed so the hint
still fits tomorrow's layout. A playbook is never built when the goal or any step involves a password, an OTP, an
API key or other secret, or touches a risky target (delete, pay, transfer, send, empty a page). Nor is it built from
a job with a step that has no name, or that got there by a detour (`_wandered`): a job that ended well is no proof of
good steps. Typed text and goals are scrubbed of emails, phone numbers and long card/ID numbers before anything is stored.

Retrieval ranks saved playbooks against a new goal (Thai and English word overlap, app, task family, verified
runs first) and returns nothing for unrelated goals. `export_sft_jsonl` writes verified playbooks as ChatML lines
for supervised fine-tuning. Everything here is plain Python: no Qt, no network.

    .\.venv\Scripts\python.exe -m fairy.desktop_trainer --stats
    .\.venv\Scripts\python.exe -m fairy.desktop_trainer --export playbooks.jsonl [--include-live]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import tempfile
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote_plus, urlsplit

from .desktop_learning import APPS, WEB_APPS, task_family

MAX_GOAL = 300
MAX_TEXT = 200
MAX_STEPS = 24
MAX_HINT_STEPS = 8
MAX_NAME = 40  # A longer name is not a button's: it is the title of a clip or a song, another one tomorrow
MIN_SIMILARITY = 0.25  # Below this much shared wording a saved playbook is about something else
MIN_SCORE = 0.30

# -- secrets and personal data ---------------------------------------------------------------------------------

KEY_PATTERNS = (
    re.compile(r"\b(?:sk|pk|rk)-(?:proj-|ant-)?[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"\bnvapi-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{16,}"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}"),
    re.compile(r"\bhf_[A-Za-z0-9]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{12,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"),  # JWT
    re.compile(r"(?i)\b(?:bearer|basic)\s+[A-Za-z0-9._~+/=\-]{12,}"),
    re.compile(r"\b[A-Fa-f0-9]{32,}\b"),
    # Long random-looking runs that mix letters and digits (base64 / url-safe tokens)
    re.compile(r"(?<![A-Za-z0-9+/_\-])(?=[A-Za-z0-9+/_\-]*\d)(?=[A-Za-z0-9+/_\-]*[A-Za-z])[A-Za-z0-9+/_\-]{32,}={0,2}"),
)
SECRET_WORDS = re.compile(
    r"pass\s?words?|passcodes?|passwd|\bpwd\b|\bpins?\b|\botp\b|one[- ]time code|\bcvv\b|\bcvc\b|"
    r"security code|verification code|\bsecrets?\b|api[ _\-]?keys?|access[ _\-]?keys?|\btokens?\b|"
    r"private key|card number|credit card|debit card|"
    r"รหัสผ่าน|รหัส\s*(?:otp|pin|ลับ|ยืนยัน|บัตร|atm|cvv)|พาสเวิร์ด|พาสเวิด|โอทีพี|เลขบัตร|บัตรเครดิต|บัตรเดบิต|"
    r"ซีวีวี|คีย์\s*api|โทเค็น",
    re.I,
)
ASSIGNED_SECRET = re.compile(
    r"(?i)\b(api[_\-]?key|token|secret|password|passwd|pwd|passcode|pin|otp)(\s*[:=]\s*)(['\"]?)[^\s'\",;]{3,}"
)
EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
CARD = re.compile(r"(?<![\d\-])(?:\d[ \-]?){12,18}\d(?![\d\-])")
PHONE = re.compile(
    r"(?<![\w+])(?:\+\d{1,3}[\s\-]?(?:\(?\d{1,4}\)?[\s\-]?){1,3}\d{3,4}|0\d{1,2}[\s\-]?\d{3}[\s\-]?\d{3,4})(?!\d)"
)

RISKY = re.compile(
    r"\b(?:delete|remove|erase|format|uninstall|pay|payment|purchase|buy|checkout|place order|send|"
    r"submit|sign out|log ?out|empty|reset|transfer|donate|wipe|discard|don.?t save)\b|ไม่บันทึก|"
    r"ลบ|ถอนการติดตั้ง|ชำระ|จ่าย|ซื้อ|สั่งซื้อ|ส่ง|ออกจากระบบ|ล้างข้อมูล|รีเซ็ต|โอน|บริจาค|ฟอร์แมต",
    re.I,
)
BLOCKED_KEYS = {
    "win+r",
    "win+l",
    "ctrl+alt+delete",
    "ctrl+alt+del",
    "ctrl+shift+delete",
    "alt+f4",
    "delete",
    "del",
    "shift+delete",
    "shift+del",
    "forwarddelete",
    "backspace",
    "ctrl+a",  # What comes next takes the place of the whole page
    "ctrl+w",
    "win",  # Opens the Start menu, and what is typed next lands there
}
KEY_NAMES = {"option": "alt", "cmd": "win"}  # As control mode writes them


def contains_secret(text: str) -> bool:
    """True when the text names or carries a password, OTP, PIN, card code, API key or token."""
    text = str(text or "")
    if not text:
        return False
    return bool(SECRET_WORDS.search(text)) or any(p.search(text) for p in KEY_PATTERNS)


def sanitize_text(text: str) -> str:
    """The text with keys/tokens, assigned secrets, emails, card/ID numbers and phone numbers replaced."""
    text = str(text or "")
    for pattern in KEY_PATTERNS:
        text = pattern.sub("<SECRET>", text)
    text = ASSIGNED_SECRET.sub(r"\1\2\3<SECRET>", text)
    text = EMAIL.sub("<EMAIL>", text)
    text = CARD.sub(lambda m: "<NUMBER>" if 13 <= len(re.sub(r"\D", "", m[0])) <= 19 else m[0], text)
    text = PHONE.sub(lambda m: "<PHONE>" if 9 <= len(re.sub(r"\D", "", m[0])) <= 15 else m[0], text)
    return text


def _clean_line(text: str, limit: int) -> str:
    return " ".join(sanitize_text(text).split())[:limit]


# -- apps ------------------------------------------------------------------------------------------------------

APP_HINTS = {**WEB_APPS, **APPS}


def infer_app_hint(goal: str, steps: Sequence[dict] = ()) -> str:
    """The main app a goal is about ("notepad", "chrome", "youtube", ...), from the goal first, then the steps."""
    found = []
    for name, patt in APP_HINTS.items():
        if match := patt.search(goal or ""):
            found.append((match.start(), name))
    if found:
        return min(found)[1]
    for step in steps or ():
        if not isinstance(step, dict):
            continue
        where = " ".join(str(step.get(k, "")) for k in ("name", "url") if step.get(k))
        for name, patt in APP_HINTS.items():
            if where and patt.search(where):
                return name
        if step.get("url"):
            host = urlsplit(str(step["url"])).hostname or ""
            if "youtube" in host:
                return "youtube"
    return ""


# -- building a playbook ---------------------------------------------------------------------------------------

FAILED = (
    "skipped:",
    "rejected:",
    "give the id",
    "no action",
    "failed",
    "cannot",
    "no such",
    "no control",
    "several control",
    "error",
    "unknown",
)
NON_ACTIONS = {"look", "zoom", "ask", "stuck", "done"}
COORDINATE = re.compile(r"^[(\[]?\s*-?\d+\s*,\s*-?\d+\s*[)\]]?$|^(?:point|cell)\b|^\d+ of \d+", re.I)
DIRECTIONS = {"up", "down", "left", "right"}
PRESSED = re.compile(r"^คลิก .*?“(.+)”$")  # What control mode writes down: the place, then the button's name
DETOUR = re.compile(r"^(?:undo|cancel|clear|clear entry|close .+|ยกเลิก|เลิกทำ|ล้าง)$|\d+ running windows?$", re.I)
QUOTED = re.compile(r"[“\"]([^“”\"]+)[”\"]")
DIGITS = re.compile(r"\d+")


def _failed(outcome: str) -> bool:
    low = str(outcome or "").strip().lower()
    return low.startswith(FAILED) or "stopped at id " in low


def _clicked_name(outcome: str) -> str:
    """The control name in a receipt like 'Clicked Save (without the mouse: ...)' or 'คลิก (80,300) “Save”'."""
    outcome = str(outcome or "")
    if match := PRESSED.match(outcome):
        name = match[1].strip()
    elif outcome.startswith("Clicked "):
        name = outcome[len("Clicked ") :].split(" (without the mouse", 1)[0].strip().rstrip(".")
    else:
        return ""
    if not name or COORDINATE.search(name) or len(name) > 80:
        return ""
    return name


def _touches_risk(step: dict, outcome: str = "") -> bool:
    """A step that clicks a risky/secret target, presses a dangerous key, empties a text, or types a secret."""
    clicked = _clicked_name(outcome)
    targets = [step.get("name"), step.get("url"), *(step.get("names") or []), clicked]
    targets = [str(t) for t in targets if isinstance(t, (str, int, float)) and str(t).strip()]
    for target in targets:
        if RISKY.search(target) or contains_secret(target):
            return True
    low_outcome = str(outcome or "").lower()
    if low_outcome.startswith("rejected:") and (
        "will not click" in low_outcome or "never enters" in low_outcome or contains_secret(outcome)
    ):
        return True
    keys = str(step.get("keys") or "").strip().lower().replace(" ", "")
    if "+".join(KEY_NAMES.get(key, key) for key in keys.split("+")) in BLOCKED_KEYS:
        return True
    if step.get("clear") is True:
        return True
    if contains_secret(str(step.get("text") or "")):
        return True
    return False


def _normalize(step: dict, outcome: str = "") -> dict | None:
    """One executed step as portable keys, or None when it is not a repeatable action."""
    kind = str(step.get("do") or step.get("action") or "").strip().lower()
    if not kind or kind in NON_ACTIONS:
        return None
    name = step.get("name")
    name = _clean_line(name, 80) if isinstance(name, str) and not COORDINATE.search(name.strip()) else ""
    if kind in {"click", "hover"}:
        names = step.get("names")
        if kind == "click" and isinstance(names, list) and names:
            cleaned = [_clean_line(str(n), 60) for n in names if str(n).strip()]
            if cleaned:
                return {"do": "click", "names": cleaned[:12]}
        if (
            kind == "click"
            and isinstance(step.get("ids"), list)
            and "(without the mouse: batch of " in str(outcome or "")
        ):
            batch_names = [_clean_line(part, 60) for part in _clicked_name(outcome).split(", ") if part.strip()]
            if batch_names:
                return {"do": "click", "names": batch_names[:12]}
        name = name or _clean_line(_clicked_name(outcome), 80)
        if not name:
            return None  # Only a number, a screen point or a grid cell: wrong on another day
        kept = {"do": kind, "name": name}
        if kind == "click":
            kept.update({k: True for k in ("double", "right") if step.get(k) is True})
        return kept
    if kind in {"open_app", "switch"}:
        return {"do": kind, "name": name} if name else None
    if kind == "open_url":
        url = str(step.get("url") or "").strip()
        parts = urlsplit(url)
        if parts.scheme != "https" or not parts.hostname:
            return None
        return {"do": "open_url", "url": sanitize_text(url)[:300]}
    if kind == "key":
        keys = str(step.get("keys") or "").strip().lower()
        return {"do": "key", "keys": keys[:40]} if keys else None
    if kind == "scroll":
        direction = str(step.get("direction") or step.get("dir") or "down").lower()
        if direction not in DIRECTIONS:
            return None
        kept = {"do": "scroll", "direction": direction}
        if name:
            kept["name"] = name
        amount = step.get("amount")
        if isinstance(amount, int) and not isinstance(amount, bool) and 0 < amount <= 50:
            kept["amount"] = amount
        return kept
    if kind == "wait":
        try:
            seconds = float(step.get("seconds", 2))
        except (TypeError, ValueError):
            seconds = 2.0
        return {"do": "wait", "seconds": round(min(10.0, max(0.5, seconds)), 1)}
    if kind == "type":
        text = step.get("text")
        if not isinstance(text, str) or not text.strip():
            return None
        kept = {"do": "type", "text": sanitize_text(text)[:MAX_TEXT]}
        if name:
            kept["name"] = name
        enter = step.get("enter") is True or step.get("submit") is True
        kept.update({k: True for k, on in (("clear", step.get("clear") is True), ("enter", enter)) if on})
        return kept
    return None  # drag, chain leftovers and anything unknown


def _pairs(raw_steps) -> list[tuple[dict, str]]:
    """(step, outcome) pairs from agent.steps or plain step dicts; chains are flattened."""
    pairs = []
    for item in raw_steps or ():
        if isinstance(item, (tuple, list)) and len(item) >= 1 and isinstance(item[0], dict):
            step, outcome = item[0], str(item[1]) if len(item) > 1 else ""
        elif isinstance(item, dict):
            step, outcome = item, ""
        else:
            continue
        if str(step.get("do") or "").lower() == "chain" and isinstance(step.get("sequence"), list):
            pairs.extend((sub, outcome) for sub in step["sequence"] if isinstance(sub, dict))
        else:
            pairs.append((step, outcome))
    return pairs


def _wandered(goal: str, steps: Sequence[dict]) -> bool:
    """The steps got there by a detour, by something only that day had, or not at all: no example for the next time."""
    clicks = [step.get("names") or [step["name"]] for step in steps if step["do"] == "click"]
    typed = [step["text"] for step in steps if step["do"] == "type"]
    words = [text.casefold() for text in (*typed, *(unquote_plus(step.get("url", "")) for step in steps))]
    names = {name.casefold() for step in steps for name in (*step.get("names", ()), step.get("name", ""))}
    return (
        any(clicks.count(pressed) > 1 for pressed in clicks)  # Pressed or typed again: it was still looking
        or any(typed.count(text) > 1 for text in typed)
        or any(DETOUR.search(name) for name in names)
        or any(len(name) > MAX_NAME for pressed in clicks for name in pressed)
        or not set(DIGITS.findall(" ".join(typed))) <= set(DIGITS.findall(goal))  # The answer of that day
        or not all(
            said in names or any(said in text for text in words)
            for said in map(str.casefold, QUOTED.findall(goal))
        )  # What the user asked to have written was not written
    )


def build_playbook(
    goal: str,
    raw_steps: Sequence[tuple[dict, str] | dict],
    *,
    verified: bool = False,
    seconds: float = 0.0,
) -> dict | None:
    """A storable playbook from a finished task's steps, or None if it is unsafe or did nothing repeatable."""
    if not isinstance(goal, str) or not goal.strip() or contains_secret(goal):
        return None
    clean_goal = _clean_line(goal, MAX_GOAL)
    if not clean_goal:
        return None
    pairs = _pairs(raw_steps)
    # Every step is checked, even ones that failed: a task that went near a password field is never kept
    if any(_touches_risk(step, outcome) for step, outcome in pairs):
        return None
    kept = []
    for step, outcome in pairs:
        if _failed(outcome):
            continue
        normal = _normalize(step, outcome)
        if normal is None:
            if str(step.get("do") or step.get("action") or "").strip().lower() in NON_ACTIONS | {"hover"}:
                continue
            return None  # A job with a step left out is no way to do it
        if contains_secret(json.dumps(normal, ensure_ascii=False)):
            return None
        if kept and kept[-1] == normal and normal["do"] not in {"click", "key", "scroll"}:
            continue  # The same open/type twice in a row taught nothing
        kept.append(normal)
    # One step alone is carried out directly, without an example; the control test counts what it has confirmed
    if not kept or (not verified and len(kept) < 2 and len(kept[0].get("names", ())) < 2):
        return None
    if len(kept) > MAX_STEPS or _wandered(clean_goal, kept):
        return None
    try:
        secs = round(max(0.0, float(seconds)), 1)
    except (TypeError, ValueError):
        secs = 0.0
    return {
        "family": task_family(clean_goal),
        "app_hint": infer_app_hint(clean_goal, kept),
        "goal": clean_goal,
        "steps": kept,
        "steps_count": len(kept),
        "seconds": secs,
        "verified": bool(verified),
    }


# -- saved playbooks -------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class PlaybookRecord:
    id: int
    family: str
    app_hint: str
    goal: str
    steps: tuple[dict, ...]
    steps_count: int
    seconds: float
    uses: int
    verified: bool
    created: int
    last_used: int


def _int(value, default=0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def as_record(row) -> PlaybookRecord | None:
    """A PlaybookRecord from a record or a `Storage.desktop_playbooks()` dict; None when it cannot be read."""
    if isinstance(row, PlaybookRecord):
        return row
    if not isinstance(row, dict):
        return None
    steps = row.get("steps")
    if isinstance(steps, str):
        try:
            steps = json.loads(steps)
        except ValueError:
            return None
    if not isinstance(steps, (list, tuple)):
        return None
    steps = tuple(s for s in steps if isinstance(s, dict) and s.get("do"))
    goal = str(row.get("goal") or "").strip()
    if not goal or not steps:
        return None
    try:
        seconds = float(row.get("seconds") or 0.0)
    except (TypeError, ValueError):
        seconds = 0.0
    return PlaybookRecord(
        id=_int(row.get("id")),
        family=str(row.get("family") or task_family(goal)),
        app_hint=str(row.get("app_hint") or ""),
        goal=goal,
        steps=steps,
        steps_count=_int(row.get("steps_count"), len(steps)) or len(steps),
        seconds=seconds,
        uses=max(1, _int(row.get("uses"), 1)),
        verified=bool(row.get("verified")),
        created=_int(row.get("created")),
        last_used=_int(row.get("last_used")),
    )


def _safe_record(record: PlaybookRecord) -> bool:
    if contains_secret(record.goal):
        return False
    return not any(
        _touches_risk(step) or contains_secret(json.dumps(step, ensure_ascii=False))
        for step in record.steps
    )


# -- retrieval -------------------------------------------------------------------------------------------------

EN_STOP = frozenset(
    "the a an and or for with from into this that then open click press tap type enter button tab window "
    "app please to in on of is it my me go use do can you".split()
)
TH_FILLER = (
    "ช่วย", "หน่อย", "ด้วย", "ครับ", "ค่ะ", "คะ", "นะ", "จากนั้น", "แล้ว", "ให้", "เปิด", "และ", "ว่า",
    "ไปที่", "ที", "ลอง", "ขอ",
)  # fmt: skip
LATIN = re.compile(r"[a-z0-9]+")
THAI = re.compile(r"[\u0e00-\u0e7f]+")


def _tokens(text: str) -> set[str]:
    """Words for Latin text and character bigrams for Thai (which has no spaces)."""
    text = str(text or "").lower()
    found = {w for w in LATIN.findall(text) if len(w) >= 2 and w not in EN_STOP}
    for filler in TH_FILLER:
        text = text.replace(filler, " ")
    for run in THAI.findall(text):
        if len(run) == 1:
            continue
        found.update(run[i : i + 2] for i in range(len(run) - 1))
    return found


def _similarity(query: set[str], other: set[str]) -> float:
    if not query or not other:
        return 0.0
    shared = len(query & other)
    return 0.5 * (2 * shared / (len(query) + len(other))) + 0.5 * (shared / len(query))


def _record_dict(record: PlaybookRecord, score: float) -> dict:
    return {
        "id": record.id,
        "family": record.family,
        "app_hint": record.app_hint,
        "goal": record.goal,
        "steps": [dict(step) for step in record.steps],
        "steps_count": record.steps_count,
        "seconds": record.seconds,
        "uses": record.uses,
        "verified": record.verified,
        "created": record.created,
        "last_used": record.last_used,
        "score": round(score, 3),
    }


def retrieve_playbooks(
    goal: str, records: Sequence[PlaybookRecord | dict], *, limit: int = 2
) -> list[dict]:
    """The saved playbooks most like this goal, best first; [] when none is close enough."""
    query = _tokens(goal)
    if not query or limit <= 0:
        return []
    family = task_family(goal or "")
    app = infer_app_hint(goal or "")
    ranked = []
    for row in records or ():
        record = as_record(row)
        if record is None or not _safe_record(record):
            continue
        text = _similarity(query, _tokens(record.goal))
        if text < MIN_SIMILARITY:
            continue
        score = text
        if app and record.app_hint:
            score += 0.15 if record.app_hint == app else -0.10
        if record.family == family:
            score += 0.10
        score += min(record.uses, 10) * 0.01
        score += 0.05 / max(1, record.steps_count)
        if record.verified:
            score *= 1.25
        if score >= MIN_SCORE:
            ranked.append((score, record))
    ranked.sort(key=lambda pair: (-pair[0], pair[1].steps_count, -pair[1].last_used, pair[1].id))
    return [_record_dict(record, score) for score, record in ranked[:limit]]


def describe_step(step: dict) -> str:
    """A short readable form of one playbook step for a model hint."""
    kind = step.get("do", "")
    if kind == "click":
        if step.get("names"):
            label = "click " + "\u25b8".join(str(n) for n in step["names"][:8])
        elif step.get("name"):
            label = f'click "{step["name"]}"'
        else:
            label = "click (matching control)"
        return label + (" (double)" if step.get("double") else "") + (" (right)" if step.get("right") else "")
    if kind == "hover":
        return f'hover "{step.get("name", "")}"' if step.get("name") else "hover"
    if kind == "type":
        text = str(step.get("text", ""))
        label = f'type "{text[:40]}{"…" if len(text) > 40 else ""}"'
        if step.get("name"):
            label += f' in "{step["name"]}"'
        return label + (" +clear" if step.get("clear") else "") + (" +enter" if step.get("enter") else "")
    if kind == "key":
        return f"key {step.get('keys', '')}"
    if kind == "scroll":
        return f"scroll {step.get('direction', 'down')}"
    if kind == "wait":
        return f"wait {step.get('seconds', 2)}s"
    if kind == "open_url":
        parts = urlsplit(str(step.get("url", "")))
        return f"open_url {(parts.hostname or '') + parts.path}"[:60]
    if kind in {"open_app", "switch"}:
        return f"{kind} {step.get('name', '')}"
    return str(kind)


def format_playbook_guidance(
    goal: str,
    records: Sequence[PlaybookRecord | dict],
    *,
    limit: int = 2,
    max_chars: int = 450,
) -> str:
    """A compact hint listing proven playbooks for similar goals, or "" when none matches."""
    found = retrieve_playbooks(goal, records, limit=limit)
    if not found or max_chars <= 0:
        return ""
    header = "Proven playbook(s) for similar tasks:"
    lines = [header]
    for item in found:
        steps = [describe_step(step) for step in item["steps"][:MAX_HINT_STEPS]]
        if len(item["steps"]) > MAX_HINT_STEPS:
            steps.append("…")
        mark = "verified" if item["verified"] else f"worked {item['uses']}x"
        line = f'- [{mark}] "{item["goal"][:80]}": ' + " → ".join(steps)
        room = max_chars - len("\n".join(lines)) - 1
        if room <= 20:
            break
        if len(line) > room:
            line = line[: room - 1] + "…"
        lines.append(line)
    if len(lines) == 1:
        return ""
    return "\n".join(lines)[:max_chars]


# -- training export -------------------------------------------------------------------------------------------

SFT_SYSTEM = (
    "You control a Windows PC for the user. Reply with JSON actions only, one object per line, in the order "
    "they should run. Use open_app, open_url, switch, click (by name), type, key, scroll and wait. Never enter "
    "passwords, pay, delete or send messages."
)


def _agent_step(step: dict) -> dict | None:
    """A playbook step in the agent's own action schema (as the model must write it)."""
    if not isinstance(step, dict) or not step.get("do"):
        return None
    out = {}
    for key, value in step.items():
        if key == "direction":
            out["dir"] = value
        elif key == "amount":
            continue
        else:
            out[key] = value
    return out


def export_sft_jsonl(
    records: Sequence[PlaybookRecord | dict],
    output_path: Path | str,
    *,
    verified_only: bool = True,
) -> int:
    """Write playbooks as ChatML JSON lines for fine-tuning (atomically). Returns how many lines were written."""
    lines = []
    seen = set()
    for row in records or ():
        record = as_record(row)
        if record is None or (verified_only and not record.verified) or not _safe_record(record):
            continue
        goal = _clean_line(record.goal, MAX_GOAL)
        actions = [_agent_step(step) for step in record.steps]
        if not goal or not actions or any(a is None for a in actions):
            continue
        answer = "\n".join(json.dumps(a, ensure_ascii=False, separators=(",", ":")) for a in actions)
        if contains_secret(goal) or contains_secret(answer) or sanitize_text(answer) != answer:
            continue
        key = (goal.casefold(), answer)
        if key in seen:
            continue
        seen.add(key)
        example = {
            "messages": [
                {"role": "system", "content": SFT_SYSTEM},
                {"role": "user", "content": f"Goal: {goal}"},
                {"role": "assistant", "content": answer},
            ]
        }
        lines.append(json.dumps(example, ensure_ascii=False))
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(prefix=target.name + ".", suffix=".partial", dir=target.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as out:
            for line in lines:
                out.write(line + "\n")
        os.replace(temp, target)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise
    return len(lines)


# -- command line ----------------------------------------------------------------------------------------------


def load_records(database: Path, limit: int = 1000) -> list[PlaybookRecord]:
    """Saved playbooks from a Fairy database (read-only when Storage has no playbook reader yet)."""
    if not database.is_file():
        return []
    from .storage import Storage

    store = Storage(database)
    try:
        reader = getattr(store, "desktop_playbooks", None)
        if callable(reader):
            rows = reader(limit=limit)
        else:
            have = store.db.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", ("desktop_playbooks",)
            ).fetchone()
            rows = []
            if have:
                cursor = store.db.execute(
                    "SELECT id, family, app_hint, goal, steps, steps_count, seconds, uses, verified, "
                    "created, last_used FROM desktop_playbooks "
                    "ORDER BY verified DESC, uses DESC, last_used DESC LIMIT ?",
                    (limit,),
                )
                names = [c[0] for c in cursor.description]
                rows = [dict(zip(names, row)) for row in cursor.fetchall()]
    except sqlite3.Error:
        rows = []
    finally:
        store.close()
    return [r for r in (as_record(row) for row in rows) if r is not None]


def stats(records: Sequence[PlaybookRecord | dict]) -> dict:
    kept = [r for r in (as_record(row) for row in records or ()) if r is not None]
    return {
        "playbooks": len(kept),
        "verified": sum(r.verified for r in kept),
        "live": sum(not r.verified for r in kept),
        "uses": sum(r.uses for r in kept),
        "mean_steps": round(sum(r.steps_count for r in kept) / len(kept), 1) if kept else 0.0,
        "families": dict(sorted(Counter(r.family for r in kept).items())),
        "apps": dict(sorted(Counter(r.app_hint or "-" for r in kept).items())),
        "exportable": sum(r.verified and _safe_record(r) for r in kept),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m fairy.desktop_trainer", description=__doc__.split("\n\n")[0]
    )
    parser.add_argument("--data", default="", help="Fairy data folder (default: the app's own)")
    parser.add_argument("--stats", action="store_true", help="print playbook statistics as JSON")
    parser.add_argument("--export", default="", metavar="PATH.jsonl", help="write ChatML JSONL")
    parser.add_argument(
        "--include-live", action="store_true", help="also export playbooks not verified by a check"
    )
    parser.add_argument("--limit", type=int, default=1000)
    args = parser.parse_args(argv)
    if not args.stats and not args.export:
        parser.print_help()
        return 2
    if args.data:
        folder = Path(args.data)
    else:
        from .paths import data_dir

        folder = data_dir()
    records = load_records(folder / "fairy.sqlite3", limit=max(1, args.limit))
    if args.stats:
        print(json.dumps(stats(records), ensure_ascii=False, indent=2))
    if args.export:
        count = export_sft_jsonl(records, args.export, verified_only=not args.include_live)
        print(json.dumps({"exported": count, "path": str(Path(args.export))}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
