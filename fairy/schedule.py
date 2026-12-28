"""Jobs set by words ("เตือนฉันทุกเช้า 8 โมง ให้กินยา"): what they mean, and which are due.

Pure rules, no window and no clock of its own (every function takes `now`). A job runs at most once however long
Fairy was closed or the PC slept: `due` looks only at the latest time a job should have run. A job that
needs a model ("ask") may only read: see `allowed_when_unattended`.
"""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from .memory import MONTHS as SHORT_MONTHS

REMIND = re.compile(
    r"^\s*(?:(?:ตั้งเตือน|ช่วยเตือน|เตือน(?!ความจำ|ภัย|สติ))(?:ฉัน|ผม|หนู)?|remind me\b|set (?:a )?reminder\b)[\s:,]*", re.I
)
ASK = re.compile(r"^\s*(?:ตั้งเวลา(?:ให้)?|ตั้งงาน|schedule\b)[\s:,]*", re.I)
WEEKDAYS = {
    "จันทร์": 0, "อังคาร": 1, "พุธ": 2, "พฤหัส": 3, "ศุกร์": 4, "เสาร์": 5, "อาทิตย์": 6,
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6,
}  # fmt: skip
DAY_PARTS = {
    "เช้า": 8,
    "สาย": 10,
    "เที่ยง": 12,
    "บ่าย": 13,
    "เย็น": 18,
    "ค่ำ": 19,
    "morning": 8,
    "noon": 12,
    "evening": 18,
}
DAILY = re.compile(r"ทุก(?:วัน|เช้า|เที่ยง(?!คืน)|(?=เที่ยงคืน)|เย็น|ค่ำ)|every ?(?:day|morning|evening)", re.I)
WEEKLY = re.compile(
    r"ทุกวัน("
    + "|".join(k for k in WEEKDAYS if k.isascii() is False)
    + r")|every ("
    + "|".join(k for k in WEEKDAYS if k.isascii())
    + ")",
    re.I,
)
IN_MINUTES = re.compile(
    r"(?:ใน|อีก|in)\s*(\d{1,4})\s*(นาที|ชั่วโมง|ชม\.?|minutes?|mins?|hours?|hrs?)"
    r"(?:\s*(?:(ครึ่ง)|([1-5]?\d)\s*นาที))?",
    re.I,
)
HALF_HOUR = re.compile(r"(?:ใน|อีก)\s*ครึ่ง\s*(?:ชั่วโมง|ชม\.?)")
TODAY = re.compile(r"วันนี้|\btoday\b", re.I)
TOMORROW = re.compile(r"พรุ่งนี้|tomorrow", re.I)
CLOCK = re.compile(r"(?<!\d)([01]?\d|2[0-3])\s*[:.]\s*([0-5]\d)(?!\d)")
PAST = r"(?:\s*(?:(ครึ่ง)|([1-5]?\d)\s*นาที))?"  # "ครึ่ง" or "15 นาที" after an hour
THAI_HOUR = re.compile(
    r"(?:(?<!ทุก)(บ่าย|ตี|เช้า|เย็น)\s*)?(\d{1,2})\s*(โมง|ทุ่ม)(?:\s*(เช้า|เย็น))?" + PAST
)
SHORT_HOUR = re.compile(r"(ตี|บ่าย)\s*(\d{1,2})(?!\d)(?!\s*โมง)" + PAST)
NAMED_HOUR = re.compile(r"(เที่ยงคืน|เที่ยง(?!คืน)|บ่ายโมง)" + PAST)
DIGITS = "หนึ่ง สอง สาม สี่ ห้า หก เจ็ด แปด เก้า".split()
NUMBERS = {word: n for n, word in enumerate(DIGITS, 1)} | {"สิบ": 10, "สิบเอ็ด": 11}
NUMBERS |= {"สิบ" + word: 10 + n for n, word in enumerate(DIGITS, 1) if n > 1}
for _tens, _word in enumerate(("ยี่สิบ", "สามสิบ", "สี่สิบ", "ห้าสิบ"), 2):
    NUMBERS |= {_word: _tens * 10, _word + "ห้า": _tens * 10 + 5}
