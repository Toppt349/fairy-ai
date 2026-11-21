from collections import deque
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import (
    QColor,
    QIcon,
    QImage,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QShortcut,
    QTextCursor,
    QTextDocument,
    QTextImageFormat,
)
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QScrollArea,
    QSizeGrip,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .appearance import DARK, LIGHT, stylesheet
from .core import FairyError, Message, Profile, Provider, chat_context
from .credentials import Credentials
from .desktop_control import command as desktop_command
from .desktop_control import shared as desktop_host
from .island import FairyIsland
from .mascot import eye_image
from .material import apply_backdrop
from .model_browser import ModelBrowser
from .providers import ChatProvider
from .reply_sound import play_reply_sound
from .research import KEY_PROFILES, Research, decide
from .settings import Settings
from .storage import Storage
from .strings import Strings
from .voice_ui import Voice
from .widgets import (
    ChatInput,
    Hero,
    RenderedMessage,
    TitleBar,
    append_sources,
    button,
    fade_in,
    label,
    reveal_label,
)
from .worker import ChatWorker
from .workspace import Hardware, memory, navigation


class MainWindow(QWidget):
    def __init__(self, store: Storage, credentials: Credentials) -> None:
        super().__init__()
        self.store = store
        self.credentials = credentials
        self.conversation: int | None = None
        self.cloud_consents: set[tuple[int, str]] = set()
        self.worker: ChatWorker | None = None
        self.response_id: int | None = None
        self.closing = False
        self.active_message: RenderedMessage | None = None
        self.parts: list[str] = []
        self.research = Research()
        self.research_state = ""
        self.events = deque(maxlen=80)
        self.recent_files = deque(maxlen=6)
        self.seen_endpoints = set()
        self.update_stream = QTimer(self, interval=45, singleShot=True)
        self.update_stream.timeout.connect(self.flush_stream)

        self.setObjectName("window")
        self.setWindowTitle("Fairy AI")
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setMinimumSize(800, 455)
        available = self.screen().availableGeometry()
        self.resize(min(1120, available.width()), min(730, available.height()))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowIcon(QIcon(eye_image()))
        self.load_preferences()
        self.island = FairyIsland(self)
        self.voice = Voice(self)
        self.build()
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

    def load_preferences(self) -> None:
        self.reply_sound = self.store.preference("reply_sound", "1") == "1"
        self.motion_enabled = self.store.preference("motion", "1") == "1"
        self.quality = self.store.preference("quality", "Balanced")
        self.glass_alpha = int(self.store.preference("glass", "245"))
        self.motion_enabled = self.motion_enabled and self.quality != "Eco"
        self.t = Strings(self.store.preference("language", "th"))
        self.persona = self.store.persona()
        self.colors = LIGHT if self.store.preference("theme") == "light" else DARK
        provider = Provider(self.store.preference("provider", Provider.LM_STUDIO))
        self.profile = self.store.profile(provider)
        self.setStyleSheet(stylesheet(self.colors))

    def build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)
        root.addWidget(self.title_bar())

        body = QHBoxLayout()
        body.setSpacing(0)
        root.addLayout(body, 1)
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(236)
        body.addWidget(sidebar)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(17, 23, 17, 18)
        side.setSpacing(12)
        self.workspace = label("", muted=True)
        side.addWidget(self.workspace)
        self.home_link = button("", nav=True)
        self.home_link.clicked.connect(lambda: self.navigate("home"))
        side.addWidget(self.home_link)
        self.explore = button("", nav=True)
        side.addWidget(self.explore)
        self.new = button("", primary=True)
        self.new.clicked.connect(self.new_chat)
        side.addWidget(self.new)
        side.addSpacing(12)
        self.history = label("", muted=True)
        side.addWidget(self.history)
        self.search = QLineEdit()
        self.search.textChanged.connect(self.refresh_history)
        side.addWidget(self.search)
        self.conversations = QListWidget()
        self.conversations.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.conversations.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.conversations.currentItemChanged.connect(self.select_chat)
        side.addWidget(self.conversations, 1)
        self.remove = button("", flat=True)
        self.remove.clicked.connect(self.delete_chat)
        side.addWidget(self.remove)
        self.island_toggle = button("Fairy Island")
        self.island_toggle.setCheckable(True)
        self.island_toggle.toggled.connect(self.toggle_island)
        side.addWidget(self.island_toggle)
        self.settings = button("")
        self.settings.clicked.connect(self.open_settings)
        side.addWidget(self.settings)

        self.pane = pane = QVBoxLayout()
        pane.setContentsMargins(28, 19, 28, 12)
        pane.setSpacing(14)
        body.addLayout(pane, 1)
        header = QHBoxLayout()
        self.heading = label("", heading=True)
        header.addWidget(self.heading)
        header.addStretch()
        self.mode = label("", accent=True)
        header.addWidget(self.mode)
        self.model = button("")
        self.model.clicked.connect(self.open_settings)
        header.addWidget(self.model)
        pane.addLayout(header)

        self.stack = QStackedWidget()
        pane.addWidget(self.stack, 1)
        self.stack.addWidget(self.welcome_page())
        self.stack.addWidget(self.chat_page())
        pane.addWidget(self.composer_card())
        footer = QHBoxLayout()
        self.hint = label("", muted=True)
        self.mic_status = button("", flat=True)
        self.mic_status.setCheckable(True)
        self.mic_status.clicked.connect(self.voice.options)
        footer.addWidget(self.mic_status)
        footer.addWidget(self.hint)
        footer.addStretch()
        self.grip = QSizeGrip(self)
        footer.addWidget(self.grip)
        pane.addLayout(footer)
        self.refresh_language()
        self.refresh_history()
        self.refresh_controls()

    def focus_island(self):
        self.island_toggle.setChecked(True)
        self.island.show()
        self.island.expand(True)
        self.island.activateWindow()
        self.island.entry.setFocus()

    def paintEvent(self, event):
        painter = QPainter(self)
        gradient = QLinearGradient(0, 0, self.width(), self.height())
        for point, value in (
            (0.0, self.colors.shell),
            (0.62, self.colors.sidebar),
            (1.0, self.colors.hero_end),
        ):
            tone = QColor(value)
            tone.setAlpha(255 if self.quality == "Eco" else self.glass_alpha)
            gradient.setColorAt(point, tone)
        painter.fillRect(self.rect(), gradient)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = self.height() < 620
        gutter = max(18, (self.width() - 236 - 1180) // 2)
        self.pane.setContentsMargins(gutter, 8 if compact else 20, gutter, 8)
        self.pane.setSpacing(7 if compact else 14)
        self.hero.layout().setContentsMargins(25, 10 if compact else 36, 25, 10 if compact else 36)
        self.intro.setVisible(not compact)
        self.detail_panel.setVisible(not compact)
        self.hero.setMinimumHeight(0 if compact else min(350, int(self.height() * 0.31)))
        self.welcome.setStyleSheet("font-size: 32px;" if compact else "")
        self.input.setFixedHeight(40 if compact else 58)

    def showEvent(self, event):
        super().showEvent(event)
        # Windows may open the main window on another monitor without a later screen change.
        self.island.place(self.island.phase)
        if self.island_toggle.isChecked():
            self.island.show()

    def toggle_island(self, enabled):
        try:
            self.store.set_preference("island", str(int(enabled)))
        except FairyError as error:
            self.say_error(error)
        self.island.setVisible(enabled and self.isVisible())

    def title_bar(self) -> QWidget:
        title = TitleBar()
        title.setObjectName("titlebar")
        title.setFixedHeight(40)
        layout = QHBoxLayout(title)
        layout.setContentsMargins(17, 0, 0, 0)
        layout.setSpacing(0)
        brand = label("FAIRY AI", brand=True, accent=True)
        brand.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(brand)
        layout.addStretch()
        self.chrome = []
        for symbol, key, action in (
            ("−", "minimize", self.showMinimized),
            ("□", "maximize", self.toggle_maximized),
            ("×", "close", self.close),
        ):
            control = button(symbol, chrome=True, flat=True)
            control.setFixedSize(48, 39)
            control.clicked.connect(action)
            self.chrome.append((control, key))
            layout.addWidget(control)
        return title

    def toggle_maximized(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def welcome_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(11)
        self.hero = hero = Hero(self)
        content = QVBoxLayout(hero)
        content.setContentsMargins(32, 35, 30, 35)
        content.setSpacing(11)
        self.welcome = label("", heroTitle=True)
        content.addWidget(self.welcome)
        self.intro = label("", muted=True)
        content.addWidget(self.intro)
        layout.addWidget(hero)
        shortcuts = QHBoxLayout()
        shortcuts.setSpacing(10)
        self.suggestions = {}
        for key in ("draft", "explain", "ideas"):
            item = button("")
            item.clicked.connect(lambda checked=False, name=key: self.suggest(name))
            self.suggestions[key] = item
            shortcuts.addWidget(item, 1)
        layout.addLayout(shortcuts)
        self.cards = QHBoxLayout()
        self.provider_card = button("", card=True)
        self.provider_card.clicked.connect(self.open_settings)
        self.hardware_card = button("", card=True)
        self.hardware_card.clicked.connect(lambda: self.navigate("hardware"))
        self.recent_card = button("", card=True)
        self.recent_card.clicked.connect(self.open_recent)
        for card in (self.provider_card, self.hardware_card, self.recent_card):
            self.cards.addWidget(card, 1)
        layout.addLayout(self.cards)
        self.detail_panel = QWidget()
        detail = QHBoxLayout(self.detail_panel)
        detail.setContentsMargins(0, 0, 0, 0)
        self.activity_card = button("", card=True)
        self.activity_card.clicked.connect(lambda: self.navigate("activity"))
        detail.addWidget(self.activity_card, 1)
        self.files_card = button("", card=True)
        self.files_card.clicked.connect(self.attach_text)
        detail.addWidget(self.files_card, 1)
        layout.addWidget(self.detail_panel)
        layout.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        page.setAutoFillBackground(False)
        scroll.viewport().setAutoFillBackground(False)
        return scroll

    def refresh_dashboard(self):
        self.provider_card.setText(self.t("provider") + "   ↗\n" + str(self.profile.provider))
        ram = memory()
        self.hardware_card.setText(
            self.t("hardware") + "   ↗\n" + (f"RAM   {ram.load}%" if ram else "RAM   —")
        )
        self.activity_card.setText(self.t("activity") + "   ↗\n" + self.t(self.island.state))
        self.files_card.setText(
            self.t("recent_files")
            + "   +\n"
            + (
                self.fontMetrics().elidedText(
                    self.recent_files[-1], Qt.TextElideMode.ElideMiddle, 190
                )
                if self.recent_files
                else self.t("none_files")
            )
        )
        seen = self.profile.endpoint in self.seen_endpoints
        self.provider_card.setToolTip(self.t("seen" if seen else "unverified"))
        records = self.store.conversations()
        self.recent_card.setEnabled(bool(records))
        self.recent_card.setText(
            self.t("recent")
            + "   ↗\n"
            + (
                self.fontMetrics().elidedText(records[0].title, Qt.TextElideMode.ElideRight, 120)
                if records
                else self.t("none_yet")
            )
        )

    def open_recent(self):
        rows = self.store.conversations()
        if rows and self.worker is None:
            self.voice.change_chat()
            self.conversation = rows[0].id
            self.render_chat()
            self.refresh_history()
            self.refresh_controls()

    def navigate(self, route):
        if route == "voice":
            self.voice.options()
        elif route == "hardware":
            dialog = Hardware(self)
            dialog.exec()
            dialog.deleteLater()
        elif route == "models" and self.worker is None:
            dialog = ModelBrowser(self)
            if dialog.exec():
                if "1" not in (
                    self.store.preference("desktop_control"),
                    self.store.preference("desktop_launch"),
                ):
                    desktop_host.release_idle()
                self.load_preferences()
                self.refresh_language()
                self.refresh_controls()
            dialog.deleteLater()
        elif route == "activity":
            dialog = QDialog(self)
            dialog.setWindowTitle(self.t("activity"))
            layout = QVBoxLayout(dialog)
            layout.addWidget(label(self.t("activity"), heading=True))
            layout.addWidget(label(self.t("session"), muted=True))
            rows = QListWidget()
            for stamp, state in reversed(self.events):
                rows.addItem(stamp + "   " + self.t(state))
            if not self.events:
                rows.addItem(self.t("empty_activity"))
            layout.addWidget(rows)
            if self.worker is not None:
                stop = button(self.t("stop"))
                stop.clicked.connect(self.stop_response)
                stop.clicked.connect(dialog.accept)
                self.worker.finished.connect(dialog.accept)
                layout.addWidget(stop)
            dialog.resize(430, 320)
            dialog.exec()
            dialog.deleteLater()
        elif route in {"providers", "settings"}:
            self.open_settings()
        elif route == "mascot":
            self.focus_island()
        elif route == "home":
            self.stack.setCurrentIndex(0)
            self.refresh_dashboard()
            self.heading.setText(self.t("home"))
        elif route == "chat":
            self.render_chat()
            self.input.setFocus()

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
        return self.scroll

    def composer_card(self) -> QWidget:
        card = QWidget()
        card.setObjectName("composeCard")
        compose = QVBoxLayout(card)
        compose.setContentsMargins(11, 9, 11, 9)
        compose.setSpacing(4)
        self.input = ChatInput()
        self.input.submitted.connect(self.send)
        self.input.setObjectName("composer")
        self.input.setAcceptRichText(False)
        self.input.setTabChangesFocus(True)
        self.input.setFixedHeight(58)
        self.input.textChanged.connect(self.refresh_controls)
        compose.addWidget(self.input)
        actions = QHBoxLayout()
        self.status = label("", muted=True)
        self.status.setWordWrap(True)
        self.attach = button("")
        self.attach.clicked.connect(self.attach_text)
        actions.addWidget(self.attach)
        self.talk = button("")
        self.talk.pressed.connect(self.voice.press)
        self.talk.released.connect(self.voice.release)
        actions.addWidget(self.talk)
        actions.addWidget(self.status, 1)
        self.stop = button("")
        self.stop.clicked.connect(self.stop_response)
        self.pause = button("")
        self.pause.clicked.connect(self.pause_desktop)
        actions.addWidget(self.pause)
        actions.addWidget(self.stop)
        self.submit = button("", primary=True)
        self.submit.clicked.connect(self.send)
        actions.addWidget(self.submit)
        compose.addLayout(actions)
        return card

    def attach_text(self):
        file, _ = QFileDialog.getOpenFileName(self, self.t("attach"), "", "Text (*.txt *.md *.csv)")
        if not file:
            return
        path = Path(file)
        try:
            with path.open("rb") as stream:
                data = stream.read(32001)
            addition = "\n[" + path.name + "]\n" + data.decode("utf-8-sig")
            if len(self.input.toPlainText()) + len(addition) > 8000:
                raise ValueError
        except (OSError, ValueError):
            self.status.setText(self.t("file_error"))
            return
        cursor = self.input.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(addition)
        self.recent_files.append(path.name)
        self.refresh_dashboard()
        self.input.setFocus()

    def refresh_language(self) -> None:
        for item, key in (
            (self.workspace, "workspace"),
            (self.history, "history"),
            (self.heading, "chat"),
            (self.settings, "settings"),
            (self.remove, "delete"),
            (self.welcome, "welcome"),
            (self.intro, "intro"),
            (self.hint, "shortcut"),
            (self.submit, "send"),
            (self.stop, "stop"),
        ):
            item.setText(self.t(key))
        self.home_link.setText("⌂    " + self.t("home"))
        self.explore.setText("☰    " + self.t("sections"))
        self.voice.sync()
        previous = self.explore.menu()
        self.explore.setMenu(navigation(self))
        if previous:
            previous.deleteLater()
        self.attach.setText("+   " + self.t("attach"))
        self.refresh_dashboard()
        if self.stack.currentIndex() == 0:
            self.heading.setText(self.t("home"))
        self.hero.eye.schedule()
        self.island.eye.schedule()
        self.island.sync()
        self.island_toggle.setToolTip(self.t("toggle_island"))
        self.island_toggle.setAccessibleName(self.t("toggle_island"))
        self.new.setText("+  " + self.t("new"))
        self.search.setPlaceholderText(self.t("search"))
        self.search.setAccessibleName(self.t("search"))
        self.input.setPlaceholderText(self.t("prompt"))
        self.input.setAccessibleName(self.t("prompt"))
        for item, key in self.chrome:
            item.setToolTip(self.t(key))
            item.setAccessibleName(self.t(key))
        for key, item in self.suggestions.items():
            icon = {"draft": "✎", "explain": "◇", "ideas": "✧"}[key]
            item.setText(icon + "   " + self.t(key))
        self.mode.setText(self.t("local" if self.profile.local else "cloud"))
        self.mode.setVisible(bool(self.profile.endpoint))
        model = self.profile.model
        self.model.setText((model[:34] + "…") if len(model) > 35 else model or self.t("connect"))
        self.model.setToolTip(f"{self.profile.provider}  ·  {model or self.t('unconfigured')}")

    def refresh_controls(self) -> None:
        busy = self.worker is not None
        for widget in (self.new, self.conversations, self.search, self.settings, self.model):
            widget.setEnabled(not busy)
        self.talk.setEnabled(not busy)
        self.remove.setVisible(self.conversation is not None)
        self.remove.setEnabled(not busy)
        self.stop.setVisible(busy)
        desktop = busy and self.worker.desktop is not None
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
            self.t("send" if self.profile.model or desktop_command(self.prompt()) else "connect")
        )
        self.submit.setEnabled(not busy and (not self.profile.model or bool(self.prompt())))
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

    def select_chat(self, item: QListWidgetItem | None, previous=None) -> None:
        if item is not None and self.worker is None:
            self.voice.change_chat()
            self.conversation = item.data(Qt.ItemDataRole.UserRole)
            self.status.clear()
            self.render_chat()
            self.refresh_controls()

    def new_chat(self) -> None:
        if self.worker is not None:
            return
        self.voice.change_chat()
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

    def render_chat(self) -> None:
        while self.feed.count() > 1:
            self.feed.takeAt(0).widget().deleteLater()
        self.heading.setText(self.t("chat"))
        self.stack.setCurrentIndex(int(self.conversation is not None))
        try:
            for message in self.store.messages(self.conversation):
                self.add_message(message)
        except FairyError as error:
            self.say_error(error)
        self.scroll_to_end()

    def add_message(self, message: Message, *, animate=False) -> RenderedMessage:
        bubble = QWidget()
        bubble.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        edge = self.colors.accent if message.role == "assistant" else self.colors.violet
        bubble.setStyleSheet(
            f"QWidget#bubble {{background: {self.colors.surface}; border: 1px solid "
            f"{self.colors.line}; border-left: 2px solid {edge}; border-radius: 13px;}}"
        )
        bubble.setObjectName("bubble")
        layout = QVBoxLayout(bubble)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(5)
        sender = self.t("you") if message.role == "user" else "Fairy"
        header = label(sender, accent=message.role == "assistant", muted=message.role == "user")
        header.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        controls = QHBoxLayout()
        controls.addWidget(header, 1)
        copy = button(self.t("copy"), flat=True)
        controls.addWidget(copy)
        layout.addLayout(controls)
        text = RenderedMessage()
        copy.clicked.connect(lambda: QApplication.clipboard().setText(text.toPlainText()))
        layout.addWidget(text)
        self.feed.insertWidget(self.feed.count() - 1, bubble)
        content = message.content
        if message.status in {"cancelled", "error", "interrupted"}:
            content += ("\n\n" if content else "") + self.t(message.status)
        text.display(content, markdown=message.role == "assistant" and message.status == "complete")
        append_sources(text, message.sources, self.t)
        if animate:
            bubble.show()
            reveal_label(header, self.motion_enabled)
        return text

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

    def confirm(self, title: str, body: str, proceed: str) -> bool:
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Question)
        dialog.setWindowTitle(title)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(body)
        yes = dialog.addButton(proceed, QMessageBox.ButtonRole.AcceptRole)
        cancel = dialog.addButton(self.t("cancel"), QMessageBox.ButtonRole.RejectRole)
        dialog.setDefaultButton(cancel)
        dialog.exec()
        return dialog.clickedButton() is yes

    def open_settings(self) -> None:
        if self.worker is not None:
            return
        try:
            dialog = Settings(self, self.store, self.credentials, self.profile.provider, self.t)
            dialog.setStyleSheet(stylesheet(self.colors))
            fade_in(dialog, self.motion_enabled)
            if dialog.exec():
                self.load_preferences()
                apply_backdrop(self)
                self.island.configure()
                self.island.setVisible(self.island_toggle.isChecked())
                self.refresh_language()
                self.refresh_controls()
                self.status.clear()
                self.render_chat()
            dialog.deleteLater()
        except FairyError as error:
            self.say_error(error)

    def send(self, checked=False, *, quick_prompt=None):
        if self.worker is not None:
            return
        prompt = self.prompt() if quick_prompt is None else quick_prompt
        plan = desktop_command(prompt)
        if plan is None and not self.profile.model:
            self.open_settings()
            return
        if not prompt:
            return
        if len(prompt) > 8000:
            self.status.setText(self.t("limit"))
            return
        try:
            mode = self.store.preference("web_mode", "auto")
            if plan is not None:
                if plan.action == "unsupported":
                    self.status.setText(self.t("desktop_unsupported"))
                    return
                if mode == "offline" and plan.target in ("Google Chrome", "Microsoft Edge"):
                    self.status.setText(self.t("desktop_offline_browser"))
                    return
                if self.store.preference("desktop_control") != "1":
                    if not plan.opens_app:
                        self.status.setText(self.t("desktop_disabled"))
                        return
                    if self.store.preference("desktop_launch") != "1":
                        if quick_prompt is not None:
                            self.island.open_chat()
                        if not self.confirm(
                            self.t("desktop_launch_title"),
                            self.t("desktop_launch_allow", app=plan.target),
                            self.t("desktop_launch_enable"),
                        ):
                            self.status.setText(self.t("desktop_disabled"))
                            return
                        self.store.set_preference("desktop_launch", "1")
                profile = None
                api, context, research = None, [], None
            else:
                prepared = self.prepare_chat(prompt, mode, quick_prompt)
                if prepared is None:
                    return
                profile, api, context, research = prepared
            self.conversation, self.response_id = self.store.begin_turn(self.conversation, prompt)
        except FairyError as error:
            self.say_error(error)
            return
        if profile is not None and not profile.local:
            self.cloud_consents.add((self.conversation, profile.endpoint))
        self.voice.submitted(quick_prompt is None)
        self.parts.clear()
        self.worker = ChatWorker(
            api, context, self, research=research, desktop=(plan, self.t) if plan else None
        )
        self.worker.delta.connect(self.show_delta)
        self.worker.research_step.connect(self.show_research_step)
        self.worker.outcome.connect(self.finalize)
        self.worker.finished.connect(self.request_finished)
        self.heading.setText(self.t("chat"))
        self.stack.setCurrentIndex(1)
        self.add_message(Message("user", prompt), animate=True)
        self.active_message = self.add_message(Message("assistant", "", "active"), animate=True)
        if quick_prompt is None:
            self.input.clear()
        ram = memory()
        if ram and ram.load >= 88:
            self.motion_enabled = False
        self.events.append((datetime.now().strftime("%H:%M:%S"), "waiting"))
        self.island.set_state("waiting")
        self.island.begin_reply()
        self.status.setText(self.t("waiting"))
        self.refresh_history()
        self.refresh_controls()
        self.scroll_to_end()
        self.worker.start()
        return True

    def prepare_chat(self, prompt, mode, quick_prompt):
        profile = Profile.checked(self.profile.provider, self.profile.endpoint, self.profile.model)
        if mode == "offline" and not profile.local:
            self.status.setText(self.t("web_local_only"))
            return
        api = ChatProvider(profile, self.credentials.read(profile), persona=self.persona)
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
        if decision != "skip" and self.store.preference("web_consent", "0") == "1":
            keys = {
                name: token
                for name, key in KEY_PROFILES.items()
                if (token := self.credentials.read(key))
            }
            searx = self.store.preference("web_searx")
            if self.research.keys != keys or self.research.searx != searx:
                self.research = Research(keys, searx)
            budget = int(self.store.preference("web_budget", "16"))
            research = (self.research, mode, decision, budget, self.t("web_no_evidence"))
        ordinary_turns = []
        desktop_turn = False
        for message in self.store.messages(self.conversation, limit=30):
            if message.role == "user":
                desktop_turn = desktop_command(message.content) is not None
            if not desktop_turn:
                ordinary_turns.append(message)
        context = chat_context(ordinary_turns, prompt)
        return profile, api, context, research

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

    def flush_stream(self) -> None:
        if self.active_message is not None:
            scroll = self.scroll.verticalScrollBar()
            follow = scroll.maximum() - scroll.value() < 42
            cursor = QTextCursor(self.active_message.document())
            cursor.movePosition(QTextCursor.MoveOperation.End)
            chunk = "".join(self.parts)
            cursor.insertText(chunk)
            self.island.append_reply(chunk)
            self.parts.clear()
            if follow:
                self.scroll_to_end()

    def finalize(self, state: str, result) -> None:
        if self.closing:
            return
        assert self.response_id is not None and self.worker is not None
        self.update_stream.stop()
        previous = self.scroll.verticalScrollBar()
        follow = previous.maximum() - previous.value() < 42
        content = self.worker.answer()
        sources = self.worker.sources if state == "complete" else ()
        self.research_state = ""
        status = "web_unavailable" if state == "complete" and self.worker.research_failed else state
        self.status.setText(self.t.error(result) if state == "error" else self.t(status))
        reveal_label(self.status, self.motion_enabled)
        try:
            self.store.finish_turn(self.response_id, content, state, sources=sources)
        except FairyError as error:
            self.say_error(error)
        if self.active_message is not None:
            if state != "complete":
                content += ("\n\n" if content else "") + self.t(state)
            self.active_message.display(content, markdown=state == "complete")
            append_sources(self.active_message, sources, self.t)
            if self.worker.desktop_image:
                self.show_desktop_image(self.active_message, self.worker.desktop_image)
            self.active_message = None
        self.events.append((datetime.now().strftime("%H:%M:%S"), state))
        self.island.finish_reply(state, tail="".join(self.parts), sources=sources)
        self.island.set_state(state)
        self.voice.turn_result = content if state == "complete" else None
        reading_aloud = self.voice.voice_turn and self.store.preference("voice_tts") == "1"
        if (
            self.reply_sound
            and state == "complete"
            and content.strip()
            and not (reading_aloud or self.worker.research_failed or self.worker.desktop)
        ):
            play_reply_sound()
        if state == "complete" and not (self.worker.research_failed or self.worker.desktop):
            self.seen_endpoints.add(self.profile.endpoint)
        self.refresh_dashboard()
        self.response_id = None
        self.parts.clear()
        if follow:
            self.scroll_to_end()

    def request_finished(self) -> None:
        if self.closing:
            return
        if self.worker is not None:
            self.worker.deleteLater()
            self.worker = None
        self.motion_enabled = self.quality != "Eco" and self.store.preference("motion", "1") == "1"
        self.voice.finished()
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

    def stop_response(self) -> None:
        if self.worker is not None:
            self.worker.cancel()

    def pause_desktop(self):
        if self.worker and self.worker.desktop:
            self.worker.toggle_desktop_pause()
            self.refresh_controls()

    def say_error(self, error: FairyError) -> None:
        self.status.setText(self.t.error(error.code))

    def closeEvent(self, event) -> None:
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
        self.update_stream.stop()
        self.voice.stop()
        desktop_host.shutdown()
        self.island.close()
        event.accept()
