"""One window for models on this PC: the ones you have, new ones, and settings."""

import shutil
from pathlib import Path
from urllib.parse import urlsplit

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QProgressBar,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .core import DEFAULT_ENDPOINTS, FairyError, Profile, Provider
from .local_engine_ui import EngineDialog
from .local_llm import shared
from .local_models_ui import ModelsDialog
from .local_perf_ui import PerformanceDialog
from .local_search_ui import SearchDialog
from .local_task import InstallWorker, size_words
from .material import style_titlebar
from .model_files import (
    Library,
    discard_partials,
    find_models,
    install,
    load_catalog,
    missing,
)
from .widgets import button, dialog_header, label

MINE, FIND, SETTINGS = range(3)


def page() -> tuple[QScrollArea, QVBoxLayout]:
    """A tab that scrolls, so nothing is cut off on a small or scaled screen."""
    body = QWidget()
    body.setObjectName("feed")
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setWidget(body)
    area.viewport().setAutoFillBackground(False)
    body.setAutoFillBackground(False)
    layout = QVBoxLayout(body)
    layout.setContentsMargins(4, 12, 4, 8)
    layout.setSpacing(10)
    return area, layout


class LocalSetupDialog(QDialog):
    def __init__(self, main, library: Library | None = None, installer=install, engine=None):
        super().__init__(main)
        self.main, self.t, self.colors = main, main.t, main.colors
        self.library = library or Library()
        self.catalog = load_catalog()
        self.installer = installer
        self.engine = engine or shared()
        self.worker = None
        self.setWindowTitle(self.t("local_title"))
        screen = self.screen().availableGeometry()
        self.resize(min(960, screen.width() - 40), min(820, screen.height() - 60))
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        top = QVBoxLayout()
        top.setContentsMargins(22, 16, 22, 8)
        top.setSpacing(8)
        root.addLayout(top, 1)
        if screen.height() >= 640:  # On a short screen the title bar is heading enough
            top.addWidget(
                dialog_header(
                    "models",
                    self.t("local_title"),
                    self.t("local_subtitle"),
                    self.colors,
                    main.devicePixelRatioF(),
                )
            )
        self.now = label("")  # Which model is in use, and whether it is ready
        self.now.setWordWrap(True)
        top.addWidget(self.now)
        self.tabs = QTabWidget()
        top.addWidget(self.tabs, 1)
        self.build_mine()
        self.build_find()
        self.build_settings()
        notes = QVBoxLayout()  # Progress and messages stay in view on every tab
        notes.setContentsMargins(22, 0, 22, 6)
        root.addLayout(notes)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setAccessibleName(self.t("local_progress"))
        self.bar.hide()
        notes.addWidget(self.bar)
        self.status = label("", muted=True)
        self.status.setWordWrap(True)
        notes.addWidget(self.status)
        footer = QWidget()
        footer.setObjectName("dialogFooter")
        footer.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        row = QHBoxLayout(footer)
        row.setContentsMargins(18, 10, 18, 10)
        row.addStretch()
        self.stop = button(self.t("local_close"))
        self.stop.setAutoDefault(False)
        row.addWidget(self.stop)
        root.addWidget(footer)
        self.vision.toggled.connect(self.refresh)
        self.change.clicked.connect(self.choose_folder)
        self.folder_models.clicked.connect(self.use_folder)
        self.recommend.clicked.connect(lambda: self.tabs.setCurrentIndex(FIND))
        self.engine_button.clicked.connect(self.engine_versions)
        self.get.clicked.connect(self.download)
        self.own.clicked.connect(self.use_own)
        self.clean.clicked.connect(self.discard)
        self.stop.clicked.connect(self.cancel)
        self.tabs.currentChanged.connect(lambda _: self.refresh_state())
        self.timer = QTimer(self, interval=1000, timeout=self.refresh_state)
        self.timer.start()
        self.refresh()

    def action(self, key: str, primary: bool = False):
        item = button(self.t(key), primary=primary)
        item.setAutoDefault(False)
        item.setMinimumHeight(40)
        return item

    def build_mine(self):
        area, layout = page()
        self.empty = label(self.t("local_empty"))
        self.empty.setWordWrap(True)
        layout.addWidget(self.empty)
        self.recommend = self.action("local_recommend", primary=True)
        layout.addWidget(self.recommend)
        self.models_page = ModelsDialog(self.main, self.library, self.engine).embed()
        self.models_page.accepted.connect(self.accept)  # A model was chosen
        layout.addWidget(self.models_page, 1)
        row = QHBoxLayout()
        self.folder_models = self.action("local_scan")
        self.own = self.action("local_own")
        row.addWidget(self.folder_models)
        row.addWidget(self.own)
        row.addStretch()
        layout.addLayout(row)
        self.tabs.addTab(area, self.t("local_tab_mine"))

    def build_find(self):
        area, layout = page()
        card = QFrame()
        card.setObjectName("card")
        box = QHBoxLayout(card)
        words = QVBoxLayout()
        self.suggested = label("")
        self.suggested.setWordWrap(True)
        self.total = label("", muted=True)
        self.vision = QCheckBox(self.t("local_vision"))
        words.addWidget(self.suggested)
        words.addWidget(self.total)
        words.addWidget(self.vision)
        box.addLayout(words, 1)
        self.get = self.action("local_download", primary=True)
        box.addWidget(self.get, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(card)
        self.files = label("")  # The exact files, shown again before anything is downloaded
        self.search_page = SearchDialog(self.main, self.library).embed()
        self.search_page.setMinimumHeight(440)
        self.search_page.accepted.connect(self.accept)
        self.search_page.searched.connect(card.hide)  # The results need the room
        layout.addWidget(self.search_page, 1)
        self.tabs.addTab(area, self.t("local_tab_find"))

    def build_settings(self):
        area, layout = page()
        self.performance = PerformanceDialog(self.main, self.library, self.engine).embed()
        layout.addWidget(self.performance)
        extra = self.performance.advanced_layout
        self.place = label("", muted=True)
        self.place.setWordWrap(True)
        extra.addWidget(self.place)
        row = QHBoxLayout()
        self.change = self.action("local_change")
        self.engine_button = self.action("engine_title")
        self.clean = self.action("local_clean")
        for item in (self.change, self.engine_button, self.clean):
            row.addWidget(item)
        row.addStretch()
        extra.addLayout(row)
        layout.addStretch()
        self.tabs.addTab(area, self.t("local_tab_settings"))

    def showEvent(self, event):
        super().showEvent(event)
        style_titlebar(self, self.colors)

    @property
    def offline(self) -> bool:
        return self.main.store.preference("web_mode") == "offline"

    def refresh_state(self):
        store = self.main.store
        name = store.profile(Provider.FAIRY).model
        using = store.preference("provider") == Provider.FAIRY
        if not using or not self.library.find(name):
            self.now.setText(self.t("local_now_none"))
            return
        stats = self.engine.stats()
        if stats is None:
            self.now.setText(self.t("local_now_chosen", name=name))
            return
        text = self.t("local_now_ready", name=name, device=stats.device)
        if stats.write_speed:
            text += " · " + self.t("perf_speed", value=f"{stats.write_speed:.0f}")
        self.now.setText(text)

    def refresh(self, *args):
        wanted = missing(self.library, self.catalog, self.vision.isChecked())
        model = self.catalog.models[0]
        lines = [
            self.t(
                "local_file",
                name=item.name,
                size=size_words(item.bytes),
                source=urlsplit(item.url).hostname,
                licence=self.catalog.engine.license
                if item == self.catalog.engine.file
                else model.license,
            )
            for item, _ in wanted
        ]
        self.files.setText("\n\n".join(lines) or self.t("local_ready"))
        self.suggested.setText(
            self.t("local_suggested", name=model.file.name.removesuffix(".gguf"))
        )
        total = sum(item.bytes for item, _ in wanted)
        self.total.setText(
            self.t("local_total", size=size_words(total)) if wanted else self.t("local_ready")
        )
        folder = self.library.folder
        existing = next((p for p in (folder, *folder.parents) if p.exists()), None)
        free = size_words(shutil.disk_usage(existing).free) if existing else "?"  # Drive gone
        self.place.setText(self.t("local_place", folder=folder, free=free))
        self.get.setText(self.t("local_download" if wanted else "local_use"))
        blocked = bool(wanted) and self.offline
        self.get.setEnabled(not blocked and self.worker is None)
        if blocked:
            self.status.setText(self.t("local_offline"))
        self.models_page.fill()
        have = bool(self.models_page.shown)
        self.models_page.setVisible(have)
        self.empty.setVisible(not have)
        self.recommend.setVisible(not have)
        self.refresh_state()

    def choose_folder(self):
        chosen = QFileDialog.getExistingDirectory(
            self, self.t("local_change"), str(self.library.folder)
        )
        if not chosen:
            return
        try:
            self.library.set_folder(Path(chosen))
        except OSError:
            self.status.setText(self.t("local_folder_denied"))
            return
        self.status.setText("")
        self.refresh()

    def engine_versions(self):
        dialog = EngineDialog(self.main, self.library)
        dialog.exec()
        dialog.deleteLater()
        self.refresh()

    def download(self):
        wanted = missing(self.library, self.catalog, self.vision.isChecked())
        if wanted:
            body = "\n\n".join((self.files.text(), self.total.text(), self.place.text()))
            if not self.main.confirm(self.t("local_title"), body, self.t("local_download")):
                return
        self.start(vision=self.vision.isChecked())

    def use_own(self):
        pattern = "GGUF (*.gguf)"
        path, _ = QFileDialog.getOpenFileName(self, self.t("local_pick"), "", pattern)
        if not path:
            return
        mmproj, _ = QFileDialog.getOpenFileName(
            self, self.t("local_pick_vision"), str(Path(path).parent), pattern
        )
        if self.engine_allowed():
            self.start(vision=False, existing=Path(path), mmproj=Path(mmproj) if mmproj else None)

    def use_folder(self):
        """Take every model under a folder the user already has; nothing is copied."""
        folder = QFileDialog.getExistingDirectory(self, self.t("local_scan_pick"))
        if not folder:
            return
        eyes = QFileDialog.getExistingDirectory(self, self.t("local_scan_vision"), folder)
        found = find_models(Path(folder), Path(eyes) if eyes else None)
        if not found:
            self.status.setText(self.t("local_scan_none"))
            return
        names = [
            self.t("local_scan_item" if mmproj else "local_scan_plain", name=model.name)
            + f"  ({model.parent.name})"
            for model, mmproj in found
        ]
        choice, chosen = names[0], True
        if len(found) > 1:
            choice, chosen = QInputDialog.getItem(
                self, self.t("local_title"), self.t("local_scan_choose"), names, 0, False
            )
        if not chosen or not self.engine_allowed():
            return
        model, mmproj = found[names.index(choice)]
        try:
            for other, other_eyes in found:  # All of them show up in the model list
                if other != model:
                    self.library.add_existing(other, other_eyes)
        except (OSError, ValueError):
            self.status.setText(self.t("local_error_file"))
            return
        self.start(vision=False, existing=model, mmproj=mmproj)

    def engine_allowed(self) -> bool:
        """With the user's own files only the engine may be missing: ask before fetching it."""
        engine = self.catalog.engine
        if self.library.engine_exe(engine):
            return True
        if self.offline:
            self.status.setText(self.t("local_offline"))
            return False
        body = self.t(
            "local_engine_confirm",
            size=size_words(engine.file.bytes),
            source=urlsplit(engine.file.url).hostname,
            folder=self.library.folder,
        )
        return self.main.confirm(self.t("local_title"), body, self.t("local_download"))

    def start(self, vision: bool, **options):
        def operation(progress, cancelled):
            return self.installer(
                self.library,
                self.catalog,
                vision,
                progress=progress,
                cancelled=cancelled,
                **options,
            )

        self.worker = InstallWorker(operation, self)
        self.worker.progress.connect(self.advance)
        self.worker.outcome.connect(self.finish)
        self.busy(True)
        self.status.setText(self.t("local_working"))
        self.worker.start()

    def busy(self, busy: bool):
        self.tabs.setEnabled(not busy)
        self.stop.setText(self.t("cancel" if busy else "local_close"))
        self.bar.setVisible(busy)
        self.bar.setValue(0)

    def advance(self, done, total):
        if self.worker is None or not total:
            return
        self.bar.setValue(int(done * 1000 / total))
        self.status.setText(
            self.t("local_got", done=size_words(done), total=size_words(total))
            if done < total
            else self.t("local_checking")
        )

    def finish(self, error: str, installed):
        if self.worker is None:  # The dialog was closed meanwhile
            return
        self.release()
        self.busy(False)
        if not error:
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
            return
        self.refresh()
        self.status.setText(self.t(error))

    def release(self):
        worker, self.worker = self.worker, None
        if worker:
            worker.wait()
            worker.deleteLater()

    def discard(self):
        try:
            count = discard_partials(self.library, self.catalog)
        except OSError:
            self.status.setText(self.t("local_error_file"))
            return
        self.refresh()
        self.status.setText(self.t("local_cleaned", count=count))

    def cancel(self):
        if self.worker:
            self.worker.stop.set()
        else:
            self.reject()

    def done(self, result):
        self.timer.stop()
        self.search_page.stop_job()
        self.performance.finish_looking()
        if self.worker:
            # shortcut: waits for a checksum already running; make hashing cancellable if closing feels stuck
            self.worker.stop.set()
            self.release()
        super().done(result)
