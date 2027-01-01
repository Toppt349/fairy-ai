"""The Code page: a chat made for working on a project, in the manner of Claude Code and Codex.

Pick a project folder, say what you want, and watch Fairy think (a short thought for each step, a plan
that ticks off as it goes), read and search the code, propose changes as diffs you accept or refuse right in
the transcript, and run tests. Slash commands (/undo, /diff, /mode, /plan, /init, /commit, /clear, /folder, /help, and the project's own in
.fairy/commands), `!command`, Shift+Tab (next mode), Up (earlier message) and @file mentions work in the box. A FAIRY.md,
CLAUDE.md or AGENTS.md in the project is read before each task. Every session is saved and can be reopened.
"""

import asyncio
import json
import os
import re
import threading
import time
import uuid
from contextlib import suppress
from pathlib import Path

from PySide6.QtCore import (
    QBuffer,
    QElapsedTimer,
    QEvent,
    QIODevice,
    QPoint,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QColor, QImage, QPainter, QTextCursor
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPlainTextEdit,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from . import code_git, code_memory, code_tools, loader25d
from .appearance import glass, glass_edge, rgba, scaled
from .code_cards import (
    AskCard,
    Card,
    CommandCard,
    EditCard,
    Note,
    PlanCard,
    ReviewDialog,
    StatusIcon,
    StepsFold,
    Thought,
    ToolCard,
    UserCard,
)
from .code_examples import ExampleStore, build
from .code_history import HistoryPanel, delete_session, on_keys, update_session
from .code_speed import SPEEDS, CodingStream, attachments
from .code_tools import Workspace, WorkspaceError
from .code_ui import DiffColors
from .code_widgets import Centered, Segmented, Welcome
from .coder import CodeAgent, CodeError, coding_seconds
from .core import FairyError, Profile, Provider
from .icons import icon
from .local_llm import shared
from .providers import ChatProvider
from .timeline import Entry
from .widgets import ActionButton, ChatInput, RenderedMessage, Select, button, label
from .worker import RequestWorker

MODES = (
    ("ask", "ถามก่อนแก้ทุกครั้ง"),
    ("edits", "แก้ไฟล์ได้เลย (ถามเฉพาะคำสั่ง)"),
    ("auto", "ทำเลยไม่ต้องถาม (คำสั่งเสี่ยงยังถาม)"),
    ("read", "อ่านอย่างเดียว"),
)
COMMANDS = (
    ("/help", "แสดงคำสั่งที่ใช้ได้"),
    ("/plan ", "วางแผนอย่างเดียว ไม่แก้อะไร เช่น /plan เพิ่มระบบล็อกอิน"),
    ("/undo", "ย้อนกลับการแก้ไฟล์ล่าสุด"),
    ("/diff", "ดูการเปลี่ยนแปลงทั้งหมดในเซสชันนี้"),
    ("/mode ", "เปลี่ยนโหมด: ask, edits, auto หรือ read"),
    ("/folder", "เลือกโฟลเดอร์โปรเจกต์"),
    ("/clear", "เริ่มเซสชันใหม่"),
    ("/compact", "ย่อประวัติรอบก่อนหน้าให้สั้นลงเพื่อประหยัดบริบท"),
    ("/init", "สร้างไฟล์ FAIRY.md บอกเรื่องโปรเจกต์ (Fairy อ่านก่อนทำงานทุกครั้ง)"),
    ("/commit", "commit การเปลี่ยนแปลงทั้งหมด (ถามก่อน) เช่น /commit แก้บั๊ก add"),
    ("/preview", "เปิดดูตัวอย่างไฟล์ HTML/SVG ใน Live Canvas เช่น /preview index.html"),
    ("/collect", "เก็บตัวอย่างงานไว้ฝึกโมเดลในเครื่อง: /collect on, off, export"),
    ("/mark ", "ติดป้ายงานล่าสุด: /mark good หรือ /mark bad"),
)
MENTION = re.compile(r'(?<!\S)@(?:"([^"\n]+)"|([^\s@"]+))')


def file_tag(path: str) -> str:
    return f'@"{path}"' if re.search(r"[\s@]|[.,;:)]$", path) else f"@{path}"


def tagged_paths(text: str) -> list[str]:
    return [quoted or plain.rstrip(".,;:)") for quoted, plain in MENTION.findall(text)]


SUGGEST = re.compile(r"(?:^|\s)([/@][^\s]*)$")
KEEP_SESSIONS = 200
MAX_MENTIONS = 3
INDEX_LIMIT = 2500
TURNS_REMEMBERED = 4
NARROW = 940  # Below this width the panel takes turns with the conversation.


def sessions_folder(main) -> Path:
    folder = Path(main.code_data_dir()) / "sessions"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def new_session(folder: str, mode: str) -> dict:
    return {
        "id": time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4],
        "folder": folder,
        "title": "",
        "created": int(time.time()),
        "mode": mode,
        "turns": [],
    }


def save_session(main, session: dict) -> None:
    if not session["turns"]:
        return
    path = sessions_folder(main) / f"{session['id']}.json"
    path.write_text(json.dumps(session, ensure_ascii=False), encoding="utf-8")
    files = sorted(path.parent.glob("*.json"))
    for old in files[:-KEEP_SESSIONS]:
        if old == path:
            continue
        try:
            pinned = bool(json.loads(old.read_text(encoding="utf-8")).get("pinned"))
        except (OSError, ValueError, AttributeError):
            pinned = False
        if not pinned:  # A pinned session is kept however old it is
            old.unlink(missing_ok=True)


def list_sessions(main, folder: str = "", *, limit: int = 0) -> list[dict]:
    found = []
    files = sorted(sessions_folder(main).glob("*.json"), reverse=True)
    if limit:
        def modified(path):
            try:
                return path.stat().st_mtime_ns
            except OSError:
                return 0
        files.sort(key=modified, reverse=True)
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (
            isinstance(data, dict)
            and data.get("id")
            and data.get("turns")
            and (not folder or Path(str(data.get("folder"))) == Path(folder))
        ):
            found.append(data)
            if limit and len(found) == limit:
                break
    return found


def recent_projects(main, current: str) -> list[tuple[str, int]]:
    """Up to three other projects that are still there, latest first, with when each was last used."""
    found: dict[str, int] = {}
    # shortcut: looks in the newest 40 sessions only, keep a list of projects if older ones are missed
    for path in sorted(sessions_folder(main).glob("*.json"), reverse=True)[:40]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            folder, used = str(data.get("folder") or ""), int(data.get("created") or 0)
        except (OSError, ValueError, TypeError, AttributeError):
            continue
        if folder and folder not in found and folder != current and Path(folder).is_dir():
            found[folder] = used
            if len(found) == 3:
                break
    return list(found.items())


def read_session(main, session_id: str) -> dict | None:
    if not session_id or not all(c.isalnum() or c == "-" for c in session_id):
        return None
    try:
        data = json.loads(
            (sessions_folder(main) / f"{session_id}.json").read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("turns"), list) else None


class CodeRunner(RequestWorker):
    """Runs the agent off the Qt thread; `event` carries what it does, and `answer` carries the user's yes or no."""

    event = Signal(object)

    def __init__(self, factory, parent=None):
        super().__init__(factory(self.announce, self.approve), parent)

    def announce(self, event):
        self.event.emit(event)

    async def approve(self, kind, title, detail, warn):
        loop = asyncio.get_running_loop()
        self.pending = loop.create_future()
        try:
            return await self.pending
        finally:
            self.pending = None

    def answer(self, allowed: bool) -> None:
        with self.guard:
            future = getattr(self, "pending", None)
            if self.loop is not None and future is not None:
                self.loop.call_soon_threadsafe(
                    lambda: future.done() or future.set_result(bool(allowed))
                )


class Thinking(QWidget):
    """The 2.5D "thinking" picture, the step Fairy is on, and how long it has been working."""

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.setFixedHeight(40)
        self.clock = QElapsedTimer()
        self.timer = QTimer(self, interval=40)
        self.timer.timeout.connect(self.update)
        self.text = "กำลังคิด…"
        self.hide()

    def begin(self) -> None:
        self.clock.start()
        self.text = "กำลังคิด…"
        self.show()
        if self.page.main.motion_enabled:
            self.timer.start()

    def end(self) -> None:
        self.timer.stop()
        self.hide()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        colors = self.page.main.colors
        loader25d.paint_thinking(
            painter,
            QRectF(0, 5, 44, 30),
            self.clock.elapsed() / 1000 if self.timer.isActive() else 0.4,
            colors,
        )
        painter.setPen(QColor(colors.muted))
        seconds = self.clock.elapsed() // 1000 if self.clock.isValid() else 0
        painter.drawText(
            QRectF(54, 0, self.width() - 60, 40),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            f"{self.text}  ({seconds} วินาที)",
        )


class Suggest(QListWidget):
    """The pop-up that lists slash commands or project files as the user types / or @."""

    picked = Signal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("codeSuggest")
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.itemClicked.connect(lambda item: self.picked.emit(item.data(Qt.ItemDataRole.UserRole)))
        self.hide()

    def show_items(self, rows) -> None:
        self.clear()
        for value, hint in rows[:60]:
            item = QListWidgetItem(f"{value.strip()}    {hint}" if hint else value)
            item.setData(Qt.ItemDataRole.UserRole, value)
            self.addItem(item)
        if not self.count():
            self.hide()
            return
        self.setCurrentRow(0)
        self.setFixedHeight(min(8, self.count()) * self.sizeHintForRow(0) + 12)  # The rest scrolls
        self.show()
        self.raise_()

    def step(self, amount: int) -> None:
        self.setCurrentRow(max(0, min(self.count() - 1, self.currentRow() + amount)))

    def accept(self) -> bool:
        item = self.currentItem()
        if item is None or not self.isVisible():
            return False
        self.picked.emit(item.data(Qt.ItemDataRole.UserRole))
        return True


class CodeInput(ChatInput):
    """The box: Enter sends, and the suggestion list takes the arrow keys, Tab and Enter while it is open."""

    def __init__(self, page):
        super().__init__()
        self.page = page

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.page.ring(True)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.page.ring(False)

    def insertFromMimeData(self, source):
        if source is not None and source.hasImage():
            self.page.paste_image(source.imageData())
            return
        super().insertFromMimeData(source)

    def keyPressEvent(self, event):
        menu = self.page.suggest
        if menu.isVisible():
            key = event.key()
            if key == Qt.Key.Key_Down:
                menu.step(1)
                return
            if key == Qt.Key.Key_Up:
                menu.step(-1)
                return
            if key in {Qt.Key.Key_Tab, Qt.Key.Key_Return, Qt.Key.Key_Enter} and menu.accept():
                return
            if key == Qt.Key.Key_Escape:
                menu.hide()
                return
        key, mods = event.key(), event.modifiers()
        if key == Qt.Key.Key_Backtab or (key == Qt.Key.Key_Tab and mods & Qt.KeyboardModifier.ShiftModifier):
            self.page.cycle_mode()
            return
        if key == Qt.Key.Key_Escape and self.page.runner is not None:
            self.page.stop()
            return
        page = self.page
        shown = self.toPlainText()
        if key == Qt.Key.Key_Up and page.sent and (not shown or (page.recall and shown == page.sent[-page.recall])):
            self.page.recall_previous()
            return
        super().keyPressEvent(event)


class Dictation:
    """The Code page's message box as the voice's target: it reads and writes the draft and shows the voice's notices."""

    def __init__(self, page):
        self.page = page

    def text(self) -> str:
        return self.page.input.toPlainText()

    def set(self, text: str, caret: int | None = None) -> None:
        self.page.input.setPlainText(text)
        cursor = self.page.input.textCursor()
        cursor.setPosition(len(text) if caret is None else min(caret, len(text)))
        self.page.input.setTextCursor(cursor)

    def say(self, text: str) -> None:
        self.page.hint.setText(text)
        self.page.notice.start(6000)


