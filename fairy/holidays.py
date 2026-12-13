"""Which special days a date is: the fixed ones, the lunar ones from a table, and the user's own.

`effect` names a picture in `celebrate.py`; a solemn day has none and only says its words.
"""

import json
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Day:
    effect: str  # "" = words only
    th: str
    en: str


FIXED = {
    (1, 1): Day("fireworks", "สวัสดีปีใหม่ค่ะ", "Happy New Year"),
    (2, 14): Day("hearts", "สุขสันต์วันวาเลนไทน์", "Happy Valentine's Day"),
    (4, 13): Day("water", "สุขสันต์วันสงกรานต์", "Happy Songkran"),
    (4, 14): Day("water", "สุขสันต์วันสงกรานต์", "Happy Songkran"),
    (4, 15): Day("water", "สุขสันต์วันสงกรานต์", "Happy Songkran"),
    (7, 28): Day("", "วันเฉลิมพระชนมพรรษา รัชกาลที่ 10", "H.M. the King's Birthday"),
    (8, 12): Day("jasmine", "สุขสันต์วันแม่ค่ะ", "Happy Mother's Day"),
    (10, 13): Day("", "วันคล้ายวันสวรรคต รัชกาลที่ 9", "King Rama IX Memorial Day"),
    (10, 31): Day("bats", "Happy Halloween", "Happy Halloween"),
    (12, 5): Day("petals", "สุขสันต์วันพ่อค่ะ", "Happy Father's Day"),
    (12, 25): Day("snow", "Merry Christmas", "Merry Christmas"),
}

# Lunar days move every year. shortcut: known to the end of 2028, add the next years' dates before then
CHINESE_NEW_YEAR = Day("lanterns", "สุขสันต์วันตรุษจีน", "Happy Chinese New Year")
LOY_KRATHONG = Day("krathong", "สุขสันต์วันลอยกระทง", "Happy Loy Krathong")
MOVING = {
    date(2027, 2, 6): CHINESE_NEW_YEAR,
    date(2028, 1, 26): CHINESE_NEW_YEAR,
    date(2027, 11, 14): LOY_KRATHONG,
    date(2028, 11, 2): LOY_KRATHONG,
}

CHILDREN = Day("balloons", "สุขสันต์วันเด็กค่ะ", "Happy Children's Day")

# The effects a person can choose for a day of their own
CHOOSABLE = (
    "confetti", "hearts", "balloons", "fireworks", "snow", "petals", "jasmine", "water", "lanterns", "krathong", "bats",
)


def day_month(text: str) -> tuple[int, int] | None:
    """ "14/3" as (3, 14); None when it is not a day of some year. A year typed after it is ignored."""
    parts = text.strip().replace("-", "/").replace(".", "/").split("/")
    try:
        day, month = int(parts[0]), int(parts[1])
        date(2028, month, day)  # A leap year, so 29/2 is allowed
    except (ValueError, IndexError):
        return None
    return month, day


def falls_on(month_day: tuple[int, int], when: date) -> bool:
    """A 29 February is kept on the 28th in years without one."""
    if (when.month, when.day) == month_day:
        return True
    leap = when.year % 4 == 0 and (when.year % 100 != 0 or when.year % 400 == 0)
    return month_day == (2, 29) and not leap and (when.month, when.day) == (2, 28)


def read_own(text: str) -> list[dict]:
    """The saved own days; anything unreadable is left out."""
    try:
        items = json.loads(text or "[]")
    except ValueError:
        return []
    return [
        item
        for item in (items if isinstance(items, list) else [])
        if isinstance(item, dict) and day_month(str(item.get("date", ""))) and str(item.get("name", "")).strip()
    ]


def days_on(when: date, birthday: str = "", own: str = "", first_use: str = "") -> list[Day]:
    """Every special day `when` is, the user's own first."""
    found = []
    born = day_month(birthday)
    if born and falls_on(born, when):
        found.append(Day("confetti", "สุขสันต์วันเกิดค่ะ", "Happy birthday"))
    for item in read_own(own):
        if falls_on(day_month(item["date"]), when):
            name = " ".join(str(item["name"]).split())[:40]
            effect = item.get("effect") if item.get("effect") in CHOOSABLE else "confetti"
            found.append(Day(effect, name, name))
    try:
        began = date.fromisoformat(first_use)
    except ValueError:
        began = None
    if began and when.year > began.year and falls_on((began.month, began.day), when):
        years = when.year - began.year
        found.append(Day("confetti", f"เราอยู่ด้วยกันครบ {years} ปีแล้วค่ะ", f"{years} year(s) together"))
    if when in MOVING:
        found.append(MOVING[when])
    if when.month == 1 and when.weekday() == 5 and 8 <= when.day <= 14:  # The second Saturday of January
        found.append(CHILDREN)
    if (when.month, when.day) in FIXED:
        found.append(FIXED[when.month, when.day])
    return found
