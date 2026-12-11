"""The "กล้องและการมองเห็น — Fairy Vision" page: the live picture, the controls, the privacy settings and the audit trail."""

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QBoxLayout,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ..appearance import glass, glass_edge, rgba, scaled
from ..widgets import Fold, Select, Toggle, button, label
from .analysis import CHOOSABLE, LAYER_MODELS, LAYER_NAMES, LAYERS, PROFILES, describe_fingers
from .camera import FRAME_RATES, RESOLUTIONS
from .gestures import gesture_name
from .handcontrol import AIM_POINTS_TH, CLICK_GUIDE_TH, CLICK_MODES_TH, DWELL_DOUBLE_TH
from .models import MODELS, VLM_KEYS, Downloader, total_megabytes
from .objects import summary as object_summary
from .privacy import PERMISSIONS
from .service import ERRORS

RESOLUTION_NAMES = {
    "320x240": "320×240 (เบาที่สุด)",
    "640x480": "640×480 (แนะนำ)",
    "1280x720": "1280×720 (คมกว่า ใช้เครื่องมากกว่า)",
}
PERMISSION_NAMES = {
    "ask": "ถามทุกครั้งก่อนเปิดกล้อง (แนะนำ)",
    "always": "อนุญาตเสมอ",
    "never": "ไม่อนุญาตเลย",
}
HAND_MAPPINGS = {
    "aim_point": ("จุดที่ใช้เลื่อนเมาส์", AIM_POINTS_TH),
    "left_click": ("ท่าคลิกซ้าย", CLICK_MODES_TH),
    "pinch": (
        "จีบสั้น (โป้ง+ชี้)",
        {"left": "คลิกซ้าย", "right": "คลิกขวา", "none": "ปิด ไม่ทำอะไร"},
    ),
    "drag": ("ท่าจับลาก", {"on": "จีบโป้ง + ชี้ค้าง", "fist": "กำมือค้าง · คลายมือเพื่อวาง", "off": "ปิด"}),
    "pinch_middle": (
        "ท่าจีบรอง",
        {
            "right": "โป้ง + กลาง · คลิกขวา",
            "ring_right": "โป้ง + นาง · คลิกขวา",
            "left": "โป้ง + กลาง · คลิกซ้าย",
            "none": "ปิด",
        },
    ),
    "two_fingers": (
        "ท่าเลื่อนขึ้น–ลง",
        {"scroll": "ชูสองนิ้วแล้วขยับมือ", "side_swipe": "หันฝ่ามือด้านข้างแล้วปัด", "none": "ปิด"},
    ),
    "fist": ("กำมือค้างไว้", {"pause": "หยุดชั่วคราว", "none": "ไม่ทำอะไร"}),
    "palm": ("แบมือค้างไว้", {"resume": "เริ่มต่อ", "none": "ไม่ทำอะไร"}),
    "move": (
        "เคอร์เซอร์เคลื่อนที่เมื่อ",
        {"any": "เลื่อนตามจุดที่เลือกเมื่อเห็นมือ", "point": "ชูนิ้วที่เลือกหรือแบมือถ้าเลือกฝ่ามือ"},
    ),
    "two_hands": ("สองมือแยก/เข้าหากัน", {"none": "ไม่ทำอะไร", "zoom": "ซูม (Ctrl + ล้อเมาส์)"}),
}
ACTIONS = {
    "open": "เปิดกล้อง",
    "close": "ปิดกล้อง",
    "denied": "ไม่อนุญาต",
    "permission": "ตั้งค่าสิทธิ์",
    "error": "ผิดพลาด",
    "snapshot": "ถ่ายภาพ",
    "save": "บันทึกภาพ",
    "switch": "เปลี่ยนค่า",
    "settings": "ตั้งค่า",
}
PROMISES = (
    "ไม่เปิดกล้องเองโดยไม่ได้รับอนุญาต และมีกล้องเล็กข้าง Fairy Island กับจุดแดงบอกทุกครั้งที่เปิด",
    "ไม่บันทึกวิดีโอ ไม่เก็บภาพอัตโนมัติ (ภาพอยู่ในหน่วยความจำเท่านั้น และหายเมื่อปิดกล้อง)",
    "ไม่ส่งภาพออกอินเทอร์เน็ต (ส่วนให้ AI อธิบายภาพยังไม่เปิดใช้ และจะถามก่อนเสมอเมื่อมี)",
    "ปิดได้ทันทีด้วยปุ่ม × ข้าง Island หรือปุ่ม “ปิดกล้อง” ในหน้านี้",
)


def place(
    point, mirrored: bool, left: float, top: float, width: float, height: float
) -> tuple[float, float]:
    """Where a landmark (0..1 in the mirror view) falls on the shown picture, which may not be mirrored."""
    x = point[0] if mirrored else 1.0 - point[0]
    return left + x * width, top + point[1] * height


HAND_SIDES = {"Left": "มือซ้าย", "Right": "มือขวา"}
_LINES: dict | None = None


def lines() -> dict:
    """The lines drawn between landmarks (loaded once; empty if MediaPipe is not there)."""
    global _LINES
    if _LINES is None:
        try:
            from .trackers import connections

            _LINES = connections()
        except Exception:
            _LINES = {"hand": [], "pose": [], "face": []}
    return _LINES


DOWNLOADABLE = ("gestures", "pose", "face", "objects")  # hands come inside the gesture file


