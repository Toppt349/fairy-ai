import json
import subprocess
import sys
from functools import partial
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QCompleter,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from . import (
    __version__,
    companion,
    control_model,
    deck_model,
    displays,
    effects,
    holidays,
    home_iot,
    hotkey,
    thinking3d,
    updates,
    window_live,
    window_tools,
)
from .coder import CODE_MINUTES
from .core import CLOUD_PROVIDERS, DEFAULT_ENDPOINTS, FairyError, Profile, Provider
from .credentials import Credentials
from .icons import icon
from .island import TOP_GAP, TOP_GAP_MAX
from .local_llm import shared
from .models_page import Models
from .persona import ADDRESS, DETAIL, HUMOR
from .providers import ChatProvider
from .research import KEY_PROFILES, MODES, searx_endpoint
from .roles import Role, Roles
from .shape_picker import ShapePicker
from .speed_page import Speed
from .storage import Storage
from .strings import Strings
from .thai_text import word_breaks
from .widgets import (
    Fold,
    NavButton,
    Select,
    Toggle,
    button,
    center_labels,
    label,
    section_card,
)
from .worker import RequestWorker

INDEX_WIDTH = 236
COLUMN = 720  # The cards keep a reading width in a wide window
FIELD = 300  # Lists, sliders and typed fields share one width at the right edge
# The permissions behind the one question of what Fairy may do. The question before each start is written first and
# control itself last: a write that fails half way never allows more than the old or the new choice does.
PERMISSIONS = ("desktop_prompt", "desktop_launch", "desktop_control")
ACCESS = {"none": (None, "0", "0"), "open": (None, "1", "0"), "ask": ("1", "1", "1"), "free": ("0", "1", "1")}


class Feed(QWidget):
    """The cards in the scroll area, exactly as tall as they are at this width."""

    def minimumSizeHint(self) -> QSize:
        # Qt guesses the least height from wrapped texts at a narrower width: empty room below the last card
        return QSize(super().minimumSizeHint().width(), 0)


class FeedView(QScrollArea):
    """Tells how wide the cards may be, before they are laid out in it."""

    widened = Signal(int)

    def resizeEvent(self, event):
        self.widened.emit(self.viewport().width())
        super().resizeEvent(event)


