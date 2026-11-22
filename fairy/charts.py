"""Charts and small flow diagrams drawn from fenced blocks in a reply.

A model writes a block such as

    ```chart
    {"type":"bar","title":"ยอดขาย","unit":"บาท","labels":["ม.ค.","ก.พ."],"series":[{"name":"2568","values":[10,20]}]}
    ```

or

    ```flow
    เปิดแอป -> ล็อกอิน -> เลือกเมนู
    ```

and Fairy draws it with Qt in the colours of the current theme, with no extra package and no network.
Nothing in a block is run: it is read as JSON or as plain lines, checked and limited. A block that cannot be
read stays a code block, so the user still sees what the model wrote.
"""

import json
import math
import re
from dataclasses import dataclass, field
from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)

from .thai_text import word_breaks

MAX_LABELS = 40
MAX_SERIES = 6
MAX_SLICES = 10
MAX_NODES = 16
MAX_TEXT = 60
FAMILIES = ["IBM Plex Sans Thai", "Leelawadee UI", "Segoe UI"]

SERIES_DARK = (
    "#62E6FF",
    "#A68BFA",
    "#3FB67A",
    "#F5B454",
    "#FF6E7C",
    "#5AA9F5",
    "#E0709B",
    "#9AD66B",
    "#F28C52",
    "#7FA0C8",
)
SERIES_LIGHT = (
    "#0C7E98",
    "#6B4FB0",
    "#1F8A5B",
    "#B7791F",
    "#C23A52",
    "#2F6FB5",
    "#B8467A",
    "#5E9C2E",
    "#C25E1F",
    "#52709A",
)

LABEL_KEYS = ("label", "name", "category", "x", "month", "item", "key", "title")
VALUE_KEYS = ("values", "value", "data", "y", "amount", "count", "total", "percent")
ROW_KEYS = ("data", "items", "slices", "rows", "points", "entries")

KIND_NAMES = {
    "bar": "bar", "column": "bar", "columns": "bar", "bars": "bar",
    "line": "line", "lines": "line",
    "area": "area",
    "pie": "pie", "donut": "donut", "doughnut": "donut",
}  # fmt: skip
KIND_THAI = {
    "bar": "กราฟแท่ง",
    "line": "กราฟเส้น",
    "area": "กราฟพื้นที่",
    "pie": "กราฟวงกลม",
    "donut": "กราฟโดนัท",
}


class ChartError(ValueError):
    """The block cannot be drawn as written."""


@dataclass
class Chart:
    kind: str
    title: str
    unit: str
    labels: list[str]
    series: list[tuple[str, list[float | None]]] = field(default_factory=list)

    def summary(self) -> str:
        """The chart as words, for copying and for anyone who cannot see it."""
        head = f"{KIND_THAI[self.kind]}: {self.title}".strip(": ")
        unit = f" ({self.unit})" if self.unit else ""
        rows = []
        for name, values in self.series:
            pairs = ", ".join(
                f"{label} {number(value)}"
                for label, value in zip(self.labels, values, strict=False)
                if value is not None
            )
            rows.append(f"{name}: {pairs}" if name else pairs)
        return f"{head}{unit} — " + "; ".join(rows)


