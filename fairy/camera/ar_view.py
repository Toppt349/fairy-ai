"""An AR window over the live camera picture: Thai labels on the things the camera sees, "point at the cup", and a
translation written over text that is held up to the camera (the reading and drawing of that are in `ar_text.py`).

It only draws what the camera's own object layer found (nothing here looks at the picture itself) and it uses the camera
service's own permission question and audit log. No picture is saved or sent; the words of a text to translate go to the
chosen model, after a question when that one is online. The small vision model, when installed, can
describe the picture on request; it is local and its words are shown as a guess.
"""

import asyncio
import re
from urllib.parse import urlsplit

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from .. import mascot, screen_ocr, screen_translate, translating
from ..ar_screen import squash
from ..core import FairyError
from ..translate_overlay import boxes_for
from ..worker import RequestWorker
from . import ar_text
from .page import place

SOURCE = "มุมมอง AR"
ARTICLES = re.compile(r"^(?:the|a|an|my|ตัว|อัน|ใบ|เครื่อง|รูป)\s*", re.I)
CYAN = QColor(61, 224, 255)


def words(info) -> list[str]:
    """Every name an object answers to: its English label and each Thai alternative ("ถ้วย/แก้ว" -> ถ้วย, แก้ว)."""
    return [squash(w) for w in (info.label, *info.label_th.split("/")) if squash(w)]


def pick_object(query: str, objects):
    """The surest object the words name, or None. "แก้ว", "cup", "the cup" and "ขวดน้ำ" (a bottle) all work."""
    wanted = squash(ARTICLES.sub("", (query or "").strip()))
    if len(wanted) < 2:
        return None
    hits = [o for o in objects if any(w == wanted or w in wanted or wanted in w for w in words(o))]
    return max(hits, key=lambda o: o.score, default=None)


def anchor(box, mirrored: bool, rect) -> QRectF:
    """A box in 0..1 of the picture as a rectangle in the widget; `rect` is (left, top, width, height) of the shown picture."""
    left, top, width, height = rect
    x0, y0 = place((box[0], box[1]), mirrored, left, top, width, height)
    x1, y1 = place((box[2], box[3]), mirrored, left, top, width, height)
    return QRectF(QPointF(min(x0, x1), min(y0, y1)), QPointF(max(x0, x1), max(y0, y1)))


