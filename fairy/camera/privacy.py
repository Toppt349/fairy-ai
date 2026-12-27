"""The camera's permission and its audit trail.

Permission has three modes (`camera_permission`): "ask" (the default: Fairy asks every time the camera is about
to open), "always" (the user said so, and can change it back) and "never". Nothing here decides for the user:
a request from the chat, the voice or the island goes through the same question. Every opening, closing,
refusal and failure is written to a small log the user can read and clear; it holds no images.
"""

import json
import time
from collections.abc import Callable
from pathlib import Path

PERMISSIONS = ("ask", "always", "never")
DEFAULT_KEEP = 200


class AuditLog:
    """One JSON line per event, newest last in the file, trimmed to the last `keep` lines."""

    def __init__(self, path, keep: int = DEFAULT_KEEP):
        self.path = Path(path)
        self.keep = max(10, int(keep))

    def add(self, action: str, source: str, detail: str = "") -> dict:
        entry = {
            "t": time.strftime("%Y-%m-%d %H:%M:%S"),
            "action": action,
            "source": source,
            "detail": detail,
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            lines = self.lines()
            lines.append(json.dumps(entry, ensure_ascii=False))
            self.path.write_text("\n".join(lines[-self.keep :]) + "\n", encoding="utf-8")
        except OSError:
            pass  # A log that cannot be written must not stop the camera from being closed
        return entry

    def lines(self) -> list[str]:
        try:
            # A damaged line (power cut, two programs writing at once) must not keep Fairy's window from being built
            text = self.path.read_text(encoding="utf-8", errors="replace")
            return [line for line in text.splitlines() if line.strip()]
        except OSError:
            return []

    def entries(self, count: int = 100) -> list[dict]:
        """The newest events first."""
        found = []
        for line in reversed(self.lines()):
            try:
                data = json.loads(line)
            except ValueError:
                continue
            if isinstance(data, dict) and "action" in data:
                found.append(data)
            if len(found) >= count:
                break
        return found

    def clear(self) -> None:
        with_path = self.path
        try:
            with_path.unlink(missing_ok=True)
        except OSError:
            pass


class Privacy:
    """Decides whether the camera may open, asking the user when the mode says so."""

    def __init__(
        self, get: Callable[[str, str], str], put: Callable[[str, str], None], audit: AuditLog
    ):
        self.get, self.put, self.audit = get, put, audit

    @property
    def mode(self) -> str:
        value = self.get("camera_permission", "ask")
        return value if value in PERMISSIONS else "ask"

    def set_mode(self, mode: str) -> None:
        if mode in PERMISSIONS:
            self.put("camera_permission", mode)

    def decide(self, source: str, ask: Callable[[], str] | None) -> tuple[bool, str]:
        """(allowed, why). `ask()` returns "once", "always" or "no"; with no way to ask, the answer is no."""
        mode = self.mode
        if mode == "never":
            self.audit.add("denied", source, "ตั้งค่าไว้ว่าไม่อนุญาต")
            return False, "never"
        if mode == "always":
            return True, "always"
        answer = ask() if ask is not None else "no"
        if answer == "always":
            self.set_mode("always")
            self.audit.add("permission", source, "ผู้ใช้เลือกอนุญาตเสมอ")
            return True, "always"
        if answer == "once":
            return True, "once"
        self.audit.add("denied", source, "ผู้ใช้ไม่อนุญาต")
        return False, "no"
