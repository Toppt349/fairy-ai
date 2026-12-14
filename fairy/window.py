import ctypes
import os
import re
import shutil
import sqlite3
import tempfile
import threading
import time
from collections import deque
from ctypes import wintypes
from dataclasses import replace
from datetime import datetime
from functools import partial
from pathlib import Path
from random import Random
from urllib.parse import urlsplit

from PySide6.QtCore import (
    QElapsedTimer,
    QEvent,
    QPoint,
    QRectF,
    QSize,
    QStandardPaths,
    Qt,
    QTimer,
    QUrl,
    QVariantAnimation,
)
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QImage,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
    QRadialGradient,
    QShortcut,
    QTextCursor,
    QTextDocument,
    QTextImageFormat,
)
from PySide6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QDialog,
    QFileDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QScrollArea,
    QSizeGrip,
    QSizePolicy,
    QSpacerItem,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from . import (
    ar_screen,
    asking,
    auto_chart,
    brevity,
    context,
    continuity,
    deck_agent,
    deck_store,
    desktop_control,
    diary,
    drafts,
    effects,
    escalate,
    folder_index,
    guess,
    home_iot,
    imagegen,
    intro,
    looking,
    memory_care,
    memory_use,
    mind_style,
    nav_order,
    paths,
    previews,
    project_tasks,
    quick_text,
    routines,
    routing,
    schedule,
    screen_ask,
    screen_ocr,
    screen_translate,
    spectrum,
    titles,
    tolerant,
    translate_overlay,
    translating,
    updates,
    web_pane,
)
from . import character as fairy_character
from . import memory as remembered
from .agent import RISKY, SECRET
from .ai_cursor import AICursor, physical_to_logical
from .appearance import (
    DARK,
    LIGHT,
    MOTION,
    SIDEBAR_NARROW,
    SIDEBAR_WIDE,
    scale_for,
    scaled,
    stylesheet,
)
from .apps import installed as installed_apps
from .attachments import MAX_FILES, SUPPORTED, AttachError, chip_text, load, total_length
from .beat import BeatListener
from .bench_page import BenchPage
from .camera import magnet as hand_magnet
from .camera import router as vision_router
from .camera.ar_view import ArView
from .camera.camera import to_image
from .camera.handservice import SENSITIVITY_STEP
from .camera.holo import HoloView
from .camera.hud import HandHud
from .camera.island_camera import IslandCamera
from .camera.page import VisionPage
from .camera.service import CameraService
from .celebrate import Celebrations
from .code_page import CodePage
from .code_tools import Workspace, WorkspaceError
from .code_ui import Approval
from .companion import Companion, blocked
from .core import (
    CLOUD_PROVIDERS,
    Failure,
    FairyError,
    Message,
    Profile,
    Provider,
    add_machine_reply,
    chat_context,
)
from .credentials import Credentials
from .deck_model import THEMES, pick_count
from .deck_ui import DeckWorker
from .desktop_control import (
    Command,
    browse_goal,
    continues_control,
    model_capabilities,
    taught_phrase,
)
from .desktop_control import command as desktop_command
from .desktop_control import shared as desktop_host
from .displays import choice as display_choice
from .habits import Habits
from .hotkey import DEFAULT as DEFAULT_HOTKEY
from .hotkey import QUICK_DEFAULT, QUICK_ID, SCREEN_DEFAULT, SCREEN_ID, StopHotkey
from .hotkey import label as hotkey_label
from .icons import icon
from .inner import Inner
from .island import FairyIsland
from .liquid import NavDrop
from .local_llm import preload, shared
from .local_llm_ui import LocalSetupDialog
from .mascot import app_icon
from .material import apply_backdrop, style_titlebar
from .media_session import MediaWatcher
from .memory_page import MemoryPage
from .mind import Mind
from .minecraft_page import LOCAL_STATUS as GAME_STATUS
from .minecraft_page import MinecraftPage, game_order
from .model_browser import ModelBrowser
from .music_card import MusicCard
from .orb import Orb
from .persona import DRAWINGS, clock_note, drawing_hint, wants_drawing
from .phone_bridge import PhoneBridge
from .phone_ui import PhoneDialog
from .providers import EFFORTS, ChatProvider
from .reply_sound import play_reply_sound
from .research import ASKS_TO_SEARCH, KEY_PROFILES, RECENT, Research, decide
from .settings import Settings
from .spring import Spring
from .storage import Storage
from .strings import Strings
from .teach_page import TeachPage
from .timeline import Timeline
from .timeline_ui import TimelineDialog
from .tool_check import ToolCheckDialog
from .usage import calls_usage
from .usage_page import UsagePage
from .voice_ui import Voice
from .web_window import WebWindow
from .widgets import (
    ChatInput,
    ClickToggle,
    EdgeFade,
    FlowLayout,
    Fold,
    Hero,
    NavButton,
    RenderedMessage,
    StatusCard,
    TitleBar,
    TypingDots,
    append_sources,
    button,
    dialog_header,
    eye_avatar,
    fade_in,
    guard_wheel,
    label,
    reveal_label,
)
from .worker import ChatWorker, Files, RequestWorker
from .workroom import Workroom
from .workspace import Hardware, memory

CONVERSATION_ROWS = 4  # Conversations the sidebar list always has room for
SHORT_WINDOW = 820  # Window height under which the menu starts with the system group folded
WINDOW_RADIUS = 26  # Corner radius of the main window; square when maximised or full screen
SUGGESTIONS = (
    ("draft", "spark"),
    ("explain", "spark"),
    ("ideas", "spark"),
    ("try_search", "web"),
    ("try_youtube", "desktop"),
    ("try_screen", "desktop"),
    ("try_fingers", "camera"),
)
FIRST_SUGGESTIONS = ("draft", "try_search", "try_screen", "try_youtube")  # The rest are behind "more"
READING_WIDTH = (
    920  # Widest the column of messages and the message box get, so lines stay easy to read
)


# The sidebar route of each page of the stack, by its index.
PAGES = ("home", "chat", "usage", "memory", "code", "bench", "vision", "teach", "minecraft")


