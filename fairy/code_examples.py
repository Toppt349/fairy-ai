"""Remembering how the coding agent was used, so a model can be trained or judged on it later.

Off by default. When the user turns it on (`/collect on` on the Code page), every finished turn is saved in
the app's data folder as a small JSON file: the task, the thoughts, what was read, changed and run, how it
ended, and which changes the user rejected. Nothing leaves the computer. Before saving, keys, tokens, emails,
the user's name in paths and the project's folder path are removed, and steps on secret files are dropped.

A turn is labelled "good" when it ended well (the user allowed everything, the last run passed, no test file was
touched), "bad" when it was stopped, failed, looped or had a change rejected, and "unsure" otherwise; the user
can override a label with `/mark good` or `/mark bad`. `export` writes the good ones (or any labels) as JSON
lines, one trajectory per line, ready to be turned into the format a trainer wants.
"""

import json
import re
import time
import uuid
from pathlib import Path

from .code_tools import is_secret

LABELS = ("good", "bad", "unsure")
MAX_DIFF = 4000
MAX_OUTPUT = 600
MAX_TEXT = 1200

PATTERNS = (
    # Any Windows path to a user's folder, and the throw-away project folders the eval runner makes
    (re.compile(r"[A-Za-z]:[\\/]Users[\\/][^\\/\s\"']+"), "<home>"),
    (
        re.compile(r"(?:<home>|[A-Za-z]:)[\\/](?:[^\\/\s\"']+[\\/])*?tmp\w+[\\/]project"),
        "<project>",
    ),
    (re.compile(r"\b(?:sk|nvapi|pk|rk|ghp|gho|ghs|xox[abprs]|AIza)[-_A-Za-z0-9]{16,}"), "<key>"),
    (re.compile(r"\bAKIA[0-9A-Z]{12,}\b"), "<key>"),
    (re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{12,}"), r"\1 <key>"),
    (
        re.compile(
            r"(?i)\b(api[_-]?key|token|secret|password|passwd|pwd)(\s*[:=]\s*)(['\"]?)[^\s'\",;]{4,}"
        ),
        r"\1\2\3<secret>",
    ),
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "<email>"),
    (re.compile(r"\b[A-Fa-f0-9]{32,}\b"), "<hash>"),
)


def redact(text, *, project="", home="") -> str:
    """The text with secrets, emails, the project's path and the user's home path taken out."""
    text = str(text or "")
    for path, name in ((project, "<project>"), (home, "<home>")):
        if path and len(path) > 3:
            for form in {path, path.replace("\\", "/"), path.replace("/", "\\")}:
                text = text.replace(form, name)
    for pattern, replacement in PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def clean_example(example, *, home="", project=""):
    """The example with every string in it passed through `redact` (to clean up examples saved earlier)."""
    if isinstance(example, str):
        return redact(example, project=project, home=home)
    if isinstance(example, list):
        return [clean_example(x, home=home, project=project) for x in example]
    if isinstance(example, dict):
        return {k: clean_example(v, home=home, project=project) for k, v in example.items()}
    return example


def label_for(turn: dict) -> str:
    events = turn.get("events") or []
    if turn.get("state") in {"error", "stopped", "running"}:
        return "bad"
    if any(e.get("type") == "stuck" for e in events):
        return "bad"
    if any(e.get("type") == "decision" and e.get("state") == "rejected" for e in events):
        return "bad"
    edits = [e for e in events if e.get("type") == "tool" and e.get("tool") == "edit"]
    runs = [e for e in events if e.get("type") == "tool" and e.get("tool") == "run"]
    if any(e.get("test_file") for e in edits):
        return "unsure"
    if not edits and not runs:
        return "unsure"  # An explanation: only the user can say if it was a good one
    results = {e["id"]: e for e in events if e.get("type") == "result"}
    if runs and not results.get(runs[-1]["id"], {}).get("ok", False):
        return "bad"
    if edits and not runs:
        return "unsure"  # Changed without checking
    return "good"


def build(turn: dict, *, project="", home="", model="") -> dict:
    """One saved example from a finished turn of the Code page."""

    def clean(text, limit=MAX_TEXT):
        return redact(text, project=project, home=home)[:limit]

    events = turn.get("events") or []
    results = {e["id"]: e for e in events if e.get("type") == "result"}
    decisions: dict[int, str] = {}
    for e in events:
        if e.get("type") == "decision":
            decisions[e["id"]] = e["state"]
    steps, rejected, thought = [], [], ""
    for e in events:
        kind = e.get("type")
        if kind == "thought":
            thought = clean(e.get("text", ""))
        elif kind == "plan":
            steps.append(
                {"plan": [clean(s, 200) for s in e.get("steps", [])], "done": e.get("done", [])}
            )
        elif kind == "tool":
            path = e.get("path") or ""
            if path and is_secret(path):
                thought = ""
                continue
            result = results.get(e["id"], {})
            step = {
                "thought": thought,
                "tool": e.get("tool"),
                "path": path,
                "command": clean(e.get("command", ""), 400),
                "text": clean(e.get("text", ""), 300),
                "decision": decisions.get(e["id"], ""),
                "ok": result.get("ok"),
                "summary": clean(result.get("summary", ""), 200),
            }
            if e.get("tool") == "edit":
                step["diff"] = clean(e.get("diff", ""), MAX_DIFF)
                step["test_file"] = bool(e.get("test_file"))
                if decisions.get(e["id"]) == "rejected":
                    rejected.append({"path": path, "diff": step["diff"]})
            elif e.get("tool") == "run":
                step["output"] = clean(result.get("output", ""), MAX_OUTPUT)
            steps.append({k: v for k, v in step.items() if v not in ("", None)})
            thought = ""
    return {
        "id": time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4],
        "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "model": model,
        "mode": turn.get("mode", ""),
        "task": clean(turn.get("task", "")),
        "steps": steps,
        "answer": clean(turn.get("answer", ""), 2000),
        "state": turn.get("state", ""),
        "rejected_edits": rejected,
        "label": label_for(turn),
        "marked": False,
    }


class ExampleStore:
    def __init__(self, folder):
        self.folder = Path(folder)

    def add(self, example: dict) -> Path:
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.folder / f"{example['id']}.json"
        path.write_text(json.dumps(example, ensure_ascii=False, indent=1), encoding="utf-8")
        return path

    def all(self) -> list[dict]:
        found = []
        for path in sorted(self.folder.glob("*.json")) if self.folder.is_dir() else []:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(data, dict) and "task" in data and "label" in data:
                found.append(data)
        return found

    def counts(self) -> dict[str, int]:
        counts = dict.fromkeys(LABELS, 0)
        for example in self.all():
            counts[example["label"] if example["label"] in counts else "unsure"] += 1
        return counts

    def mark(self, example_id: str, label: str) -> bool:
        path = self.folder / f"{example_id}.json"
        if (
            label not in {"good", "bad"}
            or not re.fullmatch(r"[\w-]+", example_id)
            or not path.is_file()
        ):
            return False
        data = json.loads(path.read_text(encoding="utf-8"))
        data["label"], data["marked"] = label, True
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        return True

    def export(self, target, labels=("good",)) -> int:
        """Write the examples with these labels as JSON lines. Returns how many."""
        chosen = [e for e in self.all() if e["label"] in labels]
        target = Path(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8") as out:
            for example in chosen:
                out.write(json.dumps(example, ensure_ascii=False) + "\n")
        return len(chosen)
