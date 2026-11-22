"""Turns a checked deck into scenes: lists of plain shapes at fixed positions on a 1280 x 720 slide.

A scene is neither a picture nor a file; it is the design. `deck_preview` draws it with QPainter (what the
user sees in the chat) and `deck_pptx` writes the same shapes into a .pptx, so the preview and the file agree.
Text sizes are chosen here by measuring the text, so nothing is left to overflow its box.
"""

from dataclasses import dataclass, field
from urllib.parse import unquote

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QFont, QFontMetricsF

from .deck_model import Deck, Slide, Theme
from .thai_text import word_breaks

WIDTH, HEIGHT = 1280, 720
MARGIN = 72
FONT = "Leelawadee UI"
FALLBACKS = ["IBM Plex Sans Thai", "Segoe UI"]
SAFETY = 1.07  # Other programs wrap and space text a little differently from Qt


@dataclass(frozen=True)
class Shape:
    kind: str  # "rect", "round" or "ellipse"
    x: float
    y: float
    w: float
    h: float
    fill: str
    alpha: float = 1.0
    line: str = ""
    radius: float = 0.0


@dataclass(frozen=True)
class Para:
    text: str
    size: float  # In slide pixels (a pixel is 0.75 point)
    color: str
    bold: bool = False
    italic: bool = False
    align: str = "left"
    after: float = 0.0  # Space below, in pixels


@dataclass(frozen=True)
class Text:
    x: float
    y: float
    w: float
    h: float
    paras: tuple[Para, ...]
    anchor: str = "top"  # "top", "middle" or "bottom"


@dataclass(frozen=True)
class Picture:
    x: float
    y: float
    w: float
    h: float
    data: bytes = field(repr=False)


@dataclass(frozen=True)
class ChartBox:
    x: float
    y: float
    w: float
    h: float
    chart: object


@dataclass(frozen=True)
class TableBox:
    x: float
    y: float
    w: float
    h: float
    columns: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    size: float = 20


@dataclass
class Scene:
    background: tuple[str, str]
    items: list = field(default_factory=list)
    notes: str = ""


# -- measuring ---------------------------------------------------------------------------------------------


def font_for(size: float, bold=False, italic=False) -> QFont:
    font = QFont()
    font.setFamilies([FONT, *FALLBACKS])
    font.setPixelSize(max(1, round(size)))
    font.setBold(bold)
    font.setItalic(italic)
    return font


def text_height(text: str, size: float, width: float, bold=False) -> float:
    """How tall the text is when wrapped to `width`, with a margin for other programs' differences."""
    if not text:
        return 0.0
    # Qt wraps Thai only at the invisible word breaks that `word_breaks` adds
    box = QFontMetricsF(font_for(size, bold)).boundingRect(
        QRectF(0, 0, max(width, 1), 100_000), int(Qt.TextFlag.TextWordWrap), word_breaks(text)
    )
    return box.height() * SAFETY


def fit(text: str, width: float, height: float, top: float, bottom: float, bold=False) -> float:
    """The largest size between `bottom` and `top` at which the text fits the box."""
    size = top
    while size > bottom and text_height(text, size, width, bold) > height:
        size -= 2
    return max(size, bottom)


def fit_list(items, width: float, height: float, top: float, bottom: float, gap: float, indent=0.0):
    """One size for a list of items so that all of them fit, and the items (cut if even the smallest does not fit)."""
    items = list(items)
    size = top
    while True:
        used = sum(text_height(t, size, width - indent) for t in items) + gap * max(
            0, len(items) - 1
        )
        if used <= height or size <= bottom:
            break
        size -= 2
    while (
        len(items) > 1
        and sum(text_height(t, size, width - indent) for t in items) + gap * (len(items) - 1)
        > height
    ):
        items.pop()
    return size, items


# -- common pieces -----------------------------------------------------------------------------------------


def title_text(theme: Theme, text: str, x=MARGIN, y=48, w=WIDTH - 2 * MARGIN, h=104) -> Text:
    size = fit(text, w, h, 46, 28, bold=True)
    return Text(x, y, w, h, (Para(text, size, theme.text, bold=True),), anchor="middle")


def decorate(scene: Scene, theme: Theme, strong: bool) -> None:
    """Soft shapes in the corners; stronger on the title and closing slides."""
    if strong:
        scene.items.append(
            Shape("ellipse", 820, -260, 760, 760, theme.accent, 0.16 if theme.dark else 0.12)
        )
        scene.items.append(
            Shape("ellipse", 1010, 330, 460, 460, theme.accent2, 0.18 if theme.dark else 0.14)
        )
        scene.items.append(Shape("ellipse", -170, 470, 420, 420, theme.accent2, 0.10))
    else:
        scene.items.append(Shape("ellipse", 1090, -150, 330, 330, theme.accent, 0.12))
        scene.items.append(Shape("rect", 0, 0, 12, HEIGHT, theme.accent))