def clean(text, limit=MAX_TEXT) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def to_number(value):
    """A finite number from a JSON number or text such as "1,200" or "35%", else None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, str):
        value = value.strip().replace(",", "").rstrip("%").strip()
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def short(value) -> str:
    """A number for a small space: 12k, 1.5M."""
    size = abs(value)
    for limit, mark in ((1e9, "B"), (1e6, "M"), (1e3, "k")):
        if size >= limit:
            return f"{value / limit:.1f}".rstrip("0").rstrip(".") + mark
    return number(value)


def number(value) -> str:
    if value is None:
        return ""
    if abs(value) >= 1000 or float(value).is_integer():
        return f"{value:,.0f}"
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def first_of(row: dict, keys):
    """The value of the first of these keys the row has."""
    for key in keys:
        if key in row:
            return row[key]
    return None


def shape(spec: dict):
    """(labels, series) from the forms a model is likely to write, not only the one it was told.

    Handled: labels with series; labels with values; a mapping of label to number; a list of rows such as
    {"label": "a", "value": 3} under data, items or slices; and one series per slice that each hold a single
    number (the usual slip for a pie).
    """
    labels, series = spec.get("labels"), spec.get("series")
    if series is None:
        for key in ROW_KEYS:
            rows = spec.get(key)
            if isinstance(rows, dict):
                return list(rows), [{"name": "", "values": list(rows.values())}]
            if isinstance(rows, list) and rows and all(isinstance(row, dict) for row in rows):
                return (
                    [first_of(row, LABEL_KEYS) for row in rows],
                    [{"name": "", "values": [first_of(row, VALUE_KEYS) for row in rows]}],
                )
        if isinstance(spec.get("values"), list):
            return labels, [{"name": "", "values": spec["values"]}]
        return labels, None
    if isinstance(series, list) and series and all(isinstance(item, dict) for item in series):
        singles = [first_of(item, VALUE_KEYS) for item in series]
        one_each = all(
            (isinstance(v, list) and len(v) == 1) or isinstance(v, int | float | str)
            for v in singles
        )
        if one_each and (not labels or len(labels) == len(series)):
            names = [first_of(item, LABEL_KEYS) for item in series]
            if all(name is not None for name in names):
                values = [v[0] if isinstance(v, list) else v for v in singles]
                return list(labels or names), [{"name": "", "values": values}]
    return labels, series


def parse_chart(text: str) -> Chart:
    try:
        spec = json.loads(text)
    except ValueError as error:
        raise ChartError("not JSON") from error
    if not isinstance(spec, dict):
        raise ChartError("not an object")
    kind = KIND_NAMES.get(str(spec.get("type", "bar")).strip().lower())
    if kind is None:
        raise ChartError("unknown type")
    labels, series = shape(spec)
    if not isinstance(labels, list) or not isinstance(series, list) or not labels or not series:
        raise ChartError("needs labels and series")
    if len(labels) > MAX_LABELS or len(series) > MAX_SERIES:
        raise ChartError("too much data")
    labels = [clean(label, 24) for label in labels]
    drawn = []
    for item in series:
        if isinstance(item, dict):
            name, values = clean(item.get("name", ""), 24), first_of(item, VALUE_KEYS)
            if not isinstance(values, list) and values is not None:
                values = [values]
        else:
            name, values = "", item
        if not isinstance(values, list):
            raise ChartError("values must be a list")
        numbers = [to_number(v) for v in values[: len(labels)]]
        numbers += [None] * (len(labels) - len(numbers))
        drawn.append((name, numbers))
    if not any(v is not None for _, values in drawn for v in values):
        raise ChartError("no numbers")
    chart = Chart(
        kind, clean(spec.get("title", "")), clean(spec.get("unit", ""), 16), labels, drawn
    )
    if kind in {"pie", "donut"}:
        name, values = drawn[0]
        rows = [
            (label, v) for label, v in zip(labels, values, strict=True) if v is not None and v > 0
        ]
        if not rows:
            raise ChartError("a pie needs positive numbers")
        rows.sort(key=lambda row: -row[1])
        if len(rows) > MAX_SLICES:
            rows = [*rows[: MAX_SLICES - 1], ("อื่น ๆ", sum(v for _, v in rows[MAX_SLICES - 1 :]))]
        chart.labels, chart.series = [r[0] for r in rows], [(name, [r[1] for r in rows])]
    return chart


# -- drawing --------------------------------------------------------------------------------------


def font(pixel, bold=False) -> QFont:
    result = QFont()
    result.setFamilies(FAMILIES)
    result.setPixelSize(pixel)
    result.setBold(bold)
    return result


def tint(color, alpha) -> QColor:
    result = QColor(color)
    result.setAlphaF(alpha)
    return result


def series_colors(colors):
    """The theme's own two accent colours first, then the shared set."""
    rest = SERIES_DARK if QColor(colors.text).lightness() > 128 else SERIES_LIGHT
    return (colors.accent, colors.violet, *rest[2:])


