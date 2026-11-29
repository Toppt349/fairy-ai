from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .core import FairyError, Profile
from .icons import icon
from .local_llm_ui import LocalSetupDialog
from .material import style_titlebar
from .providers import ChatProvider
from .widgets import button, dialog_header, label
from .worker import RequestWorker


class ModelBrowser(QDialog):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.worker = None
        self.t = main.t
        self.colors = main.colors
        self.motion_enabled = main.motion_enabled
        self.setWindowTitle(self.t("models"))
        self.resize(520, 520)
        dpr = main.devicePixelRatioF()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        layout = QVBoxLayout()
        layout.setContentsMargins(22, 20, 22, 16)
        layout.setSpacing(12)
        root.addLayout(layout, 1)
        layout.addWidget(
            dialog_header(
                "models",
                self.t("models"),
                f"{main.profile.provider}  ·  {main.profile.endpoint}",
                self.colors,
                dpr,
            )
        )
        self.search = QLineEdit(placeholderText=self.t("model_search"))
        self.search.setAccessibleName(self.t("model_search"))
        self.search.addAction(
            icon("search", self.colors.muted, 16, dpr), QLineEdit.ActionPosition.LeadingPosition
        )
        layout.addWidget(self.search)
        self.list = QListWidget()
        self.list.setIconSize(QSize(16, 16))
        layout.addWidget(self.list, 1)
        footer = QWidget()
        footer.setObjectName("dialogFooter")
        footer.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        bar = QHBoxLayout(footer)
        bar.setContentsMargins(22, 12, 18, 12)
        bar.setSpacing(10)
        self.status = label("", muted=True)
        bar.addWidget(self.status, 1)
        self.refresh = button(self.t("fetch"), flat=True)
        self.refresh.setIcon(icon("refresh", self.colors.accent, 16, dpr))
        self.use = button(self.t("save"), primary=True)
        self.local = button(self.t("local_button"), flat=True)
        bar.addWidget(self.local)
        bar.addWidget(self.refresh)
        bar.addWidget(self.use)
        root.addWidget(footer)
        self.search.textChanged.connect(self.filter)
        self.refresh.clicked.connect(self.discover)
        self.local.clicked.connect(self.install_local)
        self.use.clicked.connect(self.choose)
        self.list.itemDoubleClicked.connect(self.choose)
        self.list.itemSelectionChanged.connect(
            lambda: self.use.setEnabled(bool(self.list.selectedItems()))
        )
        self.use.setEnabled(False)
        self.discover()

    def showEvent(self, event):
        super().showEvent(event)
        style_titlebar(self, self.colors)

    def discover(self):
        try:
            profile = self.main.profile
            if self.main.store.preference("web_mode") == "offline" and not profile.local:
                self.status.setText(self.t("web_local_only"))
                return
            client = ChatProvider(profile, self.main.credentials.read(profile))
        except FairyError as exc:
            self.status.setText(self.t.error(exc.code))
            return
        self.refresh.setEnabled(False)
        self.status.setText(self.t("fetching"))
        self.worker = RequestWorker(client.models(), self)
        self.worker.outcome.connect(self.result)
        self.worker.finished.connect(self.finished_request)
        self.worker.start()

    def result(self, state, result):
        if state == "complete":
            self.main.seen_endpoints.add(self.main.profile.endpoint)
            self.list.clear()
            current = self.main.profile.model
            mark = icon("check", self.colors.accent, 16, self.devicePixelRatioF())
            for name in result:
                item = QListWidgetItem(name)
                if name == current:
                    # The saved model from the active profile, not a guess.
                    item.setIcon(mark)
                    item.setToolTip(self.t("model_current"))
                self.list.addItem(item)
            self.filter(self.search.text())
            self.status.setText(
                self.t("model_count", count=len(result)) if result else self.t("no_models")
            )
        elif state == "error":
            self.status.setText(self.t.error(result))

    def finished_request(self):
        self.worker.deleteLater()
        self.worker = None
        self.refresh.setEnabled(True)

    def filter(self, query):
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(query.casefold() not in item.text().casefold())
        self.list.clearSelection()

    def choose(self, *args):
        selected = self.list.selectedItems()
        if selected:
            p = self.main.profile
            try:
                self.main.store.save_settings(
                    Profile.checked(p.provider, p.endpoint, selected[0].text()),
                    self.t.language,
                    self.main.store.preference("theme", "dark"),
                )
            except FairyError as exc:
                self.status.setText(self.t.error(exc.code))
                return
            self.accept()

    def install_local(self):
        dialog = LocalSetupDialog(self.main)
        installed = dialog.exec()
        dialog.deleteLater()
        if installed:
            self.accept()  # The window reloads the saved provider

    def done(self, result):
        if self.worker:
            self.worker.cancel()
            self.worker.wait()
        super().done(result)