def footer(scene: Scene, theme: Theme, deck: Deck, number: int) -> None:
    scene.items.append(
        Text(MARGIN, 676, 700, 30, (Para(deck.title, 14, theme.muted),), anchor="middle")
    )
    scene.items.append(
        Text(
            WIDTH - MARGIN - 80,
            676,
            80,
            30,
            (Para(str(number), 14, theme.muted, align="right"),),
            anchor="middle",
        )
    )


def picture_panel(scene: Scene, slide: Slide, theme: Theme, x, y, w, h) -> None:
    if slide.image:
        scene.items.append(Picture(x, y, w, h, slide.image))
        if slide.credit:
            scene.items.append(Text(x, y + h + 2, w, 22, (Para(slide.credit, 11, theme.muted),)))


def card(scene: Scene, theme: Theme, x, y, w, h) -> None:
    scene.items.append(Shape("round", x, y, w, h, theme.surface, 1.0, theme.line, 18))


# -- the layouts -------------------------------------------------------------------------------------------


def lay_title(slide, deck, theme, number):
    scene = Scene((theme.background, theme.background2))
    decorate(scene, theme, True)
    wide = 640 if slide.image else 900
    if slide.image:
        scene.items.append(Picture(700, 0, WIDTH - 700, HEIGHT, slide.image))
        if slide.credit:
            scene.items.append(Text(704, 696, 560, 20, (Para(slide.credit, 11, "#FFFFFF"),)))
    scene.items.append(Shape("round", MARGIN, 168, 88, 10, theme.accent, 1.0, "", 5))
    size = fit(slide.title, wide, 230, 64, 34, bold=True)
    scene.items.append(
        Text(
            MARGIN,
            190,
            wide,
            240,
            (Para(slide.title, size, theme.text, bold=True),),
            anchor="middle",
        )
    )
    if slide.subtitle:
        sub = fit(slide.subtitle, wide, 110, 28, 18)
        scene.items.append(Text(MARGIN, 446, wide, 120, (Para(slide.subtitle, sub, theme.muted),)))
    return scene


def lay_section(slide, deck, theme, number):
    count = 1 + sum(1 for earlier in deck.slides[: number - 1] if earlier.layout == "section")
    scene = Scene((theme.background2, theme.background))
    decorate(scene, theme, True)
    scene.items.append(
        Text(
            MARGIN,
            150,
            400,
            260,
            (Para(f"{count:02d}", 190, theme.accent, bold=True),),
            anchor="middle",
        )
    )
    scene.items.append(
        Text(
            470,
            200,
            740,
            190,
            (Para(slide.title, fit(slide.title, 740, 190, 52, 30, True), theme.text, bold=True),),
            anchor="middle",
        )
    )
    if slide.subtitle:
        scene.items.append(
            Text(
                470,
                400,
                740,
                110,
                (Para(slide.subtitle, fit(slide.subtitle, 740, 110, 26, 18), theme.muted),),
            )
        )
    return scene


def lay_bullets(slide, deck, theme, number):
    scene = Scene((theme.background, theme.background2))
    decorate(scene, theme, False)
    scene.items.append(title_text(theme, slide.title))
    wide = 650 if slide.image else WIDTH - 2 * MARGIN
    gap = 30
    size, items = fit_list(slide.bullets, wide - 40, 460, 38, 20, gap)
    total = sum(text_height(t, size, wide - 40) for t in items) + gap * (len(items) - 1)
    y = 170 + max(0, (480 - total) / 2 - 10)
    for text in items:
        h = text_height(text, size, wide - 40)
        scene.items.append(Shape("ellipse", MARGIN + 2, y + size * 0.55, 16, 16, theme.accent))
        scene.items.append(Text(MARGIN + 40, y, wide - 40, h + 4, (Para(text, size, theme.text),)))
        y += h + gap
    picture_panel(scene, slide, theme, 780, 184, 428, 420)
    return scene


