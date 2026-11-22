"""The "กล้องและการมองเห็น — Fairy Vision" page: the live picture, the controls, the privacy settings and the audit trail."""

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QListWidget,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..appearance import rgba, scaled
from ..widgets import Select, Toggle, button, label
from .camera import FRAME_RATES, RESOLUTIONS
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
            painter.drawImage(
                QPointF((self.width() - fitted.width()) / 2, (self.height() - fitted.height()) / 2),
                fitted,
            )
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


def card(title: str) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("visionCard")
    column = QVBoxLayout(frame)
    column.setContentsMargins(16, 14, 16, 14)
    column.setSpacing(8)
    column.addWidget(label(title, strong=True))
    return frame, column


def row(text: str, widget) -> QHBoxLayout:
    line = QHBoxLayout()
    line.setSpacing(10)
    name = label(text, muted=True)
    name.setMinimumWidth(96)
    line.addWidget(name)
    line.addWidget(widget, 1)
    return line


class VisionPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main, self.camera = main, main.camera
        self.setObjectName("visionPage")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 8, 8)
        outer.setSpacing(10)
        self.intro = label("", muted=True)
        self.intro.setWordWrap(True)
        outer.addWidget(self.intro)
        body = QHBoxLayout()
        body.setSpacing(14)
        outer.addLayout(body, 1)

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
        self.status = label("", muted=True)
        self.status.setWordWrap(True)
        controls.addWidget(self.toggle)
        controls.addWidget(self.snap)
        controls.addWidget(self.status, 1)
        left.addLayout(controls)
        body.addLayout(left, 1)

        # Right: settings, privacy and the audit trail, in a column that can scroll.
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(400)
        scroll.setMaximumWidth(480)
        holder = QWidget()
        holder.setObjectName("feed")
        side = QVBoxLayout(holder)
        side.setContentsMargins(0, 0, 8, 0)
        side.setSpacing(10)
        scroll.setWidget(holder)
        body.addWidget(scroll)

        settings, column = card("กล้องและภาพ")
        self.camera_select = narrow(Select())
        self.camera_select.setAccessibleName("เลือกกล้อง")
        self.camera_select.activated.connect(self.camera_chosen)
        self.refresh_button = button("ค้นหา", quick=True)
        self.refresh_button.setToolTip("ดูรายชื่อกล้องที่ Windows รู้จัก (ไม่ได้เปิดกล้อง)")
        self.refresh_button.clicked.connect(self.camera.refresh_cameras)
        pick = QHBoxLayout()
        pick.setSpacing(6)
        pick.addWidget(label("กล้อง", muted=True))
        pick.addWidget(self.camera_select, 1)
        pick.addWidget(self.refresh_button)
        column.addLayout(pick)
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
        self.camera.audit_changed.connect(self.fill_audit)
        self.restyle()
        self.retranslate()

    # -- look -----------------------------------------------------------------------------------------

    def restyle(self) -> None:
        c = self.main.colors
        self.setStyleSheet(
            scaled(
                f"""
                QFrame#visionCard {{ background: {c.surface}; border: 1px solid {c.line}; border-radius: 16px; }}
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
        self.on_state(self.camera.state, self.camera.detail)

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
            self.camera_select.addItem("กด “ค้นหา” เพื่อดูกล้อง", 0)
        self.camera_select.blockSignals(False)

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
