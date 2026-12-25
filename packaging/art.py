"""The pictures of the install window, drawn here from Fairy's colours and the icon beside this file.

Each is made for several screen scales, so that nothing is stretched: "150-x-rail.png". Those with words have the
language in the place of the x: "150-th-card-e4b-on.png". `fairy.iss` puts them together.
"""

import math
import os
from pathlib import Path

from PIL import Image

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QBrush,
    QColor,
    QFont,
    QFontDatabase,
    QFontMetricsF,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)

FONTS = Path(__file__).resolve().parent.parent / "fairy" / "assets" / "fonts"
STEPS = (100, 125, 150, 175, 200)
SHELL, SURFACE, LINE, TEXT, MUTED = "#0A1020", "#121B30", "#243150", "#EEF3FF", "#9DAAC6"
CYAN, INK, VIOLET, CHOSEN = "#62E6FF", "#04131A", "#A68BFA", "#10263D"
RAIL, PAGE, CARD = (304, 602), (696, 602), 304

BUTTONS = {  # name: (main button?, Thai, English)
    "next": (True, "ถัดไป", "Next"),
    "ai": (True, "ติดตั้งพร้อม AI", "Install with AI"),
    "install": (True, "ติดตั้ง", "Install"),
    "finish": (True, "เสร็จสิ้น", "Finish"),
    "back": (False, "ย้อนกลับ", "Back"),
    "later": (False, "ไว้โหลดต่อใน Fairy", "Finish it in Fairy"),
}
LINKS = {"folder": ("เปลี่ยนโฟลเดอร์", "Change folder")}
CHECKS = {
    "open": ("เปิด Fairy เลย", "Open Fairy now"),
    "desk": ("วางไอคอนไว้บนเดสก์ท็อป", "Put an icon on the desktop"),
}
CARDS = {  # name: (which size it shows, (title, line) in Thai, the same in English)
    "e4b": (
        "e4b",
        ("Gemma 4 E4B", "ตอบฉลาดกว่า อ่านรูปได้"),
        ("Gemma 4 E4B", "Smarter answers, reads pictures"),
    ),
    "e2b": (
        "e2b",
        ("Gemma 4 E2B", "ตอบไวกว่า กินเครื่องน้อย อ่านรูปได้"),
        ("Gemma 4 E2B", "Faster and lighter, reads pictures"),
    ),
    "none": (
        "",
        ("ยังไม่ติดตั้ง AI", "ใช้ AI ออนไลน์ก่อน โหลดทีหลังก็ได้"),
        ("No AI yet", "Use an online AI, add one later"),
    ),
    "holo": (
        "holo",
        ("Holo 3.1 4B", "ฝึกมาเพื่อกดปุ่มบนจอโดยเฉพาะ"),
        ("Holo 3.1 4B", "Trained to press buttons on screen"),
    ),
    "holo-slow": (
        "holo",
        ("Holo 3.1 4B", "จะช้า เพราะเครื่องนี้ไม่มีการ์ดจอแยก"),
        ("Holo 3.1 4B", "Slow without a graphics card"),
    ),
    "same": (
        "",
        ("ใช้ตัวเดียวกับที่คุย", "ไม่ต้องโหลดเพิ่ม แต่มองจอช้ากว่า Holo มาก"),
        ("Same AI as for chat", "No download, but much slower"),
    ),
    "same-online": (
        "",
        ("ใช้ตัวเดียวกับที่คุย", "ใช้ AI ออนไลน์ ถามก่อนส่งภาพหน้าจอ"),
        ("Same AI as for chat", "Online, asks before it sends pictures"),
    ),
    "voice": (
        "voice",
        ("Whisper turbo", "สั่งงานและพิมพ์ด้วยเสียง"),
        ("Whisper turbo", "Speak your orders and dictate"),
    ),
}
BEST = ("แนะนำสำหรับเครื่องนี้", "Best for this PC")
FULL = ("พื้นที่ว่างไม่พอสำหรับตัวนี้", "Not enough free space for this one")
ABILITIES = (
    (
        ("คุยและสั่งด้วยเสียง", "พูดไทยได้เลย ไม่ต้องจำคำสั่ง"),
        ("Talk and command by voice", "No commands to learn"),
    ),
    (
        ("คุมหน้าจอ Windows ให้", "เปิดโปรแกรม กดปุ่ม พิมพ์ข้อความ เลื่อนหน้า"),
        ("Works Windows for you", "Opens programs, presses buttons, types and scrolls"),
    ),
    (
        ("เลือกใช้ AI ในเครื่องได้", "บทสนทนาไม่ต้องออกจากเครื่องนี้"),
        ("Can run its AI on this PC", "Your chats need not leave it"),
    ),
)
HEADS = {  # name: (title, line under it) in Thai, the same in English; the last page's line is the installer's
    "start": (
        ("ยินดีต้อนรับสู่ Fairy", "ผู้ช่วย AI ภาษาไทยที่อยู่ในเครื่องของคุณ"),
        ("Welcome to Fairy", "The AI helper that lives on your PC"),
    ),
    "pick": (
        ("ติดตั้ง AI ในเครื่องไปด้วยเลย", "ใช้ได้ไม่จำกัดครั้ง และใช้ต่อได้ตอนไม่มีเน็ต"),
        ("Put an AI on this PC too", "No limits, and it works without the internet"),
    ),
    "copy": (
        ("กำลังติดตั้ง Fairy", "ย่อหน้าต่างนี้ไปทำอย่างอื่นก่อนได้"),
        ("Installing Fairy", "You can minimize this window and do other things"),
    ),
    "load": (
        ("กำลังโหลด AI มาไว้ในเครื่อง", "ย่อหน้าต่างนี้ไปทำอย่างอื่นก่อนได้"),
        ("Bringing the AI to this PC", "You can minimize this window and do other things"),
    ),
    "end": (("Fairy พร้อมแล้ว", ""), ("Fairy is ready", "")),
}
COLUMNS = (
    ("AI สำหรับคุย", "AI to talk with"),
    ("AI สำหรับคุมหน้าจอ", "AI to work the screen"),
    ("AI สำหรับฟังเสียงพูดไทย", "AI that hears Thai"),
)
WHERE = ("ติดตั้งที่", "Install to")
HELLO = ("สวัสดีค่ะ ให้ช่วยอะไรดีคะ", "Hello! How can I help?")
ISLAND = ("Fairy อยู่ขอบบนของจอ ชี้แล้วพิมพ์ได้เลย", "Fairy sits at the top of the screen: point and type")
TRAY = ("หน้าต่างใหญ่เปิดจากไอคอนนี้", "This icon opens the big window")

