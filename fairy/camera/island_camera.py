"""The little camera that appears beside the Dynamic Island while the camera is on.

It shows the live picture (small), a red dot so it is always clear the camera is on, and a × that closes the camera at
once. Clicking the picture opens the Fairy Vision page. It is its own small window that follows the island: it sits on
the side with room, and it is there whenever the camera is on, even if the island itself is switched off.
"""

from math import sin

from PySide6.QtCore import QElapsedTimer, QEvent, QPointF, QRectF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QCursor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QWidget

PICTURE_WIDTH = 136
PICTURE_HEIGHT = 102
MARGIN = 6
GAP = 8  # Between the island and the picture
SLIDE = 18  # How far the picture slides in from the island


class IslandCamera(QWidget):
    def __init__(self, island, camera):
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.island, self.camera = island, camera
        self.main = island.main
        self.setObjectName("islandCamera")
        self.setWindowTitle("Fairy Camera")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setFixedSize(PICTURE_WIDTH + 2 * MARGIN, PICTURE_HEIGHT + 2 * MARGIN)
        self.setToolTip("กล้องกำลังเปิดอยู่ · คลิกเพื่อเปิดหน้ากล้อง · กด × เพื่อปิดกล้อง")
        self.setAccessibleName("กล้องเปิดอยู่ กด × เพื่อปิดกล้อง")
        self.image = None
        self.side = 1  # 1: right of the island, -1: left of it
        self.slide = 1.0  # 0 just appeared, 1 settled
        self.hover = False
        self.clock = QElapsedTimer()
        self.clock.start()
        self.pulse = QTimer(self, interval=66)  # The red dot breathes
        self.pulse.timeout.connect(self.update)
        self.glide = QVariantAnimation(self, duration=240)
        self.glide.setStartValue(0.0)
        self.glide.setEndValue(1.0)
        self.glide.valueChanged.connect(self.slid)
        self.hiding = False
        camera.state_changed.connect(self.on_state)
        camera.frame.connect(self.on_frame)
        island.installEventFilter(self)
        self.on_state(camera.state, camera.detail)

    # -- following the island ---------------------------------------------------------------------

    def island_rect(self):
        """Where the island is (or would be, when it is switched off): a rectangle in screen pixels."""
        if self.island.isVisible():
            return self.island.frameGeometry()
        screen = self.island.screen() or QApplication.primaryScreen()
        area = screen.availableGeometry()
        width, height = 208, 44
        return QRectF(
            area.center().x() - width // 2,
            area.top() + getattr(self.island, "gap", 8),
            width,
            height,
        ).toRect()

    def follow(self) -> None:
        if not self.isVisible():
            return
        rect = self.island_rect()
        screen = self.island.screen() or QApplication.primaryScreen()
        area = screen.availableGeometry()
        room_right = area.right() - rect.right() - GAP
        self.side = 1 if room_right >= self.width() or rect.center().x() < area.center().x() else -1
        if self.side == 1 and room_right < self.width():
            self.side = -1
        slide = round((1.0 - self.slide) * SLIDE) * -self.side
        x = rect.right() + GAP if self.side == 1 else rect.left() - GAP - self.width()
        x = max(area.left(), min(area.right() - self.width() + 1, x + slide))
        y = max(area.top(), min(area.bottom() - self.height(), rect.top() - 2))
        if self.x() != x or self.y() != y:
            self.move(x, y)

    def eventFilter(self, watched, event):  # noqa: N802 (Qt name)
        if watched is self.island and event.type() in (
            QEvent.Type.Move,
            QEvent.Type.Resize,
            QEvent.Type.Show,
            QEvent.Type.Hide,
        ):
            self.follow()
        return False

    def slid(self, value) -> None:
        self.slide = float(value)
        self.setWindowOpacity(
            min(1.0, 0.25 + 0.75 * self.slide) if not self.hiding else max(0.0, 1.0 - self.slide)
        )
        self.follow()
        if self.hiding and self.slide >= 1.0:
            self.hiding = False
            self.hide()

    # -- the camera's state --------------------------------------------------------------------------

    def on_state(self, state: str, _detail: str = "") -> None:
        if self.camera.active:
            self.hiding = False
            if not self.isVisible():
                self.slide = 0.0 if self.main.motion_enabled else 1.0
                self.setWindowOpacity(0.25 if self.main.motion_enabled else 1.0)
                self.show()
                self.follow()
                if self.main.motion_enabled:
                    self.glide.stop()
                    self.glide.start()
                self.pulse.start()
        elif self.isVisible():
            self.image = None
            self.pulse.stop()
            if self.main.motion_enabled:
                self.hiding = True
                self.glide.stop()
                self.glide.start()
            else:
                self.hide()
        else:
            self.image = None
        self.update()

    def on_frame(self, image) -> None:
        self.image = image
        if self.isVisible():
            self.update()

    # -- looks ----------------------------------------------------------------------------------------

    def picture_rect(self) -> QRectF:
        return QRectF(MARGIN, MARGIN, PICTURE_WIDTH, PICTURE_HEIGHT)

    def close_rect(self) -> QRectF:
        rect = self.picture_rect()
        return QRectF(rect.right() - 26, rect.top() + 6, 20, 20)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        colors = self.main.colors
        rect = self.picture_rect()
        shape = QPainterPath()
        shape.addRoundedRect(rect, 16, 16)
        painter.fillPath(shape, QColor(colors.sidebar))
        painter.save()
        painter.setClipPath(shape)
        live = self.camera.state == "live" and self.image is not None
        if live:
            scaled = self.image.scaled(
                rect.size().toSize(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            painter.drawImage(
                QPointF(
                    rect.left() - (scaled.width() - rect.width()) / 2,
                    rect.top() - (scaled.height() - rect.height()) / 2,
                ),
                scaled,
            )
        else:
            painter.setPen(QColor(colors.muted))
            font = QFont(self.font())
            font.setPixelSize(12)
            painter.setFont(font)
            text = {"reconnecting": "กำลังเชื่อมต่อใหม่…", "error": "กล้องมีปัญหา"}.get(
                self.camera.state, "กำลังเปิดกล้อง…"
            )
            painter.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), text)
        painter.restore()
        # The recording-style dot: red and breathing, so it is plain that the camera is on.
        breath = 0.65 + 0.35 * sin(self.clock.elapsed() / 260.0)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 120))
        painter.drawRoundedRect(QRectF(rect.left() + 6, rect.top() + 6, 50, 20), 10, 10)
        painter.setBrush(QColor(255, 82, 96, round(255 * breath)))
        painter.drawEllipse(QPointF(rect.left() + 17, rect.top() + 16), 4.2, 4.2)
        font = QFont(self.font())
        font.setPixelSize(11)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(
            QRectF(rect.left() + 25, rect.top() + 6, 30, 20),
            int(Qt.AlignmentFlag.AlignVCenter),
            "กล้อง",
        )
        # The button that shuts the camera down at once.
        button = self.close_rect()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 82, 96, 235) if self.hover_close() else QColor(0, 0, 0, 150))
        painter.drawEllipse(button)
        painter.setPen(QPen(QColor("#FFFFFF"), 1.6))
        centre = button.center()
        painter.drawLine(
            QPointF(centre.x() - 3.5, centre.y() - 3.5), QPointF(centre.x() + 3.5, centre.y() + 3.5)
        )
        painter.drawLine(
            QPointF(centre.x() - 3.5, centre.y() + 3.5), QPointF(centre.x() + 3.5, centre.y() - 3.5)
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(colors.accent), 1.4))
        painter.drawRoundedRect(rect, 16, 16)

    # -- the mouse ------------------------------------------------------------------------------------

    def hover_close(self) -> bool:
        return self.hover and self.close_rect().adjusted(-4, -4, 4, 4).contains(
            QPointF(self.mapFromGlobal(QCursor.pos()))
        )

    def enterEvent(self, event) -> None:
        self.hover = True
        self.update()

    def leaveEvent(self, event) -> None:
        self.hover = False
        self.update()

    def mouseMoveEvent(self, event) -> None:
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self.close_rect().adjusted(-4, -4, 4, 4).contains(event.position()):
            self.camera.close("ปุ่ม × บนกล้องข้าง Island")
        else:
            self.open_page()

    def open_page(self) -> None:
        main = self.main
        main.navigate("vision")
        main.showNormal()
        main.raise_()
        main.activateWindow()