class Preview(QWidget):
    """The picture, drawn with rounded corners, with a red chip while the camera is on."""

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.image = None
        self.setMinimumSize(420, 315)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName("ภาพสดจากกล้อง")

    def show_image(self, image) -> None:
        self.image = image
        self.update()

    def paintEvent(self, event) -> None:
        camera = self.page.camera
        colors = self.page.main.colors
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        frame = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        shape = QPainterPath()
        shape.addRoundedRect(frame, 20, 20)
        painter.fillPath(shape, QColor(colors.sidebar))
        live = camera.state == "live" and self.image is not None
        if live:
            painter.save()
            painter.setClipPath(shape)
            fitted = self.image.scaled(
                self.rect().size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            left, top = (self.width() - fitted.width()) / 2, (self.height() - fitted.height()) / 2
            painter.drawImage(QPointF(left, top), fitted)
            self.draw_overlay(painter, left, top, fitted.width(), fitted.height())
            painter.restore()
        else:
            painter.setPen(QColor(colors.muted))
            font = QFont(self.font())
            font.setPixelSize(15)
            painter.setFont(font)
            painter.drawText(frame, int(Qt.AlignmentFlag.AlignCenter), self.message())
        painter.setPen(QPen(QColor(rgba(colors.accent, 0.5)), 1.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(frame, 20, 20)
        if camera.active:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 0, 0, 140))
            painter.drawRoundedRect(QRectF(14, 14, 128, 28), 14, 14)
            painter.setBrush(QColor(255, 82, 96))
            painter.drawEllipse(QPointF(30, 28), 5, 5)
            font = QFont(self.font())
            font.setPixelSize(13)
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(
                QRectF(42, 14, 100, 28), int(Qt.AlignmentFlag.AlignVCenter), "กล้องเปิดอยู่"
            )

    def draw_overlay(self, painter, left, top, width, height) -> None:
        """Hand, body and face points over the picture, only for the layers that are on and only if lines are wanted."""
        vision = self.page.camera.vision
        found = vision.last
        inspection = self.page.camera.hands.inspection
        overlay = vision.overlay
        if found is None or not (overlay or inspection):
            return
        mirrored = (
            self.page.camera.mirror
        )  # The points are in the mirror view; the picture may not be

        def at(point):
            return QPointF(*place(point, mirrored, left, top, width, height))

        painter.setBrush(Qt.BrushStyle.NoBrush)
        if overlay and "pose" in found.layers and found.pose is not None:
            painter.setPen(QPen(QColor(168, 139, 255, 230), 2.4))
            points = found.pose.points
            for start, end in lines()["pose"]:
                if min(points[start][2], points[end][2]) > 0.5:
                    painter.drawLine(at(points[start]), at(points[end]))
        if overlay and "face" in found.layers and found.face is not None:
            painter.setPen(QPen(QColor(98, 230, 255, 150), 1.2))
            points = found.face.points
            for start, end in lines()["face"]:
                painter.drawLine(at(points[start]), at(points[end]))
        if overlay and "objects" in found.layers:
            held = {item.track_id for item, _ in found.holding}
            for item in found.objects:
                corner_a, corner_b = at((item.box[0], item.box[1])), at((item.box[2], item.box[3]))
                rectangle = QRectF(corner_a, corner_b).normalized()
                colour = (
                    QColor(255, 196, 87, 240)
                    if item.track_id in held
                    else QColor(120, 255, 170, 220)
                )
                painter.setPen(QPen(colour, 2.4))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(rectangle, 6, 6)
                self.tag(
                    painter,
                    QPointF(rectangle.center().x(), rectangle.top() + 22),
                    f"{item.label_th} {item.score * 100:.0f}%",
                )
        reading = inspection.reading if inspection else None
        if "hands" in found.layers and not (reading and reading.status == "stale"):
            for hand in found.hands:
                painter.setPen(QPen(QColor(98, 230, 255, 235), 2.6))
                for start, end in lines()["hand"]:
                    painter.drawLine(at(hand.points[start]), at(hand.points[end]))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#FFFFFF"))
                for point in hand.points:
                    painter.drawEllipse(at(point), 3.0, 3.0)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                if hand.stable:
                    self.tag(
                        painter, at(min(hand.points, key=lambda p: p[1])), gesture_name(hand.stable)
                    )

    def tag(self, painter, above, text: str) -> None:
        font = QFont(self.font())
        font.setPixelSize(14)
        font.setBold(True)
        painter.setFont(font)
        box = painter.fontMetrics().boundingRect(text).adjusted(-8, -3, 8, 3)
        box.moveCenter(QPointF(above.x(), above.y() - 22).toPoint())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 170))
        painter.drawRoundedRect(QRectF(box), 9, 9)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(box, int(Qt.AlignmentFlag.AlignCenter), text)

    def message(self) -> str:
        camera = self.page.camera
        if camera.state == "error":
            return ERRORS.get(camera.detail, "กล้องมีปัญหา") + "\n\nกด “เปิดกล้อง” เพื่อลองใหม่"
        if camera.state == "opening":
            return "กำลังเปิดกล้อง…"
        if camera.state == "reconnecting":
            return "กล้องหลุด กำลังเชื่อมต่อใหม่…"
        if camera.detail == "denied":
            return "ยังไม่ได้เปิดกล้อง เพราะไม่ได้รับอนุญาต"
        return "กล้องปิดอยู่\nกด “เปิดกล้อง” เมื่อพร้อม"


def narrow(select: Select) -> Select:
    """A drop-down that is as wide as its column allows, not as wide as its longest item."""
    select.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    select.setMinimumContentsLength(8)
    select.setSizePolicy(QSizePolicy.Policy.Ignored, select.sizePolicy().verticalPolicy())
    return select


def card(title: str, shown=False) -> tuple[QFrame, QVBoxLayout]:
    """A group of settings under a title that folds it away."""
    frame = QFrame()
    frame.setObjectName("visionCard")
    outside = QVBoxLayout(frame)
    outside.setContentsMargins(16, 14, 16, 14)
    outside.setSpacing(8)
    heading, body = label("", strong=True), QWidget()
    outside.addWidget(heading)
    outside.addWidget(body)
    column = QVBoxLayout(body)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(8)
    Fold(heading, body, title, shown=shown)
    return frame, column


def row(text: str, widget) -> QHBoxLayout:
    line = QHBoxLayout()
    line.setSpacing(10)
    name = label(text, muted=True)
    name.setWordWrap(True)  # A long name wraps instead of widening the column
    name.setMinimumWidth(96)
    line.addWidget(name)
    line.addWidget(widget, 1)
    return line


SIDE_MIN, SIDE_MAX = 400, 480
STACK_BELOW = 860  # Page width (logical pixels) under which the settings go under the picture
PREVIEW_MIN = 220  # Height the picture keeps when the page is stacked
INSPECT_PREVIEW_MIN = 176  # Keep the complete readings visible on a short, stacked page.