def new_image(width, height, ratio):
    image = QImage(
        round(width * ratio), round(height * ratio), QImage.Format.Format_ARGB32_Premultiplied
    )
    image.setDevicePixelRatio(ratio)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    return image, painter


def card(painter, width, height, colors):
    painter.setPen(QPen(QColor(colors.line), 1))
    painter.setBrush(tint(colors.text, 0.04))
    painter.drawRoundedRect(QRectF(0.5, 0.5, width - 1, height - 1), 12, 12)


def put(painter, rect, flags, text, color, pixel=12, bold=False):
    painter.setFont(font(pixel, bold))
    painter.setPen(QColor(color))
    painter.drawText(rect, int(flags), text)


def elide(text, pixel, width, bold=False) -> str:
    return QFontMetricsF(font(pixel, bold)).elidedText(
        text, Qt.TextElideMode.ElideRight, max(width, 8)
    )


def header(painter, chart, width, colors) -> float:
    """Title and unit at the top; returns the y where the drawing may start."""
    y = 14.0
    if chart.title:
        put(
            painter,
            QRectF(16, y, width - 32, 22),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            elide(chart.title, 15, width - 32, True),
            colors.text,
            15,
            True,
        )
        y += 24
    if chart.unit:
        put(
            painter,
            QRectF(16, y, width - 32, 16),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            chart.unit,
            colors.muted,
            11,
        )
        y += 18
    return y


def legend(painter, names, palette, x, y, width, colors) -> float:
    """One row of colour dots with the series names; returns the y below it."""
    metrics = QFontMetricsF(font(12))
    cursor = x
    for index, name in enumerate(names):
        text = elide(name, 12, 150)
        step = 20 + metrics.horizontalAdvance(text) + 14
        if cursor + step > x + width and cursor > x:
            break
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(palette[index % len(palette)]))
        painter.drawEllipse(QPointF(cursor + 5, y + 8), 4.5, 4.5)
        put(
            painter,
            QRectF(cursor + 14, y, step, 16),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            text,
            colors.muted,
            12,
        )
        cursor += step
    return y + 24


def nice_ticks(low, high, count=5):
    if high == low:
        high = low + (abs(low) * 0.1 or 1.0)
    raw = (high - low) / count
    magnitude = 10 ** math.floor(math.log10(raw))
    step = next(m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= raw)
    start, end = math.floor(low / step) * step, math.ceil(high / step) * step
    ticks, value = [], start
    while value <= end + step * 0.001:
        ticks.append(round(value, 10))
        value += step
    return ticks


