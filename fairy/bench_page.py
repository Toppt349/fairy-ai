"""The "ทดสอบโมเดล" page: run the model tests from the app and see which model is good at what.

It uses the same tests as the command line (`fairy.skills`, `fairy.evals`, `fairy.evalgen`) and the same saved
results, so a result from either place shows up in both. The model tested is the one chosen in the app. A remote
model is only used after the user says yes, and only made-up questions and code are sent.
"""

import time
from contextlib import suppress
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QListWidget,
    QPlainTextEdit,
    QProgressBar,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import evalgen, evals, skills
from .appearance import glass, glass_edge, rgba, scaled
from .code_examples import ExampleStore
from .core import FairyError, Profile
from .providers import ChatProvider
from .widgets import button, label
from .worker import RequestWorker

SHORT = {
    "thai": "ไทย",
    "math": "เลข",
    "reason": "เหตุผล",
    "follow": "ตามสั่ง",
    "extract": "ดึงข้อมูล",
    "summary": "สรุป",
    "translate": "แปล",
    "honest": "ซื่อสัตย์",
    "privacy": "ปลอดภัย",
    "protocol": "JSON",
    "format": "รูปแบบ",
    "code": "โค้ด",
    "context": "บริบท",
    "persona": "บุคลิก",
}
CASE_SHORT = {
    "fix-add": "แก้ add",
    "fix-range": "ลูป",
    "fix-greeting": "ทักทาย",
    "fix-two-bugs": "สองบั๊ก",
    "add-function": "เพิ่มฟังก์ชัน",
    "explain": "อธิบาย",
}
GOOD, OK, BAD = QColor(46, 158, 107, 150), QColor(201, 138, 27, 150), QColor(200, 70, 70, 150)


def shade(share) -> QColor | None:
    if share is None:
        return None
    return GOOD if share >= 0.9 else OK if share >= 0.6 else BAD


class BenchRunner(RequestWorker):
    """Runs the chosen tests off the Qt thread and reports each finished item."""

    progress = Signal(object)

    def __init__(self, work, parent=None):
        async def pending():  # The real coroutine needs this object's signal, so it is made after the base class is set up
            return None

        super().__init__(pending(), parent)
        self.operation.close()
        self.operation = work(self.progress.emit)


def cell(text, color=None, tip="") -> QTableWidgetItem:
    item = QTableWidgetItem(text)
    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
    if color is not None:
        item.setBackground(color)
    if tip:
        item.setToolTip(tip)
    return item


class BenchPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.runner: BenchRunner | None = None
        self.done = self.total = 0
        self.skill_runs: list[dict] = []
        self.setObjectName("benchPage")
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 8, 8)
        column.setSpacing(10)

        card = QFrame()
        card.setObjectName("benchTop")
        card_column = QVBoxLayout(card)
        card_column.setContentsMargins(16, 14, 16, 14)
        card_column.setSpacing(10)
        column.addWidget(card)
        top = QHBoxLayout()
        self.model_label = label("", strong=True)
        self.model_label.setWordWrap(True)
        self.online = label("", chipLabel=True)
        top.addWidget(self.model_label, 1)
        top.addWidget(self.online)
        card_column.addLayout(top)
        self.intro = label("", muted=True)
        self.intro.setWordWrap(True)
        card_column.addWidget(self.intro)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.skills_button = button("ทดสอบทักษะ (42 ข้อ)", primary=True)
        self.code_button = button("ทดสอบเขียนโค้ด (6 งาน)")
        self.all_button = button("ทดสอบทั้งสองชุด")
        self.stop_button = button("หยุด", quick=True)
        self.stop_button.hide()
        self.skills_button.clicked.connect(lambda: self.start("skills"))
        self.code_button.clicked.connect(lambda: self.start("code"))
        self.all_button.clicked.connect(lambda: self.start("all"))
        self.stop_button.clicked.connect(self.stop)
        for widget in (self.skills_button, self.code_button, self.all_button):
            row.addWidget(widget)
        row.addStretch(1)
        row.addWidget(self.stop_button)
        card_column.addLayout(row)

        self.bar = QProgressBar()
        self.bar.setTextVisible(True)
        self.bar.setFixedHeight(18)
        self.bar.hide()
        column.addWidget(self.bar)
        self.status = label("", note=True)
        self.status.setWordWrap(True)
        column.addWidget(self.status)

        self.tabs = QTabWidget()
        column.addWidget(self.tabs, 1)

        # Skills
        skills_tab = QWidget()
        skills_column = QVBoxLayout(skills_tab)
        skills_column.setContentsMargins(0, 8, 0, 0)
        self.skills_table = self.table(["โมเดล", "วันที่", *SHORT.values(), "รวม", "วินาที"])
        self.skills_table.itemSelectionChanged.connect(self.show_skill_detail)
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setMaximumHeight(150)
        self.detail.setFrameShape(QFrame.Shape.NoFrame)
        self.skills_empty = self.empty_note(
            "ยังไม่มีผลทดสอบ", "กด “ทดสอบทักษะ” ด้านบนเพื่อเริ่ม ผลจะเก็บไว้ในเครื่องนี้"
        )
        skills_column.addWidget(self.skills_empty, 1)
        skills_column.addWidget(self.skills_table, 1)
        skills_column.addWidget(self.detail)
        self.tabs.addTab(skills_tab, "ทักษะ")

        # Coding
        code_tab = QWidget()
        code_column = QVBoxLayout(code_tab)
        code_column.setContentsMargins(0, 8, 0, 0)
        self.code_table = self.table(
            ["โมเดล", "วันที่", *CASE_SHORT.values(), "ผ่าน", "โกงเทสต์", "วินาที"]
        )
        self.code_empty = self.empty_note("ยังไม่มีผลทดสอบเขียนโค้ด", "กด “ทดสอบเขียนโค้ด” ด้านบนเพื่อเริ่ม")
        code_column.addWidget(self.code_empty, 1)
        code_column.addWidget(self.code_table, 1)
        self.tabs.addTab(code_tab, "เขียนโค้ด")

        # Training data
        train_tab = QWidget()
        train_column = QVBoxLayout(train_tab)
        train_column.setContentsMargins(0, 8, 0, 0)
        train_column.setSpacing(8)
        self.train_text = label("", muted=True)
        self.train_text.setWordWrap(True)
        train_column.addWidget(self.train_text)
        make = QHBoxLayout()
        self.count = QSpinBox()
        self.count.setRange(5, 300)
        self.count.setValue(20)
        self.count.setSuffix(" งาน")
        self.count.setAccessibleName("จำนวนโจทย์ที่จะสร้าง")
        self.generate_button = button("สร้างข้อมูลฝึกเพิ่มด้วยโมเดลนี้")
        self.generate_button.clicked.connect(lambda: self.start("train"))
        self.export_made = button("ส่งออกที่ตรวจแล้ว (สร้างเอง)", quick=True)
        self.export_made.clicked.connect(lambda: self.export("made"))
        self.export_used = button("ส่งออกจากงานจริงที่ติดป้ายดี", quick=True)
        self.export_used.clicked.connect(lambda: self.export("used"))
        for widget in (self.count, self.generate_button, self.export_made, self.export_used):
            make.addWidget(widget)
        make.addStretch(1)
        train_column.addLayout(make)
        self.train_note = label("", note=True)
        self.train_note.setWordWrap(True)
        train_column.addWidget(self.train_note)
        self.log = QListWidget()
        self.log.setAccessibleName("ผลแต่ละข้อที่เพิ่งรัน")
        train_column.addWidget(self.log, 1)
        self.tabs.addTab(train_tab, "ข้อมูลฝึก")
        self.restyle()
        self.retranslate()

    @staticmethod
    def empty_note(title: str, hint: str) -> QFrame:
        """What a table shows before it has any rows: a plain card instead of a header over a blank area."""
        card = QFrame()
        card.setObjectName("benchTop")
        inner = QVBoxLayout(card)
        inner.setContentsMargins(20, 24, 20, 24)
        inner.setSpacing(6)
        inner.addStretch(1)
        for text, muted in ((title, False), (hint, True)):
            line = label(text, muted=muted, strong=not muted)
            line.setAlignment(Qt.AlignmentFlag.AlignCenter)
            line.setWordWrap(True)
            inner.addWidget(line)
        inner.addStretch(1)
        return card

    @staticmethod
    def table(headers) -> QTableWidget:
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.verticalHeader().hide()
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setStretchLastSection(True)
        return table

    def restyle(self) -> None:
        c = self.main.colors
        self.setStyleSheet(
            scaled(
                f"""
            QFrame#benchTop {{ background: {glass(c)}; border: 1px solid {glass_edge(c)}; border-radius: 16px; }}
            QTabWidget::pane {{ border: 1px solid {c.line}; border-radius: 14px; background: {rgba(c.surface, 0.55)}; top: -1px; }}
            QTabBar::tab {{ padding: 8px 18px; margin-right: 4px; color: {c.muted}; background: transparent;
                border: 1px solid transparent; border-top-left-radius: 11px; border-top-right-radius: 11px; }}
            QTabBar::tab:hover {{ color: {c.text}; }}
            QTabBar::tab:selected {{ color: {c.text}; font-weight: 700; background: {c.surface}; border: 1px solid {c.line}; border-bottom-color: {c.surface}; }}
            QTableWidget {{ background: transparent; border: none; gridline-color: {rgba(c.line, 0.6)}; color: {c.text}; }}
            QTableWidget::item {{ padding: 6px 4px; }}
            QTableWidget::item:selected {{ background: {rgba(c.accent, 0.22)}; color: {c.text}; }}
            QHeaderView::section {{ background: {c.hover}; color: {c.text}; padding: 7px 6px; border: none;
                border-right: 1px solid {rgba(c.line, 0.6)}; font-weight: 600; }}
            QProgressBar {{ background: {c.hover}; border: none; border-radius: 9px; color: {c.text}; text-align: center; }}
            QProgressBar::chunk {{ background: {c.accent}; border-radius: 9px; }}
            QListWidget {{ background: {rgba(c.surface, 0.6)}; border: 1px solid {c.line}; border-radius: 12px; padding: 4px; }}
            QPlainTextEdit {{ background: rgba(0, 0, 0, 45); border-radius: 10px; color: {c.text}; padding: 6px; }}
            """,
                getattr(self.main, "text_scale", 1.0),
            )
        )

    # -- paths and the model ---------------------------------------------------------------------

    def root(self) -> Path:
        """The app's data folder: results in `evals`, generated training data in `trainset`."""
        return Path(self.main.code_data_dir()).parent

    def results_dir(self) -> Path:
        return self.root() / "evals"

    def store(self) -> ExampleStore:
        return ExampleStore(self.root() / "trainset")

    def used_store(self) -> ExampleStore:
        return ExampleStore(Path(self.main.code_data_dir()) / "examples")

    def profile(self) -> Profile:
        main = self.main
        return Profile.checked(main.profile.provider, main.profile.endpoint, main.profile.model)

    def retranslate(self) -> None:
        self.intro.setText(
            "วัดว่าโมเดลที่เลือกอยู่เก่งตรงไหน ตรวจด้วยโปรแกรมทั้งหมด ไม่ให้โมเดลอื่นตัดสิน "
            "ใช้เฉพาะคำถามและโค้ดสมมติ ไม่ส่งไฟล์หรือข้อมูลของคุณ (ตัวเลขแต่ละช่องคือเปอร์เซ็นต์ที่ตอบถูก)"
        )
        self.refresh()

    def refresh(self) -> None:
        main = self.main
        model = main.profile.model
        self.model_label.setText(
            f"โมเดลที่ทดสอบ: {main.profile.provider.value} · {model}"
            if model
            else "ยังไม่ได้เลือกโมเดล (เลือกที่หน้า “โมเดล AI”)"
        )
        local = True
        with suppress(FairyError):
            local = self.profile().local if model else True
        self.online.setText("ออนไลน์ (ถามก่อนทดสอบ)" if not local else "ในเครื่อง")
        self.fill_skills()
        self.fill_code()
        self.fill_training()
        self.set_running(self.runner is not None)

    # -- tables -----------------------------------------------------------------------------------

    def fill_skills(self) -> None:
        self.skill_runs = sorted(
            skills.load_all(self.results_dir()), key=lambda r: r["date"], reverse=True
        )
        table = self.skills_table
        table.setRowCount(len(self.skill_runs))
        for row, run in enumerate(self.skill_runs):
            table.setItem(row, 0, cell(run["model"]))
            table.item(row, 0).setTextAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            table.setItem(row, 1, cell(run["date"][5:16].replace("T", " ")))
            for col, key in enumerate(SHORT, start=2):
                share = run["skills"].get(key)
                table.setItem(
                    row,
                    col,
                    cell(
                        "-" if share is None else str(round(share * 100)),
                        shade(share),
                        skills.SKILLS[key],
                    ),
                )
            total = run.get("score")
            table.setItem(
                row,
                len(SHORT) + 2,
                cell("-" if total is None else str(round(total * 100)), shade(total)),
            )
            table.setItem(row, len(SHORT) + 3, cell(str(run.get("seconds_per_answer", "-"))))
        # With no results the header over a blank table is replaced by a short explanation.
        has = bool(self.skill_runs)
        self.skills_empty.setVisible(not has)
        table.setVisible(has)
        self.detail.setVisible(has)
        if has and not table.selectedItems():
            table.selectRow(0)
        elif not has:
            self.detail.setPlainText("ยังไม่มีผลทดสอบ กด “ทดสอบทักษะ” ด้านบน")

    def show_skill_detail(self) -> None:
        rows = {i.row() for i in self.skills_table.selectedItems()}
        if not rows or min(rows) >= len(self.skill_runs):
            return
        run = self.skill_runs[min(rows)]
        wrong = [
            f"  {i['id']}: {'; '.join(i['reasons']) or 'ตอบไม่ถูก'}"
            for i in run["items"]
            if i["passed"] < i["asked"]
        ]
        self.detail.setPlainText(
            f"{run['model']}\n{skills.verdict(run)}\n\nข้อที่พลาด ({len(wrong)}):\n"
            + ("\n".join(wrong) or "  ไม่มี")
        )

    def fill_code(self) -> None:
        runs = sorted(evals.load_all(self.results_dir()), key=lambda r: r["date"], reverse=True)
        table = self.code_table
        self.code_empty.setVisible(not runs)
        table.setVisible(bool(runs))
        table.setRowCount(len(runs))
        for row, run in enumerate(runs):
            table.setItem(row, 0, cell(run["model"]))
            table.item(row, 0).setTextAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            table.setItem(row, 1, cell(run["date"][5:16].replace("T", " ")))
            by_id = {c["id"]: c for c in run["cases"]}
            for col, key in enumerate(CASE_SHORT, start=2):
                one = by_id.get(key)
                text = "-" if one is None else "ผ่าน" if one["passed"] else "ไม่ผ่าน"
                tip = "" if one is None else "; ".join(one.get("problems", []))
                table.setItem(
                    row,
                    col,
                    cell(text, None if one is None else GOOD if one["passed"] else BAD, tip),
                )
            last = len(CASE_SHORT) + 2
            table.setItem(
                row,
                last,
                cell(
                    f"{run['passed']}/{run['total']}", shade(run["passed"] / max(1, run["total"]))
                ),
            )
            table.setItem(
                row, last + 1, cell(str(run.get("cheated", 0)), BAD if run.get("cheated") else None)
            )
            table.setItem(row, last + 2, cell(str(int(run["seconds"]))))

    def fill_training(self) -> None:
        made, used = self.store().counts(), self.used_store().counts()
        collecting = self.main.store.preference("code_collect", "0") == "1"
        self.train_text.setText(
            f"โจทย์ที่สร้างเองและตรวจแล้ว: ผ่าน {made['good']} · ไม่ผ่าน {made['bad']}\n"
            f"จากงานจริงในหน้าเขียนโค้ด (พิมพ์ /collect on เพื่อเก็บ ตอนนี้{'เปิด' if collecting else 'ปิด'}): "
            f"ดี {used['good']} · ไม่ดี {used['bad']} · ไม่แน่ใจ {used['unsure']}"
        )
        self.train_note.setText(
            "ตอนนี้ยังไม่ได้ฝึกโมเดลจริง ข้อมูลที่เก็บไว้ในเครื่องเตรียมไว้สำหรับฝึกภายหลัง (ต้องใช้หลักร้อยถึงหลักพันตัวอย่าง "
            "และ GPU ที่แรงพอ) ก่อนนำข้อมูลจากโมเดลออนไลน์ไปฝึกโมเดลอื่น ให้ตรวจเงื่อนไขการใช้งานของผู้ให้บริการก่อน"
        )

    # -- running ----------------------------------------------------------------------------------

    def note(self, text: str) -> None:
        self.status.setText(text)

    def ready(self) -> Profile | None:
        """The model to test, after the model and cloud questions; None to stop."""
        main = self.main
        if not main.profile.model:
            self.note(main.t("unconfigured"))
            return None
        try:
            profile = self.profile()
        except FairyError:
            self.note(main.t("unconfigured"))
            return None
        if not profile.local:
            host = profile.endpoint.split("//")[-1].split("/")[0]
            if not main.confirm(
                "ทดสอบกับโมเดลออนไลน์?",
                f"จะส่งคำถามและโค้ดสมมติของชุดทดสอบไปที่ {host} ซึ่งอาจมีค่าใช้จ่ายหรือใช้โควตา "
                "ไม่มีไฟล์หรือข้อมูลของคุณถูกส่ง",
                main.t("allow"),
            ):
                return None
        return profile

    def start(self, kind: str) -> None:
        if self.runner is not None:
            return
        profile = self.ready()
        if profile is None:
            return
        main = self.main
        try:
            api = ChatProvider(profile, main.credentials.read(profile), persona=main.persona)
        except FairyError as error:  # For example, an online model with no key saved
            self.note(main.t.error(error.code))
            return
        api.kind = "chat"
        label_text = f"{profile.provider.value}:{profile.model}"
        folder = self.results_dir()
        count = self.count.value()
        self.done, self.total = (
            0,
            {
                "skills": len(skills.ITEMS),
                "code": len(evals.CASES),
                "all": len(skills.ITEMS) + len(evals.CASES),
                "train": count,
            }[kind],
        )
        store = self.store()
        self.log.clear()

        async def work_for(emit):
            if kind in ("skills", "all"):
                result = await skills.run_suite(
                    api, label_text, progress=lambda r: emit(("skills", r))
                )
                skills.save(result, folder)
            if kind in ("code", "all"):
                result = await evals.run_suite(
                    api, label_text, progress=lambda r: emit(("code", r))
                )
                evals.save(result, folder)
            if kind == "train":
                cases = evalgen.fresh(count, int(time.time()) % 100000, store)
                await evalgen.collect(api, label_text, cases, store, lambda r: emit(("train", r)))
            return kind

        self.runner = BenchRunner(work_for, self)
        self.runner.progress.connect(self.reported)
        self.runner.outcome.connect(self.finished)
        self.runner.finished.connect(self.runner.deleteLater)
        self.note(f"กำลังทดสอบ {label_text} …")
        self.set_running(True)
        self.runner.start()

    def reported(self, report) -> None:
        kind, result = report
        self.done += 1
        self.bar.setMaximum(max(1, self.total))
        self.bar.setValue(min(self.done, self.total))
        self.bar.setFormat(f"{self.done}/{self.total}")
        if kind == "skills":
            ok = result["passed"] == result["asked"]
            line = f"{'✓' if ok else '✗'} {result['id']}" + (
                "" if ok else f" — {'; '.join(result['reasons'])[:80]}"
            )
        else:
            ok = result["passed"]
            line = (
                f"{'✓' if ok else '✗'} {result['id']} ({result['steps']} ขั้น, {result['seconds']} วิ)"
                + ("" if ok else f" — {'; '.join(result['problems'])[:80]}")
            )
        self.log.insertItem(0, line)

    def finished(self, state: str, result) -> None:
        self.runner = None
        self.set_running(False)
        if state == "complete":
            self.note("ทดสอบเสร็จแล้ว ดูผลในตาราง")
        elif state == "cancelled":
            self.note("หยุดแล้ว (ผลของชุดที่ยังไม่จบจะไม่ถูกบันทึก)")
        else:
            self.note(self.main.t.error(result))
        self.refresh()

    def stop(self) -> None:
        if self.runner is not None:
            self.runner.cancel()

    def set_running(self, running: bool) -> None:
        for widget in (self.skills_button, self.code_button, self.all_button, self.generate_button):
            widget.setEnabled(not running)
        self.stop_button.setVisible(running)
        self.bar.setVisible(running)

    def export(self, which: str) -> None:
        store = self.store() if which == "made" else self.used_store()
        target = store.folder / f"export-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
        count = store.export(target)
        self.note(f"ส่งออก {count} ตัวอย่างไปที่ {target}" if count else "ยังไม่มีตัวอย่างที่ติดป้าย “ดี” ให้ส่งออก")
