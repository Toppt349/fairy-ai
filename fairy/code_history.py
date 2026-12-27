"""The Code page's history: every past session, searchable and grouped by day like the chat apps people know.

The list shows the sessions of the open project by default (so a project's page has its own history), or all
projects. A session can be pinned to the top, renamed or deleted from its right-click menu. Only plain data
about the sessions is read here; opening one is the page's job.
"""

import json
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QInputDialog,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QVBoxLayout,
    QWidget,
)

from .core import FairyError
from .icons import icon
from .widgets import Toggle, button, label

GROUPS = ("วันนี้", "เมื่อวาน", "7 วันที่ผ่านมา", "เก่ากว่านั้น")


def day_group(created: float, now: float | None = None) -> int:
    """0 today, 1 yesterday, 2 within a week, 3 older, by the calendar day on this computer."""
    now = time.time() if now is None else now
    today = time.localtime(now)
    midnight = time.mktime((today.tm_year, today.tm_mon, today.tm_mday, 0, 0, 0, 0, 0, -1))
    if created >= midnight:
        return 0
    if created >= midnight - 86400:
        return 1
    if created >= midnight - 6 * 86400:
        return 2
    return 3


def summary(data: dict) -> dict:
    """What the list needs to know about a session, so searching never touches the files again."""
    turns = data.get("turns") or []
    changed, tasks = set(), []
    for turn in turns:
        tasks.append(str(turn.get("task", "")))
        for event in turn.get("events") or []:
            if event.get("type") == "tool" and event.get("tool") == "edit" and event.get("path"):
                changed.add(event["path"])
    folder = str(data.get("folder", ""))
    return {
        "id": data.get("id", ""),
        "title": str(data.get("title") or (tasks[0] if tasks else "")),
        "folder": folder,
        "project": Path(folder).name if folder else "",
        "created": data.get("created", 0),
        "turns": len(turns),
        "files": len(changed),
        "tasks": " ".join(tasks),
        "pinned": bool(data.get("pinned")),
    }


def matches(entry: dict, query: str) -> bool:
    words = query.lower().split()
    text = f"{entry['title']} {entry['project']} {entry['tasks']}".lower()
    return all(word in text for word in words)


def order(entries: list[dict]) -> list[dict]:
    return sorted(entries, key=lambda e: (not e["pinned"], -float(e["created"] or 0)))


def update_session(folder: Path, session_id: str, **fields) -> bool:
    """Change fields of a saved session file (title, pinned). False if it is not there."""
    if not session_id or not all(c.isalnum() or c == "-" for c in session_id):
        return False
    path = Path(folder) / f"{session_id}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(data, dict):
        return False
    data.update(fields)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return True


def delete_session(folder: Path, session_id: str) -> bool:
    if not session_id or not all(c.isalnum() or c == "-" for c in session_id):
        return False
    path = Path(folder) / f"{session_id}.json"
    if not path.is_file():
        return False
    path.unlink()
    return True


def on_keys(view, keys, act) -> None:
    """Call `act` for these keys while `view` has the focus."""
    for key in keys:
        shortcut = QShortcut(QKeySequence(key), view, activated=act)
        shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)


