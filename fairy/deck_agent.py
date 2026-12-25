"""Makes a presentation: understand the request, research it, plan the slides, write each one, check it.

The model is only asked for small pieces of JSON (a few search terms, an outline, one slide at a time), so that
even a small local model can keep to the form. Facts come from the evidence gathered by `deck_sources`; numbers
that are not in that evidence (or in the user's own words) are removed from the slides rather than trusted, and
a slide that has lost its numbers falls back to words.
"""

import asyncio
import json
import re
from dataclasses import dataclass, field, replace

from . import asking
from .charts import Chart
from .core import Failure, FairyError, Message
from .deck_model import (
    COUNT,
    DEFAULT_SLIDES,
    MAX_SLIDES,
    MIN_SLIDES,
    Brief,
    Deck,
    Slide,
    clean_slide,
    deck_from,
    pick_count,
    pick_theme,
    to_json,
)
from .deck_sources import Evidence, Reference, gather

REQUEST = re.compile(
    r"(?:ทำ|สร้าง|ช่วยทำ|เตรียม|ออกแบบ|อยากได้|ขอ|จัดทำ|เขียน|make|create|build|prepare|design|generate|write)"
    r"[^\n]{0,60}?"
    r"(?:สไลด์|สไลด(?!์)|สไลท์|สไล(?=\s|\d|เรื่อง|หัวข้อ|$)|พรีเซนต์|พรีเซนเทชัน|พรีเซนเตชั่น|พาวเวอร์พอยต์|พาวเวอร์ พอยต์|powerpoint|power point|pptx|\bppt\b|presentation|slide ?deck|slides?\b)",
    re.I,
)
LEAD_WORDS = re.compile(r"^(?:นำเสนอ|ให้|เป็น|ของ|หน่อย|แบบ|ที่)\s*", re.I)
TOPIC_MARK = re.compile(r"(?:เรื่อง|หัวข้อ|เกี่ยวกับ|\b(?:about|on|regarding)\b|\btopic[: ]+)\s*", re.I)
TAIL = re.compile(
    r"\s*(?:หน่อย(?:นะ)?|ให้หน่อย|นะคะ|นะครับ|ค่ะ|ครับ|ด้วย|ที|please|\.)+\s*$|"
    r"\d{1,2}\s*(?:หน้า|สไลด์|slides?|pages?)|"
    r"(?:สไตล์|แนว|โทน|ธีม|style|theme|tone)\s*[^\s\d]\S*",
    re.I,
)
REFINE = re.compile(
    r"สไลด์|หน้า\s*\d|เปลี่ยนธีม|เปลี่ยนสี|เปลี่ยนแนว|เปลี่ยนสไตล์|\bslides?\b|change the (?:theme|style)|\btheme\b",
    re.I,
)
MAX_EVIDENCE = 1500
ENGLISH = re.compile(r"\s*(?:เป็น)?ภาษาอังกฤษ|\s*in english", re.I)


def wants_deck(prompt: str) -> bool:
    return bool(REQUEST.search(prompt or "")) and len(prompt) < 700


def wants_revision(prompt: str) -> bool:
    return bool(REFINE.search(prompt or "")) and len(prompt) < 500


def brief_of(prompt: str, default_theme: str = "") -> Brief | None:
    """What the user asked for, or None when no topic can be told (then Fairy asks)."""
    text = " ".join((prompt or "").split())
    found = TOPIC_MARK.search(text)
    topic = text[found.end() :] if found else REQUEST.sub("", text, count=1)
    for _ in range(3):
        topic = LEAD_WORDS.sub("", TAIL.sub("", topic).strip(" ,.:;-")).strip(" ,.:;-")
    topic = ENGLISH.sub("", topic)
    kept = [
        part
        for part in re.split(r"\s*[,，]\s*", topic)
        if part.strip() and not (len(part) < 30 and (COUNT.search(part) or pick_theme(part)))
    ]
    topic = ", ".join(kept).strip(" ,.:;-")
    if len(topic) < 3 or re.fullmatch(r"(?:อะไร|อะไรก็ได้|อะไรดี|something|anything)", topic, re.I):
        return None
    theme = pick_theme(text)
    return Brief(
        topic=topic[:160],
        slides=pick_count(text) or DEFAULT_SLIDES,
        theme=theme or default_theme or "clean",
        language="en"
        if re.search(r"in english|ภาษาอังกฤษ", text, re.I) or not re.search(r"[ก-๙]", text)
        else "th",
        styled=bool(theme),
    )


