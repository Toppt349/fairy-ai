"""Who may talk to Fairy from a phone: a short code shown on the PC buys one device a long secret.

Only a hash of each secret is saved. Safe to call from the server's threads and the interface thread.
"""

import json
import secrets
import threading
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

CODE_SECONDS = 120
ATTEMPTS = 5  # Wrong tries before a code is thrown away
MAX_DEVICES = 8
MAX_NAME = 40


@dataclass(frozen=True)
class Device:
    id: str
    name: str
    added: str
    secret: str  # SHA-256 of the token


def digest(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


class Pairing:
    def __init__(self, file: Path) -> None:
        self.file = file
        self.lock = threading.Lock()
        self.code = ""
        self.expires = datetime.min
        self.tries = 0
        self.allowed: set[str] = set()  # Devices that may use tools, only while Fairy is open
        self.controlling: set[str] = set()  # Devices that may run anything on the PC, likewise
        try:
            rows = json.loads(file.read_text(encoding="utf-8"))
            self.kept = [Device(**{k: str(v) for k, v in row.items()}) for row in rows]
        except (OSError, ValueError, TypeError, AttributeError):
            self.kept = []

    def save(self) -> None:
        text = json.dumps([asdict(device) for device in self.kept], ensure_ascii=False)
        try:
            self.file.write_text(text, encoding="utf-8")
        except OSError:
            pass  # The pairing then lasts until Fairy closes

    def new_code(self, now: datetime) -> str:
        with self.lock:
            self.code = f"{secrets.randbelow(1_000_000):06d}"
            self.expires = now + timedelta(seconds=CODE_SECONDS)
            self.tries = 0
            return self.code

    def cancel_code(self) -> None:
        with self.lock:
            self.code = ""

    def seconds_left(self, now: datetime) -> int:
        with self.lock:
            return max(0, int((self.expires - now).total_seconds())) if self.code else 0

    def redeem(self, code: str, name: str, now: datetime) -> str | None:
        """A new device's token for the right, fresh code; None otherwise."""
        with self.lock:
            if not self.code or now > self.expires:
                self.code = ""
                return None
            if not secrets.compare_digest(str(code).encode(), self.code.encode()):
                self.tries += 1
                if self.tries >= ATTEMPTS:
                    self.code = ""
                return None
            self.code = ""
            token = secrets.token_urlsafe(32)
            device = Device(
                secrets.token_hex(8),
                " ".join(str(name).split())[:MAX_NAME] or "มือถือ",
                f"{now:%d/%m/%Y %H:%M}",
                digest(token),
            )
            self.kept = [*self.kept, device][-MAX_DEVICES:]
            self.save()
            return token

    def check(self, token: str | None) -> str | None:
        """The device's id when the token is a paired one."""
        if not token:
            return None
        wanted = digest(token)
        with self.lock:
            return next((d.id for d in self.kept if secrets.compare_digest(d.secret, wanted)), None)

    def devices(self) -> list[Device]:
        with self.lock:
            return list(self.kept)

    def allow(self, device_id: str, allowed: bool) -> None:
        with self.lock:
            if allowed and any(d.id == device_id for d in self.kept):
                self.allowed.add(device_id)
            else:
                self.allowed.discard(device_id)

    def allow_control(self, device_id: str, allowed: bool) -> None:
        with self.lock:
            if allowed and any(d.id == device_id for d in self.kept):
                self.controlling.add(device_id)
            else:
                self.controlling.discard(device_id)

    def may_control(self, device_id: str) -> bool:
        with self.lock:
            return device_id in self.controlling

    def may_open(self, device_id: str) -> bool:
        with self.lock:
            return device_id in self.allowed

    def revoke(self, device_id: str) -> None:
        with self.lock:
            self.allowed.discard(device_id)
            self.controlling.discard(device_id)
            self.kept = [d for d in self.kept if d.id != device_id]
            self.save()

    def revoke_all(self) -> None:
        with self.lock:
            self.kept, self.code = [], ""
            self.allowed.clear()
            self.controlling.clear()
            self.save()
