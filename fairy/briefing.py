"""Daily Briefing: local, verifiable summary of today's schedule, upcoming events, project notes, and diary.

Qt-free and runs locally without sending any data to a model.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from pathlib import Path

from . import diary

BRIEFING_RE = re.compile(
    r"^(?:ช่วย)?(?:สรุป(?:ประจำวัน|งานวันนี้|วันนี้|ชีวิตวันนี้)|วันนี้มี(?:งาน|นัด|อะไร)(?:บ้าง|ไหม)|"
    r"daily\s*briefing|today'?s?\s*briefing|morning\s*briefing)"
    r"\s*(?:หน่อย|ให้หน่อย|ครับ|ค่ะ|คะ|นะ|please)?[?？!！.\s]*$",
    re.I,
)


def wants_briefing(text: str) -> bool:
    """True when the user asks for Fairy's local daily briefing."""
    clean = (text or "").strip()
    return bool(clean and len(clean) <= 60 and BRIEFING_RE.match(clean))


def _due_today(row, today: date) -> bool:
    if not getattr(row, "enabled", True):
        return False
    job = getattr(row, "job", row)
    once_at = getattr(job, "once_at", None)
    if once_at is not None:
        return once_at.date() == today
    weekday = getattr(job, "weekday", None)
    if weekday is not None:
        return weekday == today.weekday()
    return True


def build(
    store,
    *,
    inner=None,
    now: datetime | None = None,
    language: str = "th",
) -> str:
    """Build a structured Markdown daily briefing from local SQLite + inner-life data."""
    current = now or datetime.now()
    today = current.date()
    yesterday = (today - timedelta(days=1)).isoformat()
    en = language == "en"

    lines: list[str] = []
    heading = (
        f"## Daily Briefing · {today.isoformat()}"
        if en
        else f"## สรุปประจำวัน · {today.strftime('%d/%m/%Y')}"
    )
    lines.append(heading)

    # 1. Scheduled reminders & jobs for today
    today_jobs = sorted(
        (getattr(row, "job", row) for row in store.jobs() if _due_today(row, today)),
        key=lambda j: (j.hour, j.minute),
    )
    lines.append("\n### " + ("Today's schedule" if en else "ตารางนัดและเตือนความจำวันนี้"))
    if today_jobs:
        for job in today_jobs[:10]:
            tag = "Reminder" if job.kind == "remind" else "Task"
            if not en:
                tag = "เตือนความจำ" if job.kind == "remind" else "งานอัตโนมัติ"
            lines.append(f"- **{job.hour:02d}:{job.minute:02d}** ({tag}) — {job.text}")
    else:
        lines.append("- " + ("No scheduled reminders for today." if en else "ยังไม่มีรายการเตือนความจำสำหรับวันนี้"))

    # 2. Upcoming events mentioned in chat (inner.py)
    upcoming = []
    if inner is not None:
        for ev in getattr(inner, "events", ()):
            try:
                due = date.fromisoformat(ev["due"])
            except (KeyError, TypeError, ValueError):
                continue
            delta = (due - today).days
            if 0 <= delta <= 3:
                upcoming.append((delta, ev["said"]))
    if upcoming:
        lines.append("\n### " + ("Coming up soon" if en else "เรื่องสำคัญที่กำลังจะมาถึง"))
        for delta, said in sorted(upcoming)[:5]:
            if en:
                when = "Today" if delta == 0 else ("Tomorrow" if delta == 1 else f"In {delta} days")
            else:
                when = "วันนี้" if delta == 0 else ("พรุ่งนี้" if delta == 1 else f"อีก {delta} วัน")
            lines.append(f"- **{when}:** {said}")

    # 3. Saved project work notes
    notes = store.all_project_notes(limit=5)
    if notes:
        lines.append("\n### " + ("Project work notes" if en else "งานค้างโปรเจกต์"))
        for folder, note in notes:
            name = Path(folder).name or folder
            lines.append(f"- **{name}:** {note}")

    # 4. Relevant long-term goals/projects from memory
    focus_memories = [
        m for m in store.memory_items() if m.category in ("goals", "projects", "events")
    ][-3:]
    if focus_memories:
        lines.append("\n### " + ("Active goals & projects" if en else "เป้าหมายและโปรเจกต์ที่จำไว้"))
        for mem in reversed(focus_memories):
            lines.append(f"- {mem.text}")

    # 5. Yesterday's recap & today's activity
    lines.append("\n### " + ("Activity & diary" if en else "บันทึกกิจกรรม"))
    y_text = diary.entry(store, yesterday, today=today.isoformat(), language=language)
    t_text = diary.entry(store, today.isoformat(), today=today.isoformat(), language=language)
    if en:
        lines.append(f"- **Yesterday:** {y_text}")
        lines.append(f"- **Today so far:** {t_text}")
    else:
        lines.append(f"- **เมื่อวาน:** {y_text}")
        lines.append(f"- **วันนี้ตอนนี้:** {t_text}")

    return "\n".join(lines)