def question_for_topic(language="th") -> str:
    """The question when no topic was given, in the form the chat shows with buttons."""
    return asking.compose(
        "จะให้ทำสไลด์เรื่องอะไรคะ" if language == "th" else "What should the presentation be about?",
        ["สรุปรายงานประจำเดือน", "แนะนำสินค้า/บริการ", "บทเรียนสำหรับนักเรียน", "Pitch ธุรกิจสตาร์ทอัพ"],
    )


# -- talking to the model ----------------------------------------------------------------------------------

PLAN_SYSTEM = """You design presentations. Reply with JSON only, no other text.
{"title":"short deck title","subtitle":"one line","slides":[{"layout":"bullets","title":"slide title","goal":"what this slide must tell, one sentence","needs":"none"}]}
layout is one of: bullets, two_column, compare, stats, chart, table, steps, section.
- Do not include the first (title) slide or the closing slide; they are added for you.
- Use at most one section slide, never as the last slide. Never repeat a title. Every slide must be about the topic itself.
- Make the slides tell one story from the opening idea to a clear conclusion; every slide has one idea.
- Mix layouts so the deck is not a wall of bullets: use stats for key numbers, chart for a trend or share, steps for a process, compare or two_column for two sides, table for a comparison grid, section to open a new part.
- needs is "chart", "table", "stats" or "none": use chart/stats/table only when the evidence contains real numbers for it.
- Write titles in the requested language. Keep titles under 60 characters."""

QUERIES_SYSTEM = """You help research a presentation topic. Reply with JSON only: {"queries":["term 1","term 2","term 3"]}
Give 2 or 3 short search terms (2 to 5 words each) that would find encyclopedia articles, data or studies for the topic. Include one in English when the topic is Thai. No explanations."""

SLIDE_SHAPES = {
    "bullets": '{"title":"...","bullets":["3 to 5 short points, each under 110 characters"],"notes":"1-2 sentences to say aloud","sources":[1]}',
    "two_column": '{"title":"...","left":{"heading":"...","bullets":["2 to 4 short points"]},"right":{"heading":"...","bullets":["2 to 4 short points"]},"notes":"...","sources":[1]}',
    "compare": '{"title":"...","left":{"heading":"A","bullets":["2 to 4 short points"]},"right":{"heading":"B","bullets":["2 to 4 short points"]},"notes":"...","sources":[1]}',
    "stats": '{"title":"...","stats":[{"value":"72 million","label":"what it measures"}],"notes":"...","sources":[1]}',
    "chart": '{"title":"...","takeaway":"the one thing the chart shows, under 100 characters","notes":"...","sources":[1]}',
    "table": '{"title":"...","table":{"columns":["A","B","C"],"rows":[["..","..",".."]]},"notes":"...","sources":[1]}',
    "steps": '{"title":"...","steps":[{"title":"short step name","text":"one short sentence"}],"notes":"...","sources":[1]}',
    "section": '{"title":"...","subtitle":"one line","notes":"..."}',
}
SLIDE_SYSTEM = """You write ONE slide of a presentation. Reply with JSON only, in this shape:
{shape}
Rules:
- Facts and numbers come ONLY from the evidence below. If the evidence does not contain a number, do not write one. Never invent figures, dates, names or quotes.
- If the evidence does not cover the point, say something general and true in plain words, or keep it short.
- "sources" lists the numbers of the evidence items you used, such as [1,3]. Leave it [] when you used none.
- Text must be short enough for a slide: no sentences longer than 110 characters. Write in {language}.
- Match the audience and tone asked for."""


def loads_first(text: str):
    """The first JSON object or list in a model's answer, however it is wrapped."""
    text = re.sub(r"```(?:json)?", "", text or "")
    decoder = json.JSONDecoder()
    for start, char in enumerate(text):
        if char in "{[":
            try:
                return decoder.raw_decode(text[start:])[0]
            except ValueError:
                continue
    return None


# A lost connection or a busy model: worth one more try. A wrong key or model is not.
PASSING = {Failure.UNAVAILABLE, Failure.TIMEOUT, Failure.INCOMPLETE, Failure.EMPTY}
RETRY_SECONDS = 3
GIVE_UP_AFTER = 3  # Slides in a row the model could not be reached for


