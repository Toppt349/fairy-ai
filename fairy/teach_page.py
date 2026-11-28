"""The "สิ่งที่ Fairy ถูกสอน" page: a map of what a message passes through, with the words Fairy really has behind each box.

Read only. Every box is filled from the app's own settings and prompts when the page is opened, never by asking a model.
"""

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QGridLayout,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from . import routing
from .agent import SYSTEM
from .appearance import glass, glass_edge, scaled
from .widgets import label

STACK_BELOW = 900  # Page width under which the text goes under the map

# key: (row, column, column span, colour, title)
NODES = {
    "message": (0, 1, 2, "accent", "ข้อความของคุณ"),
    "words": (1, 1, 2, "violet", "คำที่สอน"),
    "route": (2, 1, 2, "accent", "เลือกเครื่องมือ"),
    "persona": (3, 0, 2, "violet", "บุคลิกและคำสั่งหลัก"),
    "screen": (3, 2, 2, "danger", "กฎคุมหน้าจอ"),
    "memory": (4, 0, 2, "violet", "ความจำ"),
    "ask": (4, 2, 2, "danger", "ถามก่อน"),
    "model": (5, 0, 2, "accent", "โมเดลแชต"),
    "answer": (6, 1, 2, "accent", "คำตอบ / ผลงาน"),
}
EDGES = (
    ("message", "words"),
    ("words", "route"),
    ("route", "persona"),
    ("route", "screen"),
    ("persona", "memory"),
    ("screen", "ask"),
    ("memory", "model"),
    ("model", "answer"),
    ("ask", "answer"),
)
ON = {True: "เปิด", False: "ปิด"}


def contents(main) -> dict[str, tuple[str, str]]:
    """(short line for the box, full text for the reading panel) of every node, from the app as it is now."""
    store, profile = main.store, main.profile
    aliases = store.aliases()
    memories = store.memories()
    persona = store.persona()
    control = store.preference("desktop_control") == "1"
    web = store.preference("web_mode", "auto")
    consent = store.preference("web_consent", "0") == "1"
    where = "ในเครื่อง" if profile.local else "ออนไลน์"
    route = main.last_route.explain() if main.last_route else "ยังไม่มีข้อความในการเปิดครั้งนี้"
    return {
        "message": (
            "พิมพ์ หรือพูด",
            "ข้อความจากช่องแชต Fairy Island หรือเสียง เข้าทางเดียวกัน",
        ),
        "words": (
            f"{len(aliases)} คำ",
            "\n".join(f"“{heard}”  →  “{meant}”" for _, heard, meant, _ in aliases)
            or "ยังไม่มีคำที่สอน",
        ),
        "route": (
            "กฎในแอป ไม่ใช้โมเดล",
            "ลำดับการตรวจ (ตัวแรกที่ตรงได้งาน):\n"
            + " → ".join(routing.KINDS)
            + f"\n\nข้อความล่าสุด: {route}\n\n{routing.__doc__}",
        ),
        "persona": (
            f"คำเรียก: {persona.title('th') or 'ตามบริบท'}",
            persona.instructions(),
        ),
        "memory": (
            f"{len(memories)} เรื่อง",
            "\n".join(f"• {text}" for _, text, _, _ in memories) or "ยังไม่มีความจำ",
        ),
        "screen": ("คำสั่งที่โมเดลคุมจอได้รับ", SYSTEM),
        "ask": (
            f"คุมจอ: {ON[control]}",
            f"ควบคุมหน้าจอ: {ON[control]}\n"
            f"เปิดแอปตามคำสั่ง: {ON[store.preference('desktop_launch') == '1']}\n"
            f"โหมดค้นเว็บ: {web}\n"
            f"อนุญาตให้ค้นเว็บ: {ON[consent]}\n"
            f"สิทธิ์กล้อง: {main.camera.privacy.mode}\n\n"
            "ปุ่มที่ชื่อเสี่ยง (ลบ จ่ายเงิน ส่งข้อความ ยืนยัน) และช่องรหัสผ่าน Fairy ให้คุณกดเอง",
        ),
        "model": (
            f"{profile.model or 'ยังไม่ได้เลือก'} · {where}",
            f"ผู้ให้บริการ: {profile.provider.value}\nโมเดล: {profile.model or '—'}\n"
            f"ที่อยู่: {profile.endpoint}\nทำงาน: {where}",
        ),
        "answer": (
            "แชต Island และเสียง",
            "คำตอบแสดงในแชตและ Fairy Island งานคุมจอรายงานทีละขั้น",
        ),
    }


