"""Top-level desktop companion. All animations run for a bounded duration."""

import ctypes
from ctypes import wintypes

from PySide6.QtCore import QEasingCurve, QRectF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import (
    QColor,
    QCursor,
    QKeySequence,
    QPainter,
    QPainterPath,
    QRegion,
    QShortcut,
)
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from .appearance import stylesheet
from .eye_motion import AnimatedEye
from .widgets import button, label


class FairyIsland(QWidget):
    def __init__(self, main):
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.main = main
        self.setWindowTitle("Fairy Island")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.applied_colors = None
        self.state = "idle"
        self.expanded = False
        self.phase = 0.0
        self.collapse_timer = QTimer(self, singleShot=True, interval=380)
        self.collapse_timer.timeout.connect(self.collapse_if_outside)
        self.motion = QVariantAnimation(self, duration=170)
        self.motion.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.motion.valueChanged.connect(self.place)
        self.eye = AnimatedEye(self, main)
        self.eye.setGeometry(15, 5, 32, 32)
        self.reset = QTimer(self, singleShot=True, interval=4000)
        self.reset.timeout.connect(lambda: self.set_state("idle"))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 5, 16, 10)
        layout.setSpacing(4)
        layout.setSizeConstraint(layout.SizeConstraint.SetNoConstraint)
        self.summary = button("", flat=True)
        self.summary.setFixedHeight(32)
        self.summary.clicked.connect(self.toggle)
        layout.addWidget(self.summary)
        self.details = QWidget()
        details = QVBoxLayout(self.details)
        details.setContentsMargins(0, 0, 0, 0)
        details.setSpacing(7)
        self.model = label("", muted=True)
        details.addWidget(self.model)
        row = QHBoxLayout()
        self.entry = QLineEdit()
        self.entry.returnPressed.connect(self.submit)
        row.addWidget(self.entry, 1)
        self.action = button("", primary=True)
        self.action.clicked.connect(self.submit)
        row.addWidget(self.action)
        details.addLayout(row)
        self.open_main = button("", flat=True)
        self.open_main.clicked.connect(self.open_chat)
        details.addWidget(self.open_main)
        layout.addWidget(self.details)
        self.details.hide()
        QShortcut(QKeySequence("Esc"), self, activated=lambda: self.expand(False))
        self.watch = QTimer(self, interval=1200)
        self.watch.timeout.connect(self.check_fullscreen)
        self.configure()
        self.sync()
        self.eye.raise_()
        self.place(0.0)

    def configure(self):
        self.align = int(self.main.store.preference("align", "1"))
        self.scale = int(self.main.store.preference("island_scale", "100")) / 100
        enabled = self.main.store.preference("pin", "1") == "1"
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
        if visible:
            self.show()
        self.watch.setInterval(1200)
        if self.main.store.preference("hide_full", "0") == "1":
            self.watch.start()
        else:
            self.watch.stop()
        self.place(self.phase)

    def check_fullscreen(self):
        if not self.main.isVisible() or not self.main.island_toggle.isChecked():
            return
        api = ctypes.windll.user32
        hwnd = api.GetForegroundWindow()
        name = ctypes.create_unicode_buffer(128)
        api.GetClassNameW(hwnd, name, 128)
        bounds = wintypes.RECT()
        if not api.GetWindowRect(hwnd, ctypes.byref(bounds)):
            return

        # Use native pixels for both rectangles, including on mixed-DPI screens.
        class MonitorInfo(ctypes.Structure):
            _fields_ = [
                ("size", wintypes.DWORD),
                ("monitor", wintypes.RECT),
                ("work", wintypes.RECT),
                ("flags", wintypes.DWORD),
            ]

        info = MonitorInfo()
        info.size = ctypes.sizeof(info)
        monitor = api.MonitorFromWindow(int(self.main.winId()), 2)
        if not api.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return
        r = info.monitor
        full = (
            hwnd not in (int(self.main.winId()), int(self.winId()))
            and name.value not in ("Progman", "WorkerW", "Shell_TrayWnd")
            and bounds.left <= r.left
            and bounds.right >= r.right
            and bounds.top <= r.top
            and bounds.bottom >= r.bottom
        )
        self.setVisible(not full)

    def sync(self):
        t = self.main.t
        if self.applied_colors != self.main.colors:
            self.applied_colors = self.main.colors
            self.setStyleSheet(stylesheet(self.main.colors))
        self.motion_enabled = self.main.motion_enabled
        self.summary.setText(t(self.state))
        self.summary.setAccessibleName("Fairy Island · " + t(self.state))
        self.model.setText(self.main.profile.model or t("unconfigured"))
        self.entry.setPlaceholderText(t("prompt"))
        self.entry.setAccessibleName(t("prompt"))
        busy = self.main.worker is not None
        self.entry.setEnabled(not busy)
        self.action.setText(t("stop" if busy else "send" if self.main.profile.model else "connect"))
        self.open_main.setText(t("chat") + "  ↗")
        self.update()

    def set_state(self, state):
        self.reset.stop()
        self.state = state
        self.sync()
        if self.isVisible() and self.main.motion_enabled:
            self.eye.start_motion()
        if state in {"complete", "error", "cancelled"}:
            self.reset.start()

    def open_chat(self):
        if self.main.isMinimized():
            self.main.showNormal()
        self.main.show()
        self.main.raise_()
        self.main.activateWindow()
        self.main.input.setFocus()
        self.expand(False)

    def submit(self):
        if self.main.worker is not None:
            self.main.stop_response()
        elif not self.main.profile.model:
            self.open_chat()
            self.main.open_settings()
        elif self.entry.text().strip():
            if self.main.send(quick_prompt=self.entry.text().strip()):
                self.entry.clear()
            elif self.main.status.text():
                self.open_chat()

    def toggle(self):
        self.expand(not self.expanded)

    def expand(self, expanded):
        self.collapse_timer.stop()
        self.expanded = expanded
        self.motion.stop()
        target = float(expanded)
        if expanded:
            self.details.show()
        else:
            self.details.hide()
            self.entry.clearFocus()
        if self.main.motion_enabled and self.isVisible() and target != self.phase:
            self.motion.setStartValue(self.phase)
            self.motion.setEndValue(target)
            self.motion.start()
        else:
            self.place(target)

    def place(self, phase):
        self.phase = phase
        screen = self.main.screen() or QApplication.primaryScreen()
        area = screen.availableGeometry()
        width = round(208 + phase * 208)
        height = round(44 + phase * 134)
        width = round(width * self.scale)
        height = round(height * max(1, self.scale))
        x = (area.left() + 8, area.center().x() - width // 2, area.right() - width - 7)[self.align]
        self.setGeometry(x, area.top() + 8, width, height)
        outline = QPainterPath()
        outline.addRoundedRect(QRectF(self.rect()), 21, 21)
        self.setMask(QRegion(outline.toFillPolygon().toPolygon()))

    def enterEvent(self, event):
        self.expand(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.collapse_timer.start()
        super().leaveEvent(event)

    def collapse_if_outside(self):
        if not self.geometry().contains(QCursor.pos()) and not (
            self.entry.hasFocus() and self.isActiveWindow()
        ):
            self.expand(False)

    def hideEvent(self, event):
        self.motion.stop()
        self.expand(False)
        super().hideEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        base = QColor(self.main.colors.sidebar)
        base.setAlpha(self.main.glass_alpha if self.main.quality != "Eco" else 255)
        p.setBrush(base)
        p.setPen(QColor(self.main.colors.violet if self.state != "idle" else self.main.colors.line))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 21, 21)