MIC = (("rect", 9, 3, 6, 11, 3), ("arc", 5, 4, 14, 14, 180, 180), ("line", 12, 18, 12, 21))
ARROW = (("shape", 5, 3, 19, 11, 13, 13, 10, 19),)
LOCK = (
    ("rect", 5, 11, 14, 9, 2),
    ("arc", 8, 4, 8, 8, 0, 180),
    ("line", 8, 8, 8, 11),
    ("line", 16, 8, 16, 11),
)
SPEECH = (("shape", 4, 5, 20, 5, 20, 16, 9, 16, 4, 20),)
TICK = (("open", 5, 12.5, 9.5, 17, 19, 7.5),)
DOT = (("rect", 6, 6, 12, 12, 6),)


def stick(size: int) -> Image.Image:
    """The user's picture for the program and the installer: Fairy's USB stick."""
    with Image.open(Path(__file__).with_name("icon.png")) as icon:
        return icon.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)


def tone(color: str, alpha=1.0) -> QColor:
    made = QColor(color)
    made.setAlphaF(alpha)
    return made


def font(px: float, weight="Regular") -> QFont:
    named = {"Regular": 400, "Medium": 500, "SemiBold": 600}[weight]
    made = QFont("IBM Plex Sans Thai")
    made.setPixelSize(100)
    made.setWeight(QFont.Weight(named))
    made.setPointSizeF(px * 0.75)  # Offscreen counts 96 dots an inch; a pixel size must be whole
    made.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return made