_NUMBER = "|".join(sorted(NUMBERS, key=len, reverse=True))
NUMBER_WORD = re.compile(rf"({_NUMBER})\s*(?=โมง|ทุ่ม|นาที|ชั่วโมง|ชม)|(?<=ตี)({_NUMBER})|(?<=บ่าย)({_NUMBER})")
MONTHS = "มกราคม กุมภาพันธ์ มีนาคม เมษายน พฤษภาคม มิถุนายน กรกฎาคม สิงหาคม กันยายน ตุลาคม พฤศจิกายน ธันวาคม".split()
ON_DATE = re.compile(
    rf"(?:วันที่\s*)?(\d{{1,2}})\s*({'|'.join(map(re.escape, MONTHS + SHORT_MONTHS))})(?:\s*(?:พ\.ศ\.\s*|ปี\s*)?(20\d\d|25\d\d))?"
)
# "วันศุกร์นี้", "พุธหน้า"; "อาทิตย์หน้า" alone is next week, not Sunday
ON_DAY = re.compile(
    r"(?:วัน)?(จันทร์|อังคาร|พุธ|พฤหัส|ศุกร์|เสาร์)(?:บดี)?(นี้|หน้า|ที่จะถึง)?|วัน(อาทิตย์)(นี้|หน้า|ที่จะถึง)?|"
    r"\b(?:on|this|next) (monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
    re.I,
)
SLIP = re.compile(r"\s*(?:เออ|เอ้ย|เอ๊ย|อุ๊ย|โทษที|ไม่สิ)\s*(?:ไม่ใช่)?(?:สิ|ๆ)?\s*|\s*ไม่ใช่(?:สิ)?\s+")
AT_HOUR = re.compile(r"\bat (\d{1,2})(?::([0-5]\d))?\s*(am|pm)?\b", re.I)


@dataclass(frozen=True)
class Job:
    kind: str  # "remind" or "ask"
    text: str
    hour: int = 0
    minute: int = 0
    weekday: int | None = None
    once_at: datetime | None = None


@dataclass(frozen=True)
class JobRow:
    id: int
    job: Job
    created: datetime
    last_run: datetime | None = None
    enabled: bool = True


def past(half, minutes) -> int:
    return 30 if half else int(minutes or 0)


def clock_time(text: str):
    """(hour, minute, matched text) for the first time of day in `text`, or None."""
    if match := CLOCK.search(text):
        return int(match[1]), int(match[2]), match[0]
    if match := SHORT_HOUR.search(text):
        hour = int(match[2]) + (12 if match[1] == "บ่าย" and int(match[2]) < 12 else 0)
        return hour % 24, past(match[3], match[4]), match[0]
    if match := THAI_HOUR.search(text):
        lead, number, unit, tail = match[1], int(match[2]), match[3], match[4]
        if unit == "ทุ่ม":
            hour = 18 + number if number <= 6 else number
        elif lead == "ตี":
            hour = number
        elif lead == "บ่าย" or tail == "เย็น" or lead == "เย็น":
            hour = number + 12 if number < 12 else number
        elif "เช้า" in (lead, tail):
            hour = number
        else:
            hour = number if number >= 7 else number + 12  # "1 โมง" is 13:00, "8 โมง" is 08:00
        return hour % 24, past(match[5], match[6]), match[0]
    if match := NAMED_HOUR.search(text):
        hour = {"เที่ยงคืน": 0, "เที่ยง": 12, "บ่ายโมง": 13}[match[1]]
        return hour, past(match[2], match[3]), match[0]
    if match := AT_HOUR.search(text):
        hour = int(match[1]) % 12 + (
            12 if (match[3] or "").lower() == "pm" or (not match[3] and int(match[1]) < 7) else 0
        )
        return hour % 24, int(match[2] or 0), match[0]
    for word, hour in DAY_PARTS.items():
        if word in text.lower():
            return hour, 0, word
    return None


def day_named(body: str, now: datetime):
    """(the day, the words for it) for "วันศุกร์นี้" or "5 มกราคม", else None. A date that does not exist is None."""
    if match := ON_DATE.search(body):
        month = (MONTHS.index(match[2]) if match[2] in MONTHS else SHORT_MONTHS.index(match[2])) + 1
        year = int(match[3] or now.year)
        year -= 543 if year > 2400 else 0
        try:
            day = now.replace(year=year, month=month, day=int(match[1]))
            if not match[3] and day.date() < now.date():
                day = day.replace(year=year + 1)
        except ValueError:
            return None
        return day, match[0]
    if match := ON_DAY.search(body):
        weekday = WEEKDAYS[(match[1] or match[3] or match[5]).lower()]
        ahead = (weekday - now.weekday()) % 7
        if (match[2] or match[4]) == "หน้า" and weekday >= now.weekday():
            ahead += 7
        return now + timedelta(days=ahead), match[0]
    return None


def without_slip(body: str) -> str:
    """"สิบโมง เออไม่ใช่ บ่ายโมง" means the second time only."""
    for match in SLIP.finditer(body):
        said, meant = clock_time(body[: match.start()]), clock_time(body[match.end() :])
        if said and meant and said[2] not in DAY_PARTS:
            return body[: match.start()].replace(said[2], "", 1).rstrip() + " " + body[match.end() :]
    return body


