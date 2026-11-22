"""What a presentation is, before it is drawn: slides with checked content, themes, and the request's brief.

The model only ever proposes content as JSON. Everything here limits and cleans it (lengths, counts, which
layouts exist) so that a careless model cannot produce an unreadable slide, and so that the same checked deck
can be drawn as a preview and written as a .pptx file.
"""

import json
import re
from dataclasses import dataclass, field, replace

from .charts import Chart, ChartError, clean, parse_chart

MAX_SLIDES = 20
MIN_SLIDES = 3
DEFAULT_SLIDES = 8
LAYOUTS = (
    "title", "section", "bullets", "two_column", "compare", "stats",
    "chart", "table", "quote", "steps", "closing", "sources",
)  # fmt: skip


@dataclass(frozen=True)
class Theme:
    key: str
    label: str
    dark: bool
    background: str
    background2: str  # The other end of the background gradient
    surface: str  # Cards and table bands
    text: str
    muted: str
    accent: str
    accent2: str
    line: str
    on_accent: str  # Text on an accent-coloured shape


THEMES = {
    t.key: t
    for t in (
        Theme(
            "aurora",
            "ออโรรา (มืด เทคโนโลยี)",
            True,
            "#0B1022",
            "#1B1747",
            "#172041",
            "#EEF3FF",
            "#9AA6C4",
            "#62E6FF",
            "#A68BFA",
            "#2B3763",
            "#04131A",
        ),
        Theme(
            "clean",
            "คลีน (ขาว เรียบ)",
            False,
            "#FFFFFF",
            "#F1F5FB",
            "#EEF3FA",
            "#14213D",
            "#5B6B88",
            "#1F6FEB",
            "#7C5CFA",
            "#D5DDEC",
            "#FFFFFF",
        ),
        Theme(
            "corporate",
            "ทางการ (น้ำเงิน ทอง)",
            False,
            "#F7F8FB",
            "#E9EDF5",
            "#E3E8F2",
            "#13264B",
            "#55637F",
            "#1B3A6B",
            "#C9972B",
            "#CBD3E3",
            "#FFFFFF",
        ),
        Theme(
            "sunset",
            "ซันเซ็ต (อบอุ่น)",
            True,
            "#2A1030",
            "#4B1D3F",
            "#3B1A45",
            "#FFF3EC",
            "#E3B9C6",
            "#FF9A62",
            "#FF5D8F",
            "#6A2D57",
            "#2B0F1A",
        ),
        Theme(
            "forest",
            "ฟอเรสต์ (ธรรมชาติ)",
            False,
            "#F4F8F1",
            "#E1EEDC",
            "#E3EFDD",
            "#1F3A2B",
            "#5E7566",
            "#2E8B57",
            "#D98E2B",
            "#C3D7BE",
            "#FFFFFF",
        ),
        Theme(
            "mono",
            "โมโน (ขาวดำ มินิมอล)",
            False,
            "#FAFAFA",
            "#EDEDED",
            "#EFEFEF",
            "#111111",
            "#6B6B6B",
            "#111111",
            "#E5484D",
            "#D6D6D6",
            "#FFFFFF",
        ),
        Theme(
            "candy",
            "แคนดี้ (สดใส สร้างสรรค์)",
            False,
            "#FFF8F0",
            "#FFE9F3",
            "#FFE3EE",
            "#2B2145",
            "#7A6F94",
            "#FF6FA5",
            "#5B8DEF",
            "#F3CFE0",
            "#FFFFFF",
        ),
    )
}
DEFAULT_THEME = "clean"

