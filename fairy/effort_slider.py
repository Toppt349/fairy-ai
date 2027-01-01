"""A shared, keyboard-accessible thinking control for chat and coding."""

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPoint,
    QPointF,
    QRectF,
    Qt,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import QColor, QGuiApplication, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout


class EffortTrack(QSlider):
    chosen = Signal(int)

    def __init__(self, names, colors, motion):
        super().__init__(Qt.Orientation.Horizontal)
        self.names, self.colors, self.motion = names, colors, motion
        self.setRange(0, len(names) - 1)
        self.setPageStep(1)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedHeight(94)
        self.position = 0.0
        self.dragged = False
        self.automatic = True
        self.animation = QVariantAnimation(self)
        self.animation.setDuration(190)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.valueChanged.connect(self.move_dot)
        self.valueChanged.connect(self.select)

    def move_dot(self, value):
        self.position = float(value)
        self.update()

    def select(self, value):
        self.automatic = False
        self.animation.stop()
        if self.motion and not self.dragged:
            self.animation.setStartValue(self.position)
            self.animation.setEndValue(float(value))
            self.animation.start()
        else:
            self.move_dot(value)
        self.chosen.emit(value)

    def center(self, value):
        return QPointF((value + 0.5) * self.width() / len(self.names), 32)

    def pick(self, event):
        index = int(event.position().x() * len(self.names) / self.width())
        index = max(0, min(index, self.maximum()))
        if index != self.value():
            self.setValue(index)
        elif self.automatic:
            self.select(index)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus()
            self.dragged = False
            self.setSliderDown(True)
            self.pick(event)

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            if not event.buttons() & Qt.MouseButton.LeftButton:
                self.window().close()
                return
            self.dragged = True
            self.animation.stop()
            self.pick(event)
            value = event.position().x() * len(self.names) / self.width() - 0.5
            self.move_dot(max(0, min(value, self.maximum())) if self.motion else self.value())

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.isSliderDown():
            self.pick(event)
            self.setSliderDown(False)
            if self.dragged:
                self.dragged = False
                self.select(self.value())
            else:
                self.chosen.emit(self.value())

    def paintEvent(self, event):
        c = self.colors
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        start, end = self.center(0), self.center(self.maximum())
        cap = Qt.PenCapStyle.RoundCap
        p.setPen(QPen(QColor(c.line), 5, Qt.PenStyle.SolidLine, cap))
        p.drawLine(start, end)
        tip = self.center(self.position)
        if not self.automatic:
            fill = QLinearGradient(start, end)
            fill.setColorAt(0, QColor(c.violet))
            fill.setColorAt(1, QColor(c.accent))
            p.setPen(QPen(fill, 5, Qt.PenStyle.SolidLine, cap))
            p.drawLine(start, tip)
        width = self.width() / len(self.names)
        for index, name in enumerate(self.names):
            point = self.center(index)
            selected = not self.automatic and index == self.value()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(
                QColor(c.surface if index < self.position and not self.automatic else c.muted)
            )
            p.drawEllipse(point, 3, 3)
            font = self.font()
            font.setPixelSize(13)
            font.setBold(selected)
            p.setFont(font)
            p.setPen(QColor(c.accent if selected else c.muted))
            p.drawText(
                QRectF(index * width, 48, width, 20), Qt.AlignmentFlag.AlignCenter, str(index)
            )
            p.drawText(QRectF(index * width, 66, width, 26), Qt.AlignmentFlag.AlignCenter, name)
        if not self.automatic:
            glow = QRadialGradient(tip, 23)
            color = QColor(c.accent)
            color.setAlpha(115)
            glow.setColorAt(0, color)
            color.setAlpha(0)
            glow.setColorAt(1, color)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glow)
            p.drawEllipse(tip, 23, 23)
            p.setBrush(QColor(c.surface))
            p.setPen(QPen(QColor(c.accent), 4))
            p.drawEllipse(tip, 9, 9)
        p.end()


