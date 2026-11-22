"""Writes scenes into a real .pptx file with python-pptx: text stays editable, charts are PowerPoint charts."""

from io import BytesIO

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

from .deck_layout import (
    FONT,
    HEIGHT,
    WIDTH,
    ChartBox,
    Picture,
    Scene,
    Shape,
    TableBox,
    Text,
    scenes_for,
)
from .deck_model import Deck, Theme

PIXEL = 9525  # English metric units in one slide pixel (1280 px = 13.333 in)
NO_STYLE_NO_GRID = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"
CHART_KINDS = {
    "bar": XL_CHART_TYPE.COLUMN_CLUSTERED,
    "line": XL_CHART_TYPE.LINE_MARKERS,
    "area": XL_CHART_TYPE.AREA,
    "pie": XL_CHART_TYPE.PIE,
    "donut": XL_CHART_TYPE.DOUGHNUT,
}
ALIGN = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}
ANCHOR = {"top": MSO_ANCHOR.TOP, "middle": MSO_ANCHOR.MIDDLE, "bottom": MSO_ANCHOR.BOTTOM}


def emu(value: float) -> Emu:
    return Emu(round(value * PIXEL))


def rgb(color: str) -> RGBColor:
    return RGBColor.from_string(color.lstrip("#").upper())


def set_alpha(fill_owner, alpha: float) -> None:
    """Transparency for a solid fill, which python-pptx has no call for."""
    color = fill_owner.fill._xPr.find(qn("a:solidFill"))[0]
    for old in color.findall(qn("a:alpha")):
        color.remove(old)
    node = color.makeelement(qn("a:alpha"), {"val": str(round(alpha * 100000))})
    color.append(node)


def background(slide, scene: Scene) -> None:
    fill = slide.background.fill
    fill.gradient()
    fill.gradient_angle = 35
    first, second = fill.gradient_stops[0], fill.gradient_stops[1]
    first.color.rgb, first.position = rgb(scene.background[0]), 0
    second.color.rgb, second.position = rgb(scene.background[1]), 1


def add_shape(slide, item: Shape) -> None:
    kind = {"ellipse": MSO_SHAPE.OVAL, "round": MSO_SHAPE.ROUNDED_RECTANGLE}.get(
        item.kind, MSO_SHAPE.RECTANGLE
    )
    shape = slide.shapes.add_shape(kind, emu(item.x), emu(item.y), emu(item.w), emu(item.h))
    shape.shadow.inherit = False
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(item.fill)
    if item.alpha < 1:
        set_alpha(shape, item.alpha)
    if item.line:
        shape.line.color.rgb = rgb(item.line)
        shape.line.width = Pt(1)
    else:
        shape.line.fill.background()
    if item.kind == "round" and min(item.w, item.h) > 0:
        shape.adjustments[0] = min(0.5, item.radius / min(item.w, item.h))


def style_run(run, para) -> None:
    font = run.font
    font.size = Pt(para.size * 0.75)
    font.bold = para.bold
    font.italic = para.italic
    font.color.rgb = rgb(para.color)
    font.name = FONT
    props = run._r.get_or_add_rPr()
    props.set("lang", "th-TH")
    for tag in ("a:ea", "a:cs"):  # Thai is a "complex script": it needs its own typeface entry
        props.append(props.makeelement(qn(tag), {"typeface": FONT}))


def add_text(slide, item: Text) -> None:
    box = slide.shapes.add_textbox(emu(item.x), emu(item.y), emu(item.w), emu(item.h))
    frame = box.text_frame
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.vertical_anchor = ANCHOR[item.anchor]
    for index, para in enumerate(item.paras):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = ALIGN[para.align]
        paragraph.space_after = Pt(para.after * 0.75)
        run = paragraph.add_run()
        run.text = para.text
        style_run(run, para)


def add_picture(slide, item: Picture) -> None:
    from PIL import Image

    with Image.open(BytesIO(item.data)) as source:
        width, height = source.size
    picture = slide.shapes.add_picture(
        BytesIO(item.data), emu(item.x), emu(item.y), emu(item.w), emu(item.h)
    )
    want, have = item.w / item.h, width / height  # Fill the box and cut the rest from the middle
    if have > want:
        cut = (1 - want / have) / 2
        picture.crop_left = picture.crop_right = cut
    else:
        cut = (1 - have / want) / 2
        picture.crop_top = picture.crop_bottom = cut