class Sheet:
    """One picture, drawn in the sizes of the design and saved at one scale."""

    def __init__(self, width: float, height: float, step: int, back: str | None = SHELL):
        self.k = step / 100
        self.image = QImage(
            int(width * self.k + 0.5), int(height * self.k + 0.5), QImage.Format.Format_ARGB32
        )
        self.image.fill(tone(back) if back else Qt.GlobalColor.transparent)
        self.image.setDotsPerMeterX(3780)
        self.image.setDotsPerMeterY(3780)
        self.pen = QPainter(self.image)
        self.pen.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )
        self.pen.scale(self.k, self.k)

    def box(self, x, y, w, h, radius, fill=None, line=None, width=1.0):
        inset = width / 2 if line else 0
        self.pen.setPen(QPen(tone(line), width) if line else Qt.PenStyle.NoPen)
        self.pen.setBrush(
            fill if isinstance(fill, QBrush) else tone(fill) if fill else Qt.BrushStyle.NoBrush
        )
        place = QRectF(x + inset, y + inset, w - 2 * inset, h - 2 * inset)
        self.pen.drawRoundedRect(place, radius - inset, radius - inset)

    def words(self, text, x, middle, px, color=TEXT, weight="Regular", align="left", room=None):
        """Text centred on a line at height `middle`; too long for its room is an error of the design."""
        used = font(px, weight)
        size = QFontMetricsF(used)
        wide = size.horizontalAdvance(text)
        if room is not None and wide > room:
            raise ValueError(f"{text!r} needs {wide:.0f} of {room} pixels")
        left = {"left": x, "right": x - wide, "middle": x - wide / 2}[align]
        self.pen.setFont(used)
        self.pen.setPen(tone(color))
        self.pen.drawText(QPointF(left, middle + px * 0.36), text)
        return wide

    def icon(self, parts, x, y, size, color=CYAN, width=1.8):
        """Line art made on a 24 x 24 grid."""
        self.pen.save()
        self.pen.translate(x, y)
        self.pen.scale(size / 24, size / 24)
        line = QPen(tone(color), width)
        line.setCapStyle(Qt.PenCapStyle.RoundCap)
        line.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        self.pen.setPen(line)
        self.pen.setBrush(Qt.BrushStyle.NoBrush)
        for kind, *at in parts:
            if kind == "rect":
                self.pen.drawRoundedRect(QRectF(*at[:4]), at[4], at[4])
            elif kind == "arc":
                self.pen.drawArc(QRectF(*at[:4]), at[4] * 16, at[5] * 16)
            elif kind == "line":
                self.pen.drawLine(QPointF(*at[:2]), QPointF(*at[2:]))
            else:
                path = QPainterPath(QPointF(*at[:2]))
                for n in range(2, len(at), 2):
                    path.lineTo(*at[n : n + 2])
                if kind == "shape":
                    path.closeSubpath()
                self.pen.drawPath(path)
        self.pen.restore()

    def stick(self, x, y, size):
        dots = round(size * self.k)
        data = stick(dots)
        picture = QImage(data.tobytes(), dots, dots, dots * 4, QImage.Format.Format_RGBA8888).copy()
        self.pen.drawImage(QRectF(x, y, size, size), picture)

    def crop(self, *place):
        self.pen.end()
        self.image = self.image.copy(*(int(n * self.k + 0.5) for n in place))

    def save(self, path: Path):
        self.pen.end()
        if not self.image.save(str(path)):
            raise OSError(path)


def rail(step: int) -> Sheet:
    """The left side: Fairy's stick in its orbit. The installer draws the bright arcs on top."""
    width, height = RAIL
    sheet = Sheet(width, height, step, "#0B1226")
    for x, y, radius, color, alpha in (
        (152, 229, 250, "#306EFF", 0.50),
        (55, 626, 377, VIOLET, 0.36),
    ):
        light = QRadialGradient(QPointF(x, y), radius)
        light.setColorAt(0, tone(color, alpha))
        light.setColorAt(1, tone(color, 0))
        sheet.pen.fillRect(QRectF(0, 0, width, height), QBrush(light))
    seed = 7

    def dice():
        nonlocal seed
        seed = seed * 16807 % 2147483647
        return seed / 2147483647

    sheet.pen.setPen(Qt.PenStyle.NoPen)
    for _ in range(34):
        x, y, radius = dice() * width, dice() * height, 0.5 + dice()
        color = CYAN if dice() < 0.6 else VIOLET
        sheet.pen.setBrush(tone(color, 0.2 + dice() * 0.5))
        sheet.pen.drawEllipse(QPointF(x, y), radius, radius)
    middle = QPointF(152, 172)
    sheet.pen.setBrush(Qt.BrushStyle.NoBrush)
    sheet.pen.setPen(QPen(tone(VIOLET, 0.32), 2))
    sheet.pen.drawEllipse(middle, 118, 118)
    sheet.pen.setPen(QPen(tone(CYAN, 0.5), 1.2))
    for n in range(60):
        way = QPointF(math.cos(n * math.pi / 30), math.sin(n * math.pi / 30))
        sheet.pen.drawLine(middle + way * 133, middle + way * 139)
    sheet.stick(52, 72, 200)
    return sheet