class ArView(QWidget):
    read = Signal(object)  # (worker, what it read in the picture), sent from the worker's thread

    def __init__(self, main):
        super().__init__()
        self.main, self.camera = main, main.camera
        self.setWindowTitle(main.t("ar_view_title"))
        self.resize(900, 640)
        self.image = None
        self.objects: list = []
        self.query = ""
        self.caption = ""
        self.opened_here = self.layer_here = False
        self.eye = mascot.eye_image()
        self.worker = None  # Reads and translates while this is set
        self.still = None  # The picture that was read, shown in place of the live one
        self.written: list = []  # (text block, its translation and colours) on that picture
        self.note = ""

        box = QVBoxLayout(self)
        self.canvas = Canvas(self)
        box.addWidget(self.canvas, 1)
        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(main.t("ar_view_hint"))
        self.search.returnPressed.connect(self.go)
        self.go_button = QPushButton(main.t("ar_view_point"))
        self.go_button.clicked.connect(self.go)
        self.ask_button = QPushButton(main.t("ar_view_ask"))
        self.ask_button.clicked.connect(self.describe)
        self.camera_button = QPushButton(main.t("ar_view_open"))
        self.camera_button.clicked.connect(self.start_camera)
        self.text_button = QPushButton(main.t("ar_text"))
        self.text_button.clicked.connect(
            lambda: self.translate() if self.worker is None and self.still is None else self.live()
        )
        self.original_button = QPushButton(main.t("ar_text_original"))
        self.original_button.setCheckable(True)
        self.original_button.toggled.connect(lambda *_: self.canvas.update())
        for widget in (
            self.search, self.go_button, self.ask_button, self.text_button, self.original_button, self.camera_button
        ):  # fmt: skip
            row.addWidget(widget, 1 if widget is self.search else 0)
        box.addLayout(row)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        box.addWidget(self.status)

        self.camera.frame.connect(self.on_frame)
        self.camera.vision.result.connect(self.on_result)
        self.camera.state_changed.connect(lambda *_: self.refresh())
        self.read.connect(self.on_read)
        self.refresh()

    # -- what the camera gives ----------------------------------------------------------------

    def on_frame(self, image) -> None:
        self.image = image
        if self.still is None:
            self.canvas.update()

    def on_result(self, found) -> None:
        self.objects = [o for o in found.objects if o.stable]
        if self.query:
            self.caption = self.say_target()
        self.canvas.update()

    def target(self):
        return pick_object(self.query, self.objects) if self.query else None

    def say_target(self) -> str:
        found = self.target()
        t = self.main.t
        if found is None:
            return t("ar_view_missing", what=self.query)
        wanted = squash(ARTICLES.sub("", self.query))
        parts = found.label_th.split("/")
        name = next((p for p in parts if squash(p) in wanted or wanted in squash(p)), parts[0])
        return t("ar_view_found", what=name, score=round(found.score * 100))

    # -- actions -------------------------------------------------------------------------------

    def refresh(self) -> None:
        live = self.camera.state == "live"
        self.camera_button.setVisible(not live)
        self.ask_button.setEnabled(live and self.camera.vision.vlm_on())
        t = self.main.t
        if self.worker is not None and self.still is None and not self.camera.active:
            self.stop()  # The camera went away while it was looking for text
        busy = self.worker is not None or self.still is not None
        self.text_button.setText(
            t("ar_text_live" if self.still is not None else "ar_text_stop" if busy else "ar_text")
        )
        self.original_button.setVisible(bool(self.written))
        if busy:
            self.status.setText(self.note)
        elif not live:
            self.status.setText(t("ar_view_closed"))
        elif self.camera.vision.missing_for("objects"):
            self.status.setText(t("ar_view_model"))
        else:
            self.status.setText(t("ar_view_ready"))
        self.canvas.update()

    def open_camera(self) -> bool:
        """Open the camera through the normal question and log."""
        if not self.camera.active:
            self.opened_here = self.camera.open(SOURCE)
        return self.camera.active

    def start_camera(self) -> bool:
        """The camera, with the object layer on."""
        if self.open_camera() and not self.camera.vision.missing_for("objects"):
            if self.camera.store.preference("vision_objects", "0") != "1":
                self.layer_here = True
            self.camera.vision.set_layer("objects", True, SOURCE)
        self.refresh()
        return self.camera.active

    def go(self) -> None:
        self.point(self.search.text())

    def point(self, query: str) -> None:
        self.query = query.strip()
        self.live()
        if (
            not self.start_camera()
        ):  # opens it through the usual question, and turns the object layer on
            return
        self.caption = (
            "" if self.camera.vision.missing_for("objects") or not self.query else self.say_target()
        )
        self.canvas.update()

    def describe(self) -> None:
        from .vlm import ask_in_background

        frame = self.camera.latest_frame(max_age=1.5)
        if frame is None:
            return
        self.live()
        self.status.setText(self.main.t("ar_view_thinking"))
        answer, _error = ask_in_background(self.camera.vision.models, frame[:, :, ::-1])
        if answer:
            self.camera.log(
                "analysis", SOURCE, "ใช้โมเดลมองภาพในเครื่องดูภาพหนึ่งภาพ (ภาพไม่ออกจากเครื่อง ไม่ถูกบันทึก)"
            )
        self.caption = (
            self.main.t("ar_view_guess", text=answer) if answer else self.main.t("ar_view_nodesc")
        )
        self.refresh()

    # -- text the camera sees ------------------------------------------------------------------

    def translate(self, target: str = "th") -> str:
        """Watch the camera until some text can be read, hold that picture and write the translation over it.
        Returns the sentence that says what happens now."""
        self.live()
        main, t = self.main, self.main.t
        if not main.profile.model:
            return self.say(t("unconfigured"))
        profile = main.profile
        asked = ("camera", profile.endpoint)  # Not the same yes as the one for the words on the screen
        host = "" if profile.local else urlsplit(profile.endpoint).netloc
        if host and asked not in main.screen_consents:
            if not main.confirm(
                t("ar_text_cloud_title"), t("ar_text_cloud_body", host=host), t("allow")
            ):
                return self.say(t("ar_text_refused"))
            main.screen_consents.add(asked)
        try:
            api = main.translator()
        except FairyError:  # An online model without its key
            return self.say(t("translate_model"))
        if not self.open_camera():
            self.refresh()
            return self.status.text()

        async def work():
            loading = asyncio.create_task(api.ready())  # Loads a local model while the text is still being held up
            try:
                seen = await ar_text.find(self.camera, target)
                self.read.emit((worker, seen))
                await loading
                said = await screen_translate.translate(
                    api,
                    [block.text for block in seen.blocks],
                    target,
                    system=translating.CAMERA_SYSTEM,
                )
            except screen_translate.TranslateError as error:
                return error.code, []
            finally:
                loading.cancel()
            return "", said

        self.worker = worker = RequestWorker(work(), main)
        worker.api, worker.host = api, host
        worker.outcome.connect(self.on_translated)
        worker.finished.connect(worker.deleteLater)
        self.note = t("ar_text_looking")
        self.refresh()
        worker.start()
        return self.note

    def say(self, text: str) -> str:
        self.status.setText(text)
        return text

    def on_read(self, found) -> None:
        worker, seen = found
        if worker is not self.worker:
            return  # Stopped in the meantime
        where = f"ส่งเฉพาะข้อความไปแปลที่ {worker.host}" if worker.host else "แปลในเครื่อง"
        self.camera.log(
            "analysis", SOURCE, f"อ่านข้อความในภาพหนึ่งภาพ {where} (ภาพไม่ออกจากเครื่อง ไม่ถูกบันทึก)"
        )
        self.still = seen
        self.note = self.main.t("ar_text_working", n=len(seen.blocks))
        self.refresh()

    def on_translated(self, state: str, result) -> None:
        worker = self.sender()
        try:
            self.main.store.record_usage(list(worker.api.calls))
        except FairyError:
            pass
        if worker is not self.worker:
            return
        self.worker = None
        t = self.main.t
        why, said = result if state == "complete" else ("model", [])
        pairs = [(b, words) for b, words in zip(self.still.blocks, said, strict=True) if words] if said else []
        if not pairs:
            self.live()
            languages = ", ".join(screen_ocr.available_languages()) or "-"
            self.say(
                t("ar_text_none", languages=languages)
                if why == "nothing"
                else t("translate_" + (why or "model"))
            )
            return
        boxes = boxes_for(self.still.image, pairs)
        self.written = [(block, box) for (block, _), box in zip(pairs, boxes, strict=True)]
        self.note = t("ar_text_done", n=len(pairs), m=len(said))
        self.refresh()

    def stop(self) -> None:
        worker, self.worker = self.worker, None
        if worker is not None:
            worker.cancel()

    def live(self) -> None:
        """Back from a translated picture, or from looking for one, to the live view."""
        self.stop()
        self.still, self.written, self.note = None, [], ""
        self.original_button.setChecked(False)
        self.refresh()

    def closeEvent(self, event) -> None:
        if (worker := self.worker) is not None:
            self.stop()
            worker.wait(3000)
        for signal, slot in (
            (self.camera.frame, self.on_frame),
            (self.camera.vision.result, self.on_result),
        ):
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        if self.layer_here:
            self.camera.vision.set_layer("objects", False, SOURCE)
        if self.opened_here:
            self.camera.close(SOURCE)
        super().closeEvent(event)


