"""Search Hugging Face and install a model, after the user confirms what will be downloaded."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QListView,
    QListWidget,
    QVBoxLayout,
)

from . import hub
from .core import DEFAULT_ENDPOINTS, FairyError, Profile, Provider
from .local_llm import shared
from .local_task import TaskDialog, size_words
from .model_files import Library, install_files, load_catalog
from .widgets import button, label
from .workspace import memory


class SearchDialog(TaskDialog):
    def __init__(
        self,
        main,
        library: Library | None = None,
        search=hub.search,
        files=hub.repo_files,
        installer=install_files,
        card_memory=None,
    ):
        super().__init__(main, "search_title", "search_subtitle", 900, 640)
        self.library = library or Library()
        self.catalog = load_catalog()
        self.find, self.files, self.installer = search, files, installer
        self.card_memory = card_memory or (lambda: shared().card_memory())
        self.card = None
        self.repos, self.found = [], None
        row = QHBoxLayout()
        self.words = QLineEdit(placeholderText=self.t("search_words"))
        self.words.setAccessibleName(self.t("search_words"))
        self.go = button(self.t("search_go"))
        self.go.setAutoDefault(False)
        self.order = QComboBox()
        self.order.setAccessibleName(self.t("search_order"))
        for key in hub.ORDERS:
            self.order.addItem(self.t("search_order_" + key), key)
        row.addWidget(self.words, 1)
        row.addWidget(self.order)
        row.addWidget(self.go)
        self.body.addLayout(row)
        place = QHBoxLayout()
        self.where = label("", muted=True)
        self.where.setWordWrap(True)
        self.change_folder = button(self.t("search_folder_change"), flat=True)
        self.change_folder.setAutoDefault(False)
        self.change_folder.clicked.connect(self.choose_folder)
        place.addWidget(self.where, 1)
        place.addWidget(self.change_folder)
        self.body.addLayout(place)
        self.show_folder()
        # Side by side: a scaled laptop screen has width to spare but little height.
        self.repo_list, self.file_list = QListWidget(), QListWidget()
        columns = QHBoxLayout()
        for box, key in ((self.repo_list, "search_models"), (self.file_list, "search_files")):
            box.setAccessibleName(self.t(key))
            box.setWordWrap(True)
            box.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            box.setResizeMode(QListView.ResizeMode.Adjust)
            column = QVBoxLayout()
            heading = label(self.t(key), muted=True)
            heading.setWordWrap(True)
            column.addWidget(heading)
            column.addWidget(box, 1)
            columns.addLayout(column, 1)
        self.body.addLayout(columns, 1)
        self.vision = QCheckBox()
        self.vision.hide()
        self.body.addWidget(self.vision)
        self.get = button(self.t("search_install"), primary=True)
        self.get.setAutoDefault(False)
        self.footer.addWidget(self.get, 0, Qt.AlignmentFlag.AlignRight)
        self.busy_items = [
            self.words,
            self.order,
            self.change_folder,
            self.go,
            self.repo_list,
            self.file_list,
            self.vision,
        ]
        self.go.clicked.connect(self.search_now)
        self.words.returnPressed.connect(self.search_now)
        self.repo_list.currentRowChanged.connect(self.open_repo)
        self.file_list.currentRowChanged.connect(lambda _: self.refresh())
        self.get.clicked.connect(self.install)
        self.refresh()
        if self.offline:
            self.status.setText(self.t("local_offline"))

    def refresh(self):
        online = not self.offline and self.worker is None
        self.go.setEnabled(online)
        self.get.setEnabled(online and self.choice() is not None)

    def choice(self):
        row = self.file_list.currentRow()
        if self.found is None or self.found.gated or not 0 <= row < len(self.found.models):
            return None
        return self.found.models[row]

    def show_folder(self):
        self.where.setText(self.t("search_folder", folder=self.library.folder))

    def choose_folder(self):
        chosen = QFileDialog.getExistingDirectory(
            self, self.t("search_folder_change"), str(self.library.folder)
        )
        if not chosen:
            return
        try:
            self.library.set_folder(Path(chosen))
        except OSError:
            self.status.setText(self.t("local_folder_denied"))
            return
        self.status.setText("")
        self.show_folder()

    def search_now(self):
        words, order = self.words.text().strip(), self.order.currentData()
        if self.offline or self.worker or not (words or order in hub.NEWEST):
            return
        self.repo_list.clear()
        self.clear_files()
        self.run_job(lambda **_: self.find(words, sort=order), self.show_repos, "search_busy")

    def show_repos(self, repos):
        self.repos = repos
        for repo in repos:
            line = (
                self.t("search_gated", name=repo.id)
                if repo.gated
                else self.t(
                    "search_repo",
                    name=repo.id,
                    license=repo.license or self.t("search_unknown_license"),
                    downloads=f"{repo.downloads:,}",
                    likes=f"{repo.likes:,}",
                )
            )
            if repo.updated and not repo.gated:
                line += self.t("search_updated", date=repo.updated)
            self.repo_list.addItem(line)
        if not repos:
            self.status.setText(self.t("search_none"))

    def clear_files(self):
        self.found = None
        self.file_list.clear()
        self.vision.hide()
        self.vision.setChecked(False)
        self.refresh()

    def open_repo(self, row):
        if self.worker or not 0 <= row < len(self.repos):
            return
        repo = self.repos[row]
        self.clear_files()
        if repo.gated or self.offline:
            return

        def read(**_):
            return self.files(repo.id), self.card_memory()

        self.run_job(read, self.show_files, "search_busy")

    def fit_of(self, size: int) -> str:
        ram = memory()
        return hub.fit(size, self.card, ram.total if ram else 0)

    def show_files(self, result):
        self.found, self.card = result
        for choice in self.found.models:
            self.file_list.addItem(
                f"{choice.label} · {size_words(choice.bytes)} · "
                + self.t("search_fit_" + self.fit_of(choice.bytes))
            )
        if self.found.vision:
            self.vision.setText(self.t("search_vision", size=size_words(self.eyes().bytes)))
            self.vision.show()
        if not self.found.models:
            self.status.setText(self.t("search_no_files"))
        self.refresh()

    def eyes(self):
        # The smallest vision file: the card has little room to spare
        return min(self.found.vision, key=lambda c: c.bytes)

    def install(self):
        choice, found = self.choice(), self.found
        if choice is None or self.worker or self.offline:
            return
        eyes = self.eyes().files[0] if self.vision.isChecked() else None
        files = [*choice.files, *([eyes] if eyes else [])]
        if not self.library.engine_exe(self.catalog.engine):
            files.append(self.catalog.engine.file)
        body = self.t(
            "search_confirm",
            repo=found.repo,
            files="\n".join(f"• {f.name} ({size_words(f.bytes)})" for f in files),
            size=size_words(sum(f.bytes for f in files)),
            license=found.license or self.t("search_unknown_license"),
            folder=self.library.folder,
        )
        if self.fit_of(choice.bytes) == "big":
            body += self.t("search_too_big")
        if not self.main.confirm(self.t("search_title"), body, self.t("local_download")):
            return

        def operation(progress, cancelled):
            return self.installer(
                self.library,
                self.catalog,
                found.repo,
                found.revision,
                choice.files,
                eyes,
                progress=progress,
                cancelled=cancelled,
            )

        self.run_job(operation, self.use, "local_working")

    def use(self, installed):
        try:
            profile = Profile.checked(
                Provider.FAIRY, DEFAULT_ENDPOINTS[Provider.FAIRY], installed.name
            )
            self.main.store.save_settings(
                profile, self.t.language, self.main.store.preference("theme", "dark")
            )
        except FairyError as exc:
            self.status.setText(self.t.error(exc.code))
            return
        self.accept()