class HistoryPanel(QWidget):
    opened = Signal(str)

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.entries: list[dict] = []
        self.stale = True
        self.setMinimumWidth(190)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("ค้นหาประวัติ…")
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("ค้นหาประวัติการเขียนโค้ด")
        self.defer = QTimer(self, singleShot=True, interval=120)
        self.defer.timeout.connect(self.show_entries)
        self.search.textChanged.connect(lambda _: self.defer.start())
        self.here = Toggle("เฉพาะโปรเจกต์นี้")
        self.here.setChecked(True)
        self.here.setAccessibleName("แสดงเฉพาะประวัติของโปรเจกต์นี้")
        self.here.toggled.connect(lambda _: self.show_entries())
        self.list = QListWidget()
        self.list.setObjectName("codeHistory")
        self.list.setAccessibleName("ประวัติการเขียนโค้ด")
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setWordWrap(True)
        self.list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.menu)
        self.list.itemClicked.connect(self.clicked)
        on_keys(self.list, ("Return", "Enter"), lambda: self.with_current(lambda e: self.opened.emit(e["id"])))
        on_keys(self.list, ("F2",), lambda: self.with_current(self.ask_rename))
        on_keys(self.list, ("Del",), lambda: self.with_current(self.ask_delete))
        self.more = button("")  # On the row under the pointer, or the row chosen with the arrow keys
        self.more.setParent(self.list.viewport())
        self.more.setObjectName("codeRowMore")
        self.more.setFixedSize(28, 28)
        self.more.setAccessibleName("จัดการรายการประวัติที่เลือก")
        self.more.setToolTip("ปักหมุด เปลี่ยนชื่อ (F2) หรือลบ (Delete)")
        self.more.clicked.connect(lambda: self.menu(self.more.geometry().center()))
        self.more.hide()
        self.list.setMouseTracking(True)
        self.list.itemEntered.connect(self.place_more)
        self.list.currentItemChanged.connect(lambda item, _: self.place_more(item))
        self.list.verticalScrollBar().valueChanged.connect(lambda _: self.more.hide())
        self.empty = label("", note=True)
        self.empty.setObjectName("codeHistoryEmpty")
        self.empty.setWordWrap(True)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        column.addWidget(self.search)
        column.addWidget(self.here)
        column.addWidget(self.list, 1)
        column.addWidget(self.empty, 1)

    def showEvent(self, event):
        super().showEvent(event)
        if self.stale:
            self.refresh()

    def refresh(self) -> None:
        """Read the saved sessions again (when the panel is on screen) and redraw."""
        if not self.isVisible():
            self.stale = True
            return
        self.stale = False
        from .code_page import list_sessions  # The page owns where sessions are kept

        self.entries = [summary(data) for data in list_sessions(self.page.main)]
        self.show_entries()

    def with_current(self, act) -> None:
        item = self.list.currentItem()
        wanted = item.data(Qt.ItemDataRole.UserRole) if item else None
        entry = next((e for e in self.entries if wanted and e["id"] == wanted), None)
        if entry is not None:
            act(entry)

    def place_more(self, item) -> None:
        shown = item is not None and bool(item.data(Qt.ItemDataRole.UserRole))
        self.more.setVisible(shown)
        if shown:
            row = self.list.visualItemRect(item)
            self.more.setIcon(icon("dots", self.page.main.colors.muted, 16, self.devicePixelRatioF()))
            self.more.move(row.right() - 32, row.center().y() - 14)
            self.more.raise_()

    def visible_entries(self) -> list[dict]:
        try:
            folder = self.page.folder()
        except FairyError:  # The store is closed (the window is going away)
            return []
        found = [
            e
            for e in self.entries
            if (not self.here.isChecked() or not folder or e["folder"] == folder)
            and matches(e, self.search.text())
        ]
        return order(found)

    def show_entries(self) -> None:
        current = self.page.session.get("id")
        self.list.clear()
        entries = self.visible_entries()
        last = None
        in_project = self.here.isChecked() and bool(self.page.folder())
        heading = QFont(self.list.font())
        heading.setBold(True)
        for entry in entries:
            group = -1 if entry["pinned"] else day_group(entry["created"])
            if group != last:
                last = group
                header = QListWidgetItem("📌 ปักหมุด" if group == -1 else GROUPS[group])
                header.setFlags(Qt.ItemFlag.NoItemFlags)
                header.setFont(heading)
                self.list.addItem(header)
            recent = day_group(entry["created"]) < 2  # The heading says which day it was
            stamp = time.strftime("%H:%M" if recent else "%d/%m", time.localtime(entry["created"] or 0))
            parts = [] if in_project else [entry["project"] or "-"]
            parts.append(f"{entry['turns']} งาน")
            if entry["files"]:
                parts.append(f"แก้ {entry['files']} ไฟล์")
            parts.append(stamp)
            item = QListWidgetItem(f"{entry['title'][:60] or '(ไม่มีชื่อ)'}\n{' · '.join(parts)}")
            item.setData(Qt.ItemDataRole.UserRole, entry["id"])
            item.setToolTip(entry["folder"] + "\n" + entry["tasks"][:300])
            self.list.addItem(item)
            if entry["id"] == current:
                item.setSelected(True)
                self.list.setCurrentItem(item)
        self.list.setVisible(
            bool(entries)
        )  # With nothing to list, the message fills the pane instead of sitting under an empty box
        self.empty.setVisible(not entries)
        if entries:
            self.empty.setText("")
        else:
            self.empty.setText(
                "ไม่พบประวัติที่ตรงกับคำค้น"
                if self.search.text().strip()
                else "ยังไม่มีประวัติ งานที่เสร็จแล้วจะมาอยู่ที่นี่ ปุ่มจุดสามจุดที่รายการใช้ปักหมุด เปลี่ยนชื่อ หรือลบ"
            )

    def ids(self) -> list[str]:
        found = []
        for row in range(self.list.count()):
            value = self.list.item(row).data(Qt.ItemDataRole.UserRole)
            if value:
                found.append(value)
        return found

    def clicked(self, item) -> None:
        session_id = item.data(Qt.ItemDataRole.UserRole)
        if session_id:
            self.opened.emit(session_id)

    def menu(self, position) -> None:
        item = self.list.itemAt(position)
        session_id = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not session_id:
            return
        entry = next((e for e in self.entries if e["id"] == session_id), None)
        if entry is None:
            return
        menu = QMenu(self)
        actions = {
            menu.addAction("เปิด"): lambda: self.opened.emit(session_id),
            menu.addAction("เลิกปักหมุด" if entry["pinned"] else "ปักหมุด"): lambda: (
                self.page.pin_session(session_id, not entry["pinned"])
            ),
            menu.addAction("เปลี่ยนชื่อ…"): lambda: self.ask_rename(entry),
            menu.addAction("ลบ…"): lambda: self.ask_delete(entry),
        }
        chosen = menu.exec(self.list.viewport().mapToGlobal(position))
        if chosen in actions:
            actions[chosen]()

    def ask_rename(self, entry: dict) -> None:
        title, accepted = QInputDialog.getText(self, "เปลี่ยนชื่อ", "ชื่อใหม่", text=entry["title"])
        if accepted and title.strip():
            self.page.rename_session(entry["id"], title.strip())

    def ask_delete(self, entry: dict) -> None:
        main = self.page.main
        if main.confirm(
            "ลบประวัตินี้?",
            f"จะลบ “{entry['title'][:60]}” ออกจากประวัติ (ไฟล์โค้ดในโปรเจกต์ไม่ถูกแตะ และลบแล้วเอากลับไม่ได้)",
            "ลบ",
        ):
            self.page.delete_session_by_id(entry["id"])