class Canvas(QWidget):
    def __init__(self, view: ArView):
        super().__init__()
        self.view = view
        self.setMinimumSize(480, 320)
        self.setAccessibleName("มุมมอง AR")

    def paintEvent(self, event) -> None:
        view, colors = self.view, self.view.main.colors
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.fillRect(self.rect(), QColor(colors.sidebar))
        if view.still is not None:
            ar_text.draw(
                painter,
                self.rect(),
                view.still.image,
                [] if view.original_button.isChecked() else view.written,
            )
            return
        if view.image is None or view.camera.state != "live":
            painter.setPen(QColor(colors.muted))
            painter.drawText(
                self.rect(), int(Qt.AlignmentFlag.AlignCenter), view.main.t("ar_view_closed")
            )
            return
        fitted = view.image.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        left, top = (self.width() - fitted.width()) / 2, (self.height() - fitted.height()) / 2
        painter.drawImage(QPointF(left, top), fitted)
        rect = (left, top, fitted.width(), fitted.height())
        mirrored = view.camera.mirror
        target = view.target()
        for info in view.objects:
            box = anchor(info.box, mirrored, rect)
            chosen = info is target or (target is not None and info.track_id == target.track_id)
            self.brackets(painter, box, chosen)
            self.tag(painter, box, info.label_th, chosen)
        if target is not None:
            self.badge(painter, anchor(target.box, mirrored, rect), rect)
        if view.caption:
            self.bubble(painter, view.caption, rect)

    def brackets(self, painter, box: QRectF, strong: bool) -> None:
        tone = QColor(CYAN)
        tone.setAlpha(255 if strong else 150)
        painter.setPen(
            QPen(tone, 3.0 if strong else 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        )
        arm = max(8.0, min(box.width(), box.height()) * 0.22)
        for cx, cy, dx, dy in (
            (box.left(), box.top(), 1, 1), (box.right(), box.top(), -1, 1),
            (box.left(), box.bottom(), 1, -1), (box.right(), box.bottom(), -1, -1),
        ):  # fmt: skip
            painter.drawLine(QPointF(cx, cy), QPointF(cx + dx * arm, cy))
            painter.drawLine(QPointF(cx, cy), QPointF(cx, cy + dy * arm))

    def tag(self, painter, box: QRectF, text: str, strong: bool) -> None:
        font = QFont(self.font())
        font.setPixelSize(13)
        font.setBold(strong)
        painter.setFont(font)
        metrics = QFontMetrics(font)
        width = metrics.horizontalAdvance(text) + 16
        chip = QRectF(box.left(), max(2.0, box.top() - 24), width, 22)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(10, 18, 30, 215))
        painter.drawRoundedRect(chip, 11, 11)
        painter.setPen(QColor("#FFFFFF") if strong else QColor(220, 235, 245))
        painter.drawText(chip, int(Qt.AlignmentFlag.AlignCenter), text)

    def badge(self, painter, box: QRectF, rect) -> None:
        """Fairy's eye beside the thing she is pointing at, joined to it by a line."""
        left, top, width, height = rect
        size = 46.0
        centre = QPointF(
            min(max(box.right() + 44, left + size), left + width - size),
            max(box.top() - 26, top + size),
        )
        painter.setPen(QPen(CYAN, 1.6, Qt.PenStyle.DashLine))
        painter.drawLine(centre, box.center())
        painter.setBrush(QColor(10, 18, 30, 235))
        painter.setPen(QPen(CYAN, 2.0))
        painter.drawEllipse(centre, size / 2, size / 2)
        if not self.view.eye.isNull():
            image = self.view.eye.scaled(
                int(size - 10),
                int(size - 10),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            painter.drawPixmap(
                QPointF(centre.x() - image.width() / 2, centre.y() - image.height() / 2), image
            )
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(CYAN)
            painter.drawEllipse(centre, 7, 7)

    def bubble(self, painter, text: str, rect) -> None:
        left, top, width, height = rect
        font = QFont(self.font())
        font.setPixelSize(15)
        painter.setFont(font)
        inner = QRectF(0, 0, min(width - 40, 560), 400)
        box = painter.boundingRect(inner, int(Qt.TextFlag.TextWordWrap), text).adjusted(
            -14, -8, 14, 8
        )
        box.moveTo(left + (width - box.width()) / 2, top + height - box.height() - 14)
        painter.setPen(QPen(CYAN, 1.2))
        painter.setBrush(QColor(10, 18, 30, 230))
        painter.drawRoundedRect(box, 14, 14)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(
            box.adjusted(14, 8, -14, -8),
            int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignCenter),
            text,
        )