class EffortPopup(QFrame):
    def __init__(self, main, anchor):
        super().__init__(anchor, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.anchor = anchor
        t, c = main.t, main.colors
        self.menu = main.effort_menu()
        self.menu.setParent(self)
        # Only reuse the actions. A visible child menu fills the rounded top-left corner.
        self.menu.hide()
        self.actions_by_level = [a for a in self.menu.actions() if a.isCheckable()]
        auto, *manual = self.actions_by_level
        names = [a.text() for a in manual]
        names[0] = t("effort_short_off")
        self.setAccessibleName(t("effort_heading"))
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        panel = QFrame()
        panel.setObjectName("effortPanel")
        outer.addWidget(panel)
        panel.setStyleSheet(f"""
            QFrame#effortPanel {{ background: {c.surface}; border: 1px solid {c.line}; border-radius: 18px; }}
            QLabel {{ color: {c.text}; background: transparent; font-size: 15px; font-weight: 600; }}
            QLabel#effortHelp {{ color: {c.muted}; font-size: 13px; font-weight: 400; }}
            QPushButton {{ color: {c.text}; background: {c.hover}; border-radius: 13px; padding: 4px 12px; font-size: 13px; }}
            QPushButton:checked {{ background: {c.accent}; color: {c.ink}; }}
            QPushButton:hover {{ border: 1px solid {c.accent}; }}
        """)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 14, 15, 14)
        layout.setSpacing(4)
        row = QHBoxLayout()
        self.title = QLabel()
        row.addWidget(self.title, 1)
        self.auto = QPushButton(auto.text())
        self.auto.setCheckable(True)
        self.auto.setCursor(Qt.CursorShape.PointingHandCursor)
        row.addWidget(self.auto)
        layout.addLayout(row)
        self.track = EffortTrack(names, c, main.motion_enabled)
        self.track.setAccessibleName(t("effort_heading"))
        layout.addWidget(self.track)
        self.help = QLabel()
        self.help.setWordWrap(True)
        self.help.setObjectName("effortHelp")
        layout.addWidget(self.help)
        self.setFixedWidth(min(460, anchor.screen().availableGeometry().width() - 20))

        def display(index):
            self.auto.setChecked(index < 0)
            self.track.automatic = index < 0
            action = self.actions_by_level[index + 1]
            self.title.setText(
                t("effort_heading") + ("  ·  " + action.text() if index >= 0 else "")
            )
            self.help.setText(t("effort_help_" + (action.data() or "auto")))
            self.track.setAccessibleDescription(action.text())
            self.track.update()

        def commit(index):
            display(index)
            if not self.track.isSliderDown() and anchor.isEnabled():
                action = self.actions_by_level[index + 1]
                if main.store.preference("think_effort", "") != action.data():
                    action.trigger()
                    main.code_page.show_effort()

        index = next((i for i, a in enumerate(manual) if a.isChecked()), -1)
        self.track.setValue(max(0, index))
        self.track.animation.stop()
        self.track.move_dot(max(0, index))
        display(index)
        self.track.chosen.connect(commit)
        self.auto.clicked.connect(lambda: commit(-1))
        QGuiApplication.instance().focusWindowChanged.connect(self.on_focus_window)

    def on_focus_window(self, window):
        # Qt can keep a popup active when Windows focuses an existing window.
        if self.isVisible() and window not in (
            self.windowHandle(),
            self.anchor.window().windowHandle(),
        ):
            self.close()
            # Closing a Qt.Popup can reactivate its owner on Windows.
            if window is not None and window.isVisible():
                window.requestActivate()

    def event(self, event):
        if event.type() == QEvent.Type.WindowDeactivate and self.isVisible():
            self.close()
        return super().event(event)

    def hideEvent(self, event):
        # Windows may deliver the release to another window. Only a real
        # mouseReleaseEvent commits a pointer selection.
        self.track.animation.stop()
        self.track.dragged = False
        self.track.setSliderDown(False)
        super().hideEvent(event)

    def open_at_button(self):
        self.adjustSize()
        area = self.anchor.screen().availableGeometry().adjusted(8, 8, -8, -8)
        point = self.anchor.mapToGlobal(QPoint(self.anchor.width() // 2, 0))
        x = min(max(area.left(), point.x() - self.width() // 2), area.right() - self.width())
        y = point.y() - self.height() - 8
        if y < area.top():
            y = point.y() + self.anchor.height() + 8
        self.move(x, min(y, area.bottom() - self.height()))
        self.show()
        self.track.setFocus()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.close()
        else:
            super().keyPressEvent(event)