def draw_cartesian(chart, colors, width, ratio) -> QImage:
    palette = series_colors(colors)
    height = 320 if len(chart.series) > 1 or chart.title else 290
    image, p = new_image(width, height, ratio)
    card(p, width, height, colors)
    top = header(p, chart, width, colors)
    if len(chart.series) > 1:
        top = legend(
            p,
            [name or f"#{i + 1}" for i, (name, _) in enumerate(chart.series)],
            palette,
            16,
            top,
            width - 32,
            colors,
        )
    values = [v for _, vs in chart.series for v in vs if v is not None]
    low, high = min(values), max(values)
    if chart.kind != "line":
        low, high = min(low, 0), max(high, 0)
    ticks = nice_ticks(low, high)
    low, high = ticks[0], ticks[-1]
    metrics = QFontMetricsF(font(11))
    axis = max(metrics.horizontalAdvance(number(t)) for t in ticks) + 10
    plot = QRectF(16 + axis, top + 8, width - 32 - axis - 4, height - top - 8 - 34)
    labels = chart.labels
    n = len(labels)

    def y_of(value):
        return plot.bottom() - (value - low) / (high - low) * plot.height()

    for tick in ticks:  # Gridlines and their numbers
        y = y_of(tick)
        p.setPen(
            QPen(
                tint(colors.line, 0.9 if tick else 1.0),
                1,
                Qt.PenStyle.SolidLine if tick == 0 else Qt.PenStyle.DotLine,
            )
        )
        p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
        put(
            p,
            QRectF(16, y - 8, axis - 6, 16),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            number(tick),
            colors.muted,
            11,
        )
    band = plot.width() / n
    every = max(1, math.ceil(32 / band)) if band < 32 else 1
    for i, label in enumerate(labels):  # Names under the axis
        if i % every == 0:
            put(
                p,
                QRectF(plot.left() + i * band - 4, plot.bottom() + 6, band * every + 8, 18),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                elide(label, 11, band * every + 4),
                colors.muted,
                11,
            )
    zero = y_of(0) if low <= 0 <= high else plot.bottom()
    count = len(chart.series)
    bar_room = band * 0.72 / count
    show_values = bar_room >= 30 if chart.kind == "bar" else n * count <= 10
    for s, (_, vs) in enumerate(chart.series):
        color = QColor(palette[s % len(palette)])
        if chart.kind == "bar":
            group = band * 0.72
            each = group / count
            for i, v in enumerate(vs):
                if v is None:
                    continue
                x = plot.left() + i * band + (band - group) / 2 + s * each
                rect = QRectF(x + 1, min(y_of(v), zero), max(each - 2, 2), abs(y_of(v) - zero))
                path = QPainterPath()
                path.addRoundedRect(rect, 3, 3)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(color)
                p.drawPath(path)
                if show_values:
                    at = rect.top() - 16 if v >= 0 else rect.bottom() + 2
                    put(
                        p,
                        QRectF(x - 14, at, each + 28, 14),
                        Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                        short(v),
                        colors.text,
                        11,
                    )
        else:
            points = [
                (QPointF(plot.left() + (i + 0.5) * band, y_of(v)), v)
                for i, v in enumerate(vs)
                if v is not None
            ]
            if not points:
                continue
            if chart.kind == "area":
                fill = QPainterPath(QPointF(points[0][0].x(), zero))
                for point, _ in points:
                    fill.lineTo(point)
                fill.lineTo(QPointF(points[-1][0].x(), zero))
                fill.closeSubpath()
                gradient = QLinearGradient(0, plot.top(), 0, plot.bottom())
                gradient.setColorAt(0, tint(color, 0.38))
                gradient.setColorAt(1, tint(color, 0.03))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(gradient))
                p.drawPath(fill)
            line = QPainterPath(points[0][0])
            for point, _ in points[1:]:
                line.lineTo(point)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(
                QPen(
                    color,
                    2.4,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                    Qt.PenJoinStyle.RoundJoin,
                )
            )
            p.drawPath(line)
            for point, v in points:
                p.setPen(QPen(QColor(colors.surface), 1.5))
                p.setBrush(color)
                p.drawEllipse(point, 4, 4)
                if show_values:
                    put(
                        p,
                        QRectF(point.x() - 30, point.y() - 22, 60, 14),
                        Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                        number(v),
                        colors.text,
                        11,
                    )
    p.end()
    return image


def draw_pie(chart, colors, width, ratio) -> QImage:
    palette = series_colors(colors)
    values = chart.series[0][1]
    total = sum(values)
    rows = len(values)
    height = max(250, 80 + rows * 26)
    image, p = new_image(width, height, ratio)
    card(p, width, height, colors)
    top = header(p, chart, width, colors)
    diameter = min(190, height - top - 22, width * 0.42)
    centre = QPointF(24 + diameter / 2, top + 8 + diameter / 2 + (height - top - 22 - diameter) / 2)
    rect = QRectF(centre.x() - diameter / 2, centre.y() - diameter / 2, diameter, diameter)
    angle = 90 * 16
    p.setPen(QPen(QColor(colors.surface), 2))
    for index, value in enumerate(values):
        span = round(-value / total * 360 * 16)
        p.setBrush(QColor(palette[index % len(palette)]))
        p.drawPie(rect, angle, span)
        angle += span
    if chart.kind == "donut":
        hole = diameter * 0.56
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(colors.surface))
        p.drawEllipse(centre, hole / 2, hole / 2)
        put(
            p,
            QRectF(centre.x() - hole / 2, centre.y() - 12, hole, 24),
            Qt.AlignmentFlag.AlignCenter,
            number(total),
            colors.text,
            15,
            True,
        )
    left = rect.right() + 28
    step = min(26.0, (height - top - 24) / rows)
    y = top + 10 + (height - top - 24 - step * rows) / 2
    for index, (label, value) in enumerate(zip(chart.labels, values, strict=True)):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(palette[index % len(palette)]))
        p.drawRoundedRect(QRectF(left, y + step / 2 - 5, 10, 10), 3, 3)
        share = f"{value / total * 100:.0f}%" if value / total >= 0.005 else "<1%"
        tail = f"{number(value)}  ·  {share}"
        tail_width = QFontMetricsF(font(12)).horizontalAdvance(tail) + 4
        text_width = width - left - 16 - 18
        put(
            p,
            QRectF(left + 18, y, text_width - tail_width - 8, step),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            elide(label, 12, text_width - tail_width - 12),
            colors.text,
            12,
        )
        put(
            p,
            QRectF(width - 16 - tail_width, y, tail_width, step),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            tail,
            colors.muted,
            12,
        )
        y += step
    p.end()
    return image