def request(text: str, now: datetime) -> Job | None:
    """The job a sentence asks for, or None when it is not a request to remind or to run something later."""
    kind = "remind" if REMIND.match(text) else "ask" if ASK.match(text) else None
    if kind is None:
        return None
    body = (REMIND if kind == "remind" else ASK).sub("", text, count=1).strip()
    body = NUMBER_WORD.sub(lambda m: f"{NUMBERS[m[1] or m[2] or m[3]]} ", body)
    body = without_slip(body)
    weekday = None
    once_at = None
    day = None
    cut = []
    if match := WEEKLY.search(body):
        weekday = WEEKDAYS[(match[1] or match[2]).lower()]
        cut.append(match[0])
    elif match := IN_MINUTES.search(body):
        amount = int(match[1]) * (1 if match[2].lower().startswith(("นาที", "min")) else 60)
        amount += past(match[3], match[4])
        once_at = (now + timedelta(minutes=amount)).replace(second=0, microsecond=0)
        cut.append(match[0])
    elif match := HALF_HOUR.search(body):
        once_at = (now + timedelta(minutes=30)).replace(second=0, microsecond=0)
        cut.append(match[0])
    elif match := TOMORROW.search(body) or TODAY.search(body):
        cut.append(match[0])
    elif match := DAILY.search(body):
        cut.append(match[0])
    elif day := day_named(body, now):
        cut.append(day[1])
    elif ON_DATE.search(body):
        return None  # 31 ก.พ.: better answered in the chat than set for today
    elif (when := clock_time(body)) is None or when[2] in DAY_PARTS:
        return None  # No day and no real time of day: just a sentence
    when = clock_time(body)
    if once_at is None:
        if when is None:
            return None
        hour, minute, used = when
        cut.append(used)
        if TOMORROW.search(body):
            once_at = (now + timedelta(days=1)).replace(
                hour=hour, minute=minute, second=0, microsecond=0
            )
        elif day:
            once_at = day[0].replace(hour=hour, minute=minute, second=0, microsecond=0)
            dated = ON_DATE.match(day[1])
            if once_at <= now and not dated:  # "วันศุกร์" said on a Friday after that hour is the next one
                once_at += timedelta(days=7)
            elif once_at <= now and not dated[3]:  # With its year said it stays past: the caller says so
                try:
                    once_at = once_at.replace(year=once_at.year + 1)
                except ValueError:
                    return None  # 29 ก.พ.
        elif weekday is None and not DAILY.search(body):
            once_at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if once_at <= now:  # Already past today
                once_at += timedelta(days=1)
    else:
        hour, minute = once_at.hour, once_at.minute
    for piece in cut:
        body = body.replace(piece, " ", 1)
    body = re.sub(r"\s+", " ", body).strip(" ,:-")
    body = re.sub(r"^(?:(?:at|to)\s+|ให้|ว่า)+", "", body, flags=re.I).strip(" ,:-")
    return Job(
        kind, body or ("เตือนตามเวลา" if kind == "remind" else ""), hour, minute, weekday, once_at
    )


def next_run(job: Job, after: datetime) -> datetime | None:
    """The first time strictly after `after` that the job should run (None for a one-time job already past)."""
    if job.once_at is not None:
        return job.once_at if job.once_at > after else None
    day = after.replace(hour=job.hour, minute=job.minute, second=0, microsecond=0)
    for _ in range(8):
        if day > after and (job.weekday is None or day.weekday() == job.weekday):
            return day
        day += timedelta(days=1)
    return None


def due(rows, now: datetime) -> list[JobRow]:
    """Jobs whose next time (counted from their last run, or their creation) has come: each at most once."""
    found = []
    for row in rows:
        if not row.enabled:
            continue
        when = next_run(row.job, row.last_run or row.created)
        if when is not None and when <= now:
            found.append(row)
    return found


def describe(job: Job, now: datetime) -> str:
    """The time part in Thai for the confirmation ("ทุกวัน 08:00", "จันทร์ 09:00", "27/12 09:30", "05/01/2027 09:30")."""
    clock = f"{job.hour:02d}:{job.minute:02d}"
    if job.once_at is not None:
        return job.once_at.strftime("%d/%m %H:%M" if job.once_at.year == now.year else "%d/%m/%Y %H:%M")
    if job.weekday is not None:
        return f"ทุกวัน{list(WEEKDAYS)[job.weekday]} {clock}"
    return f"ทุกวัน {clock}"


UNATTENDED = frozenset(
    {"chat", "research"}
)  # Routes (fairy.routing) a job may use: reading and answering, nothing else


def allowed_when_unattended(route_kind: str) -> bool:
    """A job runs while nobody watches, so it may only answer or search; an unknown route is refused."""
    return route_kind in UNATTENDED


LIST_JOBS = re.compile(
    r"^\s*(?:(?:ดู|แสดง)(?:รายการ)?(?:เตือน|งานตั้งเวลา)(?:ทั้งหมด|อะไรบ้าง)?|(?:list|show)(?: my)? (?:reminders|jobs))\s*$",
    re.I,
)
CLEAR_JOBS = re.compile(
    r"^\s*(?:(?:ลบ|ยกเลิก)(?:เตือน|งานตั้งเวลา)ทั้งหมด|(?:clear|delete|cancel) all(?: my)? (?:reminders|jobs))\s*$",
    re.I,
)


def manage(text: str) -> str | None:
    """ "list" or "clear" when the sentence asks to see or remove every job; there is no way to remove just one yet."""
    return "list" if LIST_JOBS.match(text) else "clear" if CLEAR_JOBS.match(text) else None
