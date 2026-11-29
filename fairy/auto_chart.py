"""Draw the chart the user asked for when the model's answer holds none.

Small models often answer in words instead of the chart block. The numbers are taken from the user's own
question first; otherwise from a table or list in the answer, and the chart then says they are unchecked.
Nothing is invented: when the numbers are not clearly a list of data, no chart is made.
"""

import json
import re

from .charts import ChartError, parse_chart, to_number
from .persona import CHART_WORDS

NUMBER = r"-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
UNIT = r"%|บาท|ล้านบาท|ล้านคน|คน|ชิ้น|ครั้ง|ชั่วโมง|นาที|คะแนน|กก\.|กิโลกรัม|องศา"
# "label 12", "label: 12", "label=12 บาท". The label is one word without digits.
PAIR = re.compile(
    rf"(?<![^\s,;])([^\s,;:=|()\d]+)(?:\s*[:=]\s*|\s+)({NUMBER})(?:\s*({UNIT}))?(?![\w.])"
)
BETWEEN = re.compile(r"(?:[\s,;]|และ|and)*")  # What may stand between two pairs of one list
NOT_LABELS = re.compile(
    r"^(?:ปี|ถึง|กับ|และ|หรือ|ใน|จาก|ช่วง|ย้อนหลัง|อันดับ|หน้า|ข้อ|รุ่น|เวอร์ชัน|"
    r"year|to|from|top|and|or|vs|in|last)$|กราฟ|แผนภูมิ|chart|graph|ในช่วง",
    re.I,
)
ITEM = re.compile(
    rf"^\s*(?:[-*•]|\d+[.)])\s+(.{{1,40}}?)\s*(?::|=|–| - )\s*\**({NUMBER})\**\s*([^\d|]{{0,12}}?)\s*$"
)
CELL = re.compile(rf"^[^\d-]{{0,3}}?({NUMBER})\s*([^\d]{{0,12}})$")
BLOCK = re.compile(r"(?ms)^```chart[ \t]*\n(.*?)^```")
KINDS = (
    ("donut", r"โดนัท|donut|doughnut"),
    ("pie", r"วงกลม|สัดส่วน|\bpie\b"),
    ("line", r"กราฟเส้น|แนวโน้ม|\bline\b|trend"),
    ("area", r"กราฟพื้นที่|\barea\b"),
)


def plain(text: str) -> str:
    return text.replace("*", "").replace("`", "").strip()


def from_question(prompt: str):
    """(labels, [(name, values)], unit) from a list of pairs the user typed, or None."""
    runs, last = [[]], None
    for found in PAIR.finditer(prompt):
        if NOT_LABELS.search(found.group(1)):
            runs.append([])
            last = None
            continue
        if last is not None and not BETWEEN.fullmatch(prompt[last : found.start()]):
            runs.append([])
        runs[-1].append(found)
        last = found.end()
    run = max(runs, key=len)
    labels = [found.group(1) for found in run]
    if len(run) < 2 or len(set(labels)) != len(labels):
        return None
    values = [to_number(found.group(2)) for found in run]
    units = {found.group(3) for found in run if found.group(3)}
    return labels, [("", values)], units.pop() if len(units) == 1 else ""


def from_table(reply: str):
    rows = [
        [plain(cell) for cell in line.strip().strip("|").split("|")]
        for line in reply.splitlines()
        if line.strip().startswith("|")
    ]
    if len(rows) < 4 or not all(re.fullmatch(r":?-+:?", cell) for cell in rows[1]):
        return None
    head, body = rows[0], [row for row in rows[2:] if len(row) == len(rows[0])]
    series, unit = [], None
    for column in range(1, len(head)):
        cells = [CELL.match(row[column]) for row in body]
        if len(body) < 2 or not all(cells):
            continue
        units = {cell.group(2).strip() for cell in cells}
        if len(units) != 1 or unit not in (None, *units):
            continue
        unit = units.pop()
        series.append((head[column], [to_number(cell.group(1)) for cell in cells]))
    return ([row[0] for row in body], series, unit) if series else None


def from_list(reply: str):
    found = [m for line in reply.splitlines() if (m := ITEM.match(line.replace("**", "")))]
    units = {m.group(3).strip() for m in found}
    if len(found) < 2 or len(units) != 1:
        return None
    return (
        [plain(m.group(1)) for m in found],
        [("", [to_number(m.group(2)) for m in found])],
        units.pop(),
    )


def build(prompt: str, reply: str) -> str:
    """A ```chart block to add after the reply, or "" when none was asked for, needed or possible."""
    if not CHART_WORDS.search(prompt) or reply.lstrip().startswith("ASK:") or "\nASK:" in reply:
        return ""
    for body in BLOCK.findall(reply):
        try:
            parse_chart(body)
            return ""
        except ChartError:
            pass
    data, title = from_question(prompt), "กราฟจากตัวเลขที่ให้มา"
    if data is None:
        data, title = from_table(reply) or from_list(reply), "กราฟจากคำตอบ (ตัวเลขยังไม่ได้ตรวจ)"
    if data is None:
        return ""
    labels, series, unit = data
    spec = {
        "type": next((kind for kind, words in KINDS if re.search(words, prompt, re.I)), "bar"),
        "title": title,
        "unit": unit,
        "labels": labels,
        "series": [
            {"name": name, "values": [int(v) if v.is_integer() else v for v in values]}
            for name, values in series
        ],
    }
    block = json.dumps(spec, ensure_ascii=False)
    try:
        parse_chart(block)  # Too much data, or nothing positive for a pie
    except ChartError:
        return ""
    return f"```chart\n{block}\n```"