STYLE_WORDS = {
    "corporate": r"ทางการ|บริษัท|ผู้บริหาร|ธุรกิจ|องค์กร|นักลงทุน|corporate|business|formal|executive",
    "mono": r"มินิมอล|เรียบ ?ๆ|ขาวดำ|เรียบหรู|minimal|monochrome|editorial",
    "candy": r"สนุก|เด็ก|น่ารัก|สร้างสรรค์|สดใส|พาสเทล|playful|kids|cute|colorful|colourful|creative",
    "forest": r"ธรรมชาติ|สีเขียว|เกษตร|nature|green theme|eco-?friendly",
    "sunset": r"อบอุ่น|ซันเซ็ต|โทนส้ม|warm|sunset",
    "aurora": r"ไฮเทค|ล้ำสมัย|สตาร์ทอัพ|โทนมืด|ธีมมืด|dark|futuristic|startup|high-?tech",
    "clean": r"สะอาด|ขาว|คลีน|clean|light|white",
}
STYLE_RULES = {key: re.compile(pattern, re.I) for key, pattern in STYLE_WORDS.items()}
COUNT = re.compile(r"(?<!\d)(\d{1,3})\s*(?:หน้า|สไลด์|slides?|pages?)", re.I)
NUMBER_WORDS = {"สาม": 3, "สี่": 4, "ห้า": 5, "หก": 6, "เจ็ด": 7, "แปด": 8, "เก้า": 9, "สิบ": 10}
COUNT_WORD = re.compile(r"(" + "|".join(NUMBER_WORDS) + r")\s*(?:หน้า|สไลด์)")
ENGLISH_WORDS = re.compile(
    r"in english|เป็นภาษาอังกฤษ|ภาษาอังกฤษ|english (?:slides|deck|presentation)", re.I
)


@dataclass(frozen=True)
class Brief:
    """What the user asked for, with the defaults filled in."""

    topic: str
    slides: int = DEFAULT_SLIDES
    theme: str = DEFAULT_THEME
    language: str = "th"
    audience: str = ""
    styled: bool = False  # Whether the user named a style (else it is a default the reply mentions)


def pick_theme(text: str) -> str | None:
    for key, rule in STYLE_RULES.items():
        if rule.search(text or ""):
            return key
    return None


def pick_count(text: str) -> int | None:
    found = COUNT.search(text or "")
    if found:
        return max(MIN_SLIDES, min(MAX_SLIDES, int(found.group(1))))
    word = COUNT_WORD.search(text or "")
    return max(MIN_SLIDES, NUMBER_WORDS[word.group(1)]) if word else None


@dataclass(frozen=True)
class Table:
    columns: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class Column:
    heading: str
    bullets: tuple[str, ...]


@dataclass(frozen=True)
class Slide:
    layout: str
    title: str = ""
    subtitle: str = ""
    bullets: tuple[str, ...] = ()
    columns: tuple[Column, ...] = ()
    stats: tuple[tuple[str, str], ...] = ()  # (big value, label)
    steps: tuple[tuple[str, str], ...] = ()  # (heading, text)
    chart: Chart | None = None
    table: Table | None = None
    takeaway: str = ""
    quote: str = ""
    by: str = ""
    notes: str = ""
    image: bytes | None = field(default=None, compare=False)
    credit: str = ""  # Who made the picture and under which licence
    sources: tuple[int, ...] = ()  # Numbers of the sources this slide used


@dataclass(frozen=True)
class Deck:
    title: str
    theme: str
    language: str
    slides: tuple[Slide, ...]
    sources: tuple[tuple[str, str, str], ...] = ()  # (title, url, licence or note)

    def theme_data(self) -> Theme:
        return THEMES.get(self.theme, THEMES[DEFAULT_THEME])


# -- cleaning what a model wrote ---------------------------------------------------------------------------


def text_of(value, limit) -> str:
    return clean(value if isinstance(value, str | int | float) else "", limit)


def strings(value, count, limit) -> tuple[str, ...]:
    if isinstance(value, str):
        value = [part for part in re.split(r"\n+|[•·]", value) if part.strip()]
    if not isinstance(value, list):
        return ()
    found = []
    for item in value:
        if isinstance(item, dict):
            item = item.get("text") or item.get("point") or item.get("title") or ""
        text = re.sub(r"^\s*(?:\d+\s*[.)]|[-*•])\s*", "", text_of(item, limit + 20)).strip()
        if text:
            found.append(clean(text, limit))
    return tuple(found[:count])