def button(step: int, main: bool, text: str) -> Sheet:
    weight, side = ("SemiBold", 27) if main else ("Regular", 21)
    wide = QFontMetricsF(font(15, weight)).horizontalAdvance(text) + 2 * side
    sheet = Sheet(math.ceil(wide), 43, step)
    sheet.box(0, 0, math.ceil(wide), 43, 10, CYAN if main else SURFACE, None if main else LINE)
    sheet.words(text, math.ceil(wide) / 2, 21.5, 15, INK if main else TEXT, weight, "middle")
    return sheet


def mark(sheet: Sheet, x, y, on: bool, square: bool):
    """The round or square mark of a choice."""
    if square:
        sheet.box(x, y, 18, 18, 4, CYAN if on else "#1C2742", None if on else "#5C6A8A", 1.5)
        if on:
            sheet.icon(TICK, x + 1, y + 1, 16, INK, 3)
    else:
        sheet.box(x, y, 18, 18, 9, "#0E1B30" if on else "#1C2742", CYAN if on else "#5C6A8A", 1.5)
        if on:
            sheet.box(x + 4.5, y + 4.5, 9, 9, 4.5, CYAN)


def card(step, lang, name, state, best, sizes) -> Sheet:
    kind, *said = CARDS[name]
    title, about = said[lang]
    height = 86 if best else 64
    sheet = Sheet(CARD, height, step)
    on, no = state == "on", state == "no"
    if no:
        sheet.pen.setOpacity(0.62)
        about = FULL[lang]
    sheet.box(
        0, 0, CARD, height, 13, CHOSEN if on else SURFACE, CYAN if on else LINE, 2 if on else 1
    )
    top = 0
    if best:
        wide = QFontMetricsF(font(12.5, "SemiBold")).horizontalAdvance(BEST[lang]) + 20
        sheet.box(45, 10, wide, 20, 9, CYAN)
        sheet.words(BEST[lang], 55, 20, 12.5, INK, "SemiBold")
        top = 22
    mark(sheet, 15, top + 13, on, name == "voice")
    size = f"{sizes[kind] / 1e9:.1f} GB" if kind else ""
    sheet.words(title, 45, top + 21.5, 15, TEXT, "SemiBold", room=175)
    sheet.words(size, CARD - 15, top + 21.5, 15, TEXT, "Medium", "right")
    sheet.words(about, 45, top + 42, 13.5, MUTED, room=CARD - 45 - 8)
    return sheet


def check(step, text, on) -> Sheet:
    wide = math.ceil(29 + QFontMetricsF(font(15)).horizontalAdvance(text)) + 2
    sheet = Sheet(wide, 26, step)
    mark(sheet, 0, 4, on, True)
    sheet.words(text, 29, 13, 15)
    return sheet


def screen(sheet: Sheet, lang: int, y: float) -> None:
    """The last page's small screen: where Fairy is found."""
    width, height = 628, 178
    pen = sheet.pen
    pen.save()
    pen.translate(34, y)
    shape = QPainterPath()
    shape.addRoundedRect(QRectF(0.5, 0.5, width - 1, height - 1), 14, 14)
    pen.setClipPath(shape)
    shade = QLinearGradient(QPointF(0, 0), QPointF(width * 0.4, height * 1.2))
    shade.setColorAt(0, tone("#1C2A55"))
    shade.setColorAt(1, tone("#10182F"))
    pen.fillRect(QRectF(0, 0, width, height), QBrush(shade))
    pen.fillRect(QRectF(0, height - 27, width, 27), tone(SHELL))
    wide = QFontMetricsF(font(13)).horizontalAdvance(HELLO[lang]) + 56
    left = (width - wide) / 2
    sheet.box(left, 11, wide, 35, 17.5, "#000000")
    sheet.stick(left + 8, 16, 25)
    sheet.words(HELLO[lang], left + 41, 28.5, 13)
    sheet.words(ISLAND[lang], width / 2, 68, 13.5, "#D5DCEC", align="middle", room=width - 40)
    sheet.words(TRAY[lang], width - 15, height - 48, 13.5, "#D5DCEC", align="right")
    sheet.words("09:41", width - 14, height - 13.5, 12, "#B9C4DB", align="right")
    sheet.stick(width - 75, height - 22, 17)
    sheet.box(width - 77, height - 24, 21, 21, 6, None, CYAN, 2)
    pen.setClipping(False)
    pen.setPen(QPen(tone(LINE), 1))
    pen.setBrush(Qt.BrushStyle.NoBrush)
    pen.drawPath(shape)
    pen.restore()


