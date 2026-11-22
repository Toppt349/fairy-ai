"""Draws a scene the way the .pptx will look (close to it), for the preview in the chat."""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen

from . import charts
from .appearance import Palette
from .deck_layout import (
    HEIGHT,
    WIDTH,
    ChartBox,
    Picture,
    Scene,
    Shape,
    TableBox,
    Text,
    font_for,
)
from .deck_model import Deck, Theme
from .thai_text import word_breaks

CHART_SCALE = (
    1.5  # Charts are drawn smaller and enlarged, so their labels are big enough for a slide
)


def tone(color: str, alpha: float = 1.0) -> QColor:
    result = QColor(color)
    result.setAlphaF(max(0.0, min(1.0, alpha)))
    return result


def palette_for(theme: Theme) -> Palette:
    """The chart painter's palette, made from the slide theme."""
    return Palette(
        theme.background,
        theme.surface,
        theme.surface,
        theme.surface,
        theme.line,
        theme.text,
        theme.muted,
        theme.accent,
        theme.accent,
        theme.on_accent,
        "#FF6E7C",
        theme.background,
        theme.background2,
        theme.accent2,
    )


def cover(image: QImage, w: float, h: float) -> QImage:
    """The picture scaled to fill w by h and cut from the middle."""
    scaled = image.scaled(
        round(w),
        round(h),
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    left, top = (scaled.width() - round(w)) // 2, (scaled.height() - round(h)) // 2
    return scaled.copy(left, top, round(w), round(h))


def draw_shape(p: QPainter, item: Shape) -> None:
    p.setPen(QPen(tone(item.line), 1.5) if item.line else Qt.PenStyle.NoPen)
    p.setBrush(tone(item.fill, item.alpha))
    rect = QRectF(item.x, item.y, item.w, item.h)
    if item.kind == "ellipse":
        p.drawEllipse(rect)
    elif item.kind == "round":
        p.drawRoundedRect(rect, item.radius, item.radius)
    else:
        p.drawRect(rect)


def draw_text(p: QPainter, item: Text) -> None:
    flags = {
        "left": Qt.AlignmentFlag.AlignLeft,
        "center": Qt.AlignmentFlag.AlignHCenter,
        "right": Qt.AlignmentFlag.AlignRight,
    }
    y = item.y
    heights = []
    for para in item.paras:
        p.setFont(font_for(para.size, para.bold, para.italic))
        box = p.fontMetrics().boundingRect(
            QRectF(0, 0, item.w, 10_000).toRect(),
            int(Qt.TextFlag.TextWordWrap),
            word_breaks(para.text),
        )
        heights.append(box.height() + para.after)
    total = sum(heights)
    if item.anchor == "middle":
        y = item.y + (item.h - total) / 2
    elif item.anchor == "bottom":
        y = item.y + item.h - total
    for para, height in zip(item.paras, heights, strict=True):
        p.setFont(font_for(para.size, para.bold, para.italic))
        p.setPen(tone(para.color))
        p.drawText(
            QRectF(item.x, y, item.w, height),
            int(flags[para.align] | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap),
            word_breaks(para.text),
        )
        y += height


def draw_table(p: QPainter, item: TableBox, theme: Theme) -> None:
    columns = len(item.columns)
    rows = len(item.rows) + 1
    cw, ch = item.w / columns, item.h / rows
    for row in range(rows):
        cells = item.columns if row == 0 else item.rows[row - 1]
        for column in range(columns):
            rect = QRectF(item.x + column * cw, item.y + row * ch, cw, ch)
            fill = (
                tone(theme.accent)
                if row == 0
                else tone(theme.surface)
                if row % 2
                else tone(theme.background2)
            )
            p.setPen(QPen(tone(theme.line), 1))
            p.setBrush(fill)
            p.drawRect(rect)
            p.setFont(font_for(item.size, row == 0, False))
            p.setPen(tone(theme.on_accent if row == 0 else theme.text))
            p.drawText(
                rect.adjusted(14, 4, -10, -4),
                int(
                    Qt.AlignmentFlag.AlignVCenter
                    | Qt.AlignmentFlag.AlignLeft
                    | Qt.TextFlag.TextWordWrap
                ),
                word_breaks(cells[column]) if column < len(cells) else "",
            )


def render(scene: Scene, theme: Theme, width: int = WIDTH, ratio: float = 1.0) -> QImage:
    """The slide as an image `width` pixels wide."""
    scale = width / WIDTH
    image = QImage(width, round(HEIGHT * scale), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    p = QPainter(image)
    p.setRenderHints(
        QPainter.RenderHint.Antialiasing
        | QPainter.RenderHint.TextAntialiasing
        | QPainter.RenderHint.SmoothPixmapTransform
    )
    p.scale(scale, scale)
    gradient = QLinearGradient(0, 0, WIDTH, HEIGHT)
    gradient.setColorAt(0, tone(scene.background[0]))
    gradient.setColorAt(1, tone(scene.background[1]))
    p.fillRect(QRectF(0, 0, WIDTH, HEIGHT), gradient)
    for item in scene.items:
        if isinstance(item, Shape):
            draw_shape(p, item)
        elif isinstance(item, Text):
            draw_text(p, item)
        elif isinstance(item, Picture):
            picture = QImage.fromData(item.data)
            if not picture.isNull():
                path = QPainterPath()
                path.addRect(QRectF(item.x, item.y, item.w, item.h))
                p.save()
                p.setClipPath(path)
                p.drawImage(item.x, item.y, cover(picture, item.w, item.h))
                p.restore()
        elif isinstance(item, ChartBox):
            drawn = charts.draw_chart(
                item.chart, palette_for(theme), round(item.w / CHART_SCALE), 2.0
            )
            height = drawn.height() / drawn.devicePixelRatio() * CHART_SCALE
            p.drawImage(
                QRectF(item.x, item.y + max(0, (item.h - height) / 2), item.w, min(height, item.h)),
                drawn,
            )
        elif isinstance(item, TableBox):
            draw_table(p, item, theme)
    p.end()
    return image


def slides_images(deck: Deck, width: int = 1280) -> list[QImage]:
    from .deck_layout import scenes_for

    theme = deck.theme_data()
    return [render(scene, theme, width) for scene in scenes_for(deck)]


def contact_sheet(
    images: list[QImage],
    columns: int = 2,
    thumb: int = 560,
    gap: int = 14,
    background: str = "#00000000",
) -> QImage:
    """All slides as small pictures on one image."""
    if not images:
        return QImage()
    h = round(thumb * HEIGHT / WIDTH)
    rows = -(-len(images) // columns)
    sheet = QImage(
        columns * thumb + (columns + 1) * gap,
        rows * h + (rows + 1) * gap,
        QImage.Format.Format_ARGB32_Premultiplied,
    )
    sheet.fill(QColor(background))
    p = QPainter(sheet)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    for index, image in enumerate(images):
        x, y = gap + (index % columns) * (thumb + gap), gap + (index // columns) * (h + gap)
        small = image.scaled(
            thumb,
            h,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        p.drawImage(x, y, small)
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(x, y, thumb, h)
    p.end()
    return sheet