async def _reply(provider, system: str, prompt: str, limit: int) -> str:
    for again in (True, False):
        text = ""
        try:
            async for piece in provider.stream([Message("user", prompt)], system=system):
                text += piece
                if len(text) > limit:
                    break
            return text
        except FairyError as error:
            if not again or error.code not in PASSING:
                raise
            await asyncio.sleep(RETRY_SECONDS)


async def ask_json(provider, system: str, user: str, *, tries=2, limit=9000):
    """Ask for JSON; try again once with a reminder when the answer cannot be read."""
    prompt = user
    for attempt in range(tries):
        text = await _reply(provider, system, prompt, limit)
        data = loads_first(text)
        if isinstance(data, dict | list):
            return data
        prompt = user + "\n\nYour last answer was not valid JSON. Reply with the JSON only."
    return None


# -- evidence ----------------------------------------------------------------------------------------------


def words_of(text: str) -> set[str]:
    letters = "".join(ch for ch in text.casefold() if ch.isalnum())
    return {letters[i : i + 2] for i in range(len(letters) - 1)}


def excerpts(evidence: Evidence, goal: str, limit=3) -> str:
    """The evidence items most about this slide, numbered, each cut short."""
    wanted = words_of(goal)
    ranked = sorted(
        enumerate(evidence.references, 1),
        key=lambda row: -len(wanted & words_of(row[1].text[:2500])) / (1 + len(row[1].text) / 4000),
    )
    lines = [f"[{n}] {ref.title}: {ref.text[:MAX_EVIDENCE]}" for n, ref in sorted(ranked[:limit])]
    return (
        "\n\n".join(lines) or "(no evidence was found; use only general knowledge, and no numbers)"
    )


NUMBER = re.compile(r"\d[\d,.]*\d|\d")


def number_tokens(text: str) -> list[str]:
    """Numbers of two digits or more, without separators, as they would be compared with the evidence."""
    found = []
    for token in NUMBER.findall(text or ""):
        digits = token.replace(",", "").rstrip(".")
        if len(digits.replace(".", "")) >= 2:
            found.append(digits)
    return found


def grounded(tokens: list[str], known: str, share=0.7) -> bool:
    """Whether (nearly) all these numbers appear in the evidence or the user's own words."""
    if not tokens:
        return True
    haystack = re.sub(r"(?<=\d)[,\s](?=\d)", "", known)
    hits = sum(1 for t in tokens if t in haystack or t.split(".")[0] in haystack)
    return hits / len(tokens) >= share


def slide_numbers(slide: Slide) -> list[str]:
    parts = [v for v, _ in slide.stats]
    if slide.chart:
        parts += [str(v) for _, values in slide.chart.series for v in values if v is not None]
    if slide.table:
        parts += [cell for row in slide.table.rows for cell in row]
    return [t for part in parts for t in number_tokens(str(part))]


def chart_from_dataset(dataset, kind="bar") -> Chart:
    return Chart(
        kind, dataset.title, dataset.unit, list(dataset.labels), [("", list(dataset.values))]
    )


def verified(slide: Slide, known: str) -> Slide | None:
    """The slide with its numbers checked against the evidence; words only when they do not hold up."""
    if slide.layout not in {"stats", "chart", "table"} or grounded(slide_numbers(slide), known):
        return slide
    if slide.bullets:
        return replace(slide, layout="bullets", stats=(), chart=None, table=None)
    if slide.takeaway:
        return replace(
            slide, layout="bullets", bullets=(slide.takeaway,), stats=(), chart=None, table=None
        )
    return None


def tidy_plan(items: list[dict], middle: int, datasets) -> list[dict]:
    """The outline made sound: no repeated titles, no section at the end, one section at most, a chart when there is data."""
    seen, kept, sections = set(), [], 0
    for item in items:
        title = str(item.get("title", "")).strip().casefold()
        if not title or title in seen:
            continue
        seen.add(title)
        if str(item.get("layout", "")).lower() == "section":
            sections += 1
            if sections > 1 or middle < 5:  # In a short deck it is a slide that says nothing
                continue
        kept.append(item)
    while kept and str(kept[-1].get("layout", "")).lower() == "section":
        kept.pop()
    if datasets and not any(str(i.get("layout", "")).lower() == "chart" for i in kept):
        chart = {
            "layout": "chart",
            "title": datasets[0].title,
            "goal": f"Show {datasets[0].title} over the years",
        }
        kept.insert(min(1, len(kept)), chart)
    while len(kept) > middle:
        drop = next(
            (i for i in reversed(kept) if str(i.get("layout", "")).lower() not in {"chart"}),
            kept[-1],
        )
        kept.remove(drop)
    return kept


