"""The "ตรวจเครื่องมือ" window: whether each of Fairy's tools can work right now, and what to do when one cannot.

Read only. Nothing is switched on, no camera or microphone is opened, nothing is controlled and no message is sent to a
model: the only request is the model server's own list of models.
"""

from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .core import FairyError, Provider
from .icons import pixmap
from .providers import ChatProvider
from .research import KEY_PROFILES
from .widgets import button, dialog_header, label
from .worker import RequestWorker

OK, WARN, OFF = "ok", "warn", "off"
MARKS = {
    OK: ("check", "accent", "ใช้ได้"),
    WARN: ("close", "danger", "ต้องแก้"),
    OFF: ("stop", "muted", "ปิดอยู่"),
}


@dataclass(frozen=True)
class Check:
    name: str
    state: str
    detail: str
    fix: str = ""


def guarded(name, look) -> Check:
    """One check that fails must not hide the others."""
    try:
        return Check(name, *look())
    except Exception as error:  # noqa: BLE001 - a broken add-on raises whatever it likes; that is the finding
        return Check(name, WARN, f"ตรวจไม่ได้ ({type(error).__name__})", "ติดตั้งส่วนเสริมใหม่ตาม README")


def missing(*modules) -> list[str]:
    return [name for name in modules if find_spec(name) is None]


def screen_control(main):
    if main.store.preference("desktop_control") != "1":
        return OFF, "ยังไม่ได้อนุญาตให้ควบคุมหน้าจอ", "เปิดที่ ตั้งค่า → ควบคุม Windows"
    return OK, "อนุญาตแล้ว ใช้ Freefall ในตัว (ยังไม่ได้ลองสั่งจริง)"


def microphone():
    if absent := missing("sounddevice", "faster_whisper", "pocketsphinx"):
        return WARN, "ยังไม่ได้ติดตั้ง: " + ", ".join(absent), "ติดตั้งชุดเสียงตาม README"
    import sounddevice

    device = sounddevice.query_devices(kind="input")
    return OK, f"ไมค์ของ Windows: {device['name']}"


def speech_to_text():
    import os

    from faster_whisper.utils import download_model

    from .local_asr import LocalASR, asr_root
    from .voice_audio import speech_name

    root = asr_root()
    if root and root.lower() != "off" and LocalASR.installed(root):
        return OK, "Qwen3-ASR พร้อม และมี Whisper สำรอง"
    try:
        if not os.path.isdir(name := speech_name()):
            download_model(name, local_files_only=True)
    except Exception:  # noqa: BLE001 - not in the cache
        return WARN, "ไม่พบทั้ง Qwen3-ASR และโมเดล Whisper", "กดปุ่มไมค์ Fairy จะถามก่อนแล้วโหลดให้"
    return OK, f"ใช้ Whisper (ไม่พบ Qwen3-ASR ที่ {root} ตั้ง FAIRY_ASR_ROOT ถ้าย้ายไว้ที่อื่น)"


def thai_voice():
    from .clear_voice import folder
    from .voice_audio import voice_files

    if folder():
        return OK, "มีเสียงอ่านเหมือนคนจริง (Young clear)"
    try:
        voice_files()
    except Exception:  # noqa: BLE001 - not downloaded
        return OFF, "ยังไม่มีเสียงไทยเสริม ใช้เสียงของ Windows", "เปิดเสียงอ่านเหมือนคนจริงในหน้าเสียงและไมโครโฟน"
    return OK, "มีเสียงไทยในเครื่อง"


def camera(main):
    usable, why = main.camera.available()
    if not usable:
        return (
            WARN,
            "ยังไม่ได้ติดตั้ง OpenCV" if why == "no_opencv" else why,
            "ติดตั้งส่วนเสริม vision ตาม README",
        )
    names = [item.name for item in main.camera.refresh_cameras()]
    if not names:
        return WARN, "ไม่พบกล้อง", "เสียบกล้อง หรือเปิดแอปกล้องเสมือนแล้วตรวจอีกครั้ง"
    return OK, "พบ " + " · ".join(names) + " (ยังไม่ได้เปิดกล้อง)"


