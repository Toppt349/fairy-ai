from PySide6.QtWidgets import QDialog, QLineEdit, QListWidget, QVBoxLayout

from .core import FairyError, Profile
from .providers import ChatProvider
from .widgets import button, label
from .worker import RequestWorker


class ModelBrowser(QDialog):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.worker = None
        self.t = main.t
        self.setWindowTitle(self.t("models"))
        self.resize(490, 430)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.addWidget(label(self.t("models"), heading=True))
        layout.addWidget(
            label(str(main.profile.provider) + "   ·   " + main.profile.endpoint, muted=True)
        )
        self.search = QLineEdit(placeholderText=self.t("model_search"))
        self.search.setAccessibleName(self.t("model_search"))
        layout.addWidget(self.search)
        self.list = QListWidget()
        layout.addWidget(self.list, 1)
        self.status = label("", muted=True)
        layout.addWidget(self.status)
        self.refresh = button(self.t("fetch"))
        self.use = button(self.t("save"), primary=True)
        layout.addWidget(self.refresh)
        layout.addWidget(self.use)
        self.search.textChanged.connect(self.filter)
        self.refresh.clicked.connect(self.discover)
        self.use.clicked.connect(self.choose)
        self.list.itemDoubleClicked.connect(self.choose)
        self.list.itemSelectionChanged.connect(
            lambda: self.use.setEnabled(bool(self.list.selectedItems()))
        )
        self.use.setEnabled(False)
        self.discover()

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
            self.list.addItems(result)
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

    def done(self, result):
        if self.worker:
            self.worker.cancel()
            self.worker.wait()
        super().done(result)