def draw_chart(chart, colors, width=620, ratio=2.0) -> QImage:
    return (
        draw_pie(chart, colors, width, ratio)
        if chart.kind in {"pie", "donut"}
        else draw_cartesian(chart, colors, width, ratio)
    )


# -- flow diagrams --------------------------------------------------------------------------------

ARROW = re.compile(r"\s*(?:-{1,3}>|={1,3}>|→|⟶|⇒)\s*")


@dataclass
class Flow:
    nodes: list[str]
    edges: list[tuple[int, int]]

    def summary(self) -> str:
        return "แผนผังขั้นตอน: " + "; ".join(
            f"{self.nodes[a]} → {self.nodes[b]}" for a, b in self.edges
        )


LIST_MARK = re.compile(r"^\s*(?:\d+\s*[.)]|[-*•])\s*")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
NODE_TEXT = 38  # A step is a short label in a box, not a sentence


def step_text(text: str) -> str:
    """One step as a short label: no list number, no link address, cut short."""
    text = LINK.sub(r"\1", LIST_MARK.sub("", text))
    return clean(re.sub(r"https?://\S+", "", text).strip(" :-"), NODE_TEXT)


def parse_flow(text: str) -> Flow:
    """Lines such as "A -> B -> C" (an arrow may also be → or -->); a name may be used on many lines.

    A block with no arrows at all, such as a numbered list, is read as steps in order.
    """
    lines = [line for line in text.splitlines() if line.strip()]
    lines = [
        line
        for line in lines
        if not line.strip().lower().startswith(("flowchart", "graph", "direction"))
    ]
    if lines and not any(ARROW.search(line) for line in lines):
        steps = [step_text(line) for line in lines]
        steps = [step for step in steps if step]
        if len(steps) > MAX_NODES:
            raise ChartError("too many steps")
        if len(steps) < 2:
            raise ChartError("needs at least two steps")
        return Flow(steps, [(i, i + 1) for i in range(len(steps) - 1)])
    nodes, edges = [], []
    for line in lines:
        parts = [step_text(part) for part in ARROW.split(line.strip()) if part.strip()]
        parts = [part for part in parts if part]
        if not parts:
            continue
        if len(parts) == 1 and not ARROW.search(line):
            raise ChartError("a line needs an arrow")
        ids = []
        for part in parts:
            if part not in nodes:
                nodes.append(part)
            ids.append(nodes.index(part))
        edges += [
            (a, b) for a, b in zip(ids, ids[1:], strict=False) if a != b and (a, b) not in edges
        ]
    if len(nodes) < 2 or not edges:
        raise ChartError("needs at least two steps")
    if len(nodes) > MAX_NODES:
        raise ChartError("too many steps")
    return Flow(nodes, edges)


def layers_of(flow):
    """Each step's column: one after the latest step that leads to it (a loop back is ignored)."""
    count = len(flow.nodes)
    depth = [0] * count
    for _ in range(count):
        changed = False
        for a, b in flow.edges:
            if depth[b] < depth[a] + 1 < count:
                depth[b] = depth[a] + 1
                changed = True
        if not changed:
            break
    return depth