def column_of(raw) -> Column | None:
    if not isinstance(raw, dict):
        return None
    heading = text_of(raw.get("heading") or raw.get("title"), 40)
    bullets = strings(raw.get("bullets") or raw.get("points"), 4, 90)
    return Column(heading, bullets) if heading or bullets else None


def table_of(raw) -> Table | None:
    if not isinstance(raw, dict):
        return None
    columns = (
        tuple(text_of(c, 28) for c in raw.get("columns", [])[:5])
        if isinstance(raw.get("columns"), list)
        else ()
    )
    rows = []
    for row in raw.get("rows", [])[:7] if isinstance(raw.get("rows"), list) else ():
        if isinstance(row, list) and row:
            cells = tuple(text_of(c, 34) for c in row[: len(columns) or 5])
            rows.append(cells + ("",) * (len(columns) - len(cells)))
    return Table(columns, tuple(rows)) if len(columns) >= 2 and rows else None


def chart_of(raw) -> Chart | None:
    if not isinstance(raw, dict):
        return None
    try:
        return parse_chart(json.dumps(raw, ensure_ascii=False))
    except (ChartError, ValueError, TypeError):
        return None


def stat_pairs(raw) -> tuple[tuple[str, str], ...]:
    found = []
    for item in raw if isinstance(raw, list) else ():
        if isinstance(item, dict):
            value, label = (
                text_of(item.get("value"), 22),
                text_of(item.get("label") or item.get("text"), 46),
            )
            if value and label:
                found.append((value, label))
    return tuple(found[:4])


def step_pairs(raw) -> tuple[tuple[str, str], ...]:
    found = []
    for item in raw if isinstance(raw, list) else ():
        if isinstance(item, dict):
            head, body = (
                text_of(item.get("title") or item.get("heading"), 30),
                text_of(item.get("text") or item.get("detail"), 80),
            )
        else:
            head, body = text_of(item, 30), ""
        if head:
            found.append((head, body))
    return tuple(found[:6])


def clean_slide(raw) -> Slide | None:
    """One slide from a model's JSON, or None when there is nothing usable in it."""
    if not isinstance(raw, dict):
        return None
    layout = str(raw.get("layout", "")).strip().lower().replace("-", "_")
    layout = {
        "bullet": "bullets",
        "list": "bullets",
        "columns": "two_column",
        "vs": "compare",
        "numbers": "stats",
        "timeline": "steps",
        "process": "steps",
        "thanks": "closing",
        "end": "closing",
        "cover": "title",
        "intro": "title",
    }.get(layout, layout)
    if layout not in LAYOUTS or layout == "sources":
        layout = ""
    title = text_of(raw.get("title"), 70)
    slide = Slide(
        layout or "bullets",
        title=title,
        subtitle=text_of(raw.get("subtitle"), 110),
        bullets=strings(raw.get("bullets") or raw.get("points"), 6, 120),
        columns=tuple(c for c in (column_of(raw.get("left")), column_of(raw.get("right"))) if c),
        stats=stat_pairs(raw.get("stats")),
        steps=step_pairs(raw.get("steps")),
        chart=chart_of(raw.get("chart")),
        table=table_of(raw.get("table")),
        takeaway=text_of(raw.get("takeaway"), 130),
        quote=text_of(raw.get("quote"), 220),
        by=text_of(raw.get("by") or raw.get("author"), 60),
        notes=text_of(raw.get("notes"), 700),
        sources=tuple(n for n in (raw.get("sources") or []) if isinstance(n, int) and 0 < n < 50)[
            :4
        ]
        if isinstance(raw.get("sources"), list)
        else (),
    )
    return fix_layout(slide)