def thin_reason(slide: Slide) -> str:
    """Why a slide is too thin to be worth showing (a hint for asking again), or ""."""
    if slide.layout == "bullets" and len(slide.bullets) < 3:
        return "Write 3 to 5 bullets, each a full short point."
    if slide.layout in {"two_column", "compare"} and any(len(c.bullets) < 2 for c in slide.columns):
        return "Write 2 to 4 bullets in each column."
    if slide.layout == "stats" and len(slide.stats) < 2:
        return "Give 2 to 4 stats, each with a value found in the evidence."
    if slide.layout == "steps" and len(slide.steps) < 3:
        return "Give 3 to 5 steps."
    if slide.layout == "table" and slide.table and len(slide.table.rows) < 2:
        return "Give at least 3 rows, using only numbers from the evidence."
    return ""


def demote(slide: Slide) -> Slide:
    """A table with one row is not a table: its content as bullets."""
    if slide.layout == "table" and slide.table and slide.table.rows:
        lines = tuple(
            "; ".join(f"{c}: {v}" for c, v in zip(slide.table.columns, row, strict=False) if v)
            for row in slide.table.rows
        )
        return replace(slide, layout="bullets", bullets=lines, table=None)
    return slide


def numbers_only(slide: Slide) -> Slide:
    """Number cards need numbers: wordy ones are dropped, and with fewer than two left the slide is written."""
    if slide.layout != "stats":
        return slide
    real = tuple(
        (re.sub(r"(\d)\.00(?!\d)", r"\1", v), label)  # A whole number needs no decimals
        for v, label in slide.stats
        if re.search(r"\d", v)
    )
    if len(real) == len(slide.stats):
        return slide if real == slide.stats else replace(slide, stats=real)
    if len(real) >= 2:
        return replace(slide, stats=real)
    lines = tuple(f"{label}: {value}" if label else value for value, label in slide.stats)
    return replace(slide, layout="bullets", bullets=slide.bullets or lines, stats=())


def trend_words(dataset, language: str) -> str:
    """What a series really did, worked out from its numbers instead of asked of the model."""
    values, years = list(dataset.values), list(dataset.labels)

    def at(i: int) -> str:
        value = values[i]
        text = f"{value:,.0f}" if value == int(value) or abs(value) >= 1000 else f"{value:,.2f}"
        return text.rstrip("0").rstrip(".") if "." in text else text

    first, last = 0, len(values) - 1
    top = max(range(len(values)), key=values.__getitem__)
    low = min(range(len(values)), key=values.__getitem__)
    thai = language == "th"
    if values[top] == values[low]:
        shape = "flat"
    elif values[top] > max(values[first], values[last]):
        shape, middle = "peak", top
    elif values[low] < min(values[first], values[last]):
        shape, middle = "dip", low
    else:
        shape = "up" if values[last] > values[first] else "down"
    start, end = f"{years[first]}", f"{years[last]}"
    if shape == "flat":
        return (
            f"คงที่ที่ {at(first)} ตลอดปี {start}–{end}"
            if thai
            else f"Flat at {at(first)} from {start} to {end}"
        )
    if shape in ("up", "down"):
        if thai:
            word = "เพิ่มขึ้น" if shape == "up" else "ลดลง"
            return f"{word}จาก {at(first)} (ปี {start}) เป็น {at(last)} (ปี {end})"
        word = "rose" if shape == "up" else "fell"
        return f"It {word} from {at(first)} in {start} to {at(last)} in {end}"
    if thai:
        turn, then = ("สูงสุด", "ลดลง") if shape == "peak" else ("ต่ำสุด", "เพิ่ม")
        return (
            f"จาก {at(first)} (ปี {start}) {turn} {at(middle)} (ปี {years[middle]}) "
            f"แล้ว{then}เป็น {at(last)} (ปี {end})"
        )
    turn, then = ("peaked at", "fell") if shape == "peak" else ("bottomed at", "rose")
    return (
        f"From {at(first)} in {start} it {turn} {at(middle)} in {years[middle]}, "
        f"then {then} to {at(last)} in {end}"
    )


