"""Which apps and sites the user asks for at which hour. Counts stay on this PC; nothing else is kept."""

import json
from datetime import date, datetime, timedelta
from pathlib import Path

DAYS = 14  # How far back counts
ENOUGH = 3  # Different days at the same hour before Fairy offers
REFUSALS = 2  # After this many "no" answers she stops offering that one
MAX_APPS = 60


class Habits:
    def __init__(self, file: Path | None) -> None:
        self.file = file
        self.apps: dict = {}  # name -> {hour: [dates]}
        self.refused: dict = {}  # name -> count
        self.offered: dict = {}  # name -> the date last offered
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
            self.apps = {
                str(name): {str(h): [str(d) for d in days] for h, days in hours.items()}
                for name, hours in data["apps"].items()
            }
            self.refused = {str(k): int(v) for k, v in data["refused"].items()}
            self.offered = {str(k): str(v) for k, v in data["offered"].items()}
        except (AttributeError, OSError, ValueError, TypeError, KeyError):
            self.apps, self.refused, self.offered = {}, {}, {}

    def save(self) -> None:
        if self.file is None:
            return
        data = {"apps": self.apps, "refused": self.refused, "offered": self.offered}
        try:
            self.file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass  # A habit not saved is only learned later

    def trim(self, today: date) -> None:
        oldest = (today - timedelta(days=DAYS)).isoformat()
        for name, hours in list(self.apps.items()):
            kept = {h: [d for d in days if d >= oldest] for h, days in hours.items()}
            self.apps[name] = {h: days for h, days in kept.items() if days}
            if not self.apps[name]:
                del self.apps[name]

    def note(self, name: str, now: datetime) -> None:
        name = name.strip()[:80]
        if not name:
            return
        self.trim(now.date())
        if name not in self.apps and len(self.apps) >= MAX_APPS:
            return
        days = self.apps.setdefault(name, {}).setdefault(str(now.hour), [])
        if now.date().isoformat() not in days:
            days.append(now.date().isoformat())
        self.save()

    def offer(self, now: datetime) -> str | None:
        """An app usually asked for around now and not yet today, offered at most once a day."""
        self.trim(now.date())
        today = now.date().isoformat()
        best, most = None, ENOUGH - 1
        for name, hours in self.apps.items():
            if self.refused.get(name, 0) >= REFUSALS or self.offered.get(name) == today:
                continue
            if any(today in days for days in hours.values()):
                continue
            seen = len(hours.get(str(now.hour), ()))
            if seen > most:
                best, most = name, seen
        if best:
            self.offered[best] = today
            self.save()
        return best

    def refuse(self, name: str) -> None:
        self.refused[name] = self.refused.get(name, 0) + 1
        self.save()

    def rows(self) -> list[tuple[str, int, int]]:
        """(name, its usual hour, on how many days then), the strongest habit first."""
        found = []
        for name, hours in self.apps.items():
            hour, days = max(hours.items(), key=lambda item: len(item[1]))
            found.append((name, int(hour), len(days)))
        return sorted(found, key=lambda row: (-row[2], row[0]))

    def forget(self, name: str) -> None:
        for kept in (self.apps, self.refused, self.offered):
            kept.pop(name, None)
        self.save()

    def clear(self) -> None:
        self.apps, self.refused, self.offered = {}, {}, {}
        self.save()