def lay_columns(slide, deck, theme, number, versus=False):
    scene = Scene((theme.background, theme.background2))
    decorate(scene, theme, False)
    scene.items.append(title_text(theme, slide.title))
    w, gap = 548, 40
    size = min(fit_list(c.bullets, w - 88, 320, 28, 17, 18)[0] for c in slide.columns[:2])
    need = max(
        sum(text_height(t, size, w - 88) for t in c.bullets) + 18 * max(0, len(c.bullets) - 1)
        for c in slide.columns[:2]
    )
    height = min(470, max(300, need + 150))
    top = 170 + (480 - height) / 2
    for index, column in enumerate(slide.columns[:2]):
        x = MARGIN + index * (w + gap)
        card(scene, theme, x, top, w, height)
        tone = theme.accent if index == 0 else theme.accent2
        scene.items.append(Shape("round", x + 24, top + 24, 64, 8, tone, 1.0, "", 4))
        scene.items.append(
            Text(
                x + 24,
                top + 40,
                w - 48,
                60,
                (
                    Para(
                        column.heading,
                        fit(column.heading, w - 48, 60, 34, 20, True),
                        tone,
                        bold=True,
                    ),
                ),
                anchor="middle",
            )
        )
        y = top + 118
        for text in column.bullets:
            h = text_height(text, size, w - 88)
            scene.items.append(Shape("ellipse", x + 26, y + size * 0.55, 12, 12, tone))
            scene.items.append(Text(x + 50, y, w - 88, h + 4, (Para(text, size, theme.text),)))
            y += h + 18
    if versus:
        scene.items.append(
            Shape(
                "ellipse", WIDTH / 2 - 34, 410 - 34, 68, 68, theme.accent2, 1.0, theme.background, 0
            )
        )
        scene.items.append(
            Text(
                WIDTH / 2 - 34,
                410 - 34,
                68,
                68,
                (Para("VS", 24, theme.on_accent, bold=True, align="center"),),
                anchor="middle",
            )
        )
    return scene


def lay_stats(slide, deck, theme, number):
    scene = Scene((theme.background, theme.background2))
    decorate(scene, theme, False)
    scene.items.append(title_text(theme, slide.title))
    count = len(slide.stats)
    gap = 28
    w = (WIDTH - 2 * MARGIN - gap * (count - 1)) / count
    for index, (value, label) in enumerate(slide.stats):
        x = MARGIN + index * (w + gap)
        card(scene, theme, x, 200, w, 360)
        tone = (theme.accent, theme.accent2)[index % 2]
        size = fit(value, w - 40, 120, 76, 34, True)
        scene.items.append(
            Text(
                x + 20,
                236,
                w - 40,
                130,
                (Para(value, size, tone, bold=True, align="center"),),
                anchor="middle",
            )
        )
        scene.items.append(Shape("round", x + w / 2 - 28, 384, 56, 6, tone, 1.0, "", 3))
        scene.items.append(
            Text(
                x + 24,
                410,
                w - 48,
                130,
                (Para(label, fit(label, w - 48, 130, 24, 16), theme.text, align="center"),),
            )
        )
    return scene


def lay_chart(slide, deck, theme, number):
    scene = Scene((theme.background, theme.background2))
    decorate(scene, theme, False)
    scene.items.append(title_text(theme, slide.title))
    if slide.takeaway:
        scene.items.append(ChartBox(MARGIN, 170, 800, 470, slide.chart))
        card(scene, theme, 900, 170, 308, 470)
        scene.items.append(Shape("round", 924, 200, 56, 8, theme.accent, 1.0, "", 4))
        size = fit(slide.takeaway, 260, 380, 28, 18, True)
        scene.items.append(
            Text(924, 224, 260, 396, (Para(slide.takeaway, size, theme.text, bold=True),))
        )
    else:
        scene.items.append(ChartBox(MARGIN, 170, WIDTH - 2 * MARGIN, 470, slide.chart))
    return scene


def lay_table(slide, deck, theme, number):
    scene = Scene((theme.background, theme.background2))
    decorate(scene, theme, False)
    scene.items.append(title_text(theme, slide.title))
    table = slide.table
    rows = len(table.rows) + 1
    size = 28 if rows <= 4 else 24 if rows <= 6 else 21
    height = rows * size * 2.4
    scene.items.append(
        TableBox(
            MARGIN,
            170 + max(0, (480 - height) / 2),
            WIDTH - 2 * MARGIN,
            height,
            table.columns,
            table.rows,
            size,
        )
    )
    return scene


def lay_quote(slide, deck, theme, number):
    scene = Scene((theme.background2, theme.background))
    decorate(scene, theme, True)
    scene.items.append(Text(MARGIN + 20, 90, 200, 220, (Para("“", 200, theme.accent, bold=True),)))
    size = fit(slide.quote, 980, 300, 44, 24)
    scene.items.append(
        Text(
            150, 200, 980, 320, (Para(slide.quote, size, theme.text, italic=True),), anchor="middle"
        )
    )
    if slide.by:
        scene.items.append(Text(150, 540, 980, 50, (Para("— " + slide.by, 24, theme.accent),)))
    return scene