def draw_flow(flow, colors, width=620, ratio=2.0) -> QImage:
    palette = series_colors(colors)
    depth = layers_of(flow)
    columns = max(depth) + 1
    rows = [[i for i, d in enumerate(depth) if d == layer] for layer in range(columns)]
    across = max(len(row) for row in rows)
    vertical = columns > 4 or width < 420
    box_w, box_h, gap = (
        (min(210.0, width - 56), 40.0, 30.0)
        if vertical
        else (min(150.0, (width - 32 - 36 * (columns - 1)) / columns), 48.0, 36.0)
    )
    if vertical:
        box_w = min(box_w, (width - 32 - gap * (across - 1)) / across)
        height = 24 + columns * box_h + (columns - 1) * gap
    else:
        height = 24 + across * box_h + (across - 1) * 18
    image, p = new_image(width, height, ratio)
    card(p, width, height, colors)
    place = {}
    for layer, members in enumerate(rows):
        for slot, node in enumerate(members):
            if vertical:
                x = (width - (len(members) * box_w + (len(members) - 1) * gap)) / 2 + slot * (
                    box_w + gap
                )
                y = 12 + layer * (box_h + gap)
            else:
                span = columns * box_w + (columns - 1) * 36
                x = (width - span) / 2 + layer * (box_w + 36)
                y = 12 + (across - len(members)) * (box_h + 18) / 2 + slot * (box_h + 18)
            place[node] = QRectF(x, y, box_w, box_h)
    for a, b in flow.edges:
        start, end = place[a], place[b]
        if vertical:
            s, e = QPointF(start.center().x(), start.bottom()), QPointF(end.center().x(), end.top())
            c1, c2 = QPointF(s.x(), s.y() + gap / 2), QPointF(e.x(), e.y() - gap / 2)
        else:
            s, e = QPointF(start.right(), start.center().y()), QPointF(end.left(), end.center().y())
            c1, c2 = QPointF(s.x() + 18, s.y()), QPointF(e.x() - 18, e.y())
        if end.top() <= start.top() and vertical or end.left() <= start.left() and not vertical:
            continue  # A step that goes back is not drawn: the diagram reads one way
        path = QPainterPath(s)
        path.cubicTo(c1, c2, e)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(colors.muted), 1.6))
        p.drawPath(path)
        arrow = QPainterPath()
        if vertical:
            arrow.addPolygon([QPointF(e.x() - 5, e.y() - 7), QPointF(e.x() + 5, e.y() - 7), e])
        else:
            arrow.addPolygon([QPointF(e.x() - 7, e.y() - 5), QPointF(e.x() - 7, e.y() + 5), e])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(colors.muted))
        p.drawPath(arrow)
    for node, rect in place.items():
        color = QColor(palette[depth[node] % len(palette)])
        p.setPen(QPen(tint(color, 0.8), 1.4))
        p.setBrush(tint(color, 0.16))
        p.drawRoundedRect(rect, 10, 10)
        label = word_breaks(flow.nodes[node])
        p.setFont(font(13, True))
        p.setPen(QColor(colors.text))
        inner = rect.adjusted(10, 3, -10, -3)
        p.drawText(
            inner,
            int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap),
            label,
        )
    p.end()
    return image


# -- picking the right drawing for a block --------------------------------------------------------


def parse_block(language: str, text: str):
    language = language.strip().lower()
    if language == "chart":
        return parse_chart(text)
    if language == "flow":
        return parse_flow(text)
    raise ChartError("not a drawing")


@lru_cache(maxsize=48)
def drawing(language: str, text: str, theme: tuple, width: int, ratio: float):
    """(image, summary) for a block, cached so a reply that is laid out again is not redrawn."""
    from .appearance import Palette

    colors = Palette(*theme)
    spec = parse_block(language, text)
    image = (
        draw_flow(spec, colors, width, ratio)
        if isinstance(spec, Flow)
        else draw_chart(spec, colors, width)
    )
    return image, spec.summary()
