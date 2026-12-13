import json
import subprocess
import sys
from functools import partial
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from . import (
    __version__,
    companion,
    deck_model,
    displays,
    effects,
    holidays,
    home_iot,
    hotkey,
    updates,
)
from .core import CLOUD_PROVIDERS, DEFAULT_ENDPOINTS, FairyError, Profile, Provider
from .credentials import Credentials
from .icons import icon
from .island import TOP_GAP, TOP_GAP_MAX
from .material import style_titlebar
from .persona import ADDRESS, DETAIL, HUMOR, Persona
from .providers import ChatProvider
from .research import KEY_PROFILES, MODES, searx_endpoint
from .storage import Storage
from .strings import Strings
from .widgets import (
    Fold,
    NavButton,
    Select,
    Toggle,
    button,
    center_labels,
    dialog_header,
    label,
    section_card,
)
from .worker import RequestWorker

INDEX_WIDTH = 236  # Room for the longest Thai section name


class Settings(QDialog):
    SECTIONS = (
        ("provider", "models", "settings_models"),
        ("web", "web", "web_settings"),
        ("imagegen", "edit", "imagegen_settings"),
        ("decks", "edit", "deck_settings"),
        ("code", "edit", "code_settings"),
        ("desktop", "desktop", "nav_desktop"),
        ("home", "home", "home_settings"),
        ("phone", "chat", "phone_title"),
        ("persona", "persona", "persona"),
        ("companion", "chat", "companion_settings"),
        ("appearance", "theme", "appearance"),
        ("island", "island", "island_size"),
        ("sounds", "volume", "sounds"),
        ("updates", "web", "updates"),
    )
    GROUPS = {  # The heading above the section each group starts with
        "provider": "settings_group_ai",
        "desktop": "settings_group_devices",
        "persona": "settings_group_fairy",
    }

    applied = Signal()  # A switch, list or slider was changed and saved

    def __init__(
        self, parent, store: Storage, credentials: Credentials, provider: Provider, t: Strings
    ) -> None:
        super().__init__(parent)
        self.store = store
        self.credentials = credentials
        self.t = t
        self.colors = parent.colors
        self.motion_enabled = parent.motion_enabled
        self.worker: RequestWorker | None = None
        self.later = None  # Set once every control exists
        self.setWindowTitle(t("settings"))
        space = parent.screen().availableGeometry()
        self.setMinimumSize(min(720, space.width() - 40), min(500, space.height() - 40))
        dpr = parent.devicePixelRatioF()

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        body = QHBoxLayout()
        body.setSpacing(0)
        root.addLayout(body, 1)

        index = QWidget()
        index.setObjectName("settingsIndex")
        index.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        index.setFixedWidth(INDEX_WIDTH)
        side = QVBoxLayout(index)
        side.setContentsMargins(14, 20, 14, 16)
        side.setSpacing(3)
        side.addWidget(dialog_header("settings", t("settings_short"), "", self.colors, dpr))
        side.addSpacing(14)
        self.index_buttons = {}
        roomy = space.height() >= 780  # A small screen has no room for the headings
        if roomy:
            self.setMinimumHeight(730)
        for key, glyph, title in self.SECTIONS:
            if roomy and key in self.GROUPS:
                side.addSpacing(6)
                side.addWidget(label(t(self.GROUPS[key]), section=True))
            item = NavButton(glyph, selectable=True)
            item.set_label(t(title) if title != "island_size" else "Fairy Island")
            item.clicked.connect(lambda checked=False, name=key: self.choose_section(name))
            # Reached with Tab, but a click does not leave a focus ring next to the chosen section.
            item.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self.index_buttons[key] = item
            side.addWidget(item)
        side.addStretch(1)
        body.addWidget(index)

        content = QVBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        body.addLayout(content, 1)
        self.scroll = scroll = QScrollArea()
        scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        panel = QWidget()
        panel.setObjectName("feed")
        scroll.setWidget(panel)
        scroll.viewport().setAutoFillBackground(False)
        cards = QVBoxLayout(panel)
        cards.setContentsMargins(22, 20, 22, 22)
        cards.setSpacing(14)
        content.addWidget(scroll, 1)
        self.cards = {}
        self.forms = []

        def section(key):
            glyph, title = next((g, n) for k, g, n in self.SECTIONS if k == key)
            card, form = section_card(
                glyph, t(title) if title != "island_size" else "Fairy Island", self.colors, dpr
            )
            self.cards[key] = card
            self.forms.append(form)
            cards.addWidget(card)
            return card, form

        # Model and provider.
        card, form = section("provider")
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
        form.addRow(t("model"), self.model)
        self.secret = QLineEdit()
        self.secret.setEchoMode(QLineEdit.EchoMode.Password)
        self.secret.setPlaceholderText(t("key_hint"))
        form.addRow(t("key"), self.secret)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.discover = button(t("fetch"))
        self.discover.setIcon(icon("refresh", self.colors.accent, 16, dpr))
        self.remove_secret = button(t("clear_key"), flat=True)
        actions.addWidget(self.discover)
        actions.addWidget(self.remove_secret)
        actions.addStretch(1)
        form.addRow(actions)

        # Web research.
        card, form = section("web")
        self.web_mode = Select()
        for mode in MODES:
            self.web_mode.addItem(t("web_" + mode), mode)
        self.web_mode.setCurrentIndex(
            max(0, self.web_mode.findData(store.preference("web_mode", "auto")))
        )
        form.addRow(t("web_settings"), self.web_mode)
        self.web_consent = Toggle(t("web_consent"))
        self.web_consent.setChecked(store.preference("web_consent", "0") == "1")
        form.addRow(self.web_consent)
        self.image_auto = Toggle(t("image_auto"))
        self.image_auto.setChecked(store.preference("image_auto", "1") == "1")
        form.addRow(self.image_auto)
        self.show_sources = Toggle(t("show_sources"))
        self.show_sources.setChecked(store.preference("show_sources", "0") == "1")
        form.addRow(self.show_sources)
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

        # Home Assistant is opt-in and queries only the configured entity on request.
        card, form = section("imagegen")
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

        card, form = section("home")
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

        # Windows control: two separate permissions.
        card, form = section("desktop")
        self.desktop_launch = Toggle(t("desktop_launch_enable"))
        self.desktop_launch.setChecked(store.preference("desktop_launch") == "1")
        form.addRow(self.desktop_launch)
        self.desktop_control = Toggle(t("desktop_consent"))
        self.desktop_control.setChecked(store.preference("desktop_control") == "1")
        form.addRow(self.desktop_control)
        self.desktop_hotkey = Select()
        for spec in hotkey.CHOICES:
            self.desktop_hotkey.addItem(hotkey.label(spec), spec)
        self.desktop_hotkey.setCurrentIndex(
            max(0, self.desktop_hotkey.findData(store.preference("desktop_hotkey", hotkey.DEFAULT)))
        )
        form.addRow(t("desktop_hotkey"), self.desktop_hotkey)
        self.screen_hotkey = Select()
        self.screen_hotkey.addItem(t("screen_hotkey_off"), "off")
        for spec in hotkey.SCREEN_CHOICES:
            self.screen_hotkey.addItem(hotkey.label(spec), spec)
        self.screen_hotkey.setCurrentIndex(
            max(
                0,
                self.screen_hotkey.findData(
                    store.preference("screen_hotkey", hotkey.SCREEN_DEFAULT)
                ),
            )
        )
        form.addRow(t("screen_hotkey"), self.screen_hotkey)
        self.quick_hotkey = Select()
        self.quick_hotkey.addItem(t("quick_hotkey_off"), "off")
        for spec in hotkey.QUICK_CHOICES:
            self.quick_hotkey.addItem(hotkey.label(spec), spec)
        self.quick_hotkey.setCurrentIndex(
            max(
                0,
                self.quick_hotkey.findData(store.preference("quick_hotkey", hotkey.QUICK_DEFAULT)),
            )
        )
        form.addRow(t("quick_hotkey"), self.quick_hotkey)
        self.screen_auto = Toggle(t("screen_auto"))
        self.screen_auto.setChecked(store.preference("screen_auto", "1") == "1")
        form.addRow(self.screen_auto)
        self.plan_preview = Toggle(t("plan_preview"))
        self.plan_preview.setChecked(store.preference("plan_preview", "0") == "1")
        form.addRow(self.plan_preview)
        self.inline_sources = Toggle(t("inline_sources"))
        self.inline_sources.setChecked(store.preference("inline_sources", "0") == "1")
        form.addRow(self.inline_sources)
        self.escalate_hint = Toggle(t("escalate_hint"))
        self.escalate_hint.setChecked(store.preference("escalate_hint", "1") == "1")
        form.addRow(self.escalate_hint)
        self.window_context = Toggle(t("window_context"))
        self.window_context.setChecked(store.preference("window_context", "0") == "1")
        form.addRow(self.window_context)
        self.screen_translate = Toggle(t("screen_translate"))
        self.screen_translate.setChecked(store.preference("screen_translate", "1") == "1")
        form.addRow(self.screen_translate)
        self.desktop_cursor = Toggle(t("desktop_cursor"))
        self.desktop_cursor.setChecked(store.preference("desktop_cursor", "1") == "1")
        form.addRow(self.desktop_cursor)
        self.browser_on = Toggle(t("browser_on"))
        self.browser_on.setChecked(store.preference("browser_on", "0") == "1")
        form.addRow(self.browser_on)
        screens = displays.list_displays()
        chosen = displays.choice(store.preference("desktop_displays", displays.ALL))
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
        self.desktop_prompt = Toggle(t("desktop_prompt"))
        self.desktop_prompt.setChecked(store.preference("desktop_prompt", "0") == "1")
        form.addRow(self.desktop_prompt)
        note = label(t("desktop_settings_note"), note=True)
        note.setWordWrap(True)
        form.addRow(note)

        # Appearance and language.
        card, form = section("appearance")
        self.language = Select()
        self.language.addItem("ไทย", "th")
        self.language.addItem("English", "en")
        self.language.setCurrentIndex(max(0, self.language.findData(t.language)))
        form.addRow(t("language"), self.language)
        self.theme = Select()
        self.theme.addItem(t("dark"), "dark")
        self.theme.addItem(t("light"), "light")
        self.theme.setCurrentIndex(max(0, self.theme.findData(store.preference("theme", "dark"))))
        form.addRow(t("theme"), self.theme)
        self.glass_style = Select()
        self.glass_style.addItem(t("glass_clear"), "clear")
        self.glass_style.addItem(t("glass_frosted"), "frosted")
        self.glass_style.addItem(t("glass_off"), "off")
        self.glass_style.setCurrentIndex(
            max(0, self.glass_style.findData(store.preference("glass_style", "clear")))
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
        self.motion = Toggle(t("animate"))
        self.motion.setChecked(store.preference("motion", "1") == "1")
        form.addRow(self.motion)

        # The phone: switched on in its own window, never saved as a setting.
        card, form = section("phone")
        note = label(t("phone_subtitle"), note=True)
        note.setWordWrap(True)
        form.addRow(note)
        self.phone = button(t("phone_open"))
        self.phone.setAutoDefault(False)
        self.phone.clicked.connect(lambda: self.parent().open_phone())
        form.addRow(self.phone)

        # Fairy Island.
        card, form = section("sounds")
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
        each_title = label("", section=True)
        form.addRow(each_title)
        form.addRow(each)
        self.sound_fold = Fold(each_title, each, t("sound_each"))
        self.wake_sound = Toggle(t("wake_sound"))
        self.wake_sound.setChecked(store.preference("wake_sound", "1") == "1")
        form.addRow(self.wake_sound)
        self.reply_sound = Toggle(t("reply_sound"))
        self.reply_sound.setChecked(store.preference("reply_sound", "1") == "1")
        form.addRow(self.reply_sound)

        card, form = section("updates")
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

        card, form = section("island")
        self.pin = Toggle(t("pin"))
        self.pin.setChecked(store.preference("pin", "1") == "1")
        form.addRow(self.pin)
        self.music_island = Toggle(t("music_island"))
        self.music_island.setChecked(store.preference("music_island", "1") == "1")
        form.addRow(self.music_island)
        self.beat_strength = QSlider(Qt.Orientation.Horizontal)
        self.beat_strength.setRange(50, 150)  # Percent: how high the Island's sound bars jump
        try:
            self.beat_strength.setValue(int(store.preference("beat_strength", "100")))
        except ValueError:
            self.beat_strength.setValue(100)
        self.beat_strength.setAccessibleName(t("beat_strength"))
        form.addRow(t("beat_strength"), self.beat_strength)
        self.special_days(form)
        self.music_lyrics = Toggle(t("music_lyrics"))
        self.music_lyrics.setChecked(store.preference("music_lyrics", "1") == "1")
        form.addRow(self.music_lyrics)
        self.liquid_window = Toggle(t("liquid_window"))
        self.liquid_window.setChecked(store.preference("liquid_window", "1") == "1")
        form.addRow(self.liquid_window)
        self.eye_acts = Toggle(t("eye_acts"))
        self.eye_acts.setChecked(store.preference("eye_acts", "1") == "1")
        form.addRow(self.eye_acts)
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
        self.music_card = Toggle(t("music_card"))
        self.music_card.setChecked(store.preference("music_card", "1") == "1")
        form.addRow(self.music_card)
        self.lyric_shift = QSlider(Qt.Orientation.Horizontal)
        self.lyric_shift.setRange(-30, 30)  # Steps of 50 ms: -1.5 s .. +1.5 s
        try:
            self.lyric_shift.setValue(int(store.preference("music_lyrics_offset", "0")) // 50)
        except ValueError:
            self.lyric_shift.setValue(0)
        self.lyric_shift.setToolTip(t("music_lyrics_offset"))
        form.addRow(t("music_lyrics_offset"), self.lyric_shift)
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

        # Presentations (.pptx).
        card, form = section("decks")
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
        card, form = section("companion")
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
        every = QWidget()
        every_row = QHBoxLayout(every)
        every_row.setContentsMargins(0, 0, 0, 0)
        every_row.addWidget(self.companion_number)
        every_row.addWidget(self.companion_unit)
        every_row.addStretch()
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
        card, form = section("code")
        self.code_root = store.preference("code_root")
        self.code_folder = label(self.code_root or t("code_no_folder_set"), note=True)
        self.code_folder.setWordWrap(True)
        choose = button(t("code_pick_folder"))
        choose.clicked.connect(self.pick_code_folder)
        form.addRow(t("code_folder_label"), self.code_folder)
        form.addRow(choose)
        how = label(t("code_how"), note=True)
        how.setWordWrap(True)
        form.addRow(how)

        # Personality.
        card, form = section("persona")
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
        cards.addStretch(1)
        for form in self.forms:
            center_labels(form)

        footer = QWidget()
        footer.setObjectName("dialogFooter")
        footer.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        bar = QHBoxLayout(footer)
        bar.setContentsMargins(22, 12, 18, 12)
        bar.setSpacing(10)
        self.status = label("", accent=True)
        self.status.setWordWrap(True)
        bar.addWidget(self.status, 1)
        self.dismiss = button(t("settings_close"), flat=True)
        self.save = button(t("settings_save"), primary=True)
        self.save.setDefault(True)
        bar.addWidget(self.dismiss)
        bar.addWidget(self.save)
        root.addWidget(footer)

        available = parent.screen().availableGeometry()
        self.resize(min(900, available.width() - 60), min(680, available.height() - 60))
        # Drop-downs are as wide as their column allows, not as wide as their longest choice, and a row whose
        # label and field do not fit side by side puts the field under the label: nothing runs past the edge.
        for select in self.findChildren(Select):
            select.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            select.setMinimumContentsLength(10)
        for form in self.forms:
            form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        # Open where the user was last time (a sidebar shortcut may still choose another section).
        last = store.preference("settings_section", "provider")
        self.current = last if last in self.cards else "provider"
        self.scroll_to(self.current)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.provider.currentIndexChanged.connect(self.load_profile)
        self.discover.clicked.connect(self.fetch)
        self.remove_secret.clicked.connect(self.forget_key)
        self.dismiss.clicked.connect(self.reject)
        self.save.clicked.connect(self.save_profile)
        self.provider.setCurrentIndex(self.provider.findData(provider))
        self.load_profile()
        self.watch_choices()
        self.status.setText(t("settings_live"))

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
            item.setAutoDefault(False)
            buttons.addWidget(item)
        buttons.addStretch(1)
        form.addRow(buttons)
        self.own_list = QVBoxLayout()
        form.addRow(self.own_list)
        self.show_own_days()

    def save_birthday(self) -> None:
        text = self.birthday.text().strip()
        if text and not holidays.day_month(text):
            self.status.setText(self.t("date_bad"))
            return
        self.store.set_preference("birthday", text)
        self.status.setText(self.t("settings_applied", what=self.t("birthday")))
        self.applied.emit()

    def add_own_day(self) -> None:
        when, name = self.own_date.text().strip(), self.own_name.text().strip()
        if not holidays.day_month(when) or not name:
            self.status.setText(self.t("date_bad"))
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
        self.status.setText(self.t("settings_applied", what=self.t("own_day_name")))
        self.applied.emit()

    def show_own_days(self) -> None:
        while self.own_list.count():
            self.own_list.takeAt(0).widget().deleteLater()
        for index, day in enumerate(holidays.read_own(self.store.preference("own_days"))):
            row = button(f"{day['date']}  {day['name']}  ✕", flat=True)
            row.setAutoDefault(False)
            row.setToolTip(self.t("own_day_remove"))
            row.clicked.connect(lambda checked=False, i=index: self.remove_own_day(i))
            self.own_list.addWidget(row)

    def preview_day(self) -> None:
        """Play the chosen effect now, without using up today's greeting."""
        host, kind = self.parent(), self.own_effect.currentData()
        if hasattr(host, "celebrations"):
            host.celebrations.celebrate([holidays.Day(kind, self.t("effect_" + kind), self.t("effect_" + kind))])

    def showEvent(self, event):
        super().showEvent(event)
        style_titlebar(self, self.colors)
        QTimer.singleShot(0, self, self.focus_section)
        for item in self.index_buttons.values():
            item.recolor()

    def choose_section(self, name):
        """The user picked a section in the index: show it and remember it for next time."""
        self.scroll_to(name)
        self.store.set_preference("settings_section", name)

    def focus_section(self):
        """Put the keyboard in the first control of the section on show (not on the index, which looked
        like a second chosen section)."""
        card = self.cards.get(getattr(self, "current", ""))
        if card is None or self.focusWidget() not in (None, *self.index_buttons.values()):
            return
        for widget in card.findChildren(QWidget):
            if (
                widget.isVisibleTo(card)
                and widget.isEnabled()
                and widget.focusPolicy() & Qt.FocusPolicy.TabFocus
                and not isinstance(widget, QLabel)
            ):
                widget.setFocus(Qt.FocusReason.OtherFocusReason)
                return

    def scroll_to(self, name):
        """Show one section at a time (a long page of everything was too busy to read)."""
        self.current = name
        for key, card in self.cards.items():
            card.setVisible(key == name)
        for key, item in self.index_buttons.items():
            item.setChecked(key == name)
        self.scroll.verticalScrollBar().setValue(0)

    def show_section(self, name):
        """Scroll to and focus the control for a sidebar shortcut."""
        target = {"web": self.web_mode, "desktop": self.desktop_launch}.get(name)
        if target is None:
            return

        def reveal():
            self.scroll_to(name)
            target.setFocus(Qt.FocusReason.OtherFocusReason)

        QTimer.singleShot(0, self, reveal)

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
            Provider.COMPATIBLE: "compatible_setup",
            Provider.FAIRY: "fairy_setup",
        }.get(provider, "local_setup")
        self.help.setText(self.t(help_key))
        self.status.clear()

    def profile(self) -> Profile:
        return Profile.checked(
            Provider(self.provider.currentData()), self.endpoint.text(), self.model.currentText()
        )

    def say(self, error: FairyError) -> None:
        self.status.setText(self.t.error(error.code))

    def fetch(self) -> None:
        try:
            profile = self.profile()
            if (
                self.web_mode.currentData() == "offline"
                or self.store.preference("web_mode") == "offline"
            ) and not profile.local:
                self.status.setText(self.t("web_local_only"))
                return
            secret = self.secret.text().strip() or self.credentials.read(profile)
            api = ChatProvider(profile, secret)
        except FairyError as error:
            self.say(error)
            return
        self.status.setText(self.t("fetching"))
        self.set_busy(True)
        self.worker = RequestWorker(api.models(), self)
        self.worker.outcome.connect(self.model_result)
        self.worker.finished.connect(self.request_finished)
        self.worker.start()

    def model_result(self, status: str, result) -> None:
        if status == "error":
            self.status.setText(self.t.error(result))
        elif status == "complete":
            existing = self.model.currentText().strip()
            self.model.clear()
            self.model.addItems(result)
            if existing or len(result) != 1:
                self.model.setEditText(existing)
            self.status.setText(
                self.t("fetched", count=len(result)) if result else self.t("no_models")
            )
        else:
            self.status.clear()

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
        host = self.parent()
        QTimer.singleShot(0, self.reject)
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
            self.endpoint,
            self.model,
            self.secret,
            self.discover,
            self.remove_secret,
            self.save,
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
        self.status.setText(self.t("key_removed"))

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
        self.orb_on.setChecked(False)
        self.eye_sleep.setValue(5)
        self.island_holo.setCurrentIndex(self.island_holo.findData("medium"))
        self.full.setChecked(False)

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
        host = self.parent()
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
            self.choice_made()

    def choices(self) -> list[tuple[str, object]]:
        """What is chosen with a switch, list or slider. These apply at once; typed fields wait for Save."""
        return [
            ("quality", self.quality.currentText()),
            ("reply_sound", int(self.reply_sound.isChecked())),
            ("wake_sound", int(self.wake_sound.isChecked())),
            ("glass", self.glass.value()),
            ("glass_style", self.glass_style.currentData()),
            ("pin", int(self.pin.isChecked())),
            ("align", self.align.currentIndex()),
            ("island_scale", self.island_size.value()),
            ("island_gap", self.island_gap.value()),
            ("island_holo", self.island_holo.currentData()),
            ("hide_full", int(self.full.isChecked())),
            ("island_magnet", int(self.magnet_open.isChecked())),
            ("music_island", int(self.music_island.isChecked())),
            ("beat_strength", self.beat_strength.value()),
            ("holidays_on", int(self.holidays_on.isChecked())),
            ("music_lyrics", int(self.music_lyrics.isChecked())),
            ("music_card", int(self.music_card.isChecked())),
            ("liquid_window", int(self.liquid_window.isChecked())),
            ("eye_acts", int(self.eye_acts.isChecked())),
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
            ("desktop_control", int(self.desktop_control.isChecked())),
            ("desktop_launch", int(self.desktop_launch.isChecked())),
            ("desktop_prompt", int(self.desktop_prompt.isChecked())),
            ("desktop_hotkey", self.desktop_hotkey.currentData()),
            ("screen_hotkey", self.screen_hotkey.currentData()),
            ("quick_hotkey", self.quick_hotkey.currentData()),
            ("screen_auto", int(self.screen_auto.isChecked())),
            ("code_root", self.code_root),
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
            self.touched = next((name.text() for name in names if isinstance(name, QLabel)), "")
        self.later.start()

    def apply_now(self) -> None:
        self.later.stop()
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
        self.status.setText(self.t("settings_applied", what=self.touched.replace("\u200b", "")))
        self.applied.emit()

    def save_profile(self) -> None:
        try:
            profile = self.profile()
            searx = searx_endpoint(self.searx.text())
            try:
                home_endpoint = home_iot.endpoint(self.home_endpoint.text())
                home_entities = {
                    kind: home_iot.entity(kind, field.text())
                    for kind, field in self.home_entities.items()
                }
            except ValueError as error:
                self.status.setText(self.t(f"home_invalid_{error.args[0]}"))
                return
            home_token = self.home_token.text().strip()
            if self.home_enabled.isChecked() and (
                not home_endpoint
                or not any(home_entities.values())
                or not (home_token or self.credentials.read(home_iot.token_slot(home_endpoint)))
            ):
                self.status.setText(self.t("home_setup"))
                return
            if home_token and not home_endpoint:
                self.status.setText(self.t("home_setup"))
                return
            secret = self.secret.text().strip()
            saved = secret or self.credentials.read(profile)
            if profile.model or secret:
                ChatProvider(profile, saved)
            if secret:
                self.credentials.write(profile, secret)
            for name, field in self.search_keys.items():
                if field.text().strip():
                    self.credentials.write(KEY_PROFILES[name], field.text().strip())
            if home_token:
                self.credentials.write(home_iot.token_slot(home_endpoint), home_token)
            for key, value in (
                *self.choices(),
                ("home_enabled", int(self.home_enabled.isChecked())),
                ("home_endpoint", home_endpoint),
                ("home_temperature_entity", home_entities["temperature"]),
                ("home_light_entity", home_entities["light"]),
                ("web_searx", searx),
                ("imagegen_endpoint", self.image_endpoint.text().strip()),
                ("imagegen_model", self.image_model.text().strip()),
            ):
                self.store.set_preference(key, str(value))
            self.store.save_settings(
                profile,
                self.language.currentData(),
                self.theme.currentData(),
                persona=Persona(
                    self.address.currentData(), self.humor.currentData(), self.detail.currentData()
                ),
            )
        except FairyError as error:
            self.say(error)
            return
        self.accept()

    def reject(self) -> None:
        if self.worker is not None:
            self.worker.cancel()
            self.worker.wait()
        if self.later is not None and self.later.isActive():
            self.apply_now()  # A change made just before closing is not lost
        effects.configure()
        super().reject()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
        else:
            super().keyPressEvent(event)
