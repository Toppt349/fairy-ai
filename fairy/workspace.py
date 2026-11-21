"""Navigation catalog and on-demand Windows telemetry."""

import ctypes
import os
from ctypes import wintypes
from pathlib import Path

from PySide6.QtCore import QProcess, QTimer
from PySide6.QtWidgets import QDialog, QMenu, QProgressBar, QVBoxLayout

from .widgets import button, label

GROUPS = (
    (
        "พื้นที่ทำงาน",
        "Workspace",
        (
            ("หน้าแรก", "Dashboard", "home"),
            ("แชตกับ Fairy", "AI Chat", "chat"),
            ("งานของ Fairy", "Agent Tasks", "activity"),
        ),
    ),
    (
        "ระบบโมเดล",
        "AI management",
        (
            ("โมเดล AI", "Models", "models"),
            ("ผู้ให้บริการ AI", "Providers", "providers"),
            ("เลือกโมเดลอัตโนมัติ", "Model router", None),
            ("ทดสอบโมเดล", "Benchmarks", None),
        ),
    ),
    (
        "เครื่องมือ",
        "Tools",
        (
            ("ควบคุมคอมพิวเตอร์", "Desktop control", None),
            ("เว็บและการค้นหา", "Browser agent", None),
            ("ไฟล์และเอกสาร", "Documents", None),
            ("เขียนโปรแกรม", "Coding workspace", None),
            ("เครื่องมือและปลั๊กอิน", "Plugins", None),
        ),
    ),
    (
        "ผู้ช่วยส่วนตัว",
        "Personal",
        (
            ("ความทรงจำ", "Memory", None),
            ("เสียง Fairy", "Voice", "voice"),
            ("ตัวละคร Fairy", "Mascot", "mascot"),
        ),
    ),
    (
        "ระบบอัตโนมัติ",
        "Automation",
        (
            ("เวิร์กโฟลว์", "Workflows", None),
            ("งานอัตโนมัติ", "Scheduler", None),
            ("การแจ้งเตือน", "Notifications", "activity"),
        ),
    ),
    (
        "ระบบ",
        "System",
        (
            ("ทรัพยากรเครื่อง", "Hardware", "hardware"),
            ("ตั้งค่า", "Settings", "settings"),
            ("ความปลอดภัย", "Security", None),
            ("สำหรับนักพัฒนา", "Developer tools", None),
        ),
    ),
)


def navigation(main):
    menu = QMenu(main)
    en = main.t.language == "en"
    for thai, english, items in GROUPS:
        group = menu.addMenu(english if en else thai)
        for th, eng, target in items:
            name = eng if en else th
            action = group.addAction(name if target else name + " · " + main.t("planned"))
            action.setEnabled(bool(target))
            if target:
                action.triggered.connect(lambda _, route=target: main.navigate(route))
    return menu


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
        self.setWindowTitle(self.t("hardware"))
        self.setMinimumWidth(400)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(label(self.t("hardware"), heading=True))
        self.cpu = QProgressBar()
        self.ram = QProgressBar()
        layout.addWidget(label("CPU"))
        layout.addWidget(self.cpu)
        layout.addWidget(label("RAM"))
        layout.addWidget(self.ram)
        self.gpu = label("", muted=True)
        self.gpu.setWordWrap(True)
        layout.addWidget(self.gpu)
        layout.addWidget(label(main.profile.model or main.t("unconfigured")))
        refresh = button(self.t("refresh"))
        refresh.clicked.connect(self.sample)
        layout.addWidget(refresh)
        self.proc = QProcess(self)
        self.proc.finished.connect(self.gpu_done)
        self.sample()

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

        QTimer.singleShot(350, self, update)
        ram = memory()
        if ram:
            self.ram.setValue(ram.load)
            self.ram.setFormat(
                f"%p%  ·  {(ram.total - ram.free) / 2**30:.1f} / {ram.total / 2**30:.1f} GiB"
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
                    lines.append(f"{name}  ·  GPU {usage}%  ·  VRAM {used} / {total} MiB")
            if lines:
                self.gpu.setText("\n".join(lines))

    def done(self, result):
        if self.proc.state() != QProcess.ProcessState.NotRunning:
            self.proc.kill()
            self.proc.waitForFinished(1000)
        super().done(result)