# -- the run -----------------------------------------------------------------------------------------------


@dataclass
class Result:
    deck: Deck
    notes: list[str] = field(
        default_factory=list
    )  # Things the user should know (no web, numbers removed...)
    searched: bool = False


async def make_deck(
    provider,
    brief: Brief,
    research,
    notify,
    *,
    web_ok: bool,
    user_text="",
    style_note="",
    photos=True,
) -> Result | None:
    """Research, plan and write a whole deck; None when the model could not produce a usable plan."""
    notes: list[str] = []
    language = "Thai" if brief.language == "th" else "English"
    audience = f"Audience and tone: {style_note}" if style_note else ""
    evidence = Evidence()
    if web_ok:
        notify("deck_research", "")
        try:
            data = await ask_json(provider, QUERIES_SYSTEM, f"Topic: {brief.topic}")
        except FairyError:
            data = None  # The topic itself is still searched
        queries = (
            [
                q.strip()
                for q in (data or {}).get("queries", [])
                if isinstance(q, str) and q.strip()
            ][:3]
            if isinstance(data, dict)
            else []
        )
        evidence = await gather(brief.topic, queries, research, notify, want_photos=photos)
        if not evidence.references:
            notes.append("ค้นข้อมูลไม่เจอ จึงใช้ความรู้ของโมเดลเป็นหลัก ควรตรวจข้อเท็จจริงก่อนนำเสนอ")
    else:
        notes.append(
            "ยังไม่ได้ค้นข้อมูลออนไลน์ (ปิดการค้นหาไว้) เนื้อหามาจากความรู้ของโมเดล ควรตรวจข้อเท็จจริงก่อนนำเสนอ"
        )
    known = evidence.numbers_text() + " " + user_text

    notify("deck_plan", "")
    overview = (
        "\n".join(f"[{n}] {r.title}: {r.text[:300]}" for n, r in enumerate(evidence.references, 1))
        or "(none)"
    )
    datasets = "\n".join(
        f"- {d.title} ({d.unit}): "
        + ", ".join(f"{a}={b:,.0f}" for a, b in zip(d.labels, d.values, strict=True))
        for d in evidence.datasets
    )
    middle = max(1, min(MAX_SLIDES, brief.slides) - 2)
    plan = await ask_json(
        provider,
        PLAN_SYSTEM,
        f"Topic: {brief.topic}\nWrite titles in {language}.\n{audience}\nNumber of slides between the title and closing slides: {middle}.\n"
        f"Evidence overview:\n{overview}\n"
        + (f"Data available for charts:\n{datasets}\n" if datasets else ""),
    )
    items = (
        plan.get("slides") if isinstance(plan, dict) else plan if isinstance(plan, list) else None
    )
    if not items:
        return None
    items = tidy_plan([i for i in items if isinstance(i, dict)], middle, evidence.datasets)
    for _ in range(2):  # A small model often plans fewer slides than asked: ask for the rest
        if not items or len(items) >= middle:
            break
        have = "; ".join(str(i.get("title", "")) for i in items)
        try:
            more = await ask_json(
                provider,
                PLAN_SYSTEM,
                f"Topic: {brief.topic}\nWrite titles in {language}.\n{audience}\n"
                f"These slides are already planned: {have}\n"
                f"Number of slides between the title and closing slides: {middle - len(items)}. "
                f"Plan only that many NEW slides about other parts of the topic.\n"
                f"Evidence overview:\n{overview}\n",
            )
        except FairyError:
            break  # What is planned is enough to go on
        added = more.get("slides") if isinstance(more, dict) else more
        added = [i for i in added if isinstance(i, dict)] if isinstance(added, list) else []
        items = tidy_plan([*items, *added], middle, evidence.datasets)
    title = str(plan.get("title") or brief.topic)[:80] if isinstance(plan, dict) else brief.topic
    subtitle = str(plan.get("subtitle") or "")[:110] if isinstance(plan, dict) else ""

    slides: list[Slide] = [Slide("title", title=title, subtitle=subtitle)]
    used: set[int] = set()
    offered: set[int] = set()  # What the slides were written from, for a model that never says which it used
    dataset_pool = list(evidence.datasets)
    lost, unreachable, last_error = 0, 0, None  # Slides the model could not be asked about
    for index, item in enumerate(items, 1):
        notify("deck_write", f"{index}/{len(items)}")
        layout = str(item.get("layout", "bullets")).lower()
        if layout not in SLIDE_SHAPES:
            layout = "bullets"
        goal = str(item.get("goal") or item.get("title") or "")[:200]
        needs = str(item.get("needs") or "none").lower()
        dataset = dataset_pool.pop(0) if layout == "chart" and dataset_pool else None
        if layout == "chart" and dataset is None:
            layout = (
                "bullets"  # A chart needs real numbers; without any the slide is written in words
            )
        if layout == "stats" and needs != "stats" and not evidence.references:
            layout = "bullets"
        brief_text = f"Deck: {title}\nSlide {index} of {len(items)}, layout {layout}. Title idea: {item.get('title', '')}\nGoal: {goal}\n{audience}"
        if dataset is not None:
            brief_text += (
                f"\nThe chart will show this real data (do not repeat the numbers in other words): {dataset.title} ({dataset.unit}): "
                + ", ".join(
                    f"{a}={b:,.0f}" for a, b in zip(dataset.labels, dataset.values, strict=True)
                )
            )
        raw = None
        given = excerpts(evidence, goal + " " + title)
        offered.update(int(n) for n in re.findall(r"^\[(\d+)\] ", given, re.M))
        if unreachable < GIVE_UP_AFTER:
            try:
                raw = await ask_json(
                    provider,
                    SLIDE_SYSTEM.format(shape=SLIDE_SHAPES[layout], language=language),
                    f"{brief_text}\n\nEvidence:\n{given}",
                )
                unreachable = 0
            except FairyError as error:
                unreachable, lost, last_error = unreachable + 1, lost + 1, error
        else:
            lost += 1
        if isinstance(raw, dict):
            raw["layout"] = layout
            if dataset is not None:  # The numbers are the real data; the model wrote only the words
                chart = chart_from_dataset(dataset, "line" if len(dataset.labels) >= 6 else "bar")
                raw["chart"] = {
                    "type": chart.kind,
                    "title": chart.title,
                    "unit": chart.unit,
                    "labels": chart.labels,
                    "series": [{"name": "", "values": chart.series[0][1]}],
                }
            raw.setdefault("title", item.get("title") or "")
            slide = clean_slide(raw)
        else:
            slide = None
        if slide is not None:
            slide = numbers_only(slide)
        if slide is not None and (
            why := thin_reason(slide)
        ):  # One more try, saying what was missing
            try:
                again = await ask_json(
                    provider,
                    SLIDE_SYSTEM.format(shape=SLIDE_SHAPES[layout], language=language),
                    f"{brief_text}\n\nEvidence:\n{given}\n\nYour first attempt was too thin. {why}",
                )
            except FairyError:
                again = None  # The first attempt is kept
            if isinstance(again, dict):
                again["layout"] = layout
                again.setdefault("title", item.get("title") or "")
                if dataset is not None:
                    again["chart"] = raw.get("chart")
                better = clean_slide(again)
                better = numbers_only(better) if better is not None else None
                if better is not None and len(thin_reason(better)) <= len(why):
                    slide = better if not thin_reason(better) else slide
            slide = demote(slide)
        if slide is None:
            slide = clean_slide(
                {
                    "layout": "bullets",
                    "title": item.get("title") or goal,
                    "bullets": [goal] if goal else [],
                }
            )
            if slide is None:
                continue
            notes.append(f"สไลด์ {index + 1}: โมเดลเขียนไม่ได้ จึงใส่หัวข้อไว้ให้แก้เอง")
        if dataset is not None:
            slide = replace(
                slide,
                takeaway=trend_words(dataset, brief.language),
                layout="chart",
                chart=chart_from_dataset(dataset, "line" if len(dataset.labels) >= 6 else "bar"),
                sources=(*slide.sources, 1 + evidence.references.index(dataset.reference)),
            )
        checked = verified(slide, known)
        if checked is None:  # Nothing but unchecked numbers: keep the place, in words
            checked = clean_slide(
                {"layout": "bullets", "title": slide.title, "bullets": [goal or slide.title]}
            )
            if checked is None:
                continue
        if checked.layout != slide.layout:
            notes.append(f"สไลด์ {index + 1}: ตัวเลขไม่ตรงกับข้อมูลที่ค้นเจอ จึงเปลี่ยนเป็นข้อความ")
        slide = checked
        valid = tuple(n for n in slide.sources if 0 < n <= len(evidence.references))
        used.update(valid)
        slides.append(replace(slide, sources=valid))
    if len(slides) < MIN_SLIDES - 1:
        return None
    if items and lost == len(items):
        raise last_error  # Nothing was written: a deck of bare titles helps nobody
    if unreachable >= GIVE_UP_AFTER:
        notes.append("ติดต่อโมเดลไม่ได้หลายครั้ง จึงหยุดเรียกโมเดล สไลด์ที่เหลือมีแค่หัวข้อให้แก้เอง")
    if len(slides) + 1 < min(brief.slides, MAX_SLIDES):
        notes.append(f"โมเดลวางแผนได้ไม่ครบ ได้ {len(slides) + 1} จาก {brief.slides} สไลด์")
    slides.append(
        Slide(
            "closing",
            title="ขอบคุณค่ะ" if brief.language == "th" else "Thank you",
            subtitle="ถามตอบ" if brief.language == "th" else "Questions?",
        )
    )

    pictures = list(evidence.photos)
    for position, slide in enumerate(slides):
        if (
            pictures
            and slide.layout in {"title", "bullets"}
            and (position == 0 or slide.layout == "bullets")
        ):
            photo = pictures.pop(0)
            slides[position] = replace(slide, image=photo.data, credit=photo.credit)
            used.add(1 + evidence.references.index(photo.reference))
    chosen = sorted(used) or sorted(offered)[:5]
    sources = tuple(
        (
            evidence.references[n - 1].title,
            evidence.references[n - 1].url,
            evidence.references[n - 1].license,
        )
        for n in chosen
        if n - 1 < len(evidence.references)
    )
    deck = Deck(title, brief.theme, brief.language, tuple(slides), sources)
    return Result(deck, notes, searched=bool(evidence.references))


