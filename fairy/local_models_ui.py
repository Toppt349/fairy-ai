"""The models Fairy can run: use one, drop one, and attach or detach its vision file."""

from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QListWidget, QVBoxLayout

from .core import DEFAULT_ENDPOINTS, FairyError, Profile, Provider
from .local_llm import shared
from .local_task import Embeddable
from .material import style_titlebar
from .model_files import Library
from .widgets import button, dialog_header, label


class ModelsDialog(Embeddable):
    def __init__(self, main, library: Library | None = None, engine=None):
        super().__init__(main)
        self.main, self.t, self.colors = main, main.t, main.colors
        self.library = library or Library()
        self.engine = engine or shared()
        self.shown = []
        self.setWindowTitle(self.t("models_title"))
        screen = self.screen().availableGeometry()
        self.resize(min(620, screen.width() - 40), min(480, screen.height() - 60))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 16)
        layout.setSpacing(10)
        self.head = dialog_header(
            "models",
            self.t("models_title"),
            self.t("models_subtitle"),
            self.colors,
            main.devicePixelRatioF(),
        )
        layout.addWidget(self.head)
        self.list = QListWidget()
        self.list.setSpacing(4)
        self.list.setWordWrap(True)
        self.list.setMinimumHeight(70)
        self.list.setAccessibleName(self.t("models_title"))
        layout.addWidget(self.list, 1)
        self.status = label("", muted=True)
        self.status.setWordWrap(True)
        self.status.hide()  # Takes room only when there is something to say
        layout.addWidget(self.status)
        row = QHBoxLayout()
        self.remove = button("")
        self.eyes = button("")
        self.use = button(self.t("models_use"), primary=True)
        for item in (self.remove, self.eyes, self.use):
            item.setAutoDefault(False)
            item.setMinimumHeight(40)
        row.addWidget(self.remove)
        row.addWidget(self.eyes)
        row.addStretch()
        row.addWidget(self.use)
        layout.addLayout(row)
        self.list.currentRowChanged.connect(self.selected)
        self.list.itemDoubleClicked.connect(lambda _: self.choose())
        self.use.clicked.connect(self.choose)
        self.remove.clicked.connect(self.drop)
        self.eyes.clicked.connect(self.vision)
        self.fill()

    def showEvent(self, event):
        super().showEvent(event)
        style_titlebar(self, self.colors)

    def fill(self):
        row = self.list.currentRow()
        self.shown = self.library.models()
        self.list.clear()
        store = self.main.store
        using = None
        if store.preference("provider") == Provider.FAIRY:
            using = store.profile(Provider.FAIRY).model
        for model in self.shown:
            size = model.path.stat().st_size / 1e9
            parts = [model.name, f"{size:.2f} GB"]
            if model.name == using:
                parts.insert(0, "✓ " + self.t("models_using"))
            if model.mmproj:
                parts.append(self.t("models_sees"))
            parts.append(self.t("models_owned" if model.owned else "models_yours"))
            self.list.addItem(" · ".join(parts))
            self.list.item(self.list.count() - 1).setToolTip(str(model.path))
        if row < 0:  # First time: start on the model in use, so the buttons are ready
            row = next((i for i, m in enumerate(self.shown) if m.name == using), 0)
        self.list.setCurrentRow(min(row, len(self.shown) - 1))
        self.selected(self.list.currentRow())
        if not self.shown:
            self.say(self.t("models_none"))

    def say(self, text: str):
        self.status.setText(text)
        self.status.setVisible(bool(text))

    def current(self):
        row = self.list.currentRow()
        return self.shown[row] if 0 <= row < len(self.shown) else None

    def selected(self, _row):
        model = self.current()
        for item in (self.use, self.remove, self.eyes):
            item.setEnabled(model is not None)
        self.remove.setText(self.t("models_delete" if model and model.owned else "models_forget"))
        self.eyes.setText(self.t("models_eyes_off" if model and model.mmproj else "models_eyes_on"))

    def choose(self):
        model = self.current()
        try:
            profile = Profile.checked(Provider.FAIRY, DEFAULT_ENDPOINTS[Provider.FAIRY], model.name)
            self.main.store.save_settings(
                profile, self.t.language, self.main.store.preference("theme", "dark")
            )
        except FairyError as exc:
            self.say(self.t.error(exc.code))
            return
        self.accept()

    def drop(self):
        model = self.current()
        body = self.t("models_confirm_delete" if model.owned else "models_confirm_forget")
        if not self.main.confirm(
            self.t("models_title"), f"{model.name}\n\n{body}", self.remove.text()
        ):
            return
        self.engine.close()  # A running engine holds its file open
        try:
            self.library.remove(model.name, delete_files=True)
        except OSError:
            self.say(self.t("local_error_file"))
            return
        self.fill()

    def vision(self):
        model = self.current()
        path = None
        if not model.mmproj:
            chosen, _ = QFileDialog.getOpenFileName(
                self, self.t("models_eyes_on"), str(model.path.parent), "GGUF (*.gguf)"
            )
            if not chosen:
                return
            path = Path(chosen)
        try:
            self.library.set_vision(model.name, path)
        except (OSError, ValueError):
            self.say(self.t("local_error_file"))
            return
        self.engine.close()  # The next question loads it the new way
        self.say("")
        self.fill()