def fix_layout(slide: Slide) -> Slide | None:
    """Make the layout match the content that is really there (a model often mislabels)."""
    kind = slide.layout
    if kind in {"two_column", "compare"} and len(slide.columns) < 2:
        kind = "bullets" if slide.bullets else ""
    if kind == "stats" and not slide.stats:
        kind = "bullets" if slide.bullets else ""
    if kind == "steps" and len(slide.steps) < 2:
        kind = "bullets" if slide.bullets else ""
    if kind == "chart" and slide.chart is None:
        kind = "bullets" if slide.bullets else ""
    if kind == "table" and slide.table is None:
        kind = "bullets" if slide.bullets else ""
    if kind == "quote" and not slide.quote:
        kind = "bullets" if slide.bullets else ""
    if kind == "bullets" and not slide.bullets:
        if slide.columns:
            kind = "two_column"
        elif slide.stats:
            kind = "stats"
        elif slide.steps:
            kind = "steps"
        elif slide.chart:
            kind = "chart"
        elif slide.table:
            kind = "table"
        elif slide.quote:
            kind = "quote"
        elif slide.title and slide.subtitle:
            kind = "section"
        else:
            return None
    if kind in {"title", "section", "closing"} and not slide.title:
        return None
    if not kind:
        return None
    return replace(slide, layout=kind)


def deck_from(raw, brief: Brief, sources=()) -> Deck | None:
    """A whole deck from a model's JSON: a title slide first, a closing slide last, all slides checked."""
    if isinstance(raw, list):
        raw = {"slides": raw}
    if not isinstance(raw, dict) or not isinstance(raw.get("slides"), list):
        return None
    slides = [s for s in (clean_slide(item) for item in raw["slides"][: MAX_SLIDES + 2]) if s]
    title = text_of(raw.get("title"), 80) or brief.topic[:80]
    if not slides:
        return None
    if slides[0].layout != "title":
        slides.insert(0, Slide("title", title=title, subtitle=text_of(raw.get("subtitle"), 110)))
    if slides[-1].layout != "closing" and len(slides) < MAX_SLIDES:
        slides.append(
            Slide(
                "closing",
                title="ขอบคุณค่ะ" if brief.language == "th" else "Thank you",
                subtitle="ถามตอบ" if brief.language == "th" else "Questions?",
            )
        )
    if len(slides) < MIN_SLIDES:
        return None
    return Deck(title, brief.theme, brief.language, tuple(slides[:MAX_SLIDES]), tuple(sources))


def to_json(deck: Deck) -> dict:
    """The deck as plain data (without pictures), to be saved and edited later."""

    def slide(s: Slide) -> dict:
        data = {
            "layout": s.layout,
            "title": s.title,
            "subtitle": s.subtitle,
            "bullets": list(s.bullets),
            "takeaway": s.takeaway,
            "quote": s.quote,
            "by": s.by,
            "notes": s.notes,
            "sources": list(s.sources),
        }
        if len(s.columns) >= 1:
            data["left"] = {"heading": s.columns[0].heading, "bullets": list(s.columns[0].bullets)}
        if len(s.columns) >= 2:
            data["right"] = {"heading": s.columns[1].heading, "bullets": list(s.columns[1].bullets)}
        if s.stats:
            data["stats"] = [{"value": v, "label": label} for v, label in s.stats]
        if s.steps:
            data["steps"] = [{"title": a, "text": b} for a, b in s.steps]
        if s.chart:
            data["chart"] = {
                "type": s.chart.kind,
                "title": s.chart.title,
                "unit": s.chart.unit,
                "labels": s.chart.labels,
                "series": [{"name": n, "values": v} for n, v in s.chart.series],
            }
        if s.table:
            data["table"] = {
                "columns": list(s.table.columns),
                "rows": [list(r) for r in s.table.rows],
            }
        return {k: v for k, v in data.items() if v not in ("", [], None)}

    return {
        "title": deck.title,
        "theme": deck.theme,
        "language": deck.language,
        "slides": [slide(s) for s in deck.slides],
        "sources": [list(s) for s in deck.sources],
    }


def from_json(data: dict) -> Deck | None:
    brief = Brief(
        text_of(data.get("title"), 80),
        theme=data.get("theme") if data.get("theme") in THEMES else DEFAULT_THEME,
        language=data.get("language") or "th",
    )
    deck = deck_from(
        data,
        brief,
        [tuple(s) for s in data.get("sources", []) if isinstance(s, list) and len(s) == 3],
    )
    return replace(deck, title=text_of(data.get("title"), 80) or deck.title) if deck else None
