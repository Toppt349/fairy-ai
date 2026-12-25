"""Exact totals of an attached table (CSV, TSV, Excel, OpenDocument), worked out here from every row.

A small model adds a column up in its head and is confidently wrong (11,900 for 75,820 baht), and of a long table a
model only ever sees a part. So the sums, averages and groups come from this file, and the model only words them.
Nothing here uses Qt or a model.
"""

import csv
import io
import re
import time
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from .attachments import decode

TABLES = frozenset({".csv", ".tsv", ".xlsx", ".ods"})
MOST_BYTES = 60 << 20
MOST_ROWS = 300_000
SECONDS = 12
MOST_CHARS = 2200  # Of the notes for one file
MOST_GROUPS = 12
PRICE = re.compile(r"ราคา|หน่วยละ|ชิ้นละ|\b(?:unit )?(?:price|rate|cost)\b", re.I)
COUNT = re.compile(r"จำนวน|ปริมาณ|หน่วย(?!ละ)|ชิ้น(?!ละ)|\b(?:qty|quantity|units?|amount sold|count)\b", re.I)
IDENTIFIER = re.compile(r"รหัส|เลขที่|ลำดับ|โทร|ไปรษณีย์|\b(?:id|no|code|phone|zip|sku|index)\b|^#$", re.I)
WHEN = re.compile(r"^(\d{4})-(\d{1,2})-\d{1,2}|^\d{1,2}/(\d{1,2})/(\d{4})")
DATED = re.compile(r"วันที่|วัน/เดือน|\bdate\b|\bday\b", re.I)
DAY_ZERO = date(1899, 12, 30)
YEAR = re.compile(r"^ปี|\byear\b|พ\.ศ\.|ค\.ศ\.", re.I)


def number(cell: str) -> float | None:
    text = re.sub(r"[\s,฿$€£]|บาท|THB", "", str(cell))
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()").removesuffix("%")
    try:
        value = float(text)
    except ValueError:
        return None
    if value != value or value in (float("inf"), float("-inf")):
        return None
    return -value if negative else value


def shown(value: float) -> str:
    return f"{value:,.0f}" if abs(value - round(value)) < 1e-6 else f"{value:,.2f}"


def rows_of_text(path: Path) -> list[list[str]]:
    if path.stat().st_size > MOST_BYTES:
        return []
    text = decode(path.read_bytes()) or ""
    if path.suffix.casefold() == ".tsv":
        mark = "\t"
    else:
        head = text[:4000].splitlines()[0] if text.strip() else ""
        mark = max(",;\t|", key=head.count)
    rows = []
    for row in csv.reader(io.StringIO(text), delimiter=mark):
        rows.append(row)
        if len(rows) >= MOST_ROWS:
            break
    return rows


def sheets_of(path: Path) -> list[tuple[str, list[list[str]]]]:
    """The tables in a file: (sheet, rows). A file that cannot be read has none; the reader of documents says why."""
    from .documents import xlsx_units

    if path.suffix.casefold() in {".csv", ".tsv"}:
        return [("", rows_of_text(path))]
    if path.suffix.casefold() != ".xlsx" or path.stat().st_size > MOST_BYTES:
        return []  # shortcut: the .ods reader joins cells, so its tables are only read as text
    sheets, until = [], time.monotonic() + SECONDS
    for line in xlsx_units(path):
        if re.fullmatch(r"\[ชีต \d+\]", line):
            sheets.append((line.strip("[]"), []))
        elif sheets:
            sheets[-1][1].append(line.split("\t"))
            if len(sheets[-1][1]) >= MOST_ROWS or time.monotonic() > until:
                break
    return sheets


def header_at(rows: list[list[str]]) -> int:
    """The row with the column names: the first with at least two filled cells and no number in it, or -1."""
    for index, row in enumerate(rows[:10]):
        filled = [cell for cell in row if str(cell).strip()]
        if len(filled) >= 2 and all(number(cell) is None for cell in filled):
            return index
    return -1


def month(cell: str) -> str:
    found = WHEN.match(str(cell).strip())
    if not found:
        return ""
    return f"{found[1]}-{int(found[2]):02}" if found[1] else f"{found[4]}-{int(found[3]):02}"