def lay_steps(slide, deck, theme, number):
    scene = Scene((theme.background, theme.background2))
    decorate(scene, theme, False)
    scene.items.append(title_text(theme, slide.title))
    steps = slide.steps
    per_row = 3 if len(steps) > 4 else len(steps)
    rows = -(-len(steps) // per_row)
    gap = 26
    w = (WIDTH - 2 * MARGIN - gap * (per_row - 1)) / per_row
    h = 220 if rows == 2 else 300
    first = 170 + (480 - (rows * h + (rows - 1) * gap)) / 2
    for index, (head, body) in enumerate(steps):
        x = MARGIN + (index % per_row) * (w + gap)
        y = first + (index // per_row) * (h + gap)
        card(scene, theme, x, y, w, h)
        tone = (theme.accent, theme.accent2)[index % 2]
        scene.items.append(Shape("ellipse", x + 22, y + 20, 48, 48, tone))
        scene.items.append(
            Text(
                x + 22,
                y + 20,
                48,
                48,
                (Para(str(index + 1), 24, theme.on_accent, bold=True, align="center"),),
                anchor="middle",
            )
        )
        scene.items.append(
            Text(
                x + 84,
                y + 16,
                w - 104,
                56,
                (Para(head, fit(head, w - 104, 56, 26, 16, True), theme.text, bold=True),),
                anchor="middle",
            )
        )
        if body:
            room = h - 100
            scene.items.append(
                Text(
                    x + 22,
                    y + 90,
                    w - 44,
                    room,
                    (Para(body, fit(body, w - 44, room, 26, 15), theme.muted),),
                )
            )
    return scene


def lay_closing(slide, deck, theme, number):
    scene = Scene((theme.background2, theme.background))
    decorate(scene, theme, True)
    scene.items.append(
        Text(
            MARGIN,
            220,
            WIDTH - 2 * MARGIN,
            190,
            (
                Para(
                    slide.title,
                    fit(slide.title, 1100, 190, 72, 36, True),
                    theme.text,
                    bold=True,
                    align="center",
                ),
            ),
            anchor="middle",
        )
    )
    scene.items.append(Shape("round", WIDTH / 2 - 44, 430, 88, 10, theme.accent, 1.0, "", 5))
    if slide.subtitle:
        scene.items.append(
            Text(
                MARGIN,
                460,
                WIDTH - 2 * MARGIN,
                100,
                (
                    Para(
                        slide.subtitle,
                        fit(slide.subtitle, 1100, 100, 30, 18),
                        theme.muted,
                        align="center",
                    ),
                ),
            )
        )
    return scene


def lay_sources(slide, deck, theme, number):
    scene = Scene((theme.background, theme.background2))
    decorate(scene, theme, False)
    scene.items.append(title_text(theme, slide.title))
    rows = deck.sources
    size = 20 if len(rows) <= 5 else 16
    y = 176
    for index, (title, url, note) in enumerate(rows[:9], 1):
        line = f"{index}. {title}" + (f" — {note}" if note else "")
        h = min(text_height(line, size, 1100), 60)
        scene.items.append(
            Text(MARGIN, y, WIDTH - 2 * MARGIN, h + 2, (Para(line, size, theme.text),))
        )
        scene.items.append(
            Text(
                MARGIN + 24,
                y + h,
                WIDTH - 2 * MARGIN - 24,
                24,
                (Para(unquote(url)[:100], 13, theme.accent),),
            )
        )
        y += h + 34
    return scene


LAYOUT_FUNCTIONS = {
    "title": lay_title,
    "section": lay_section,
    "bullets": lay_bullets,
    "two_column": lay_columns,
    "compare": lambda slide, deck, theme, number: lay_columns(slide, deck, theme, number, True),
    "stats": lay_stats,
    "chart": lay_chart,
    "table": lay_table,
    "quote": lay_quote,
    "steps": lay_steps,
    "closing": lay_closing,
    "sources": lay_sources,
}
BARE = {"title", "section", "quote", "closing"}  # Slides without the footer


def with_sources_slide(deck: Deck) -> Deck:
    """The deck with a last "sources" slide when it has sources to show (before the closing slide)."""
    from dataclasses import replace

    if not deck.sources or any(s.layout == "sources" for s in deck.slides):
        return deck
    slides = list(deck.slides)
    sources = Slide("sources", title="แหล่งข้อมูล" if deck.language == "th" else "Sources")
    at = len(slides) - 1 if slides and slides[-1].layout == "closing" else len(slides)
    slides.insert(at, sources)
    return replace(deck, slides=tuple(slides))


def scenes_for(deck: Deck) -> list[Scene]:
    """One scene per slide, in order."""
    deck = with_sources_slide(deck)
    theme = deck.theme_data()
    scenes = []
    for number, slide in enumerate(deck.slides, 1):
        scene = LAYOUT_FUNCTIONS[slide.layout](slide, deck, theme, number)
        if slide.layout not in BARE:
            footer(scene, theme, deck, number)
        scene.notes = slide.notes
        scenes.append(scene)
    return scenes
