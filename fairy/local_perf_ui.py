"""Choose how the local engine uses this computer, and see what it actually did."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QHBoxLayout,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .local_llm import shared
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
from .local_task import Embeddable, InstallWorker
from .material import style_titlebar
from .model_files import Library
from .why_slow import diagnose, gather, report, snapshot
from .widgets import Select, button, dialog_header, label, scroll_body


class PerformanceDialog(Embeddable):
    def __init__(self, main, library: Library | None = None, engine=None):
        super().__init__(main)
        self.main, self.t, self.colors = main, main.t, main.colors
        self.library = library or Library()
        self.engine = engine or shared()
        self.setWindowTitle(self.t("perf_title"))
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        area, body = scroll_body(self, 540, 640)
        root.addWidget(area, 1)
        self.area, self.body = area, body
        layout = QVBoxLayout(body)
        layout.setContentsMargins(22, 20, 22, 8)
        layout.setSpacing(12)
        self.head = dialog_header(
            "hardware",
            self.t("perf_title"),
            self.t("perf_subtitle"),
            self.colors,
            main.devicePixelRatioF(),
        )
        layout.addWidget(self.head)
        # The three modes are the everyday choice; everything else is under "advanced".
        modes = QHBoxLayout()
        layout.addLayout(modes)
        self.mode_buttons = {}
        for name in MODES:
            item = button(self.t("perf_mode_" + name) + "\n" + self.t("perf_hint_" + name))
            item.setCheckable(True)
            item.setAutoDefault(False)
            item.setMinimumHeight(64)
            item.clicked.connect(lambda _=False, name=name: self.pick(name))
            modes.addWidget(item, 1)
            self.mode_buttons[name] = item
        everyday = QVBoxLayout()
        layout.addLayout(everyday)
        self.more = button(self.t("perf_advanced") + "  +", flat=True)
        self.more.setCheckable(True)
        self.more.setAutoDefault(False)
        layout.addWidget(self.more, 0, Qt.AlignmentFlag.AlignLeft)
        self.advanced = QWidget()
        self.advanced_layout = QVBoxLayout(self.advanced)
        self.advanced_layout.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        form.setSpacing(10)
        self.advanced_layout.addLayout(form)
        layout.addWidget(self.advanced)
        self.advanced.hide()
        self.more.toggled.connect(self.show_advanced)
        saved = load_settings(self.library)
        self.mode = self.choice([(m, self.t("perf_mode_" + m)) for m in MODES], saved.mode)
        self.device = self.choice([(d, self.t("perf_device_" + d)) for d in DEVICES], saved.device)
        self.context = self.choice(
            [(None, self.t("perf_by_mode"))] + [(c, str(c)) for c in CONTEXTS], saved.context
        )
        self.layers = self.number(-1, 999, -1 if saved.gpu_layers is None else saved.gpu_layers)
        self.threads = self.number(0, 256, saved.threads or 0)
        self.keep_loaded = self.choice(
            [(None, self.t("perf_by_mode"))] + [(k, self.t(f"perf_keep_{k}")) for k in KEEPS],
            saved.keep,
        )
        self.kv_cache = self.choice(
            [(k, self.t("perf_kv_" + k)) for k in KV_CACHES], saved.kv_cache
        )
        self.flash = QCheckBox(self.t("perf_flash"))
        self.flash.setChecked(saved.flash_attn)
        self.preload = QCheckBox(self.t("perf_preload"))
        self.preload.setChecked(saved.preload)
        for key, field in (
            ("perf_device", self.device),
            ("perf_context", self.context),
            ("perf_layers", self.layers),
            ("perf_threads", self.threads),
            ("perf_keep", self.keep_loaded),
            ("perf_kv", self.kv_cache),
        ):
            field.setAccessibleName(self.t(key))
            form.addRow(self.t(key), field)
        form.addRow(self.flash)
        everyday.addWidget(self.preload)
        note = label(self.t("perf_note"), muted=True)
        note.setWordWrap(True)
        self.advanced_layout.addWidget(note)
        self.mode.setParent(self)
        self.mode.hide()  # Holds the value behind the three buttons
        self.mode.currentIndexChanged.connect(lambda _: self.mark())
        self.mark()
        self.report = label("")
        self.report.setWordWrap(True)
        layout.addWidget(self.report)
        self.why = button(self.t("slow_button"))
        self.why.setAutoDefault(False)
        self.why.setMinimumHeight(40)
        everyday.addWidget(self.why, 0, Qt.AlignmentFlag.AlignLeft)
        self.findings = label("")
        self.findings.setWordWrap(True)
        self.findings.hide()
        everyday.addWidget(self.findings)
        self.looking = None
        self.why.clicked.connect(self.ask_why)
        layout.addStretch()
        row = QHBoxLayout()
        row.setContentsMargins(18, 8, 18, 14)
        self.unload = button(self.t("perf_unload"), flat=True)
        cancel = self.cancel_button = button(self.t("cancel"), flat=True)
        self.save = button(self.t("perf_save"), primary=True)
        row.addWidget(self.unload)
        row.addStretch()
        row.addWidget(cancel)
        row.addWidget(self.save)
        root.addLayout(row)
        self.unload.clicked.connect(self.release)
        cancel.clicked.connect(self.reject)
        self.save.clicked.connect(self.keep)
        # The layer count and speeds arrive after the model has loaded.
        self.timer = QTimer(self, interval=1000, timeout=self.refresh)
        self.timer.start()
        self.refresh()

    def embed(self):
        super().embed()
        self.cancel_button.hide()
        self.area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.grow()
        return self

    def grow(self):
        """Inside another window only that window scrolls, so show this page whole."""
        if self.embedded:
            self.body.layout().activate()
            self.area.setMinimumHeight(self.body.minimumSizeHint().height())

    def pick(self, name: str):
        self.mode.setCurrentIndex(self.mode.findData(name))
        self.mark()

    def mark(self):
        for name, item in self.mode_buttons.items():
            chosen = name == self.mode.currentData()
            item.setChecked(chosen)
            item.setProperty("primary", chosen)
            item.style().unpolish(item)
            item.style().polish(item)

    def show_advanced(self, shown: bool):
        self.advanced.setVisible(shown)
        self.more.setText(self.t("perf_advanced") + ("  −" if shown else "  +"))
        self.grow()

    def showEvent(self, event):
        super().showEvent(event)
        style_titlebar(self, self.colors)

    def choice(self, items, current):
        box = Select()
        for value, text in items:
            box.addItem(text, value)
        box.setCurrentIndex(max(0, box.findData(current)))
        return box

    def number(self, low, high, current):
        box = QSpinBox()
        box.setRange(low, high)
        box.setSpecialValueText(self.t("perf_auto"))  # Shown for the lowest value
        box.setValue(current)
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

    def refresh(self):
        QTimer.singleShot(0, self, self.grow)  # The report's length changes
        stats = self.engine.stats()
        self.unload.setEnabled(stats is not None)
        if stats is None:
            self.report.setText(self.t("perf_idle"))
            return
        unknown = self.t("perf_unknown")

        def speed(value):
            return unknown if value is None else self.t("perf_speed", value=f"{value:.0f}")

        self.report.setText(
            self.t(
                "perf_report",
                device=stats.device,
                seconds=f"{stats.load_seconds:.1f}",
                layers=f"{stats.layers[0]}/{stats.layers[1]}" if stats.layers else unknown,
                read=speed(stats.read_speed),
                write=speed(stats.write_speed),
            )
        )

    def look(self, store):
        return diagnose(gather(store, self.library, self.engine))

    def ask_why(self):
        if self.looking:
            return
        self.why.setEnabled(False)
        self.findings.setText(self.t("slow_looking"))
        self.findings.show()
        self.grow()
        store = snapshot(self.main.store)  # Read here: SQLite refuses other threads
        self.looking = InstallWorker(lambda **_: self.look(store), self)
        self.looking.outcome.connect(self.answer_why)
        self.looking.start()

    def answer_why(self, error: str, found):
        self.finish_looking()
        self.findings.setText(self.t("slow_failed") if error else report(found, self.t))
        self.grow()

    def finish_looking(self):
        worker, self.looking = self.looking, None
        if worker:
            worker.wait()
            worker.deleteLater()
            self.why.setEnabled(True)

    def done(self, result):
        self.finish_looking()
        super().done(result)

    def release(self):
        self.engine.close()
        self.refresh()

    def keep(self):
        try:
            save_settings(self.library, self.chosen())
        except OSError:
            self.report.setText(self.t("local_error_file"))
            return
        if self.embedded:
            self.report.setText(self.t("perf_saved"))
            self.grow()
            self.timer.stop()  # Keep the confirmation on screen
            QTimer.singleShot(2500, self, self.timer.start)
        else:
            self.accept()  # The next question restarts the engine with these values