def describe(rows: list[list[str]]) -> list[str]:
    """Lines of exact facts about one table, or [] when it does not look like one."""
    top = header_at(rows)
    if top < 0:
        return []
    names = []
    for cell in rows[top]:
        name = str(cell).strip()
        names.append(f"{name} ({names.count(name) + 1})" if name and name in names else name)
    body = [row + [""] * (len(names) - len(row)) for row in rows[top + 1 :] if any(str(c).strip() for c in row)]
    # A line of totals inside the table would be counted twice
    totals = re.compile(r"^\s*(?:รวม|ยอดรวม|รวมทั้งหมด|grand total|total|sum)\s*$", re.I)
    kept = [row for row in body if not any(totals.match(str(cell)) for cell in row)]
    dropped, body = len(body) - len(kept), kept
    if len(body) < 2:
        return []
    numeric, words = {}, {}
    for at, name in enumerate(names):
        if not name:
            continue
        cells = [str(row[at]).strip() for row in body]
        if DATED.search(name):  # Excel keeps a day as a number: 46000 is 9 December 2025
            cells = [str(DAY_ZERO + timedelta(days=int(n))) if (n := number(c)) and 20000 < n < 80000 else c for c in cells]
        filled = [cell for cell in cells if cell]
        values = [number(cell) for cell in cells]
        good = sum(value is not None for value in values)
        if filled and good >= 0.9 * len(filled) and not IDENTIFIER.search(name) and not YEAR.search(name):
            numeric[name] = values
            continue
        months = [month(cell) for cell in cells]
        if filled and sum(map(bool, months)) >= 0.9 * len(filled):
            words[f"{name} (รายเดือน)"] = months
        elif filled and len(set(filled)) <= max(30, len(body) // 3) and len(set(filled)) < len(body):
            words[name] = cells
    if not numeric:
        return [f"- {len(body):,} แถว คอลัมน์: {', '.join(filter(None, names))}"]
    price = next((name for name in numeric if PRICE.search(name)), None)
    count = next((name for name in numeric if name != price and COUNT.search(name)), None)
    whole = ""
    if price and count:
        whole = f"{price} × {count}"
        numeric[whole] = [
            None if a is None or b is None else a * b for a, b in zip(numeric[price], numeric[count], strict=True)
        ]
    lines = [f"- {len(body):,} แถว" + (f" (ไม่นับแถวผลรวม {dropped} แถว)" if dropped else "")]
    for name, values in numeric.items():
        have = [value for value in values if value is not None]
        if not have:
            continue
        line = f"- {name}: รวม {shown(sum(have))}, เฉลี่ย {shown(sum(have) / len(have))}, ต่ำสุด {shown(min(have))}, สูงสุด {shown(max(have))}"
        if whole and name == price:  # Prices added up mean nothing
            line = f"- {name}: เฉลี่ย {shown(sum(have) / len(have))}, ต่ำสุด {shown(min(have))}, สูงสุด {shown(max(have))}"
        lines.append(line)
    measures = [whole, count] if whole else [name for name in numeric][:3]
    for name, cells in words.items():
        for measure in measures:
            groups = defaultdict(float)
            for cell, value in zip(cells, numeric[measure], strict=True):
                if cell and value is not None:
                    groups[cell] += value
            if not 1 < len(groups) <= 200:
                continue
            by_month = name.endswith("(รายเดือน)")
            ranked = sorted(groups.items()) if by_month else sorted(groups.items(), key=lambda pair: -pair[1])
            more = f" … และอีก {len(ranked) - MOST_GROUPS} รายการ" if len(ranked) > MOST_GROUPS else ""
            listed = "; ".join(f"{cell} {shown(value)}" for cell, value in ranked[:MOST_GROUPS])
            order = "" if by_month else " (มากไปน้อย)"
            lines.append(f"- {measure} แยกตาม {name}{order}: {listed}{more}")
    return lines


def facts(path: str, name: str) -> str:
    """Exact totals of every table in a file, to put beside its text; "" when it holds none."""
    file = Path(path)
    if file.suffix.casefold() not in TABLES:
        return ""
    try:
        found = [(sheet, describe(rows)) for sheet, rows in sheets_of(file)]
    except (OSError, ValueError, csv.Error, KeyError, IndexError, SyntaxError):
        return ""  # The text of the file is read all the same
    lines = []
    for sheet, each in found:
        if each:
            lines += ([f"[{sheet}]"] if len(found) > 1 else []) + each
    if not lines:
        return ""
    text = "\n".join(lines)
    if len(text) > MOST_CHARS:
        text = text[:MOST_CHARS].rsplit("\n", 1)[0]
    return f"[ยอดรวมที่ Fairy คำนวณจากทุกแถวของ {name} ถูกต้องแน่นอน ใช้ตัวเลขเหล่านี้ ห้ามบวกเอง]\n{text}"