def page(step: int, lang: int, name: str) -> Sheet:
    """The right side of one page: all that never changes on it."""
    sheet = Sheet(*PAGE, step)
    title, about = HEADS[name][lang]
    sheet.words(title, 34, 44, 27, TEXT, "SemiBold", room=628)
    sheet.words(about, 34, 79, 15, MUTED, room=628)
    if name == "start":
        for n, (parts, said) in enumerate(zip((MIC, ARROW, LOCK), ABILITIES, strict=True)):
            y = 138 + n * 60
            sheet.box(34, y - 20, 40, 40, 12, SURFACE)
            sheet.icon(parts, 43, y - 11, 22, width=1.7)
            sheet.words(said[lang][0], 88, y - 10, 15, TEXT, "SemiBold")
            sheet.words(said[lang][1], 88, y + 10, 13.5, MUTED, room=574)
        sheet.box(34, 305, 628, 1, 0, LINE)
        sheet.words(WHERE[lang], 34, 336, 14, MUTED)
    elif name == "pick":
        for parts, said, x, y in zip(
            (SPEECH, ARROW, MIC), COLUMNS, (34, 358, 358), (151, 151, 355), strict=True
        ):
            sheet.icon(parts, x, y - 9, 18)
            sheet.words(said[lang], x + 26, y, 15, TEXT, "SemiBold", room=CARD - 26)
    elif name == "end":
        screen(sheet, lang, 111)
    return sheet


def window(folder: Path, sizes: dict[str, int]) -> None:
    """Every picture of the install window. sizes: bytes to download for each kind of card."""
    app = QGuiApplication.instance() or QGuiApplication([])
    for file in sorted(FONTS.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(file))
    for step in STEPS:

        def keep(sheet, name, step=step):
            sheet.save(folder / f"{step}-{name}.png")

        keep(rail(step), "x-rail")
        for n in range(1, 5):
            strip = rail(step)
            for bar in range(4):
                strip.box(72 + bar * 42, 572, 34, 4, 2, CYAN if bar < n else "#33405E")
            strip.crop(72, 572, 160, 4)
            keep(strip, f"x-at-{n}")
        for name, parts, color in (
            ("done", TICK, CYAN),
            ("now", DOT, CYAN),
            ("wait", DOT, "#47526E"),
        ):
            sign = Sheet(22, 22, step)
            sign.icon(parts, 0, 0, 22, color, 2)
            keep(sign, f"x-job-{name}")
        for name, color in (("full", CYAN), ("track", "#1B2742")):
            bar = Sheet(592, 6, step)
            bar.box(0, 0, 592, 6, 3, color)
            keep(bar, f"x-bar-{name}")
        for lang, code in enumerate(("th", "en")):
            for name, (main, *said) in BUTTONS.items():
                keep(button(step, main, said[lang]), f"{code}-btn-{name}")
            for name, said in LINKS.items():
                wide = math.ceil(QFontMetricsF(font(14)).horizontalAdvance(said[lang])) + 2
                link = Sheet(wide, 26, step)
                link.words(said[lang], wide - 1, 13, 14, CYAN, align="right")
                keep(link, f"{code}-link-{name}")
            for name, said in CHECKS.items():
                for on in (True, False):
                    keep(
                        check(step, said[lang], on), f"{code}-check-{name}-{'on' if on else 'off'}"
                    )
            for name in HEADS:
                keep(page(step, lang, name), f"{code}-page-{name}")
            for name in CARDS:
                for state in ("on", "off", "no"):
                    keep(card(step, lang, name, state, False, sizes), f"{code}-card-{name}-{state}")
                    if state != "no" and name != "voice":
                        keep(
                            card(step, lang, name, state, True, sizes),
                            f"{code}-card-{name}-{state}-best",
                        )
    del app


def make(folder: Path, sizes: dict[str, int]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.png"):
        old.unlink()
    window(folder, sizes)
    stick(174).save(folder / "small.png")
    stick(256).save(folder / "fairy.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