class VisionPage(QWidget):
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.arrange()

    def showEvent(self, event):
        super().showEvent(event)
        self.arrange()

    def arrange(self) -> None:
        """Side by side when there is room; otherwise the picture on top and the settings under it."""
        stacked = self.width() < STACK_BELOW
        preview_min = INSPECT_PREVIEW_MIN if self.camera.hands.inspection else PREVIEW_MIN
        self.preview.setMinimumHeight(preview_min if stacked else 0)
        if stacked == self.stacked:
            if stacked:
                self.side_scroll.setMinimumHeight(self.side_holder.sizeHint().height())
            return
        self.stacked = stacked
        side = self.side_scroll
        if stacked:
            self.body.setDirection(QBoxLayout.Direction.TopToBottom)
            side.setMinimumWidth(0)
            side.setMaximumWidth(16777215)
            # The page scrolls as a whole, so the settings show at their full height.
            side.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            side.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
            side.setMinimumHeight(self.side_holder.sizeHint().height())
            self.page_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        else:
            self.body.setDirection(QBoxLayout.Direction.LeftToRight)
            side.setMinimumWidth(SIDE_MIN)
            side.setMaximumWidth(SIDE_MAX)
            side.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            # Its own height wish is ignored, so the page fits the window and only the column scrolls.
            side.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Ignored)
            side.setMinimumHeight(0)
            # Side by side the settings column scrolls on its own; the page scrolls only if the picture and its
            # buttons do not fit (so the buttons are never cut off).
            self.page_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

    def __init__(self, main):
        super().__init__()
        self.main, self.camera = main, main.camera
        self.setObjectName("visionPage")
        # The whole page scrolls when it is too small to show everything (a small screen, or a large scale):
        # then the settings stack under the picture instead of running past the right edge.
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.page_scroll = QScrollArea()
        self.page_scroll.setWidgetResizable(True)
        self.page_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.page_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("feed")
        self.page_scroll.setWidget(content)
        root.addWidget(self.page_scroll)
        outer = QVBoxLayout(content)
        outer.setContentsMargins(0, 0, 8, 8)
        outer.setSpacing(10)
        self.intro = label("", muted=True)
        self.intro.setWordWrap(True)
        outer.addWidget(self.intro)
        body = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        body.setSpacing(14)
        outer.addLayout(body, 1)
        self.body = body
        self.stacked = None  # True when the settings sit under the picture

        # Left: the picture and what to do with it.
        left = QVBoxLayout()
        left.setSpacing(10)
        self.preview = Preview(self)
        left.addWidget(self.preview, 1)
        controls = QHBoxLayout()
        controls.setSpacing(8)
        self.toggle = button("เปิดกล้อง", primary=True)
        self.toggle.setMinimumHeight(40)
        self.toggle.clicked.connect(self.toggled)
        self.snap = button("ถ่ายภาพ…", quick=True)
        self.snap.setToolTip("เก็บภาพปัจจุบันเป็นไฟล์ตามที่คุณเลือก (ถ้าไม่กด จะไม่มีภาพถูกบันทึก)")
        self.snap.clicked.connect(self.take_snapshot)
        self.inspect_button = button("", quick=True)
        self.inspect_button.setMinimumHeight(34)
        self.inspect_button.clicked.connect(self.toggle_inspection)
        self.status = label("", muted=True)
        self.status.setWordWrap(True)
        controls.addWidget(self.toggle)
        controls.addWidget(self.snap)
        self.ar_button = button("มุมมอง AR", quick=True)
        self.ar_button.setToolTip("เปิดหน้าต่าง AR: ป้ายชื่อภาษาไทยบนสิ่งที่กล้องเห็น และให้ Fairy ชี้ให้")
        self.ar_button.clicked.connect(lambda: self.main.open_ar_view())
        controls.addWidget(self.ar_button)
        self.holo_button = button("โฮโลแกรม", quick=True)
        self.holo_button.setToolTip(
            "เต็มจอแบบโฮโลแกรม: ภาพกล้องสีฟ้า มือเรืองแสง และการ์ดที่จีบนิ้วหยิบย้ายได้ (Esc ปิด)"
        )
        self.holo_button.clicked.connect(lambda: self.main.open_holo())
        controls.addWidget(self.holo_button)
        controls.addWidget(self.inspect_button)
        controls.addWidget(self.status, 1)
        left.addLayout(controls)
        self.inspect_card = QFrame()
        self.inspect_card.setObjectName("visionCard")
        inspection = QVBoxLayout(self.inspect_card)
        inspection.setContentsMargins(12, 8, 12, 8)
        inspection.setSpacing(3)
        self.inspect_mode = label("")
        self.inspect_mode.setObjectName("handInspectionMode")
        self.inspect_status = label("")
        self.inspect_orientation = label("", muted=True)
        self.inspect_metrics = label("")
        self.inspect_thresholds = label("", muted=True)
        for item in (
            self.inspect_mode,
            self.inspect_status,
            self.inspect_orientation,
            self.inspect_metrics,
            self.inspect_thresholds,
        ):
            item.setWordWrap(True)
            item.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            inspection.addWidget(item)
        self.inspect_card.hide()
        left.addWidget(self.inspect_card)
        self.seen = label("", muted=True)  # What the detectors see right now
        self.seen.setWordWrap(True)
        self.seen.setAccessibleName("สิ่งที่ตรวจจับได้ตอนนี้")
        left.addWidget(self.seen)
        body.addLayout(left, 1)

        # Right: settings, privacy and the audit trail, in a column that can scroll.
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(SIDE_MIN)
        scroll.setMaximumWidth(SIDE_MAX)
        self.side_scroll = scroll
        holder = QWidget()
        holder.setObjectName("feed")
        side = QVBoxLayout(holder)
        side.setContentsMargins(0, 0, 8, 0)
        side.setSpacing(10)
        scroll.setWidget(holder)
        self.side_holder = holder
        body.addWidget(scroll)

        settings, column = card("กล้องและภาพ", shown=True)
        self.camera_select = narrow(Select())
        self.camera_select.setAccessibleName("เลือกกล้อง")
        self.camera_select.activated.connect(self.camera_chosen)
        self.refresh_button = button("ค้นหา", quick=True)
        self.refresh_button.setToolTip("ดูรายชื่อกล้องที่ Windows รู้จัก (ไม่ได้เปิดกล้อง)")
        self.refresh_button.clicked.connect(self.camera.refresh_cameras)
        column.addLayout(row("กล้อง", self.camera_select))
        scan_row = QHBoxLayout()
        scan_row.setSpacing(6)
        self.scan_button = button("ไล่หากล้องทุกตัว", quick=True)
        self.scan_button.setToolTip(
            "ลองเปิดกล้องทีละหมายเลขชั่วครู่เพื่อหาตัวที่ใช้ได้ รวมกล้องจากแอปอื่น เช่น กล้องมือถือหรือ OBS (ไม่เก็บภาพ)"
        )
        self.scan_button.clicked.connect(self.start_scan)
        scan_row.addWidget(self.refresh_button)
        scan_row.addWidget(self.scan_button)
        scan_row.addStretch(1)
        column.addLayout(scan_row)
        self.scan_note = label("", note=True)
        self.scan_note.setWordWrap(True)
        column.addWidget(self.scan_note)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("ที่อยู่กล้องเครือข่าย เช่น http://192.168.1.5:8080/video")
        self.url_input.setAccessibleName("ที่อยู่กล้องเครือข่าย")
        self.url_button = button("ใช้ที่อยู่นี้", quick=True)
        self.url_button.clicked.connect(self.use_url)
        column.addWidget(self.url_input)
        url_row = QHBoxLayout()
        url_row.addWidget(self.url_button)
        url_row.addStretch(1)
        column.addLayout(url_row)
        self.resolution = narrow(Select())
        for key in RESOLUTIONS:
            self.resolution.addItem(RESOLUTION_NAMES[key], key)
        self.resolution.setAccessibleName("ความละเอียด")
        self.resolution.activated.connect(
            lambda _: self.camera.set_option("resolution", self.resolution.currentData())
        )
        column.addLayout(row("ความละเอียด", self.resolution))
        self.fps = narrow(Select())
        for value in FRAME_RATES:
            self.fps.addItem(f"{value} เฟรมต่อวินาที", value)
        self.fps.setAccessibleName("จำนวนเฟรมต่อวินาที")
        self.fps.activated.connect(lambda _: self.camera.set_option("fps", self.fps.currentData()))
        column.addLayout(row("ความเร็ว", self.fps))
        self.mirror = Toggle("กลับซ้ายขวาเหมือนกระจก")
        self.mirror.toggled.connect(lambda on: self.camera.set_option("mirror", on))
        column.addWidget(self.mirror)
        side.addWidget(settings)

        detect, column = card("การตรวจจับ (ทำงานในเครื่อง)")
        self.layer_toggles = {}
        for layer in LAYERS:
            toggle = Toggle(LAYER_NAMES[layer])
            toggle.toggled.connect(lambda on, name=layer: self.layer_toggled(name, on))
            self.layer_toggles[layer] = toggle
            column.addWidget(toggle)
        # A switch's words do not wrap, so the long explanation sits under it where it can.
        self.vlm_toggle = Toggle("โมเดลมองภาพในเครื่อง")
        self.vlm_toggle.toggled.connect(self.vlm_toggled)
        column.addWidget(self.vlm_toggle)
        vlm_note = label("ตอบเรื่องภาพแล้วส่งให้โมเดลแชตเป็นข้อความ ภาพไม่ออกนอกเครื่อง", note=True)
        vlm_note.setWordWrap(True)
        column.addWidget(vlm_note)
        self.overlay_toggle = Toggle("แสดงเส้นและจุดบนภาพ")
        self.overlay_toggle.toggled.connect(self.camera.vision.set_overlay)
        column.addWidget(self.overlay_toggle)
        self.profile = narrow(Select())
        for key, item in ((k, PROFILES[k]) for k in CHOOSABLE):
            self.profile.addItem(f"{item.name} ({item.hertz:g} รอบ/วินาที)", key)
        self.profile.setAccessibleName("ความเร็วการตรวจจับ")
        self.profile.activated.connect(
            lambda _: self.camera.vision.set_profile(self.profile.currentData())
        )
        column.addLayout(row("ความเร็ว", self.profile))
        self.models_note = label("", note=True)
        self.models_note.setWordWrap(True)
        column.addWidget(self.models_note)
        self.download_button = button("ดาวน์โหลดโมเดล", quick=True)
        self.download_button.clicked.connect(lambda: self.ask_download(None))
        column.addWidget(self.download_button)
        self.detect_note = label("", note=True)
        self.detect_note.setWordWrap(True)
        column.addWidget(self.detect_note)
        side.addWidget(detect)

        hand_card, column = card("ควบคุมเดสก์ท็อปด้วยมือ (ทำงานในเครื่อง)")
        self.hand_toggle = Toggle("เปิดโหมดควบคุมด้วยมือ")
        self.hand_toggle.toggled.connect(self.hand_toggled)
        column.addWidget(self.hand_toggle)
        self.hand_status = label("", note=True)
        self.hand_status.setWordWrap(True)
        self.hand_status.setAccessibleName("สถานะการควบคุมด้วยมือ")
        column.addWidget(self.hand_status)
        hand_buttons = QHBoxLayout()
        self.hand_pause = button("หยุดชั่วคราว", quick=True)
        self.hand_pause.clicked.connect(self.camera.hands.toggle_pause)
        self.hand_stop = button("หยุดฉุกเฉิน", quick=True)
        self.hand_stop.setAccessibleName("หยุดควบคุมด้วยมือทันที")
        self.hand_stop.clicked.connect(self.camera.hands.emergency_stop)
        hand_buttons.addWidget(self.hand_pause)
        hand_buttons.addWidget(self.hand_stop)
        column.addLayout(hand_buttons)
        self.hand_dry = Toggle("โหมดซ้อม (ไม่ขยับเมาส์จริง)")
        self.hand_dry.toggled.connect(self.camera.hands.set_dry_run)
        column.addWidget(self.hand_dry)
        self.hand_hud = Toggle("แสดงวงแหวนและโครงมือ (HUD)")
        self.hand_hud.toggled.connect(self.camera.hands.set_hud)
        column.addWidget(self.hand_hud)
        self.hand_sensitivity, self.hand_sensitivity_value = self.slider(
            column,
            "ระยะที่ต้องขยับมือ (น้อย ↔ มาก)",
            30,
            200,
            lambda value: self.camera.hands.set_sensitivity(100 / value),
            "ความไวเมาส์",
        )
        self.hand_smooth, self.hand_smooth_value = self.slider(
            column,
            "ความนิ่ง (ตามมือไว-นิ่งขึ้น)",
            0,
            100,
            lambda value: self.camera.hands.set_smooth(value / 100),
            "ความนิ่งของเคอร์เซอร์",
        )
        self.hand_ease = narrow(Select())
        for value, name in ((0.8, "เข้มงวด (ต้องจีบชิด)"), (1.0, "ปกติ"), (1.25, "ง่าย (จีบหลวมก็นับ)")):
            self.hand_ease.addItem(name, value)
        self.hand_ease.setAccessibleName("ความง่ายของการจีบ")
        self.hand_ease.activated.connect(
            lambda _i: self.camera.hands.set_pinch_ease(self.hand_ease.currentData())
        )
        column.addLayout(row("การจีบ", self.hand_ease))
        trial_row = QHBoxLayout()
        self.hand_trial = button("ทดสอบท่าทางทีละท่า", quick=True)
        self.hand_trial.clicked.connect(self.camera.hands.start_trial)
        trial_row.addWidget(self.hand_trial)
        column.addLayout(trial_row)
        calibrate_row = QHBoxLayout()
        self.hand_calibrate = button("ปรับพื้นที่ควบคุม", quick=True)
        self.hand_calibrate.clicked.connect(self.camera.hands.calibrate)
        self.hand_reset = button("ใช้พื้นที่เริ่มต้น", quick=True)
        self.hand_reset.clicked.connect(self.camera.hands.reset_zone)
        calibrate_row.addWidget(self.hand_calibrate)
        calibrate_row.addWidget(self.hand_reset)
        column.addLayout(calibrate_row)
        self.hand_maps = {}
        for key, (text, choices) in HAND_MAPPINGS.items():
            select = narrow(Select())
            for choice, name in choices.items():
                select.addItem(name, choice)
            select.setAccessibleName(text)
            select.activated.connect(
                lambda _i, k=key, s=select: self.camera.hands.set_mapping(k, s.currentData())
            )
            self.hand_maps[key] = select
            column.addLayout(row(text, select))
            if key == "left_click":
                self.hand_click_guide = label("", note=True)
                self.hand_click_guide.setWordWrap(True)
                self.hand_click_guide.setSizePolicy(
                    QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
                )
                column.addWidget(self.hand_click_guide)
        hand_note = label(
            "เริ่มแบบหยุดชั่วคราวเสมอ แบมือค้างไว้เพื่อเริ่ม กำมือค้างไว้เพื่อหยุด "
            "ปุ่มลัดหยุดฉุกเฉิน Ctrl + Alt + H ใช้ได้ทุกที่ ภาพจากกล้องไม่ออกนอกเครื่อง",
            note=True,
        )
        hand_note.setWordWrap(True)
        column.addWidget(hand_note)
        side.addWidget(hand_card)

        privacy, column = card("ความเป็นส่วนตัว")
        self.permission = narrow(Select())
        for key in PERMISSIONS:
            self.permission.addItem(PERMISSION_NAMES[key], key)
        self.permission.setAccessibleName("สิทธิ์การเปิดกล้อง")
        self.permission.activated.connect(self.permission_chosen)
        column.addLayout(row("สิทธิ์", self.permission))
        for text in PROMISES:
            line = label("• " + text, note=True)
            line.setWordWrap(True)
            column.addWidget(line)
        side.addWidget(privacy)

        audit, column = card("ประวัติการเข้าถึงกล้อง")
        self.audit_list = QListWidget()
        self.audit_list.setObjectName("visionAudit")
        self.audit_list.setAccessibleName("ประวัติการเข้าถึงกล้อง")
        self.audit_list.setMinimumHeight(160)
        column.addWidget(self.audit_list)
        clear_row = QHBoxLayout()
        self.audit_note = label("", note=True)
        self.audit_note.setWordWrap(True)
        self.clear_button = button("ล้างประวัติ", quick=True)
        self.clear_button.clicked.connect(self.clear_audit)
        clear_row.addWidget(self.audit_note, 1)
        clear_row.addWidget(self.clear_button)
        column.addLayout(clear_row)
        side.addWidget(audit)
        side.addStretch(1)

        self.camera.state_changed.connect(self.on_state)
        self.camera.frame.connect(self.preview.show_image)
        self.camera.stats_changed.connect(lambda _s: self.refresh_status())
        self.camera.cameras_changed.connect(self.fill_cameras)
        self.camera.scanning_changed.connect(self.fill_cameras)
        self.camera.audit_changed.connect(self.fill_audit)
        self.camera.vision.result.connect(self.on_analysis)
        self.camera.vision.changed.connect(self.fill_detection)
        self.camera.hands.changed.connect(self.fill_hands)
        self.camera.hands.note.connect(self.hand_note)
        self.camera.hands.inspection_changed.connect(self.fill_inspection)
        self.downloader = None
        self.download_result = ""  # The outcome of the last download, shown for a few seconds
        self.restyle()
        self.retranslate()

    # -- look -----------------------------------------------------------------------------------------

    def restyle(self) -> None:
        c = self.main.colors
        self.setStyleSheet(
            scaled(
                f"""
                QFrame#visionCard {{ background: {glass(c)}; border: 1px solid {glass_edge(c)}; border-radius: 16px; }}
                QLabel#handInspectionMode {{ color: {c.accent}; font-weight: 600; }}
                QListWidget#visionAudit {{ background: {rgba(c.sidebar, 0.6)}; border: 1px solid {c.line}; border-radius: 12px; padding: 4px; outline: 0; }}
                QListWidget#visionAudit::item {{ padding: 5px 8px; border-radius: 7px; }}
                QWidget#feed {{ background: transparent; }}
                """,
                getattr(self.main, "text_scale", 1.0),
            )
        )

    def retranslate(self) -> None:
        self.intro.setText(
            "กล้องเปิดเมื่อคุณอนุญาตเท่านั้น ภาพอยู่ในเครื่องและไม่ถูกบันทึก "
            "เมื่อกล้องเปิดจะมีกล้องเล็กโผล่ข้าง Fairy Island พร้อมปุ่ม × ปิดทันที"
        )
        self.refresh()

    def refresh(self) -> None:
        self.fill_cameras()
        self.resolution.setCurrentIndex(max(0, self.resolution.findData(self.camera.resolution)))
        self.fps.setCurrentIndex(max(0, self.fps.findData(self.camera.fps)))
        self.mirror.blockSignals(True)
        self.mirror.setChecked(self.camera.mirror)
        self.mirror.blockSignals(False)
        self.permission.setCurrentIndex(max(0, self.permission.findData(self.camera.privacy.mode)))
        self.fill_audit()
        self.fill_detection()
        self.fill_hands()
        self.on_state(self.camera.state, self.camera.detail)
        self.fill_inspection()

    def fill_hands(self) -> None:
        hands = self.camera.hands
        controller = hands.controller
        for widget in (
            self.hand_toggle,
            self.hand_dry,
            self.hand_sensitivity,
            self.hand_smooth,
            *self.hand_maps.values(),
        ):
            widget.blockSignals(True)
        self.hand_toggle.setChecked(hands.enabled)
        self.hand_dry.setChecked(hands.inspection is not None or hands.dry_run)
        self.hand_dry.setEnabled(hands.inspection is None)
        self.hand_hud.blockSignals(True)
        self.hand_hud.setChecked(hands.hud_on())
        self.hand_hud.blockSignals(False)
        reach = round(100 / controller.settings.sensitivity)  # Percent of the standard distance
        self.hand_sensitivity.setValue(max(30, min(200, reach)))
        self.hand_sensitivity_value.setText(f"{reach}% ของระยะมาตรฐาน")
        self.hand_smooth.setValue(round(controller.settings.smooth * 100))
        self.hand_smooth_value.setText(self.smooth_name(controller.settings.smooth))
        for key, select in self.hand_maps.items():
            select.setCurrentIndex(max(0, select.findData(controller.settings.mapping[key])))
        click_mode = controller.settings.action_for("left_click")
        guide = CLICK_GUIDE_TH.get(click_mode, "เลือกท่าคลิกซ้ายที่ถนัด")
        if click_mode == "dwell":
            guide += "\n" + DWELL_DOUBLE_TH
        if click_mode != "pinch":
            guide += " · พักการซูมสองมือขณะใช้ท่านี้"
        self.hand_click_guide.setText(guide)
        pinch = self.hand_maps["pinch"]
        pinch.setItemText(
            pinch.findData("left"), "คลิกซ้าย" if click_mode == "pinch" else "ใช้ท่าคลิกซ้ายด้านบน"
        )
        self.hand_maps["two_hands"].setEnabled(click_mode == "pinch")
        fist = self.hand_maps["fist"]
        fist_drag = controller.settings.action_for("drag") == "fist"
        fist.setEnabled(not fist_drag)
        fist.setItemText(fist.findData("pause"), "พักการหยุดด้วยกำมือ" if fist_drag else "หยุดชั่วคราว")
        fist.setToolTip("กำมือใช้จับลากในโหมดนี้" if fist_drag else "")
        for widget in (
            self.hand_toggle,
            self.hand_dry,
            self.hand_sensitivity,
            self.hand_smooth,
            *self.hand_maps.values(),
        ):
            widget.blockSignals(False)
        self.hand_ease.blockSignals(True)
        self.hand_ease.setCurrentIndex(
            max(
                0,
                min(
                    range(self.hand_ease.count()),
                    key=lambda i: abs(self.hand_ease.itemData(i) - controller.settings.pinch_ease),
                ),
            )
        )
        self.hand_ease.blockSignals(False)
        for widget in (self.hand_pause, self.hand_stop, self.hand_calibrate):
            widget.setEnabled(hands.enabled)
        self.hand_trial.setEnabled(self.camera.state == "live")
        self.hand_pause.setText("เริ่มต่อ" if controller.paused else "หยุดชั่วคราว")
        if not hands.enabled:
            text = "ปิดอยู่ เมาส์ใช้ตามปกติ"
        elif hands.calibrating_until:
            text = "กำลังวัดระยะ: ขยับจุดที่ใช้เลื่อนเมาส์ไปที่มุมทั้งสี่ของจอช้า ๆ (ไม่คลิก)"
        else:
            mode = "โหมดซ้อม" if hands.inspection is not None or hands.dry_run else "ควบคุมเมาส์จริง"
            status = controller.label or "พร้อม"
            if controller.paused:
                status = "พักอยู่ กดเริ่มต่อ"
                if controller.settings.action_for("palm") == "resume":
                    status += " หรือแบมือค้าง"
            text = f"{mode} · {status}"
            if hands.prompt:
                text += " · " + hands.prompt
            if hands.coordinator.owner == "mcp":
                text += " · Fairy กำลังควบคุมหน้าจอ"
        self.hand_status.setText(text)

    def toggle_inspection(self) -> None:
        hands = self.camera.hands
        if hands.inspection is not None:
            hands.disable("จบการตรวจมือ")
        elif missing := self.camera.vision.missing_for("hands"):
            self.ask_download(None, wanted=missing)
        else:
            hands.start_inspection()

    def fill_inspection(self) -> None:
        hands = self.camera.hands
        inspection = hands.inspection
        t = self.main.t
        self.inspect_button.setText(t("hand_inspect_stop" if inspection else "hand_inspect_start"))
        active = inspection is not None
        if self.inspect_card.isHidden() == active:
            self.inspect_card.setVisible(active)
            self.arrange()
        if inspection is None:
            return
        self.inspect_mode.setText(t("hand_inspect_safe"))
        reading = inspection.reading
        status = t("hand_inspect_waiting")
        if reading is not None:
            status = (
                t(
                    "hand_inspect_status",
                    status=t(f"hand_inspect_{reading.status}"),
                    count=reading.visible_hands,
                    losses=reading.losses,
                )
                + " · "
                + t(f"hand_inspect_state_{reading.controller}")
            )
            if reading.last_action:
                action = t(f"hand_inspect_state_{reading.last_action}")
                status += " · " + t("hand_inspect_last_action", action=action)
        self.inspect_status.setText(status)
        orientation, metrics = t("hand_inspect_no_orientation"), t("hand_inspect_no_gaps")
        if reading and reading.gaps:
            side = (
                t(f"hand_inspect_{reading.side.lower()}")
                if reading.side in {"Left", "Right"}
                else reading.side
            )
            pose = [side, t(f"hand_inspect_{reading.facing}")]
            pose.append(
                t("hand_inspect_2d")
                if reading.tilt is None
                else t("hand_inspect_3d", tilt=reading.tilt)
            )
            if reading.lean:
                direction = "right" if reading.lean > 0 else "left"
                pose.append(t(f"hand_inspect_lean_{direction}", angle=abs(reading.lean)))
            orientation = " · ".join(pose)
            index, middle, ring, pinky = reading.gaps
            metrics = t("hand_inspect_gaps", index=index, middle=middle, ring=ring, pinky=pinky)
        self.inspect_orientation.setText(orientation)
        self.inspect_metrics.setText(metrics)
        pinch = hands.controller.pinch_index
        close, release = reading.thresholds if reading else (pinch.on, pinch.off)
        self.inspect_thresholds.setText(t("hand_inspect_threshold", close=close, release=release))
        if reading and reading.status == "stale":
            self.seen.clear()
            self.preview.update()

    def hand_toggled(self, on: bool) -> None:
        hands = self.camera.hands
        if on:
            if not hands.enable():
                self.fill_hands()
        else:
            hands.disable()

    def slider(self, column, text, low, high, changed, name):
        """A labelled slider with its value written beside it; returns (slider, value label)."""
        head = QHBoxLayout()
        title = label(text, muted=True)
        title.setWordWrap(True)
        value = label("", note=True)
        head.addWidget(title, 1)
        head.addWidget(value)
        column.addLayout(head)
        control = QSlider(Qt.Orientation.Horizontal)
        control.setRange(low, high)
        control.setAccessibleName(name)
        control.valueChanged.connect(changed)
        column.addWidget(control)
        return control, value

    @staticmethod
    def smooth_name(value: float) -> str:
        return "ไว" if value < 0.25 else "สมดุล" if value < 0.7 else "นิ่ง"

    def hand_note(self, text: str) -> None:
        self.detect_note.setText(text)

    def fill_cameras(self) -> None:
        self.camera_select.blockSignals(True)
        self.camera_select.clear()
        if self.camera.cameras:
            for info in self.camera.cameras:
                self.camera_select.addItem(info.name, info.index)
            self.camera_select.setCurrentIndex(
                max(0, self.camera_select.findData(self.camera.camera_index))
            )
        else:
            self.camera_select.addItem("กด “ค้นหา”", 0)
        if self.camera.camera_url:
            self.camera_select.addItem("กล้องจากเครือข่าย (URL)", "url")
            if self.camera.uses_url:
                self.camera_select.setCurrentIndex(self.camera_select.count() - 1)
        self.camera_select.blockSignals(False)
        scanning = self.camera.scanner is not None
        self.scan_button.setEnabled(not scanning and not self.camera.active)
        if scanning:
            self.scan_note.setText("กำลังไล่ดูกล้อง… ใช้เวลาไม่กี่วินาที")
        elif self.camera.active:
            self.scan_note.setText("ปิดกล้องก่อนจึงไล่หากล้องได้")
        else:
            self.scan_note.setText("")

    def fill_audit(self) -> None:
        self.audit_list.clear()
        entries = self.camera.audit.entries(100)
        for entry in entries:
            name = ACTIONS.get(entry["action"], entry["action"])
            time_part = entry["t"][5:16] if len(entry["t"]) >= 16 else entry["t"]
            self.audit_list.addItem(
                f"{time_part}  {name} · {entry['source']}\n{entry.get('detail', '')}"
            )
        self.audit_note.setText(
            f"เก็บล่าสุดไม่เกิน {self.camera.keep()} รายการ ไม่มีภาพอยู่ในนี้" if entries else "ยังไม่เคยเปิดกล้อง"
        )
        self.clear_button.setEnabled(bool(entries))

    # -- state and actions --------------------------------------------------------------------------

    # -- detection ----------------------------------------------------------------------------------------

    def fill_detection(self) -> None:
        vision = self.camera.vision
        on = vision.layers()
        for layer, toggle in self.layer_toggles.items():
            toggle.blockSignals(True)
            toggle.setChecked(layer in on)
            toggle.blockSignals(False)
        self.vlm_toggle.blockSignals(True)
        self.vlm_toggle.setChecked(vision.vlm_on())
        self.vlm_toggle.blockSignals(False)
        self.overlay_toggle.blockSignals(True)
        self.overlay_toggle.setChecked(vision.overlay)
        self.overlay_toggle.blockSignals(False)
        self.profile.setCurrentIndex(max(0, self.profile.findData(vision.profile)))
        lines_ = []
        mark = "✓" if not vision.vlm_missing() else "○"
        lines_.append(
            f"{mark} โมเดลมองภาพในเครื่อง SmolVLM2-256M ({total_megabytes(VLM_KEYS)} MB, {len(VLM_KEYS)} ไฟล์)"
        )
        for key, model in MODELS.items():
            if key == "hands" or key in VLM_KEYS:
                continue  # The gesture model contains the hand model; the vision-language files are listed as one
            mark = "✓" if vision.models.has(key) else "○"
            lines_.append(f"{mark} {model.use} — {model.filename} ({model.megabytes:g} MB)")
        licences = "\n".join(sorted({f"• {m.licence}" for k, m in MODELS.items() if k != "hands"}))
        self.models_note.setText("\n".join(lines_) + f"\nสัญญาอนุญาต:\n{licences}")
        missing = [k for k in DOWNLOADABLE if not vision.models.has(k)]
        self.download_button.setVisible(bool(missing))
        self.download_button.setEnabled(self.downloader is None)
        self.download_button.setText(
            f"ดาวน์โหลดโมเดลที่ยังไม่มี ({total_megabytes(missing)} MB)" if missing else ""
        )
        problems = vision.last.problems if vision.last is not None else {}
        text = self.download_result
        if text:
            pass
        elif on and not self.camera.state == "live":
            text = "จะเริ่มตรวจจับเมื่อเปิดกล้อง"
        elif problems:
            text = "ตรวจจับบางส่วนไม่ได้: " + ", ".join(
                f"{LAYER_NAMES[k]} ({v})" for k, v in problems.items()
            )
        self.detect_note.setText(text)
        self.show_seen(vision.last)

    def layer_toggled(self, layer: str, on: bool) -> None:
        vision = self.camera.vision
        if on and vision.missing_for(layer):
            self.layer_toggles[layer].blockSignals(True)
            self.layer_toggles[layer].setChecked(False)
            self.layer_toggles[layer].blockSignals(False)
            self.ask_download(layer)
            return
        vision.set_layer(layer, on, "ผู้ใช้ (หน้ากล้อง)")

    def vlm_toggled(self, on: bool) -> None:
        vision = self.camera.vision
        if on and vision.vlm_missing():
            self.vlm_toggle.blockSignals(True)
            self.vlm_toggle.setChecked(False)
            self.vlm_toggle.blockSignals(False)
            self.ask_download("vlm", VLM_KEYS)
            return
        vision.set_vlm(on, "ผู้ใช้ (หน้ากล้อง)")

    def ask_download(self, layer, wanted=None) -> None:
        """Ask before fetching model files, and say exactly what, from where and how big."""
        vision = self.camera.vision
        keys = [
            k
            for k in (wanted or (LAYER_MODELS[layer] if layer else DOWNLOADABLE))
            if not vision.models.has(k)
        ]
        if not keys or self.downloader is not None:
            return
        files = "\n".join(
            f"• {MODELS[k].filename} ({MODELS[k].megabytes:g} MB) — {MODELS[k].use}" for k in keys
        )
        if not self.main.confirm(
            "ดาวน์โหลดโมเดลตรวจจับ?",
            f"จะดาวน์โหลดไฟล์โมเดลทางการ รวม {total_megabytes(keys)} MB\n{files}\n\n"
            f"จาก {' และ '.join(sorted({MODELS[k].origin for k in keys}))} เก็บในโฟลเดอร์ข้อมูลของแอป "
            f"ไม่ส่งภาพหรือข้อมูลใดออกไป (ใช้อินเทอร์เน็ตเฉพาะตอนดาวน์โหลด)\n"
            f"สัญญาอนุญาต: {'; '.join(sorted({MODELS[k].licence for k in keys}))}"
            + (
                "\n\nโมเดลนี้เล็ก ตอบเป็นภาษาอังกฤษและอาจผิดพลาด Fairy ใช้คำตอบเป็นเบาะแส แล้วให้โมเดลแชตตอบเป็นภาษาไทย"
                if VLM_KEYS[0] in keys
                else ""
            ),
            "ดาวน์โหลด",
        ):
            return
        self.camera.log(
            "download",
            "ผู้ใช้ (หน้ากล้อง)",
            "ดาวน์โหลดโมเดล: " + ", ".join(MODELS[k].filename for k in keys),
        )
        self.pending_layer = layer
        self.downloader = Downloader(vision.models, keys, self)
        self.downloader.progress.connect(self.download_progress)
        self.downloader.finished_all.connect(self.download_done)
        self.download_button.setEnabled(False)
        self.detect_note.setText("กำลังดาวน์โหลด…")
        self.downloader.start()

    def download_progress(self, key: str, done: int, total: int) -> None:
        share = f" {done * 100 // total}%" if total else ""
        self.detect_note.setText(f"กำลังดาวน์โหลด {MODELS[key].filename}{share}")

    def download_done(self, fetched: list, errors: dict) -> None:
        downloader, self.downloader = self.downloader, None
        if downloader is not None:
            downloader.deleteLater()
        if errors:
            self.camera.log(
                "error", "ดาวน์โหลดโมเดล", "; ".join(f"{k}: {v}" for k, v in errors.items())
            )
            self.download_result = "ดาวน์โหลดไม่สำเร็จ: " + "; ".join(
                f"{MODELS[k].filename} ({v})" for k, v in errors.items()
            )
        else:
            self.download_result = "ดาวน์โหลดเสร็จแล้ว"
            layer = getattr(self, "pending_layer", None)
            if layer == "vlm":
                if not self.camera.vision.vlm_missing():
                    self.camera.vision.set_vlm(True, "ผู้ใช้ (หน้ากล้อง)")
            elif layer and not self.camera.vision.missing_for(layer):
                self.camera.vision.set_layer(layer, True, "ผู้ใช้ (หน้ากล้อง)")
        QTimer.singleShot(8000, self.clear_download_result)
        self.fill_detection()

    def clear_download_result(self) -> None:
        self.download_result = ""
        self.fill_detection()

    def on_analysis(self, analysis) -> None:
        self.show_seen(analysis)
        self.preview.update()

    def show_seen(self, found) -> None:
        if found is None or not self.camera.vision.layers():
            self.seen.setText("")
            return
        rows = []
        if "hands" in found.layers:
            if found.hands:
                for hand in found.hands:
                    side = HAND_SIDES.get(hand.label, hand.label)
                    toward = "ฝ่ามือ" if hand.palm_faces_camera else "หลังมือ"
                    shown = gesture_name(hand.stable) or "ยังไม่ชัดเจน"
                    rows.append(
                        f"{side}: {describe_fingers(hand)} · {toward}หันเข้ากล้อง · ท่า: {shown}"
                    )
            else:
                rows.append("ไม่เห็นมือ")
        if "pose" in found.layers:
            rows.append(
                "ไม่เห็นร่างกาย"
                if found.pose is None
                else f"เห็นร่างกาย · ยกแขน {found.pose.stable_raised} ข้าง"
            )
        if "face" in found.layers:
            if found.face is None:
                rows.append("ไม่เห็นใบหน้า")
            else:
                facing = {True: "หันตรงกล้อง", False: "หันไปทางอื่น", None: ""}[found.face.facing_camera]
                rows.append(f"เห็นใบหน้า (ตำแหน่งเท่านั้น ไม่ระบุตัวตน) {facing}".strip())
        if "objects" in found.layers:
            if found.objects:
                rows.append("เห็นวัตถุ: " + object_summary(found.objects))
                for item, side in found.holding:
                    rows.append(
                        f"ตำแหน่งของ{HAND_SIDES.get(side, side)}ทับกับ “{item.label_th}” (น่าจะถืออยู่)"
                    )
            else:
                rows.append("ยังไม่เห็นวัตถุที่รู้จัก (รู้จัก 80 ชนิด)")
        if found.latency:
            rows.append(
                "เวลาประมวลผล: "
                + " · ".join(f"{LAYER_NAMES[k]} {v:g} ms" for k, v in found.latency.items())
            )
        self.seen.setText("\n".join(rows))

    def refresh_status(self) -> None:
        self.status.setText(self.camera.status_text())

    def on_state(self, state: str, detail: str = "") -> None:
        active = self.camera.active
        self.toggle.setText("ปิดกล้อง" if active else "เปิดกล้อง")
        self.toggle.setProperty("primary", not active)
        self.toggle.setProperty("warn", active)
        self.toggle.style().unpolish(self.toggle)
        self.toggle.style().polish(self.toggle)
        self.snap.setEnabled(state == "live")
        self.inspect_button.setEnabled(state == "live")
        self.inspect_button.setToolTip(
            self.main.t("hand_inspect_open_camera") if state != "live" else ""
        )
        self.hand_trial.setEnabled(state == "live")
        if state != "live":
            self.preview.show_image(None)
        for widget in (self.camera_select, self.refresh_button):
            widget.setEnabled(True)
        self.refresh_status()
        self.preview.update()

    def toggled(self) -> None:
        if self.camera.active:
            self.camera.close("ผู้ใช้ (หน้ากล้อง)")
        else:
            self.camera.open("ผู้ใช้ (หน้ากล้อง)")

    def start_scan(self) -> None:
        if not self.camera.scan_cameras("ผู้ใช้ (หน้ากล้อง)"):
            self.scan_note.setText("ไล่หากล้องไม่ได้ (ปิดกล้องก่อน หรือไม่ได้รับอนุญาต)")
        self.fill_cameras()

    def use_url(self) -> None:
        if self.camera.set_url(self.url_input.text(), "ผู้ใช้ (หน้ากล้อง)"):
            self.scan_note.setText("ตั้งกล้องเครือข่ายแล้ว กดเปิดกล้องเพื่อใช้")
        else:
            self.scan_note.setText("ที่อยู่ต้องขึ้นต้นด้วย http://, https:// หรือ rtsp://")
        self.fill_cameras()

    def camera_chosen(self, _index: int) -> None:
        self.camera.set_option("camera", self.camera_select.currentData(), "ผู้ใช้ (หน้ากล้อง)")

    def permission_chosen(self, _index: int) -> None:
        mode = self.permission.currentData()
        if mode != self.camera.privacy.mode:
            self.camera.privacy.set_mode(mode)
            self.camera.log("settings", "ผู้ใช้ (หน้ากล้อง)", f"สิทธิ์การเปิดกล้อง: {PERMISSION_NAMES[mode]}")

    def take_snapshot(self) -> None:
        image = self.camera.snapshot("ผู้ใช้ (หน้ากล้อง)")
        if image is None:
            self.status.setText("ยังไม่มีภาพที่สดพอ ลองใหม่อีกครั้ง")
            return
        suggested = str(Path.home() / "Pictures" / "fairy-camera.png")
        target, _ = QFileDialog.getSaveFileName(
            self, "บันทึกภาพจากกล้อง", suggested, "PNG (*.png);;JPEG (*.jpg)"
        )
        if not target:
            self.status.setText("ยกเลิกแล้ว ภาพไม่ได้ถูกบันทึก")
            return
        if image.save(target):
            self.camera.log("save", "ผู้ใช้ (หน้ากล้อง)", "บันทึกภาพเป็นไฟล์ " + Path(target).name)
            self.status.setText("บันทึกภาพแล้ว: " + Path(target).name)
        else:
            self.status.setText("บันทึกภาพไม่สำเร็จ")
        QTimer.singleShot(4000, self.refresh_status)

    def clear_audit(self) -> None:
        if self.main.confirm(
            "ล้างประวัติการเข้าถึงกล้อง?", "จะลบรายการทั้งหมดในประวัตินี้ ลบแล้วเอากลับไม่ได้", "ล้าง"
        ):
            self.camera.audit.clear()
            self.fill_audit()