def add_chart(slide, item: ChartBox, theme: Theme) -> None:
    chart = item.chart
    data = CategoryChartData()
    data.categories = list(chart.labels)
    for name, values in chart.series:
        data.add_series(name or chart.title or "ข้อมูล", [v for v in values])
    frame = slide.shapes.add_chart(
        CHART_KINDS[chart.kind], emu(item.x), emu(item.y), emu(item.w), emu(item.h), data
    )
    graphic = frame.chart
    graphic.has_title = False
    graphic.font.size = Pt(14)
    graphic.font.name = FONT
    graphic.font.color.rgb = rgb(theme.text)
    tones = [
        theme.accent,
        theme.accent2,
        "#3FB67A",
        "#F5B454",
        "#FF6E7C",
        "#5AA9F5",
        "#E0709B",
        "#9AD66B",
        "#F28C52",
        "#7FA0C8",
    ]
    pie = chart.kind in {"pie", "donut"}
    graphic.has_legend = pie or len(chart.series) > 1
    if graphic.has_legend:
        graphic.legend.position = XL_LEGEND_POSITION.RIGHT if pie else XL_LEGEND_POSITION.BOTTOM
        graphic.legend.include_in_layout = False
        graphic.legend.font.size = Pt(14)
    plot = graphic.plots[0]
    if pie:
        plot.has_data_labels = True
        plot.data_labels.number_format = "0%"
        plot.data_labels.show_percentage = True
        plot.data_labels.show_value = False
        plot.data_labels.font.size = Pt(14)
        for index in range(len(chart.labels)):
            point = plot.series[0].points[index]
            point.format.fill.solid()
            point.format.fill.fore_color.rgb = rgb(tones[index % len(tones)])
        return
    for index, series in enumerate(plot.series):
        tone = rgb(tones[index % len(tones)])
        if chart.kind == "line":
            series.format.line.color.rgb = tone
            series.format.line.width = Pt(3)
            series.smooth = False
        else:
            series.format.fill.solid()
            series.format.fill.fore_color.rgb = tone
    if chart.kind == "bar":
        plot.gap_width = 70
        if len(chart.labels) * len(chart.series) <= 14:
            plot.has_data_labels = True
            plot.data_labels.font.size = Pt(13)
            plot.data_labels.number_format = "#,##0.##"
            plot.data_labels.number_format_is_linked = False
    value_axis = graphic.value_axis
    value_axis.major_gridlines.format.line.color.rgb = rgb(theme.line)
    value_axis.format.line.fill.background()
    value_axis.tick_labels.font.size = Pt(13)
    value_axis.tick_labels.font.color.rgb = rgb(theme.muted)
    graphic.category_axis.tick_labels.font.size = Pt(13)
    graphic.category_axis.format.line.color.rgb = rgb(theme.line)
    if chart.unit:
        value_axis.has_title = True
        value_axis.axis_title.text_frame.text = chart.unit
        run = value_axis.axis_title.text_frame.paragraphs[0].runs[0]
        run.font.size = Pt(13)
        run.font.bold = False
        run.font.color.rgb = rgb(theme.muted)


def add_table(slide, item: TableBox, theme: Theme) -> None:
    rows, columns = len(item.rows) + 1, len(item.columns)
    frame = slide.shapes.add_table(
        rows, columns, emu(item.x), emu(item.y), emu(item.w), emu(item.h)
    )
    table = frame.table
    properties = frame._element.graphic.graphicData.tbl.tblPr
    for name in ("firstRow", "bandRow"):
        properties.set(name, "0")
    style = properties.find(qn("a:tableStyleId"))
    if style is not None:
        style.text = NO_STYLE_NO_GRID
    for column in table.columns:
        column.width = emu(item.w / columns)
    for row in table.rows:
        row.height = emu(item.h / rows)
    for r in range(rows):
        cells = item.columns if r == 0 else item.rows[r - 1]
        for c in range(columns):
            cell = table.cell(r, c)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left, cell.margin_right = emu(14), emu(10)
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(
                theme.accent if r == 0 else theme.surface if r % 2 else theme.background2
            )
            paragraph = cell.text_frame.paragraphs[0]
            run = paragraph.add_run()
            run.text = cells[c] if c < len(cells) else ""
            from .deck_layout import Para

            style_run(
                run, Para("", item.size, theme.on_accent if r == 0 else theme.text, bold=r == 0)
            )


def write(deck: Deck, path) -> None:
    """Save the deck as a .pptx file at `path` (a path or a file-like object)."""
    theme = deck.theme_data()
    presentation = Presentation()
    presentation.slide_width, presentation.slide_height = emu(WIDTH), emu(HEIGHT)
    blank = presentation.slide_layouts[6]
    for scene in scenes_for(deck):
        slide = presentation.slides.add_slide(blank)
        background(slide, scene)
        for item in scene.items:
            if isinstance(item, Shape):
                add_shape(slide, item)
            elif isinstance(item, Text):
                add_text(slide, item)
            elif isinstance(item, Picture):
                add_picture(slide, item)
            elif isinstance(item, ChartBox):
                add_chart(slide, item, theme)
            elif isinstance(item, TableBox):
                add_table(slide, item, theme)
        if scene.notes:
            slide.notes_slide.notes_text_frame.text = scene.notes
    properties = presentation.core_properties
    properties.title = deck.title
    properties.author = "Fairy AI"
    properties.subject = deck.title
    presentation.save(path)


def read_back(path) -> list[dict]:
    """What a saved file really contains, slide by slide: its text, charts, tables, pictures and notes."""
    found = []
    for slide in Presentation(path).slides:
        texts, charts, tables, pictures = [], 0, 0, 0
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text_frame.text.strip():
                texts.append(shape.text_frame.text)
            if getattr(shape, "has_chart", False) and shape.has_chart:
                charts += 1
            if getattr(shape, "has_table", False) and shape.has_table:
                tables += 1
                texts.extend(
                    cell.text for row in shape.table.rows for cell in row.cells if cell.text
                )
            if shape.shape_type == 13:
                pictures += 1
        notes = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
        found.append(
            {
                "texts": texts,
                "charts": charts,
                "tables": tables,
                "pictures": pictures,
                "notes": notes,
            }
        )
    return found