# -- changing a deck that exists ---------------------------------------------------------------------------

REVISE_SYSTEM = """You edit a presentation. You get the deck as JSON and an instruction. Reply with the COMPLETE edited deck as JSON in the same shape and nothing else.
Keep what the instruction does not touch exactly as it is. Do not invent facts or numbers; keep any numbers as they are. Keep each slide short enough for a slide. Layouts allowed: title, section, bullets, two_column, compare, stats, chart, table, steps, quote, closing."""


async def revise_deck(
    provider, deck: Deck, instruction: str, notify
) -> tuple[Deck | None, list[str]]:
    """The deck changed as asked. A new theme is applied directly; other changes are made by the model."""
    notes: list[str] = []
    theme = pick_theme(instruction)
    changed = (
        replace(deck, theme=theme)
        if theme
        and theme != deck.theme
        and re.search(r"ธีม|สี|แนว|สไตล์|theme|style|colou?r", instruction, re.I)
        else deck
    )
    structural = re.search(
        r"สไลด์|หน้า|เพิ่ม|ลบ|สั้น|ยาว|แก้|ปรับ|slide|add|remove|shorten|edit", instruction, re.I
    )
    if changed is not deck and not structural:
        return changed, notes
    notify("deck_write", "")
    raw = await ask_json(
        provider,
        REVISE_SYSTEM,
        f"Instruction: {instruction}\n\nDeck JSON:\n{json.dumps(to_json(changed), ensure_ascii=False)}",
        limit=16000,
    )
    if not isinstance(raw, dict):
        return (changed if changed is not deck else None), ["โมเดลแก้ให้ไม่ได้ ลองสั่งใหม่แบบสั้นลงได้ไหมคะ"]
    brief = Brief(changed.title, theme=changed.theme, language=changed.language)
    edited = deck_from(raw, brief, changed.sources)
    if edited is None:
        return (changed if changed is not deck else None), [
            "โมเดลตอบกลับมาในรูปแบบที่ใช้ไม่ได้ จึงยังไม่ได้แก้"
        ]
    old_pictures = {(s.layout, s.title): s for s in changed.slides if s.image}
    slides = tuple(
        replace(s, image=old.image, credit=old.credit)
        if (old := old_pictures.get((s.layout, s.title)))
        else s
        for s in edited.slides
    )
    return replace(edited, slides=slides, theme=changed.theme, language=changed.language), notes


__all__ = [
    "Reference",
    "Result",
    "brief_of",
    "make_deck",
    "revise_deck",
    "wants_deck",
    "wants_revision",
    "question_for_topic",
]
