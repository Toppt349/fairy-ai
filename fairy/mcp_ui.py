"""Dialog for managing external MCP (Model Context Protocol) stdio servers."""

from __future__ import annotations

import shlex
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from . import mcp_client, paths
from .widgets import Toggle, button, dialog_header, label
from .worker import RequestWorker


def registry_path() -> Path:
    return paths.data_dir() / "mcp_servers.json"


class McpDialog(QDialog):
    """Add, enable/disable, test-connect, and remove external MCP stdio servers."""

    def __init__(self, parent, registry: mcp_client.McpRegistry | None = None) -> None:
        super().__init__(parent)
        self.main = parent
        self.colors = parent.colors  # Toggle paints itself with these
        self.motion_enabled = parent.motion_enabled
        self.registry = registry or mcp_client.McpRegistry(registry_path())
        self.probe_worker: RequestWorker | None = None
        self.to_test: list[mcp_client.McpServer] = []
        en = parent.t.language == "en"
        self.en = en
        self.setWindowTitle("MCP Servers" if en else "จัดการ MCP Server")
        self.setMinimumSize(580, 520)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)
        root.addWidget(
            dialog_header(
                "wrench",
                "MCP Servers" if en else "เซิร์ฟเวอร์ MCP ภายนอก",
                (
                    "Connect external stdio MCP tools (opt-in per server, always asks before running)."
                    if en
                    else "เชื่อมต่อเครื่องมือ MCP ภายนอก (เปิดใช้ทีละตัว และถามยืนยันก่อนทำงานเสมอ)"
                ),
                parent.colors,
                parent.devicePixelRatioF(),
            )
        )

        # Add server form
        form_box = QWidget()
        form = QFormLayout(form_box)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(8)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("เช่น github หรือ filesystem")
        self.cmd_input = QLineEdit()
        self.cmd_input.setPlaceholderText("เช่น npx หรือ python")
        self.args_input = QLineEdit()
        self.args_input.setPlaceholderText("เช่น -y @modelcontextprotocol/server-filesystem D:/docs")
        form.addRow("Name" if en else "ชื่อเซิร์ฟเวอร์", self.name_input)
        form.addRow("Command" if en else "คำสั่งรัน", self.cmd_input)
        form.addRow("Args" if en else "อาร์กิวเมนต์", self.args_input)
        add_row = QHBoxLayout()
        self.add_btn = button("Add server" if en else "เพิ่มเซิร์ฟเวอร์", primary=True)
        self.add_btn.clicked.connect(self.add_server)
        self.status_label = label("", note=True)
        self.status_label.setWordWrap(True)
        add_row.addWidget(self.add_btn)
        add_row.addWidget(self.status_label, 1)
        form.addRow(add_row)
        root.addWidget(form_box)

        # Server list
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.list_host = QWidget()
        self.list_layout = QVBoxLayout(self.list_host)
        self.list_layout.setContentsMargins(0, 4, 0, 4)
        self.list_layout.setSpacing(8)
        scroll.setWidget(self.list_host)
        root.addWidget(scroll, 1)

        footer = QHBoxLayout()
        footer.addStretch(1)
        close_btn = button("Close" if en else "ปิด")
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        root.addLayout(footer)

        self.refresh_list()

    def refresh_list(self) -> None:
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if w := item.widget():
                w.deleteLater()
        servers = self.registry.load()
        if not servers:
            self.list_layout.addWidget(
                label(
                    "No MCP servers configured yet." if self.en else "ยังไม่มี MCP Server ที่ตั้งค่าไว้",
                    note=True,
                )
            )
            self.list_layout.addStretch(1)
            return
        for srv in servers:
            row_widget = QWidget()
            row_widget.setObjectName("card")
            row = QHBoxLayout(row_widget)
            row.setContentsMargins(12, 10, 12, 10)
            row.setSpacing(10)
            info = QVBoxLayout()
            info.setSpacing(2)
            if srv.tools:
                known = f"{len(srv.tools)} tools" if self.en else f"{len(srv.tools)} เครื่องมือ"
            else:
                known = "not tested yet" if self.en else "ยังไม่ได้ทดสอบ"
            info.addWidget(label(f"{srv.name} · {known}"))
            cmd_text = " ".join((srv.command, *srv.args))
            command = label(cmd_text, muted=True)
            command.setWordWrap(True)
            info.addWidget(command)
            row.addLayout(info, 1)
            toggle = Toggle("เปิดใช้" if not self.en else "Enabled")
            toggle.setChecked(srv.enabled)
            toggle.toggled.connect(lambda on, n=srv.name: self.toggle_server(n, on))
            row.addWidget(toggle)
            test_btn = button("Test" if self.en else "ทดสอบ")
            test_btn.clicked.connect(lambda _=False, s=srv: self.test_server(s))
            row.addWidget(test_btn)
            del_btn = button("Remove" if self.en else "ลบ", flat=True)
            del_btn.clicked.connect(lambda _=False, n=srv.name: self.remove_server(n))
            row.addWidget(del_btn)
            self.list_layout.addWidget(row_widget)
        self.list_layout.addStretch(1)

    def add_server(self) -> None:
        try:
            words = shlex.shlex(self.args_input.text(), posix=True, punctuation_chars=False)
            words.whitespace_split, words.commenters, words.escape = True, "", ""  # D:\docs is a folder
            srv = mcp_client.McpServer(
                self.name_input.text().strip(),
                self.cmd_input.text().strip(),
                tuple(words),
                enabled=False,
            )
            self.registry.upsert(srv)
        except (ValueError, mcp_client.McpError) as exc:
            self.status_label.setText(str(exc))
            return
        self.name_input.clear()
        self.cmd_input.clear()
        self.args_input.clear()
        self.status_label.setText("Saved (disabled by default)." if self.en else "บันทึกแล้ว (ปิดไว้เป็นค่าเริ่มต้น)")
        self.refresh_list()

    def toggle_server(self, name: str, enabled: bool) -> None:
        self.registry.set_enabled(name, enabled)
        if enabled and (server := self.registry.find(name)):
            self.test_server(server)  # The chat knows only the tools a test has found

    def remove_server(self, name: str) -> None:
        self.registry.remove(name)
        self.refresh_list()

    def test_server(self, server: mcp_client.McpServer) -> None:
        if self.probe_worker is not None:
            self.to_test.append(server)
            return
        self.status_label.setText(
            f"Testing {server.name}... The first time can take a minute."
            if self.en
            else f"กำลังทดสอบเชื่อมต่อ {server.name}… ครั้งแรกอาจนานถึงหนึ่งนาที"
        )
        worker = RequestWorker(mcp_client.learn(self.registry, server, timeout=60.0), self)
        worker._server_name = server.name
        worker.outcome.connect(self._on_probe_done)
        worker.finished.connect(worker.deleteLater)
        worker.finished.connect(self._next_test)
        self.probe_worker = worker
        worker.start()

    def _next_test(self) -> None:
        self.probe_worker = None
        if self.to_test:
            self.test_server(self.to_test.pop(0))

    def _on_probe_done(self, state: str, result) -> None:
        name = getattr(self.sender(), "_server_name", "")
        if state == "complete" and isinstance(result, list):
            self.refresh_list()
            names = ", ".join(t.name for t in result[:5])
            if self.en:
                self.status_label.setText(f"{name}: connected ({len(result)} tools: {names})")
            else:
                self.status_label.setText(f"{name}: เชื่อมต่อสำเร็จ (พบ {len(result)} เครื่องมือ: {names})")
        else:
            self.status_label.setText(
                f"{name}: connection failed." if self.en else f"{name}: เชื่อมต่อไม่สำเร็จ ตรวจสอบคำสั่งอีกครั้ง"
            )
