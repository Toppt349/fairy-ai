"""Switching the phone on and off on the PC: the address, the pairing code and the paired devices."""

from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPainter, QPixmap
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .material import style_titlebar
from .phone_qr import qr_matrix
from .widgets import Toggle, button, dialog_header, label, scroll_body

QR_SIDE = 190


class PhoneDialog(QDialog):
    def __init__(self, main):
        super().__init__(main)
        self.main, self.t, self.bridge = main, main.t, main.phone
        self.colors = main.colors
        t = self.t
        self.setWindowTitle(t("phone_title"))
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        area, body = scroll_body(self, 880, 660)  # Wide, so all of it is in view at once
        outer.addWidget(area, 1)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(22, 16, 22, 12)
        layout.setSpacing(8)
        layout.addWidget(
            dialog_header(
                "chat", t("phone_title"), t("phone_subtitle"), main.colors, main.devicePixelRatioF()
            )
        )
        self.power = button("", primary=True)
        layout.addWidget(self.power)
        self.problem = label("", note=True)
        self.problem.setWordWrap(True)
        self.problem.hide()
        layout.addWidget(self.problem)
        self.on_part = QWidget()
        inside = QVBoxLayout(self.on_part)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(4)
        columns = QHBoxLayout()
        columns.setSpacing(22)
        inside.addLayout(columns)
        # Left: the QR code to scan. Right: the same thing to type, and the certificate.
        picture = QVBoxLayout()
        picture.setSpacing(6)
        columns.addLayout(picture)
        self.qr = QLabel()
        self.qr.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.qr.setAccessibleName(t("phone_qr_name"))
        self.drawn = ""  # What the QR code on screen says
        picture.addWidget(self.qr)
        self.qr_note = label(t("phone_qr_note"), muted=True)
        self.qr_note.setWordWrap(True)
        picture.addStretch()
        typed = QVBoxLayout()
        typed.setSpacing(6)
        columns.addLayout(typed, 1)
        self.address = label("", cardTitle=True)
        self.address.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.address.setWordWrap(True)
        typed.addWidget(self.address)
        self.code = label("", bigNumber=True)
        self.code.setAccessibleName(t("phone_code_name"))
        typed.addWidget(self.code)
        self.left = label("", muted=True)
        self.left.setWordWrap(True)
        typed.addWidget(self.left)
        self.renew = button(t("phone_new_code"))
        typed.addWidget(self.renew, 0, Qt.AlignmentFlag.AlignLeft)
        self.print = label("", muted=True)  # The certificate's fingerprint, to compare on the phone
        self.print.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.print.setWordWrap(True)
        typed.addStretch()
        self.warning = label("", muted=True)
        self.warning.setWordWrap(True)
        inside.addWidget(self.qr_note)  # Full width: Thai text has few places to break
        inside.addWidget(self.warning)
        inside.addWidget(self.print)  # Full width, so it takes two lines and not five
        layout.addWidget(self.on_part)
        heading = QHBoxLayout()
        heading.addWidget(label(t("phone_devices"), cardTitle=True), 1)
        self.remove_all = button(t("phone_remove_all"), flat=True)
        heading.addWidget(self.remove_all)
        layout.addLayout(heading)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(4)
        layout.addLayout(self.rows)
        layout.addStretch()
        self.removes, self.allows, self.controls = [], [], []
        self.shown = None  # The device list as last drawn
        for item in (self.power, self.renew, self.remove_all):
            item.setAutoDefault(False)
        self.power.clicked.connect(self.toggle)
        self.renew.clicked.connect(self.new_code)
        self.remove_all.clicked.connect(self.revoke_all)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)
        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        style_titlebar(self, self.main.colors)

    def toggle(self):
        if self.bridge.server is None:
            if self.bridge.start():
                self.bridge.pairing.new_code(datetime.now())
        else:
            self.bridge.stop()
        self.problem.setText(self.t(self.bridge.problem) if self.bridge.problem else "")
        self.problem.setVisible(bool(self.bridge.problem))
        self.refresh()

    def new_code(self):
        self.bridge.pairing.new_code(datetime.now())
        self.refresh()

    def allow(self, device_id: str, on: bool, box):
        if on and not self.main.confirm(
            self.t("phone_allow_title"), self.t("phone_allow_body"), self.t("allow")
        ):
            box.setChecked(False)
            return
        self.bridge.pairing.allow(device_id, on)

    def allow_control(self, device_id: str, on: bool, box):
        if on and not self.main.confirm(
            self.t("phone_control_title"), self.t("phone_control_body"), self.t("allow")
        ):
            box.setChecked(False)
            return
        self.bridge.allow_control(device_id, on)

    def revoke(self, device_id: str):
        self.bridge.pairing.revoke(device_id)
        self.refresh()

    def revoke_all(self):
        self.bridge.pairing.revoke_all()
        self.refresh()

    def draw_qr(self, text: str):
        if text == self.drawn:
            return
        self.drawn = text
        modules = qr_matrix(text)
        self.qr.setVisible(modules is not None)
        self.qr_note.setVisible(modules is not None)
        if modules is None:
            return
        side = modules.shape[0]
        data = modules.tobytes()
        image = QImage(data, side, side, side, QImage.Format.Format_Grayscale8).copy()
        # Two more white modules around it, so a camera finds the edge on the dark window.
        framed = QImage(side + 4, side + 4, QImage.Format.Format_Grayscale8)
        framed.fill(Qt.GlobalColor.white)
        painter = QPainter(framed)
        painter.drawImage(2, 2, image)
        painter.end()
        scale = max(1, QR_SIDE // framed.width())
        size = framed.width() * scale
        self.qr.setPixmap(
            QPixmap.fromImage(
                framed.scaled(
                    size,
                    size,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.FastTransformation,
                )
            )
        )

    def refresh(self):
        t, server, pairing = self.t, self.bridge.server, self.bridge.pairing
        self.power.setText(t("phone_off_button" if server else "phone_on_button"))
        self.on_part.setVisible(server is not None)
        if server:
            self.address.setText(t("phone_address", address=server.address))
            left = pairing.seconds_left(datetime.now())
            self.code.setText(" ".join(pairing.code) if left else "– – – – – –")
            self.left.setText(t("phone_code_left", seconds=left) if left else t("phone_code_over"))
            self.warning.setText(t("phone_warning_secure" if server.secure else "phone_warning"))
            mark = self.bridge.fingerprint
            self.print.setVisible(bool(mark))
            halves = f"{mark[:48]} {mark[48:]}"  # One line when it fits, two when narrow
            self.print.setText(f"{t('phone_fingerprint')}\n{halves}" if mark else "")
            self.draw_qr(f"{server.address}/" + (f"#{pairing.code}" if left else ""))
        devices = pairing.devices()
        secure = bool(server and server.secure)
        for box in self.controls:
            box.setEnabled(secure)
        self.remove_all.setEnabled(bool(devices))
        if devices == self.shown:
            return  # Redrawing every second would take the focus away
        self.shown = devices
        while self.rows.count():
            old = self.rows.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        self.removes, self.allows, self.controls = [], [], []
        for device in devices:
            line = QWidget()
            row = QHBoxLayout(line)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(16)
            name = label(t("phone_device", name=device.name, added=device.added))
            name.setWordWrap(True)
            row.addWidget(name, 1)
            allow = Toggle(t("phone_allow"))
            allow.setChecked(self.bridge.pairing.may_open(device.id))
            allow.clicked.connect(lambda on, key=device.id, box=allow: self.allow(key, on, box))
            row.addWidget(allow)
            self.allows.append(allow)
            control = Toggle(t("phone_control"))
            control.setChecked(self.bridge.pairing.may_control(device.id))
            control.setEnabled(bool(self.bridge.server and self.bridge.server.secure))
            control.clicked.connect(
                lambda on, key=device.id, box=control: self.allow_control(key, on, box)
            )
            row.addWidget(control)
            self.controls.append(control)
            remove = button(t("phone_remove"), flat=True)
            remove.setAutoDefault(False)
            remove.clicked.connect(lambda _=False, key=device.id: self.revoke(key))
            row.addWidget(remove)
            self.rows.addWidget(line)
            self.removes.append(remove)
        if not devices:
            self.rows.addWidget(label(t("phone_no_devices"), muted=True))