class Settings(QWidget):
    """The settings page of the main window. Whatever is changed on it is saved by itself."""

    PAGES = (  # Key, icon and title of each entry of the index, and the cards it opens
        (
            "models",
            "models",
            "nav_models",
            ("roles", "control_model", "senses", "mine", "find", "provider", "speed", "engine"),
        ),
        ("talk", "voice", "settings_talk", ("voice", "persona", "answers", "companion", "sounds")),
        (
            "control",
            "desktop",
            "nav_desktop",
            ("desktop", "screen", "displays", "drive"),
        ),
        ("look", "theme", "settings_look", ("appearance", "island", "thinking", "music", "days")),
        ("tools", "wrench", "settings_tools", ("web", "imagegen", "decks", "code")),
        ("devices", "home", "settings_devices", ("phone", "home")),
        ("general", "settings", "settings_general", ("language", "updates")),
    )
    TABS = (  # The models page is divided further: key, title and cards
        ("roles", "models_tab_roles", ("roles", "control_model", "senses")),
        ("mine", "models_tab_mine", ("mine",)),
        ("find", "models_tab_find", ("find",)),
        ("provider", "models_tab_provider", ("provider",)),
        ("speed", "models_tab_speed", ("speed", "engine")),
    )
    TITLES = {  # A card without a title is explained by the page's own
        "control_model": "nav_desktop",
        "senses": "roles_senses",
        "engine": "perf_advanced",
        "persona": "persona",
        "answers": "settings_answers",
        "companion": "companion_settings",
        "sounds": "sounds",
        "screen": "settings_screen",
        "displays": "settings_displays",
        "drive": "settings_advanced",
        "island": "settings_island",
        "thinking": "thinking_shapes",
        "music": "settings_music",
        "days": "settings_days",
        "web": "web_settings",
        "imagegen": "imagegen_settings",
        "decks": "deck_settings",
        "code": "code_settings",
        "phone": "phone_title",
        "home": "home_settings",
        "updates": "updates",
    }
    FOLDED = ("engine", "displays", "drive", "days")  # Seldom needed: opened by a click on their title
    ALSO = ("roles", "control_model", "provider", "desktop", "screen", "drive")  # Found by their older names too

    applied = Signal()  # Something was changed and saved
    left = Signal()  # The user is done with the page

    def __init__(
        self, parent, store: Storage, credentials: Credentials, provider: Provider, t: Strings
    ) -> None:
        super().__init__(parent)
        self.host = parent
        self.store = store
        self.credentials = credentials
        self.t = t
        self.colors = parent.colors
        self.in_use = provider  # Whose model Fairy talks with
        self.worker: RequestWorker | None = None
        dpr = parent.devicePixelRatioF()

        body = QHBoxLayout(self)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        index = QWidget()
        index.setObjectName("settingsIndex")
        index.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        index.setFixedWidth(INDEX_WIDTH)
        side = QVBoxLayout(index)
        side.setContentsMargins(12, 14, 12, 12)
        side.setSpacing(3)
        self.back = NavButton("back")
        self.back.set_label(t("settings_back"))
        self.back.clicked.connect(self.left)
        side.addWidget(self.back)
        side.addSpacing(8)
        self.search_input = QLineEdit()
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setPlaceholderText(t("settings_search"))
        self.search_input.setAccessibleName(t("settings_search"))
        self.search_input.textChanged.connect(self.filter_sections)
        side.addWidget(self.search_input)
        side.addSpacing(10)
        self.index_buttons = {}
        for key, glyph, title, _ in self.PAGES:
            item = NavButton(glyph, selectable=True)
            item.set_label(t(title))
            item.clicked.connect(lambda checked=False, name=key: self.choose_section(name))
            # Reached with Tab, but a click does not leave a focus ring next to the chosen section.
            item.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self.index_buttons[key] = item
            side.addWidget(item)
        self.search_empty = label(t("settings_search_empty"), note=True)
        self.search_empty.setWordWrap(True)
        self.search_empty.hide()
        side.addWidget(self.search_empty)
        side.addStretch(1)
        body.addWidget(index)

        content = QVBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(0)
        body.addLayout(content, 1)
        # The title and what was just saved stay in view while the cards scroll.
        head = QWidget()
        titles = self.column(head, 18, 12)
        titles.setSpacing(2)
        self.heading = label("", heading=True)
        self.status = label("", muted=True)
        self.status.setWordWrap(True)
        titles.addWidget(self.heading)
        titles.addWidget(self.status)
        self.tabs = QTabBar()
        self.tabs.setObjectName("settingsTabs")
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.tabs.setAccessibleName(t("nav_models"))
        for _, title, _ in self.TABS:
            self.tabs.addTab(t(title))
        self.tabs.currentChanged.connect(self.choose_tab)
        titles.addWidget(self.tabs)
        self.current, self.tab = "models", "roles"
        content.addWidget(head)
        self.scroll = scroll = FeedView()
        scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        panel = Feed()
        panel.setObjectName("feed")
        scroll.setWidget(panel)
        scroll.viewport().setAutoFillBackground(False)
        cards = self.column(panel, 2, 22)
        cards.setSpacing(14)
        content.addWidget(scroll, 1)
        self.head = head
        scroll.verticalScrollBar().rangeChanged.connect(self.line_up_title)
        self.cards = {}
        self.forms, self.names = [], []
        self.folds = {}

        def section(key):
            title = t(self.TITLES[key]) if key in self.TITLES else ""
            card, name, rows = section_card(title)
            if key in self.FOLDED:
                self.folds[key] = Fold(name, rows, title)
            self.cards[key] = card
            self.forms.append(rows.form)
            return rows.form

        engine = shared()
        self.models = Models(self, section, engine)
        self.speed = Speed(self, section, engine)
        self.roles = Roles(self, section, engine)
        # Saved with the other choices of the page
        self.control_model, self.live_engine = self.roles.control_model, self.roles.live_engine
        self.control_guide, self.control_helper = self.roles.control_guide, self.roles.control_helper
        titles.addWidget(self.models.loading)
        self._build_core_sections(section, store, credentials, t, parent, dpr)
        self._build_ui_sections(section, store, t, parent, dpr)
        self._build_companion_sections(section, store, t, parent, dpr)
        for *_, held in self.PAGES:
            for key in held:
                cards.addWidget(self.cards[key])
        cards.addStretch(1)
        self.lay_out_rows()
        scroll.widened.connect(self.fit_labels)
        # Open where the user was last time (a sidebar shortcut may still choose another section).
        self.found = set(self.cards)
        self.scroll_to(store.preference("settings_section", "models"))
        self.provider.currentIndexChanged.connect(self.load_profile)
        self.discover.clicked.connect(self.fetch)
        self.remove_secret.clicked.connect(self.forget_key)
        self.provider.setCurrentIndex(self.provider.findData(provider))
        self.load_profile()
        self.watch_choices()
        self.watch_typing()
        self.tell(t("settings_live"))
        self.pulse = QTimer(self, interval=1000, timeout=self.follow_model)
        self.pulse.start()

    def line_up_title(self, low: int, high: int) -> None:
        """The title stays above the cards when the scroll bar takes its room."""
        bar = self.scroll.verticalScrollBar()
        self.head.setContentsMargins(0, 0, bar.sizeHint().width() if high else 0, 0)

    @staticmethod
    def column(host, top, bottom):
        """A column in the middle of `host`, no wider than the cards should be."""
        row = QHBoxLayout(host)
        row.setContentsMargins(24, top, 24, bottom)
        inner = QWidget()
        inner.setMaximumWidth(COLUMN)
        row.addStretch(1)
        row.addWidget(inner, 1000)
        row.addStretch(1)
        lines = QVBoxLayout(inner)
        lines.setContentsMargins(0, 0, 0, 0)
        return lines

    def lay_out_rows(self) -> None:
        """Words at the left edge of a row, what one sets at the right edge, buttons no wider than their words."""
        right, left = Qt.AlignmentFlag.AlignRight, Qt.AlignmentFlag.AlignLeft
        for toggle in self.findChildren(Toggle):
            toggle.at_end = True
            policy = toggle.sizePolicy()  # Long words take another line instead of widening the page
            policy.setHorizontalPolicy(QSizePolicy.Policy.Preferred)
            # Qt's form never makes a field taller than its size hint unless the field may grow
            policy.setVerticalPolicy(QSizePolicy.Policy.MinimumExpanding)
            toggle.setSizePolicy(policy)
        for select in self.findChildren(Select):  # Not as wide as the longest choice
            if select is self.models.order:
                continue  # No label beside it: its words are read in full
            select.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            select.setMinimumContentsLength(10)
        for number in self.findChildren(QSpinBox):
            number.findChild(QLineEdit).setTextMargins(10, 0, 0, 0)  # In line with the other fields
        for form in self.forms:
            for row in range(form.rowCount()):
                item = form.itemAt(row, QFormLayout.ItemRole.FieldRole)
                field = item.widget() if item is not None else None
                if isinstance(field, (QLineEdit, QComboBox, QSlider, QSpinBox)) or (
                    field is self.companion_every
                ):
                    field.setFixedWidth(FIELD)
                    if isinstance(field, QSlider):
                        field.setFixedHeight(26)  # The knob is taller than Qt thinks
                    item.setAlignment(right)
                elif isinstance(field, QPushButton):
                    named = form.itemAt(row, QFormLayout.ItemRole.LabelRole) is not None
                    item.setAlignment(right if named else left)
            center_labels(form)
            names = (form.itemAt(row, QFormLayout.ItemRole.LabelRole) for row in range(form.rowCount()))
            self.names += [item.widget() for item in names if item is not None]
        for name in self.names:
            name.setWordWrap(True)
            name.setText(word_breaks(name.text()))  # Qt itself breaks Thai at spaces only
        for role in self.findChildren(Role):
            for select in role.findChildren(Select):
                select.setFixedWidth(FIELD)

    def fit_labels(self, width: int) -> None:
        """A label has the room its field leaves and wraps in it: Qt let the field run over the card's edge."""
        inside = min(COLUMN, width - 48) - 40  # The margins of the column and of a card
        for name in self.names:
            name.setFixedWidth(max(60, inside - FIELD - 18))

    def _build_core_sections(self, section, store, credentials, t, parent, dpr) -> None:
        # Model and provider.
        self.connection = form = section("provider")
        self.help = label("", note=True)
        self.help.setWordWrap(True)
        form.addRow(self.help)
        self.provider = Select()
        for available in Provider:
            self.provider.addItem(available, available)
        form.addRow(t("provider"), self.provider)
        self.endpoint = QLineEdit()
        form.addRow(t("endpoint"), self.endpoint)
        self.model = Select()
        self.model.setEditable(True)
        self.model.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.model.lineEdit().setPlaceholderText(t("model_hint"))
        self.model.lineEdit().setAccessibleName(t("model"))
        # Some words of a name find it in a list of hundreds.
        finder = self.model.completer()
        finder.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        finder.setFilterMode(Qt.MatchFlag.MatchContains)
        form.addRow(t("model"), self.model)
        self.secret = QLineEdit()
        self.secret.setEchoMode(QLineEdit.EchoMode.Password)
        self.secret.setPlaceholderText(t("key_hint"))
        form.addRow(t("key"), self.secret)
        self.connect_buttons = actions = QHBoxLayout()
        actions.setSpacing(8)
        self.discover = button(t("fetch"))
        self.discover.setIcon(icon("refresh", self.colors.accent, 16, dpr))
        self.remove_secret = button(t("clear_key"), flat=True)
        actions.addWidget(self.discover)
        actions.addWidget(self.remove_secret)
        actions.addStretch(1)
        form.addRow(actions)

        # Web research.
        form = section("web")
        self.web_mode = Select()
        for mode in MODES:
            self.web_mode.addItem(t("web_" + mode), mode)
        self.web_mode.setCurrentIndex(
            max(0, self.web_mode.findData(store.preference("web_mode", "auto")))
        )
        form.addRow(t("web_mode"), self.web_mode)
        self.web_consent = Toggle(t("web_consent"))
        self.web_consent.setChecked(store.preference("web_consent", "0") == "1")
        form.addRow(self.web_consent)
        self.image_auto = Toggle(t("image_auto"))
        self.image_auto.setChecked(store.preference("image_auto", "1") == "1")
        form.addRow(self.image_auto)
        self.show_sources = Toggle(t("show_sources"))
        self.show_sources.setChecked(store.preference("show_sources", "0") == "1")
        form.addRow(self.show_sources)
        self.browser_on = Toggle(t("browser_on"))
        self.browser_on.setChecked(store.preference("browser_on", "0") == "1")
        form.addRow(self.browser_on)
        self.web_budget = QSpinBox()
        self.web_budget.setRange(5, 30)
        self.web_budget.setValue(int(store.preference("web_budget", "16")))
        self.web_budget.findChild(QLineEdit).setAccessibleName(t("web_budget"))
        form.addRow(t("web_budget"), self.web_budget)
        self.searx = QLineEdit(store.preference("web_searx"))
        self.searx.setPlaceholderText("http://127.0.0.1:8080")
        form.addRow("SearXNG", self.searx)
        self.search_keys = {}
        keys_note = label(t("search_keys_note"), note=True)
        keys_note.setWordWrap(True)
        form.addRow(keys_note)
        for name, key_profile in KEY_PROFILES.items():
            field = QLineEdit()
            field.setEchoMode(QLineEdit.EchoMode.Password)
            field.setPlaceholderText(t("key_hint") if credentials.read(key_profile) else t("key"))
            self.search_keys[name] = field
            form.addRow(name.title() + " API key", field)

        form = section("imagegen")
        self.image_backend = Select()
        self.image_backend.addItem(t("imagegen_off"), "")
        for key, label_text in (("comfyui", "ComfyUI"), ("a1111", "Automatic1111 / Forge"), ("openai", "OpenAI (gpt-image / DALL·E)")):
            self.image_backend.addItem(label_text, key)
        self.image_backend.setCurrentIndex(max(0, self.image_backend.findData(store.preference("imagegen_backend", ""))))
        self.image_backend.setAccessibleName(t("imagegen_backend"))
        form.addRow(t("imagegen_backend"), self.image_backend)
        self.image_endpoint = QLineEdit(store.preference("imagegen_endpoint"))
        self.image_endpoint.setPlaceholderText("http://127.0.0.1:8188")
        form.addRow(t("imagegen_endpoint"), self.image_endpoint)
        self.image_model = QLineEdit(store.preference("imagegen_model"))
        form.addRow(t("imagegen_model"), self.image_model)
        self.image_size = Select()
        for size in (512, 768, 1024):
            self.image_size.addItem(str(size), size)
        self.image_size.setCurrentIndex(max(0, self.image_size.findData(int(store.preference("imagegen_size", "1024")))))
        form.addRow(t("imagegen_size"), self.image_size)
        self.image_cloud = Toggle(t("imagegen_cloud"))
        self.image_cloud.setChecked(store.preference("imagegen_cloud", "0") == "1")
        form.addRow(self.image_cloud)
        self.image_refine = Toggle(t("imagegen_refine"))
        self.image_refine.setChecked(store.preference("imagegen_refine", "1") == "1")
        form.addRow(self.image_refine)
        image_note = label(t("imagegen_note"), note=True)
        image_note.setWordWrap(True)
        form.addRow(image_note)

        # Home Assistant is opt-in and queries only the configured entity on request.
        form = section("home")
        help_text = label(t("home_help"), note=True)
        help_text.setWordWrap(True)
        form.addRow(help_text)
        self.home_enabled = Toggle(t("home_enable"))
        self.home_enabled.setChecked(store.preference("home_enabled", "0") == "1")
        form.addRow(self.home_enabled)
        self.home_endpoint = QLineEdit(store.preference("home_endpoint"))
        self.home_endpoint.setPlaceholderText("http://homeassistant.local:8123")
        form.addRow(t("home_endpoint"), self.home_endpoint)
        self.home_token = QLineEdit()
        self.home_token.setEchoMode(QLineEdit.EchoMode.Password)
        self.home_token.setPlaceholderText(t("home_token_hint"))
        form.addRow(t("home_token"), self.home_token)
        self.home_entities = {}
        for kind, placeholder in (
            ("temperature", "sensor.office_temperature"),
            ("light", "light.desk"),
        ):
            field = QLineEdit(store.preference(f"home_{kind}_entity"))
            field.setPlaceholderText(placeholder)
            self.home_entities[kind] = field
            form.addRow(t(f"home_{kind}_entity"), field)

        # Windows control: one question, asked before in three switches that had to fit together.
        form = section("desktop")
        self.access = Select()
        self.old_rights = None  # As an older version left them, when they are none of today's choices
        self.access.activated.connect(self.pick_access)
        form.addRow(t("access"), self.access)
        self.access_note = label("", note=True)
        self.access_note.setWordWrap(True)
        form.addRow(self.access_note)

        def switch(name, default, tip=""):
            toggle = Toggle(t(name))
            toggle.setToolTip(tip)
            toggle.setChecked(store.preference(name, default) == "1")
            form.addRow(toggle)
            return toggle

        def choice(name, choices, default):
            box = Select()
            for value, caption in choices:
                box.addItem(caption, value)
            index = box.findData(store.preference(name, default))
            box.setCurrentIndex(index if index >= 0 else box.findData(default))
            form.addRow(t(name), box)
            return box

        self.plan_preview = switch("plan_preview", "0")
        self.desktop_shared_mouse = switch("desktop_shared_mouse", "0", t("desktop_shared_mouse_detail"))
        hands = label(t("access_hands_note"), note=True)
        hands.setWordWrap(True)
        form.addRow(hands)
        self.copilot_speed = choice("copilot_speed", [
            (mode, window_tools.copilot_speed_label(mode, t.language == "en")) for mode in ("fast", "normal", "slow")
        ], "normal")
        self.desktop_hotkey = choice("desktop_hotkey", [(spec, hotkey.label(spec)) for spec in hotkey.CHOICES], hotkey.DEFAULT)
        self.change_eyes = button(t("control_uses_change"))
        self.change_eyes.clicked.connect(lambda: self.show_section("control_model"))
        form.addRow(t("control_uses"), self.change_eyes)
        self.control_uses = label("", note=True)
        self.control_uses.setWordWrap(True)
        form.addRow(self.control_uses)

        form = section("screen")
        self.screen_auto = switch("screen_auto", "1")
        self.window_context = switch("window_context", "0")
        self.screen_translate = switch("screen_translate", "1")
        self.screen_hotkey = choice("screen_hotkey", [
            ("off", t("screen_hotkey_off")), *((spec, hotkey.label(spec)) for spec in hotkey.SCREEN_CHOICES)
        ], hotkey.SCREEN_DEFAULT)
        self.quick_hotkey = choice("quick_hotkey", [
            ("off", t("quick_hotkey_off")), *((spec, hotkey.label(spec)) for spec in hotkey.QUICK_CHOICES)
        ], hotkey.QUICK_DEFAULT)

        form = section("drive")
        self.drive_mode = choice("drive_mode", [
            ("drive", t("drive_execute")), ("guide", t("drive_guide")), ("dry-run", t("drive_dry"))
        ], "drive")
        self.drive_speed = choice("drive_speed", [
            ("fast", t("drive_fast")), ("balanced", t("drive_balanced")), ("deliberate", t("drive_deliberate"))
        ], "balanced")
        self.drive_edge = choice("drive_edge", [(n, t("drive_edge_" + n)) for n in ("768", "960", "1280")], "1280")
        self.drive_json = choice("drive_json", [
            ("auto", t("control_model_auto")), ("json", t("drive_json_holo")), ("lines", t("drive_json_lines"))
        ], "auto")
        self.drive_json.setToolTip(t("drive_json_detail"))
        self.drive_marks = switch("drive_marks", "1", t("drive_marks_detail"))
        self.drive_trace = switch("drive_trace", "0", t("drive_trace_detail"))
        self.desktop_cursor = switch("desktop_cursor", "1")

        form = section("answers")
        self.inline_sources = switch("inline_sources", "0")
        self.escalate_hint = switch("escalate_hint", "1")

        form = section("displays")
        screens = displays.list_displays()
        chosen = displays.choice(store.preference("desktop_displays", displays.ALL))
        self.folds["displays"].show(len(screens) > 1 or chosen is not None)
        self.display_all = Toggle(t("desktop_all_displays"))
        self.display_all.setChecked(chosen is None)
        form.addRow(self.display_all)
        self.display_toggles = {}
        for number, screen in enumerate(screens, 1):
            name = t("display_name", number=number, width=screen.width, height=screen.height)
            if screen.primary:
                name += " " + t("display_primary")
            toggle = Toggle(name)
            toggle.setChecked(chosen is None or screen.device in chosen)
            toggle.setEnabled(chosen is not None)
            self.display_toggles[screen.device] = toggle
            form.addRow(toggle)
        self.display_all.toggled.connect(
            lambda everything: [
                (toggle.setChecked(True), toggle.setEnabled(False))
                if everything
                else toggle.setEnabled(True)
                for toggle in self.display_toggles.values()
            ]
        )
    def _build_ui_sections(self, section, store, t, parent, dpr) -> None:
        form = section("language")
        self.language = Select()
        self.language.addItem("ไทย", "th")
        self.language.addItem("English", "en")
        self.language.setCurrentIndex(max(0, self.language.findData(t.language)))
        form.addRow(t("language"), self.language)

        looks = form = section("appearance")
        self.theme = Select()
        self.theme.addItem(t("dark"), "dark")
        self.theme.addItem(t("light"), "light")
        self.theme.setCurrentIndex(max(0, self.theme.findData(store.preference("theme", "dark"))))
        form.addRow(t("theme"), self.theme)
        self.glass_style = Select()
        self.glass_style.addItem(t("glass_off"), "off")
        self.glass_style.addItem(t("glass_clear"), "clear")
        self.glass_style.addItem(t("glass_frosted"), "frosted")
        self.glass_style.setCurrentIndex(
            max(0, self.glass_style.findData(store.preference("card_style", "off")))
        )
        form.addRow(t("glass_style"), self.glass_style)
        self.quality = Select()
        self.quality.addItems(["Eco", "Balanced", "Premium"])
        self.quality.setCurrentText(parent.quality)
        form.addRow(t("performance"), self.quality)
        self.glass = QSlider(Qt.Orientation.Horizontal)
        self.glass.setRange(195, 255)
        self.glass.setValue(parent.glass_alpha)
        form.addRow(t("opacity"), self.glass)

        def show_opacity(*_, rows=form):  # Only glass has an opacity to choose
            rows.setRowVisible(self.glass, self.glass_style.currentData() != "off")

        self.glass_style.currentIndexChanged.connect(show_opacity)
        show_opacity()
        self.motion = Toggle(t("animate"))
        self.motion.setChecked(store.preference("motion", "1") == "1")
        form.addRow(self.motion)

        # The phone: switched on in its own window, never saved as a setting.
        form = section("phone")
        note = label(t("phone_subtitle"), note=True)
        note.setWordWrap(True)
        form.addRow(note)
        self.phone = button(t("phone_open"))
        self.phone.clicked.connect(lambda: parent.open_phone())
        form.addRow(self.phone)

        form = section("voice")
        voice = button(t("settings_open"))
        voice.clicked.connect(lambda: parent.navigate("voice"))
        form.addRow(t("voice_options"), voice)

        form = section("sounds")
        self.sounds_on = Toggle(t("sounds_on"))
        self.sounds_on.setChecked(store.preference("sounds", "1") == "1")
        form.addRow(self.sounds_on)
        self.sound_volume = QSlider(Qt.Orientation.Horizontal)
        self.sound_volume.setRange(0, 100)
        try:
            self.sound_volume.setValue(int(store.preference("sound_volume", str(effects.VOLUME))))
        except ValueError:
            self.sound_volume.setValue(effects.VOLUME)
        self.sound_volume.setAccessibleName(t("sound_volume"))
        self.sound_volume.sliderReleased.connect(self.hear_volume)
        self.sound_volume.setProperty("fairySound", True)
        form.addRow(t("sound_volume"), self.sound_volume)
        self.sound_groups = {}
        for name in ("sound_buttons", "sound_island", "sound_opening"):
            self.sound_groups[name] = Toggle(t(name))
            self.sound_groups[name].setChecked(store.preference(name, "1") == "1")
            form.addRow(self.sound_groups[name])
        each, rows = QWidget(), QGridLayout()
        each.setLayout(rows)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setColumnStretch(1, 3)
        rows.setColumnStretch(2, 2)
        rows.addWidget(label(t("sound_each_note"), note=True), 0, 0, 1, 4)
        saved_tuning = effects.read_tuning(store.preference("sound_tuning"))
        self.sound_sliders = {}
        for line, name in enumerate(effects.NAMES, 1):
            loud, pitch = (QSlider(Qt.Orientation.Horizontal) for _ in range(2))
            loud.setRange(0, 100)
            pitch.setRange(-12, 12)
            own = saved_tuning.get(name, (100, 0))
            for slider, value, what in zip((loud, pitch), own, ("sound_volume", "sound_pitch")):
                slider.setValue(value)
                slider.setAccessibleName(t("sound_" + name) + " · " + t(what))
                slider.setToolTip(t(what))
                slider.sliderReleased.connect(partial(self.hear_volume, name))
            listen = button("")
            listen.setIcon(icon("volume", self.colors.text, 16, dpr))
            listen.setToolTip(t("voice_try"))
            listen.setAccessibleName(t("voice_try") + " · " + t("sound_" + name))
            listen.setProperty("fairySound", True)  # Only the sound itself, without the button's own
            listen.clicked.connect(partial(self.hear_volume, name))
            rows.addWidget(label(t("sound_" + name)), line, 0)
            rows.addWidget(loud, line, 1)
            rows.addWidget(pitch, line, 2)
            rows.addWidget(listen, line, 3)
            for slider in (loud, pitch):
                slider.setProperty("fairySound", True)
            self.sound_sliders[name] = (loud, pitch)
        each_title = label("")
        form.addRow(each_title)
        form.addRow(each)
        self.sound_fold = Fold(each_title, each, t("sound_each"))
        self.wake_sound = Toggle(t("wake_sound"))
        self.wake_sound.setChecked(store.preference("wake_sound", "1") == "1")
        form.addRow(self.wake_sound)
        self.reply_sound = Toggle(t("reply_sound"))
        self.reply_sound.setChecked(store.preference("reply_sound", "1") == "1")
        form.addRow(self.reply_sound)

        form = section("updates")
        form.addRow(label(t("update_version", version=__version__)))
        self.update_auto = Toggle(t("update_auto"))
        self.update_auto.setChecked(store.preference("update_check", "1") == "1")
        form.addRow(self.update_auto)
        self.newer = None  # The newer version, once one is found
        self.update_button = button(t("update_check"))
        self.update_button.clicked.connect(self.update_pressed)
        form.addRow(self.update_button)
        self.update_note = label("", note=True)
        self.update_note.setWordWrap(True)
        form.addRow(self.update_note)
        if updates.installed():  # The installed program only: a source copy has nothing to uninstall
            self.uninstall_button = button(t("uninstall_button"))
            self.uninstall_button.clicked.connect(self.uninstall_pressed)
            form.addRow(self.uninstall_button)
            uninstall_note = label(t("uninstall_note"), note=True)
            uninstall_note.setWordWrap(True)
            form.addRow(uninstall_note)

        self.liquid_window = Toggle(t("liquid_window"))
        self.liquid_window.setChecked(store.preference("liquid_window", "1") == "1")
        looks.addRow(self.liquid_window)

    def _build_companion_sections(self, section, store, t, parent, dpr) -> None:
        # Fairy Island, and what it shows of the music.
        form, music = section("island"), section("music")
        self.pin = Toggle(t("pin"))
        self.pin.setChecked(store.preference("pin", "1") == "1")
        form.addRow(self.pin)
        self.music_island = Toggle(t("music_island"))
        self.music_island.setChecked(store.preference("music_island", "1") == "1")
        music.addRow(self.music_island)
        self.music_card = Toggle(t("music_card"))
        self.music_card.setChecked(store.preference("music_card", "1") == "1")
        music.addRow(self.music_card)
        self.beat_strength = QSlider(Qt.Orientation.Horizontal)
        self.beat_strength.setRange(50, 150)  # Percent: how high the Island's sound bars jump
        try:
            self.beat_strength.setValue(int(store.preference("beat_strength", "100")))
        except ValueError:
            self.beat_strength.setValue(100)
        self.beat_strength.setAccessibleName(t("beat_strength"))
        music.addRow(t("beat_strength"), self.beat_strength)
        self.special_days(section("days"))
        self.music_lyrics = Toggle(t("music_lyrics"))
        self.music_lyrics.setChecked(store.preference("music_lyrics", "1") == "1")
        music.addRow(self.music_lyrics)
        self.eye_acts = Toggle(t("eye_acts"))
        self.eye_acts.setChecked(store.preference("eye_acts", "1") == "1")
        form.addRow(self.eye_acts)
        self.island_play = Toggle(t("island_play"))
        self.island_play.setChecked(store.preference("island_play", "1") == "1")
        form.addRow(self.island_play)
        self.island_play_show = button(t("island_play_show"))
        self.island_play_show.clicked.connect(self.show_island_play)
        form.addRow(self.island_play_show)
        self.eye_gallery = button(t("eye_gallery"))
        self.eye_gallery.clicked.connect(self.open_eye_gallery)
        form.addRow(self.eye_gallery)
        self.orb_on = Toggle(t("orb"))
        self.orb_on.setChecked(store.preference("orb", "0") == "1")
        form.addRow(self.orb_on)
        self.eye_sleep = QSlider(Qt.Orientation.Horizontal)
        self.eye_sleep.setRange(1, 30)  # Minutes of no input before the eye falls asleep
        try:
            self.eye_sleep.setValue(int(store.preference("eye_sleep_minutes", "5")))
        except ValueError:
            self.eye_sleep.setValue(5)
        self.eye_sleep.setToolTip(t("eye_sleep_minutes"))
        form.addRow(t("eye_sleep_minutes"), self.eye_sleep)
        self.lyric_shift = QSlider(Qt.Orientation.Horizontal)
        self.lyric_shift.setRange(-30, 30)  # Steps of 50 ms: -1.5 s .. +1.5 s
        try:
            self.lyric_shift.setValue(int(store.preference("music_lyrics_offset", "0")) // 50)
        except ValueError:
            self.lyric_shift.setValue(0)
        self.lyric_shift.setToolTip(t("music_lyrics_offset"))
        music.addRow(t("music_lyrics_offset"), self.lyric_shift)
        self.magnet_open = Toggle(t("island_drop_magnet"))
        self.magnet_open.setChecked(store.preference("island_magnet", "1") == "1")
        form.addRow(self.magnet_open)
        self.full = Toggle(t("hide_full"))
        self.full.setChecked(store.preference("hide_full", "0") == "1")
        form.addRow(self.full)
        self.align = Select()
        for key in ("align_left", "align_center", "align_right"):
            self.align.addItem(t(key))
        self.align.setCurrentIndex(int(store.preference("align", "1")))
        form.addRow(t("position"), self.align)
        self.island_size = QSlider(Qt.Orientation.Horizontal)
        self.island_size.setRange(90, 125)
        self.island_size.setValue(int(store.preference("island_scale", "100")))
        form.addRow(t("island_size"), self.island_size)
        self.island_gap = QSlider(Qt.Orientation.Horizontal)
        self.island_gap.setRange(0, TOP_GAP_MAX)
        self.island_gap.setValue(int(store.preference("island_gap", str(TOP_GAP))))
        self.island_gap.setToolTip(t("island_gap"))
        form.addRow(t("island_gap"), self.island_gap)
        self.island_holo = Select()
        for key in ("off", "light", "medium", "full"):
            self.island_holo.addItem(t(f"island_holo_{key}"), key)
        self.island_holo.setCurrentIndex(
            max(0, self.island_holo.findData(store.preference("island_holo", "medium")))
        )
        form.addRow(t("island_holo"), self.island_holo)
        reset = button(t("reset_ui"), flat=True)
        reset.clicked.connect(self.reset_appearance)
        form.addRow(reset)

        form = section("thinking")
        how = label(t("thinking_shapes_how"), note=True)
        how.setWordWrap(True)
        form.addRow(how)
        self.shapes = ShapePicker(self.host, store.preference("thinking_shape", thinking3d.DEFAULT), t)
        self.shapes.changed.connect(self.shape_chosen)
        form.addRow(self.shapes)

        # Presentations (.pptx).
        form = section("decks")
        self.deck_theme = Select()
        for key, theme in deck_model.THEMES.items():
            self.deck_theme.addItem(theme.label, key)
        self.deck_theme.setCurrentIndex(
            max(0, self.deck_theme.findData(store.preference("deck_theme", "clean")))
        )
        self.deck_theme.setAccessibleName(t("deck_theme"))
        form.addRow(t("deck_theme"), self.deck_theme)
        self.deck_slides = QSpinBox()
        self.deck_slides.setRange(deck_model.MIN_SLIDES, deck_model.MAX_SLIDES)
        self.deck_slides.setValue(int(store.preference("deck_slides", "8") or 8))
        self.deck_slides.setAccessibleName(t("deck_slides"))
        form.addRow(t("deck_slides"), self.deck_slides)
        self.deck_pictures = Toggle(t("deck_pictures"))
        self.deck_pictures.setChecked(store.preference("deck_pictures", "1") == "1")
        form.addRow(self.deck_pictures)
        about = label(t("deck_how"), note=True)
        about.setWordWrap(True)
        form.addRow(about)

        # Companion mode: Fairy speaks first now and then.
        form = section("companion")
        self.companion_on = Toggle(t("companion_on"))
        self.companion_on.setChecked(store.preference("companion", "0") == "1")
        form.addRow(self.companion_on)
        number, unit = companion.split_interval(
            store.preference("companion_seconds", str(companion.DEFAULT_SECONDS))
        )
        self.companion_number = QSpinBox()
        self.companion_unit = Select()
        self.companion_unit.addItem(t("companion_seconds"), "seconds")
        self.companion_unit.addItem(t("companion_minutes"), "minutes")
        self.companion_unit.setCurrentIndex(self.companion_unit.findData(unit))
        self.companion_number.setAccessibleName(t("companion_every"))
        self.companion_unit.setAccessibleName(
            f"{t('companion_every')} ({t('companion_seconds')} / {t('companion_minutes')})"
        )
        self.companion_range(number)
        self.companion_unit.currentIndexChanged.connect(self.companion_unit_changed)
        self.companion_every = every = QWidget()
        every_row = QHBoxLayout(every)
        every_row.setContentsMargins(0, 0, 0, 0)
        every_row.addWidget(self.companion_number)
        every_row.addWidget(self.companion_unit, 1)
        form.addRow(t("companion_every"), every)
        self.companion_screen = Toggle(t("companion_screen"))
        self.companion_screen.setChecked(store.preference("companion_screen", "1") == "1")
        form.addRow(self.companion_screen)
        self.companion_voice = Toggle(t("companion_voice"))
        self.companion_voice.setChecked(store.preference("companion_voice", "1") == "1")
        form.addRow(self.companion_voice)
        self.companion_online = Toggle(t("companion_online"))
        self.companion_online.setChecked(store.preference("companion_online", "1") == "1")
        form.addRow(self.companion_online)
        self.companion_quiet = Toggle(t("companion_quiet"))
        self.companion_quiet.setChecked(store.preference("companion_quiet", "1") == "1")
        form.addRow(self.companion_quiet)
        self.companion_try = button(t("companion_try"))
        self.companion_try.clicked.connect(self.try_companion)
        form.addRow(self.companion_try)
        about = label(t("companion_how"), note=True)
        about.setWordWrap(True)
        form.addRow(about)

        # Coding mode.
        form = section("code")
        self.code_root = store.preference("code_root")
        self.code_folder = label(self.code_root or t("code_no_folder_set"), note=True)
        self.code_folder.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.code_folder.setToolTip(self.code_root)
        self.code_folder.setWordWrap(True)
        choose = button(t("code_pick_folder"))
        choose.clicked.connect(self.pick_code_folder)
        form.addRow(t("code_folder_label"), self.code_folder)
        form.addRow(choose)
        self.code_minutes = Select()
        for minutes in CODE_MINUTES:
            text = t("code_unlimited") if minutes == "0" else t("code_minutes", count=minutes)
            self.code_minutes.addItem(text, minutes)
        current = self.code_minutes.findData(store.preference("code_minutes", "0"))
        self.code_minutes.setCurrentIndex(max(0, current))
        self.code_minutes.setAccessibleName(t("code_duration"))
        form.addRow(t("code_duration"), self.code_minutes)
        duration_hint = label(t("code_duration_hint"), note=True)
        duration_hint.setWordWrap(True)
        form.addRow(duration_hint)
        how = label(t("code_how"), note=True)
        how.setWordWrap(True)
        form.addRow(how)

        # Personality.
        form = section("persona")
        persona = store.persona()
        self.address = Select()
        self.humor = Select()
        self.detail = Select()
        for control, field, choices, default in (
            (self.address, "address", ADDRESS, "master"),
            (self.humor, "humor", HUMOR, "balanced"),
            (self.detail, "detail", DETAIL, "adaptive"),
        ):
            for key in choices:
                control.addItem(t("persona_" + key), key)
            value = getattr(persona, field)
            control.setCurrentIndex(control.findData(value if value in choices else default))
            form.addRow(t("persona_" + field), control)

    def special_days(self, form) -> None:
        """Special days: on or off, the birthday, days of the user's own, and a look at each effect."""
        t, store = self.t, self.store
        self.holidays_on = Toggle(t("holidays_on"))
        self.holidays_on.setChecked(store.preference("holidays_on", "1") == "1")
        form.addRow(self.holidays_on)
        self.birthday = QLineEdit(store.preference("birthday"))
        self.birthday.setPlaceholderText(t("date_hint"))
        self.birthday.setAccessibleName(t("birthday"))
        self.birthday.editingFinished.connect(self.save_birthday)
        form.addRow(t("birthday"), self.birthday)
        self.own_date = QLineEdit()
        self.own_date.setPlaceholderText(t("date_hint"))
        self.own_date.setAccessibleName(t("own_day_date"))
        self.own_name = QLineEdit()
        self.own_name.setPlaceholderText(t("own_day_name"))
        self.own_name.setAccessibleName(t("own_day_name"))
        self.own_effect = Select()
        for kind in holidays.CHOOSABLE:
            self.own_effect.addItem(t("effect_" + kind), kind)
        self.own_effect.setAccessibleName(t("own_day_effect"))
        form.addRow(t("own_day_date"), self.own_date)
        form.addRow(t("own_day_name"), self.own_name)
        form.addRow(t("own_day_effect"), self.own_effect)
        buttons = QHBoxLayout()
        self.own_add = button(t("own_day_add"))
        self.own_add.clicked.connect(self.add_own_day)
        self.own_preview = button(t("own_day_preview"))
        self.own_preview.clicked.connect(self.preview_day)
        for item in (self.own_add, self.own_preview):
            buttons.addWidget(item)
        buttons.addStretch(1)
        form.addRow(buttons)
        self.own_list = QVBoxLayout()
        form.addRow(self.own_list)
        self.show_own_days()

    def save_birthday(self) -> bool:
        text = self.birthday.text().strip()
        if text and not holidays.day_month(text):
            self.tell(self.t("date_bad"), "danger")
            return False
        if self.keep({"birthday": text}):
            self.saved(self.t("birthday"))
        return True

    def add_own_day(self) -> None:
        when, name = self.own_date.text().strip(), self.own_name.text().strip()
        if not holidays.day_month(when) or not name:
            self.tell(self.t("date_bad"), "danger")
            return
        days = holidays.read_own(self.store.preference("own_days"))
        days.append({"date": when, "name": name[:40], "effect": self.own_effect.currentData()})
        self.save_own_days(days)
        self.own_date.clear()
        self.own_name.clear()

    def remove_own_day(self, index: int) -> None:
        days = holidays.read_own(self.store.preference("own_days"))
        del days[index : index + 1]
        self.save_own_days(days)

    def save_own_days(self, days: list) -> None:
        self.store.set_preference("own_days", json.dumps(days, ensure_ascii=False))
        self.show_own_days()
        self.saved(self.t("own_day_name"))

    def show_own_days(self) -> None:
        while self.own_list.count():
            self.own_list.takeAt(0).widget().deleteLater()
        for index, day in enumerate(holidays.read_own(self.store.preference("own_days"))):
            row = button(f"{day['date']}  {day['name']}  ✕", flat=True)
            row.setToolTip(self.t("own_day_remove"))
            row.clicked.connect(lambda checked=False, i=index: self.remove_own_day(i))
            self.own_list.addWidget(row)

    def preview_day(self) -> None:
        """Play the chosen effect now, without using up today's greeting."""
        host, kind = self.host, self.own_effect.currentData()
        if hasattr(host, "celebrations"):
            host.celebrations.celebrate([holidays.Day(kind, self.t("effect_" + kind), self.t("effect_" + kind))])

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self, self.focus_section)
        for item in (self.back, *self.index_buttons.values()):
            item.recolor()

    def choose_section(self, name):
        """The user picked a section in the index: show it and remember it for next time."""
        self.show_section(name)
        self.store.set_preference("settings_section", name)

    def show_section(self, name):
        """Show the section or card called `name`, with the keyboard in its first control."""
        self.index_buttons[self.page_of(name)].setFocus()  # Hiding the old cards would hand the keyboard on
        self.scroll_to(name)
        self.focus_section()
        if name in self.cards:  # It may stand below others; its place is known once they are laid out
            QTimer.singleShot(0, self, lambda: self.scroll.verticalScrollBar().setValue(self.cards[name].y()))

    def page_of(self, name):
        return next((key for key, *_, held in self.PAGES if name == key or name in held), "models")

    @property
    def place(self) -> str:
        """What is on show, as `show_section` takes it."""
        return self.tab if self.current == "models" else self.current

    def scroll_to(self, name):
        """Show one section at a time (a long page of everything was too busy to read)."""
        before = self.place
        self.current = self.page_of(name)
        on_show = self.found
        if self.current == "models":
            self.tab = next((tab for tab, _, held in self.TABS if name in held), self.tab)
        if self.place != before and self.status.property("muted"):  # What is wrong stays in sight
            self.tell(self.t("settings_live"))
        if self.current == "models":
            on_show = on_show & {*self.cards_of(self.tab)}
            self.models.refresh()
            self.speed.show_state()
            self.roles.refresh()
        elif self.current == "control":
            self.show_access()
            self.roles.show_eyes()
            self.control_uses.setText(self.roles.eyes_role.state.text())
        self.show_tabs()
        for key, _, title, held in self.PAGES:
            here = key == self.current
            self.index_buttons[key].setChecked(here)
            for card in held:
                self.cards[card].setVisible(here and card in on_show)
            if here:
                self.heading.setText(self.t(title))
        self.scroll.verticalScrollBar().setValue(0)

    def cards_of(self, tab: str) -> tuple:
        return next(held for key, _, held in self.TABS if key == tab)

    def show_tabs(self) -> None:
        self.tabs.blockSignals(True)
        for index, (key, _, held) in enumerate(self.TABS):
            self.tabs.setTabVisible(index, bool(self.found & {*held}))
            if key == self.tab:
                self.tabs.setCurrentIndex(index)
        self.tabs.blockSignals(False)
        self.tabs.setVisible(self.current == "models")

    def choose_tab(self, index: int) -> None:
        self.tabs.setFocus()  # Hiding the old cards would hand the keyboard on
        self.scroll_to(self.TABS[index][0])

    def name_tab(self, tab: str, count: int) -> None:
        """A tab says how many there are behind it."""
        index = next(index for index, (key, *_) in enumerate(self.TABS) if key == tab)
        name = self.t(self.TABS[index][1])
        self.tabs.setTabText(index, f"{name} {count}" if count else name)

    def follow_model(self) -> None:
        """What the model on this PC does changes by itself."""
        if self.isVisible() and self.current == "models":
            self.models.tick()
            self.speed.tick()
            if self.tab == "roles":
                self.roles.tick()
        elif self.isVisible() and self.current == "control" and not self.access.view().isVisible():
            self.show_access()

    def rights(self) -> tuple:
        """The permissions as the window reads them: only "1" is a yes."""
        return tuple("1" if self.store.preference(key, "0") == "1" else "0" for key in PERMISSIONS)

    def show_access(self) -> None:
        """What Fairy may do now. It also changes on the Island, and when an app is first allowed to open."""
        t, now = self.t, self.rights()
        name = next(
            (name for name, held in ACCESS.items() if all(a in (None, b) for a, b in zip(held, now))), "old"
        )
        if name == "old":
            self.old_rights = now
        names = [*ACCESS, "old"] if self.old_rights else [*ACCESS]
        if self.access.count() != len(names):
            self.access.blockSignals(True)
            self.access.clear()
            for each in names:
                self.access.addItem(t("access_" + each), each)
            self.access.blockSignals(False)
        self.access.setCurrentIndex(names.index(name))
        how = name if name != "old" else "old_ask" if now[0] == "1" else "old_free"
        self.access_note.setText(t(f"access_{how}_note"))

    def pick_access(self, *_) -> None:
        """Only a pick of the user writes a permission."""
        name = self.access.currentData()
        wanted = self.old_rights if name == "old" else ACCESS[name]
        changed = {k: v for k, v, now in zip(PERMISSIONS, wanted, self.rights()) if v not in (None, now)}
        try:
            for key, value in changed.items():
                self.store.set_preference(key, value)
        except FairyError as error:
            self.say(error)
        else:
            if changed:
                self.saved(f"{self.t('access')} · {self.access.currentText()}")
        self.show_access()

    def filter_sections(self, text: str) -> None:
        """Show only the cards with the words looked for, and the sections that have any."""
        query = text.strip().casefold()
        self.found = {key for key in self.cards if query in self.words_of(key)}
        if query and self.found - {"senses"}:  # Its rows only lead on to the place where it is set
            self.found.discard("senses")
        for _, _, title, held in self.PAGES:  # A section found by its own name shows all of itself
            if query in self.t(title).casefold() and not self.found & {*held}:
                self.found |= {*held}
        having = [key for key, *_, held in self.PAGES if self.found & {*held}]
        for key, item in self.index_buttons.items():
            item.setVisible(key in having)
        for key, fold in self.folds.items():
            if query and key in self.found:
                fold.show()
        self.search_empty.setVisible(not having)
        if not self.found & {*self.cards_of(self.tab)}:
            self.tab = next((key for key, _, held in self.TABS if self.found & {*held}), self.tab)
        self.scroll_to(self.current if self.current in having or not having else having[0])

    def words_of(self, key: str) -> str:
        parts = [key, self.t("search_also_" + key) if key in self.ALSO else ""]
        for child in self.cards[key].findChildren(QWidget):
            for read in ("text", "placeholderText", "toolTip"):
                if callable(getattr(child, read, None)):
                    parts.append(getattr(child, read)())
        # Switches carry invisible break marks between Thai words.
        return " ".join(parts).replace("\u200b", "").casefold()

    def focus_section(self):
        """Put the keyboard in the first control of the section on show (not on the index, which looked
        like a second chosen section)."""
        if self.focusWidget() not in (None, self.back, *self.index_buttons.values()):
            return
        if self.current == "models":  # Above the cards, and the arrow keys change the tab
            self.tabs.setFocus(Qt.FocusReason.OtherFocusReason)
            return
        held = (card for key, *_, held in self.PAGES if key == self.current for card in held)
        for widget in (w for card in held for w in self.cards[card].findChildren(QWidget)):
            if (
                widget.isVisibleTo(self)
                and widget.isEnabled()
                and widget.focusPolicy() & Qt.FocusPolicy.TabFocus
                and not isinstance(widget, QLabel)
            ):
                widget.setFocus(Qt.FocusReason.OtherFocusReason)
                return

    def load_profile(self) -> None:
        provider = Provider(self.provider.currentData())
        profile = self.store.profile(provider)
        self.endpoint.setText(profile.endpoint)
        self.endpoint.setReadOnly(provider in CLOUD_PROVIDERS or provider is Provider.FAIRY)
        self.secret.setEnabled(provider is not Provider.FAIRY)
        self.endpoint.setPlaceholderText(DEFAULT_ENDPOINTS[Provider.LM_STUDIO])
        self.model.clear()
        self.model.setEditText(profile.model)
        self.secret.clear()
        help_key = {
            **dict.fromkeys(CLOUD_PROVIDERS, "cloud_setup"),
            Provider.GROQ: "groq_setup",
            Provider.COMPATIBLE: "compatible_setup",
            Provider.FAIRY: "fairy_setup",
        }.get(provider, "local_setup")
        self.help.setText(self.t(help_key))
        for field in (self.endpoint, self.model, self.secret, self.connect_buttons):
            # Fairy's own models are chosen on the first tab
            self.connection.setRowVisible(field, provider is not Provider.FAIRY)
        self.tell()

    def profile(self) -> Profile:
        return Profile.checked(
            Provider(self.provider.currentData()), self.endpoint.text(), self.model.currentText()
        )

    def say(self, error: FairyError) -> None:
        self.tell(self.t.error(error.code), "danger")

    def fetch(self) -> None:
        try:
            profile = self.profile()
            if (
                self.web_mode.currentData() == "offline"
                or self.store.preference("web_mode") == "offline"
            ) and not profile.local:
                self.tell(self.t("web_local_only"), "danger")
                return
            secret = self.secret.text().strip() or self.credentials.read(profile)
            api = ChatProvider(profile, secret)
        except FairyError as error:
            self.say(error)
            return
        self.tell(self.t("fetching"))
        self.set_busy(True)
        self.worker = RequestWorker(api.models(), self)
        self.worker.outcome.connect(self.model_result)
        self.worker.finished.connect(self.request_finished)
        self.worker.start()

    def model_result(self, status: str, result) -> None:
        if status == "error":
            self.tell(self.t.error(result), "danger")
        elif status == "complete":
            existing = self.model.currentText().strip()
            self.model.clear()
            self.model.addItems(result)
            if existing in result:  # The list opens on the one in use
                self.model.setCurrentIndex(result.index(existing))
            elif existing or len(result) != 1:
                self.model.setEditText(existing)
            self.roles.offer(Provider(self.provider.currentData()), result)
            self.host.seen_endpoints.add(self.endpoint.text())
            self.host.show_model()
            self.tell(
                self.t("fetched", count=len(result)) if result else self.t("no_models")
            )
        else:
            self.tell()

    def use_provider(self, provider: Provider) -> None:
        """Talk with the model saved for this service, as if it was picked on the tab where it is connected."""
        self.provider.setCurrentIndex(self.provider.findData(provider))
        if not self.save_model():
            problem = self.status.text()
            self.provider.setCurrentIndex(self.provider.findData(self.in_use))  # Not half chosen there
            self.tell(problem, "danger")

    def model_in_use(self, provider: Provider) -> None:
        """Another part of Fairy chose the model: show it here as well."""
        self.in_use = provider
        self.provider.setCurrentIndex(self.provider.findData(provider))
        self.load_profile()
        self.models.refresh()
        self.roles.refresh()
        self.tell(
            self.t("settings_applied", what=f"{provider} · {self.model.currentText()}"), "accent"
        )

    def sound_tuning(self) -> dict:
        pairs = {n: (a.value(), b.value()) for n, (a, b) in self.sound_sliders.items()}
        return {name: pair for name, pair in pairs.items() if pair != (100, 0)}

    def hear_volume(self, name="notice", *_) -> None:
        effects.preview(
            self.sound_volume.value(), self.sounds_on.isChecked(), self.sound_tuning(), name
        )

    def update_pressed(self) -> None:
        """The first press looks for a new version; the second, when there is one, installs it."""
        if self.worker is not None:
            return
        if self.newer is not None and not updates.installed():
            self.update_note.setText(self.t("update_source"))
            return
        loading = self.newer is not None
        self.update_note.setText(self.t("update_loading" if loading else "update_checking"))
        self.update_button.setEnabled(False)
        self.set_busy(True)
        work = updates.download(self.newer) if loading else updates.check()
        self.worker = RequestWorker(work, self)
        self.worker.outcome.connect(self.update_loaded if loading else self.update_checked)
        self.worker.finished.connect(self.request_finished)
        self.worker.start()

    def uninstall_pressed(self) -> None:
        """Start the installer's own uninstaller (it asks first, closes Fairy and removes what Fairy downloaded)."""
        program = Path(sys.executable).parent.parent / "unins000.exe"
        if not program.is_file():
            self.update_note.setText(self.t("uninstall_missing"))
            return
        subprocess.Popen([str(program)], cwd=str(program.parent), close_fds=True)  # noqa: S603 - Fairy's own file

    def update_checked(self, status: str, result) -> None:
        self.update_button.setEnabled(True)
        if status != "complete":
            self.update_note.setText(self.t("update_failed"))
        elif result is None:
            self.update_note.setText(self.t("update_none"))
        else:
            self.newer = result
            self.update_note.setText(self.t("update_found", version=result.version))
            self.update_button.setText(self.t("update_install", version=result.version))

    def update_loaded(self, status: str, result) -> None:
        self.update_button.setEnabled(True)
        if status == "complete":
            try:
                updates.install(result)
            except OSError:
                status = "error"
        if status != "complete":
            self.update_note.setText(self.t("update_failed"))
            return
        host = self.host
        QTimer.singleShot(0, self.left.emit)
        if hasattr(host, "quit_fairy"):
            QTimer.singleShot(300, host.quit_fairy)

    def request_finished(self) -> None:
        if self.worker is not None:
            self.worker.deleteLater()
            self.worker = None
        self.set_busy(False)

    def set_busy(self, busy: bool) -> None:
        for item in (
            self.provider,
            self.roles.chat,
            self.endpoint,
            self.model,
            self.secret,
            self.discover,
            self.remove_secret,
            self.language,
            self.theme,
        ):
            item.setEnabled(not busy)
        if self.provider.currentData() == Provider.FAIRY:
            self.secret.setEnabled(False)  # Its key is made at each start

    def forget_key(self) -> None:
        try:
            self.credentials.delete(self.profile())
        except FairyError as error:
            self.say(error)
            return
        self.secret.clear()
        self.tell(self.t("key_removed"))

    def reset_appearance(self):
        self.theme.setCurrentIndex(0)
        self.glass_style.setCurrentIndex(0)
        self.motion.setChecked(True)
        self.quality.setCurrentText("Balanced")
        self.glass.setValue(245)
        self.pin.setChecked(True)
        self.align.setCurrentIndex(1)
        self.island_size.setValue(100)
        self.island_gap.setValue(TOP_GAP)
        self.lyric_shift.setValue(0)
        self.eye_acts.setChecked(True)
        self.island_play.setChecked(True)
        self.orb_on.setChecked(False)
        self.eye_sleep.setValue(5)
        self.island_holo.setCurrentIndex(self.island_holo.findData("medium"))
        self.shapes.choose(thinking3d.DEFAULT)
        self.full.setChecked(False)

    def open_eye_gallery(self):
        page = Path(__file__).resolve().parents[1] / "site" / "motion.html"
        if not page.is_file() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(page))):
            self.tell(self.t("eye_gallery_failed"), "danger")

    def show_island_play(self):
        """One idle scene now, so that nobody has to wait for them."""
        island = getattr(self.host, "island", None)
        shown = island is not None and island.stage.show_next()
        self.tell(self.t("island_play_shown" if shown else "island_play_busy"))

    def companion_range(self, number):
        """The spin box counts seconds (at least the shortest allowed) or minutes."""
        if self.companion_unit.currentData() == "minutes":
            self.companion_number.setRange(1, companion.MAX_SECONDS // 60)
        else:
            self.companion_number.setRange(companion.MIN_SECONDS, 3600)
        self.companion_number.setValue(number)

    def companion_unit_changed(self):
        """Changing the unit keeps the same length of time where it can."""
        seconds = self.companion_number.value() * (
            1 if self.companion_unit.currentData() == "minutes" else 60
        )  # The old unit is the other one: the data already changed
        if self.companion_unit.currentData() == "minutes":
            self.companion_range(max(1, round(seconds / 60)))
        else:
            self.companion_range(max(companion.MIN_SECONDS, seconds))

    def try_companion(self):
        """Ask the companion to speak now, with the saved settings, so the user can see how it sounds."""
        host = self.host
        reason = host.companion.tick(force=True) if hasattr(host, "companion") else "?"
        self.companion_try.setToolTip(
            self.t("companion_blocked", why=reason) if reason else self.t("companion_started")
        )
        if hasattr(host, "status"):
            host.status.setText(
                self.t("companion_blocked", why=reason) if reason else self.t("companion_started")
            )

    def pick_code_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, self.t("code_pick_folder"), self.code_root or str(Path.home())
        )
        if folder:
            self.code_root = folder
            self.code_folder.setText(folder)
            self.code_folder.setToolTip(folder)
            self.choice_made()

    def choices(self) -> list[tuple[str, object]]:
        """What is chosen with a switch, list or slider. These apply at once."""
        return [
            ("quality", self.quality.currentText()),
            ("reply_sound", int(self.reply_sound.isChecked())),
            ("wake_sound", int(self.wake_sound.isChecked())),
            ("glass", self.glass.value()),
            ("card_style", self.glass_style.currentData()),
            ("pin", int(self.pin.isChecked())),
            ("align", self.align.currentIndex()),
            ("island_scale", self.island_size.value()),
            ("island_gap", self.island_gap.value()),
            ("island_holo", self.island_holo.currentData()),
            ("thinking_shape", self.shapes.current()),
            ("hide_full", int(self.full.isChecked())),
            ("island_magnet", int(self.magnet_open.isChecked())),
            ("music_island", int(self.music_island.isChecked())),
            ("beat_strength", self.beat_strength.value()),
            ("holidays_on", int(self.holidays_on.isChecked())),
            ("music_lyrics", int(self.music_lyrics.isChecked())),
            ("music_card", int(self.music_card.isChecked())),
            ("liquid_window", int(self.liquid_window.isChecked())),
            ("eye_acts", int(self.eye_acts.isChecked())),
            ("island_play", int(self.island_play.isChecked())),
            ("orb", int(self.orb_on.isChecked())),
            ("sounds", int(self.sounds_on.isChecked())),
            ("sound_volume", self.sound_volume.value()),
            ("sound_tuning", json.dumps(self.sound_tuning())),
            *((name, int(box.isChecked())) for name, box in self.sound_groups.items()),
            ("update_check", int(self.update_auto.isChecked())),
            ("eye_sleep_minutes", self.eye_sleep.value()),
            ("music_lyrics_offset", self.lyric_shift.value() * 50),
            ("web_mode", self.web_mode.currentData()),
            ("web_consent", int(self.web_consent.isChecked())),
            ("image_auto", int(self.image_auto.isChecked())),
            ("show_sources", int(self.show_sources.isChecked())),

            ("desktop_shared_mouse", int(self.desktop_shared_mouse.isChecked())),
            (control_model.KEY, self.control_model.currentData()),
            (control_model.GUIDE, self.control_guide.currentData()),
            (control_model.HELPER, self.control_helper.currentData()),
            (window_live.ENGINE, self.live_engine.currentData()),
            ("drive_mode", self.drive_mode.currentData()),
            ("drive_json", self.drive_json.currentData()),
            ("drive_speed", self.drive_speed.currentData()),
            ("drive_marks", int(self.drive_marks.isChecked())),
            ("drive_trace", int(self.drive_trace.isChecked())),
            ("copilot_speed", self.copilot_speed.currentData()),
            ("drive_edge", self.drive_edge.currentData()),
            ("desktop_hotkey", self.desktop_hotkey.currentData()),
            ("screen_hotkey", self.screen_hotkey.currentData()),
            ("quick_hotkey", self.quick_hotkey.currentData()),
            ("screen_auto", int(self.screen_auto.isChecked())),
            ("code_root", self.code_root),
            ("code_minutes", self.code_minutes.currentData()),
            ("companion", int(self.companion_on.isChecked())),
            ("deck_theme", self.deck_theme.currentData()),
            ("deck_slides", self.deck_slides.value()),
            ("deck_pictures", int(self.deck_pictures.isChecked())),
            (
                "companion_seconds",
                companion.join_interval(
                    self.companion_number.value(), self.companion_unit.currentData()
                ),
            ),
            ("companion_screen", int(self.companion_screen.isChecked())),
            ("companion_voice", int(self.companion_voice.isChecked())),
            ("companion_online", int(self.companion_online.isChecked())),
            ("companion_quiet", int(self.companion_quiet.isChecked())),
            ("window_context", int(self.window_context.isChecked())),
            ("plan_preview", int(self.plan_preview.isChecked())),
            ("escalate_hint", int(self.escalate_hint.isChecked())),
            ("inline_sources", int(self.inline_sources.isChecked())),
            ("screen_translate", int(self.screen_translate.isChecked())),
            ("desktop_cursor", int(self.desktop_cursor.isChecked())),
            ("browser_on", int(self.browser_on.isChecked())),
            (
                "desktop_displays",
                displays.saved(
                    self.display_all.isChecked(),
                    {d for d, toggle in self.display_toggles.items() if toggle.isChecked()},
                ),
            ),
            ("web_budget", self.web_budget.value()),
            ("imagegen_backend", self.image_backend.currentData() or ""),
            ("imagegen_size", self.image_size.currentData()),
            ("imagegen_cloud", int(self.image_cloud.isChecked())),
            ("imagegen_refine", int(self.image_refine.isChecked())),
            ("motion", int(self.motion.isChecked())),
            ("language", self.language.currentData()),
            ("theme", self.theme.currentData()),
            ("persona_address", self.address.currentData()),
            ("persona_humor", self.humor.currentData()),
            ("persona_detail", self.detail.currentData()),
        ]

    def watch_choices(self) -> None:
        """Apply each switch, list and slider as it is changed (a short wait, so dragging is one change)."""
        self.shown = dict(self.choices())
        self.touched = ""
        self.later = QTimer(self, singleShot=True, interval=150)
        self.later.timeout.connect(self.apply_now)
        for kind, signal in (
            (Toggle, "toggled"),
            (Select, "currentIndexChanged"),
            (QSlider, "valueChanged"),
            (QSpinBox, "valueChanged"),
        ):
            for widget in self.findChildren(kind):
                getattr(widget, signal).connect(self.widget_changed)

    def widget_changed(self, *_) -> None:
        self.choice_made(self.sender())  # A method, not a lambda: the closed window is still let go

    def choice_made(self, widget=None) -> None:
        if isinstance(widget, Toggle):
            self.touched = widget.text().replace("\u200b", "")
        else:
            names = (form.labelForField(widget) for form in self.forms) if widget else ()
            own = widget.accessibleName() if widget else ""  # A list without a label beside it
            self.touched = next((name.text() for name in names if isinstance(name, QLabel)), own)
        self.later.start()

    def shape_chosen(self, key: str) -> None:
        self.touched = f"{self.t('thinking_shapes')} · {self.t('shape_' + key)}"
        self.later.start()

    def apply_now(self) -> None:
        self.later.stop()
        self.speed.keep()
        now = dict(self.choices())
        changed = {key: value for key, value in now.items() if value != self.shown.get(key)}
        if not changed:
            return
        try:
            for key, value in changed.items():
                self.store.set_preference(key, str(value))
        except FairyError as error:
            self.say(error)
            return
        self.shown = now
        self.saved(self.touched.replace("\u200b", ""))

    def tell(self, text: str = "", tone: str = "muted") -> None:
        """The line under the title: a hint, what was just saved, or what is wrong."""
        self.status.setText(text)
        for name in ("muted", "accent", "danger"):
            self.status.setProperty(name, name == tone)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def saved(self, what: str) -> None:
        self.tell(self.t("settings_applied", what=what), "accent")
        self.applied.emit()
        if self.current == "models":
            self.roles.refresh()

    def keep(self, values: dict[str, str]) -> bool:
        """Store the values that differ from the stored ones; whether there were any."""
        changed = {k: v for k, v in values.items() if v != self.store.preference(k)}
        for key, value in changed.items():
            self.store.set_preference(key, value)
        return bool(changed)

    def watch_typing(self) -> None:
        """Save what is typed when the user is done with the field."""
        for save, fields in (
            (self.save_model, (self.endpoint, self.model.lineEdit(), self.secret)),
            (self.save_search, (self.searx, *self.search_keys.values())),
            (self.save_images, (self.image_endpoint, self.image_model)),
            (
                self.save_home,
                (self.home_endpoint, self.home_token, *self.home_entities.values()),
            ),
        ):
            for field in fields:
                field.editingFinished.connect(save)
        # Picked by the user, not set by the program.
        self.provider.activated.connect(self.save_model)
        self.model.activated.connect(self.save_model)
        self.home_enabled.clicked.connect(self.save_home)

    def save_now(self) -> str:
        """Save what is still on its way: a change made just now and words still being typed.
        Returns what could not be saved, in words."""
        self.apply_now()
        problem = ""
        for save in (
            self.speed.keep,
            self.save_model,
            self.save_search,
            self.save_images,
            self.save_home,
            self.save_birthday,
        ):
            if not save():
                problem = problem or self.status.text()
        return problem

    def save_model(self, *_) -> bool:
        """Use the model on show once it is complete; until then Fairy keeps the one it has."""
        try:
            profile, secret = self.profile(), self.secret.text().strip()
            stored = self.store.profile(profile.provider)
            same = (profile.endpoint, profile.model) == (stored.endpoint, stored.model)
            if same and not secret and profile.provider == self.in_use:
                return True
            if secret or profile.model:
                ChatProvider(profile, secret or self.credentials.read(profile))
            if secret:
                self.credentials.write(profile, secret)
                self.secret.clear()
            if not profile.model:
                self.tell(self.t("settings_pick_model"), "danger")
                return False
            self.store.save_settings(profile, self.language.currentData(), self.theme.currentData())
        except FairyError as error:
            self.say(error)
            return False
        self.in_use = profile.provider
        self.saved(f"{profile.provider} · {profile.model}")
        return True

    def save_search(self) -> bool:
        try:
            changed = self.keep({"web_searx": searx_endpoint(self.searx.text())})
            for name, field in self.search_keys.items():
                if field.text().strip():
                    self.credentials.write(KEY_PROFILES[name], field.text().strip())
                    field.clear()
                    field.setPlaceholderText(self.t("key_hint"))
                    changed = True
        except FairyError as error:
            self.say(error)
            return False
        if changed:
            self.saved(self.t("web_settings"))
        return True

    def save_images(self) -> bool:
        try:
            changed = self.keep(
                {
                    "imagegen_endpoint": self.image_endpoint.text().strip(),
                    "imagegen_model": self.image_model.text().strip(),
                }
            )
        except FairyError as error:
            self.say(error)
            return False
        if changed:
            self.saved(self.t("imagegen_settings"))
        return True

    def save_home(self, *_) -> bool:
        """Keep what is typed; the connection itself is on only when nothing it needs is missing."""
        wanted, token = self.home_enabled.isChecked(), self.home_token.text().strip()
        try:
            endpoint = home_iot.endpoint(self.home_endpoint.text())
            entities = {
                kind: home_iot.entity(kind, field.text())
                for kind, field in self.home_entities.items()
            }
            changed = bool(token and endpoint)
            if changed:
                self.credentials.write(home_iot.token_slot(endpoint), token)
                self.home_token.clear()
            ready = bool(
                endpoint
                and any(entities.values())
                and self.credentials.read(home_iot.token_slot(endpoint))
            )
            changed |= self.keep(
                {
                    "home_enabled": "1" if wanted and ready else "",
                    "home_endpoint": endpoint,
                    "home_temperature_entity": entities["temperature"],
                    "home_light_entity": entities["light"],
                }
            )
        except ValueError as error:
            self.tell(self.t(f"home_invalid_{error.args[0]}"), "danger")
            return False
        except FairyError as error:
            self.say(error)
            return False
        if changed:
            self.saved(self.t("home_settings"))
        if wanted and not ready:
            self.tell(self.t("home_setup"), "danger")
        return ready or not wanted

    def finish(self) -> str:
        """The page is being left: stop what still runs and save the rest."""
        if self.worker is not None:
            self.worker.cancel()
            self.worker.wait()
        effects.configure()
        return self.save_now()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.left.emit()
        super().keyPressEvent(event)  # Escape goes on to the window: pressed twice it stops everything