class MainWindow(QWidget):
    text_scale = 1.0  # Larger text on a large window (see `fit_text`)

    def __init__(self, store: Storage, credentials: Credentials) -> None:
        super().__init__()
        guard_wheel()  # The wheel scrolls pages; it never changes a drop-down, slider or number
        # Read the installed apps in the background so the first "open …" request needs no wait.
        installed_apps.get(wait=0)  # Reads only when there is no fresh list
        self.store = store
        self.credentials = credentials
        self.mind = Mind(store.folder / "mind.json")
        self.inner = Inner(store.folder / "inner.json")
        self.habits = Habits(store.folder / "habits.json")
        self.feeling = "calm"
        self.last_nudge: datetime | None = None
        self.refresh_feeling()
        self.conversation: int | None = None
        self.cloud_consents: set[tuple[int, str]] = set()
        self.screen_consents: set[str] = set()
        self.turn_memories: list[tuple[int, str]] = []
        self.last_routine = (
            None  # (goal, steps) of the last screen task that finished and can be repeated
        )
        self.pending_replay = None
        self.escalate_to = None  # One-shot: the stronger profile for the next chat turn
        self.job_timer = QTimer(self, interval=30_000)
        self.job_timer.timeout.connect(self.run_due_jobs)
        if any(row.enabled for row in self.store.jobs()):
            self.job_timer.start()
        self.last_route = None  # routing.Route of the latest free-words message
        self.web_declined = (
            False  # The user said no to searching this run: do not ask on every message
        )
        self.camera_consents: set[str] = (
            set()
        )  # Online models the user let see a camera picture, this run
        self.stop_key = StopHotkey(self.stop_desktop_control)
        self.screen_key = StopHotkey(self.ask_screen, SCREEN_ID)
        self.quick_key = StopHotkey(self.quick_ask, QUICK_ID)
        self.quick_text = (
            ""  # Text grabbed by the quick key, kept in memory for "แปลอันนี้" until used
        )
        self.temp_paths: set[str] = set()
        self.ask_goal = ""  # The screen task Fairy asked a question about, until it is answered
        self.ask_context = ""  # What that task had asked and done before
        self.sent_pictures: dict = {}  # (chat, message) -> pictures sent with it, this run only
        self.guessed = None  # A typing slip Fairy asked about, until the next message
        self.turn_can_ask = True
        self.capturing = False  # A screen picture is being taken for a message about to be sent
        self.voice_window_worker = None
        self.translation = None  # The translation drawn over the screen, while it is up
        self.ar_overlays: list[
            ar_screen.Overlay
        ] = []  # Rings drawn over the screen, while they are up
        self.ar_worker: ar_screen.ArWorker | None = None
        self.ar_view: ArView | None = None  # The AR window over the camera, while it is open
        self.holo: HoloView | None = None  # The full-screen hologram, while it is open
        self.code_workspace = None  # The project folder of the coding mode, with its undo record
        self.code_goal = ""  # The coding task Fairy asked a question about, until it is answered
        self.code_consents: set[tuple[str, str]] = set()
        screen_ask.sweep()
        self.ai_cursor: AICursor | None = None
        QApplication.instance().installNativeEventFilter(self.stop_key)
        QApplication.instance().installNativeEventFilter(self.screen_key)
        QApplication.instance().installNativeEventFilter(self.quick_key)
        self.worker: ChatWorker | None = None
        self.response_id: int | None = None
        self.closing = False
        self.active_message: RenderedMessage | None = None
        self.parts: list[str] = []
        self.streamed = ""  # The reply so far, shown as formatted text while it arrives
        self.research = Research()
        self.research_state = ""
        self.events = deque(maxlen=80)
        self.recent_files = deque(maxlen=6)
        self.attachments = []
        self.seen_endpoints = set()
        self.update_stream = QTimer(self, interval=45, singleShot=True)
        self.update_stream.timeout.connect(self.flush_stream)

        self.character_dice, self.said_lines = Random(), deque(maxlen=6)
        self.preload_cancel = threading.Event()
        QTimer.singleShot(800, self, self.load_local_model)  # After the window is up

        self.setObjectName("window")
        self.setWindowTitle("Fairy AI")
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setMinimumSize(800, 455)
        available = self.screen().availableGeometry()
        self.resize(min(1120, available.width()), min(730, available.height()))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowIcon(app_icon())
        self.music_on = False
        self.tray = None  # Made the first time the chat is put away
        self.deck_worker = None  # The request that is making a presentation, while it runs
        self.deck_progress = ""  # Its latest step, for "how far are you?"
        self.approval_dialog = None  # The open question to the user, so that "stop" can close it
        self.desktop_held = False  # Screen control paused only while a spoken command is heard
        self.deck_goal = ""  # A presentation request waiting for its topic
        self.deck_consents: set[str] = set()
        self.turn_prompt = ""  # What the user wrote in the turn being answered
        self.last_reply = None  # The message view of the newest finished reply
        self.learning = None  # The request that picks memories out of a chat, while it runs
        self.workroom = None
        self.web_window = None
        self.noted_song = ""  # The last song written in the diary
        self.track = None  # What Windows says is playing (a media_session.Track) or None
        self.media = MediaWatcher(self)
        self.media.changed.connect(self.track_changed)
        self.load_preferences()
        self.island = FairyIsland(self)
        self.beat = BeatListener(  # The music's tempo, for the eye; its sound bands, for the Island
            lambda: (t := self.playing_track()) and t.app or "", listen=spectrum.Loopback
        )
        self.update_worker = None
        self.orb = Orb(self)  # The floating eye; stays hidden until "orb" is on in Settings
        self.celebrations = Celebrations(self)  # Special days; the app starts it, tests do not
        self.camera = CameraService(
            self.store, Path(self.code_data_dir()).parent / "vision", parent=self
        )
        self.camera.ask_permission = self.ask_camera_permission
        self.camera.state_changed.connect(self.island.sync)  # The rim shows when the camera is live
        self.camera.state_changed.connect(self.camera_state_shown)
        self.camera.hands.changed.connect(self.island.sync)
        self.camera.hands.gesture.connect(self.island.hand_gesture)
        self.camera.hands.note.connect(self.island.say_notice)
        self.hand_hud = HandHud(self, self.camera.hands)
        self.island_camera = IslandCamera(
            self.island, self.camera
        )  # The small camera beside the island
        self.music_card = MusicCard(
            self.island
        )  # The box with the song and karaoke lyrics beside it
        self.setAcceptDrops(True)
        self.voice = Voice(self)
        self.companion = Companion(self)
        self.phone = PhoneBridge(self)  # Off until the user switches it on
        self.build()
        self.phone.changed.connect(self.show_phone_badge)
        self.island_toggle.setChecked(self.store.preference("island", "1") == "1")
        apply_backdrop(self)
        self.windowHandle().screenChanged.connect(lambda _: self.island.place(self.island.phase))
        QShortcut(QKeySequence("Ctrl+Shift+I"), self, activated=self.island_toggle.click)
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self.search.setFocus)
        self.input.setFocus()
        QShortcut(QKeySequence("Ctrl+I"), self, activated=self.focus_island)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.send)
        QShortcut(QKeySequence("Ctrl+Enter"), self, activated=self.send)
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.new_chat)
        QShortcut(QKeySequence("Ctrl+,"), self, activated=self.open_settings)
        QShortcut(QKeySequence("Ctrl+B"), self, activated=self.toggle_sidebar)
        self.apply_tab_order()
        self.companion.configure()
        self.mind_timer = QTimer(self)
        self.mind_timer.timeout.connect(self.tick_mind)
        self.mind_timer.start(60_000)

    def load_preferences(self) -> None:
        self.reply_sound = self.store.preference("reply_sound", "1") == "1"
        desktop_control.CONSENT_COUNTDOWN = (
            10 if self.store.preference("desktop_prompt", "0") == "1" else 0
        )
        spec = self.store.preference("desktop_hotkey", DEFAULT_HOTKEY)
        desktop_control.STOP_KEYS = hotkey_label(spec)
        if self.store.preference("desktop_control") == "1":
            self.stop_key.register(spec)
        else:
            self.stop_key.unregister()
        self.screen_spec = self.store.preference("screen_hotkey", SCREEN_DEFAULT)
        if self.screen_spec == "off" or not self.screen_key.register(self.screen_spec):
            self.screen_key.unregister()
        quick_spec = self.store.preference("quick_hotkey", QUICK_DEFAULT)
        if quick_spec == "off" or not self.quick_key.register(quick_spec):
            self.quick_key.unregister()
        self.motion_enabled = self.store.preference("motion", "1") == "1"
        self.quality = self.store.preference("quality", "Balanced")
        self.glass_alpha = int(self.store.preference("glass", "245"))
        self.motion_enabled = self.motion_enabled and self.quality != "Eco"
        self.island_holo = self.store.preference(
            "island_holo", "medium"
        )  # off, light, medium or full
        self.t = Strings(self.store.preference("language", "th"))
        self.persona = self.store.persona()
        self.colors = replace(
            LIGHT if self.store.preference("theme") == "light" else DARK,
            finish=self.store.preference("glass_style", "clear"),
        )
        # Markdown links use the palette, so keep them readable in both themes.
        palette = QApplication.palette()
        for role in (QPalette.ColorRole.Link, QPalette.ColorRole.LinkVisited):
            palette.setColor(role, QColor(self.colors.accent))
        QApplication.setPalette(palette)
        provider = Provider(self.store.preference("provider", Provider.LM_STUDIO))
        self.profile = self.store.profile(provider)
        self.setStyleSheet(scaled(stylesheet(self.colors), getattr(self, "text_scale", 1.0)))
        self.update_media()
        if hasattr(self, "companion"):
            self.companion.configure()

    def update_media(self) -> None:
        """Start or stop reading what is playing, following the setting (read once, not on every paint)."""
        self.music_on = self.store.preference("music_island", "1") == "1"
        if self.music_on:
            self.media.start()
        else:
            self.media.stop()
            self.track = None

    def playing_track(self):
        """The track to show on the island: only while the setting is on and it is really playing."""
        track = self.track
        return track if self.music_on and track is not None and track.playing else None

    def minecraft_said(self, text: str, quiet: bool = False) -> None:
        """The bot answered an order that came from here: show it in that chat and on the Island."""
        if self.game_conversation is None:
            return
        line = f"[Minecraft] {text}"
        try:
            self.store.add_remark(self.game_conversation, line, GAME_STATUS)
        except (FairyError, sqlite3.Error):
            self.game_conversation = None  # That chat has been deleted
            return
        if (
            self.stack.currentIndex() == 1
            and self.conversation == self.game_conversation
            and self.worker is None
        ):
            self.render_chat()
        if (
            not quiet
        ):  # playing with the mod: the answer is shown in the game, the Island stays down
            self.island.say_notice(line)

    def say_remark(self, text: str) -> None:
        """Fairy started a chat by itself (companion mode): keep it in the chat, show it, maybe say it."""
        try:
            self.conversation = self.store.add_remark(self.conversation, text)
        except FairyError as error:
            self.say_error(error)
            return
        self.refresh_history()
        if self.stack.currentIndex() == 1 and self.worker is None:
            self.render_chat()
        typing = self.island.expanded and bool(self.island.entry.text().strip())
        if self.island.isVisible() and not typing and self.worker is None:
            self.island.typed_here = False
            self.island.begin_reply()
            self.island.append_reply(text)
            self.island.finish_reply("complete", tail="")
            self.island.set_state("complete")
        speaking = (
            self.store.preference("companion_voice", "1") == "1"
            and self.store.preference("voice_tts") == "1"
        )
        if speaking:
            if self.voice.process and self.voice.armed:
                self.voice.write("speak_reply", self.voice.speech(text))
            elif self.voice.state in ("off", "paused", "armed"):
                self.voice.start(False, reply=self.voice.speech(text))
        elif self.reply_sound:
            play_reply_sound()
        self.events.append((datetime.now().strftime("%H:%M:%S"), "companion"))

    def note_activity(self, kind: str, detail: str = "") -> None:
        """Remember one thing Fairy did for her diary and stickers (only on this PC); a new sticker makes the eye cheer."""
        try:
            self.store.add_activity(kind, detail)
            earned = diary.earn(self.store)
        except (sqlite3.Error, ValueError):
            return
        if earned and hasattr(self, "island"):
            self.island.eye.react("success")
        workroom = getattr(self, "workroom", None)
        if workroom is not None and workroom.isVisible():
            workroom.refresh()

    def browser_window(self):
        """Fairy's own browser window, made on first use; None when QtWebEngine is not installed."""
        if not web_pane.AVAILABLE:
            return None
        if self.web_window is None:
            self.web_window = WebWindow(self)
        return self.web_window

    IMAGE_DEFAULTS = {"comfyui": "http://127.0.0.1:8188", "a1111": "http://127.0.0.1:7860", "openai": "https://api.openai.com/v1"}

    def image_backend(self):
        """The image AI chosen in Settings, ready to draw; None when none is chosen or its address is not valid."""
        name = self.store.preference("imagegen_backend", "")
        kind = imagegen.BACKENDS.get(name)
        if kind is None:
            return None
        endpoint = self.store.preference("imagegen_endpoint") or self.IMAGE_DEFAULTS[name]
        try:
            key = self.credentials.read(Profile(Provider.OPENAI, endpoint)) if kind.needs_key else ""
            return kind(endpoint, self.store.preference("imagegen_model"), key)
        except (imagegen.ImageError, FairyError):
            return None

    def open_images(self, checked=False) -> None:
        os.startfile(imagegen.gallery())  # noqa: S606 - Fairy's own folder

    def open_browser(self, checked=False) -> None:
        if window := self.browser_window():
            window.show()
            window.raise_()
            window.activateWindow()
        else:
            self.status.setText(self.t("browser_off"))

    def open_workroom(self, checked=False) -> None:
        """Fairy's room: made on first use, then shown again."""
        if getattr(self, "workroom", None) is None:
            self.workroom = Workroom(self)
        self.workroom.show()
        self.workroom.raise_()
        self.workroom.activateWindow()

    def track_changed(self, track) -> None:
        if track is not None and track.playing and track.title:
            song = f"{track.title} - {track.artist}" if track.artist else track.title
            if song != self.noted_song:
                self.noted_song = song
                self.note_activity("music", song)
        self.track = track
        if hasattr(self, "beat"):
            self.beat.set_active(self.playing_track() is not None)
        if hasattr(self, "island"):
            self.island.sync()

    def build(self) -> None:
        self.icon_roles = []
        self.backdrop_key = None
        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)
        root.addWidget(self.title_bar())

        body = QHBoxLayout()
        body.setSpacing(0)
        root.addLayout(body, 1)
        self.sidebar = sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        self.sidebar_open = self.store.preference("sidebar", "1") == "1"
        self.sidebar_spring = Spring(420, 36, tolerance=0.4)
        self.sidebar_spring.snap(SIDEBAR_WIDE if self.sidebar_open else SIDEBAR_NARROW)
        self.sidebar_clock = QElapsedTimer()
        self.sidebar_timer = QTimer(self, interval=16, timerType=Qt.TimerType.PreciseTimer)
        self.sidebar_timer.timeout.connect(self.advance_sidebar)
        sidebar.setFixedWidth(round(self.sidebar_spring.value))
        body.addWidget(sidebar)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(12, 14, 12, 12)
        side.setSpacing(4)
        self.sidebar_top = top = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        top.setSpacing(6)
        self.new = button("", primary=True)
        self.new.setFixedHeight(40)
        self.new.setIconSize(QSize(18, 18))
        self.new.clicked.connect(self.new_chat)
        self.icon_roles.append((self.new, "plus", "ink"))
        top.addWidget(self.new, 1)
        self.collapse = button("", iconButton=True)
        self.collapse.setFixedSize(40, 40)
        self.collapse.clicked.connect(self.toggle_sidebar)
        top.addWidget(self.collapse)
        side.addLayout(top)
        # Navigation and history scroll together when a short window cannot fit them.
        self.nav_scroll = QScrollArea()
        self.nav_scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.nav_scroll.setWidgetResizable(True)
        self.nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_area = QWidget()
        nav_area.setObjectName("feed")
        nav_layout = self.nav_layout = QVBoxLayout(nav_area)
        nav_layout.setContentsMargins(0, 2, 0, 2)
        nav_layout.setSpacing(2)
        self.nav_scroll.setWidget(nav_area)
        self.nav_scroll.viewport().setAutoFillBackground(False)
        side.addWidget(self.nav_scroll, 1)
        self.nav_fades = (
            EdgeFade(self.nav_scroll, "top", lambda: self.colors.sidebar),
            EdgeFade(self.nav_scroll, "bottom", lambda: self.colors.sidebar),
        )
        self.workspace = label("", section=True)
        self.nav_box = QVBoxLayout()  # The entries live here so that they can be put in a new order
        self.nav_box.setContentsMargins(0, 0, 0, 0)
        self.nav_box.setSpacing(2)
        nav_layout.addLayout(self.nav_box)
        self.nav_drop = NavDrop(nav_area)
        self.nav = {}
        self.nav_sections = {}
        self.section_labels = []
        for group, routes in nav_order.GROUPS:
            section = self.workspace if group == "nav_main" else label("", section=True)
            section.setProperty("key", group)
            self.nav_sections[group] = section
            self.section_labels.append(section)
            # A group title folds its entries away (remembered), to make room in a short window.
            ClickToggle(section, lambda key=group: self.fold_section(key))
            for route in routes:
                item = NavButton(
                    nav_order.ICONS[route],
                    selectable=route in PAGES,
                )
                item.clicked.connect(lambda checked=False, target=route: self.navigate(target))
                item.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                item.customContextMenuRequested.connect(
                    lambda position, target=route: self.nav_menu(target, position)
                )
                self.nav[route] = item
        self.arrange_nav()
        self.workspace.setProperty("key", "nav_main")
        self.nav_drop.follow(self.nav["home"])
        nav_layout.addSpacing(6)
        self.history = label("", section=True)
        nav_layout.addWidget(self.history)
        self.search = QLineEdit()
        self.search.textChanged.connect(self.refresh_history)
        nav_layout.addWidget(self.search)
        self.conversations = QListWidget()
        self.conversations.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.conversations.setTextElideMode(Qt.TextElideMode.ElideRight)
        # Enough for a few conversations; a short window scrolls the whole menu instead of squeezing the list.
        self.conversations.setMinimumHeight(CONVERSATION_ROWS * 34 + 12)
        self.conversations.currentItemChanged.connect(self.select_chat)
        nav_layout.addWidget(self.conversations, 1)
        self.nav_spacer = QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        nav_layout.addItem(
            self.nav_spacer
        )  # Pushes the entries to the top when the chat list is hidden
        self.history_spacer = QWidget()
        nav_layout.addWidget(self.history_spacer, 1)
        self.remove = button("", flat=True)
        self.remove.setIconSize(QSize(16, 16))
        self.icon_roles.append((self.remove, "trash", "muted"))
        self.remove.clicked.connect(self.delete_chat)
        side.addWidget(self.remove)
        self.island_toggle = NavButton("island", checkable=True)
        self.island_toggle.toggled.connect(self.toggle_island)
        side.addWidget(self.island_toggle)
        self.settings = NavButton("settings")
        self.settings.clicked.connect(self.open_settings)
        side.addWidget(self.settings)

        self.pane = pane = QVBoxLayout()
        pane.setContentsMargins(28, 19, 28, 12)
        pane.setSpacing(14)
        body.addLayout(pane, 1)
        header = QHBoxLayout()
        header.setSpacing(10)
        self.heading = label("", heading=True)
        header.addWidget(self.heading)
        header.addStretch()
        self.mode = label("", chipLabel=True)
        header.addWidget(self.mode)
        self.model = button("", pill=True)
        self.model.setIconSize(QSize(16, 16))
        self.icon_roles.append((self.model, "models", "accent"))
        self.model.clicked.connect(lambda: self.navigate("models"))
        header.addWidget(self.model)
        pane.addLayout(header)

        self.stack = QStackedWidget()
        pane.addWidget(self.stack, 1)
        self.stack.addWidget(self.welcome_page())
        self.stack.addWidget(self.chat_page())
        self.usage_page = UsagePage(self)
        self.stack.addWidget(self.usage_page)
        self.memory_page = MemoryPage(self)
        self.stack.addWidget(self.memory_page)
        self.code_page = CodePage(self)
        self.stack.addWidget(self.code_page)
        self.bench_page = BenchPage(self)
        self.stack.addWidget(self.bench_page)
        self.vision_page = VisionPage(self)
        self.stack.addWidget(self.vision_page)
        self.teach_page = TeachPage(self)
        self.stack.addWidget(self.teach_page)
        self.game_turns: set[int] = set()  # Replies saved with GAME_STATUS
        self.game_conversation: int | None = None
        self.minecraft_page = MinecraftPage(self)
        self.stack.addWidget(self.minecraft_page)
        self.composer = self.composer_card()
        # The message box sits in a row whose side margins match the reading column above it.
        self.composer_row = QWidget()
        self.composer_row.setObjectName("feed")
        row_layout = QHBoxLayout(self.composer_row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.addWidget(self.composer)
        pane.addWidget(self.composer_row)
        footer = QHBoxLayout()
        self.hint = label("", muted=True)
        self.mic_status = button("", flat=True)
        self.mic_status.setCheckable(True)
        self.mic_status.clicked.connect(self.voice.options)
        footer.addWidget(self.mic_status)
        footer.addWidget(self.hint)
        footer.addStretch()
        self.phone_badge = button("", flat=True)  # Shown while a phone may connect
        self.phone_badge.clicked.connect(self.open_phone)
        self.phone_badge.hide()
        footer.addWidget(self.phone_badge)
        self.grip = QSizeGrip(self)
        footer.addWidget(self.grip)
        pane.addLayout(footer)
        self.apply_sidebar_width()
        self.refresh_language()
        self.refresh_history()
        self.refresh_controls()

    def apply_tab_order(self):
        """Tab follows the visual reading order: sidebar, header, page, composer, window controls."""
        order = [
            self.new,
            self.collapse,
            *self.nav.values(),
            self.search,
            self.conversations,
            self.remove,
            self.island_toggle,
            self.settings,
            self.model,
            *self.suggestions.values(),
            self.more_chip,
            self.provider_card,
            self.hardware_card,
            self.recent_card,
            self.detail_title,
            self.desktop_card,
            self.web_card,
            self.voice_card,
            self.scroll,
            self.input,
            self.attach,
            self.talk,
            self.pause,
            self.stop,
            self.submit,
            self.mic_status,
            *(control for control, _ in self.chrome),
        ]
        for first, second in zip(order, order[1:]):
            QWidget.setTabOrder(first, second)

    def toggle_sidebar(self):
        self.sidebar_open = not self.sidebar_open
        try:
            self.store.set_preference("sidebar", "1" if self.sidebar_open else "0")
        except FairyError as error:
            self.say_error(error)
        self.sidebar_spring.target = SIDEBAR_WIDE if self.sidebar_open else SIDEBAR_NARROW
        if self.motion_enabled and self.isVisible():
            if not self.sidebar_timer.isActive():
                self.sidebar_clock.start()
                self.sidebar_timer.start()
        else:
            self.sidebar_spring.snap(self.sidebar_spring.target)
            self.apply_sidebar_width()
        self.refresh_sidebar_labels()

    def advance_sidebar(self):
        self.sidebar_spring.advance(min(self.sidebar_clock.restart() / 1000, 0.05))
        self.apply_sidebar_width()
        if self.sidebar_spring.settled:
            self.sidebar_timer.stop()

    def apply_sidebar_width(self):
        width = round(self.sidebar_spring.value)
        self.sidebar.setFixedWidth(width)
        # Labels switch at the midpoint so text never squeezes during the spring.
        narrow = width < (SIDEBAR_WIDE + SIDEBAR_NARROW) / 2
        if getattr(self, "sidebar_narrow", None) == narrow:
            return
        self.sidebar_narrow = narrow
        for item in (*self.nav.values(), self.island_toggle, self.settings):
            item.set_narrow(narrow)
        for widget in (*self.section_labels, self.history, self.search, self.conversations):
            widget.setVisible(not narrow)
        self.arrange_nav()
        self.history_spacer.setVisible(narrow)
        self.sidebar_top.setDirection(
            QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        )
        self.new.setText("" if narrow else "  " + self.t("new"))
        self.new.setToolTip(self.t("new") if narrow else "")
        self.remove.setText("" if narrow else " " + self.t("delete"))
        self.remove.setToolTip(self.t("delete") if narrow else "")
        self.refresh_controls()
        self.refresh_sidebar_labels()

    def refresh_sidebar_labels(self):
        self.collapse.setIcon(
            icon(
                "collapse" if self.sidebar_open else "expand",
                self.colors.muted,
                18,
                self.devicePixelRatioF(),
            )
        )
        tip = self.t("sidebar_collapse" if self.sidebar_open else "sidebar_expand")
        self.collapse.setToolTip(f"{tip} (Ctrl+B)")
        self.collapse.setAccessibleName(tip)

    def nav_groups(self):
        """The sidebar groups with their entries in the order the user chose (or the default one)."""
        return nav_order.arrange(
            nav_order.GROUPS, nav_order.parse(self.store.preference("nav_order", ""))
        )

    def folded_sections(self) -> set[str]:
        chosen = self.store.preference("nav_folded", "auto")
        if chosen == "auto":
            # Until the user folds or unfolds something, a short window starts with the system group folded,
            # so the conversation list has room; a tall one shows everything.
            return {"nav_system"} if self.height() < SHORT_WINDOW else set()
        return {k for k in chosen.split(",") if k}

    def fold_section(self, key: str) -> None:
        folded = self.folded_sections() ^ {key}
        self.store.set_preference("nav_folded", ",".join(sorted(folded)))
        self.arrange_nav()
        self.label_sections()

    def label_sections(self) -> None:
        folded = self.folded_sections()
        for section in self.section_labels:
            key = section.property("key")
            name = self.t(key).upper()
            section.setText(f"{name}  {'+' if key in folded else '−'}")
            section.setToolTip(self.t("nav_unfold" if key in folded else "nav_fold"))
            section.setAccessibleName(f"{self.t(key)} · {section.toolTip()}")

    def arrange_nav(self) -> None:
        if getattr(self, "closing", False):
            return
        while self.nav_box.count():
            self.nav_box.takeAt(0)  # The widgets stay; they are put back in the new order
        folded = self.folded_sections()
        narrow = getattr(self, "sidebar_narrow", False) or getattr(self, "sections_hidden", False)
        for key, routes in self.nav_groups():
            self.nav_box.addWidget(self.nav_sections[key])
            for route in routes:
                self.nav_box.addWidget(self.nav[route])
                # Folded entries hide, except the page that is open and in the narrow icon bar.
                self.nav[route].setVisible(
                    narrow or key not in folded or self.nav[route].isChecked()
                )

    def move_nav(self, route: str, delta: int) -> None:
        groups = self.nav_groups()
        if nav_order.can_move(groups, route, delta):
            self.store.set_preference("nav_order", ",".join(nav_order.move(groups, route, delta)))
            self.arrange_nav()

    def reset_nav(self) -> None:
        self.store.set_preference("nav_order", "")
        self.arrange_nav()

    def nav_menu(self, route: str, position) -> None:
        groups = self.nav_groups()
        menu = QMenu(self)
        up = menu.addAction("ย้ายขึ้น")
        down = menu.addAction("ย้ายลง")
        up.setEnabled(nav_order.can_move(groups, route, -1))
        down.setEnabled(nav_order.can_move(groups, route, 1))
        menu.addSeparator()
        reset = menu.addAction("คืนลำดับเมนูเดิม")
        chosen = menu.exec(self.nav[route].mapToGlobal(position))
        if chosen is up:
            self.move_nav(route, -1)
        elif chosen is down:
            self.move_nav(route, 1)
        elif chosen is reset:
            self.reset_nav()

    def switch_page(self, index):
        if self.stack.currentIndex() == index:
            return
        self.stack.setCurrentIndex(index)
        self.nav["home"].setChecked(index == 0)
        self.nav["chat"].setChecked(index == 1)
        self.nav["usage"].setChecked(index == 2)
        self.nav["memory"].setChecked(index == 3)
        self.nav["code"].setChecked(index == 4)
        self.nav["bench"].setChecked(index == 5)
        self.nav["vision"].setChecked(index == 6)
        self.nav["teach"].setChecked(index == 7)
        self.nav["minecraft"].setChecked(index == 8)
        # What belongs to talking with Fairy is shown only on the pages where one talks with Fairy.
        talking = index in (0, 1)
        for part in (self.hint, self.history, self.search, self.conversations):
            part.setVisible(talking)
        self.nav_spacer.changeSize(
            0,
            0,
            QSizePolicy.Policy.Minimum,
            QSizePolicy.Policy.Fixed if talking else QSizePolicy.Policy.Expanding,
        )
        self.nav_layout.invalidate()
        self.arrange_nav()  # The open page's entry shows even inside a folded group
        self.nav_drop.follow(self.nav[PAGES[index]])
        talks = index not in (
            2,
            3,
            4,
            5,
            6,
            7,
            8,
        )  # A statistics page has no use for the message box
        self.composer.setVisible(talks)
        self.composer_row.setVisible(talks)
        if hasattr(self, "reading_room"):
            self.fit_reading_column(self.reading_room)
        page = self.stack.currentWidget()
        if not self.motion_enabled or not self.isVisible():
            return
        # A short fade; the effect is removed as soon as it finishes.
        effect = QGraphicsOpacityEffect(page)
        page.setGraphicsEffect(effect)
        fade = QVariantAnimation(page, duration=MOTION["base"])
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.valueChanged.connect(effect.setOpacity)
        fade.finished.connect(lambda: page.setGraphicsEffect(None))
        fade.start(QVariantAnimation.DeletionPolicy.DeleteWhenStopped)

    def refresh_icons(self):
        dpr = self.devicePixelRatioF()
        tones = {
            "ink": self.colors.ink,
            "muted": self.colors.muted,
            "accent": self.colors.accent,
            "text": self.colors.text,
            "danger": self.colors.danger,
        }
        for widget, glyph, role in self.icon_roles:
            widget.setIcon(icon(glyph, tones[role], 18, dpr))
        for item in (*self.nav.values(), self.island_toggle, self.settings):
            item.recolor()
        for control, glyph in self.chrome:
            control.setIcon(icon(glyph, self.colors.text, 16, dpr))
        self.refresh_sidebar_labels()

    def chat_on_screen(self) -> bool:
        """Is the big window where the user can see it: not hidden, minimised, or covered at its middle?"""
        if not self.isVisible() or self.isMinimized():
            return False
        if QApplication.platformName() != "windows":
            return True
        user32 = ctypes.WinDLL("user32")  # A private handle: argument types are set on it
        user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
        user32.WindowFromPoint.argtypes = (wintypes.POINT,)
        user32.WindowFromPoint.restype = wintypes.HWND
        user32.GetAncestor.argtypes = (wintypes.HWND, wintypes.UINT)
        user32.GetAncestor.restype = wintypes.HWND
        own, rect = int(self.winId()), wintypes.RECT()
        if not user32.GetWindowRect(own, ctypes.byref(rect)):
            return True
        middle = wintypes.POINT((rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2)
        # 3: the owning window, so Fairy's own dialogs on top still count as Fairy.
        return user32.GetAncestor(user32.WindowFromPoint(middle), 3) == own

    def focus_island(self):
        self.island_toggle.setChecked(True)
        self.island.show()
        self.island.expand(True)
        self.island.activateWindow()
        self.island.entry.setFocus()

    def paintEvent(self, event):
        # The ambient backdrop is cached per size and appearance; children repaint over it.
        dpr = self.devicePixelRatioF()
        radius = 0 if self.isMaximized() or self.isFullScreen() else WINDOW_RADIUS
        key = (self.size(), self.colors, self.quality, self.glass_alpha, dpr, radius)
        if key != self.backdrop_key:
            self.backdrop_key = key
            alpha = 255 if self.quality == "Eco" else self.glass_alpha
            self.backdrop = QPixmap(round(self.width() * dpr), round(self.height() * dpr))
            self.backdrop.setDevicePixelRatio(dpr)
            self.backdrop.fill(Qt.GlobalColor.transparent)
            p = QPainter(self.backdrop)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            outline = QPainterPath()
            outline.addRoundedRect(
                QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), radius, radius
            )
            p.setClipPath(outline)
            gradient = QLinearGradient(0, 0, self.width(), self.height())
            for point, value in (
                (0.0, self.colors.shell),
                (0.62, self.colors.sidebar),
                (1.0, self.colors.hero_end),
            ):
                tone = QColor(value)
                tone.setAlpha(alpha)
                gradient.setColorAt(point, tone)
            p.fillRect(self.rect(), gradient)
            if self.quality != "Eco":
                for x, y, radius, value, strength in (
                    # Pools of colour behind the glass, so there is something to see through it.
                    (0.18, -0.05, 0.55, self.colors.accent, 16),
                    (0.95, 1.05, 0.65, self.colors.violet, 24),
                    (0.88, 0.22, 0.30, self.colors.violet, 16),
                    (0.30, 0.78, 0.28, self.colors.accent, 12),
                ):
                    glow = QRadialGradient(
                        self.width() * x,
                        self.height() * y,
                        max(self.width(), self.height()) * radius,
                    )
                    tone = QColor(value)
                    tone.setAlpha(strength)
                    glow.setColorAt(0, tone)
                    tone.setAlpha(0)
                    glow.setColorAt(1, tone)
                    p.fillRect(self.rect(), glow)
            if radius:
                # A thin glass edge: lit at the top left, violet at the bottom right, with a faint inner highlight along the top.
                p.setClipping(False)
                edge = QLinearGradient(0, 0, self.width(), self.height())
                for point, value, strength in (
                    (0.0, self.colors.accent, 150),
                    (0.5, self.colors.line, 90),
                    (1.0, self.colors.violet, 150),
                ):
                    tone = QColor(value)
                    tone.setAlpha(strength)
                    edge.setColorAt(point, tone)
                p.setPen(QPen(edge, 1.2))
                p.drawPath(outline)
                if self.quality != "Eco":
                    shine = QLinearGradient(0, 0, 0, 90)
                    shine.setColorAt(0, QColor(196, 241, 255, 34))
                    shine.setColorAt(1, QColor(196, 241, 255, 0))
                    inner = QPainterPath()
                    inner.addRoundedRect(
                        QRectF(self.rect()).adjusted(1.6, 1.6, -1.6, -1.6),
                        radius - 1.5,
                        radius - 1.5,
                    )
                    p.setPen(QPen(shine, 1.0))
                    p.drawPath(inner)
            p.end()
        QPainter(self).drawPixmap(0, 0, self.backdrop)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and not self.closing:
            apply_backdrop(
                self
            )  # Acrylic only while the corners are square (maximised or full screen)
            self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.closing:
            return  # A closed window is not laid out again (its parts may already be going away)
        compact = self.height() < 620
        short = self.height() < SHORT_WINDOW
        if self.store.preference("nav_folded", "auto") == "auto" and hasattr(self, "nav_box"):
            self.arrange_nav()
            self.label_sections()
        usable = self.width() - self.sidebar.width()
        gutter = max(
            18, int(usable * 0.025)
        )  # The content fills the window instead of staying one width
        if hasattr(self, "vision_page"):
            self.fit_text(scale_for(self.width()))
        self.pane.setContentsMargins(gutter, 8 if compact else 16 if short else 20, gutter, 8)
        self.fit_reading_column(usable - 2 * gutter)
        self.pane.setSpacing(7 if compact else 12 if short else 14)
        vertical = 10 if compact else 22 if short else 34
        margins = self.hero.layout().contentsMargins()
        self.hero.layout().setContentsMargins(30, vertical, margins.right(), vertical)
        self.intro.setVisible(not short)
        # The hero grows with its text; only tall windows add extra breathing room.
        self.hero.setMinimumHeight(0 if short else min(320, int(self.height() * 0.3)))
        self.welcome.setStyleSheet(
            "font-size: 28px;" if compact else "font-size: 32px;" if short else ""
        )
        for section in self.section_labels:
            section.setVisible(not compact and not self.sidebar_narrow)
        if getattr(self, "sections_hidden", None) != compact:
            # Without their titles the groups cannot be unfolded, so every entry shows.
            self.sections_hidden = compact
            self.arrange_nav()
        self.input.setFixedHeight(40 if compact else 46 if short else 58)

    def fit_text(self, factor: float) -> None:
        """Larger text on a large window; the style is rebuilt only when the size step changes."""
        if factor == getattr(self, "text_scale", 1.0):
            return
        self.text_scale = factor
        self.setStyleSheet(scaled(stylesheet(self.colors), factor))
        pages = (self.code_page, self.bench_page, self.vision_page, self.teach_page)
        for page in (*pages, self.minecraft_page):
            page.restyle()

    def showEvent(self, event):
        super().showEvent(event)
        # Windows may open the main window on another monitor without a later screen change.
        self.island.place(self.island.phase)
        # Switched off, the Island was only there while the chat was put away.
        self.island.setVisible(self.island_toggle.isChecked())

    def toggle_island(self, enabled):
        try:
            self.store.set_preference("island", str(int(enabled)))
        except FairyError as error:
            self.say_error(error)
        self.island.setVisible(enabled and self.isVisible())

    def title_bar(self) -> QWidget:
        title = TitleBar()
        title.setObjectName("titlebar")
        title.setFixedHeight(44)
        layout = QHBoxLayout(title)
        layout.setContentsMargins(16, 0, 0, 0)
        layout.setSpacing(8)
        mark = eye_avatar(20, self.devicePixelRatioF())
        layout.addWidget(mark)
        brand = QLabel("Fairy")
        brand.setObjectName("wordmark")
        brand.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(brand)
        sub = QLabel("AI Agent")
        sub.setObjectName("wordmarkSub")
        sub.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(sub)
        layout.addStretch()
        self.chrome = []
        for glyph, action in (
            ("minimize", self.showMinimized),
            ("maximize", self.toggle_maximized),
            ("close", self.dismiss),  # Puts the chat away; "Quit" is in the tray menu
        ):
            control = button("", chrome=True, flat=True)
            control.setFixedSize(46, 43)
            control.setIconSize(QSize(16, 16))
            if glyph == "close":
                control.setObjectName("closeButton")
            control.clicked.connect(action)
            self.chrome.append((control, glyph))
            layout.addWidget(control)
        return title

    def dismiss(self) -> None:
        """The title bar's cross: put the big chat away. Fairy, her Island and a tray icon stay."""
        if self.tray is None:
            self.tray = QSystemTrayIcon(app_icon(), self)
            menu = QMenu(self)
            self.tray_open = menu.addAction("")
            self.tray_open.triggered.connect(self.island.open_chat)
            self.tray_room = menu.addAction("")
            self.tray_room.triggered.connect(self.open_workroom)
            self.tray_quit = menu.addAction("")
            self.tray_quit.triggered.connect(self.quit_fairy)
            self.tray.setContextMenu(menu)
            self.tray.activated.connect(self.tray_clicked)
        self.tray_open.setText(self.t("tray_open"))
        self.tray_room.setText(self.t("workroom"))
        self.tray_quit.setText(self.t("tray_quit"))
        self.tray.setToolTip("Fairy AI")
        self.tray.show()
        self.hide()
        self.island.show()  # Even when switched off: something of Fairy must stay in reach

    def tray_clicked(self, reason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.island.open_chat()

    def check_updates(self) -> None:
        """At start, the installed program looks once for a newer version and says so on the Island."""
        if updates.installed() and self.store.preference("update_check", "1") == "1":
            self.update_worker = RequestWorker(updates.check(), self)
            self.update_worker.outcome.connect(self.update_found)
            self.update_worker.start()

    def update_found(self, status: str, result) -> None:
        if status == "complete" and result is not None:
            self.island.say_notice(self.t("update_found", version=result.version), 8000)  # Long enough to read

    def quit_fairy(self) -> None:
        """Leave: the Island bursts into a small firework first. Asking again leaves at once."""
        if not intro.goodbye(self, self.leave):
            self.leave()

    def leave(self) -> None:
        if not self.close():
            self.island.show()
            self.island.open_chat()  # Closing was refused: show why

    def toggle_maximized(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def welcome_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 4, 0)
        layout.setSpacing(14)
        self.hero = hero = Hero(self)
        content = QVBoxLayout(hero)
        content.setContentsMargins(34, 28, 30, 26)
        content.setSpacing(8)
        self.greeting = label("", eyebrow=True)
        content.addWidget(self.greeting)
        self.welcome = label("", heroTitle=True)
        content.addWidget(self.welcome)
        self.intro = label("", muted=True)
        content.addWidget(self.intro)
        self.local_failed = False  # The last local reply could not reach its server
        self.local_button = button(self.t("local_button"), primary=True)
        self.local_button.clicked.connect(lambda: self.navigate("local"))
        content.addWidget(self.local_button, 0, Qt.AlignmentFlag.AlignLeft)
        content.addStretch()
        layout.addWidget(hero)
        # Things to try: writing help, and Fairy's own tools (the web, the screen, the camera).
        # A click puts the words in the message box; nothing is sent until the user sends it.
        chips = QWidget()
        chips.setObjectName("feed")
        shortcuts = FlowLayout(chips, spacing=10)
        self.suggestions = {}
        for key, symbol in SUGGESTIONS:
            item = button("", chip=True)
            item.setIconSize(QSize(16, 16))
            self.icon_roles.append((item, symbol, "accent"))
            item.clicked.connect(lambda checked=False, name=key: self.suggest(name))
            self.suggestions[key] = item
            shortcuts.addWidget(item)
        self.more_chip = button("", chip=True)
        self.more_chip.clicked.connect(lambda: self.show_suggestions(True))
        shortcuts.addWidget(self.more_chip)
        self.show_suggestions(False)
        layout.addWidget(chips)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        self.provider_card = StatusCard("models")
        self.provider_card.clicked.connect(lambda: self.navigate("models"))
        self.hardware_card = StatusCard("hardware")
        self.hardware_card.clicked.connect(lambda: self.navigate("hardware"))
        self.recent_card = StatusCard("chat")
        self.recent_card.clicked.connect(self.open_recent)
        for column, card in enumerate((self.provider_card, self.hardware_card, self.recent_card)):
            grid.addWidget(card, 0, column)
            grid.setColumnStretch(column, 1)
        layout.addLayout(grid)
        self.detail_panel = QWidget()
        detail = QHBoxLayout(self.detail_panel)
        detail.setContentsMargins(0, 0, 0, 0)
        detail.setSpacing(12)
        self.desktop_card = StatusCard("desktop")
        self.desktop_card.clicked.connect(lambda: self.navigate("desktop"))
        self.web_card = StatusCard("web")
        self.web_card.clicked.connect(lambda: self.navigate("web"))
        self.voice_card = StatusCard("voice")
        self.voice_card.clicked.connect(lambda: self.navigate("voice"))
        self.camera_card = StatusCard("camera")
        self.camera_card.clicked.connect(lambda: self.navigate("vision"))
        for card in (self.desktop_card, self.web_card, self.voice_card, self.camera_card):
            detail.addWidget(card, 1)
        self.detail_title = label("", section=True)
        self.detail_fold = Fold(self.detail_title, self.detail_panel)
        layout.addWidget(self.detail_title)
        layout.addWidget(self.detail_panel)
        layout.addStretch()
        scroll = QScrollArea()
        scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        page.setAutoFillBackground(False)
        scroll.viewport().setAutoFillBackground(False)
        return scroll

    def show_suggestions(self, every: bool) -> None:
        for key, item in self.suggestions.items():
            item.setVisible(every or key in FIRST_SUGGESTIONS)
        self.more_chip.setVisible(not every)

    def camera_state_shown(self, *_):
        if hasattr(self, "camera_card"):
            self.refresh_dashboard()

    def refresh_dashboard(self):
        t = self.t
        model = self.profile.model
        place = t("local" if self.profile.local else "cloud")
        self.provider_card.set_content(
            t("card_model"),
            model or t("unconfigured"),
            f"{self.profile.provider} · {place}",
            state=bool(model),
        )
        seen = self.profile.endpoint in self.seen_endpoints
        self.provider_card.setToolTip(t("seen" if seen else "unverified"))
        ram = memory()
        if ram:
            used, total = (ram.total - ram.free) / 2**30, ram.total / 2**30
            self.hardware_card.set_content(
                t("hardware"),
                f"RAM {ram.load}%",
                t("ram_used", used=used, total=total),
                meter=ram.load / 100,
            )
        else:
            self.hardware_card.set_content(t("hardware"), "RAM —")
        records = self.store.conversations()
        self.recent_card.setEnabled(bool(records))
        self.recent_card.set_content(
            t("recent"),
            records[0].title if records else t("none_yet"),
            t("conversation_count", count=len(records)) if records else "",
        )
        control = self.store.preference("desktop_control") == "1"
        launch = self.store.preference("desktop_launch") == "1"
        self.desktop_card.set_content(
            t("nav_desktop"),
            t("state_on" if control else "state_launch_only" if launch else "state_off"),
            t("desktop_detail"),
            state=control or launch,
        )
        mode = self.store.preference("web_mode", "auto")
        consent = self.store.preference("web_consent", "0") == "1"
        self.web_card.set_content(
            t("nav_web"),
            t("web_" + mode),
            t("search_allowed" if consent else "search_blocked"),
            state=consent and mode != "offline",
        )
        camera = getattr(self, "camera", None)
        live = camera is not None and camera.state == "live"
        self.camera_card.set_content(
            t("nav_vision"),
            t("camera_card_on" if live else "camera_card_off"),
            t("camera_card_detail"),
            state=live,
        )
        voice = getattr(self, "voice", None)
        state = voice.state if voice else "off"
        self.voice_card.set_content(
            t("nav_voice"),
            t("mic_" + state),
            t("voice_options"),
            state=state not in ("off", "paused"),
        )

    def open_recent(self):
        rows = self.store.conversations()
        if rows and self.worker is None:
            self.clear_chat_followups()
            self.conversation = rows[0].id
            self.render_chat()
            self.refresh_history()
            self.refresh_controls()

    def navigate(self, route):
        if route in ("desktop", "web"):
            self.open_settings(section=route)
        elif route == "voice":
            self.voice.options()
        elif route == "hardware":
            dialog = Hardware(self)
            dialog.exec()
            dialog.deleteLater()
        elif route == "models" and self.worker is None:
            dialog = ModelBrowser(self)
            if dialog.exec():
                self.load_preferences()
                self.refresh_language()
                self.refresh_controls()
            dialog.deleteLater()
        elif route == "local" and self.worker is None and self.deck_worker is None:
            dialog = LocalSetupDialog(self)
            if dialog.exec():
                self.local_failed = False
                self.load_preferences()
                self.refresh_language()
                self.refresh_controls()
                self.load_local_model()
            dialog.deleteLater()
        elif route == "toolcheck":
            dialog = ToolCheckDialog(self)
            dialog.exec()
            if (
                dialog.worker is None
            ):  # A model that is still being asked finishes first, then goes with the window
                dialog.deleteLater()
        elif route == "timeline":
            dialog = TimelineDialog(self, self.timeline())
            dialog.exec()
            dialog.deleteLater()
        elif route == "activity":
            dialog = self.activity_dialog()
            dialog.exec()
            dialog.deleteLater()
        elif route in {"providers", "settings"}:
            self.open_settings()
        elif route == "mascot":
            self.focus_island()
        elif route == "memory":
            self.memory_page.refresh()
            self.switch_page(3)
            self.heading.setText(self.t("nav_memory"))
        elif route == "code":
            self.code_page.refresh_header()
            self.switch_page(4)
            self.heading.setText(self.t("nav_code"))
        elif route == "vision":
            self.vision_page.refresh()
            self.switch_page(6)
            self.heading.setText(self.t("vision_heading"))
        elif route == "teach":
            self.teach_page.refresh()
            self.switch_page(7)
            self.heading.setText(self.t("nav_teach"))
        elif route == "minecraft":
            self.minecraft_page.refresh()
            self.switch_page(8)
            self.heading.setText("Minecraft")
        elif route == "bench":
            self.bench_page.refresh()
            self.switch_page(5)
            self.heading.setText(self.t("nav_bench"))
        elif route == "usage":
            self.usage_page.refresh()
            self.switch_page(2)
            self.heading.setText(self.t("nav_usage"))
        elif route == "home":
            self.switch_page(0)
            self.refresh_dashboard()
            self.heading.setText(self.t("home"))
        elif route == "chat":
            self.render_chat()
            if self.conversation is None:
                self.switch_page(1)
            self.input.setFocus()

    def activity_dialog(self) -> QDialog:
        """This session's real request and tool steps, newest first."""
        dialog = QDialog(self)
        dialog.colors = self.colors
        dialog.motion_enabled = self.motion_enabled
        dialog.setWindowTitle(self.t("activity"))
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)
        dpr = self.devicePixelRatioF()
        layout.addWidget(
            dialog_header("activity", self.t("activity"), self.t("session"), self.colors, dpr)
        )
        history = button(self.t("timeline_title"))
        history.clicked.connect(lambda: (dialog.accept(), self.navigate("timeline")))
        layout.addWidget(history, 0, Qt.AlignmentFlag.AlignLeft)
        rows = QListWidget()
        rows.setIconSize(QSize(14, 14))
        failed = {"error", "cancelled", "interrupted", "web_unavailable"}
        for stamp, state in reversed(self.events):
            glyph = "close" if state in failed else "check" if state == "complete" else "spark"
            tone = self.colors.danger if state in failed else self.colors.accent
            row = QListWidgetItem(icon(glyph, tone, 14, dpr), f"{stamp}    {self.t(state)}")
            rows.addItem(row)
        if not self.events:
            rows.addItem(self.t("empty_activity"))
        layout.addWidget(rows, 1)
        if self.worker is not None:
            stop = button(self.t("stop"))
            stop.setIcon(icon("stop", self.colors.danger, 16, dpr))
            stop.clicked.connect(self.stop_response)
            stop.clicked.connect(dialog.accept)
            self.worker.finished.connect(dialog.accept)
            layout.addWidget(stop)
        dialog.resize(460, 380)
        style_titlebar(dialog, self.colors)
        return dialog

    def chat_page(self) -> QWidget:
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        feed = QWidget()
        feed.setObjectName("feed")
        self.feed = QVBoxLayout(feed)
        self.feed.setContentsMargins(4, 12, 14, 12)
        self.feed.setSpacing(15)
        self.feed.addStretch()
        self.scroll.setWidget(feed)
        self.last_feed_stop = self.scroll
        return self.scroll

    def composer_card(self) -> QWidget:
        card = QWidget()
        card.setObjectName("composeCard")
        compose = QVBoxLayout(card)
        compose.setContentsMargins(12, 10, 12, 10)
        compose.setSpacing(6)
        self.attached_bar = QWidget()
        self.attached_bar.setObjectName("attachedBar")
        QHBoxLayout(self.attached_bar).setContentsMargins(0, 0, 0, 0)
        self.attached_bar.layout().setSpacing(6)
        self.attached_bar.hide()
        compose.addWidget(self.attached_bar)
        self.input = ChatInput()
        self.input.files_dropped.connect(self.take_files)
        self.input.submitted.connect(self.send)
        self.input.setObjectName("composer")
        self.input.setAcceptRichText(False)
        self.input.setTabChangesFocus(True)
        self.input.setFixedHeight(58)
        self.input.textChanged.connect(self.refresh_controls)
        compose.addWidget(self.input)
        actions = QHBoxLayout()
        actions.setSpacing(6)
        self.status = label("", muted=True)
        self.status.setWordWrap(True)
        self.attach = button("", iconButton=True)
        self.attach.setFixedSize(38, 38)
        self.attach.setIconSize(QSize(18, 18))
        self.icon_roles.append((self.attach, "attach", "muted"))
        self.attach.clicked.connect(self.attach_text)
        actions.addWidget(self.attach)
        self.screen_btn = button("", iconButton=True)
        self.screen_btn.setFixedSize(38, 38)
        self.screen_btn.setIconSize(QSize(18, 18))
        self.icon_roles.append((self.screen_btn, "desktop", "muted"))
        self.screen_btn.clicked.connect(self.ask_screen)
        actions.addWidget(self.screen_btn)
        self.talk = button("")
        self.talk.setIconSize(QSize(17, 17))
        self.icon_roles.append((self.talk, "voice", "muted"))
        self.talk.pressed.connect(self.voice.press)
        self.talk.released.connect(self.voice.release)
        actions.addWidget(self.talk)
        self.effort_btn = button("")
        self.effort_btn.clicked.connect(self.choose_effort)
        actions.addWidget(self.effort_btn)
        actions.addWidget(self.status, 1)
        self.stop = button("")
        self.stop.setIconSize(QSize(16, 16))
        self.icon_roles.append((self.stop, "stop", "danger"))
        self.stop.clicked.connect(self.stop_response)
        self.pause = button("")
        self.pause.setIconSize(QSize(16, 16))
        self.icon_roles.append((self.pause, "pause", "muted"))
        self.pause.clicked.connect(self.pause_desktop)
        actions.addWidget(self.pause)
        actions.addWidget(self.stop)
        self.submit = button("", primary=True)
        self.submit.setIconSize(QSize(17, 17))
        self.icon_roles.append((self.submit, "send", "ink"))
        self.submit.clicked.connect(self.send)
        actions.addWidget(self.submit)
        compose.addLayout(actions)
        return card

    def attach_text(self):
        patterns = " ".join("*" + suffix for suffix in sorted(SUPPORTED))
        files, _ = QFileDialog.getOpenFileNames(self, self.t("attach"), "", f"Files ({patterns})")
        if files:
            self.take_files(files)

    def error_text(self, error):
        return self.t("attach_" + error.code, name=error.name)

    def add_attachments(self, paths):
        """Read files into attachments; returns (added, errors). Nothing is sent yet."""
        added, errors = [], []
        for raw in paths:
            name = Path(raw).name
            if len(self.attachments) >= MAX_FILES:
                errors.append(AttachError("limit", name))
                continue
            try:
                item = load(raw)
            except AttachError as error:
                errors.append(error)
                continue
            if total_length([*self.attachments, item]) + len(self.prompt()) > 7600:
                errors.append(AttachError("budget", item.name))
                continue
            self.attachments.append(item)
            self.recent_files.append(item.name)
            added.append(item)
        self.refresh_attachments()
        return added, errors

    def take_files(self, paths):
        """Files dropped on Fairy or chosen with the button: attach them and tell the user."""
        added, errors = self.add_attachments(paths)
        if errors:
            self.status.setText(self.error_text(errors[0]))
        elif added:
            self.status.setText(
                self.t("attach_secret", name=added[0].name) if added[0].secret else ""
            )
        self.island.show_attached(added, errors)
        if added:
            self.refresh_dashboard()
            self.input.setFocus()

    def ask_screen(self, checked=False):
        """Take a picture of the screen the mouse is on and attach it, ready for a question."""
        if self.worker is not None:
            return
        if len(self.attachments) >= MAX_FILES:
            self.status.setText(self.error_text(AttachError("limit", "")))
            return
        # Fairy's own windows step aside for a moment so they are not in the picture.
        hidden = [w for w in (self, self.island) if w.isVisible() and w.windowOpacity() > 0.0]
        for window in hidden:
            window.setWindowOpacity(0.0)
        QTimer.singleShot(220, lambda: self.finish_screen(hidden))

    def capture_item(self, hidden):
        """Take the picture, bring Fairy's windows back, and return it as an attachment (or None)."""
        image = screen_ask.grab()
        for window in hidden:
            window.setWindowOpacity(1.0)
        return self.screen_item(image)

    def screen_item(self, image):
        path = screen_ask.save(image) if image is not None else None
        try:
            item = replace(load(path), temp=True) if path else None
        except AttachError:
            item = None
        if item is None:
            if path:
                screen_ask.discard(path)
            return None
        self.temp_paths.add(str(path))
        return replace(item, name=self.t("screen_name", time=datetime.now().strftime("%H:%M:%S")))

    def should_look(self, prompt, plan, forced_plan) -> bool:
        """Whether the words clearly mean something on the screen, so Fairy should look by itself."""
        return bool(
            self.store.preference("screen_auto", "1") == "1"
            and self.profile.model
            and forced_plan is None
            and not self.attachments
            and not self.ask_goal
            and (plan is None or plan.action in {"screen", "maybe"})
            and (
                looking.wants_screen(prompt)
                or (
                    self.voice.pending
                    and self.voice.window_target is not None
                    and looking.wants_window_follow_up(prompt)
                )
            )
            and not remembered.command(prompt)
            and not tolerant.teach_command(prompt)
        )

    def images_sent_freely(self, profile) -> bool:
        """True when pictures (an attached image, the screen, the camera) may go to an online model without asking.
        The user chose this in Settings (on by default, because asking every time was not wanted)."""
        return profile.local or self.store.preference("image_auto", "1") == "1"

    def look_then_send(self, prompt, quick_prompt) -> bool:
        """Take a picture of the screen, then send the message with it, so Fairy can see what is meant."""
        profile = self.profile
        if not self.images_sent_freely(profile) and profile.endpoint not in self.screen_consents:
            # The picture would leave this PC: ask once per run, and send without it if refused.
            if quick_prompt is not None:
                self.island.open_chat()
            if not self.confirm(
                self.t("look_cloud_title"),
                self.t("look_cloud_body", host=urlsplit(profile.endpoint).netloc),
                self.t("allow"),
            ):
                return self.send(quick_prompt=quick_prompt, looked=True)
            self.screen_consents.add(profile.endpoint)
        self.capturing = True
        self.status.setText(self.t("look_taking"))
        hidden = [w for w in (self, self.island) if w.isVisible() and w.windowOpacity() > 0.0]
        for window in hidden:
            window.setWindowOpacity(0.0)
        QTimer.singleShot(220, lambda: self.after_look(hidden, quick_prompt))
        return True

    def after_look(self, hidden, quick_prompt) -> None:
        item = self.capture_item(hidden)
        self.capturing = False
        if item is not None:
            self.attachments.append(item)
            self.refresh_attachments()
            self.status.setText(self.t("look_done"))
        else:
            self.status.setText(self.t("screen_failed"))
        self.send(quick_prompt=quick_prompt, looked=True)

    def choose_voice_window(self, targets):
        names = [f"{i}. {item.title}" for i, item in enumerate(targets, 1)]
        dialog = QInputDialog(self)
        dialog.setWindowTitle(self.t("voice_window_title"))
        dialog.setLabelText(self.t("voice_window_choose"))
        dialog.setComboBoxItems(names)
        dialog.setOkButtonText(self.t("voice_window_pick"))
        dialog.setCancelButtonText(self.t("cancel"))
        try:
            return targets[names.index(dialog.textValue())] if dialog.exec() else None
        finally:
            dialog.deleteLater()

    def look_at_voice_window(self, prompt, quick_prompt):
        voice = self.voice
        target = voice.window_target
        if target is None:
            targets = screen_ask.window_targets()
            if not targets:
                return self.send(
                    quick_prompt=quick_prompt, looked=True, local_text=self.t("voice_window_none")
                )
            target = self.choose_voice_window(targets)
            if target is None:
                return False
        profile = self.profile
        if self.store.preference("web_mode", "auto") == "offline" and not profile.local:
            return self.send(
                quick_prompt=quick_prompt, looked=True, local_text=self.t("web_local_only")
            )
        endpoint = profile.endpoint
        if not profile.local and voice.window_endpoint != endpoint:
            if not self.confirm(
                self.t("voice_window_title"),
                self.t("voice_window_share", window=target.title, host=urlsplit(endpoint).netloc),
                self.t("allow"),
            ):
                return self.send(
                    quick_prompt=quick_prompt, looked=True, local_text=self.t("voice_window_none")
                )
        if voice.window_endpoint != endpoint or voice.window_target != target:
            voice.window_turns.clear()
        voice.window_target, voice.window_endpoint = target, endpoint
        self.capturing = True
        self.status.setText(self.t("look_taking"))
        conversation = self.conversation

        worker = self.voice_window_worker = RequestWorker(screen_ask.capture_window(target), self)
        worker.outcome.connect(
            lambda state, image: self.finish_voice_window(
                worker, state, image, target, endpoint, conversation, prompt, quick_prompt
            )
        )
        worker.finished.connect(worker.deleteLater)
        self.island.sync()
        worker.start()
        return True

    def finish_voice_window(
        self, worker, state, image, target, endpoint, conversation, prompt, quick_prompt
    ):
        if worker is not self.voice_window_worker:
            return
        self.voice_window_worker = None
        self.capturing = False
        self.island.sync()
        if worker.cancelled and not self.closing and self.conversation == conversation:
            self.status.setText(self.t("cancelled"))
            self.voice.after_phrase(spoke=False)
        current = self.prompt() if quick_prompt is None else self.island.entry.text().strip()
        if (
            self.closing
            or worker.cancelled
            or self.conversation != conversation
            or self.voice.window_target != target
            or self.profile.endpoint != endpoint
            or self.attachments
            or current != prompt.strip()
        ):
            return
        item = self.screen_item(image) if state == "complete" else None
        if item is None:
            self.voice.clear_window()
            sent = self.send(
                quick_prompt=quick_prompt, looked=True, local_text=self.t("voice_window_failed")
            )
            if sent and quick_prompt is not None:
                self.island.entry.clear()
            return
        self.attachments.append(item)
        self.refresh_attachments()
        if not self.send(quick_prompt=quick_prompt, looked=True, scoped_window=True):
            self.remove_attachment(0)
        elif quick_prompt is not None:
            self.island.entry.clear()

    DECK_BLOCK = re.compile(r"```deck\s*\n\s*\{\s*\"id\"\s*:\s*\"([0-9A-Za-z-]+)\"", re.S)

    def last_deck_id(self) -> str:
        """The newest presentation made in this chat, or ""."""
        if self.conversation is None:
            return ""
        try:
            for message in reversed(self.store.messages(self.conversation, limit=30)):
                found = self.DECK_BLOCK.search(message.content or "")
                if found and deck_store.folder(found.group(1)):
                    return found.group(1)
        except FairyError:
            pass
        return ""

    def deck_provider(self, quick_prompt):
        """The model that writes a presentation, after the cloud question for an online one (None: stop)."""
        if not self.profile.model:
            self.status.setText(self.t("unconfigured"))
            return None
        profile = Profile.checked(self.profile.provider, self.profile.endpoint, self.profile.model)
        if not profile.local and profile.endpoint not in self.deck_consents:
            if quick_prompt is not None:
                self.island.open_chat()
            host = urlsplit(profile.endpoint).netloc
            if not self.confirm(
                self.t("deck_cloud_title"), self.t("deck_cloud_body", host=host), self.t("allow")
            ):
                return None
            self.deck_consents.add(profile.endpoint)
        api = ChatProvider(profile, self.credentials.read(profile), persona=self.persona)
        api.kind = "deck"
        return api

    def deck_research(self):
        """(Research, allowed): the web research object with the user's keys, and whether the web may be used."""
        allowed = (
            self.store.preference("web_consent", "0") == "1"
            and self.store.preference("web_mode", "auto") != "offline"
        )
        keys = {
            name: token
            for name, key in KEY_PROFILES.items()
            if (token := self.credentials.read(key))
        }
        searx = self.store.preference("web_searx")
        if self.research.keys != keys or self.research.searx != searx:
            self.research = Research(keys, searx)
        return self.research, allowed

    def start_deck(self, prompt, quick_prompt, brief) -> bool:
        """Make a presentation in the background: research, plan, write each slide, build the file."""
        api = self.deck_provider(quick_prompt)
        if api is None:
            return False
        if not pick_count(prompt):
            try:
                brief = replace(
                    brief, slides=max(3, min(20, int(self.store.preference("deck_slides", "8"))))
                )
            except ValueError:
                pass
        research, allowed = self.deck_research()
        photos = self.store.preference("deck_pictures", "1") == "1"
        worker = DeckWorker(
            lambda notify: deck_agent.make_deck(
                api, brief, research, notify, web_ok=allowed, user_text=prompt, photos=photos
            ),
            self,
        )
        self.begin_deck(worker, api, prompt, quick_prompt, brief)
        return True

    def start_revision(self, prompt, quick_prompt, deck_id) -> bool:
        deck = deck_store.load(deck_id)
        api = self.deck_provider(quick_prompt) if deck is not None else None
        if deck is None or api is None:
            return False

        async def work(notify):
            return await deck_agent.revise_deck(api, deck, prompt, notify)

        worker = DeckWorker(work, self)
        self.begin_deck(worker, api, prompt, quick_prompt, None)
        return True

    def begin_deck(self, worker, api, prompt, quick_prompt, brief) -> None:
        self.capturing = True
        self.deck_worker = worker
        self.status.setText(self.t("deck_started"))
        self.island.set_state("desktop_deck_plan")
        worker.step.connect(self.deck_step)
        worker.outcome.connect(
            lambda state, result: self.deck_finished(state, result, api, quick_prompt, brief)
        )
        worker.finished.connect(worker.deleteLater)
        self.refresh_controls()
        worker.start()

    def deck_step(self, name, detail) -> None:
        if self.closing:
            return
        self.deck_progress = self.t("desktop_" + name) + (f" {detail}" if detail else "")
        self.status.setText(self.deck_progress)
        self.island.set_state("desktop_" + name)
        self.island.set_detail(detail)

    def deck_finished(self, state, result, api, quick_prompt, brief) -> None:
        self.capturing = False
        self.deck_worker = None
        self.deck_progress = ""
        try:
            self.store.record_usage(list(api.calls))
        except FairyError:
            pass
        self.refresh_controls()
        text, deck_id = "", ""
        if state == "cancelled":
            text = self.t("deck_cancelled")
        elif state == "complete" and result is not None:
            deck, notes = (result.deck, result.notes) if hasattr(result, "deck") else result
            if deck is not None:
                self.status.setText(self.t("desktop_deck_build"))
                QApplication.processEvents()
                try:
                    deck_id = deck_store.save(deck)
                except ImportError:
                    text = self.t("deck_install")
                except (OSError, ValueError, KeyError, AttributeError):
                    deck_id = ""
                if deck_id:
                    text = self.deck_message(deck, deck_id, notes, brief)
        if not text:
            text = self.t("deck_failed")
        self.send(quick_prompt=quick_prompt, looked=True, local_text=text)

    def deck_message(self, deck, deck_id, notes, brief) -> str:
        """What Fairy says when the presentation is ready: the picture of all slides, honest notes, and links."""
        t = self.t
        theme = THEMES.get(deck.theme, THEMES["clean"]).label
        lines = [
            f'```deck\n{{"id": "{deck_id}"}}\n```',
            "",
            t("deck_ready", title=deck.title, n=len(deck.slides), theme=theme),
        ]
        if brief is not None and not brief.styled:
            lines += ["", t("deck_default_style", theme=theme)]
        lines += ["", *[f"- {note}" for note in notes]] if notes else []
        if deck.sources:
            lines += ["", t("deck_sources", n=len(deck.sources))]
        lines += [
            "",
            f"[{t('deck_open')}](fairy-deck:open:{deck_id}) · [{t('deck_save')}](fairy-deck:save:{deck_id}) · [{t('deck_folder')}](fairy-deck:folder:{deck_id})",
            "",
            t("deck_edit_hint"),
        ]
        return "\n".join(lines)

    def deck_action(self, link: str) -> None:
        """A link under a presentation was clicked: open it, save it where the user chooses, or show its folder."""
        parts = link.split(":", 2)
        if len(parts) != 3 or parts[0] != "fairy-deck":
            return
        _, action, deck_id = parts
        path = deck_store.pptx_path(deck_id)
        if path is None:
            self.status.setText(self.t("deck_missing"))
            return
        if action == "open":
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                self.status.setText(self.t("deck_no_viewer"))
        elif action == "folder":
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))
        elif action == "save":
            deck = deck_store.load(deck_id)
            name = (
                re.sub(r'[\\/:*?"<>|]+', " ", deck.title if deck else "presentation").strip()[:60]
                or "presentation"
            )
            start = self.store.preference("deck_folder", "") or str(Path.home() / "Documents")
            target, _ = QFileDialog.getSaveFileName(
                self,
                self.t("deck_save_title"),
                str(Path(start) / f"{name}.pptx"),
                "PowerPoint (*.pptx)",
            )
            if not target:
                return
            target = target if target.lower().endswith(".pptx") else target + ".pptx"
            try:
                shutil.copyfile(path, target)
            except OSError:
                self.status.setText(self.t("deck_save_failed"))
                return
            self.store.set_preference("deck_folder", str(Path(target).parent))
            self.status.setText(self.t("deck_saved", path=target))

    CODE_REQUEST = re.compile(
        r"^\s*(?:เขียนโค้ด|โค้ด|โคด|coding|code)\s*[:：]\s*(?P<task>.+)$", re.I | re.S
    )
    UNDO_REQUEST = re.compile(
        r"^(?:ย้อนกลับ|ยกเลิกการแก้(?:ล่าสุด)?|undo(?: the last change)?)[.!]?$", re.I
    )

    def coding_request(self, prompt):
        """("task", text) or ("undo", "") when the message starts with "โค้ด:" or "code:", else None."""
        found = self.CODE_REQUEST.match(tolerant.clean(prompt)) if prompt else None
        if not found:
            return None
        task = found.group("task").strip()
        return ("undo", "") if self.UNDO_REQUEST.match(task) else ("task", task)

    def choose_code_folder(self):
        """The project folder for coding: the saved one, or ask the user to pick one."""
        saved = self.store.preference("code_root")
        if saved and Path(saved).is_dir():
            return saved
        folder = QFileDialog.getExistingDirectory(
            self, self.t("code_pick_folder"), str(Path.home())
        )
        if not folder:
            return ""
        self.store.set_preference("code_root", folder)
        return folder

    def home_query(self, kind):
        try:
            enabled = self.store.preference("home_enabled", "0") == "1"
            origin = home_iot.endpoint(self.store.preference("home_endpoint")) if enabled else ""
            device = home_iot.entity(kind, self.store.preference(f"home_{kind}_entity"))
            token = self.credentials.read(home_iot.token_slot(origin)) if origin and device else ""
        except (FairyError, ValueError):
            origin, device, token = "", "", ""
        return home_iot.Query(
            kind, origin, device, token, self.store.preference("web_mode") == "offline"
        )

    def model_free_prompt(self, prompt):
        if not prompt.strip():
            return False
        aliases = self.taught_aliases()
        command_prompt = taught_phrase(prompt, aliases) if not asking.decision(prompt) else prompt
        return bool(
            tolerant.teach_command(prompt)
            or home_iot.request(command_prompt)
            or self.project_request(command_prompt)
            or routing.hand_command(command_prompt)
            or command_prompt != prompt
            and routing.camera_intent(command_prompt)
            or desktop_command(
                command_prompt, aliases=aliases if command_prompt == prompt else None
            )
        )

    def taught_aliases(self):
        return tolerant.aliases_by_phrase(
            (heard, meant) for _, heard, meant, _ in self.store.aliases()
        )

    def project_request(self, prompt):
        saved = self.store.preference("code_root")
        previous = getattr(self, "last_project_check", None)
        package = previous[2] if previous and previous[:2] == (self.conversation, saved) else ""
        return project_tasks.request(prompt, previous=package)

    def prepare_project_task(self, request, quick_prompt):
        action, value = request
        folder = (
            self.choose_code_folder()
            if action in {"check", "open_check"}
            else self.store.preference("code_root")
        )
        if not folder:
            return None, self.t("code_no_folder"), ()
        try:
            root = Path(folder).resolve(strict=True)
        except (OSError, RuntimeError):
            return None, self.t("code_no_folder"), ()
        if not root.is_dir():
            return None, self.t("code_no_folder"), ()
        key = os.path.normcase(str(root))
        if action == "note":
            if len(value) > 8000:
                return None, self.t("limit"), ()
            self.store.set_project_note(key, value)
            return None, self.t("project_note_saved" if value else "project_note_cleared"), ()
        if action == "recall":
            report, sources, checked, note = self.store.project_task(key)
            lines = [self.t("project_recap_title", folder=root.name)]
            if report:
                lines.append(self.t("project_recap_check", date=checked) + "\n\n" + report)
            lines.append(
                self.t("project_recap_note", note=note) if note else self.t("project_no_note")
            )
            return None, "\n\n".join(lines), sources
        opened = None
        if action == "open_check":
            can_open = (
                self.store.preference("desktop_launch") == "1"
                or self.store.preference("desktop_control") == "1"
                or self.confirm(
                    self.t("desktop_launch_title"),
                    self.t("desktop_launch_allow", app=root.name),
                    self.t("allow"),
                )
            )
            if can_open:
                opened = QDesktopServices.openUrl(QUrl.fromLocalFile(str(root)))
        mode = self.store.preference("web_mode", "auto")
        allow_web = mode != "offline" and self.store.preference("web_consent", "0") == "1"
        if mode != "offline" and not allow_web:
            if quick_prompt is not None:
                self.island.open_chat()
            allow_web = self.confirm(
                self.t("project_web_title"),
                self.t("project_web_body", package=value),
                self.t("allow"),
            )
        budget = max(5, min(30, int(self.store.preference("web_budget", "16"))))
        return (root, key, value, allow_web, budget, self.t, opened, folder), None, ()

    @staticmethod
    def code_data_dir():
        """Where the old copies of files changed in the coding mode are kept, for undo."""
        if paths.portable_root():
            return paths.data_dir() / "code"
        base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
        return Path(base) / "code"

    def workspace_for(self, folder):
        if self.code_workspace is None or str(self.code_workspace.root) != str(
            Path(folder).resolve()
        ):
            self.code_workspace = Workspace(folder, self.code_data_dir())
        return self.code_workspace

    def undo_reply(self):
        folder = self.store.preference("code_root")
        if self.code_workspace is None or not folder:
            return self.t("code_nothing_to_undo")
        try:
            path = self.code_workspace.undo()
        except WorkspaceError as error:
            changed = error.code == "changed"
            return self.t("code_undo_changed" if changed else "code_nothing_to_undo", path=error.detail)
        return self.t("code_undone", path=path)

    def show_approval(self, kind, title, detail, warn):
        if kind == "project":
            worker = self.worker
            if worker is None or worker.cancelled:
                return
            dialog = self.approval_dialog = Approval(self, kind, title, detail, warn)
            dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            dialog.finished.connect(
                lambda result: worker.answer_approval(result == QDialog.DialogCode.Accepted)
            )
            dialog.finished.connect(lambda _: setattr(self, "approval_dialog", None))
            worker.finished.connect(dialog.reject)
            dialog.show()
            return
        """The coding agent wants to change a file or run a command: show it and wait for the answer."""
        dialog = self.approval_dialog = Approval(self, kind, title, detail, warn)
        allowed = dialog.exec() == QDialog.DialogCode.Accepted
        self.approval_dialog = None
        dialog.deleteLater()
        if self.worker is not None:
            self.worker.answer_approval(allowed)

    def should_translate(self, prompt, forced_plan):
        """The language to translate the screen into, when the words ask for the whole page or screen."""
        if (
            self.store.preference("screen_translate", "1") != "1"
            or not self.profile.model
            or forced_plan is not None
            or self.attachments
            or self.ask_goal
        ):
            return None
        return translating.wants_translation(prompt)

    def start_translation(self, prompt, quick_prompt, target) -> bool:
        """Take a picture of the screen, read and translate its text, and draw the result over it."""
        profile = self.profile
        if not profile.local and profile.endpoint not in self.screen_consents:
            # The text on the screen would go to the model, and so off this PC: ask once per run.
            if quick_prompt is not None:
                self.island.open_chat()
            if not self.confirm(
                self.t("translate_cloud_title"),
                self.t("translate_cloud_body", host=urlsplit(profile.endpoint).netloc),
                self.t("allow"),
            ):
                return self.send(
                    quick_prompt=quick_prompt, looked=True, local_text=self.t("translate_refused")
                )
            self.screen_consents.add(profile.endpoint)
        self.capturing = True
        self.close_translation()
        self.status.setText(self.t("translate_reading"))
        hidden = [w for w in (self, self.island) if w.isVisible() and w.windowOpacity() > 0.0]
        for window in hidden:
            window.setWindowOpacity(0.0)
        QTimer.singleShot(
            220, lambda: self.after_translate_capture(hidden, prompt, quick_prompt, target)
        )
        return True

    def after_translate_capture(self, hidden, prompt, quick_prompt, target) -> None:
        screen = screen_ask.screen_under_cursor()
        image = screen_ask.grab(screen)
        for window in hidden:
            window.setWindowOpacity(1.0)
        if image is None:
            self.finish_translation(prompt, quick_prompt, self.t("screen_failed"))
            return
        profile = Profile.checked(self.profile.provider, self.profile.endpoint, self.profile.model)
        api = ChatProvider(profile, self.credentials.read(profile))
        api.kind = "translate"

        async def work():
            try:
                return "ok", await screen_translate.run(api, image, target)
            except screen_translate.TranslateError as error:
                return "fail", error.code

        worker = RequestWorker(work(), self)
        worker.outcome.connect(
            lambda state, result: self.translation_done(
                state, result, api, image, screen, prompt, quick_prompt, target
            )
        )
        worker.finished.connect(worker.deleteLater)
        self.translate_worker = worker
        worker.start()

    def translation_done(self, state, result, api, image, screen, prompt, quick_prompt, target):
        try:
            self.store.record_usage(list(api.calls))
        except FairyError:
            pass
        if state != "complete":
            text = self.t("translate_model")
        elif result[0] == "fail":
            text = self.t("translate_" + result[1])
        else:
            lines, translated = result[1]
            pairs = [(line, said) for line, said in zip(lines, translated, strict=True) if said]
            if not pairs:
                text = self.t("translate_model")
            else:
                scale = image.width() / max(1, screen.geometry().width())
                boxes = translate_overlay.boxes_for(image, pairs, scale)
                self.translation = translate_overlay.Translation(
                    screen.geometry(), boxes, self.colors, self.t
                )
                self.translation.finished = lambda: setattr(self, "translation", None)
                self.translation.show()
                text = translating.done_text(self.t, len(pairs), target)
                if len(pairs) < len(lines):
                    text += " " + self.t("translate_partial", n=len(pairs), m=len(lines))
        self.finish_translation(prompt, quick_prompt, text)

    def finish_translation(self, prompt, quick_prompt, text) -> None:
        """Put the request and what Fairy did in the chat, like any other turn."""
        self.capturing = False
        self.send(quick_prompt=quick_prompt, looked=True, local_text=text)

    def start_ar(self, quick_prompt, query) -> bool:
        """Find `query` in the top window of another program and draw a ring over it. Asks once before the first use."""
        if self.store.preference("ar_screen_on", "0") != "1":
            if quick_prompt is not None:
                self.island.open_chat()
            if not self.confirm(self.t("ar_ask_title"), self.t("ar_ask_body"), self.t("ar_allow")):
                return self.send(
                    quick_prompt=quick_prompt, looked=True, local_text=self.t("ar_refused")
                )
            self.store.set_preference("ar_screen_on", "1")
        self.clear_ar()
        window, why = ar_screen.top_window(screen_ask.window_targets())
        if window is None:
            return self.send(
                quick_prompt=quick_prompt,
                looked=True,
                local_text=self.t("ar_secret" if why == "secret" else "ar_no_window"),
            )
        self.capturing = True
        self.status.setText(self.t("translate_reading"))
        self.run_ar(
            quick_prompt, query, window.title, lambda: ar_screen.scan_window(window.handle), None
        )
        return True

    def run_ar(self, quick_prompt, query, title, scan, ocr) -> None:
        worker = ar_screen.ArWorker(query, scan, ocr, self)
        worker.done.connect(
            lambda found, why: self.ar_found(
                quick_prompt, query, title, found, why, ocr is not None
            )
        )
        worker.finished.connect(worker.deleteLater)
        self.ar_worker = worker
        worker.start()

    def ar_found(self, quick_prompt, query, title, found, why, read_text) -> None:
        if self.closing:
            return
        if not found and not read_text and screen_ocr.available_languages():
            # No control has that name: the words may be text inside a picture or a page, so read the screen.
            hidden = [w for w in (self, self.island) if w.isVisible() and w.windowOpacity() > 0.0]
            for window in hidden:
                window.setWindowOpacity(0.0)
            QTimer.singleShot(220, lambda: self.ar_read_screen(hidden, quick_prompt, query, title))
            return
        self.capturing = False
        if not found:
            text = self.t("ar_none", what=query, title=title)
        else:
            text = self.draw_ar(found, query)
        self.send(quick_prompt=quick_prompt, looked=True, local_text=text)

    def ar_read_screen(self, hidden, quick_prompt, query, title) -> None:
        screen = screen_ask.screen_under_cursor()
        image = screen_ask.grab(screen)
        for window in hidden:
            window.setWindowOpacity(1.0)
        if image is None:
            return self.ar_found(quick_prompt, query, title, [], "x", True)
        scale = screen.geometry().width() / max(1, image.width())
        origin = (screen.geometry().x(), screen.geometry().y())
        language = ar_screen.ocr_language(query, screen_ocr.available_languages())

        async def read():
            return ar_screen.ocr_targets(
                await screen_ocr.read_lines(image, language), scale, origin
            )

        self.run_ar(quick_prompt, query, title, list, read)

    def draw_ar(self, found, query) -> str:
        """Rings over what was found (UI Automation ones come in physical pixels); the text to say about it."""
        found = [
            t
            for t in ar_screen.to_logical(
                [t for t in found if t.source == "ui"], physical_to_logical
            )
        ] + [t for t in found if t.source != "ui"]
        motion = self.motion_enabled
        for screen in QApplication.screens():
            here = [
                t
                for t in found
                if screen.geometry().contains(int(t.x + t.w / 2), int(t.y + t.h / 2))
            ]
            if here:
                overlay = ar_screen.Overlay(screen.geometry(), here, motion=motion)
                overlay.destroyed.connect(
                    lambda *_, o=overlay: (
                        self.ar_overlays.remove(o) if o in self.ar_overlays else None
                    )
                )
                self.ar_overlays.append(overlay)
                overlay.show()
        if not self.ar_overlays:
            return self.t("ar_none", what=query, title="")
        if len(found) == 1:
            return self.t("ar_found", what=found[0].name, n=ar_screen.SECONDS)
        return self.t("ar_found_many", what=query, count=len(found))

    def open_ar_view(self, query: str = "") -> None:
        """The AR window over the live camera; `query` is pointed at once when the camera is already on."""
        if getattr(self, "ar_view", None) is None or not self.ar_view.isVisible():
            self.ar_view = ArView(self)
            self.ar_view.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            self.ar_view.destroyed.connect(lambda *_: setattr(self, "ar_view", None))
        self.ar_view.show()
        self.ar_view.raise_()
        self.ar_view.search.setText(query)
        if query:
            self.ar_view.point(query)
        else:
            self.ar_view.refresh()

    def open_holo(self) -> bool:
        """The full-screen hologram over the camera; False when the camera could not be opened."""
        if self.holo is not None:
            self.holo.close()
        view = HoloView(self)
        view.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        view.destroyed.connect(lambda *_: setattr(self, "holo", None))
        self.holo = view
        if not view.start():
            view.release()
            view.deleteLater()
            self.holo = None
            return False
        return True

    def clear_ar(self) -> None:
        for overlay in list(self.ar_overlays):
            overlay.close()
        self.ar_overlays.clear()

    def close_translation(self) -> None:
        if self.translation is not None:
            self.translation.close()

    def finish_screen(self, hidden):
        item = self.capture_item(hidden)
        if item is None:
            self.status.setText(self.t("screen_failed"))
            return
        self.attachments.append(item)
        self.refresh_attachments()
        self.status.setText(self.t("screen_ready"))
        if self.island_toggle.isChecked():
            self.focus_island()
        else:
            self.show()
            self.raise_()
            self.activateWindow()
            self.input.setFocus()

    def drop_temp_files(self):
        """Delete screen pictures that no chip and no running request still needs."""
        keep = {item.path for item in self.attachments if item.temp}
        if self.worker is not None:
            keep |= {item.path for item in self.worker.files.images} if self.worker.files else set()
        for path in list(self.temp_paths - keep):
            screen_ask.discard(path)
            self.temp_paths.discard(path)

    def remove_attachment(self, index):
        if 0 <= index < len(self.attachments):
            del self.attachments[index]
            self.drop_temp_files()
            self.refresh_attachments()

    def refresh_attachments(self):
        """One chip per attached file, above the message box; click one to take it off."""
        bar = self.attached_bar
        layout = bar.layout()
        while layout.count():
            item = layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        for index, item in enumerate(self.attachments):
            chip = button(f"{chip_text(item)}  ×", quick=True)
            chip.setProperty("warn", item.secret)
            chip.setToolTip(self.t("attach_remove", name=item.name))
            chip.setAccessibleName(self.t("attach_remove", name=item.name))
            chip.clicked.connect(lambda _=False, i=index: self.remove_attachment(i))
            previews.decorate(chip, item)
            layout.addWidget(chip)
        layout.addStretch()
        bar.setVisible(bool(self.attachments))
        self.refresh_controls()
        self.island.sync_files()

    def remember_pictures(self, conversation, prompt, attachments) -> None:
        """Keep small copies of the pictures sent with a message, to show under it while Fairy runs.

        They are never saved: after a restart the message shows only the file names.
        """
        if pictures := previews.taken(attachments):
            self.sent_pictures[(conversation, prompt)] = pictures
            while len(self.sent_pictures) > 40:
                self.sent_pictures.pop(next(iter(self.sent_pictures)))

    def attachment_text(self):
        return "".join(item.block for item in self.attachments)

    def droppable(self, mime):
        return mime.hasUrls() and any(url.isLocalFile() for url in mime.urls())

    def dragEnterEvent(self, event):
        if self.droppable(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if self.droppable(event.mimeData()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        if self.droppable(event.mimeData()):
            event.acceptProposedAction()
            self.take_files(
                [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
            )

    def refresh_language(self) -> None:
        for item, key in (
            (self.heading, "chat"),
            (self.welcome, "welcome"),
            (self.intro, "intro"),
            (self.hint, "shortcut"),
            (self.submit, "send"),
            (self.stop, "stop"),
            (self.local_button, "local_button"),
        ):
            item.setText(self.t(key))
        self.label_sections()
        self.history.setText(self.t("history").upper())
        for route, key in (
            ("home", "home"),
            ("chat", "chat"),
            ("desktop", "nav_desktop"),
            ("web", "nav_web"),
            ("voice", "nav_voice"),
            ("models", "nav_models"),
            ("hardware", "hardware"),
            ("memory", "nav_memory"),
            ("code", "nav_code"),
            ("usage", "nav_usage"),
            ("bench", "nav_bench"),
            ("vision", "nav_vision"),
            ("teach", "nav_teach"),
            ("minecraft", "nav_minecraft"),
            ("activity", "nav_activity"),
            ("toolcheck", "nav_toolcheck"),
        ):
            self.nav[route].set_label(self.t(key))
        NavButton.current_hint = self.t("current_place")
        self.island_toggle.set_label("Fairy Island")
        self.settings.set_label(self.t("settings"))
        self.voice.sync()
        self.attach.setToolTip(self.t("attach"))
        self.attach.setAccessibleName(self.t("attach"))
        tip = self.t(
            "screen_ask_tip",
            combo=hotkey_label(self.screen_spec) if self.screen_spec != "off" else "—",
        )
        self.screen_btn.setToolTip(tip)
        self.screen_btn.setAccessibleName(tip)
        self.show_effort()
        title = self.persona.title(self.t.language)
        self.greeting.setText(self.t("greeting", title=f" {title}" if title else ""))
        self.nav["home"].setChecked(self.stack.currentIndex() == 0)
        self.nav["chat"].setChecked(self.stack.currentIndex() == 1)
        self.nav["usage"].setChecked(self.stack.currentIndex() == 2)
        self.nav["memory"].setChecked(self.stack.currentIndex() == 3)
        self.nav["code"].setChecked(self.stack.currentIndex() == 4)
        self.nav["bench"].setChecked(self.stack.currentIndex() == 5)
        self.nav["vision"].setChecked(self.stack.currentIndex() == 6)
        self.nav["teach"].setChecked(self.stack.currentIndex() == 7)
        self.nav["minecraft"].setChecked(self.stack.currentIndex() == 8)
        self.usage_page.retranslate()
        self.memory_page.retranslate()
        self.code_page.restyle()
        self.bench_page.restyle()
        self.vision_page.restyle()
        self.teach_page.restyle()
        self.minecraft_page.restyle()
        self.code_page.retranslate()
        self.bench_page.retranslate()
        self.vision_page.retranslate()
        self.refresh_dashboard()
        if self.stack.currentIndex() == 0:
            self.heading.setText(self.t("home"))
        elif self.stack.currentIndex() == 2:
            self.heading.setText(self.t("nav_usage"))
        elif self.stack.currentIndex() == 3:
            self.heading.setText(self.t("nav_memory"))
        elif self.stack.currentIndex() == 4:
            self.heading.setText(self.t("nav_code"))
        elif self.stack.currentIndex() == 5:
            self.heading.setText(self.t("nav_bench"))
        elif self.stack.currentIndex() == 6:
            self.heading.setText(self.t("vision_heading"))
        elif self.stack.currentIndex() == 7:
            self.teach_page.refresh()
            self.heading.setText(self.t("nav_teach"))
        elif self.stack.currentIndex() == 8:
            self.minecraft_page.refresh()
            self.heading.setText("Minecraft")
        self.hero.eye.schedule()
        self.island.eye.schedule()
        self.island.sync()
        self.island_toggle.setToolTip(self.t("toggle_island"))
        self.island_toggle.setAccessibleName(self.t("toggle_island"))
        self.new.setText("" if self.sidebar_narrow else "  " + self.t("new"))
        self.remove.setText("" if self.sidebar_narrow else " " + self.t("delete"))
        self.remove.setAccessibleName(self.t("delete"))
        self.new.setAccessibleName(self.t("new"))
        self.search.setPlaceholderText(self.t("search"))
        self.search.setAccessibleName(self.t("search"))
        self.conversations.setAccessibleName(self.t("history"))
        self.scroll.setAccessibleName(self.t("chat"))
        self.input.setPlaceholderText(self.t("prompt"))
        self.input.setAccessibleName(self.t("prompt"))
        for item, key in self.chrome:
            name = "close_hide" if key == "close" else key
            item.setToolTip(self.t(name))
            item.setAccessibleName(self.t(name))
        for key, item in self.suggestions.items():
            item.setText(" " + self.t(key))
            item.setAccessibleName(self.t(key))
        self.more_chip.setText(self.t("home_more"))
        self.more_chip.setAccessibleName(self.t("home_more"))
        self.detail_fold.rename(self.t("home_status"))
        self.refresh_icons()
        self.mode.setText(self.t("local" if self.profile.local else "cloud"))
        self.mode.setVisible(bool(self.profile.endpoint))
        model = self.profile.model
        self.model.setText((model[:34] + "…") if len(model) > 35 else model or self.t("connect"))
        self.model.setAccessibleName(f"{self.t('model')}: {model or self.t('unconfigured')}")
        self.model.setToolTip(f"{self.profile.provider}  ·  {model or self.t('unconfigured')}")

    def show_effort(self) -> None:
        level = self.store.preference("think_effort", "")
        self.effort_btn.setText(self.t("effort_button", level=self.t(f"effort_{level or 'auto'}")))
        self.effort_btn.setToolTip(self.t("effort_tip"))

    def effort_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.addAction(self.t("effort_tip")).setEnabled(False)
        menu.addSeparator()
        chosen = self.store.preference("think_effort", "")
        for level in ("", *EFFORTS):
            item = menu.addAction(self.t(f"effort_{level or 'auto'}"))
            item.setCheckable(True)
            item.setChecked(level == chosen)
            item.setData(level)
            item.triggered.connect(lambda _=False, value=level: self.set_effort(value))
        return menu

    def choose_effort(self) -> None:
        menu = self.effort_menu()
        above = QPoint(0, menu.sizeHint().height())  # The button sits at the foot of the window
        menu.exec(self.effort_btn.mapToGlobal(QPoint(0, 0)) - above)
        menu.deleteLater()

    def set_effort(self, level: str) -> None:
        self.store.set_preference("think_effort", level)
        self.show_effort()

    def refresh_controls(self) -> None:
        busy = self.worker is not None or self.deck_worker is not None
        for widget in (self.new, self.conversations, self.search, self.settings, self.model):
            widget.setEnabled(not busy)
        self.talk.setEnabled(not busy or bool(self.worker and self.voice.voice_turn))
        self.remove.setVisible(self.conversation is not None)
        self.remove.setEnabled(not busy)
        self.stop.setVisible(busy)
        self.local_button.setVisible(not self.profile.model or self.local_failed)
        self.local_button.setEnabled(not busy)
        desktop = self.worker is not None and self.worker.desktop is not None
        self.pause.setVisible(desktop)
        self.pause.setText(
            self.t("desktop_resume" if desktop and self.worker.desktop_paused else "desktop_pause")
        )
        stop = (
            "desktop_stop"
            if self.worker and self.worker.desktop
            else "web_stop"
            if self.research_state
            else "stop"
        )
        self.stop.setText(self.t(stop))
        self.submit.setVisible(not busy)
        self.submit.setText(
            self.t(
                "send" if self.profile.model or self.model_free_prompt(self.prompt()) else "connect"
            )
        )
        self.submit.setEnabled(
            not busy and (not self.profile.model or bool(self.prompt()) or bool(self.attachments))
        )
        self.island.sync()

    def refresh_history(self) -> None:
        try:
            records = self.store.conversations(self.search.text().strip())
        except FairyError as error:
            self.say_error(error)
            return
        blocked = self.conversations.blockSignals(True)
        try:
            self.conversations.clear()
            for conversation in records:
                item = QListWidgetItem(conversation.title)
                item.setToolTip(conversation.title)
                item.setData(Qt.ItemDataRole.UserRole, conversation.id)
                self.conversations.addItem(item)
                if self.conversation == conversation.id:
                    self.conversations.setCurrentItem(item)
        finally:
            self.conversations.blockSignals(blocked)

    def clear_chat_followups(self) -> None:
        self.voice.change_chat()
        self.ask_goal = self.ask_context = self.code_goal = self.deck_goal = ""
        self.guessed = None
        self.island.clear_question()

    def select_chat(self, item: QListWidgetItem | None, previous=None) -> None:
        if item is not None and self.worker is None:
            selected = item.data(Qt.ItemDataRole.UserRole)
            if selected != self.conversation:
                self.clear_chat_followups()
                self.conversation = selected
            self.status.clear()
            self.render_chat()
            self.refresh_controls()

    def new_chat(self) -> None:
        if self.worker is not None:
            return
        self.clear_chat_followups()
        self.conversation = None
        self.input.clear()
        self.status.clear()
        self.refresh_history()
        self.render_chat()
        self.refresh_controls()
        self.refresh_dashboard()
        self.input.setFocus()

    def delete_chat(self) -> None:
        if self.worker is not None or self.conversation is None:
            return
        if not self.confirm(self.t("delete"), self.t("delete_question"), self.t("delete")):
            return
        try:
            self.store.delete(self.conversation)
        except FairyError as error:
            self.say_error(error)
            return
        self.new_chat()

    def fit_reading_column(self, width: int) -> None:
        """On a wide window the messages and the message box share one centred column of READING_WIDTH."""
        if not hasattr(self, "feed"):
            return
        self.reading_room = width
        column = round(READING_WIDTH * max(1.0, getattr(self, "text_scale", 1.0)))
        side = max(0, (width - column) // 2)
        self.feed.setContentsMargins(max(4, side), 12, max(14, side), 12)
        # Only the chat narrows the message box; the home page's cards above it use the full width.
        chatting = self.stack.currentIndex() == 1
        self.composer_row.layout().setContentsMargins(
            *((side, 0, side, 0) if chatting else (0, 0, 0, 0))
        )

    def render_chat(self) -> None:
        while self.feed.count() > 1:
            old = self.feed.takeAt(0).widget()
            old.hide()  # Hidden now; deleted later. Otherwise it can show under the new messages for a frame.
            old.deleteLater()
        self.last_feed_stop = self.scroll
        self.heading.setText(self.t("chat"))
        self.switch_page(int(self.conversation is not None))
        try:
            messages = self.store.messages(self.conversation)
            after_question = False
            for index, message in enumerate(messages):
                question = None
                if message.role == "assistant" and message.status == "complete":
                    found = asking.parse(message.content)
                    # Only the newest reply can still be answered, and never one right after an answer.
                    if found and index == len(messages) - 1 and not after_question:
                        question = found
                    after_question = found is not None
                self.add_message(message, question=question)
        except FairyError as error:
            self.say_error(error)
        self.scroll_to_end()

    def add_message(self, message: Message, *, animate=False, question=None) -> RenderedMessage:
        assistant = message.role == "assistant"
        row = QWidget()
        row.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(10)
        bubble = QWidget()
        bubble.setObjectName("assistantBubble" if assistant else "userBubble")
        bubble.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        bubble.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        layout = QVBoxLayout(bubble)
        layout.setContentsMargins(16, 10, 12, 12)
        layout.setSpacing(4)
        header = label(
            "Fairy" if assistant else self.t("you"), sender=assistant, muted=not assistant
        )
        header.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        controls = QHBoxLayout()
        controls.setSpacing(4)
        controls.addWidget(header, 1)
        copy = button("", iconButton=True)
        copy.setFixedSize(28, 28)
        copy.setIconSize(QSize(15, 15))
        copy.setIcon(icon("copy", self.colors.muted, 15, self.devicePixelRatioF()))
        owner = self.t("owner_fairy" if assistant else "owner_you")
        copy.setToolTip(self.t("copy"))
        copy.setAccessibleName(self.t("copy_from", owner=owner))
        controls.addWidget(copy)
        layout.addLayout(controls)
        text = RenderedMessage()
        text.setAccessibleName(self.t("message_from", owner=owner))
        copy.clicked.connect(lambda: QApplication.clipboard().setText(text.copy_text()))
        layout.addWidget(text)
        if not assistant and (
            pictures := self.sent_pictures.get((self.conversation, message.content))
        ):
            layout.addWidget(previews.row(pictures))
        if assistant:
            avatar = eye_avatar(30, self.devicePixelRatioF())
            line.addWidget(avatar, 0, Qt.AlignmentFlag.AlignTop)
            line.addWidget(bubble, 1)
        else:
            line.addStretch(1)
            line.addWidget(bubble, 4)
        self.feed.insertWidget(self.feed.count() - 1, row)
        # Keep each message's copy button and text between the feed and the composer.
        QWidget.setTabOrder(self.last_feed_stop, copy)
        QWidget.setTabOrder(copy, text)
        QWidget.setTabOrder(text, self.input)
        self.last_feed_stop = text
        content = message.content
        if message.status in {"cancelled", "error", "interrupted"}:
            content += ("\n\n" if content else "") + self.t(message.status)
        if assistant and message.status == "complete" and (found := asking.parse(content)):
            content = asking.as_text(found) if question is None else self.question_text(found)
        text.display(
            content,
            markdown=assistant
            and message.status
            in {
                "complete",
                remembered.LOCAL_RECALL,
                home_iot.LOCAL_STATUS,
                project_tasks.LOCAL_STATUS,
                screen_ask.LOCAL_STATUS,
                GAME_STATUS,
            },
        )
        append_sources(
            text,
            message.sources
            if message.status == project_tasks.LOCAL_STATUS
            else self.visible_sources(message.sources),
            self.t,
        )
        text.ask_bar = ask_bar = QWidget()
        ask_bar.setProperty("askBar", True)
        FlowLayout(ask_bar, spacing=6).setContentsMargins(
            0, 4, 0, 0
        )  # Wraps, so no button runs off the window
        ask_bar.setVisible(False)
        layout.addWidget(ask_bar)
        if question is not None:
            self.show_question(text, question)
        text.draft_bar = draft_bar = QWidget()
        FlowLayout(draft_bar, spacing=6).setContentsMargins(
            0, 4, 0, 0
        )  # Wraps, so no button runs off the window
        draft_bar.setVisible(False)
        layout.addWidget(draft_bar)
        if assistant and message.status == "complete":
            self.show_draft(text, message.content)
        text.usage_line = usage_line = label("", muted=True, usageLine=True)
        usage_line.setVisible(False)
        layout.addWidget(usage_line)
        text.memory_line = memory_line = label("", muted=True, usageLine=True)
        memory_line.setVisible(False)
        layout.addWidget(memory_line)
        if assistant and message.usage:
            self.show_usage_line(text, message.usage)
        if animate:
            row.show()
            reveal_label(header, self.motion_enabled)
        return text

    @staticmethod
    def question_text(question) -> str:
        """The question as shown above its buttons: the text, then anything Fairy added."""
        return question.text + (f"\n\n{question.note}" if question.note else "")

    def show_question(self, text, question) -> None:
        """Buttons for the likely answers under a question; a click sends that answer."""
        bar = text.ask_bar
        layout = bar.layout()
        while layout.count():
            widget = layout.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        for option in question.options:
            chip = button(option if len(option) <= 40 else option[:38] + "…", quick=True, ask=True)
            chip.setToolTip(option)
            chip.clicked.connect(lambda _=False, answer=option: self.answer_question(answer))
            layout.addWidget(chip)
        layout.addWidget(label(self.t("ask_hint"), usageLine=True))
        bar.setVisible(True)

    def answer_question(self, answer) -> None:
        """A button was pressed: send that answer as the user's next message."""
        if self.worker is not None or not answer:
            return
        for bar in self.findChildren(QWidget):
            if bar.property("askBar"):
                bar.setVisible(False)
        self.island.clear_question()
        plan = None
        if self.code_goal and not asking.decision(answer):
            task = f"{self.code_goal}\nUser's answer to your question: {answer}"
            self.send(quick_prompt=answer, code_task=task)
            return
        if (
            self.ask_goal
            and not asking.decision(answer)
            and self.store.preference("desktop_control") == "1"
        ):
            # The question came from a screen task: the answer carries on with that same task.
            plan = Command("agent", continuity.resume(self.ask_goal, answer))
        self.send(quick_prompt=answer, forced_plan=plan)

    def latest_question(self):
        messages = self.store.messages(self.conversation, limit=1)
        if messages and messages[-1].role == "assistant" and messages[-1].status == "complete":
            return asking.parse(messages[-1].content)
        return None

    def visible_sources(self, sources):
        """The sources to list under an answer: none unless the user asked to see them.

        They are always kept with the saved answer; only listing them is a setting.
        """
        return sources if self.store.preference("show_sources", "0") == "1" else ()

    def show_escalation(self, text, content, state, usage) -> None:
        """Under a weak reply from a local model: one click to try a stronger cloud model. Never switches by itself."""
        bar = getattr(text, "draft_bar", None)
        if (
            bar is None
            or not self.profile.local
            or self.store.preference("escalate_hint", "1") != "1"
            or self.worker.desktop
            or not bar.isHidden()
        ):
            return
        _, tokens_out, seconds, _ = usage or (0, 0, 0.0, False)
        if escalate.weak(content, state, seconds, tokens_out, True) is None:
            return
        profiles = [self.store.profile(provider) for provider in CLOUD_PROVIDERS]

        def has_key(profile):
            try:
                return bool(self.credentials.read(profile))
            except FairyError:
                return False

        found = escalate.target(profiles, self.profile, has_key)
        if found is None:
            return
        chip = button(self.t("escalate_try", model=found.model or found.provider.value), quick=True)
        chip.clicked.connect(lambda: self.escalate(found))
        bar.layout().addWidget(chip)
        bar.setVisible(True)

    def escalate(self, profile) -> None:
        """Ask the same question again on the stronger profile; the ordinary cloud-consent dialog still decides."""
        asked = next(
            (
                m.content
                for m in reversed(self.store.messages(self.conversation, limit=6))
                if m.role == "user"
            ),
            "",
        )
        if not asked or self.worker is not None:
            return
        self.escalate_to = profile
        self.input.setPlainText(asked)
        self.send()

    def show_draft(self, text, content) -> None:
        """Under a reply that holds a ```draft block: copy it, open it in the mail program, or edit it. Never sends."""
        bar = getattr(text, "draft_bar", None)
        found = drafts.parse(content)
        if bar is None or found is None:
            return
        layout = bar.layout()
        while layout.count():
            widget = layout.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        user_text = " ".join(
            m.content for m in self.store.messages(self.conversation, limit=6) if m.role == "user"
        )
        for warning in drafts.warnings(found, user_text):
            note = label(self.t("draft_warn_" + warning), usageLine=True)
            note.setStyleSheet(f"color: {self.colors.danger};")
            layout.addWidget(note)
        copy = button(self.t("draft_copy"), quick=True)
        copy.clicked.connect(lambda: QApplication.clipboard().setText(found.body))
        mail = button(self.t("draft_open"), quick=True)
        mail.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(drafts.mailto(found))))
        edit = button(self.t("draft_edit"), quick=True)
        edit.clicked.connect(lambda: (self.input.setPlainText(found.body), self.input.setFocus()))
        for widget in (copy, mail, edit):
            layout.addWidget(widget)
        bar.setVisible(True)

    def show_memory_line(self, text) -> None:
        """Under a finished reply: which memories were brought forward for it (the Memory page edits or deletes them)."""
        shown = memory_use.line(self.turn_memories, self.t.language)
        line = getattr(text, "memory_line", None)
        if line is None or not shown or self.store.preference("show_memory_use", "1") != "1":
            return
        line.setText(shown)
        line.setToolTip(self.t("memory_line_tip"))
        line.setVisible(True)

    def show_usage_line(self, text, usage) -> None:
        """The small "in 1,240 · out 310 · 4.2 s" line under a counted reply."""
        line = getattr(text, "usage_line", None)
        if line is None or not usage or self.store.preference("usage_line", "1") != "1":
            return
        tokens_in, tokens_out, seconds, exact = usage
        shown = self.t("usage_line", i=f"{tokens_in:,}", o=f"{tokens_out:,}", s=f"{seconds:.1f}")
        line.setText(shown if exact else shown + " " + self.t("usage_estimated"))
        line.setToolTip(self.t("usage_line_tip"))
        line.setVisible(True)

    def scroll_to_end(self) -> None:
        scroll = self.scroll.verticalScrollBar()
        QTimer.singleShot(0, scroll, lambda: scroll.setValue(scroll.maximum()))

    def suggest(self, key: str) -> None:
        self.input.setPlainText(self.t(f"{key}_prompt"))
        cursor = self.input.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.input.setTextCursor(cursor)
        self.input.setFocus()

    def prompt(self) -> str:
        return self.input.toPlainText().strip()

    def attach_camera_picture(self, source: str):
        """Attach a fresh camera picture to the message. None when attached; otherwise the sentence saying why not."""
        profile = self.profile
        if not profile.model:
            return self.t("unconfigured")
        frame = self.camera.latest_frame(max_age=1.5)
        if frame is None:
            return "ยังไม่ได้ภาพสดจากกล้องค่ะ ลองถามอีกครั้ง"
        if not self.images_sent_freely(profile) and profile.endpoint not in self.camera_consents:
            host = urlsplit(profile.endpoint).netloc
            if not self.confirm(
                "ส่งภาพจากกล้องให้โมเดลออนไลน์",
                f"ให้ Fairy ส่งภาพสดจากกล้องหนึ่งภาพไปที่ {host} พร้อมคำถามไหมคะ? ภาพอาจมีคนหรือของส่วนตัวในห้อง "
                "Fairy จะถามครั้งเดียวต่อการเปิดโปรแกรม ถ้าไม่อนุญาต ภาพจะไม่ถูกส่งไปไหน",
                self.t("allow"),
            ):
                self.camera.log("denied", source, "ไม่อนุญาตให้ส่งภาพจากกล้องไปโมเดลออนไลน์")
                return "ไม่ได้ส่งภาพไปให้โมเดลออนไลน์ตามที่คุณเลือกค่ะ"
            self.camera_consents.add(profile.endpoint)
        image = to_image(frame, self.camera.mirror)
        handle, name = tempfile.mkstemp(prefix="fairy-camera-", suffix=".jpg")
        os.close(handle)
        if not image.save(name, "JPG", 88):
            Path(name).unlink(missing_ok=True)
            return "เตรียมภาพจากกล้องไม่สำเร็จค่ะ"
        try:
            item = replace(load(name), temp=True)
        except AttachError:
            Path(name).unlink(missing_ok=True)
            return "เตรียมภาพจากกล้องไม่สำเร็จค่ะ"
        self.temp_paths.add(name)  # Deleted as soon as the answer is done
        self.attachments.append(
            replace(item, name="ภาพจากกล้อง " + datetime.now().strftime("%H:%M:%S"))
        )
        self.refresh_attachments()
        where = "โมเดลในเครื่อง" if profile.local else urlsplit(profile.endpoint).netloc
        self.camera.log(
            "snapshot", source, f"ส่งภาพจากกล้องหนึ่งภาพให้ {where} (ไฟล์ชั่วคราว ลบหลังตอบเสร็จ)"
        )
        return None

    def ask_camera_permission(self) -> str:
        """The camera question: "once", "always" or "no". The default button is No."""
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Question)
        dialog.setWindowTitle("อนุญาตให้เปิดกล้องไหม?")
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(
            "Fairy ขอเปิดกล้อง\n\nภาพจะอยู่ในเครื่องและไม่ถูกบันทึกหรือส่งออกไปไหน "
            "จะมีกล้องเล็กข้าง Fairy Island และจุดแดงบอกตลอดที่กล้องเปิด ปิดได้ทันทีด้วยปุ่ม ×"
        )
        once = dialog.addButton("อนุญาตครั้งนี้", QMessageBox.ButtonRole.AcceptRole)
        always = dialog.addButton("อนุญาตเสมอ", QMessageBox.ButtonRole.AcceptRole)
        deny = dialog.addButton("ไม่อนุญาต", QMessageBox.ButtonRole.RejectRole)
        dialog.setDefaultButton(deny)
        dialog.setEscapeButton(deny)
        style_titlebar(dialog, self.colors)
        dialog.exec()
        chosen = dialog.clickedButton()
        return "once" if chosen is once else "always" if chosen is always else "no"

    def confirm(self, title: str, body: str, proceed: str) -> bool:
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Question)
        dialog.setWindowTitle(title)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(body)
        yes = dialog.addButton(proceed, QMessageBox.ButtonRole.AcceptRole)
        cancel = dialog.addButton(self.t("cancel"), QMessageBox.ButtonRole.RejectRole)
        dialog.setDefaultButton(cancel)
        style_titlebar(dialog, self.colors)
        dialog.exec()
        return dialog.clickedButton() is yes

    def open_settings(self, checked=False, *, section=None) -> None:
        if self.worker is not None:
            return
        try:
            dialog = Settings(self, self.store, self.credentials, self.profile.provider, self.t)
            dialog.setStyleSheet(scaled(stylesheet(self.colors), getattr(self, "text_scale", 1.0)))
            fade_in(dialog, self.motion_enabled)
            if section:
                dialog.show_section(section)
            prompt_was = [self.store.preference("desktop_prompt", "0")]

            def apply_live():
                prompt_was[0] = self.apply_settings(prompt_was[0])
                dialog.setStyleSheet(scaled(stylesheet(self.colors), getattr(self, "text_scale", 1.0)))

            dialog.applied.connect(apply_live)
            if dialog.exec():
                self.apply_settings(prompt_was[0])
            dialog.deleteLater()
        except FairyError as error:
            self.say_error(error)

    def apply_settings(self, prompt_before: str) -> str:
        """Make the saved settings take effect now; returns the Windows-MCP prompt setting in use."""
        prompt = self.store.preference("desktop_prompt", "0")
        if prompt != prompt_before:
            # The kept Windows-MCP process reads its prompt setting when it starts.
            desktop_host.shutdown()
        if "1" not in (
            self.store.preference("desktop_control"),
            self.store.preference("desktop_launch"),
        ):
            desktop_host.release_idle()
        self.load_preferences()
        effects.configure()
        apply_backdrop(self)
        self.island.configure()
        self.island.setVisible(self.island_toggle.isChecked())
        if self.celebrations.timer.isActive():  # Started by the app, not in tests
            self.celebrations.check()
        self.refresh_language()
        self.refresh_controls()
        self.status.clear()
        if self.worker is None:
            self.render_chat()
        return prompt

    def send(
        self,
        checked=False,
        *,
        quick_prompt=None,
        forced_plan=None,
        looked=False,
        local_text=None,
        code_task=None,
        scoped_window=False,
    ):
        if self.worker is not None or self.capturing:
            return
        if self.phone.busy:  # One question at a time: the model is answering the phone
            self.status.setText(self.t("phone_busy_pc"))
            return False
        prompt = self.prompt() if quick_prompt is None else quick_prompt
        project = None
        project_sources = ()
        direct = (
            local_text is None
            and forced_plan is None
            and code_task is None
            and not self.attachments
            and not looked
        )
        # The answer to "did you mean …?": yes runs those words (and remembers the slip), no drops it.
        pending, self.guessed = self.guessed, None
        declined_guess = False
        if pending and direct and (reply := asking.decision(prompt)):
            question = self.latest_question()
            if question is not None and question.text == pending.question:
                if reply == "yes":
                    if pending.heard:
                        self.teach_reply(pending.heard, pending.phrase)
                    prompt = pending.phrase
                else:
                    if pending.habit:
                        self.habits.refuse(pending.habit)
                    answer = "habit_declined" if pending.habit else "guess_declined"
                    local_text, looked, direct = self.t(answer), True, False
                    declined_guess = True
        # "เกม ..." goes to the Minecraft bot: answered here, with no model and no other tool
        game = game_order(prompt) if direct else None
        # A question Fairy is waiting on keeps its answer, even one that reads like a bot order
        if direct and not game and not self.latest_question() and self.minecraft_page.takes(prompt):
            game = prompt.strip()
        if game and self.minecraft_page.mod_ready():
            # Said while playing: no chat turn and nothing pops up; the game shows that it heard and what it did
            self.game_conversation = self.conversation
            self.minecraft_page.order(game)
            effects.play("send")
            if quick_prompt is None:
                self.input.clear()
            self.voice.submitted(quick_prompt is None)
            self.island.set_state("complete")
            return True
        if game:
            direct, looked = False, True
            local_text = self.minecraft_page.order(game)
        if direct and (action := schedule.manage(prompt)):
            rows = [row for row in self.store.jobs() if row.enabled]
            if action == "clear":
                for row in rows:
                    self.store.delete_job(row.id)
                self.job_timer.stop()
                shown = self.t("jobs_cleared", count=len(rows))
            else:
                shown = "\n".join(
                    f"{n}. {schedule.describe(row.job)} · {row.job.text}"
                    for n, row in enumerate(rows, 1)
                ) or self.t("jobs_none")
            direct, looked, local_text = False, True, shown
        if direct and (routine_cmd := routines.command(prompt)):
            replay = self.routine_answer(*routine_cmd)
            if isinstance(replay, tuple):
                goal, self.pending_replay = replay
                return self.send(quick_prompt=goal, forced_plan=Command("agent", goal))
            direct, looked, local_text = False, True, replay
        if direct and quick_text.command(prompt) and not self.quick_source():
            direct, looked, local_text = False, True, self.t("quick_none")
        if direct and memory_care.command(prompt):
            direct, looked, local_text = False, True, self.tidy_memories()
        if direct and (magnet_cmd := hand_magnet.command(prompt)) is not None:
            self.camera.hands.set_magnet(magnet_cmd)
            direct, looked, local_text = (
                False,
                True,
                self.t("magnet_on" if magnet_cmd else "magnet_off"),
            )
        if direct and (ar_cmd := ar_screen.command(prompt)):
            kind, query = ar_cmd
            if kind == "screen":
                return self.start_ar(quick_prompt, query)
            if kind in ("holo", "holo_window"):
                direct, looked = False, True
                opened = self.holo is not None or self.open_holo()
                if opened and kind == "holo_window":
                    opened = self.holo.add_window(query)
                    local_text = (
                        self.t("holo_win_added", title=query)
                        if opened
                        else self.t("holo_win_none", what=query)
                    )
                else:
                    local_text = self.t("holo_opened" if opened else "holo_failed")
            if kind in ("camera", "view"):
                self.open_ar_view(query)
                direct, looked, local_text = False, True, self.t("ar_view_opened")
        if direct and ar_cmd and ar_cmd[0] in ("clear", "off"):
            kind = ar_cmd[0]
            self.clear_ar()
            if kind == "off":
                self.store.set_preference("ar_screen_on", "0")
            direct, looked, local_text = (
                False,
                True,
                self.t("ar_off" if kind == "off" else "ar_cleared"),
            )
        if direct and (folder_cmd := folder_index.command(prompt)):
            direct, looked, local_text = False, True, self.folder_answer(*folder_cmd)
        if direct and (job := schedule.request(prompt, datetime.now())) is not None:
            self.store.add_job(job, datetime.now())
            self.job_timer.start()
            direct, looked = False, True
            local_text = self.t(
                "job_added", when=schedule.describe(job), text=job.text or prompt[:40]
            )
        lesson = tolerant.teach_command(prompt) if direct else None
        aliases = self.taught_aliases() if direct and not lesson else {}
        command_prompt = taught_phrase(prompt, aliases) if not asking.decision(prompt) else prompt
        home_kind = home_iot.request(command_prompt) if direct else None
        home_query = self.home_query(home_kind) if home_kind else None
        project_request = self.project_request(command_prompt) if direct and not home_kind else None
        if home_query:
            looked = True
        if project_request:
            try:
                project, local_text, project_sources = self.prepare_project_task(
                    project_request, quick_prompt
                )
            except FairyError as error:
                self.say_error(error)
                return
            looked = True
        tool_question = (
            self.latest_question()
            if direct and not (home_query or project_request) and (self.ask_goal or self.code_goal)
            else None
        )
        choice = asking.decision(prompt) if tool_question else ""
        confirmation = bool(tool_question and asking.is_confirmation(tool_question))
        # "No, not that one" lets a screen task look further; "cancel" or "stop" ends it.
        declined = choice == "no" and confirmation
        if declined and self.ask_goal:
            declined = continuity.stops(prompt, tool_question)
        if declined:
            self.ask_goal = self.code_goal = ""
            local_text, looked = self.t("followup_declined"), True
        elif choice and tool_question.options and not confirmation:
            self.status.setText(self.t("followup_choose"))
            return False
        plan = (
            None
            if game or project_request or home_query or lesson or declined or declined_guess
            else forced_plan
            or desktop_command(
                command_prompt, aliases=aliases if command_prompt == prompt else None
            )
        )
        if (
            self.store.preference("browser_on", "0") == "1"
            and plan is not None
            and plan.action in ("agent", "maybe", "website")
            and (goal := browse_goal(prompt))
        ):
            plan = Command("browse", goal)  # She was asked to work in her own browser
        if (
            self.store.preference("imagegen_backend", "")
            and (plan is None or plan.action in ("agent", "maybe", "website"))
            and not (game or project_request or home_query or lesson)
            and (goal := imagegen.image_goal(prompt))
        ):
            plan = Command("image", goal)  # She was asked to draw a picture
        if (
            plan is None
            and local_text is None
            and forced_plan is None
            and not project_request
            and not home_query
            and continues_control(prompt)
            and self.last_turn_was_desktop()
        ):
            plan = Command(
                "maybe", prompt
            )  # "again", "the second one": the model reads it with the chat
        if (
            direct
            and local_text is None
            and not lesson
            and not self.deck_goal
            and (plan is None or plan.action == "maybe")
            and (found := guess.read(command_prompt, installed_apps.get(wait=0.5)))
        ):
            # A likely typing slip: ask, and do nothing until the user agrees.
            self.guessed, plan, looked = found, None, True
            local_text = asking.compose(found.question, ["ใช่", "ไม่"])
        if (
            forced_plan is None
            and local_text is None
            and code_task is None
            and not project_request
            and not home_query
            and not lesson
            and not self.attachments
        ):
            own = self.own_tools(prompt, command_prompt, code_task, local_text)
            if own:
                plan, looked = None, True
                prompt, local_text = own
        if (
            local_text is None
            and not looked
            and forced_plan is None
            and code_task is None
            and not self.attachments
            and not self.ask_goal
            and not lesson
        ):
            if self.deck_goal and not deck_agent.wants_deck(prompt) and len(prompt) <= 200:
                prompt = f"{self.deck_goal} เรื่อง {prompt.strip()}"  # The answer to "what about?"
            self.deck_goal = ""
            if deck_agent.wants_deck(prompt):
                brief = deck_agent.brief_of(prompt, self.store.preference("deck_theme", "clean"))
                if brief is None:
                    self.deck_goal = prompt
                    local_text = deck_agent.question_for_topic()
                else:
                    return self.start_deck(prompt, quick_prompt, brief)
            elif deck_agent.wants_revision(prompt) and (deck_id := self.last_deck_id()):
                return self.start_revision(prompt, quick_prompt, deck_id)
        code = None
        if (
            code_task is None
            and forced_plan is None
            and not self.attachments
            and not project_request
            and not home_query
            and not lesson
        ):
            if request := self.coding_request(prompt):
                if request[0] == "undo":
                    local_text = self.undo_reply()
                else:
                    code_task = request[1]
            elif self.code_goal and tool_question and len(prompt) <= 300:
                # A typed answer to a coding question carries on with that task.
                code_task = f"{self.code_goal}\nUser's answer to your question: {prompt.strip()}"
        if code_task is not None:
            self.code_goal = ""
            folder = self.choose_code_folder()
            if not folder:
                self.status.setText(self.t("code_no_folder"))
                return
            try:
                code = (self.workspace_for(folder), code_task)
            except WorkspaceError:
                self.status.setText(self.t("code_no_folder"))
                return
            local_text = None
        if not looked and code is None and (target := self.should_translate(prompt, forced_plan)):
            return self.start_translation(prompt, quick_prompt, target)
        if not looked and code is None and self.should_look(prompt, plan, forced_plan):
            if self.voice.pending:
                return self.look_at_voice_window(prompt, quick_prompt)
            return self.look_then_send(prompt, quick_prompt)
        if (
            (plan is None or plan.action == "maybe")
            and self.ask_goal
            and tool_question
            and not project_request
            and not home_query
            and not self.attachments
            and len(prompt) <= 200
            and self.store.preference("desktop_control") == "1"
        ):
            exact = prompt.strip().casefold() in {
                option.casefold() for option in tool_question.options
            }
            action = "agent" if exact or choice and confirmation else "maybe"
            plan = Command(action, continuity.resume(self.ask_goal, prompt.strip()))
        asked = continuity.rounds(plan.target) if plan else 0
        carried = ""  # What a resumed screen task asked and did, as context only
        if asked:
            answer = plan.target.rsplit(continuity.ANSWER, 1)[1].strip()
            carried = continuity.told(self.ask_context, self.latest_question(), answer)
        self.ask_goal = self.ask_context = ""
        last_reply = next(
            (
                m.content
                for m in reversed(self.store.messages(self.conversation, limit=4))
                if m.role == "assistant"
            ),
            None,
        )
        # A screen task may ask again after an answer, up to a limit; a chat model may not.
        self.turn_can_ask = (
            asked < continuity.MAX_QUESTIONS if asked else not asking.answered(last_reply)
        )
        if self.guessed:
            self.turn_can_ask = True
        local, plan, private_recall = self.memory_answer(
            prompt, local_text, plan, lesson, project_request or home_query
        )
        # Attached files belong to a chat message; a screen command ignores them (and keeps them).
        chat_route = plan is None or plan.action == "maybe"
        attached = self.attachment_text() if chat_route else ""
        documents = tuple(i for i in self.attachments if i.deferred and i.kind != "image")
        images = tuple(i for i in self.attachments if i.kind == "image")
        if not chat_route:
            documents = images = ()
        screen = any(item.temp for item in images)
        if (documents or images) and not prompt.strip():
            prompt = self.t(
                "doc_default_question"
                if documents
                else "screen_default"
                if screen
                else "doc_default_image"
            )
        self.turn_asked = prompt  # The user's words, before any file text is added
        if attached:
            prompt += attached
        if plan is not None and plan.action == "maybe":
            # Unclear wording: the chat model decides while it answers. Only when screen control is
            # allowed; otherwise this is just a chat message.
            if self.store.preference("desktop_control") != "1":
                plan = None
        if (
            (plan is None or plan.action == "maybe")
            and not self.profile.model
            and local is None
            and project is None
            and home_query is None
        ):
            self.open_settings()
            return
        if not prompt:
            return
        if len(prompt) > 8000:
            self.status.setText(self.t("limit"))
            return
        try:
            mode = self.store.preference("web_mode", "auto")
            route = self.turn_route(
                prompt,
                quick_prompt,
                plan,
                mode,
                code=code,
                answered_here=local is not None or bool(project_request or home_query),
                attached=attached,
                scoped_window=scoped_window,
            )
            if route is None:
                return
            profile, api, context, research = route
            recent, previous_lessons = self.record_turn(
                prompt,
                profile,
                plan,
                mode,
                user_status=project_tasks.LOCAL_STATUS
                if project_request
                else screen_ask.LOCAL_STATUS
                if scoped_window
                else home_iot.LOCAL_STATUS
                if home_query
                else GAME_STATUS
                if game
                else "complete",
            )
            if game:
                self.game_turns.add(self.response_id)
                self.game_conversation = self.conversation
            if attached:
                self.remember_pictures(self.conversation, prompt, self.attachments)
                self.attachments.clear()
                self.refresh_attachments()
        except FairyError as error:
            self.say_error(error)
            return
        if profile is not None and not profile.local:
            self.cloud_consents.add((self.conversation, profile.endpoint))
        self.code_goal = ""
        self.voice.submitted(quick_prompt is None)
        if not project_request:
            self.last_project_check = None
        self.parts.clear()
        self.streamed = ""
        self.turn_prompt = prompt
        if self.store.preference("mind_on", "1") == "1":
            self.mind.heard(self.turn_asked, datetime.now())
            if plan is not None or code is not None:
                self.mind.working(datetime.now())
            self.refresh_feeling()
        if self.inner_on():
            self.inner.heard(self.turn_asked, datetime.now())
        self.worker = ChatWorker(
            api,
            context,
            self,
            research=research,
            desktop=(plan, self.t) if plan else None,
            offline=mode == "offline",
            displays=display_choice(self.store.preference("desktop_displays", "all")),
            screen_ok=profile is None or profile.local or profile.endpoint in self.screen_consents,
            pointer=self.store.preference("desktop_cursor", "1") == "1",
            files=Files(documents, images, self.t, bool(profile and profile.local), screen)
            if documents or images
            else None,
            local_reply=local,
            home_query=(home_query, self.t) if home_query else None,
            recent=recent,
            desktop_learning=previous_lessons,
            desktop_routes=self.store.desktop_routes() if previous_lessons is not None else None,
            image=self.image_backend() if plan and plan.action == "image" else None,
            image_cloud=self.store.preference("imagegen_cloud", "0") == "1",
            image_size=int(self.store.preference("imagegen_size", "1024") or 1024),
            image_refine=self.store.preference("imagegen_refine", "1") == "1" and api is not None,
            web=self.browser_window().web if plan and plan.action == "browse" and self.browser_window() else None,
            private_recall=private_recall,
            project=project,
            project_sources=project_sources,
            local_project=bool(project_request),
            scoped_window=scoped_window,
            can_ask=self.turn_can_ask,
            code=(*code, self.t) if code else None,
            control_marker=(
                self.t
                if profile is not None
                and local is None
                and not attached
                and self.control_marker_allowed(profile, mode)
                else None
            ),
        )
        self.worker.screen_context = carried
        self.worker.limit = brevity.limit_for(self.turn_asked, self.persona.detail)
        self.start_worker(prompt, quick_prompt, local)
        return True

    def own_tools(self, prompt, command_prompt, code_task, local_text):
        """Hand control and camera commands: (prompt, local answer) when handled, else None."""
        if hand_action := routing.hand_command(command_prompt):
            # Hand control and the mouse are Fairy's own business: never sent to a model.
            return prompt, self.run_hand_command(hand_action)
        self.last_route = routing.route(
            command_prompt, self.routing_context(command_prompt, code_task)
        )
        camera_intent = (
            routing.camera_intent(command_prompt, self.camera.state == "live")
            if self.last_route.kind == "camera"
            else None
        )
        if not camera_intent:
            return None
        # Not a Windows-control job and not for the model to guess at: the camera tools answer.
        source = "คำสั่งเสียง" if self.voice.pending else "คำสั่งแชต"
        answer = vision_router.run(camera_intent, self.camera, source)
        if answer.note:
            if self.profile.model:
                prompt = (
                    "[โมเดลมองภาพในเครื่องของ Fairy ดูภาพสดจากกล้องแล้วรายงานเป็นภาษาอังกฤษว่า: "
                    f"“{answer.note}” โมเดลนี้เล็กและอาจผิด ใช้เป็นเบาะแส ถ้าไม่มั่นใจให้บอกตรง ๆ "
                    "ห้ามอ้างว่าเห็นภาพเอง ตอบเป็นภาษาไทย] " + prompt
                )
            else:
                local_text = "โมเดลมองภาพในเครื่องรายงาน (ภาษาอังกฤษ): " + answer.note
        elif answer.picture:
            local_text = self.attach_camera_picture(source)
            if local_text is None:  # The picture is attached: the chat model answers about it
                prompt = (
                    "[ภาพที่แนบคือภาพสดจากกล้องเว็บแคมตอนนี้ ถ้าคุณมองไม่เห็นภาพ ให้บอกตรง ๆ ห้ามเดา] " + prompt
                )
        else:
            local_text = answer.text
        return prompt, local_text

    def memory_answer(self, prompt, local_text, plan, lesson, tool_request):
        """(local answer, plan, whether it recalled private memories)."""
        # "จำไว้ว่า …", "ลืมเรื่อง …" and teaching a word are answered here, with no model involved.
        local = local_text
        private_recall = False
        if (
            local is None
            and not tool_request
            and (plan is None or plan.action == "maybe")
            and not self.attachments
        ):
            topic = remembered.recall_request(prompt)
            if topic is not None:
                local = self.recall_reply(topic)
                private_recall = True
                plan = None
        if local is None and plan is None and not self.attachments and not tool_request:
            if lesson:
                local = self.teach_reply(*lesson)
            elif found := remembered.command(prompt):
                local = self.memory_reply(*found)
        return local, plan, private_recall

    def turn_route(
        self, prompt, quick_prompt, plan, mode, *, code, answered_here, attached, scoped_window
    ):
        """(profile, api, context, research) for this turn, or None when it must not go on."""
        if code is not None:
            profile = Profile.checked(
                self.profile.provider, self.profile.endpoint, self.profile.model
            )
            key = (str(code[0].root), profile.endpoint)
            if not profile.local and key not in self.code_consents:
                # The project's files would go to the model, and so off this PC.
                if quick_prompt is not None:
                    self.island.open_chat()
                if not self.confirm(
                    self.t("code_cloud_title"),
                    self.t(
                        "code_cloud_body",
                        folder=code[0].root.name,
                        host=urlsplit(profile.endpoint).netloc,
                    ),
                    self.t("allow"),
                ):
                    return None
                self.code_consents.add(key)
            api = ChatProvider(profile, self.credentials.read(profile))
            context, research = [], None
        elif answered_here:
            profile, api, context, research = None, None, [], None
        elif plan is not None and plan.action != "maybe":
            if plan.action == "unsupported":
                self.status.setText(self.t("desktop_unsupported"))
                return None
            if mode == "offline" and plan.uses_browser:
                self.status.setText(self.t("desktop_offline_browser"))
                return None
            if plan.action in {"missing", "choose", "browse", "image"}:
                pass  # Explains a missing app; or a job in Fairy's own browser or image AI, which have their own settings
            elif self.store.preference("desktop_control") != "1":
                if not plan.opens_app:
                    self.status.setText(self.t("desktop_disabled"))
                    return None
                if self.store.preference("desktop_launch") != "1":
                    if quick_prompt is not None:
                        self.island.open_chat()
                    if not self.confirm(
                        self.t("desktop_launch_title"),
                        self.t("desktop_launch_allow", app=plan.target),
                        self.t("desktop_launch_enable"),
                    ):
                        self.status.setText(self.t("desktop_disabled"))
                        return None
                    self.store.set_preference("desktop_launch", "1")
            profile = None
            api, context, research = None, [], None
            if plan.action == "image" and self.profile.model:
                image_profile = Profile.checked(self.profile.provider, self.profile.endpoint, self.profile.model)
                if image_profile.local:  # Only a model on this PC may rewrite the drawing prompt
                    api = ChatProvider(image_profile, self.credentials.read(image_profile), persona=self.persona)
            if plan.action in ("agent", "browse"):
                if not self.profile.model:
                    self.open_settings()
                    return None
                profile = Profile.checked(
                    self.profile.provider, self.profile.endpoint, self.profile.model
                )
                if not profile.local and profile.endpoint not in self.screen_consents:
                    if quick_prompt is not None:
                        self.island.open_chat()
                    if not self.confirm(
                        self.t("agent_cloud_title"),
                        self.t("agent_cloud_body", host=urlsplit(profile.endpoint).netloc),
                        self.t("allow"),
                    ):
                        return None
                    self.screen_consents.add(profile.endpoint)
                if mode == "offline" and not profile.local:
                    self.status.setText(self.t("web_local_only"))
                    return None
                api = ChatProvider(
                    profile,
                    self.credentials.read(profile),
                    persona=self.persona,
                    memory_context=self.memory_context(plan.target, profile),
                )
        else:
            prepared = self.prepare_chat(prompt, mode, quick_prompt, scoped_window=scoped_window)
            if prepared is None:
                return None
            profile, api, context, research = prepared
            only_screen = (scoped_window or profile.endpoint in self.screen_consents) and all(
                item.temp for item in self.attachments
            )  # Its owner already agreed to send the screen
            pictures_only = bool(self.attachments) and all(
                item.kind == "image" for item in self.attachments
            )
            if (
                attached
                and not profile.local
                and not only_screen
                and not (pictures_only and self.images_sent_freely(profile))
            ):
                names = ", ".join(item.name for item in self.attachments)
                if not self.confirm(
                    self.t("attach_cloud_title"),
                    self.t(
                        "attach_cloud_body",
                        names=names,
                        host=urlsplit(profile.endpoint).netloc,
                    ),
                    self.t("allow"),
                ):
                    return None
        return profile, api, context, research

    def record_turn(self, prompt, profile, plan, mode, *, user_status):
        """Save the turn; returns the earlier messages and desktop lessons the worker may use."""
        allow_saved_history = profile is None or self.may_share_memories(profile)
        recent = tuple(
            (m.role, m.content)
            for m in self.store.messages(self.conversation, limit=6)
            if m.status
            not in {
                home_iot.LOCAL_STATUS,
                project_tasks.LOCAL_STATUS,
                screen_ask.LOCAL_STATUS,
                GAME_STATUS,
            }
            and (allow_saved_history or m.status != remembered.LOCAL_RECALL)
        )
        previous_lessons = None
        if (
            profile is not None
            and profile.local
            and self.store.preference("memory_on", "1") == "1"
            and self.store.preference("memory_auto", "1") == "1"
            and (
                (plan is not None and plan.action in {"agent", "maybe"})
                or self.control_marker_allowed(profile, mode)
            )
        ):
            previous_lessons = self.store.desktop_lessons()
        self.conversation, self.response_id = self.store.begin_turn(
            self.conversation, prompt, user_status=user_status
        )
        return recent, previous_lessons

    def start_worker(self, prompt, quick_prompt, local) -> None:
        """Connect the new worker, show the turn, and run it."""
        self.worker.approval.connect(self.show_approval)
        self.worker.plan_preview = self.store.preference("plan_preview", "0") == "1"
        self.worker.plan_title = self.t("plan_title")
        self.worker.inline_sources = self.store.preference("inline_sources", "0") == "1"
        self.worker.replay_steps, self.pending_replay = self.pending_replay, None
        self.worker.progress.connect(self.island.set_progress)
        self.worker.progress.connect(self.note_step)
        self.worker.detail.connect(self.island.set_detail)
        if self.worker.pointer:
            if self.ai_cursor is None:
                self.ai_cursor = AICursor(accent=self.colors.accent, violet=self.colors.violet)
            self.ai_cursor.colors(self.colors.accent, self.colors.violet)
            self.worker.cursor_event.connect(self.ai_cursor.handle)
        self.worker.question = prompt
        if local is None:
            self.worker.chart = partial(auto_chart.build, self.turn_asked)
            self.worker.character = self.character_for(prompt)
        self.worker.delta.connect(self.show_delta)
        self.worker.research_step.connect(self.show_research_step)
        if self.worker.web is not None:
            self.web_window.start(prompt)
            self.worker.web_note.connect(self.web_window.note)
            self.worker.finished.connect(self.web_window.finish)
        self.worker.outcome.connect(self.finalize)
        self.worker.finished.connect(self.request_finished)
        if self.worker.desktop:
            self.camera.hands.mcp_begin()  # Only one of Fairy's screen controllers moves the mouse at a time
        self.heading.setText(self.t("chat"))
        self.switch_page(1)
        effects.play("send")
        self.add_message(Message("user", prompt), animate=True)
        self.active_message = self.add_message(Message("assistant", "", "active"), animate=True)
        self.show_typing(self.active_message)
        if quick_prompt is None:
            self.input.clear()
        ram = memory()
        if ram and ram.load >= 88:
            self.motion_enabled = False
        self.events.append((datetime.now().strftime("%H:%M:%S"), "waiting"))
        self.island.set_state("waiting")
        self.island.typed_here = quick_prompt is not None
        self.island.begin_reply()
        loading = (
            local is None
            and self.profile.provider is Provider.FAIRY
            and not shared().running(self.profile.model)
        )
        self.status.setText(self.t("local_loading" if loading else "waiting"))
        self.refresh_history()
        self.refresh_controls()
        self.scroll_to_end()
        self.worker.start()

    def show_phone_badge(self) -> None:
        key = "phone_badge_control" if self.phone.controlled() else "phone_badge"
        self.phone_badge.setText(self.t(key))
        self.phone_badge.setVisible(self.phone.server is not None)

    def open_phone(self) -> None:
        dialog = PhoneDialog(self)
        dialog.exec()
        dialog.deleteLater()

    def may_share_memories(self, profile) -> bool:
        return profile.local or self.store.preference("memory_cloud", "0") == "1"

    def memory_context(self, prompt, profile) -> str:
        """What the user asked Fairy to remember, for the model's instructions; may be empty."""
        self.turn_memories = []
        if self.store.preference("memory_on", "1") != "1":
            return ""
        if not self.may_share_memories(profile):
            return ""
        if self.conversation and remembered.FOLLOW_UP.match(prompt.strip()):
            recent = self.store.messages(self.conversation, limit=6)
            last_topic = next(
                (
                    m.content[:300]
                    for m in reversed(recent)
                    if m.role == "user" and not remembered.FOLLOW_UP.match(m.content.strip())
                ),
                "",
            )
            if last_topic:
                prompt = f"{prompt}\n{last_topic}"
        budget = remembered.LOCAL_BUDGET if profile.local else remembered.ONLINE_BUDGET
        items = self.store.memory_items()
        picked = remembered.recall(items, prompt, budget)
        self.turn_memories = [(m.id, m.text) for m in picked]
        if len(picked) < len(items):  # Only when it had to choose does "used" mean something
            self.store.touch_memories([m.id for m in picked])
        return remembered.block([m.text for m in picked])

    def recall_reply(self, topic: str) -> str:
        if self.store.preference("memory_on", "1") != "1":
            return self.t("memory_off")
        picked = remembered.lookup(self.store.memory_items(), topic)
        if not picked:
            return self.t("memory_recall_none")
        self.store.touch_memories([item.id for item in picked])
        return self.t("memory_recall_found", lines="\n".join(f"- {item.text}" for item in picked))

    def learn_from_turn(self, reply: str) -> None:
        """After a reply, let the model pick what is worth remembering about the user (with a notice)."""
        worker, store = self.worker, self.store
        if (
            worker is None
            or self.learning is not None
            or worker.local_reply is not None
            or worker.home_query
            or worker.code
            or worker.project
            or worker.scoped_window
            or worker.desktop
            or worker.research_failed
            or not self.profile.model
            or store.preference("memory_on", "1") != "1"
            or store.preference("memory_auto", "1") != "1"
            or not remembered.worth_learning(self.turn_prompt)
        ):
            return
        profile = Profile.checked(self.profile.provider, self.profile.endpoint, self.profile.model)
        api = ChatProvider(profile, self.credentials.read(profile))
        api.kind = "memory"
        api.effort = (
            ""  # Picking facts out of a message needs no thinking (and a small model is slow at it)
        )
        known = [m.text for m in store.memory_items()]
        shown = known if profile.local or store.preference("memory_cloud", "0") == "1" else []
        messages = [Message("user", remembered.learn_prompt(self.turn_prompt, reply, shown))]

        async def work():
            text = ""
            async for piece in api.stream(messages, system=remembered.LEARN_SYSTEM):
                text += piece
                if len(text) > 3000:
                    break
            return text

        job = RequestWorker(work(), self)
        job.outcome.connect(lambda state, result: self.memory_learned(state, result, api))
        job.finished.connect(job.deleteLater)
        self.learning = job
        job.start()

    def memory_learned(self, state, result, api) -> None:
        self.learning = None
        try:
            self.store.record_usage(list(api.calls))
        except FairyError:
            pass
        if state != "complete":
            return
        known = [m.text for m in self.store.memory_items()]
        added = []
        for text, category, importance in remembered.accept(
            remembered.parse_learned(result), known
        ):
            outcome, row_id = self.store.add_memory(text, "auto", category, importance)
            if outcome == "added":
                added.append((row_id, text))
        if not added:
            return
        self.memory_page.refresh()
        self.show_memory_note(added)

    def show_memory_note(self, added) -> None:
        """Tell the user what was remembered: under the reply (with a delete button) and on the island."""
        t = self.t
        text = added[0][1] if len(added) == 1 else t("memory_learned_many", n=len(added))
        self.island.say_notice(t("memory_learned", text=text))
        view = self.last_reply
        if view is None or view.parentWidget() is None:
            return
        bar = getattr(view, "memory_bar", None)
        if bar is None:
            bar = view.memory_bar = QWidget()
            QVBoxLayout(bar).setContentsMargins(0, 4, 0, 0)
            bar.layout().setSpacing(4)
            view.parentWidget().layout().addWidget(bar)
        for row_id, memo in added:
            line = QWidget()
            row = QHBoxLayout(line)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(6)
            note = label(t("memory_learned", text=memo), usageLine=True)
            note.setWordWrap(True)
            forget = button(t("memory_undo"), quick=True)
            forget.setToolTip(t("memory_delete") + ": " + memo)
            forget.setAccessibleName(t("memory_delete") + ": " + memo)
            forget.clicked.connect(lambda _=False, i=row_id, w=line: self.forget_learned(i, w))
            row.addWidget(note, 1)
            row.addWidget(forget)
            bar.layout().addWidget(line)
        bar.show()

    def forget_learned(self, row_id, line) -> None:
        self.store.delete_memory(row_id)
        line.hide()
        line.deleteLater()
        self.memory_page.refresh()

    def teach_reply(self, heard, meant) -> str:
        """Learn "when I say X I mean Y" and return what Fairy says back."""
        t = self.t
        if remembered.is_secret(heard + " " + meant):
            return t("memory_secret")
        state, _ = self.store.add_alias(heard, meant)
        self.memory_page.refresh()
        key = {"added": "alias_saved", "updated": "alias_updated", "full": "alias_full"}[state]
        return t(key, heard=heard, meant=meant)

    def memory_reply(self, kind, text) -> str:
        """Do a memory command from the chat and return what Fairy says back."""
        t, store = self.t, self.store
        if self.store.preference("memory_on", "1") != "1":
            return t("memory_off")
        if kind == "remember":
            if remembered.is_secret(text):
                return t("memory_secret")
            state, _ = store.add_memory(text, "chat")
            self.memory_page.refresh()
            key = {"added": "memory_saved", "exists": "memory_exists", "full": "memory_full"}[state]
            return t(key, text=text)
        found = remembered.matches(store.memories(), text)
        if not found:
            return t("memory_none", text=text)
        if len(found) > 1:
            lines = "\n".join(f"- {row[1]}" for row in found[:6])
            return t("memory_many", n=len(found), lines=lines)
        store.delete_memory(found[0][0])
        self.memory_page.refresh()
        return t("memory_forgot", text=found[0][1])

    def routing_context(self, prompt, code_task=None) -> routing.Context:
        """What the router needs to know besides the words."""
        return routing.Context(
            camera_live=self.camera.state == "live",
            attachments=bool(self.attachments),
            coding=code_task is not None or self.coding_request(prompt) is not None,
            screen_control_on=self.store.preference("desktop_control") == "1",
            has_model=bool(self.profile.model),
            after_screen_task=self.last_turn_was_desktop(),
            web_mode=self.store.preference("web_mode", "auto"),
        )

    def last_turn_was_desktop(self) -> bool:
        """Was the user's latest earlier message a request to do something on the PC?"""
        if self.conversation is None:
            return False
        users = [m for m in self.store.messages(self.conversation, limit=6) if m.role == "user"]
        if not users:
            return False
        earlier = desktop_command(users[-1].content)
        return earlier is not None and earlier.action != "maybe"

    def control_marker_allowed(self, profile, mode) -> bool:
        """May the chat model start screen control itself (with [[CONTROL: goal]])? Only when the user allowed
        control, the screen text may go to this model, and nothing is offline."""
        return (
            self.store.preference("desktop_control") == "1"
            and mode != "offline"
            and (profile.local or profile.endpoint in self.screen_consents)
        )

    def research_for(self, decision, mode):
        """What a chat worker needs to search the web, with the user's saved search keys."""
        keys = {
            name: token
            for name, key in KEY_PROFILES.items()
            if (token := self.credentials.read(key))
        }
        searx = self.store.preference("web_searx")
        if self.research.keys != keys or self.research.searx != searx:
            self.research = Research(keys, searx)
        budget = int(self.store.preference("web_budget", "16"))
        return self.research, mode, decision, budget, self.t("web_no_evidence")

    def run_due_jobs(self) -> None:
        """Every 30 seconds: jobs whose time has come run once; none starts while a question is being answered."""
        if self.worker is not None or self.capturing or self.closing:
            return
        now = datetime.now()
        try:
            rows = self.store.jobs()
            for row in schedule.due(rows, now):
                if row.job.kind == "ask" and not self.run_scheduled_ask(row):
                    continue  # Waits for a later tick (cloud not yet allowed) or was refused and switched off
                self.store.mark_job_run(row.id, now, finished=row.job.once_at is not None)
                if row.job.kind == "remind":
                    self.island.say_notice(row.job.text)
                    if self.store.preference("reply_sound", "1") == "1":
                        play_reply_sound()
                if row.job.kind == "ask":
                    break  # One question at a time
            if not any(row.enabled for row in self.store.jobs()):
                self.job_timer.stop()
        except FairyError as error:
            self.say_error(error)

    def run_scheduled_ask(self, row) -> bool:
        """Start a scheduled question as a normal chat turn; False when it must not run now."""
        text = row.job.text
        if not schedule.allowed_when_unattended(
            routing.route(text, routing.Context(attachments=False)).kind
        ):
            self.island.say_notice(self.t("job_refused", text=text[:40]))
            self.store.mark_job_run(row.id, datetime.now(), finished=True)  # Never retried
            return False
        profile = self.profile
        if not profile.local and not any(end == profile.endpoint for _, end in self.cloud_consents):
            self.island.say_notice(self.t("job_cloud_wait", text=text[:40]))
            return False
        self.conversation = None
        self.cloud_consents.add((None, profile.endpoint))
        self.send(quick_prompt=text)
        return self.worker is not None

    def clipboard_text(self) -> str:
        data = QApplication.clipboard().mimeData()
        if data is None or not data.hasText():
            return ""
        return quick_text.readable(data.formats(), data.text())

    def quick_source(self) -> str:
        """The text "this" means: what the quick key grabbed, else what is on the clipboard now."""
        return self.quick_text or self.clipboard_text()

    def quick_ask(self) -> None:
        """The quick key: take the text selected in the front window (else the clipboard) and wait for "what to do"."""
        if self.worker is not None:
            return
        facts = context.active_window()
        text = (facts.selected if facts else "") or self.clipboard_text()
        if not text:
            self.island.say_notice(self.t("quick_none_notice"))
            return
        self.quick_text = text
        self.island.open_chat()
        self.island.say_notice(self.t("quick_got", count=len(text)))
        self.input.setFocus()

    def quick_line(self, prompt, profile, quick_prompt=None) -> str:
        """The text for "แปลอันนี้", with a question first when it would go to an online model."""
        if not quick_text.command(prompt):
            return ""
        text = self.quick_source()
        if not text:
            return ""
        if not profile.local and profile.endpoint not in self.screen_consents:
            if quick_prompt is not None:
                self.island.open_chat()
            if not self.confirm(
                self.t("quick_cloud_title"),
                self.t("quick_cloud_body", host=urlsplit(profile.endpoint).netloc),
                self.t("allow"),
            ):
                return ""
            self.screen_consents.add(profile.endpoint)
        self.quick_text = ""  # Used once
        return quick_text.as_prompt_line(text, self.t.language)

    def window_line(self, prompt, profile, quick_prompt=None) -> str:
        """The front window's title and selected text for "what is this?", or "" (off, not asked, secret, or refused)."""
        if (
            self.store.preference("window_context", "0") != "1"
            or self.attachments
            or not context.wanted(prompt)
        ):
            return ""
        facts = context.active_window()
        if facts is None:
            return ""
        if not profile.local and profile.endpoint not in self.screen_consents:
            if quick_prompt is not None:
                self.island.open_chat()
            if not self.confirm(
                self.t("window_context_cloud_title"),
                self.t("window_context_cloud_body", host=urlsplit(profile.endpoint).netloc),
                self.t("allow"),
            ):
                return ""
            self.screen_consents.add(profile.endpoint)
        return context.as_prompt_line(facts, self.t.language)

    def prepare_chat(self, prompt, mode, quick_prompt, *, scoped_window=False):
        base, self.escalate_to = self.escalate_to or self.profile, None
        profile = Profile.checked(base.provider, base.endpoint, base.model)
        if mode == "offline" and not profile.local:
            self.status.setText(self.t("web_local_only"))
            return
        memory_context = self.memory_context(prompt, profile)
        if profile.local and (words := tolerant.glossary_hint(prompt, self.taught_aliases())):
            memory_context = "\n\n".join(text for text in (memory_context, words) if text)
        api = ChatProvider(
            profile,
            self.credentials.read(profile),
            persona=self.persona,
            desktop_context=model_capabilities(
                control=self.store.preference("desktop_control") == "1",
                launch=self.store.preference("desktop_launch") == "1",
                marker=self.control_marker_allowed(profile, mode),
            )
            + "\n\n"
            + clock_note()
            + (f"\n\n{note}" if (note := self.mind_note()) else "")
            + (f"\n\n{line}" if (line := self.inner_note(prompt, profile)) else "")
            + (f"\n\n{line}" if (line := self.window_line(prompt, profile, quick_prompt)) else "")
            + (f"\n\n{line}" if (line := self.quick_line(prompt, profile, quick_prompt)) else "")
            + (f"\n\n{drafts.INSTRUCTION}" if drafts.wanted(prompt) else "")
            + (f"\n\n{DRAWINGS}" if wants_drawing(prompt) else ""),  # Only when it could help
            memory_context=memory_context,
        )
        api.effort = self.store.preference("think_effort", "")
        if not profile.local and (self.conversation, profile.endpoint) not in self.cloud_consents:
            if quick_prompt is not None:
                self.island.open_chat()
            if not self.confirm(
                self.t("allow_title"),
                self.t("allow_body", host=urlsplit(profile.endpoint).netloc),
                self.t("allow"),
            ):
                return
        research = None
        decision = decide(prompt, mode)
        if (
            decision == "search"
            and (ASKS_TO_SEARCH.search(prompt) or RECENT.search(prompt) or "https://" in prompt)
            and self.store.preference("web_consent", "0") != "1"
            and not self.web_declined
        ):
            # The question needs the web (the user asked to search, or it is about prices or news).
            # Staying silent and answering from memory looks like a search that never happened, so ask.
            if quick_prompt is not None:
                self.island.open_chat()
            if self.confirm(self.t("web_ask_title"), self.t("web_ask_body"), self.t("web_ask_yes")):
                self.store.set_preference("web_consent", "1")
                self.refresh_dashboard()
            else:
                self.web_declined = True
        if decision != "skip" and self.store.preference("web_consent", "0") == "1":
            research = self.research_for(decision, mode)
        ordinary_turns = []
        desktop_turn = False
        allow_saved_history = self.may_share_memories(profile)
        saved_turns = self.store.messages(self.conversation, limit=30)
        for message in saved_turns:
            if message.status in {
                home_iot.LOCAL_STATUS,
                project_tasks.LOCAL_STATUS,
                screen_ask.LOCAL_STATUS,
            }:
                continue
            if message.role == "user":
                earlier = desktop_command(message.content)
                desktop_turn = earlier is not None and earlier.action != "maybe"
            if message.status == remembered.LOCAL_RECALL:
                if allow_saved_history and not desktop_turn:
                    ordinary_turns.append(replace(message, status="complete"))
            elif not (desktop_turn or message.status == GAME_STATUS):
                ordinary_turns.append(message)
            elif message.role == "user":
                # The user's own words, so that "that one" has something to mean
                ordinary_turns.append(replace(message, status="complete"))
            else:
                add_machine_reply(ordinary_turns, message.content, profile.local)
        if scoped_window:
            ordinary_turns.extend(self.voice.window_turns)
        hint = ""
        if (
            ordinary_turns
            and ordinary_turns[-1].role == "assistant"
            and ordinary_turns[-1].status == "complete"
            and (
                scoped_window
                or saved_turns
                and ordinary_turns[-1].content == saved_turns[-1].content
            )
        ):
            hint = asking.follow_up_hint(ordinary_turns[-1].content, prompt)
        context = chat_context(ordinary_turns, prompt + hint)
        # For the model only; the chat keeps what the user typed.
        if hint := drawing_hint(prompt) or brevity.full_hint(prompt):
            context[-1] = replace(context[-1], content=context[-1].content + hint)
        if profile.local and self.store.preference("memory_on", "1") == "1":
            if continuity.refers_back(prompt, not saved_turns):
                if note := self.earlier_chat_note():
                    context[-1] = replace(context[-1], content=context[-1].content + note)
            known = [item.text for item in self.store.memory_items()]
            if hint := remembered.near_question(known, prompt):
                context[-1] = replace(context[-1], content=context[-1].content + hint)
        return profile, api, context, research

    def earlier_chat_note(self) -> str:
        """The end of the chat before this one, for a model on this PC."""
        for chat in self.store.conversations():
            if chat.id != self.conversation:
                if note := continuity.earlier_note(self.store.messages(chat.id, limit=12)):
                    return note
        return ""

    def show_research_step(self, step):
        if self.closing:
            return
        self.research_state = step if step not in ("web_ready", "web_unavailable") else ""
        self.events.append((datetime.now().strftime("%H:%M:%S"), step))
        self.status.setText(self.t(step))
        self.island.set_state(step)
        self.refresh_controls()

    def show_delta(self, text: str) -> None:
        if self.closing:
            return
        if self.island.state != "streaming":
            self.research_state = ""
            self.island.set_state("streaming")
            self.status.setText(self.t("streaming"))
            self.refresh_controls()
        self.parts.append(text)
        if not self.update_stream.isActive():
            self.update_stream.start()

    def show_typing(self, text) -> None:
        """Bouncing dots in Fairy's empty reply until the first words arrive."""
        bubble = text.parentWidget()
        dots = TypingDots(self.colors.accent, moving=self.motion_enabled, parent=bubble)
        bubble.layout().insertWidget(1, dots)
        dots.show()  # A widget added to a bubble already on screen is not shown by itself
        text.typing = dots
        text.hide()  # An empty text box would add a blank line under the dots

    def hide_typing(self, text) -> None:
        dots = getattr(text, "typing", None)
        if dots is not None:
            text.typing = None
            dots.hide()
            dots.deleteLater()
            text.show()

    def flush_stream(self) -> None:
        if self.active_message is not None:
            self.hide_typing(self.active_message)
            scroll = self.scroll.verticalScrollBar()
            follow = scroll.maximum() - scroll.value() < 42
            chunk = "".join(self.parts)
            self.streamed += chunk
            started = time.perf_counter()
            self.active_message.display(self.streamed, markdown=True, streaming=True)
            # A long reply takes longer to lay out each time: wait longer so typing stays smooth.
            slow = int((time.perf_counter() - started) * 4000)
            self.update_stream.setInterval(min(400, max(45, slow)))
            self.island.append_reply(chunk)
            self.parts.clear()
            if follow:
                self.scroll_to_end()

    def timeline(self) -> Timeline:
        return Timeline(self.store, self.code_data_dir())

    def note_step(self, text: str, number: int, _total: int) -> None:
        """Keep what screen control did. Other progress (reading files) uses the same signal."""
        if self.worker is None or not self.worker.desktop:
            return
        history = self.timeline()
        if number <= 1:
            history.goal(self.turn_prompt)
        history.step(text)

    def character_for(self, prompt: str):
        """A line of Fairy's own for this question's answer, chosen once the answer is known."""
        humor = self.persona.humor
        if humor == "off":
            return None

        def line(reply: str) -> str:
            lines = fairy_character.load_lines(self.store.folder)
            return fairy_character.pick(
                prompt,
                reply,
                humor,
                lines,
                self.character_dice,
                self.said_lines,
                mood=mood,
                closeness=closeness,
                playful=playful,
            )

        mind_on = self.store.preference("mind_on", "1") == "1"
        mood = self.feeling if mind_on else "calm"
        closeness = self.mind.closeness if mind_on else 0.0
        playful = self.mind.playful_factor if mind_on else 1.0

        return line

    def load_local_model(self) -> None:
        """Load Fairy's own model ahead of the first question, when the user switched that on."""
        if self.profile.provider is Provider.FAIRY:
            preload(shared(), self.profile.model, self.preload_cancel)

    def note_local_result(self, state: str, result) -> None:
        """Offer the local model after a model on this PC could not answer."""
        if state == "complete":
            self.local_failed = False
        elif state == "error" and self.profile.local:
            broken = {Failure.UNAVAILABLE}
            if self.profile.provider is Provider.FAIRY:
                broken |= {Failure.ENGINE, Failure.MODEL}
            self.local_failed = result in broken

    def note_outcome(self, state: str) -> None:
        """How a job on the PC or on code went: felt, and an app that really opened is counted."""
        worker = self.worker
        if not (worker.desktop or worker.code) or state not in ("complete", "error"):
            return
        worked = state == "complete" and not worker.desktop_failed
        now = datetime.now()
        if self.store.preference("mind_on", "1") == "1":
            self.mind.finished(worked, now)
            self.refresh_feeling()
        plan = worker.desktop[0] if worker.desktop else None
        if (
            worked
            and plan is not None
            and plan.action in {"launch", "website", "search"}
            and self.store.preference("habits_on", "1") == "1"
        ):
            self.habits.note(plan.target, now)

    def refresh_feeling(self) -> None:
        """The mood the eye and Fairy's own lines follow."""
        on = self.store.preference("mind_on", "1") == "1"
        self.feeling = self.mind.feel(datetime.now()).mood if on else "calm"

    def tick_mind(self) -> None:
        try:
            self.refresh_feeling()
            if not self.offer_habit():
                self.offer_nudge()
        except FairyError as error:
            self.say_error(error)

    def can_interrupt(self) -> bool:
        """False while the user is busy, typing, answering, away, or watching something full screen."""
        if (
            self.guessed
            or self.ask_goal
            or self.island.question is not None
            or self.input.toPlainText().strip()
            or self.island.entry.text().strip()
        ):
            return False
        facts = self.companion.facts()
        facts.update(enabled=True, has_model=True, online=False, quiet_full_screen=True)
        return not blocked(**facts)

    def offer_nudge(self, now: datetime | None = None) -> str | None:
        """A short message of her own from a wish (company, curiosity, helping). Off unless the user switched it on."""
        now = now or datetime.now()
        if (
            self.store.preference("mind_on", "1") != "1"
            or self.store.preference("initiative_on", "0") != "1"
            or not self.can_interrupt()
        ):
            return None
        rested = self.last_nudge is None or (now - self.last_nudge).total_seconds() >= 4 * 3600
        event = self.inner.pending(now.date()) if rested and self.inner_on() else None
        if event is not None and event["due"] < now.date().isoformat():  # Its day is over
            self.last_nudge = now
            self.inner.asked(event)
            self.island.say_notice(self.t("inner_how_was", said=event["said"]), 8000)
            return "followup"
        kind = self.mind.initiative(now, self.last_nudge)
        if kind is None:
            return None
        self.last_nudge = now
        text = mind_style.nudge(kind, self.t.language)
        self.island.say_notice(text)
        return kind

    def mood_pace(self, speed: float) -> float:
        if self.store.preference("mind_on", "1") != "1":
            return speed
        return mind_style.pace(self.mind.feel(datetime.now()), speed)

    def mind_note(self) -> str:
        """Tone for the model from her feelings and how close she is to the user; "" when off."""
        if self.store.preference("mind_on", "1") != "1":
            return ""
        return mind_style.style_note(self.mind.feel(datetime.now()), self.mind.traits)

    def inner_on(self) -> bool:
        preference = self.store.preference
        return preference("mind_on", "1") == "1" and preference("inner_on", "1") == "1"

    def inner_note(self, prompt: str, profile) -> str:
        """What goes on between chats: a thing to ask about, her tastes, a lesson. "" when off."""
        if not self.inner_on():
            return ""
        # What the user said goes only where memories may go
        share = self.store.preference("memory_on", "1") == "1" and self.may_share_memories(profile)
        return self.inner.note(prompt, datetime.now(), events=share)

    def offer_habit(self, now: datetime | None = None) -> bool:
        """Ask whether to open what the user usually opens about now. Nothing opens without a yes."""
        if self.store.preference("habits_on", "1") != "1" or not self.can_interrupt():
            return False
        name = self.habits.offer(now or datetime.now())
        if not name:
            return False
        phrase = f"เปิด {name}"
        meant = desktop_command(phrase)
        if meant is None or meant.action not in {"launch", "website"}:
            return False
        self.guessed = guess.Guess("", phrase, ask=self.t("habit_ask", name=name), habit=name)
        text = asking.compose(self.guessed.question, ["ใช่", "ไม่"])
        self.conversation = self.store.add_remark(self.conversation, text)
        self.refresh_history()
        if self.stack.currentIndex() == 1:
            self.render_chat()
        self.island.show_question(asking.parse(text))
        return True

    def routine_answer(self, name, argument):
        """Chat commands for saving and repeating screen steps: a text to show, or (goal, steps) to repeat."""
        if name == "list":
            rows = self.store.routines()
            return "\n".join(
                f"{n}. {row[0]} · {len(row[2])} {self.t('routine_steps')}"
                for n, row in enumerate(rows, 1)
            ) or self.t("routine_none")
        if name == "delete":
            self.store.delete_routine(argument)
            return self.t("routine_deleted", name=argument)
        if name == "save":
            if self.last_routine is None:
                return self.t("routine_nothing")
            self.store.save_routine(argument, *self.last_routine)
            return self.t("routine_saved", name=argument, count=len(self.last_routine[1]))
        found = next((row for row in self.store.routines() if row[0] == argument), None)
        return (found[1], found[2]) if found else self.t("routine_unknown", name=argument)

    def folder_index_file(self) -> Path:
        return self.code_data_dir().parent / "folder_index.sqlite3"

    def tidy_memories(self) -> str:
        """Find memories that say the same thing and, after a yes, delete the weaker of each pair."""
        pairs = memory_care.duplicates(self.store.memory_items())
        if not pairs:
            return self.t("tidy_none")
        shown = "\n".join(f"• {drop.text}" for _, drop in pairs[:5])
        if not self.confirm(
            self.t("tidy_title"),
            self.t("tidy_body", count=len(pairs), shown=shown),
            self.t("tidy_yes"),
        ):
            return self.t("tidy_declined")
        for _, drop in pairs:
            self.store.delete_memory(drop.id)
        return self.t("tidy_done", count=len(pairs))

    def folder_answer(self, name, argument) -> str:
        """The chat commands for searching one folder's text files. The index is a local file; nothing is sent anywhere."""
        index = folder_index.FolderIndex(self.folder_index_file())
        try:
            if name == "forget":
                index.forget()
                return self.t("folder_forgotten")
            if name == "search":
                hits = index.search(argument)
                return "\n".join(
                    f"{n}. {h.path}\n   {h.snippet}" for n, h in enumerate(hits, 1)
                ) or self.t("folder_none")
        finally:
            index.close()
        root = Path(argument)
        if not root.is_dir():
            return self.t("folder_missing", path=argument)
        index_file = self.folder_index_file()

        async def work():
            import asyncio

            def run():
                found = folder_index.FolderIndex(index_file)
                try:
                    return found.build(root)
                finally:
                    found.close()

            report = await asyncio.to_thread(run)
            return self.t("folder_done", count=report.indexed, skipped=report.skipped)

        worker = RequestWorker(work(), self)
        worker.outcome.connect(
            lambda state, text: None if self.closing else self.island.say_notice(text)
        )
        worker.finished.connect(worker.deleteLater)
        self.folder_worker = worker
        worker.start()
        return self.t("folder_started", path=argument)

    def name_chat(self, conversation) -> None:
        """Ask the model for a short name once a new chat has its first reply. The chat keeps its first question on any failure."""
        if self.store.preference("auto_title", "1") != "1":
            return
        try:
            found = self.store.untitled(conversation)
            if found is None:
                return
            old = " ".join(found[0].split())[:72]
            profile = Profile.checked(
                self.profile.provider, self.profile.endpoint, self.profile.model
            )
            api = ChatProvider(profile, self.credentials.read(profile))
        except FairyError:
            return
        api.kind = "title"

        async def work():
            return await titles.make(api, *found)

        worker = RequestWorker(work(), self)
        worker.outcome.connect(
            lambda state, title: self.chat_named(conversation, old, state, title, api)
        )
        worker.finished.connect(worker.deleteLater)
        self.title_worker = worker
        worker.start()

    def chat_named(self, conversation, old, state, title, api) -> None:
        if self.closing:
            return
        try:
            self.store.record_usage(list(api.calls))
            if state == "complete" and title and self.store.retitle(conversation, old, title):
                self.refresh_history()
        except FairyError:
            pass  # The first question stays as the name

    def finalize(self, state: str, result) -> None:
        if self.closing:
            return
        assert self.response_id is not None and self.worker is not None
        self.note_local_result(state, result)
        self.note_outcome(state)
        if self.worker.desktop:
            self.timeline().result(f"{self.t(state)}: {self.worker.answer()}")
        self.update_stream.stop()
        if self.active_message is not None:
            self.hide_typing(self.active_message)
        previous = self.scroll.verticalScrollBar()
        follow = previous.maximum() - previous.value() < 42
        content = self.worker.answer()
        sources = self.worker.sources if state == "complete" else ()
        question = asking.parse(content) if state == "complete" and self.turn_can_ask else None
        self.research_state = ""
        status = "web_unavailable" if state == "complete" and self.worker.research_failed else state
        self.status.setText(self.t.error(result) if state == "error" else self.t(status))
        reveal_label(self.status, self.motion_enabled)
        saved_state = ""
        try:
            saved_state = (
                remembered.LOCAL_RECALL
                if state == "complete" and self.worker.private_recall
                else state
            )
            if state == "complete" and self.worker.local_project:
                saved_state = project_tasks.LOCAL_STATUS
            if state == "complete" and self.worker.scoped_window:
                saved_state = screen_ask.LOCAL_STATUS
            if state == "complete" and self.worker.home_query:
                saved_state = home_iot.LOCAL_STATUS
            if state == "complete" and self.response_id in self.game_turns:
                saved_state = GAME_STATUS
            record = (
                self.worker.project_record
                if state == "complete" and not self.worker.cancelled
                else None
            )
            self.store.finish_turn(
                self.response_id, content, saved_state, sources=sources, project_record=record
            )
            if record:
                self.status.setText(self.t("project_saved"))
            if state == "complete" and not self.worker.cancelled and self.worker.project:
                self.last_project_check = (
                    self.conversation,
                    self.worker.project[7],
                    self.worker.project[2],
                )
            calls = list(getattr(self.worker.provider, "calls", ()))
            self.store.record_usage(calls, self.response_id)
            if self.stack.currentIndex() == 2:
                self.usage_page.refresh()
        except FairyError as error:
            self.say_error(error)
            calls = []
        if state == "complete" and saved_state == "complete" and not self.worker.cancelled:
            self.name_chat(self.conversation)
        if (
            self.worker.desktop
            and self.worker.desktop[0].action == "agent"
            and self.worker.replay_steps is None
        ):
            self.last_routine = None
            if state == "complete" and not self.worker.desktop_failed:
                kept = routines.from_log(
                    self.worker.routine_steps,
                    lambda text: bool(RISKY.search(text) or SECRET.search(text)),
                )
                if kept:
                    self.last_routine = (self.worker.desktop[0].target, kept)
        if self.worker.route_events:
            try:
                self.store.record_routes(self.worker.route_events)  # Even a stopped job taught which way works
            except (FairyError, sqlite3.Error):
                pass
        if state == "complete" and self.worker.desktop_outcomes:
            try:
                self.store.record_desktop_lessons(self.worker.desktop_outcomes)
            except FairyError:
                pass  # Optional feedback cannot invalidate an already completed task.
        if self.active_message is not None:
            self.show_usage_line(self.active_message, calls_usage(calls))
            if state == "complete":
                self.show_memory_line(self.active_message)
            self.show_escalation(self.active_message, content, state, calls_usage(calls))
            if state != "complete":
                content += ("\n\n" if content else "") + self.t(state)
            shown = content
            if question is not None:
                shown = self.question_text(question)
            elif state == "complete" and (found := asking.parse(content)):
                shown = asking.as_text(found)  # A second question in a row is only text
            self.active_message.display(shown, markdown=state == "complete")
            if state == "complete":
                self.show_draft(self.active_message, content)
            if question is not None:
                self.show_question(self.active_message, question)
                if self.worker.desktop and self.worker.desktop[0].action == "agent":
                    self.ask_goal = self.worker.desktop[0].target
                    self.ask_context = self.worker.screen_context
                if self.worker.code:
                    self.code_goal = self.worker.code[1]
            append_sources(
                self.active_message,
                sources if self.worker.local_project else self.visible_sources(sources),
                self.t,
            )
            if self.worker.desktop_image:
                self.show_desktop_image(self.active_message, self.worker.desktop_image)
            self.last_reply = self.active_message
            self.active_message = None
        self.events.append((datetime.now().strftime("%H:%M:%S"), state))
        self.island.finish_reply(
            state,
            tail="".join(self.parts),
            sources=sources if self.worker.local_project else self.visible_sources(sources),
            question=question,
        )
        self.island.set_state(state)
        self.voice.turn_result = content if state == "complete" else None
        if state == "complete" and self.worker.scoped_window and self.voice.window_target:
            self.voice.window_turns.extend(
                (Message("user", self.turn_prompt), Message("assistant", content))
            )
            self.voice.window_turns[:] = self.voice.window_turns[-4:]
        reading_aloud = self.store.preference("voice_read_all") == "1" or (
            self.voice.voice_turn and self.store.preference("voice_tts") == "1"
        )
        if (
            self.reply_sound
            and state == "complete"
            and content.strip()
            and not (reading_aloud or self.worker.research_failed or self.worker.desktop)
        ):
            play_reply_sound()
        if state == "complete" and not (self.worker.research_failed or self.worker.desktop):
            self.seen_endpoints.add(self.profile.endpoint)
        if state == "complete":
            self.learn_from_turn(content)
        self.refresh_dashboard()
        self.response_id = None
        self.parts.clear()
        if follow:
            self.scroll_to_end()

    def request_finished(self) -> None:
        if self.closing:
            return
        self.camera.hands.mcp_end()
        self.desktop_held = False
        alert = ""
        if self.worker is not None:
            alert = getattr(self.worker, "alert", "")
            self.worker.deleteLater()
            self.worker = None
        self.motion_enabled = self.quality != "Eco" and self.store.preference("motion", "1") == "1"
        self.drop_temp_files()
        self.voice.finished()
        self.island.clear_live()
        if alert:
            self.island.set_attention(alert)
        self.island.sync()
        self.island.eye.start_motion()
        self.refresh_controls()

    def show_desktop_image(self, browser, data):
        source = QImage.fromData(data)
        if source.isNull():
            return
        width = min(840, max(200, browser.viewport().width() - 12))
        image = source.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)
        picture = QTextImageFormat()
        picture.setName("fairy-desktop:/screenshot")
        document = browser.document()
        document.addResource(QTextDocument.ResourceType.ImageResource, QUrl(picture.name()), image)
        cursor = QTextCursor(document)
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertBlock()
        cursor.insertImage(picture)

    def toggle_mic(self) -> None:
        """Quick action: open the microphone to wait for the name, or close it."""
        if self.voice.process and self.voice.armed:
            self.voice.stop()
        else:
            self.voice.start(True)
        self.island.sync()

    def toggle_desktop_control(self) -> None:
        """Quick action: allow or forbid screen control without opening Settings."""
        enabled = self.store.preference("desktop_control") != "1"
        self.store.set_preference("desktop_control", "1" if enabled else "0")
        if not enabled and self.store.preference("desktop_launch") != "1":
            desktop_host.release_idle()
        self.load_preferences()
        self.refresh_controls()
        self.refresh_dashboard()
        self.island.sync()

    def toggle_web(self) -> None:
        """Quick action: switch between searching the web and staying offline."""
        offline = self.store.preference("web_mode", "auto") != "offline"
        self.store.set_preference("web_mode", "offline" if offline else "auto")
        self.refresh_controls()
        self.refresh_dashboard()
        self.island.sync()

    def stop_response(self) -> None:
        if self.voice_window_worker is not None:
            self.voice_window_worker.cancel()
        if self.deck_worker is not None:
            self.deck_worker.cancel()
        if self.worker is not None:
            self.worker.cancel()
        if self.approval_dialog is not None:
            self.approval_dialog.reject()  # Stopping is never a yes

    def busy(self) -> bool:
        jobs = (self.worker, self.deck_worker, self.voice_window_worker)
        return any(job is not None for job in jobs)

    def status_report(self) -> str:
        """How far the running job is, from what the program knows; no model is asked."""
        if not self.busy():
            return self.t("voice_busy_nothing")
        worker, island, parts = self.worker, self.island, []
        if worker is not None and worker.pending is not None:
            parts.append(self.t("status_approval"))
        if (
            worker is not None
            and worker.desktop
            and worker.desktop_paused
            and not self.desktop_held
        ):
            parts.append(self.t("status_paused"))
        if worker is None and self.deck_worker is not None:
            parts.append(self.deck_progress or self.t("deck_started"))
        elif island.live:
            parts.append(island.live)
        elif worker is None:
            parts.append(self.t("look_taking"))
        elif island.state != "desktop_paused":  # The pause itself is reported above
            parts.append(self.t(island.state))
        if not parts:
            parts.append(self.t("status_working"))
        number, total = island.step
        if total > 0:
            parts.append(self.t("status_step", n=number, total=total))
        if worker is not None and island.task_clock.isValid():
            parts.append(self.t("status_elapsed", seconds=island.task_clock.elapsed() // 1000))
        return " · ".join(parts)

    def toggle_hand_control(self) -> None:
        """Arm, explicitly start when palm resume is off, or stop running hand control."""
        hands = self.camera.hands
        if hands.island_can_resume():
            hands.resume()
            if not hands.controller.paused:
                self.island.clear_notice()
        elif hands.enabled:
            hands.emergency_stop()
        elif self.camera.state != "live" and self.camera.open_and_wait("Fairy Island") != "live":
            self.island.say_notice("เปิดกล้องไม่ได้")
        elif hands.enable("Fairy Island") and hands.island_can_resume():
            self.island.say_notice(self.t("island_hand_manual_start"))

    def run_hand_command(self, action: str) -> str:
        """A spoken or typed hand-control command. Returns what to tell the user."""
        hands = self.camera.hands
        if action == "on":
            if hands.enabled:
                return "โหมดควบคุมด้วยมือเปิดอยู่แล้ว"
            if self.camera.state != "live" and self.camera.open_and_wait("คำสั่งเสียง") != "live":
                return "เปิดกล้องไม่ได้ จึงเปิดโหมดควบคุมด้วยมือไม่ได้"
            if not hands.enable("คำสั่งเสียง"):
                return "ยังเปิดโหมดควบคุมด้วยมือไม่ได้ (ดูข้อความในหน้ากล้อง)"
            return (
                "เปิดโหมดควบคุมด้วยมือแล้ว เริ่มแบบหยุดชั่วคราว "
                + (
                    "กดรูปมือบน Island หรือกดเริ่มต่อในหน้ากล้อง "
                    if hands.island_can_resume()
                    else "แบมือค้างไว้หรือกดเริ่มต่อในหน้ากล้อง "
                )
                + ("(โหมดซ้อม เมาส์จริงยังไม่ขยับ)" if hands.dry_run else "")
            ).strip()
        if action in ("off", "stop_screen"):
            was = hands.enabled
            if was:
                hands.emergency_stop()
            stopped = False
            if action == "stop_screen" and self.worker is not None and self.worker.desktop:
                self.stop_response()
                stopped = True
            if stopped:
                return "หยุดควบคุมหน้าจอแล้ว"
            return "ปิดโหมดควบคุมด้วยมือแล้ว" if was else "โหมดควบคุมด้วยมือปิดอยู่"
        if not hands.enabled:
            return "ต้องเปิดโหมดควบคุมด้วยมือก่อน"
        value = hands.adjust_sensitivity(
            SENSITIVITY_STEP if action == "faster" else -SENSITIVITY_STEP
        )
        return f"ปรับความไวเมาส์เป็น {value:g} เท่า"

    def stop_desktop_control(self) -> None:
        """The global stop key: end a running screen-control turn, whatever has the focus."""
        if self.worker is not None and self.worker.desktop:
            self.stop_response()

    def pause_desktop(self):
        if self.worker and self.worker.desktop:
            self.set_desktop_paused(not self.worker.desktop_paused)

    def set_desktop_paused(self, paused: bool) -> bool:
        """Pause or resume screen control because the user said so. False when there is none."""
        if self.worker is None or not self.worker.desktop:
            return False
        self.desktop_held = False
        if self.worker.desktop_paused != paused:
            self.worker.toggle_desktop_pause()
            self.refresh_controls()
        return True

    def hold_desktop(self) -> None:
        """Wait before the next screen step while the user is saying what they want."""
        if self.worker is None or not self.worker.desktop or self.worker.desktop_paused:
            return
        self.set_desktop_paused(True)
        self.desktop_held = True

    def release_desktop(self) -> None:
        held, self.desktop_held = self.desktop_held, False
        if held:
            self.set_desktop_paused(False)

    def say_error(self, error: FairyError) -> None:
        self.status.setText(self.t.error(error.code))

    def closeEvent(self, event) -> None:
        if self.update_worker is not None:
            self.update_worker.cancel()
            self.update_worker.wait(2000)
        if self.voice_window_worker is not None:
            worker, self.voice_window_worker = self.voice_window_worker, None
            worker.cancel()
            worker.wait(1500)
        self.orb.shutdown()
        if getattr(self, "web_window", None) is not None:
            self.web_window.close()
            self.web_window.shutdown()
        if getattr(self, "workroom", None) is not None:
            self.workroom.close()
        self.beat.set_active(False)
        self.camera.shutdown()  # The camera is given back before anything else
        self.hand_hud.close_hud()
        self.minecraft_page.shutdown()  # The bot leaves the game with Fairy
        if self.deck_worker is not None:
            self.deck_worker.cancel()
            self.deck_worker.wait(2000)
        self.media.stop()
        self.celebrations.close()
        self.companion.stop()
        self.stop_key.unregister()
        self.screen_key.unregister()
        self.quick_key.unregister()
        self.close_translation()
        self.clear_ar()
        if self.ar_view is not None:
            self.ar_view.close()
        if self.holo is not None:
            self.holo.close()
        if self.worker is not None:
            self.worker.cancel()
            self.worker.wait()
            if self.response_id is not None:
                try:
                    self.store.finish_turn(
                        self.response_id, self.worker.answer(), self.worker.state
                    )
                except FairyError as error:
                    self.say_error(error)
                    event.ignore()
                    return
        self.closing = True
        self.phone.stop()
        # Requests still running (memory picking and the like) must end before the window goes.
        for job in self.findChildren(RequestWorker):
            if job.isRunning():
                job.blockSignals(True)  # Their answers have nowhere to go now
                job.cancel()
                job.wait(2000)
        for path in list(self.temp_paths):
            screen_ask.discard(path)
        self.update_stream.stop()
        self.voice.stop()
        self.preload_cancel.set()
        shared().close()  # Fairy's own model engine leaves with it
        desktop_host.shutdown()
        self.island.close()
        if self.tray is not None:
            self.tray.hide()
        event.accept()
        app = QApplication.instance()
        if not app.quitOnLastWindowClosed():  # The app stays while hidden, so end it here
            app.exit(0)