class MenuControl(ActionButton):
    """A small menu trigger with a font-independent disclosure mark."""

    def __init__(self):
        super().__init__("")
        self.setProperty("flat", True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("QPushButton { padding-right: 20px; }")

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(self.palette().buttonText().color())
        x, y = self.width() - 11, self.height() // 2
        painter.drawLine(x - 3, y - 1, x, y + 2)
        painter.drawLine(x, y + 2, x + 3, y - 1)
        painter.end()


class ModelMenu(QMenu):
    """Native keyboard navigation with visible section names on Windows."""

    def __init__(self, anchor, colors):
        super().__init__(anchor)
        self.colors = c = colors
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumWidth(288)
        self.setStyleSheet(f"""
            QMenu {{ background: {c.surface}; border: 1px solid {c.line};
                     border-radius: 17px; padding: 8px; color: {c.text}; }}
            QMenu::item {{ padding: 8px 22px 8px 20px; border-radius: 10px; }}
            QMenu::icon {{ left: 10px; }}
            QMenu::item:selected {{ background: {c.hover}; }}
            QMenu::item:checked {{ color: {c.accent}; background: {rgba(c.accent, 0.11)}; }}
            QMenu::item:checked:selected {{ background: {rgba(c.accent, 0.19)}; }}
            QMenu::separator {{ height: 1px; background: {c.line}; margin: 7px 10px; }}
        """)

    def heading(self, title):
        section = QWidgetAction(self)
        caption = label(title)
        caption.setStyleSheet(
            f"background: transparent; color: {self.colors.muted}; font-size: 13px;"
            "font-weight: 600; padding: 7px 11px 4px;"
        )
        section.setDefaultWidget(caption)
        section.setEnabled(False)
        self.addAction(section)

    def mark(self, item, symbol):
        selected = item.isChecked()
        color = self.colors.accent if selected else self.colors.muted
        item.setIcon(icon("check" if selected else symbol, color, 18, self.devicePixelRatioF()))


class CodePage(QWidget):
    shell_done = Signal(str)  # The output of a `!command` or a /commit, from its thread

    def __init__(self, main):
        super().__init__()
        self.main = main
        self.session = new_session("", main.store.preference("code_mode", "ask"))
        self.runner: CodeRunner | None = None
        self.cards: dict[int, ToolCard] = {}
        self.plan: PlanCard | None = None
        self.turn: dict | None = None
        self.turn_cards: list[QWidget] = []  # What the feed shows of the turn that is running or being opened
        self.asker: ToolCard | None = None  # The card that waits for the user's yes or no
        self.tokens = 0
        self.speed = main.store.preference("code_speed", "fast")
        if self.speed not in SPEEDS:
            self.speed = "fast"
        self.standard_rates = {}
        self.doing = ""  # The step Fairy is on, in words
        self.index: list[str] = []
        self.dictation = Dictation(self)
        self.shell_done.connect(self.note)
        self.noted = ""  # The notes file already announced in this session
        self.sent: list[str] = []  # What was sent from the box, for the Up key
        self.project_drafts: dict[Path, str] = {}
        self.full_access = threading.Event()
        self.access_root = None
        self.recall = 0
        self.notice = QTimer(self)  # While it runs, a message from the voice stays in the hint line
        self.notice.setSingleShot(True)
        self.notice.timeout.connect(self.sync_mic)
        self.setObjectName("codePage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)

        # Header: the project and its git branch, then what the side panel shows and a new session.
        header = self.header = QHBoxLayout()
        header.setContentsMargins(12, 8, 14, 8)
        header.setSpacing(5)
        self.back = button("Fairy", tool=True)
        self.back.clicked.connect(lambda: main.navigate("chat"))
        self.options = button("", tool=True)
        self.options.clicked.connect(lambda: main.open_settings(section="code"))
        self.thread_title = label("", strong=True)
        self.thread_title.setObjectName("threadTitle")
        self.thread_title.setMinimumWidth(0)
        self.thread_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thread_title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.folder_button = button("", pill=True)
        self.project_menu = QMenu(self)
        self.project_menu.aboutToShow.connect(self.populate_projects)
        self.folder_button.setMenu(self.project_menu)
        self.branch = label("")
        self.branch.setObjectName("codeBranch")
        self.branch.hide()
        self.mode = (
            Select()
        )  # The value behind the mode buttons, and what the slash command and the tests drive
        for key, name in MODES:
            self.mode.addItem(name, key)
        self.mode.setCurrentIndex(max(0, self.mode.findData(self.session["mode"])))
        self.mode.currentIndexChanged.connect(self.mode_changed)
        self.mode.hide()
        self.mode_seg = Segmented([key for key, _ in MODES])
        self.mode_seg.setParent(self)
        self.mode_seg.hide()
        self.mode_seg.set(self.session["mode"])
        self.mode_seg.chosen.connect(lambda key: self.mode.setCurrentIndex(self.mode.findData(key)))
        self.usage = label("", muted=True)
        self.usage.setObjectName("codeUsage")
        self.fresh = button("")
        self.fresh.clicked.connect(self.start_over)
        self.undo_button = button("", quick=True)
        self.undo_button.clicked.connect(self.undo)
        self.files_button = button("")
        self.files_button.setCheckable(True)
        self.files_button.toggled.connect(lambda on: self.show_side("files", on))
        self.history_button = button("")
        self.history_button.setCheckable(True)
        self.history_button.toggled.connect(lambda on: self.show_side("history", on))
        self.narrow = False
        self.wordy = True  # The three buttons at the right have their words, not only their pictures
        self.header_need = 0
        for widget, glyph, role in (
            (self.back, "back", "muted"),
            (self.options, "settings", "muted"),
            (self.folder_button, "folder", "accent"),
            (self.files_button, "file", "state"),
            (self.history_button, "chat", "state"),
            (self.fresh, "plus", "muted"),
            (self.undo_button, "refresh", "muted"),
        ):
            main.icon_roles.append((widget, glyph, role))
        header.addWidget(self.back)
        for widget in (self.fresh, self.history_button, self.files_button):
            widget.setProperty("tool", True)
            header.addWidget(widget)
        header.addWidget(self.thread_title, 1)
        header.addWidget(self.folder_button)
        header.addWidget(self.branch)
        header.addWidget(self.options)
        column.addLayout(header)

        # Body: the file tree and the transcript.
        self.split = QSplitter(Qt.Orientation.Horizontal)
        self.split.setChildrenCollapsible(False)
        self.split.setHandleWidth(12)  # The width in the stylesheet does not count
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setAccessibleName("ไฟล์ในโปรเจกต์")
        self.tree.itemExpanded.connect(self.expand_folder)
        self.tree.itemClicked.connect(self.tree_clicked)
        on_keys(self.tree, ("Return", "Enter"), self.tree_entered)
        self.history_panel = HistoryPanel(self)
        self.history_panel.opened.connect(self.open_session)
        self.side = QFrame()
        self.side.setObjectName("codeSide")
        self.side.setMinimumWidth(220)
        side_column = QVBoxLayout(self.side)
        side_column.setContentsMargins(12, 8, 8, 8)
        side_column.setSpacing(4)
        side_head = QHBoxLayout()
        self.side_title = label("", strong=True)
        self.side_title.setObjectName("codeSideTitle")
        self.side_close = button("", iconButton=True)
        self.side_close.setFixedSize(28, 28)
        self.side_close.clicked.connect(self.close_side)
        main.icon_roles.append((self.side_close, "close", "muted"))
        side_head.addWidget(self.side_title, 1)
        self.pick_files = button("", quick=True)
        self.pick_files.clicked.connect(self.attach_files)
        side_head.addWidget(self.pick_files)
        side_head.addWidget(self.side_close)
        side_column.addLayout(side_head)
        self.side_how = label("", muted=True)
        self.side_how.setObjectName("codeSideHow")
        self.side_how.setWordWrap(True)
        self.side_how.setIndent(0)
        side_column.addWidget(self.side_how)
        self.file_query = QLineEdit()
        self.file_query.setClearButtonEnabled(True)
        self.file_query.textChanged.connect(self.filter_files)
        self.file_query.returnPressed.connect(self.choose_result)
        side_column.addWidget(self.file_query)
        self.pages = QStackedWidget()  # The files of the project, or the history of the sessions
        self.pages.addWidget(self.tree)
        self.pages.addWidget(self.history_panel)
        side_column.addWidget(self.pages, 1)
        self.recent_title = label("", muted=True)
        self.recent_title.setObjectName("codeThreads")
        self.recent_tasks = QListWidget()
        self.recent_tasks.setObjectName("projectTasks")
        self.recent_tasks.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.recent_tasks.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.recent_tasks.itemClicked.connect(self.resume_task)
        on_keys(self.recent_tasks, ("Return", "Enter"), lambda: self.resume_task(self.recent_tasks.currentItem()))
        side_column.insertWidget(0, self.recent_title)
        side_column.insertWidget(1, self.recent_tasks)
        self.split.addWidget(self.side)
        right = self.right = QWidget()
        right_column = QVBoxLayout(right)
        right_column.setContentsMargins(12, 0, 18, 14)
        right_column.setSpacing(8)
        self.foot = Centered()  # The status, the changes and the message box, under the feed's column
        foot = QVBoxLayout(self.foot)
        foot.setSpacing(8)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.viewport().setAutoFillBackground(False)
        self.following = True  # Whether the feed keeps scrolling to the newest card
        bar = self.scroll.verticalScrollBar()
        # Follow the newest card; the welcome (no cards yet) stays at its top.
        bar.rangeChanged.connect(
            lambda _a, high: (
                bar.setValue(high) if self.following and self.empty.isHidden() else None
            )
        )
        bar.valueChanged.connect(
            lambda value: setattr(self, "following", bar.maximum() - value < 60)
        )
        holder = self.holder = Centered(self.scroll)
        holder.setObjectName("feed")  # The same see-through look as the other pages
        self.feed = QVBoxLayout(holder)
        self.feed.setSpacing(8)
        self.empty = Welcome(main.t)
        self.empty.idea.connect(self.use_idea)
        self.empty.choose.connect(self.choose_folder)
        self.empty.use.connect(self.use_folder)
        self.feed.addWidget(self.empty, 1)
        self.feed.addStretch()
        self.scroll.setWidget(holder)
        right_column.addWidget(self.scroll, 1)
        self.thinking = Thinking(self)
        self.goto_button = button("", quick=True)
        self.goto_button.clicked.connect(self.go_to_question)
        self.goto_button.hide()
        status = QHBoxLayout()
        status.addWidget(self.thinking, 1)
        self.rate = label("", muted=True)
        self.rate.hide()
        status.addWidget(self.rate)
        status.addWidget(self.goto_button)
        foot.addLayout(status)
        self.changes = QFrame()
        self.changes.setObjectName("codeChanges")
        strip = QHBoxLayout(self.changes)
        strip.setContentsMargins(12, 6, 12, 6)
        self.changes_text = label("", muted=True)
        self.diff_button = button("", quick=True)
        self.diff_button.clicked.connect(self.show_diff)
        strip.setSpacing(8)
        strip.addWidget(self.changes_text, 1)
        strip.addWidget(self.diff_button)
        strip.addWidget(self.undo_button)
        self.changes.hide()
        foot.addWidget(self.changes)
        self.revoke = button("", quick=True)
        self.revoke.clicked.connect(self.revoke_access)
        self.revoke.hide()
        foot.addWidget(self.revoke)
        # The box.
        self.composer = QWidget()
        compose = QVBoxLayout(self.composer)
        compose.setContentsMargins(0, 0, 0, 0)
        compose.setSpacing(6)
        box = self.box = QFrame()
        box.setObjectName("codeBox")
        box_layout = QVBoxLayout(box)
        box_layout.setContentsMargins(14, 12, 12, 10)
        box_layout.setSpacing(6)
        self.input = CodeInput(self)
        self.input.setAcceptRichText(False)
        self.input.setFixedHeight(66)
        self.input.setPlaceholderText("")
        self.input.submitted.connect(self.submit)
        self.input.textChanged.connect(self.update_suggestions)
        self.input.textChanged.connect(self.sync_box)
        self.input.textChanged.connect(self.fit_input)
        box_layout.addWidget(self.input)
        row = QHBoxLayout()
        row.setSpacing(4)
        self.hint = label("", note=True)  # What the chosen mode may do, or what the voice hears
        self.hint.setObjectName("codeHint")
        self.hint.setWordWrap(True)
        self.mic = button("")
        self.mic.setObjectName("codeMic")
        self.mic.setIconSize(QSize(17, 17))
        self.mic.pressed.connect(lambda: main.voice.press(target=self.dictation))
        self.mic.released.connect(main.voice.release)
        main.icon_roles.append((self.mic, "voice", "muted"))
        self.send_button = button("", primary=True)
        self.send_button.setObjectName("codeSend")
        self.send_button.clicked.connect(self.submit)
        self.send_button.setFixedSize(32, 32)
        self.stop_button = button("")
        self.stop_button.setObjectName("codeStop")
        self.stop_button.setFixedSize(32, 32)
        self.stop_button.clicked.connect(self.stop)
        self.stop_button.hide()
        main.icon_roles.append((self.stop_button, "stop", "danger"))
        self.slash_button = button("", flat=True)
        self.effort_btn = button("", flat=True)
        self.effort_btn.setObjectName("codeEffort")
        self.effort_btn.setIconSize(QSize(15, 15))
        self.effort_btn.clicked.connect(self.choose_effort)
        self.speed_btn = MenuControl()
        self.speed_btn.setObjectName("codeSpeed")
        self.speed_btn.clicked.connect(self.choose_speed)
        self.slash_button.clicked.connect(lambda: self.offer("/"))
        self.at_button = button("", flat=True)
        self.at_button.clicked.connect(lambda: self.offer("@"))
        self.attach = button("", flat=True)
        self.attach.setObjectName("codeAttach")
        self.attach.setFixedSize(32, 32)
        self.attach.clicked.connect(self.attachment_menu)
        main.icon_roles.append((self.attach, "plus", "text"))
        self.permission = MenuControl()
        self.permission.clicked.connect(self.permission_menu)
        main.icon_roles.append((self.permission, "hand", "muted"))
        self.model_btn = MenuControl()
        self.model_btn.clicked.connect(self.model_menu)
        self.at_button.setParent(self)
        self.at_button.hide()
        self.slash_button.setParent(self)
        self.slash_button.hide()
        row.addWidget(self.attach)
        row.addWidget(self.permission)
        row.addStretch(1)
        for widget in (self.model_btn, self.effort_btn, self.mic, self.stop_button, self.send_button):
            row.addWidget(widget)
        box_layout.addLayout(row)
        compose.addWidget(box)
        below = self.below = QHBoxLayout()
        below.setSpacing(4)
        below.addWidget(self.speed_btn)
        below.addWidget(self.hint, 1)
        below.addWidget(self.usage)
        compose.addLayout(below)
        box.installEventFilter(self)
        self.empty.compose.addWidget(self.composer)
        right_column.addWidget(self.foot)
        self.suggest = Suggest(self)
        self.suggest.picked.connect(self.accept_suggestion)
        self.split.addWidget(right)
        self.split.setStretchFactor(1, 1)
        self.split.setSizes([264, 800])
        column.addWidget(self.split, 1)
        self.open_side(self.kept_side())
        self.restyle()
        self.retranslate()
        self.refresh_header()

    # -- look ------------------------------------------------------------------------------------

    def restyle(self) -> None:
        c = self.main.colors
        DiffColors.light = QColor(c.text).lightness() < 128  # Dark letters mean a light theme
        for view in self.findChildren(QPlainTextEdit):
            if getattr(view, "colorizer", None) is not None:
                view.colorizer.apply()
                view.tint()
        amber = "#8A5A00" if DiffColors.light else "#F5B454"
        paper, rail, field = c.shell, c.sidebar, glass(c)
        stroke, muted, ink, hover = c.line, c.muted, c.text, c.hover
        self.setStyleSheet(
            scaled(
                f"""
            QWidget#feed {{ background: transparent; }}
            QFrame#codeCard {{ background: {field}; border: 1px solid {stroke}; border-radius: 16px; }}
            QFrame#codeCard[state="user"] {{ background: {c.hover}; border-color: transparent; margin-top: 12px; }}
            QFrame#codeCard[state="user"] QLabel {{ font-weight: 600; }}
            QFrame#codeCard[state="asking"] {{ background: {field}; border-color: {amber}; }}
            QFrame#codeCard[state="fail"] {{ background: {rgba(c.danger, 0.07)}; border-color: {rgba(c.danger, 0.6)}; }}
            QFrame#codeCard[slim="true"] {{ background: transparent; border-color: transparent; }}
            QFrame#codeCard[slim="true"] QLabel {{ color: {c.muted}; font-size: 14px; }}
            QLabel#codeFailed {{ color: {c.danger}; font-weight: 600; }}
            QLabel#codeThought {{ color: {c.muted}; font-size: 14px; padding: 0px 16px; }}
            QLabel#codeNote {{ color: {c.muted}; font-size: 14px; padding: 4px 16px; }}
            QLabel#codeNote[shell="true"] {{ font-family: "Cascadia Mono", "Consolas", "Leelawadee UI"; font-size: 13px; }}
            QLabel#codePlanStep {{ color: {c.text}; font-size: 14px; }}
            QLabel#codePlanDone {{ color: {c.muted}; font-size: 14px; }}
            QLabel#codeHistoryEmpty {{ color: {c.muted}; font-size: 13px; padding: 16px 10px; }}
            QFrame#codeBox QLabel {{ color: {c.muted}; font-size: 13px; }}
            QFrame#codeBox QLabel#codeHint, QFrame#codeBox QLabel#codeUsage {{ padding: 3px 4px; }}
            QFrame#codeBox QLabel#codeHint[free="true"] {{ color: {amber}; font-weight: 600; }}
            QFrame#codeBox QPushButton[flat="true"] {{ color: {c.muted}; font-size: 13px; padding: 1px 8px; border-radius: 8px; }}
            QFrame#codeBox QPushButton[flat="true"]:hover {{ color: {c.text}; }}
            QFrame#codeBox QPushButton[flat="true"]:disabled {{ color: {rgba(c.muted, 0.5)}; background: transparent; }}
            QPushButton#codeSend, QPushButton#codeStop, QPushButton#codeMic {{ padding: 5px 14px; border-radius: 10px; }}
            QPushButton#codeStop {{ color: {c.danger}; font-weight: 600; background: {rgba(c.danger, 0.12)}; }}
            QPushButton#codeStop:hover {{ background: {rgba(c.danger, 0.25)}; }}
            QPushButton#codeMic {{ padding: 5px 9px; background: transparent; }}
            QWidget#modeSwitch QPushButton {{ font-size: 13px; padding: 2px 8px; }}
            QWidget#modeSwitch QPushButton[choice="auto"] {{ color: {amber}; }}
            QWidget#modeSwitch QPushButton[choice="auto"]:checked {{ color: {amber}; background: {rgba(amber, 0.20)};
                border-color: {rgba(amber, 0.7)}; }}
            QWidget#modeSwitch QPushButton:disabled {{ color: {rgba(c.muted, 0.6)}; }}
            QWidget#modeSwitch QPushButton:checked:disabled {{ color: {c.text}; }}
            QPushButton[tool="true"] {{ color: {c.muted}; background: transparent; font-size: 13px; padding: 5px 10px; }}
            QPushButton[tool="true"]:hover {{ color: {c.text}; background: {c.hover}; }}
            QPushButton[tool="true"]:checked {{ color: {c.text}; background: {rgba(c.accent, 0.17)}; border-color: transparent; }}
            QPushButton[tool="true"]:focus {{ border-color: {c.accent}; }}
            QPushButton#codeMic[active="true"] {{ background: {c.hover}; border: 2px solid {c.accent}; border-radius: 10px; }}
            QFrame#codeChanges {{ background: {glass(c)}; border: 1px solid {glass_edge(c)}; border-radius: 16px; }}
            QPlainTextEdit {{ background: {c.shell}; border: none; border-radius: 10px; color: {c.text}; padding: 6px;
                font-family: "Cascadia Mono", "Consolas", "Leelawadee UI"; font-size: 13px; }}
            QLabel#codeCommand {{ font-family: "Cascadia Mono", "Consolas", "Leelawadee UI"; font-size: 13px; }}
            QPushButton#codeFold {{ color: {c.muted}; background: transparent; border: 1px solid transparent;
                border-radius: 8px; padding: 0px; min-height: 0px; }}
            QPushButton#codeFold[named="true"] {{ text-align: left; font-size: 14px; padding: 4px 12px 4px 30px; }}
            QPushButton#codeFold:hover {{ background: {c.hover}; color: {c.text}; }}
            QPushButton#codeFold:focus {{ border-color: {c.accent}; }}
            QLabel#codeBranch {{ color: {c.muted}; font-size: 13px; }}
            QFrame#codeSide {{ background: {glass(c)}; border: 1px solid {glass_edge(c)}; border-radius: 16px; }}
            QListWidget#projectTasks {{ background: transparent; border: none; outline: 0; }}
            QListWidget#projectTasks::item {{ padding: 5px; border-radius: 8px; }}
            QListWidget#projectTasks::item:hover, QListWidget#projectTasks::item:selected {{ background: {c.hover}; color: {c.text}; }}
            QLabel#codeSideTitle {{ font-weight: 600; }}
            QLabel#codeSideHow {{ color: {c.muted}; font-size: 12px; padding-bottom: 4px; }}
            QTreeWidget {{ background: transparent; border: none; outline: 0; }}
            QTreeWidget::item {{ padding: 4px 4px; border-radius: 8px; }}
            QTreeWidget::item:hover {{ background: {rgba(c.hover, 0.8)}; }}
            QTreeWidget::item:selected {{ background: {c.hover}; color: {c.text}; }}
            QListWidget#codeSuggest {{ background: {c.surface}; border: 1px solid {c.accent}; border-radius: 12px; padding: 4px; }}
            QListWidget#codeSuggest::item {{ padding: 5px 9px; border-radius: 7px; }}
            QListWidget#codeSuggest::item:selected {{ background: {c.hover}; color: {c.text}; }}
            QListWidget#codeHistory {{ background: transparent; border: none; outline: 0; }}
            QPushButton#codeRowMore {{ padding: 0px; min-height: 0px; border-radius: 8px; border: 1px solid transparent;
                background: {c.hover}; }}
            QPushButton#codeRowMore:hover, QPushButton#codeRowMore:focus {{ border-color: {c.accent}; }}
            QListWidget#codeHistory::item {{ padding: 8px; border-radius: 8px; }}
            QListWidget#codeHistory::item:hover {{ background: {rgba(c.hover, 0.8)}; }}
            QListWidget#codeHistory::item:selected {{ background: {c.hover}; color: {c.text}; }}
            QListWidget#codeReviewFiles {{ background: {glass(c)}; border: 1px solid {glass_edge(c)}; border-radius: 10px; padding: 4px; outline: 0; }}
            QListWidget#codeReviewFiles::item {{ padding: 8px; border-radius: 8px; }}
            QListWidget#codeReviewFiles::item:selected {{ background: {c.hover}; color: {c.text}; }}
            QSplitter::handle {{ background: transparent; }}
            QDialog QPlainTextEdit#codeView {{ border: 1px solid {glass_edge(c)}; }}
            QLabel#codeReviewName {{ font-size: 18px; font-weight: 600; }}
            QLabel#codeBadge {{ background: {c.hover}; border-radius: 16px; }}
            QLabel#codeWelcomeTitle {{ font-size: 24px; font-weight: 700; color: {c.text}; }}
            QPushButton#codeIdea {{ border-radius: 16px; background: {glass(c)}; border: 1px solid {glass_edge(c)}; padding: 0px; }}
            QLabel#codeIdeaTitle {{ background: transparent; color: {c.text}; font-size: 14px; font-weight: 700; }}
            QLabel#codeIdeaDetail {{ background: transparent; color: {c.muted}; font-size: 12px; }}
            QPushButton#codeIdea:hover {{ border-color: {rgba(c.accent, 0.7)}; background: {rgba(c.accent, 0.08)}; }}
            QPushButton#codeIdea:focus {{ border: 1px solid {c.accent}; }}
            QWidget#codePage {{ background: {paper}; color: {ink}; }}
            QWidget#codePage QScrollArea {{ background: transparent; border: 0; }}
            QFrame#codeSide {{ background: {rail}; border: 0; border-right: 1px solid {stroke}; border-radius: 0; }}
            QFrame#codeSide QLineEdit {{ background: {field}; border: 1px solid {stroke}; border-radius: 9px; padding: 6px 10px; }}
            QFrame#codeSide QLineEdit:focus {{ border-color: {c.accent}; }}
            QFrame#codeSide QTreeWidget, QFrame#codeSide QListWidget {{ color: {ink}; background: transparent; }}
            QFrame#codeSide QLabel#codeThreads, QLabel#codeSideHow, QLabel#codeUsage, QLabel#codeHint {{ color: {muted}; font-size: 12px; }}
            QFrame#codeSide QLabel#codeThreads {{ padding: 8px 2px 4px; }}
            QFrame#codeSide QLabel#codeSideTitle {{ padding: 6px 0; }}
            QFrame#codeSide QPushButton[quick="true"], QPushButton[tool="true"], QPushButton[pill="true"] {{
                color: {muted}; background: transparent; border: 0; padding: 6px 10px; border-radius: 8px;
            }}
            QPushButton[tool="true"]:hover, QPushButton[pill="true"]:hover {{
                color: {ink}; background: {hover}; border: 0;
            }}
            QPushButton[tool="true"]:checked {{ color: {c.accent}; background: {rgba(c.accent, 0.15)}; }}
            QLabel#codeWelcomeTitle {{ color: {ink}; font-size: 29px; font-weight: 600; }}
            QWidget#codeWelcome QLabel[muted="true"] {{ color: {muted}; }}
            QPushButton#codeIdea {{ background: transparent; border: 1px solid {stroke}; border-radius: 15px; padding: 0; }}
            QPushButton#codeIdea:hover {{ background: {hover}; border-color: {c.accent}; }}
            QLabel#codeIdeaTitle {{ color: {muted}; font-weight: 400; font-size: 13px; }}
            QFrame#codeBox {{ background: {field}; border: 1px solid {stroke}; border-radius: 23px; }}
            QFrame#codeBox[ringed="true"] {{ border: 1px solid {rgba(c.accent, 0.8)}; }}
            QFrame#codeBox QTextEdit {{ color: {ink}; background: transparent; font-size: 16px; padding: 1px 4px; }}
            QFrame#codeBox QPushButton[flat="true"], QPushButton#codeSpeed {{
                background: transparent; color: {muted}; padding: 4px 7px; border: 0; border-radius: 10px; font-size: 13px;
            }}
            QPushButton#codeSpeed:enabled, QFrame#codeBox QPushButton#codeEffort:enabled {{ color: {c.accent}; }}
            QFrame#codeBox QPushButton[flat="true"]:hover, QFrame#codeBox QPushButton#codeEffort:hover, QPushButton#codeSpeed:hover {{
                color: {ink}; background: {hover};
            }}
            QFrame#codeBox QPushButton#codeSend, QFrame#codeBox QPushButton#codeStop {{
                background: {c.accent}; border: none; border-radius: 16px; padding: 0; margin: 0; min-height: 0;
            }}
            QFrame#codeBox QPushButton#codeStop {{ background: {rgba(c.danger, 0.15)}; }}
            QFrame#codeBox QPushButton#codeSend:disabled {{ background: {hover}; }}
            QFrame#codeBox QPushButton#codeAttach {{ padding: 0; margin: 0; border: 0; }}
            QFrame#codeBox QPushButton#codeSend:hover {{ background: {c.accent_hover}; }}
            QFrame#codeCard[state="user"] {{ background: {hover}; border: none; border-radius: 17px; }}
            QFrame#codeCard[state="answer"] {{ background: transparent; border: none; }}
            QFrame#codeCard[state="user"] QLabel {{ font-weight: 400; color: {ink}; }}
            QListWidget#projectTasks::item:selected, QTreeWidget::item:selected {{ color: {ink}; background: {hover}; }}
            QListWidget#projectTasks::item:hover, QTreeWidget::item:hover {{ background: {hover}; }}
            """,
                getattr(self.main, "text_scale", 1.0),
            )
        )
        self.empty.set_icon(c.accent, self.devicePixelRatioF())
        self.send_button.setIcon(icon("send", c.ink, 20, self.devicePixelRatioF()))
        self.effort_btn.setIcon(icon("spark", c.accent, 15, self.devicePixelRatioF()))
        for middle in (self.holder, self.foot):
            middle.limit = round(760 * getattr(self.main, "text_scale", 1.0))
            middle.fit()

    def ring(self, on: bool) -> None:
        """The message box gets an accent border while it is being typed in."""
        self.box.setProperty("ringed", on)
        self.box.style().unpolish(self.box)
        self.box.style().polish(self.box)

    def cycle_mode(self) -> None:
        """Shift+Tab: the next way of working, in the order of the mode buttons."""
        self.mode.setCurrentIndex((self.mode.currentIndex() + 1) % self.mode.count())

    def recall_previous(self) -> None:
        """Up in an empty box brings back what was sent before, newest first."""
        self.recall = min(self.recall + 1, len(self.sent))
        self.input.setPlainText(self.sent[-self.recall])
        self.input.moveCursor(QTextCursor.MoveOperation.End)

    def use_idea(self, text: str) -> None:
        """Put a suggestion, or a request that failed, in the box for the user to read and send."""
        cursor = self.input.textCursor()
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.insertText(text)  # Not setPlainText: Ctrl+Z brings back what was being written
        self.input.setTextCursor(cursor)
        self.input.setFocus()

    def go_to_question(self) -> None:
        if self.asker is not None:
            self.scroll.ensureWidgetVisible(self.asker)
            self.asker.deny.setFocus()

    def eventFilter(self, watched, event):
        if watched is self.box and event.type() == QEvent.Type.Resize:
            self.model_btn.setVisible(event.size().width() >= 550)
            self.fit_input()
        return super().eventFilter(watched, event)

    def fit_input(self):
        natural = int(self.input.document().size().height()) + 12
        self.input.setFixedHeight(max(44, min(natural, max(80, self.height() // 4))))

    def attachment_menu(self):
        menu = QMenu(self)
        t = self.main.t
        files = menu.addAction(self.tree_icon("file"), t("code_attach_files"))
        files.setEnabled(bool(self.folder()) and self.runner is None)
        files.triggered.connect(self.attach_files)
        folder = menu.addAction(self.tree_icon("folder"), t("coding_folder"))
        folder.setEnabled(self.runner is None)
        folder.triggered.connect(self.choose_folder)
        menu.addSeparator()
        menu.addAction(t("code_at"), self.at_button.click).setEnabled(bool(self.folder()))
        menu.addAction(t("code_slash"), self.slash_button.click)
        self.popup_at(menu, self.attach)

    def model_menu(self):
        self.open_model_menu(self.model_btn)

    def open_model_menu(self, anchor):
        main = self.main
        if self.runner is not None or main.answering():
            return
        menu = ModelMenu(anchor, main.colors)
        models = shared().library.models()
        if models:
            menu.heading(main.t("coding_local_models" if anchor is self.model_btn else "picker_local"))
        for model in models:
            name = model.name
            title = self.fontMetrics().elidedText(name, Qt.TextElideMode.ElideMiddle, 360)
            item = menu.addAction(title.replace("&", "&&"))
            item.setCheckable(True)
            item.setToolTip(name)
            item.setChecked(self.main.profile.provider is Provider.FAIRY and self.main.profile.model == name)
            menu.mark(item, "models")
            item.triggered.connect(lambda checked=False, value=name: self.select_model(Provider.FAIRY, value))
        saved = [main.store.profile(p) for p in Provider if p is not Provider.FAIRY]
        if any(p.model for p in saved):
            menu.heading(main.t("picker_saved"))
        for profile in saved:
            if not profile.model:
                continue
            name = f"{profile.provider} · {profile.model}"
            title = anchor.fontMetrics().elidedText(name, Qt.TextElideMode.ElideMiddle, 360)
            item = menu.addAction(title.replace("&", "&&"))
            item.setToolTip(name)
            item.setCheckable(True)
            item.setChecked(profile == main.profile)
            menu.mark(item, "desktop" if profile.local else "web")
            item.triggered.connect(lambda checked=False, p=profile: self.select_model(p.provider, p.model))
        if menu.actions():
            menu.addSeparator()
        mine = menu.addAction(main.t("models_tab_mine"), lambda: main.open_settings(section="mine"))
        menu.mark(mine, "folder")
        menu.mark(menu.addAction(main.t("coding_model"), main.choose_model), "settings")
        menu.setToolTipsVisible(True)
        self.popup_at(menu, anchor)
        self.update_controls()

    def select_model(self, provider, name):
        main = self.main
        if self.runner is not None or main.answering() or main.control_only:
            return
        if main.profile.provider == provider and main.profile.model == name:
            return
        if provider is Provider.FAIRY:
            main.use_local_model(name)
        else:
            if main.store.profile(provider).model != name:
                return
            main.store.set_preference("provider", provider)
            main.apply_settings()
        main.show_model()
        self.update_controls()

    def label_model(self, anchor):
        c = self.main.colors
        style_key = (c, self.main.devicePixelRatioF())
        if getattr(anchor, "_model_style", None) != style_key:
            anchor._model_style = style_key
            anchor.setIcon(icon("models", c.accent, 17, self.main.devicePixelRatioF()))
            anchor.setIconSize(QSize(17, 17))
            anchor.setStyleSheet(f"""
                QPushButton {{ background: {rgba(c.accent, 0.08)}; color: {c.text};
                    border: 1px solid {rgba(c.accent, 0.23)}; border-radius: 14px;
                    padding: 3px 22px 3px 9px; }}
                QPushButton:hover, QPushButton:focus {{ border-color: {c.accent};
                    background: {rgba(c.accent, 0.15)}; }}
                QPushButton:pressed {{ background: {rgba(c.accent, 0.23)}; }}
                QPushButton:disabled {{ color: {c.muted}; border-color: {c.line}; }}
            """)
        model = self.main.profile.model or self.main.t("coding_model")
        anchor.setText(anchor.fontMetrics().elidedText(model, Qt.TextElideMode.ElideMiddle, 124).replace("&", "&&"))
        anchor.setToolTip(f"{self.main.profile.provider} · {model}")
        anchor.setAccessibleName(self.main.t("coding_model") + " " + model)

    def permission_menu(self):
        menu = QMenu(self)
        for key, _ in MODES:
            action = menu.addAction(self.main.t("code_mode_" + key))
            action.setCheckable(True)
            action.setChecked(key == self.mode.currentData())
            action.setToolTip(self.main.t("code_mode_" + key + "_what"))
            action.triggered.connect(lambda checked=False, value=key: self.mode.setCurrentIndex(self.mode.findData(value)))
        menu.setToolTipsVisible(True)
        self.popup_at(menu, self.permission)

    @staticmethod
    def popup_at(menu, item):
        menu.exec(item.mapToGlobal(QPoint(0, -menu.sizeHint().height() - 6)))
        menu.deleteLater()

    def update_controls(self):
        t = self.main.t
        key = self.mode.currentData()
        self.permission.setText(t("code_mode_" + key))
        self.permission.setToolTip(t("code_mode_" + key + "_what"))
        self.label_model(self.model_btn)
        self.thread_title.setText(self.session.get("title", "").split("\n")[0][:45])

    def choose_speed(self) -> None:
        if self.runner is not None:
            return
        menu = QMenu(self)
        for mode in SPEEDS:
            action = menu.addAction(self.main.t("coding_" + mode) + "  ·  " + self.main.t("coding_" + mode + "_tip"))
            action.setData(mode)
            action.setCheckable(True)
            action.setChecked(mode == self.speed)
        chosen = menu.exec(self.speed_btn.mapToGlobal(QPoint(0, -menu.sizeHint().height())))
        if chosen is not None:
            self.select_speed(chosen.data())
        menu.deleteLater()

    def select_speed(self, speed) -> None:
        if speed not in SPEEDS or self.runner is not None:
            return
        self.main.store.set_preference("code_speed", speed)
        self.speed = speed
        self.rate.hide()
        self.show_effort()

    def throughput(self, event):
        if event["type"] == "stream_rate":
            rate = event["tokens"] / event["seconds"]
            self.rate.setText(f"≈{rate:.1f} tok/s")
            self.rate.setToolTip(self.main.t("coding_rate"))
            self.rate.show()
            return
        self.output_tokens += event["tokens"]
        self.model_seconds += event["seconds"]
        self.counted &= event["exact"]
        if not self.model_seconds or not self.output_tokens:
            return
        rate = self.output_tokens / self.model_seconds
        key = (self.api.profile.provider, self.api.profile.model, self.api.effort)
        text = ("" if self.counted else "≈") + f"{rate:.1f} tok/s · {self.model_seconds:.1f} s"
        if event["draft"]:
            text += " · n-gram"
        tip = self.main.t("coding_rate")
        if self.counted and self.speed == "standard":
            self.standard_rates[key] = rate
        elif self.counted and key in self.standard_rates:
            baseline = self.standard_rates[key]
            text += f" · {rate / baseline:.2f}×"
            delta = self.model_seconds - self.output_tokens / baseline
            tip += "\n" + self.main.t("coding_delta", seconds=f"{delta:+.1f}")
        self.rate.setText(text)
        self.rate.setToolTip(tip)
        self.rate.show()

    def show_effort(self) -> None:
        self.speed_btn.setText(self.main.t("coding_" + self.speed))
        self.speed_btn.setToolTip(self.main.t("coding_" + self.speed + "_tip"))
        self.speed_btn.setAccessibleName(self.main.t("coding_speed") + " " + self.speed_btn.text())
        t = self.main.t
        level = self.main.store.preference("think_effort", "") or "auto"
        title = t("effort_button", level=t(f"effort_{level}"))
        self.effort_btn.setText(title)
        self.effort_btn.setAccessibleName(title)
        self.effort_btn.setToolTip(t("effort_tip"))

    def choose_effort(self) -> None:
        from .effort_slider import EffortPopup

        EffortPopup(self.main, self.effort_btn).open_at_button()

    def retranslate(self) -> None:
        self.show_effort()
        t = self.main.t
        self.empty.t = t
        for item, key in ((self.attach, "coding_add"), (self.options, "coding_tools"), (self.back, "coding_back")):
            item.setToolTip(t(key))
            item.setAccessibleName(t(key))
        self.revoke.setText(t("code_revoke_access"))
        self.input.setAccessibleName(t("code_box_name"))
        for key in self.mode_seg.buttons:
            tip = t(f"code_mode_{key}_what") + ("\n" + t("code_mode_auto_more") if key == "auto" else "")
            self.mode_seg.name(key, t("code_mode_" + key), tip, t("code_mode"))
        self.mode.setAccessibleName(t("code_mode"))
        for item, key in (
            (self.slash_button, "code_slash"),
            (self.at_button, "code_at"),
            (self.undo_button, "code_undo_last"),
            (self.diff_button, "code_review"),
        ):
            item.setText(t(key))
            item.setToolTip(t(key + "_tip"))
        self.name_send()
        self.goto_button.setText(t("code_goto"))
        self.name_side()
        self.mic.setToolTip(t("voice_hold"))
        self.mic.setAccessibleName(t("voice_talk") + " · " + t("voice_hold"))
        self.sync_mic()
        self.refresh_header()

    def name_send(self) -> None:
        """Keep the two circular controls the same size in both languages."""
        for item, key in ((self.send_button, "code_send"), (self.stop_button, "code_stop")):
            item.setText("")
            item.setToolTip(self.main.t(key + "_tip"))
            item.setAccessibleName(self.main.t(key + "_tip"))

    def name_side(self) -> None:
        which = "history" if self.pages.currentWidget() is self.history_panel else "files"
        files = which == "files"
        self.file_query.setVisible(files)
        self.pick_files.setVisible(files)
        self.pick_files.setText(self.main.t("code_attach_files"))
        self.file_query.setPlaceholderText(self.main.t("code_find_file"))
        self.file_query.setAccessibleName(self.main.t("code_find_file"))
        self.recent_title.setText(self.main.t("coding_threads"))
        self.recent_tasks.setAccessibleName(self.recent_title.text())
        for item in (self.recent_title, self.recent_tasks):
            item.setVisible(files and bool(self.recent_tasks.count()))
        self.side_title.setText(self.main.t("code_" + which))
        self.side_how.setText(self.main.t(f"code_{which}_how"))
        self.side_close.setToolTip(self.main.t("code_side_close"))
        self.side_close.setAccessibleName(self.main.t("code_side_close"))

    def name_tools(self) -> None:
        """The buttons at the right of the header, with their words or, on a narrow page, as pictures."""
        for item, key in (
            (self.files_button, "code_files"),
            (self.history_button, "code_history"),
            (self.fresh, "coding_thread"),
        ):
            text = self.main.t(key)
            item.setText(text if self.wordy else "")
            item.setToolTip(text)
            item.setAccessibleName(text)

    def sync_box(self) -> None:
        """What can be pressed under the message box: Send needs a message, a command needs an empty box."""
        empty = not self.input.toPlainText().strip()
        self.send_button.setEnabled(not empty)
        self.slash_button.setEnabled(empty)
        self.at_button.setEnabled(bool(self.folder()))

    def offer(self, mark: str) -> None:
        """The / and @ buttons type their mark, which opens the list that goes with it."""
        before = self.input.toPlainText()[: self.input.textCursor().position()]
        self.input.setFocus()
        self.input.textCursor().insertText((" " if before and not before[-1].isspace() else "") + mark)

    def sync_mic(self) -> None:
        """The mic button and the hint line follow the voice, while the voice is writing into this page."""
        voice = self.main.voice
        mine = voice.target is self.dictation and voice.state not in {"off", "paused"}
        self.mic.setProperty("active", mine)
        self.mic.style().unpolish(self.mic)
        self.mic.style().polish(self.mic)
        if mine:
            self.hint.setText(self.main.t("mic_" + voice.state))
        elif not self.notice.isActive():
            self.hint.setText(self.main.t(f"code_mode_{self.mode.currentData()}_what"))
        else:
            return
        self.hint.setProperty("free", not mine and self.mode.currentData() == "auto")
        self.hint.style().unpolish(self.hint)
        self.hint.style().polish(self.hint)

    # -- header and files ---------------------------------------------------------------------------

    def folder(self) -> str:
        saved = self.main.store.preference("code_root")
        return saved if saved and Path(saved).is_dir() else ""

    def populate_projects(self) -> None:
        menu = self.project_menu
        menu.clear()
        menu.addAction(self.main.t("code_pick_folder"), self.choose_folder)
        projects = recent_projects(self.main, self.folder())
        if projects:
            menu.addSection(self.main.t("code_recent"))
        for path, _ in projects:
            action = menu.addAction(path.replace("&", "&&"))
            action.triggered.connect(lambda checked=False, folder=path: self.use_folder(folder))

    def attach_files(self) -> None:
        folder = self.folder()
        if not folder or self.runner is not None:
            return
        files, _ = QFileDialog.getOpenFileNames(self, self.main.t("code_attach_files"), folder)
        if not files or folder != self.folder() or self.runner is not None:
            return
        try:
            workspace = self.main.workspace_for(folder)
            paths = []
            for filename in files:
                name = Path(filename).resolve().relative_to(workspace.root).as_posix()
                if not workspace.resolve(name).is_file() or set(Path(name).parts) & code_tools.IGNORED:
                    raise ValueError
                paths.append(name)
        except (OSError, RuntimeError, ValueError, WorkspaceError):
            self.side_how.setText(self.main.t("code_invalid_files"))
            return
        self.add_files(paths)

    def add_files(self, paths: list[str]) -> None:
        existing = tagged_paths(self.input.toPlainText())
        new = [path for path in dict.fromkeys(paths) if path not in existing]
        if len(existing) + len(new) > MAX_MENTIONS:
            self.side_how.setText(self.main.t("code_file_limit", count=MAX_MENTIONS))
            return
        self.name_side()
        if self.narrow:
            self.close_side()
        cursor = self.input.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.input.setTextCursor(cursor)
        for path in new:
            self.insert_mention(path)
        self.input.setFocus()

    def choose_folder(self) -> bool:
        start = self.folder() or str(Path.home())
        picked = QFileDialog.getExistingDirectory(self, self.main.t("code_pick_folder"), start)
        if picked:
            self.use_folder(picked)
        return bool(picked)

    def switch_project(self, folder: str) -> None:
        current = self.folder()
        if current and Path(current) != Path(folder):
            self.project_drafts[Path(current)] = self.input.toPlainText()
            self.input.setPlainText(self.project_drafts.pop(Path(folder), ""))
            self.input.moveCursor(QTextCursor.MoveOperation.End)
            self.sent.clear()
            self.recall = 0
            self.suggest.hide()
        self.main.store.set_preference("code_root", folder)

    def use_folder(self, folder: str) -> None:
        if self.runner is not None or not Path(folder).is_dir():
            return
        self.switch_project(folder)
        self.session = new_session(folder, self.session["mode"])
        self.clear_feed()
        self.refresh_header()

    def refresh_header(self) -> None:
        self.update_controls()
        folder = self.folder()
        t, room = self.main.t, self.folder_button.fontMetrics()
        name = Path(folder).name if folder else t("code_pick_folder")
        self.folder_button.setText(" " + room.elidedText(name, Qt.TextElideMode.ElideMiddle, 180))
        self.folder_button.setToolTip(folder)
        first = not self.empty.isHidden()  # The first page has its own button for the folder
        self.folder_button.setVisible(bool(folder) or not first)
        self.files_button.setVisible(bool(folder))
        self.folder_button.setAccessibleName(t("code_project", path=folder or t("code_no_folder_set")))
        git = code_tools.git_summary(folder) if folder else None
        self.branch.setVisible(git is not None)
        if git:
            branch = room.elidedText(git[0], Qt.TextElideMode.ElideMiddle, 140)
            self.branch.setText(branch + (f" · แก้ {git[1]}" if git[1] else " · สะอาด"))
            self.branch.setToolTip(git[0])
        self.wordy = True
        self.name_tools()
        self.header_need = self.header.sizeHint().width()
        self.fit_header()
        self.input.setPlaceholderText(
            t("code_box_busy" if self.runner else "coding_prompt" if folder else "code_box_first")
        )
        self.sync_box()
        self.usage.setText(t("code_tokens", count=f"{self.tokens:,}") if self.tokens else "")
        self.usage.setVisible(
            bool(self.tokens)
        )  # An empty label would still take room in the header
        if first:
            self.empty.show_for(Path(folder).name if folder else "", recent_projects(self.main, folder))
        self.fill_tree(folder)
        self.fit_side()
        self.refresh_history()
        self.undo_button.setEnabled(self.runner is None and self.has_undo())

    def tree_icon(self, name):
        colors = self.main.colors
        return icon(
            name, colors.accent if name == "folder" else colors.muted, 16, self.devicePixelRatioF()
        )

    def fit_side(self) -> None:
        """The side panel shows when it has something to show: the project's files, or the session history.

        A page that becomes narrow closes it, and one that becomes wide again opens it as the user left it.
        """
        if self.narrow != (self.width() < NARROW):
            self.narrow = not self.narrow
            self.open_side("" if self.narrow else self.kept_side())
            self.name_send()
        files = self.files_button.isChecked() and bool(self.folder())
        shown = files or self.history_button.isChecked()
        self.side.setVisible(shown)
        self.right.setVisible(not (shown and self.narrow))

    def kept_side(self) -> str:
        return self.main.store.preference("code_side", "files")

    def open_side(self, which: str) -> None:
        """Open the panel on "files" or "history", or close it (""), without remembering it as the user's choice."""
        for key, item in (("files", self.files_button), ("history", self.history_button)):
            item.blockSignals(True)
            item.setChecked(key == which)
            item.blockSignals(False)
        if which:
            self.pages.setCurrentWidget(self.tree if which == "files" else self.history_panel)
            self.name_side()

    def close_side(self) -> None:
        for item in (self.files_button, self.history_button):
            item.setChecked(False)

    def showEvent(self, event):
        super().showEvent(event)
        self.update_controls()
        self.show_effort()
        (self.input if self.folder() else self.empty.pick).setFocus()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_header()
        self.fit_side()
        self.fit_recent()
        # On a short window (a small screen at 150 %) the message box gives room to the transcript.
        self.fit_input()

    def fit_header(self) -> None:
        """The buttons at the right keep their words while the row has room for them."""
        wordy = self.header_need + 8 <= self.width()  # 8: the page's right margin
        if wordy != self.wordy:
            self.wordy = wordy
            self.name_tools()

    def has_undo(self) -> bool:
        workspace = self.main.code_workspace
        return workspace is not None and any(not (kept / "undone").exists() for kept in workspace.applied)

    def fill_tree(self, folder: str) -> None:
        if getattr(self, "tree_root", None) == folder and (self.tree.topLevelItemCount() or self.file_query.text()):
            return
        self.tree_root = folder
        self.tree.clear()
        self.index = []
        if not folder:
            return
        self.add_entries(self.tree.invisibleRootItem(), ".")
        self.build_index(folder)
        self.file_query.clear()

    def filter_files(self, text: str) -> None:
        self.tree.clear()
        query = text.strip().casefold()
        if not query:
            if self.tree_root:
                self.add_entries(self.tree.invisibleRootItem(), ".")
            self.name_side()
            return
        for path in self.index:
            if query in path.casefold():
                item = QTreeWidgetItem([path])
                item.setIcon(0, self.tree_icon("file"))
                item.setToolTip(0, path)
                item.setData(0, Qt.ItemDataRole.UserRole, (path, False))
                self.tree.addTopLevelItem(item)
        self.tree.setCurrentItem(self.tree.topLevelItem(0))
        self.side_how.setText(self.main.t("code_matches", count=self.tree.topLevelItemCount()))

    def choose_result(self) -> None:
        if self.file_query.text().strip():
            self.tree_entered()

    def add_entries(self, parent, relative: str) -> None:
        for name, is_folder in code_tools.tree_entries(self.tree_root, relative):
            item = QTreeWidgetItem([name])
            item.setIcon(0, self.tree_icon("folder" if is_folder else "file"))
            path = name if relative == "." else f"{relative}/{name}"
            item.setData(0, Qt.ItemDataRole.UserRole, (path, is_folder))
            if is_folder:
                item.addChild(QTreeWidgetItem(["…"]))
            parent.addChild(item)

    def expand_folder(self, item) -> None:
        path, is_folder = item.data(0, Qt.ItemDataRole.UserRole) or ("", False)
        if (
            is_folder
            and item.childCount() == 1
            and item.child(0).data(0, Qt.ItemDataRole.UserRole) is None
        ):
            item.takeChildren()
            self.add_entries(item, path)

    def tree_entered(self) -> None:
        """Enter on a file is a click on it; on a folder it opens or closes the folder."""
        item = self.tree.currentItem()
        if item is not None and (item.data(0, Qt.ItemDataRole.UserRole) or ("", True))[1]:
            item.setExpanded(not item.isExpanded())
        elif item is not None:
            self.tree_clicked(item)

    def tree_clicked(self, item, _column=0) -> None:
        path, is_folder = item.data(0, Qt.ItemDataRole.UserRole) or ("", True)
        if path and not is_folder:
            self.add_files([path])

    def build_index(self, folder: str) -> None:
        """The files a "@" can name (up to a limit), listed once when the folder is chosen."""
        found = []
        for current, folders, names in os.walk(folder):
            folders[:] = [
                f for f in folders if f not in code_tools.IGNORED and not f.startswith(".git")
            ]
            for name in names:
                if not code_tools.is_secret(name):
                    found.append(
                        os.path.relpath(os.path.join(current, name), folder).replace("\\", "/")
                    )
            if len(found) >= INDEX_LIMIT:
                break
        self.index = sorted(found)[:INDEX_LIMIT]

    def insert_mention(self, path: str) -> None:
        cursor = self.input.textCursor()
        cursor.insertText(
            ("" if not self.input.toPlainText() or self.input.toPlainText().endswith(" ") else " ")
            + file_tag(path) + " "
        )
        self.input.setTextCursor(cursor)
        self.input.setFocus()

    # -- the box -----------------------------------------------------------------------------------

    def update_suggestions(self) -> None:
        cursor = self.input.textCursor()
        before = self.input.toPlainText()[: cursor.position()]
        found = SUGGEST.search(before)
        if not found:
            self.suggest.hide()
            return
        word = found.group(1)
        if word.startswith("/") and "\n" not in before and before.strip() == word:
            mine = [(f"/{n} ", d) for n, (d, _) in self.custom().items()]
            rows = [(c, h) for c, h in (*COMMANDS, *mine) if c.startswith(word.lower())]
        elif word.startswith("@"):
            wanted = word[1:].casefold()
            rows = [(file_tag(p), "") for p in self.index if wanted in p.casefold()]
        else:
            rows = []
        if not rows:
            self.suggest.hide()
            return
        self.suggest.show_items(rows)
        box = self.input.mapTo(self, self.input.rect().topLeft())
        width = min(self.input.width(), 560)
        self.suggest.setFixedWidth(width)
        self.suggest.move(box.x(), max(0, box.y() - self.suggest.height() - 6))

    def accept_suggestion(self, value: str) -> None:
        cursor = self.input.textCursor()
        text = self.input.toPlainText()
        start = SUGGEST.search(text[: cursor.position()]).start(1)
        cursor.setPosition(start)
        cursor.setPosition(self.input.textCursor().position(), QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(value if value.endswith(" ") else value + " ")
        self.input.setTextCursor(cursor)
        self.suggest.hide()

    def submit(self) -> None:
        text = self.input.toPlainText().strip()
        if not text or self.runner is not None:
            return
        self.suggest.hide()
        self.input.clear()
        self.sent.append(text)
        self.recall = 0
        if text.startswith("!"):
            self.shell(text[1:].strip())
        elif text.startswith("/"):
            self.command(text)
        else:
            self.run_task(text)

    # -- slash commands ----------------------------------------------------------------------------------

    def command(self, text: str) -> None:
        name, _, rest = text.partition(" ")
        name, rest = name.lower(), rest.strip()
        if name == "/help":
            rows = "\n".join(f"{c.strip():8} {h}" for c, h in COMMANDS)
            self.note(f"{rows}\n\n{self.main.t('code_keys')}")
        elif name == "/undo":
            self.undo()
        elif name == "/diff":
            self.show_diff()
        elif name == "/clear":
            self.start_over()
        elif name == "/compact":
            self.compact_session()
        elif name == "/folder":
            self.choose_folder()
        elif name == "/init":
            self.init_notes()
        elif name == "/commit":
            self.commit(rest)
        elif name == "/preview":
            self.preview_canvas(rest)
        elif name[1:] in (custom := self.custom()):
            self.run_task(code_memory.expand(custom[name[1:]][1], rest))
        elif name == "/mode":
            key = next((k for k, _ in MODES if k == rest.lower()), None)
            if key is None:
                self.note("ใช้ /mode ask, /mode edits, /mode auto หรือ /mode read")
            else:
                self.mode.setCurrentIndex(self.mode.findData(key))
        elif name == "/collect":
            self.collect_command(rest.lower())
        elif name == "/mark":
            self.mark_command(rest.lower())
        elif name == "/plan":
            if rest:
                self.run_task(rest, plan_only=True)
            else:
                self.note("ใช้ /plan ตามด้วยงานที่ต้องการให้วางแผน เช่น /plan เพิ่มระบบล็อกอิน")
        else:
            self.note(f"ไม่รู้จักคำสั่ง {name} พิมพ์ /help เพื่อดูคำสั่งทั้งหมด")

    def root(self) -> Path | None:
        return Path(self.folder()) if self.folder() else None

    def preview_canvas(self, relative: str = "") -> None:
        """Open a workspace HTML/SVG file in Fairy's sandboxed Live Canvas."""
        from . import canvas

        root = self.root()
        if root is None:
            self.note(self.main.t("code_no_folder"))
            return
        target = None
        if relative:
            candidate = (root / relative).resolve()
            if candidate.is_file() and root.resolve() in candidate.parents:
                target = candidate
        else:
            for ext in ("*.html", "*.htm", "*.svg"):
                matches = sorted(root.glob(ext), key=lambda p: p.stat().st_mtime, reverse=True)
                if matches:
                    target = matches[0]
                    break
        if target is None or target.suffix.lower() not in {".html", ".htm", ".svg"}:
            self.note("ไม่พบไฟล์ .html หรือ .svg ในโฟลเดอร์นี้ครับ (ใช้ /preview ชื่อไฟล์.html)")
            return
        try:
            code = target.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            self.note(f"อ่านไฟล์ไม่สำเร็จ: {exc}")
            return
        kind = "svg" if target.suffix.lower() == ".svg" else "html"
        dialog = canvas.CanvasDialog(self, canvas.Artifact(kind, target.name, code))
        dialog.exec()

    def custom(self) -> dict[str, tuple[str, str]]:
        return code_memory.custom_commands(self.root()) if self.root() else {}

    def init_notes(self) -> None:
        root = self.root()
        if root is None:
            self.note(self.main.t("code_no_folder"))
            return
        target = root / "FAIRY.md"
        if target.exists():
            self.note("มี FAIRY.md อยู่แล้วค่ะ Fairy จะอ่านไฟล์นี้ก่อนทำงานทุกครั้ง แก้เองได้เลย")
            return
        target.write_text(code_memory.starter_notes(root), encoding="utf-8")
        self.note("สร้าง FAIRY.md แล้วค่ะ เปิดไปเขียนวิธีรันเทสต์และกฎของโปรเจกต์ได้เลย Fairy จะอ่านก่อนทำงานทุกครั้ง")

    def shell(self, command: str) -> None:
        """`!command`: the user's own command in the project folder, with the same refusals as the agent's."""
        root = self.root()
        if root is None:
            self.note(self.main.t("code_no_folder"))
            return
        if not command:
            self.note("พิมพ์ ! ตามด้วยคำสั่ง เช่น !git status")
            return
        self.add(UserCard("!" + command))

        def work():
            try:
                code, output = self.main.workspace_for(str(root)).run(command)
                self.shell_done.emit(f"$ {command}  (exit {code})\n{output}"[:3000])
            except WorkspaceError as error:
                self.shell_done.emit(f"$ {command}\n{error.detail}")

        threading.Thread(target=work, daemon=True).start()

    def commit(self, message: str) -> None:
        root = self.root()
        if root is None:
            self.note(self.main.t("code_no_folder"))
            return
        changed = code_git.changes(root)
        if changed is None:
            self.note("โฟลเดอร์นี้ไม่ใช่โปรเจกต์ git ค่ะ")
            return
        if not changed:
            self.note("ไม่มีอะไรให้ commit ค่ะ")
            return
        if not message:
            last = self.session["turns"][-1]["task"] if self.session["turns"] else ""
            message = ("Fairy: " + last[:60]) if last else "Update"
        listing = "\n".join(changed[:15]) + (f"\n… อีก {len(changed) - 15} ไฟล์" if len(changed) > 15 else "")
        if not self.main.confirm("commit", f"{message}\n\n{listing}", "commit"):
            return

        def work():
            code, output = code_git.commit(root, message)
            self.shell_done.emit(("commit แล้วค่ะ\n" if code == 0 else "commit ไม่สำเร็จ\n") + output[:1500])

        threading.Thread(target=work, daemon=True).start()

    def examples(self) -> ExampleStore:
        return ExampleStore(Path(self.main.code_data_dir()) / "examples")

    def collecting(self) -> bool:
        return self.main.store.preference("code_collect", "0") == "1"

    def collect_command(self, rest: str) -> None:
        store = self.examples()
        if rest in {"on", "off"}:
            self.main.store.set_preference("code_collect", "1" if rest == "on" else "0")
            self.note(
                "เริ่มเก็บตัวอย่างงานแล้ว: เก็บเฉพาะในเครื่องนี้ ตัดคีย์ อีเมล ชื่อผู้ใช้ในพาธ และพาธโปรเจกต์ออก ไม่ส่งไปไหน "
                "ติดป้ายอัตโนมัติ (ดี/ไม่ดี/ไม่แน่ใจ) แก้ได้ด้วย /mark good หรือ /mark bad"
                if rest == "on"
                else "หยุดเก็บตัวอย่างงานแล้ว (ตัวอย่างที่เก็บไว้ยังอยู่)"
            )
        elif rest == "export":
            target = store.folder / f"export-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
            count = store.export(target)
            self.note(
                f"ส่งออกตัวอย่างที่ “ดี” {count} งานไปที่ {target}"
                if count
                else "ยังไม่มีตัวอย่างที่ติดป้าย “ดี” ให้ส่งออก"
            )
        else:
            counts = store.counts()
            self.note(
                f"การเก็บตัวอย่าง: {'เปิด' if self.collecting() else 'ปิด'} · ดี {counts['good']} · ไม่ดี {counts['bad']} · "
                f"ไม่แน่ใจ {counts['unsure']} · เก็บไว้ที่ {store.folder}\nใช้ /collect on, /collect off หรือ /collect export"
            )

    def mark_command(self, rest: str) -> None:
        last = getattr(self, "last_example", "")
        if rest not in {"good", "bad"}:
            self.note("ใช้ /mark good หรือ /mark bad เพื่อติดป้ายงานล่าสุดที่เก็บไว้")
        elif not last or not self.examples().mark(last, rest):
            self.note("ยังไม่มีงานที่เก็บไว้ให้ติดป้าย (เปิดด้วย /collect on แล้วสั่งงานก่อน)")
        else:
            self.note("ติดป้ายงานล่าสุดว่า “" + ("ดี" if rest == "good" else "ไม่ดี") + "” แล้ว")

    def paste_image(self, image) -> bool:
        """Attach a pasted clipboard QImage as a bounded JPEG for the next coding turn."""
        if not isinstance(image, QImage) or image.isNull():
            return False
        pasted = getattr(self, "pasted_images", None)
        if pasted is None:
            pasted = self.pasted_images = []
        if len(pasted) >= 3:
            self.note("แนบภาพได้สูงสุด 3 ภาพต่อคำสั่งค่ะ")
            return False
        if image.width() > 1280 or image.height() > 1280:
            image = image.scaled(
                1280, 1280, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        ok = image.save(buf, "JPEG", 85)
        buf.close()
        if not ok:
            return False
        pasted.append(bytes(buf.data()))
        self.note(f"แนบภาพจากคลิปบอร์ดแล้ว ({len(pasted)} ภาพ) — จะส่งไปกับคำสั่งถัดไป")
        return True

    def compact_session(self) -> None:
        """Fold earlier turns in the current session into one compact recap entry."""
        turns = self.session.get("turns", [])
        if len(turns) <= 1:
            self.note("ยังมีประวัติไม่มาก ยังไม่ต้องย่อบริบทค่ะ")
            return
        count = len(turns)
        summary = self.recap()
        self.session["turns"] = [
            {
                "task": "[สรุปบริบทก่อนหน้า]",
                "events": [],
                "answer": summary,
                "state": "complete",
                "mode": self.session.get("mode", "ask"),
            }
        ]
        save_session(self.main, self.session)
        self.note(f"ย่อประวัติ {count} รอบก่อนหน้าเป็นสรุปสั้นแล้วค่ะ (ช่วยประหยัดบริบทและตอบไวขึ้น)")

    def note(self, text: str) -> None:
        self.add(Note(text))

    def revoke_access(self) -> None:
        self.full_access.clear()
        self.access_root = None
        self.revoke.hide()

    def grant_access(self, card) -> None:
        if (
            self.runner is None
            or self.runner.cancelled
            or self.asker is not card
            or not card.asking.isVisible()
            or self.turn is None
            or self.turn["mode"] == "read"
        ):
            return
        self.access_root = self.session["folder"]
        self.full_access.set()
        self.revoke.show()
        card.reply(True)

    def mode_changed(self) -> None:
        self.revoke_access()
        self.update_controls()
        key = self.mode.currentData()
        self.mode_seg.set(key)
        self.session["mode"] = key
        self.main.store.set_preference("code_mode", key)
        self.sync_mic()  # The sentence under the box says what the new mode may do

    # -- the feed -----------------------------------------------------------------------------------------

    def add(self, widget) -> None:
        if self.composer.parentWidget() is self.empty:
            self.foot.layout().addWidget(self.composer)
            self.composer.show()
            self.update_controls()
        self.empty.hide()
        self.folder_button.show()
        self.feed.insertWidget(self.feed.count() - 1, widget)
        self.turn_cards.append(widget)

    def begin_turn(self, text: str) -> None:
        card = UserCard(text, self.main.t("code_you"))
        self.add(card)
        self.feed.setAlignment(card, Qt.AlignmentFlag.AlignRight)
        self.turn_cards = []
        self.plan = None

    def end_turn(self, turn: dict) -> None:
        """Nobody answers a question any more, a turn that went well folds, and the answer closes it."""
        for card in self.cards.values():  # A question nobody answered is a no
            if not card.asking.isHidden():
                card.decision("rejected")
        if turn.get("state") == "ok":
            self.fold_steps()
        self.show_answer(turn)
        self.cards.clear()
        self.turn_cards = []
        self.plan = None

    def fold_steps(self) -> None:
        t = self.main.t
        steps = [c for c in self.turn_cards if isinstance(c, ToolCard) and c.property("state") == "ok"]
        quiet = [c for c in self.turn_cards if c in steps or isinstance(c, (Thought, PlanCard))]
        if len(quiet) < 3:  # A line in place of one or two lines hides something and saves nothing
            return
        files = len({c.path for c in steps if isinstance(c, EditCard)})
        commands = sum(isinstance(c, CommandCard) for c in steps)
        text = t("code_did", count=len(steps))
        text += t("code_did_files", count=files) if files else ""
        text += t("code_did_commands", count=commands) if commands else ""
        fold = StepsFold(text, t("code_did_name", what=text), quiet)
        self.feed.insertWidget(self.feed.indexOf(quiet[0]), fold)

    def clear_feed(self) -> None:
        self.rate.hide()
        self.empty.compose.addWidget(self.composer)
        self.composer.show()
        self.revoke_access()
        while self.feed.count() > 2:
            widget = self.feed.takeAt(1).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self.cards.clear()
        self.turn_cards = []
        self.plan = None
        self.empty.show()
        self.scroll.verticalScrollBar().setValue(0)
        self.following = True  # Moving the bar had turned it off, and the next request stayed out of sight
        self.changes.hide()

    def start_over(self) -> None:
        if self.runner is not None:
            return
        self.session = new_session(self.folder(), self.session["mode"])
        self.clear_feed()
        self.refresh_header()

    # -- running a task -----------------------------------------------------------------------------------

    def ready(self) -> Workspace | None:
        """The workspace for the chosen folder, after the folder, model and cloud questions; None to stop."""
        main = self.main
        if not self.folder() and not self.choose_folder():
            self.note(main.t("code_no_folder"))
            return None
        if not main.profile.model:
            self.note(main.t("unconfigured"))
            return None
        try:
            workspace = main.workspace_for(self.folder())
        except WorkspaceError:
            self.note(main.t("code_no_folder"))
            return None
        profile = Profile.checked(main.profile.provider, main.profile.endpoint, main.profile.model)
        key = (str(workspace.root), profile.endpoint)
        if not profile.local and key not in main.code_consents:
            host = profile.endpoint.split("//")[-1].split("/")[0]
            if not main.confirm(
                main.t("code_cloud_title"),
                main.t("code_cloud_body", folder=workspace.root.name, host=host),
                main.t("allow"),
            ):
                return None
            main.code_consents.add(key)
        return workspace

    def mentioned(self, workspace: Workspace, text: str):
        """(background text, paths) for the files named with @ in the message."""
        parts, paths = [], []
        for name in tagged_paths(text)[:MAX_MENTIONS]:
            try:
                parts.append(f"[Attached file @{name}]\n{workspace.read(name)}")
                paths.append(name)
            except WorkspaceError:
                self.note(f"แนบ @{name} ไม่ได้ (ไม่พบ หรือเป็นไฟล์ที่ไม่อนุญาต)")
        return "\n\n".join(parts), paths

    def recap(self) -> str:
        lines = []
        for turn in self.session["turns"][-TURNS_REMEMBERED:]:
            changed = ", ".join(
                sorted(
                    {
                        e["path"]
                        for e in turn["events"]
                        if e.get("type") == "tool" and e.get("tool") == "edit" and e.get("applied")
                    }
                )
            )
            lines.append(
                f"- User asked: {turn['task'][:200]} | Result: {turn.get('answer', '')[:300]}"
                + (f" | Changed: {changed}" if changed else "")
            )
        return ("Earlier in this session:\n" + "\n".join(lines)) if lines else ""

    def run_task(self, text: str, *, plan_only=False, resume=None) -> None:
        workspace = self.ready()
        if workspace is None:
            return
        main = self.main
        mode = "read" if plan_only else self.session["mode"]
        names = list(dict.fromkeys(tagged_paths(text)[:MAX_MENTIONS]))
        speed = self.speed
        self.output_tokens, self.model_seconds, self.counted = 0, 0.0, True
        self.rate.hide()
        found = code_memory.project_notes(workspace.root)
        if found and found[0] != self.noted:
            self.noted = found[0]
            self.note(f"Fairy อ่านโน้ตโปรเจกต์จาก {found[0]} แล้วค่ะ")
        background = code_memory.notes_background(found)
        recap = self.recap()
        if resume:
            plan = next((e for e in reversed(resume["events"]) if e.get("type") == "plan"), {})
            recap += (
                "\nResume the interrupted task. Verify current files and finish only missing work. "
                "Do not replay previous commands or overwrite completed changes. Prior plan (data): "
                + json.dumps(plan, ensure_ascii=False)[:1200]
            )
        limit = coding_seconds(main.store.preference("code_minutes", "0"))
        task = (
            text
            if not plan_only
            else f"{text}\n\n(Do not change anything. Study the code and finish with a clear step-by-step plan in your answer.)"
        )
        if self.access_root != str(workspace.root):
            self.revoke_access()
        self.session["folder"] = str(workspace.root)
        if not self.session["title"]:
            self.session["title"] = text[:60]
        self.turn = {"task": text, "events": [], "answer": "", "state": "running", "mode": mode}
        self.session["turns"].append(self.turn)
        self.begin_turn(text)
        profile = Profile.checked(main.profile.provider, main.profile.endpoint, main.profile.model)
        api = ChatProvider(profile, main.credentials.read(profile), persona=main.persona)
        api.kind = "code"
        api.effort = main.store.preference("think_effort", "")
        self.api = api

        images = tuple(getattr(self, "pasted_images", ()))
        if hasattr(self, "pasted_images"):
            self.pasted_images.clear()
        web_ok = (
            main.store.preference("web_mode", "auto") != "offline"
            and main.store.preference("web_consent", "0") == "1"
        )

        async def coder_web_search(query: str) -> str:
            from .research import Research

            result = await Research(main.web_providers()).run(query)
            if not result.sources:
                return "No results found."
            lines = [
                f"- {s.title} ({s.url}): {s.excerpt[:260]}"
                for s in result.sources[:4]
            ]
            return "\n".join(lines)

        async def work(announce, approve):
            def emit(event):
                if event.get("type") == "decision" and event["state"] in {"applied", "auto"} and workspace.applied:
                    event["checkpoint"] = workspace.applied[-1].name  # The copy of the file from before this change
                self.turn["events"].append(event)
                announce(event)

            parts = [recap, background]
            contents = await attachments(workspace, names, speed != "standard")
            for name, content in zip(names, contents):
                if content is None:
                    emit(dict(type="note", text=main.t("coding_bad_file", name=name)))
                else:
                    parts.append(f"[Attached file @{name}]\n{content}")
            agent = CodeAgent(
                task, CodingStream(api, speed, announce), workspace, approve, lambda *_: None,
                background="\n\n".join(x for x in parts if x),
                emit=emit, mode=mode, max_steps=40, undo_hint="พิมพ์ /undo เพื่อย้อนกลับการแก้ล่าสุด",
                full_access=self.full_access,
                time_limit=limit, continue_batches=True,
                images=images,
                web_search=coder_web_search if web_ok else None,
            )  # fmt: skip
            try:
                return await agent.run()
            except CodeError as error:
                self.turn["error_code"] = error.code
                self.turn["state"] = "error"
                return main.t("code_" + error.code, value=error.detail)
            except WorkspaceError as error:
                self.turn["state"] = "error"
                return main.t("code_folder", value=error.detail)

        self.runner = CodeRunner(work, self)
        self.runner.event.connect(self.handle)
        self.runner.outcome.connect(self.finished)
        self.runner.finished.connect(self.runner.deleteLater)
        self.set_running(True)
        self.runner.start()

    def set_running(self, running: bool) -> None:
        self.permission.setEnabled(not running)
        self.model_btn.setEnabled(not running)
        self.speed_btn.setEnabled(not running)
        self.pick_files.setEnabled(not running)
        self.recent_tasks.setEnabled(not running)
        self.send_button.setVisible(not running)
        self.stop_button.setVisible(running)
        self.input.setPlaceholderText(self.main.t("code_box_busy" if running else "coding_prompt"))
        for widget in (self.mode_seg, self.effort_btn, self.fresh, self.history_panel, self.folder_button):
            widget.setEnabled(not running)
        if running:
            self.thinking.begin()
        else:
            self.thinking.end()
            self.wait_for(None)
        self.undo_button.setEnabled(not running and self.has_undo())

    def wait_for(self, card) -> None:
        """The status line says what waits for the user's yes or no, and its button leads there."""
        self.asker = card
        self.goto_button.setVisible(card is not None)
        if card is None:
            self.thinking.text = self.doing
            return
        self.thinking.text = self.main.t("code_waiting", what=card.title.text())
        if self.narrow:
            self.close_side()  # The question must not wait behind the panel

    def stop(self) -> None:
        self.revoke_access()
        if self.runner is not None:
            self.runner.cancel()

    # -- events --------------------------------------------------------------------------------------------

    def handle(self, event: dict, *, live=True) -> None:
        kind = event.get("type")
        if kind in {"throughput", "stream_rate"}:
            self.throughput(event)
            return
        if kind == "thought":
            self.add(Thought(event["text"]))
        elif kind == "plan":
            if self.plan is None:
                self.plan = PlanCard(event["steps"], event["done"])
                self.add(self.plan)
            else:
                self.plan.update_plan(event["steps"], event["done"])
        elif kind == "tool":
            self.tool_card(event, live)
        elif kind == "decision" and (card := self.cards.get(event["id"])):
            card.decision(event["state"], bool(event.get("warn")))
            if live:
                self.wait_for(card if event["state"] == "asking" else None)
            if live and event["state"] in {"applied", "auto"}:
                self.mark_applied(event)
                self.refresh_changes()
        elif kind == "result" and (card := self.cards.get(event["id"])):
            card.result(bool(event.get("ok")), event.get("summary", ""), event.get("output", ""))
        elif kind == "continuing":
            self.note(self.main.t("code_batch", count=event["count"]))
        elif kind == "reconnecting":
            self.note(self.main.t("code_reconnecting", attempt=event["attempt"]))
        elif kind == "note":
            self.note(event["text"])
        elif kind == "ask":
            ask = AskCard(event["question"], event.get("options", []))
            ask.chosen.connect(self.answer_question)
            self.add(ask)
        if live and kind == "tool":
            self.thinking.text = self.doing = self.step_label(event)

    @staticmethod
    def step_label(event: dict) -> str:
        tool = event.get("tool")
        if tool == "read":
            return f"กำลังอ่าน {event.get('path', '')}"
        if tool == "search":
            return f"กำลังค้น “{event.get('text', '')}”"
        if tool == "edit":
            return f"กำลังแก้ {event.get('path', '')}"
        if tool == "run":
            return "กำลังรันคำสั่ง"
        if tool == "web":
            return f"กำลังค้นเว็บ “{event.get('query', '')}”"
        return "กำลังดูโครงสร้างโปรเจกต์"

    def tool_card(self, event: dict, live: bool) -> None:
        step, tool = event["id"], event["tool"]
        if tool == "edit":
            card = EditCard(
                step,
                event["path"],
                event.get("diff", ""),
                event.get("added", 0),
                event.get("removed", 0),
                bool(event.get("new")),
                bool(event.get("test_file")),
            )
        elif tool == "run":
            card = CommandCard(step, event["command"])
        else:
            title = {
                "list": f"ดูโครงสร้าง {event.get('path', '.')}",
                "read": f"อ่าน {event.get('path', '')}"
                + (f" (บรรทัด {event.get('start', 1)}–{event['end']})" if event.get("end") else ""),
                "search": f"ค้น “{event.get('text', '')}”",
                "web": f"ค้นเว็บ “{event.get('query', '')}”",
            }.get(tool, tool)
            card = ToolCard(step, tool, title)
        if live and tool in {"edit", "run"} and self.turn and self.turn["mode"] != "read":
            card.full.setText(self.main.t("code_grant_access"))
            card.full.setToolTip(self.main.t("code_access_detail"))
            card.full.clicked.connect(lambda: self.grant_access(card))
            card.full.show()
        card.answered.connect(
            lambda allowed: self.runner.answer(allowed) if self.runner is not None else None
        )
        self.cards[step] = card
        self.add(card)

    def mark_applied(self, decision: dict) -> None:
        if self.turn is not None:
            for event in self.turn["events"]:
                if event.get("type") == "tool" and event.get("id") == decision["id"]:
                    event["applied"] = True
                    event["checkpoint"] = decision.get("checkpoint", "")

    def applied_edits(self) -> list[dict]:
        """This session's file changes that are still in place, oldest first."""
        return [
            event
            for turn in self.session["turns"]
            for event in turn["events"]
            if event.get("type") == "tool" and event.get("tool") == "edit" and event.get("applied")
        ]

    def applied_diffs(self) -> list[tuple[str, str, int, int]]:
        return [
            (e["path"], e.get("diff", ""), e.get("added", 0), e.get("removed", 0)) for e in self.applied_edits()
        ]

    def refresh_changes(self) -> None:
        applied = self.applied_diffs()
        files = {path for path, *_ in applied}
        self.changes.setVisible(bool(applied))
        if applied:
            added, removed = sum(a for *_, a, _ in applied), sum(r for *_, r in applied)
            self.changes_text.setText(self.main.t("code_changed", count=len(files), added=added, removed=removed))

    def show_diff(self) -> None:
        if not self.applied_edits():
            self.note("ยังไม่มีการแก้ไฟล์ในเซสชันนี้")
            return
        dialog = ReviewDialog(self, self.main.t, self.applied_diffs, self.undo_file)
        dialog.exec()
        dialog.deleteLater()

    def answer_question(self, answer: str) -> None:
        if self.runner is None:
            self.run_task(answer)

    # -- the end of a turn ---------------------------------------------------------------------------------

    def finished(self, state: str, result) -> None:
        main = self.main
        self.runner = None
        text = ""
        if state == "complete":
            text = str(result)
            self.turn["state"] = self.turn["state"] if self.turn["state"] == "error" else "ok"
        elif state == "cancelled":
            self.turn["state"] = "stopped"
            text = "หยุดแล้วค่ะ"
        else:
            self.turn["state"] = "error"
            text = main.t.error(result)
        self.turn["answer"] = text
        self.end_turn(self.turn)
        if self.collecting() and self.turn is not None:
            with suppress(OSError, ValueError):
                example = build(
                    self.turn,
                    project=str(self.session.get("folder", "")),
                    home=str(Path.home()),
                    model=main.profile.model,
                )
                self.examples().add(example)
                self.last_example = example["id"]
        calls = list(getattr(self.api, "calls", ()))
        self.tokens += sum(call.total for call in calls)
        with suppress(FairyError):
            main.store.record_usage(calls)
        save_session(main, self.session)
        self.set_running(False)
        self.refresh_header()
        self.input.setFocus()

    def show_answer(self, turn: dict) -> None:
        """What Fairy said at the end of a turn; a failure is marked as one."""
        if not turn.get("answer"):
            return
        view = RenderedMessage()
        view.setAccessibleName("คำตอบของ Fairy")
        failed = turn.get("state") == "error"
        card = Card("fail" if failed else "answer")
        if failed:
            heading = label(self.main.t("code_failed"))
            heading.setObjectName("codeFailed")
            head = QHBoxLayout()
            head.addWidget(StatusIcon("fail"))
            head.addWidget(heading, 1)
            card.column.addLayout(head)
        card.column.addWidget(view)
        if failed:
            retry = button(self.main.t("code_retry"), quick=True)
            retry.setObjectName("codeRetry")
            retry.setToolTip(self.main.t("code_retry_tip"))
            retry.clicked.connect(lambda: self.retry(turn))
            card.column.addWidget(retry, 0, Qt.AlignmentFlag.AlignLeft)
            if turn.get("error_code") in {"time", "steps"} or turn["answer"].startswith(
                ("หมดเวลาที่กำหนด", "ครบจำนวนขั้น", "Ran out of time", "Reached the step limit")
            ):
                resume = button(self.main.t("code_resume_work"), quick=True)
                resume.clicked.connect(lambda: self.resume_work(turn))
                card.column.addWidget(resume, 0, Qt.AlignmentFlag.AlignLeft)
        if turn.get("state") in {"ok", "complete"}:
            from .read_aloud import ReadAloudButton

            reader = ReadAloudButton(self.main)
            card.column.addWidget(reader, 0, Qt.AlignmentFlag.AlignLeft)
        else:
            reader = None
        self.add(card)
        view.display(self.breaks(turn["answer"]), markdown=True)
        if reader is not None:
            reader.ready(view)

    def resume_work(self, turn: dict) -> None:
        if self.runner is not None or turn not in self.session["turns"]:
            return
        folder = self.session.get("folder")
        if not folder or not self.folder() or Path(folder).resolve() != Path(self.folder()).resolve():
            self.note(self.main.t("code_resume_folder"))
            return
        self.run_task(turn["task"], plan_only=turn.get("mode") == "read", resume=turn)

    def retry(self, turn: dict) -> None:
        """Back in the box, not sent. A task that only planned stays one, whatever the mode is now."""
        planned = turn.get("mode") == "read" and self.mode.currentData() != "read"
        self.use_idea(("/plan " if planned else "") + turn["task"])

    @staticmethod
    def breaks(text: str) -> str:
        """Markdown joins lines; the report lists one fact per line, so keep its line breaks."""
        return re.sub(r"(?<!\n)\n(?!\n)", "  \n", text)

    # -- undo, history -------------------------------------------------------------------------------------

    def undo(self) -> None:
        workspace = self.main.code_workspace
        if self.runner is not None:
            return
        if workspace is None:
            self.note(self.main.t("code_nothing_to_undo"))
            return
        try:
            path = workspace.undo()
        except WorkspaceError as error:
            changed = error.code == "changed"
            self.note(self.main.t("code_undo_changed" if changed else "code_nothing_to_undo", path=error.detail))
            return
        self.note(self.main.t("code_undone", path=path))
        for event in reversed(self.applied_edits()):  # Take the change out of the list of changes
            if event["path"] == path:
                event["applied"] = False
                break
        self.show_undone()

    def undo_file(self, path: str) -> tuple[bool, str]:
        """Take back this session's changes to one file, newest first: whether it all went, and what to say.

        The timeline does the work: it leaves a file alone that somebody edited since."""
        t = self.main.t
        if self.runner is not None:
            return False, t("code_undo_wait")
        done, said = True, t("code_undone", path=path)
        for event in reversed(self.applied_edits()):
            if event["path"] != path:
                continue
            name = str(event.get("checkpoint") or "")
            kept = Path(self.main.code_data_dir()) / "checkpoints" / name
            if not name or Path(name).name != name:  # Saved before Fairy kept the copy's name
                done, said = False, t("code_undo_gone", path=path)
                break
            if not (kept / "undone").exists():  # Else it was taken back from the timeline
                result = self.main.timeline().undo(Entry(0, "code", path, True, kept))
                if result != "done":
                    changed = result == "changed"
                    done, said = False, t("code_undo_changed" if changed else "code_undo_gone", path=path)
                    break
            event["applied"] = False
        self.show_undone()
        return done, said

    def show_undone(self) -> None:
        self.refresh_changes()
        self.refresh_header()
        save_session(self.main, self.session)  # A session opened later must not list it as a change

    def show_side(self, which: str, on: bool) -> None:
        """The side panel shows the files or the history, never both; turning the shown one off closes it."""
        if not self.narrow:  # On a narrow page it is open only for a moment
            self.main.store.set_preference("code_side", which if on else "")
        self.open_side(which if on else "")
        self.fit_side()
        if on and which == "history":
            self.history_panel.refresh()

    def refresh_history(self) -> None:
        self.history_panel.refresh()
        self.recent_tasks.clear()
        folder = self.folder()
        if folder:
            for data in list_sessions(self.main, folder, limit=4):
                title = data.get("title") or data["turns"][0].get("task", "")
                item = QListWidgetItem(self.tree_icon("chat"), " ".join(str(title).split()))
                item.setToolTip(item.text())
                item.setData(Qt.ItemDataRole.UserRole, data["id"])
                self.recent_tasks.addItem(item)
                if data["id"] == self.session["id"]:
                    self.recent_tasks.setCurrentItem(item)
        self.fit_recent()
        self.name_side()

    def fit_recent(self) -> None:
        rows = min(self.recent_tasks.count(), 4 if self.height() >= 560 else 2)
        self.recent_tasks.setFixedHeight(max(1, self.recent_tasks.sizeHintForRow(0)) * rows + 4)

    def resume_task(self, item) -> None:
        if item is not None:
            session_id = item.data(Qt.ItemDataRole.UserRole)
            if self.open_session(session_id):
                self.input.setFocus()

    def sessions_dir(self) -> Path:
        return sessions_folder(self.main)

    def pin_session(self, session_id: str, pinned: bool) -> None:
        if self.session.get("id") == session_id:
            self.session["pinned"] = pinned
        update_session(self.sessions_dir(), session_id, pinned=pinned)
        self.history_panel.refresh()

    def rename_session(self, session_id: str, title: str) -> None:
        title = " ".join(title.split())[:120]
        if not title:
            return
        if self.session.get("id") == session_id:
            self.session["title"] = title
        update_session(self.sessions_dir(), session_id, title=title)
        self.refresh_history()

    def delete_session_by_id(self, session_id: str) -> None:
        if self.runner is not None and self.session.get("id") == session_id:
            return
        delete_session(self.sessions_dir(), session_id)
        if self.session.get("id") == session_id:
            self.start_over()
        self.refresh_history()

    def open_session(self, session_id: str) -> bool:
        """Show a saved session again, and follow it to its project folder."""
        data = read_session(self.main, session_id)
        if data is None or self.runner is not None:
            return False
        folder = str(data.get("folder", ""))
        if folder and Path(folder).is_dir() and folder != self.folder():
            self.switch_project(folder)
        self.session = data
        if self.narrow:
            self.close_side()
        self.clear_feed()
        self.mode.blockSignals(True)
        self.mode.setCurrentIndex(max(0, self.mode.findData(data.get("mode", "ask"))))
        self.mode.blockSignals(False)
        self.mode_seg.set(self.mode.currentData())
        self.sync_mic()
        for turn in data["turns"]:
            self.begin_turn(turn["task"])
            for event in turn["events"]:
                self.handle(event, live=False)
            self.end_turn(turn)
        self.refresh_changes()
        self.refresh_header()
        return True
