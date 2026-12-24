"""Settings > AI models > Speed: how much of this PC a local model uses, what it did, and which engine runs it."""

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QHBoxLayout, QSpinBox

from .engine_update import latest_engine
from .local_settings import (
    CONTEXTS,
    DEVICES,
    KEEPS,
    KV_CACHES,
    MODES,
    EngineSettings,
    load_settings,
    save_settings,
)
from .local_task import Job, size_words
from .model_files import discard_partials, install_engine, load_catalog
from .why_slow import diagnose, gather, report, snapshot
from .widgets import Select, Toggle, button, label


class Speed(QObject):
    """The cards "speed" and "engine" of the settings page. The page itself notices a change and calls `keep`."""

    def __init__(self, page, section, engine):
        super().__init__(page)
        self.page, self.main, self.t = page, page.host, page.t
        self.engine, self.library = engine, engine.library
        self.catalog = load_catalog()
        self.latest, self.installer = latest_engine, install_engine
        self.looking, self.checking = Job(self.main, self), Job(self.main, self)
        self.downloading = False
        saved = load_settings(self.library)
        self.build_everyday(section("speed"), saved)
        self.build_advanced(section("engine"), saved)
        self.kept = self.chosen()
        self.looking.changed.connect(self.show_state)
        self.checking.changed.connect(self.show_state)
        self.main.downloads.changed.connect(self.show_state)
        self.fill()
        self.tick()

    def build_everyday(self, form, saved) -> None:
        t = self.t
        modes = {name: t("perf_mode_" + name) for name in MODES}
        modes["balanced"] += f" ({t('perf_recommended')})"
        self.mode = self.choice(form, "perf_mode", modes.items(), saved.mode)
        form.addRow(self.note(t("perf_subtitle")))
        self.preload = Toggle(t("perf_preload"))
        self.preload.setChecked(saved.preload)
        form.addRow(self.preload)
        self.report = label("")
        self.report.setWordWrap(True)
        form.addRow(self.report)
        line = QHBoxLayout()
        line.setSpacing(8)
        self.why = button(t("slow_button"))
        self.why.clicked.connect(self.ask_why)
        self.unload = button(t("perf_unload"), flat=True)
        self.unload.clicked.connect(self.release)
        line.addWidget(self.why)
        line.addWidget(self.unload)
        line.addStretch(1)
        form.addRow(line)
        self.findings = self.note("")
        self.findings.hide()
        form.addRow(self.findings)

    def build_advanced(self, form, saved) -> None:
        t = self.t
        by_mode = [(None, t("perf_by_mode"))]
        self.device = self.choice(
            form, "perf_device", [(d, t("perf_device_" + d)) for d in DEVICES], saved.device
        )
        self.context = self.choice(
            form, "perf_context", by_mode + [(c, str(c)) for c in CONTEXTS], saved.context
        )
        layers = -1 if saved.gpu_layers is None else saved.gpu_layers
        self.layers = self.number(form, "perf_layers", -1, 999, layers)
        self.threads = self.number(form, "perf_threads", 0, 256, saved.threads or 0)
        self.keep_loaded = self.choice(
            form, "perf_keep", by_mode + [(k, t(f"perf_keep_{k}")) for k in KEEPS], saved.keep
        )
        self.kv_cache = self.choice(
            form, "perf_kv", [(k, t("perf_kv_" + k)) for k in KV_CACHES], saved.kv_cache
        )
        self.flash = Toggle(t("perf_flash"))
        self.flash.setChecked(saved.flash_attn)
        form.addRow(self.flash)
        form.addRow(self.note(t("perf_note")))
        self.builds = Select()
        self.builds.activated.connect(self.switch)
        form.addRow(t("engine_title"), self.builds)
        form.addRow(self.note(t("engine_subtitle")))
        line = QHBoxLayout()
        line.setSpacing(8)
        self.check = button(t("engine_check"))
        self.check.clicked.connect(self.look)
        self.clean = button(t("local_clean"), flat=True)
        self.clean.clicked.connect(self.discard)
        line.addWidget(self.check)
        line.addWidget(self.clean)
        line.addStretch(1)
        form.addRow(line)

    def note(self, text: str):
        item = label(text, note=True)
        item.setWordWrap(True)
        return item

    def choice(self, form, name: str, items, current) -> Select:
        box = Select()
        for value, text in items:
            box.addItem(text, value)
        box.setCurrentIndex(max(0, box.findData(current)))
        form.addRow(self.t(name), box)
        return box

    def number(self, form, name: str, low: int, high: int, current: int) -> QSpinBox:
        box = QSpinBox()
        box.setRange(low, high)
        box.setSpecialValueText(self.t("perf_auto"))  # Shown for the lowest value
        box.setValue(current)
        form.addRow(self.t(name), box)
        return box

    def chosen(self) -> EngineSettings:
        return EngineSettings(
            self.mode.currentData(),
            self.device.currentData(),
            None if self.layers.value() < 0 else self.layers.value(),
            self.context.currentData(),
            self.threads.value() or None,
            self.keep_loaded.currentData(),
            self.preload.isChecked(),
            self.flash.isChecked(),
            self.kv_cache.currentData(),
        )

    def keep(self) -> bool:
        """Save what was changed here; the next question starts the engine with it."""
        chosen = self.chosen()
        if chosen == self.kept:
            return True
        try:
            save_settings(self.library, chosen)
        except OSError:
            self.page.tell(self.t("local_error_space"), "danger")
            return False
        self.kept = chosen
        self.page.tell(self.t("perf_saved"), "accent")
        return True

    def show_state(self) -> None:
        downloading = self.main.downloads.worker is not None
        ended, self.downloading = self.downloading and not downloading, downloading
        if ended:
            self.fill()  # A build may have arrived
        self.why.setEnabled(self.looking.worker is None)
        idle = self.checking.worker is None and not downloading
        self.builds.setEnabled(idle)
        self.check.setEnabled(idle and not self.page.models.offline)
        self.clean.setEnabled(not downloading)  # Its unfinished file is still being written

    # What it does now

    def tick(self) -> None:
        """What the loaded model did; the layers and speeds arrive after the first question."""
        t, stats = self.t, self.engine.stats()
        self.unload.setEnabled(stats is not None)
        if stats is None:
            self.report.setText(t("perf_idle"))
            return
        unknown = t("perf_unknown")

        def speed(value):
            return unknown if value is None else t("perf_speed", value=f"{value:.0f}")

        self.report.setText(
            t(
                "perf_report",
                device=stats.device,
                seconds=f"{stats.load_seconds:.1f}",
                layers=f"{stats.layers[0]}/{stats.layers[1]}" if stats.layers else unknown,
                read=speed(stats.read_speed),
                write=speed(stats.write_speed),
            )
        )

    def release(self) -> None:
        if self.main.answering():
            self.page.tell(self.t("models_busy"), "danger")
            return
        self.engine.close()
        self.tick()

    def diagnose(self, store):
        return diagnose(gather(store, self.library, self.engine))

    def ask_why(self) -> None:
        self.findings.setText(self.t("slow_looking"))
        self.findings.show()
        store = snapshot(self.page.store)  # Read here: SQLite refuses other threads
        self.looking.start(
            lambda **_: self.diagnose(store),
            lambda found: self.findings.setText(report(found, self.t)),
            lambda _: self.findings.setText(self.t("slow_failed")),
        )

    # The engine

    def installed(self) -> list[str]:
        return self.library.builds(self.catalog.engine.variant)

    def current(self) -> str:
        """The build in use, or nothing when no engine is installed."""
        engine = self.catalog.engine
        exe = self.library.engine_exe(engine)
        if exe is None:
            return ""
        folder = self.library.folder / "engine"
        return exe.relative_to(folder).parts[0].removesuffix("-" + engine.variant)

    def fill(self) -> None:
        tested, listed = self.catalog.engine.build, self.installed()
        self.builds.clear()
        if not self.current():
            self.builds.addItem(self.t("engine_none"), "")
        for build in [*listed, *([] if tested in listed else [tested])]:
            key = "engine_tested" if build == tested else "engine_untested"
            self.builds.addItem(self.t(key, build=build), build)
        self.builds.setCurrentIndex(max(0, self.builds.findData(self.current())))
        self.show_state()

    def switch(self, *_) -> None:
        build = self.builds.currentData()
        if build in self.installed():
            try:
                self.library.use_build(build)
                self.page.tell(self.t("engine_switched", build=build), "accent")
            except OSError:
                self.page.tell(self.t("local_error_space"), "danger")
            self.fill()  # The list shows what is in use, not what was asked for
        elif build:
            self.download(self.catalog.engine)  # The tested one, not on this PC yet

    def look(self) -> None:
        self.page.tell(self.t("engine_checking"))
        self.checking.start(
            lambda **_: self.latest(self.catalog),
            self.offer,
            lambda error: self.page.tell(self.t(error), "danger"),
        )

    def offer(self, engine) -> None:
        if engine.build in self.installed():
            self.page.tell(self.t("engine_latest", build=engine.build))
        else:
            self.download(engine)

    def download(self, engine) -> None:
        body = self.t(
            "engine_confirm",
            build=engine.build,
            size=size_words(engine.file.bytes),
            folder=self.library.folder,
        )
        if self.page.models.may_download() and self.main.confirm(
            self.t("engine_title"), body, self.t("local_download")
        ):

            def operation(progress, cancelled):
                self.installer(self.library, engine, progress=progress, cancelled=cancelled)
                return engine.build

            self.page.tell(self.t("settings_live"))
            self.main.downloads.engine(operation)
        self.fill()

    def discard(self) -> None:
        try:
            count = discard_partials(self.library, self.catalog)
        except OSError:
            self.page.tell(self.t("local_error_file"), "danger")
            return
        self.page.tell(self.t("local_cleaned", count=count))
