"""Navigation catalog and on-demand Windows telemetry."""

import ctypes
import os
from ctypes import wintypes
from pathlib import Path

from PySide6.QtCore import QProcess, Qt, QTimer
from PySide6.QtWidgets import QDialog, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from .icons import icon
from .material import style_titlebar
from .widgets import button, dialog_header, label


class Memory(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD),
        ("load", wintypes.DWORD),
        *[
            (key, ctypes.c_ulonglong)
            for key in ("total", "free", "page", "free_page", "virtual", "free_virtual", "extended")
        ],
    ]


def memory():
    record = Memory()
    record.size = ctypes.sizeof(record)
    return record if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(record)) else None


def cpu_times():
    idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))
    if ctypes.windll.kernel32.GetSystemTimes(
        ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)
    ):
        return idle.value, kernel.value + user.value


class Hardware(QDialog):
    def __init__(self, main):
        super().__init__(main)
        self.t = main.t
        self.colors = main.colors
        self.motion_enabled = main.motion_enabled
        self.setWindowTitle(self.t("hardware"))
        self.setMinimumWidth(520)
        dpr = main.devicePixelRatioF()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)
        model = main.profile.model or main.t("unconfigured")
        layout.addWidget(
            dialog_header(
                "hardware",
                self.t("hardware"),
                f"{main.profile.provider} · {model}",
                self.colors,
                dpr,
            )
        )
        row = QHBoxLayout()
        row.setSpacing(12)
        self.cpu, self.cpu_value, cpu_card = self.meter("CPU", "")
        self.ram, self.ram_value, ram_card = self.meter("RAM", "")
        row.addWidget(cpu_card, 1)
        row.addWidget(ram_card, 1)
        layout.addLayout(row)
        gpu_card = QWidget()
        gpu_card.setObjectName("meterCard")
        gpu_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        gpu = QVBoxLayout(gpu_card)
        gpu.setContentsMargins(18, 14, 18, 16)
        gpu.addWidget(label("GPU · VRAM", muted=True))
        self.gpu = label("", muted=False)
        self.gpu.setWordWrap(True)
        gpu.addWidget(self.gpu)
        layout.addWidget(gpu_card)
        footer = QHBoxLayout()
        note = label(self.t("hardware_note"), muted=True)
        note.setWordWrap(True)
        footer.addWidget(note, 1)
        refresh = button(self.t("refresh"))
        refresh.setIcon(icon("refresh", self.colors.accent, 16, dpr))
        refresh.clicked.connect(self.sample)
        footer.addWidget(refresh)
        layout.addLayout(footer)
        self.proc = QProcess(self)
        self.proc.finished.connect(self.gpu_done)
        self.sample()

    def meter(self, name, detail):
        card = QWidget()
        card.setObjectName("meterCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        body = QVBoxLayout(card)
        body.setContentsMargins(18, 14, 18, 16)
        body.setSpacing(6)
        body.addWidget(label(name, muted=True))
        value = label("…", metric=True)
        body.addWidget(value)
        bar = QProgressBar()
        bar.setTextVisible(False)
        body.addWidget(bar)
        value.detail = label(detail, muted=True)
        body.addWidget(value.detail)
        return bar, value, card

    def showEvent(self, event):
        super().showEvent(event)
        style_titlebar(self, self.colors)

    def sample(self):
        before = cpu_times()
        self.cpu.setFormat("…")

        def update():
            after = cpu_times()
            if before and after and after[1] > before[1]:
                self.cpu.setValue(
                    round(100 * (1 - (after[0] - before[0]) / (after[1] - before[1])))
                )
                self.cpu.setFormat("%p%")
                self.cpu_value.setText(f"{self.cpu.value()}%")
                self.cpu_value.detail.setText(self.t("cpu_sample"))

        QTimer.singleShot(350, self, update)
        ram = memory()
        if ram:
            self.ram.setValue(ram.load)
            self.ram.setFormat(
                f"%p%  ·  {(ram.total - ram.free) / 2**30:.1f} / {ram.total / 2**30:.1f} GiB"
            )
            self.ram_value.setText(f"{ram.load}%")
            self.ram_value.detail.setText(
                f"{(ram.total - ram.free) / 2**30:.1f} / {ram.total / 2**30:.1f} GiB"
            )
        self.gpu.setText(self.t("gpu_unavailable"))
        tool = Path(os.environ["SystemRoot"]) / "System32" / "nvidia-smi.exe"
        if tool.is_file() and self.proc.state() == QProcess.ProcessState.NotRunning:
            self.proc.start(
                str(tool),
                [
                    "--query-gpu=name,utilization.gpu,memory.used,memory.total",
                    "--format=csv,noheader,nounits",
                ],
            )

    def gpu_done(self, code, status):
        rows = (
            bytes(self.proc.readAllStandardOutput()).decode(errors="replace").strip().splitlines()
        )
        if code == 0 and rows:
            lines = []
            for row in rows:
                fields = row.rsplit(",", 3)
                if len(fields) == 4:
                    name, usage, used, total = map(str.strip, fields)
                    lines.append(f"{name}\nGPU {usage}%  ·  VRAM {used} / {total} MiB")
            if lines:
                self.gpu.setText("\n".join(lines))

    def done(self, result):
        if self.proc.state() != QProcess.ProcessState.NotRunning:
            self.proc.kill()
            self.proc.waitForFinished(1000)
        super().done(result)