def hands(main):
    if missing("mediapipe"):
        return WARN, "ยังไม่ได้ติดตั้ง MediaPipe", "pip install --no-deps mediapipe"
    if main.camera.vision.missing_for("hands"):
        return WARN, "ยังไม่มีโมเดลตรวจจับมือ", "ดาวน์โหลดในหน้ากล้องและการมองเห็น"
    return OK, "โมเดลตรวจจับมือพร้อม"


def web(main):
    store = main.store
    if store.preference("web_mode", "auto") == "offline":
        return OFF, "ตั้งเป็นออฟไลน์", "เปลี่ยนที่ ตั้งค่า → ค้นเว็บ"
    if store.preference("web_consent", "0") != "1":
        return OFF, "ยังไม่ได้อนุญาตให้ส่งคำค้น", "อนุญาตที่ ตั้งค่า → ค้นเว็บ"
    keyed = [name for name, profile in KEY_PROFILES.items() if main.credentials.read(profile)]
    if keyed or store.preference("web_searx"):
        return OK, "บริการค้นหา: " + ", ".join(keyed or ["SearXNG"])
    return OK, "ค้นได้แบบไม่ใช้คีย์ (ผลแม่นน้อยกว่า ใส่คีย์ Brave หรือ Tavily จะดีขึ้น)"


def documents():
    if absent := missing("pptx", "pypdf"):
        return WARN, "ยังไม่ได้ติดตั้ง: " + ", ".join(absent), "pip install -e .[deck,files]"
    return OK, "สร้างสไลด์และอ่าน PDF ได้"


def translate():
    from .screen_ocr import available_languages

    found = available_languages()
    if not found:
        return WARN, "Windows ยังไม่มีตัวอ่านข้อความบนจอ", "เพิ่มภาษาใน Windows และติดตั้งส่วนเสริม translate"
    return OK, "อ่านข้อความบนจอได้: " + ", ".join(found)


def code_folder(main):
    saved = main.store.preference("code_root")
    if not saved:
        return OFF, "ยังไม่ได้เลือกโฟลเดอร์โปรเจกต์", "เลือกในหน้าเขียนโค้ด"
    if not Path(saved).is_dir():
        return WARN, f"ไม่พบโฟลเดอร์ {saved}", "เลือกโฟลเดอร์ใหม่ในหน้าเขียนโค้ด"
    return OK, saved


def local_checks(main) -> list[Check]:
    looks = (
        ("ควบคุมหน้าจอ", lambda: screen_control(main)),
        ("ไมโครโฟน", microphone),
        ("ฟังเสียงเป็นข้อความ", speech_to_text),
        ("เสียงพูดภาษาไทย", thai_voice),
        ("กล้อง", lambda: camera(main)),
        ("ตรวจจับมือ", lambda: hands(main)),
        ("ค้นเว็บ", lambda: web(main)),
        ("สไลด์และเอกสาร", documents),
        ("แปลหน้าจอ", translate),
        ("เขียนโค้ด", lambda: code_folder(main)),
    )
    return [guarded(name, look) for name, look in looks]


async def model_check(provider) -> Check:
    profile = provider.profile
    name = "โมเดลแชต"
    if profile.provider is Provider.FAIRY:
        engine = provider.local_engine
        installed = engine.library.engine_exe(engine.catalog.engine)
        if installed is None or engine.library.find(profile.model) is None:
            return Check(name, WARN, "ยังไม่ได้ติดตั้งโมเดลในเครื่อง", "เลือกหรือติดตั้งที่ ตั้งค่า > โมเดล AI")
        running = engine.status() if engine.running(profile.model) else None
        device = f" · {running.device}" if running else ""
        return Check(name, OK, f"{profile.model} · ในเครื่อง{device} (ยังไม่ได้ลองให้ตอบ)")
    try:
        models = await provider.models()
    except FairyError:
        fix = (
            "เปิด LM Studio หรือ Ollama แล้วเริ่มเซิร์ฟเวอร์"
            if profile.local
            else "ตรวจอินเทอร์เน็ตและคีย์ที่หน้าตั้งค่า"
        )
        return Check(name, WARN, f"ติดต่อ {profile.provider.value} ไม่ได้", fix)
    if not profile.model:
        return Check(name, WARN, "ยังไม่ได้เลือกโมเดล", "เลือกในหน้าโมเดล")
    if profile.model not in models:
        some = " · ".join(models[:4]) or "ไม่มี"
        return Check(name, WARN, f"ไม่พบ {profile.model} (ที่มี: {some})", "เลือกโมเดลที่มีอยู่ในหน้าโมเดล")
    return Check(name, OK, f"{profile.model} · {profile.provider.value} (ยังไม่ได้ลองให้ตอบ)")


