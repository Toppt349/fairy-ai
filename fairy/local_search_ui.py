"""Search Hugging Face and install a model, after the user confirms what will be downloaded."""

import os
import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
)

from . import hub
from .core import DEFAULT_ENDPOINTS, FairyError, Profile, Provider
from .local_llm import shared
from .local_task import TaskDialog, size_words
from .model_files import Library, install_files, load_catalog
from .widgets import button, label
from .workspace import memory

# (label key, words to search, order)
QUICK = (
    ("thai", "typhoon", "downloads"), ("gemma", "gemma", "downloads"), ("qwen", "qwen", "downloads"),
    ("llama", "llama", "downloads"), ("code", "coder", "downloads"), ("vision", "vl", "downloads"),
    ("new", "", "lastModified"),
)
FIT_COLORS = {"gpu": "#5fd08a", "mixed": "#f0b95a", "big": "#ff7b7b"}


def drives() -> list[tuple[str, int]]:
    """Each drive that can be read, with its free bytes."""
    found = []
    for drive in os.listdrives() if hasattr(os, "listdrives") else []:
        try:
            found.append((drive, shutil.disk_usage(drive).free))
        except OSError:
            continue  # An empty card reader or disc drive
    return found


class SearchDialog(TaskDialog):
    searched = Signal()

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
        quick = QHBoxLayout()
        quick.setSpacing(6)
        self.quick = {}
        for key, words, order in QUICK:
            chip = button(self.t("search_quick_" + key))
            chip.setAutoDefault(False)
            chip.clicked.connect(lambda checked=False, w=words, o=order: self.search_for(w, o))
            self.quick[key] = chip
            quick.addWidget(chip)
        quick.addStretch(1)
        self.body.addLayout(quick)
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
        card = QFrame()
        card.setObjectName("card")
        place = QVBoxLayout(card)
        self.where = label("")
        self.where.setWordWrap(True)
        place.addWidget(self.where)
        choose = QHBoxLayout()
        self.drive = QComboBox()
        self.drive.setAccessibleName(self.t("search_drive"))
        self.drive.addItem(self.t("search_drive"), "")
        for name, free in drives():
            self.drive.addItem(self.t("search_drive_item", drive=name, free=size_words(free)), name)
        self.drive.activated.connect(self.choose_drive)
        self.change_folder = button(self.t("search_folder_change"))
        self.change_folder.setAutoDefault(False)
        self.change_folder.clicked.connect(self.choose_folder)
        self.open_folder = button(self.t("search_folder_open"), flat=True)
        self.open_folder.setAutoDefault(False)
        self.open_folder.clicked.connect(self.show_in_explorer)
        for item in (self.drive, self.change_folder, self.open_folder):
            choose.addWidget(item)
        choose.addStretch(1)
        place.addLayout(choose)
        self.body.addWidget(card)
        self.show_folder()
        # Side by side: a scaled laptop screen has width to spare but little height.
        self.repo_list, self.file_list = QListWidget(), QListWidget()
        columns = QHBoxLayout()
        for box, key in ((self.repo_list, "search_models"), (self.file_list, "search_files")):
            box.setAccessibleName(self.t(key))
            box.setWordWrap(True)
            box.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            box.setResizeMode(QListView.ResizeMode.Adjust)
            box.setSpacing(4)
            box.setMinimumHeight(180)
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
        self.hint(self.repo_list, "search_start")
        self.hint(self.file_list, "search_pick")
        self.busy_items = [
            *self.quick.values(),
            self.drive,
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

    def hint(self, box, key: str) -> None:
        """Say what to do in an empty list; it cannot be chosen."""
        item = QListWidgetItem(self.t(key))
        item.setFlags(Qt.ItemFlag.NoItemFlags)
        box.addItem(item)

    def search_for(self, words: str, order: str) -> None:
        self.words.setText(words)
        self.order.setCurrentIndex(self.order.findData(order))
        self.search_now()

    def refresh(self):
        online = not self.offline and self.worker is None
        self.go.setEnabled(online)
        for chip in self.quick.values():
            chip.setEnabled(online)
        self.get.setEnabled(online and self.choice() is not None)

    def choice(self):
        row = self.file_list.currentRow()
        if self.found is None or self.found.gated or not 0 <= row < len(self.found.models):
            return None
        return self.found.models[row]

    def show_folder(self):
        folder = self.library.folder
        existing = next((p for p in (folder, *folder.parents) if p.exists()), None)
        free = size_words(shutil.disk_usage(existing).free) if existing else "?"
        self.where.setText(self.t("search_folder", folder=folder, free=free))

    def choose_drive(self, index: int) -> None:
        name = self.drive.itemData(index)
        self.drive.setCurrentIndex(0)
        if name:
            self.use_location(Path(name) / "Fairy Models")

    def show_in_explorer(self) -> None:
        folder = self.library.folder
        if folder.is_dir():
            os.startfile(folder)  # noqa: S606 - the folder the user chose

    def use_location(self, folder: Path) -> None:
        try:
            self.library.set_folder(folder)
        except OSError:
            self.status.setText(self.t("local_folder_denied"))
            return
        self.status.setText(self.t("search_folder_set"))
        self.show_folder()

    def choose_folder(self):
        chosen = QFileDialog.getExistingDirectory(
            self, self.t("search_folder_change"), str(self.library.folder)
        )
        if chosen:
            self.use_location(Path(chosen))

    def search_now(self):
        words, order = self.words.text().strip(), self.order.currentData()
        if self.offline or self.worker or not (words or order in hub.NEWEST):
            return
        self.repo_list.clear()
        self.clear_files()
        self.hint(self.file_list, "search_pick")
        self.searched.emit()
        self.run_job(lambda **_: self.find(words, sort=order), self.show_repos, "search_busy")

    def repo_words(self, repo) -> str:
        """Three short lines: the model's name, what kind it is, and how much it is used."""
        name, author, family, size, tags = hub.describe(repo.id)
        kind = [family] if family else []
        kind += [self.t("search_size", size=size)] if size else []
        kind += [self.t("search_tag_" + tag) for tag in tags]
        kind.append(self.t("search_by", author=author))
        line = self.t(
            "search_repo",
            name=name,
            kind=" · ".join(kind),
            license=repo.license or self.t("search_unknown_license"),
            downloads=f"{repo.downloads:,}",
            likes=f"{repo.likes:,}",
        )
        return line + (self.t("search_updated", date=repo.updated) if repo.updated else "")

    def show_repos(self, repos):
        self.repos = repos
        for repo in repos:
            line = self.t("search_gated", name=repo.id) if repo.gated else self.repo_words(repo)
            item = QListWidgetItem(line)
            item.setToolTip(repo.id)
            self.repo_list.addItem(item)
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
        fits = [self.fit_of(choice.bytes) for choice in self.found.models]
        best = hub.recommended(self.found.models, fits)
        for row, (choice, fit) in enumerate(zip(self.found.models, fits)):
            line = f"{choice.label}\n{size_words(choice.bytes)} · " + self.t("search_fit_" + fit)
            item = QListWidgetItem(self.t("search_best") + line if row == best else line)
            item.setForeground(QColor(FIT_COLORS[fit]))
            self.file_list.addItem(item)
        if best >= 0:
            self.file_list.setCurrentRow(best)
            # After the list has laid itself out, or it stays scrolled to the end
            QTimer.singleShot(0, self, lambda: self.file_list.scrollToItem(self.file_list.item(best)))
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
