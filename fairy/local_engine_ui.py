"""Switch between installed llama.cpp builds, or fetch the newest one after asking."""

from PySide6.QtCore import Qt

from .engine_update import latest_engine
from .local_llm import shared
from .local_task import TaskDialog, size_words
from .model_files import Library, install_engine, load_catalog
from .widgets import Select, button, label


class EngineDialog(TaskDialog):
    def __init__(
        self,
        main,
        library: Library | None = None,
        latest=latest_engine,
        installer=install_engine,
        engine=None,
    ):
        super().__init__(main, "engine_title", "engine_subtitle", 560, 420)
        self.library = library or Library()
        self.catalog = load_catalog()
        self.latest, self.installer = latest, installer
        self.engine = engine
        self.now = label("")
        self.body.addWidget(self.now)
        self.builds = Select()
        self.builds.setAccessibleName(self.t("engine_title"))
        self.body.addWidget(self.builds)
        self.use = button(self.t("engine_use"), primary=True)
        self.check = button(self.t("engine_check"))
        self.body.addWidget(self.use, 0, Qt.AlignmentFlag.AlignLeft)
        self.body.addWidget(self.check, 0, Qt.AlignmentFlag.AlignLeft)
        self.body.addStretch()
        self.busy_items = [self.builds, self.use, self.check]
        self.use.clicked.connect(self.switch)
        self.check.clicked.connect(self.look)
        self.fill()

    def installed(self) -> list[str]:
        return self.library.builds(self.catalog.engine.variant)

    def current(self) -> str:
        exe = self.library.engine_exe(self.catalog.engine)
        if exe is None:
            return ""
        folder = self.library.folder / "engine"
        return exe.relative_to(folder).parts[0].removesuffix("-" + self.catalog.engine.variant)

    def fill(self):
        tested, current = self.catalog.engine.build, self.current()
        listed = self.installed()
        if tested not in listed:
            listed.append(tested)
        self.builds.clear()
        for build in listed:
            key = "engine_tested" if build == tested else "engine_untested"
            self.builds.addItem(self.t(key, build=build), build)
        self.builds.setCurrentIndex(max(0, self.builds.findData(current)))
        self.now.setText(self.t("engine_now", build=current or self.t("engine_none")))
        self.refresh()

    def refresh(self):
        idle = self.worker is None
        self.use.setEnabled(idle)
        self.check.setEnabled(idle and not self.offline)

    def switch(self):
        build = self.builds.currentData()
        if build in self.installed():
            self.library.use_build(build)
            self.switched(build)
        else:
            self.download(self.catalog.engine)  # The tested one, not on this PC yet

    def look(self):
        if self.offline or self.worker:
            return
        self.run_job(lambda **_: self.latest(self.catalog), self.offer, "engine_checking")

    def offer(self, engine):
        if engine.build in self.installed():
            self.status.setText(self.t("engine_latest", build=engine.build))
        else:
            self.download(engine)

    def download(self, engine):
        if self.offline:
            self.status.setText(self.t("local_offline"))
            return
        body = self.t(
            "engine_confirm",
            build=engine.build,
            size=size_words(engine.file.bytes),
            folder=self.library.folder,
        )
        if not self.main.confirm(self.t("engine_title"), body, self.t("local_download")):
            return

        def operation(progress, cancelled):
            self.installer(self.library, engine, progress=progress, cancelled=cancelled)
            return engine.build

        self.run_job(operation, self.switched, "local_working")

    def switched(self, build):
        (self.engine or shared()).close()  # The next question starts the chosen build
        self.fill()
        self.status.setText(self.t("engine_switched", build=build))