class ToolCheckDialog(QDialog):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.colors = main.colors
        self.motion_enabled = main.motion_enabled
        self.worker = None
        self.results: dict[str, Check] = {}
        self.setWindowTitle("ตรวจเครื่องมือ")
        self.resize(min(680, main.width() - 40), min(620, main.height() - 40))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)
        layout.addWidget(
            dialog_header(
                "check",
                "ตรวจเครื่องมือ",
                "ดูว่าอะไรพร้อมใช้ ไม่เปิดกล้องหรือไมค์ ไม่สั่งคอมพิวเตอร์",
                self.colors,
                self.devicePixelRatioF(),
            )
        )
        self.summary = label("", strong=True)
        layout.addWidget(self.summary)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        holder = QWidget()
        holder.setObjectName("feed")
        self.rows = QVBoxLayout(holder)
        self.rows.setContentsMargins(0, 0, 6, 0)
        self.rows.setSpacing(8)
        scroll.setWidget(holder)
        layout.addWidget(scroll, 1)
        self.again = button("ตรวจอีกครั้ง", primary=True)
        self.again.clicked.connect(self.run)
        layout.addWidget(self.again)
        self.run()

    def run(self) -> None:
        if self.worker is not None:
            return
        self.results = {check.name: check for check in local_checks(self.main)}
        self.show_results("กำลังติดต่อโมเดล…")
        profile = self.main.profile
        try:
            provider = ChatProvider(profile, self.main.credentials.read(profile))
        except FairyError:
            self.add_model(
                Check("โมเดลแชต", WARN, "ยังตั้งค่าโมเดลไม่ครบ (เช่น ไม่มีคีย์)", "ตั้งค่าในหน้าโมเดล")
            )
            return
        self.again.setEnabled(False)
        self.worker = RequestWorker(model_check(provider), self.main)
        self.worker.outcome.connect(self.model_answered)
        self.worker.finished.connect(self.worker.deleteLater)
        self.worker.start()

    def model_answered(self, state, result) -> None:
        self.worker = None
        self.again.setEnabled(True)
        if not isinstance(result, Check):
            result = Check("โมเดลแชต", WARN, "ตรวจโมเดลไม่ได้", "กดตรวจอีกครั้ง")
        self.add_model(result)

    def add_model(self, check: Check) -> None:
        self.results = {check.name: check, **self.results}
        self.show_results()

    def show_results(self, waiting: str = "") -> None:
        while item := self.rows.takeAt(0):
            if widget := item.widget():
                widget.hide()
                widget.deleteLater()
        order = sorted(self.results.values(), key=lambda c: (c.state != WARN, c.name != "โมเดลแชต"))
        for check in order:  # What needs fixing comes first
            self.rows.addWidget(self.row(check))
        self.rows.addStretch(1)
        problems = sum(check.state == WARN for check in order)
        self.summary.setText(
            waiting or (f"ต้องแก้ {problems} อย่าง" if problems else "ไม่พบปัญหาในสิ่งที่ตรวจได้")
        )

    def row(self, check: Check) -> QWidget:
        glyph, tone, word = MARKS[check.state]
        frame = QFrame()
        frame.setObjectName("meterCard")
        line = QHBoxLayout(frame)
        line.setContentsMargins(14, 10, 14, 10)
        line.setSpacing(12)
        mark = QLabel()
        mark.setPixmap(pixmap(glyph, getattr(self.colors, tone), 18, self.devicePixelRatioF()))
        line.addWidget(mark, 0, Qt.AlignmentFlag.AlignTop)
        words = QVBoxLayout()
        words.setSpacing(2)
        title = label(f"{check.name} · {word}", strong=True)
        words.addWidget(title)
        for text, kind in (
            (check.detail, {"muted": True}),
            (check.fix and f"วิธีแก้: {check.fix}", {}),
        ):
            if text:
                part = label(text, **kind)
                part.setWordWrap(True)
                words.addWidget(part)
        line.addLayout(words, 1)
        frame.setAccessibleName(f"{check.name} {word} {check.detail} {check.fix}")
        return frame