class TeachMap(QWidget):
    """The boxes in a grid, joined by curves drawn behind them."""

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.boxes: dict[str, QPushButton] = {}
        grid = QGridLayout(self)
        grid.setContentsMargins(12, 8, 12, 8)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(18)
        for column in range(4):
            grid.setColumnStretch(column, 1)
        for key, (line, column, span, colour, _title) in NODES.items():
            box = QPushButton()
            box.setCheckable(True)
            box.setAutoExclusive(True)
            box.setCursor(Qt.CursorShape.PointingHandCursor)
            box.setProperty("tone", colour)
            box.setMinimumHeight(58)
            box.clicked.connect(lambda _=False, chosen=key: page.choose(chosen))
            grid.addWidget(box, line, column, 1, span)
            self.boxes[key] = box
        grid.setRowStretch(grid.rowCount(), 1)

    def paintEvent(self, event):
        colors = self.page.main.colors
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for source, target in EDGES:
            a, b = self.boxes[source].geometry(), self.boxes[target].geometry()
            start = QPointF(a.center().x(), a.bottom() + 1)
            end = QPointF(b.center().x(), b.top())
            bend = (end.y() - start.y()) / 2
            path = QPainterPath(start)
            path.cubicTo(start + QPointF(0, bend), end - QPointF(0, bend), end)
            lit = self.page.chosen in (source, target)
            colour = QColor(colors.accent)
            colour.setAlpha(255 if lit else 80)
            painter.setPen(QPen(colour, 2.4 if lit else 1.6))
            painter.drawPath(path)
            painter.setBrush(colour)
            painter.drawEllipse(end, 3, 3)
            painter.setBrush(Qt.BrushStyle.NoBrush)


class TeachPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.chosen = "message"
        self.data: dict[str, tuple[str, str]] = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)
        intro = label("กดที่ช่องเพื่ออ่านสิ่งที่เขียนไว้จริงในแอป หน้านี้ดูอย่างเดียว ไม่แก้อะไร", muted=True)
        intro.setWordWrap(True)
        root.addWidget(intro)
        self.body = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.body.setSpacing(14)
        root.addLayout(self.body, 1)
        self.map = TeachMap(self)
        scroll = QScrollArea()
        scroll.setObjectName("teachScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.map.setObjectName("teachMap")
        scroll.setWidget(self.map)
        self.body.addWidget(scroll, 3)
        panel = QFrame()
        panel.setObjectName("teachPanel")
        column = QVBoxLayout(panel)
        column.setContentsMargins(16, 14, 16, 14)
        self.title = label("", strong=True)
        column.addWidget(self.title)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setAccessibleName("ข้อความของช่องที่เลือก")
        column.addWidget(self.text, 1)
        self.body.addWidget(panel, 2)
        self.restyle()

    def refresh(self) -> None:
        self.data = contents(self.main)
        for key, box in self.map.boxes.items():
            title = NODES[key][4]
            short = self.data[key][0].replace("&", "&&")
            box.setText(f"{title}\n{short}")
            box.setAccessibleName(f"{title}: {self.data[key][0]}")
            box.setToolTip(self.data[key][0])
        self.choose(self.chosen)

    def choose(self, key: str) -> None:
        self.chosen = key
        self.map.boxes[key].setChecked(True)
        self.title.setText(NODES[key][4])
        self.text.setPlainText(self.data[key][1])
        self.map.update()

    def restyle(self) -> None:
        c = self.main.colors
        boxes = "".join(
            f'#teachMap QPushButton[tone="{tone}"] {{ border-left: 4px solid {getattr(c, tone)}; }}'
            for tone in ("accent", "violet", "danger")
        )
        css = f"""
            #teachScroll, #teachMap {{ background: transparent; }}
            #teachMap QPushButton {{ background: {glass(c)}; color: {c.text}; border: 1px solid {glass_edge(c)};
                border-radius: 14px; padding: 6px 14px; min-height: 44px; text-align: left; }}
            #teachMap QPushButton:hover {{ background: {c.hover}; }}
            {boxes}
            #teachMap QPushButton:checked, #teachMap QPushButton:focus {{
                background: {c.hover}; border-top: 1px solid {c.accent}; border-right: 1px solid {c.accent};
                border-bottom: 1px solid {c.accent}; }}
            #teachPanel {{ background: {glass(c)}; border: 1px solid {glass_edge(c)}; border-radius: 16px; }}
            #teachPanel QPlainTextEdit {{ background: transparent; border: none; color: {c.text}; }}
        """
        self.setStyleSheet(scaled(css, getattr(self.main, "text_scale", 1.0)))
        self.map.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.body.setDirection(
            QBoxLayout.Direction.TopToBottom
            if self.width() < STACK_BELOW
            else QBoxLayout.Direction.LeftToRight
        )
