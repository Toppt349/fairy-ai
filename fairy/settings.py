from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .core import CLOUD_PROVIDERS, DEFAULT_ENDPOINTS, FairyError, Profile, Provider
from .credentials import Credentials
from .persona import ADDRESS, DETAIL, HUMOR, Persona
from .providers import ChatProvider
from .research import KEY_PROFILES, MODES, searx_endpoint
from .storage import Storage
from .strings import Strings
from .widgets import Select, button, label
from .worker import RequestWorker


class Settings(QDialog):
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
        self.setWindowTitle(t("settings"))
        self.setMinimumWidth(530)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 23, 26, 23)
        layout.setSpacing(14)
        layout.addWidget(label(t("settings"), heading=True))
        self.help = label("", muted=True)
        self.help.setWordWrap(True)
        layout.addWidget(self.help)
        self.scroll = scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        panel = QWidget()
        panel.setObjectName("settingsFields")
        scroll.setWidget(panel)
        form = QFormLayout(panel)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setSpacing(10)

        form.addRow(label(t("provider"), accent=True))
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
        form.addRow(t("model"), self.model)
        self.secret = QLineEdit()
        self.secret.setEchoMode(QLineEdit.EchoMode.Password)
        self.secret.setPlaceholderText(t("key_hint"))
        form.addRow(t("key"), self.secret)
        form.addRow(label(t("web_settings"), accent=True))
        self.web_mode = Select()
        for mode in MODES:
            self.web_mode.addItem(t("web_" + mode), mode)
        self.web_mode.setCurrentIndex(
            max(0, self.web_mode.findData(store.preference("web_mode", "auto")))
        )
        form.addRow(t("web_settings"), self.web_mode)
        self.web_consent = QCheckBox(t("web_consent"))
        self.web_consent.setChecked(store.preference("web_consent", "0") == "1")
        form.addRow(self.web_consent)
        self.desktop_control = QCheckBox(t("desktop_consent"))
        self.desktop_control.setChecked(store.preference("desktop_control") == "1")
        form.addRow(self.desktop_control)
        self.desktop_launch = QCheckBox(t("desktop_launch_enable"))
        self.desktop_launch.setChecked(store.preference("desktop_launch") == "1")
        form.addRow(self.desktop_launch)
        self.web_budget = QSpinBox()
        self.web_budget.setRange(5, 30)
        self.web_budget.setValue(int(store.preference("web_budget", "16")))
        form.addRow(t("web_budget"), self.web_budget)
        self.searx = QLineEdit(store.preference("web_searx"))
        self.searx.setPlaceholderText("http://127.0.0.1:8080")
        form.addRow("SearXNG", self.searx)
        self.search_keys = {}
        for name, key_profile in KEY_PROFILES.items():
            field = QLineEdit()
            field.setEchoMode(QLineEdit.EchoMode.Password)
            field.setPlaceholderText(t("key_hint") if credentials.read(key_profile) else t("key"))
            self.search_keys[name] = field
            form.addRow(name.title() + " API key", field)
        form.addRow(label(t("appearance"), accent=True))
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
        self.motion = QCheckBox(t("animate"))
        self.motion.setChecked(store.preference("motion", "1") == "1")
        form.addRow(t("motion"), self.motion)
        self.reply_sound = QCheckBox(t("reply_sound"))
        self.reply_sound.setChecked(store.preference("reply_sound", "1") == "1")
        form.addRow(self.reply_sound)
        self.quality = Select()
        self.quality.addItems(["Eco", "Balanced", "Premium"])
        self.quality.setCurrentText(parent.quality)
        form.addRow(t("performance"), self.quality)
        self.glass = QSlider(Qt.Orientation.Horizontal)
        self.glass.setRange(195, 255)
        self.glass.setValue(parent.glass_alpha)
        form.addRow(t("opacity"), self.glass)
        form.addRow(label("Fairy Island", accent=True))
        self.pin = QCheckBox(t("pin"))
        self.pin.setChecked(store.preference("pin", "1") == "1")
        form.addRow("Fairy Island", self.pin)
        self.align = Select()
        self.align.addItems(["↖", "↑", "↗"])
        self.align.setCurrentIndex(int(store.preference("align", "1")))
        form.addRow(t("position"), self.align)
        self.island_size = QSlider(Qt.Orientation.Horizontal)
        self.island_size.setRange(90, 125)
        self.island_size.setValue(int(store.preference("island_scale", "100")))
        form.addRow(t("island_size"), self.island_size)
        self.full = QCheckBox(t("hide_full"))
        self.full.setChecked(store.preference("hide_full", "0") == "1")
        form.addRow(self.full)
        reset = button(t("reset_ui"), flat=True)
        reset.clicked.connect(self.reset_appearance)
        form.addRow(reset)
        form.addRow(label(t("persona"), accent=True))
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
        layout.addWidget(scroll, 1)
        self.resize(
            570, min(640, parent.height() - 30, parent.screen().availableGeometry().height() - 50)
        )

        actions = QHBoxLayout()
        self.discover = button(t("fetch"))
        self.remove_secret = button(t("clear_key"), flat=True)
        actions.addWidget(self.discover)
        actions.addWidget(self.remove_secret)
        layout.addLayout(actions)
        self.status = label("", accent=True)
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(36)
        layout.addWidget(self.status)

        footer = QHBoxLayout()
        self.dismiss = button(t("cancel"), flat=True)
        self.save = button(t("save"), primary=True)
        self.save.setDefault(True)
        footer.addStretch(1)
        footer.addWidget(self.dismiss)
        footer.addWidget(self.save)
        layout.addLayout(footer)
        self.provider.currentIndexChanged.connect(self.load_profile)
        self.discover.clicked.connect(self.fetch)
        self.remove_secret.clicked.connect(self.forget_key)
        self.dismiss.clicked.connect(self.reject)
        self.save.clicked.connect(self.save_profile)
        self.provider.setCurrentIndex(self.provider.findData(provider))
        self.load_profile()

    def show_section(self, name):
        """Scroll to and focus the control for a sidebar shortcut."""
        target = {"web": self.web_mode, "desktop": self.desktop_control}.get(name)
        if target is None:
            return

        def reveal():
            self.scroll.ensureWidgetVisible(target, 0, 90)
            target.setFocus(Qt.FocusReason.OtherFocusReason)

        QTimer.singleShot(0, self, reveal)

    def load_profile(self) -> None:
        provider = Provider(self.provider.currentData())
        profile = self.store.profile(provider)
        self.endpoint.setText(profile.endpoint)
        self.endpoint.setReadOnly(provider in CLOUD_PROVIDERS)
        self.endpoint.setPlaceholderText(DEFAULT_ENDPOINTS[Provider.LM_STUDIO])
        self.model.clear()
        self.model.setEditText(profile.model)
        self.secret.clear()
        help_key = {
            **dict.fromkeys(CLOUD_PROVIDERS, "cloud_setup"),
            Provider.COMPATIBLE: "compatible_setup",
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
        self.motion.setChecked(True)
        self.quality.setCurrentText("Balanced")
        self.glass.setValue(245)
        self.pin.setChecked(True)
        self.align.setCurrentIndex(1)
        self.island_size.setValue(100)
        self.full.setChecked(False)

    def save_profile(self) -> None:
        try:
            profile = self.profile()
            searx = searx_endpoint(self.searx.text())
            secret = self.secret.text().strip()
            saved = secret or self.credentials.read(profile)
            if profile.model or secret:
                ChatProvider(profile, saved)
            if secret:
                self.credentials.write(profile, secret)
            for name, field in self.search_keys.items():
                if field.text().strip():
                    self.credentials.write(KEY_PROFILES[name], field.text().strip())
            for key, value in (
                ("quality", self.quality.currentText()),
                ("reply_sound", int(self.reply_sound.isChecked())),
                ("glass", self.glass.value()),
                ("pin", int(self.pin.isChecked())),
                ("align", self.align.currentIndex()),
                ("island_scale", self.island_size.value()),
                ("hide_full", int(self.full.isChecked())),
                ("web_mode", self.web_mode.currentData()),
                ("web_consent", int(self.web_consent.isChecked())),
                ("desktop_control", int(self.desktop_control.isChecked())),
                ("desktop_launch", int(self.desktop_launch.isChecked())),
                ("web_budget", self.web_budget.value()),
                ("web_searx", searx),
            ):
                self.store.set_preference(key, str(value))
            self.store.set_preference("motion", str(int(self.motion.isChecked())))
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
        super().reject()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
        else:
            super().keyPressEvent(event)
