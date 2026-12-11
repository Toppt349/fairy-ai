"""The Minecraft page: the plugin's switch, its own chat with the bot, and a stop button.

The plugin runs on its own thread; the page only sends it words and shows what comes back.
shortcut: the chat lives until Fairy closes; save it when the user asks for its history.
"""

import asyncio
import json
import re
from threading import Lock

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from . import apps, minecraft_eye
from .appearance import glass, glass_edge, rgba, scaled
from .core import FairyError
from .minecraft import Plugin, PluginError, Session, describe
from .minecraft_brain import answer, by_heart, suggest
from .minecraft_link import ModLink
from .minecraft_mod import DEFAULT_PORT, about_game
from .providers import ChatProvider
from .widgets import Fold, Toggle, button, label

SPEAKERS = {"you": "คุณ", "chat": "จากแชต", "owner": "ในเกม", "fairy": "Fairy"}
# A chat message that is an order for the game starts with one of these as a word of its own
PREFIX = re.compile(
    r"\s*(?:ในเกม|เกม|minecraft|mc|มายคราฟต์|มายคราฟ)(?:\s*[:：]\s*|\s+)(\S.*)", re.I | re.S
)
# Saved messages about the game carry this status: the chat model is never given them
LOCAL_STATUS = "local_game"


def game_order(text: str) -> str | None:
    found = PREFIX.fullmatch(text)
    return found[1].strip() if found else None


def explain(error: str) -> str:
    if error.startswith("join_failed"):
        return "เข้าเซิร์ฟเวอร์ไม่ได้ ตรวจว่าเปิดเซิร์ฟเวอร์อยู่และพอร์ตถูกต้อง"
    if error == "not_installed":
        return "ยังไม่ได้ติดตั้งปลั๊กอิน ต้องมี Node.js และรัน npm install ในโฟลเดอร์ plugins/minecraft"
    return f"ปลั๊กอินหยุดทำงาน ({error})"


class MinecraftWorker(QThread):
    """One connection to the game, from joining until the bot has left."""

    line = Signal(str, str)
    state = Signal(str, str)
    home = Signal(object)
    places = Signal(object)
    asking = Signal(bool)

    def __init__(self, owner, port, provider, make_plugin, home=None, places=None, parent=None):
        super().__init__(parent)
        self.owner, self.port, self.provider = owner, port, provider
        self.saved_home, self.saved_places = home, dict(places or {})
        if home:
            self.saved_places["บ้าน"] = home
        self.make_plugin = make_plugin
        self.guard = Lock()
        self.loop = self.task = self.plugin = None
        self.leaving = self.closing = False

    def send(self, kind: str, text: str = "") -> None:
        with self.guard:
            if self.loop is not None and not self.closing:
                self.loop.call_soon_threadsafe(
                    self.plugin.events.put_nowait, (kind, {"message": text})
                )

    def leave(self) -> None:
        with self.guard:
            # Only once, and never while the plugin is already being closed
            if not self.leaving and not self.closing and self.loop is not None:
                self.loop.call_soon_threadsafe(self.task.cancel)
            self.leaving = True

    def run(self) -> None:
        try:
            asyncio.run(self.play())
        except asyncio.CancelledError:
            self.state.emit("off", "ออกจากเกมแล้ว")
        except PluginError as error:
            self.state.emit("off", explain(str(error)))
        except Exception as error:  # noqa: BLE001 - the page must always learn that the bot is gone
            self.state.emit("off", explain(type(error).__name__))

    async def play(self) -> None:
        plugin = self.make_plugin()
        running = set()

        def start(work):
            task = asyncio.create_task(work)
            running.add(task)
            task.add_done_callback(running.discard)

        try:
            await plugin.start()
            with self.guard:
                if self.leaving:
                    raise asyncio.CancelledError
                self.plugin = plugin
                self.loop, self.task = asyncio.get_running_loop(), asyncio.current_task()
            place = {"home": self.saved_home} if self.saved_home else {}
            await plugin.call("join", port=self.port, owner=self.owner, **place)
            session = Session(
                plugin,
                self.provider,
                self.line.emit,
                self.home.emit,
                self.saved_places,
                lambda known: self.places.emit(dict(known)),
                self.asking.emit,
            )
            self.state.emit("joined", "Fairy อยู่ในเกมแล้ว")
            while True:
                kind, data = await plugin.events.get()
                if kind == "bot_end":
                    self.state.emit("off", "การเชื่อมต่อกับเกมจบแล้ว (เซิร์ฟเวอร์อาจปิด)")
                    return
                text = str(data.get("message", ""))
                if kind == "stop":
                    start(session.stop())
                elif kind == "progress":
                    start(session.progress(data))
                elif kind == "death":
                    start(session.died(data))
                elif kind == "recovered":
                    start(session.say(describe("recover", data) or ""))
                elif kind in ("you", "chat"):
                    start(session.heard(text, False, kind))
                elif kind == "owner_chat":
                    start(session.heard(text, bool(data.get("stopped"))))
        finally:
            with self.guard:
                self.closing = True
                self.loop = None
            for task in running:
                task.cancel()
            await plugin.close()


class MinecraftPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.make_plugin = Plugin
        self.worker: MinecraftWorker | None = None
        self.state = "off"
        self.asking = False  # The bot is waiting for a yes, a no or a number
        self.to_chat = False  # Whether the bot's replies also go to Fairy's chat: the last order came from there
        self.setObjectName("benchPage")
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 8, 8)
        column.setSpacing(10)

        card = QFrame()
        card.setObjectName("benchTop")
        inside = QVBoxLayout(card)
        inside.setContentsMargins(16, 14, 16, 14)
        inside.setSpacing(10)
        column.addWidget(card)
        intro = label(
            "Fairy เล่นเป็นตัวละครอีกตัวบนเซิร์ฟเวอร์ Minecraft ในเครื่องนี้ "
            "ฟังคำสั่งจากคุณคนเดียว ขุดท่อนไม้ของต้นไม้ และขุดหินหลังจากคุณบอกว่าบ้านอยู่ไหน",
            muted=True,
        )
        intro.setWordWrap(True)

        settings = QHBoxLayout()
        settings.setSpacing(8)
        self.enabled = Toggle("เปิดปลั๊กอิน Minecraft")
        self.owner = QLineEdit()
        self.owner.setPlaceholderText("ชื่อผู้เล่นของคุณในเกม")
        self.owner.setAccessibleName("ชื่อผู้เล่นของคุณในเกม")
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setPrefix("  พอร์ต ")
        self.port.setAccessibleName("พอร์ตของเซิร์ฟเวอร์")
        settings.addWidget(self.enabled)
        settings.addWidget(self.owner, 1)
        settings.addWidget(self.port)

        # What is used while playing stays in sight; how to connect folds away.
        self.status = label("", strong=True)
        self.status.setWordWrap(True)
        self.mod_status = label("", note=True)
        self.mod_status.setWordWrap(True)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.join_button = button("เข้าเกม", primary=True)
        self.leave_button = button("ออกจากเกม", quick=True)
        self.stop_button = button("หยุดบอต")
        for widget in (self.join_button, self.leave_button):
            actions.addWidget(widget)
        lines = QVBoxLayout()
        lines.setSpacing(0)
        lines.addWidget(self.status)
        lines.addWidget(self.mod_status)
        actions.addLayout(lines, 1)
        actions.addWidget(self.stop_button)
        inside.addLayout(actions)
        fold_title, folded = label("", muted=True), QWidget()
        inside.addWidget(fold_title)
        inside.addWidget(folded)
        inside = QVBoxLayout(folded)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(10)
        inside.addWidget(intro)
        inside.addLayout(settings)
        self.easy = Toggle("ตอนบอตอยู่ในเกม สั่งได้เลยไม่ต้องขึ้นต้นด้วย “เกม” (พิมพ์หรือพูด)")
        self.easy.setToolTip(
            "ข้อความที่เป็นคำสั่งบอตที่ Fairy รู้จัก เช่น ตามมา หรือ หยุด จะส่งเข้าเกม ข้อความอื่นยังเป็นแชตปกติ"
        )
        inside.addWidget(self.easy)
        self.mod_box = Toggle("เชื่อมม็อด Fabric ในเกม (พิมพ์คุยกับม็อดจาก Dynamic Island ได้เลย)")
        self.mod_box.setToolTip(
            "Fairy เปิดช่องคุยเฉพาะในเครื่องนี้ (127.0.0.1) ให้ม็อด Fairy Bridge ต่อเข้ามา ไม่ส่งข้อมูลเกมออกเน็ต"
        )
        inside.addWidget(self.mod_box)
        self.model_note = label("", note=True)
        self.model_note.setWordWrap(True)
        inside.addWidget(self.model_note)

        self.log = QPlainTextEdit()  # Plain text: what other players type is never markup
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(500)
        self.log.setFrameShape(QFrame.Shape.NoFrame)
        self.log.setPlaceholderText("แชตกับ Fairy ในเกมจะขึ้นที่นี่")
        self.log.setAccessibleName("แชต Minecraft")
        column.addWidget(self.log, 1)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.input = QLineEdit()
        self.input.setPlaceholderText("สั่ง Fairy เช่น ตามมา · ตรงนี้บ้าน · ทำพลั่วหิน · หยุด")
        self.input.setAccessibleName("ข้อความถึง Fairy ในเกม")
        self.input.setMaxLength(200)
        self.send_button = button("ส่ง", primary=True)
        row.addWidget(self.input, 1)
        row.addWidget(self.send_button)
        column.addLayout(row)

        self.enabled.setChecked(main.store.preference("minecraft_enabled") == "1")
        self.owner.setText(main.store.preference("minecraft_owner", ""))
        saved = main.store.preference("minecraft_port", "")
        self.port.setValue(int(saved) if saved.isdigit() else 25565)
        self.easy.setChecked(main.store.preference("minecraft_easy", "1") == "1")
        self.easy.toggled.connect(
            lambda on: main.store.set_preference("minecraft_easy", "1" if on else "0")
        )
        self.link: ModLink | None = None
        self.link_port, self.link_pairing = DEFAULT_PORT, None  # tests use their own
        self.mod_box.setChecked(main.store.preference("minecraft_mod") == "1")
        self.mod_box.toggled.connect(self.mod_switched)
        ready = self.mod_box.isChecked() or (self.enabled.isChecked() and self.owner.text())
        Fold(fold_title, folded, "การเชื่อมต่อและตั้งค่า", shown=not ready)
        self.enabled.toggled.connect(self.switched)
        self.join_button.clicked.connect(self.join)
        self.leave_button.clicked.connect(self.leave)
        self.stop_button.clicked.connect(self.stop)
        self.send_button.clicked.connect(self.send)
        self.input.returnPressed.connect(self.send)
        self.restyle()
        self.refresh()
        if self.mod_box.isChecked():
            self.mod_start()

    def model(self):
        """The chat model, only when it runs on this computer."""
        profile = self.main.profile
        if not profile.local or not profile.model:
            return None
        try:
            provider = ChatProvider(profile, self.main.credentials.read(profile))
        except FairyError:
            return None
        provider.kind, provider.effort = "other", ""  # One command: no long thinking
        return provider

    def refresh(self) -> None:
        profile = self.main.profile
        if profile.local and profile.model:
            note = f"แปลประโยคอิสระด้วย {profile.model} ในเครื่อง"
        elif profile.model:
            note = "โมเดลที่เลือกเป็นออนไลน์ จึงไม่ส่งแชตเกมออกไป ใช้ได้เฉพาะคำสั่งสั้นที่ Fairy รู้จัก"
        else:
            note = "ยังไม่ได้เลือกโมเดล ใช้ได้เฉพาะคำสั่งสั้นที่ Fairy รู้จัก"
        self.model_note.setText(note)
        on, free = self.enabled.isChecked(), self.worker is None
        joined = self.state == "joined"
        self.owner.setEnabled(free)
        self.port.setEnabled(free)
        self.join_button.setEnabled(on and free)
        self.leave_button.setEnabled(not free)
        self.stop_button.setEnabled(joined)
        self.input.setEnabled(joined)
        self.send_button.setEnabled(joined)

    def restyle(self) -> None:
        c = self.main.colors
        self.setStyleSheet(
            scaled(
                f"""
            QFrame#benchTop {{ background: {glass(c)}; border: 1px solid {glass_edge(c)}; border-radius: 16px; }}
            QPlainTextEdit {{ background: {rgba(c.surface, 0.6)}; border: 1px solid {c.line};
                border-radius: 12px; color: {c.text}; padding: 6px; }}
            """,
                getattr(self.main, "text_scale", 1.0),
            )
        )

    def switched(self, on: bool) -> None:
        self.main.store.set_preference("minecraft_enabled", "1" if on else "0")
        if not on:
            self.leave()
        self.refresh()

    def join(self) -> None:
        if self.worker is not None or not self.enabled.isChecked():
            return
        owner = self.owner.text().strip()
        if not re.fullmatch(r"\w{1,16}", owner, re.ASCII) or owner.lower() == "fairy":
            self.status.setText("ใส่ชื่อผู้เล่นของคุณ (อังกฤษ ตัวเลข หรือ _ ไม่เกิน 16 ตัว)")
            return
        self.main.store.set_preference("minecraft_owner", owner)
        self.main.store.set_preference("minecraft_port", str(self.port.value()))
        self.worker = MinecraftWorker(
            owner,
            self.port.value(),
            self.model(),
            self.make_plugin,
            self.home(),
            self.places(),
            self,
        )
        self.worker.home.connect(self.keep_home)
        self.worker.places.connect(self.keep_places)
        self.asking = False
        self.worker.asking.connect(self.keep_asking)
        self.worker.line.connect(self.add_line)
        self.worker.state.connect(self.show_state)
        self.worker.finished.connect(self.finished)
        self.state = "connecting"
        self.status.setText("กำลังเข้าเกม…")
        self.refresh()
        self.worker.start()

    def home(self) -> dict | None:
        """Where the owner said home is. shortcut: one home for every world; say it again in another one."""
        try:
            x, y, z = map(int, self.main.store.preference("minecraft_home", "").split(","))
        except ValueError:
            return None
        return {"x": x, "y": y, "z": z}

    def keep_home(self, place) -> None:
        self.main.store.set_preference("minecraft_home", f"{place['x']},{place['y']},{place['z']}")

    def places(self) -> dict:
        try:
            known = json.loads(self.main.store.preference("minecraft_places", "") or "{}")
        except ValueError:
            return {}
        return known if isinstance(known, dict) else {}

    def keep_places(self, known) -> None:
        self.main.store.set_preference("minecraft_places", json.dumps(known, ensure_ascii=False))

    def keep_asking(self, waiting: bool) -> None:
        self.asking = waiting

    def leave(self) -> None:
        if self.worker is not None:
            self.status.setText("กำลังออกจากเกม…")
            self.worker.leave()

    def stop(self) -> None:
        if self.worker is not None:
            self.worker.send("stop")

    def send(self) -> None:
        text = self.input.text().strip()
        if text and self.worker is not None and self.state == "joined":
            self.input.clear()
            self.worker.send("you", text)

    def mod_switched(self, on: bool) -> None:
        self.main.store.set_preference("minecraft_mod", "1" if on else "0")
        self.mod_start(on)

    def mod_start(self, on: bool = True) -> None:
        """Open or close the link the Fabric mod connects to."""
        if self.link is not None:
            self.link.stop()
            self.link.wait(3000)
            self.link = None
        if not on:
            self.mod_status.setText("")
            return
        try:
            minecraft_eye.export()  # the mod reads the eye pictures from the data folder when the game starts
        except OSError:
            pass
        self.link = ModLink(self.model, port=self.link_port, pairing=self.link_pairing)
        self.link.answered.connect(self.mod_said)
        self.link.changed.connect(lambda _on, line: self.mod_status.setText(line))
        self.link.start()

    def mod_said(self, text: str) -> None:
        self.log.appendPlainText(f"{SPEAKERS['fairy']}: {text}")
        self.main.minecraft_said(text, quiet=True)

    def voice_state(self, state: str) -> None:
        """Voice listening started or ended: the eye in the game shows it."""
        if self.link is not None and self.link.connected:
            self.link.listen(state == "listening")

    def mod_ready(self) -> bool:
        """The mod is connected and the bot is not the one in the game: orders go to the mod."""
        return self.link is not None and self.link.connected and self.state != "joined"

    def playing(self) -> bool:
        """The game with the mod is the window in front: Fairy keeps out of the way."""
        return self.mod_ready() and apps.window_title(apps.foreground()).startswith("Minecraft")

    def takes(self, text: str) -> bool:
        """Whether a message with no "เกม" in front is for the bot: it must be in the game, and the words an order
        Fairy knows, one it nearly knows, or the answer to the bot's question."""
        if (
            self.mod_ready()
            and self.easy.isChecked()
            and (about_game(text) or self.link.follow_up())
        ):
            return True  # said any way; everything that is not about the game stays with Fairy as usual
        if not self.easy.isChecked() or self.state != "joined":
            return False
        if self.asking and answer(text, 3) is not None:
            return True
        return by_heart(text) is not None or bool(suggest(text))

    def order(self, text: str) -> str:
        """An order typed in Fairy's chat or on the Island. Returns what to answer right away."""
        if self.mod_ready():
            self.link.ask(text)
            return "[Minecraft] ส่งให้ม็อดแล้ว"
        if self.worker is None or self.state != "joined":
            return "[Minecraft] บอตยังไม่อยู่ในเกม เปิดหน้า Minecraft แล้วกด เข้าเกม ก่อน"
        self.worker.send("chat", text)
        return "[Minecraft] ส่งให้บอตแล้ว"

    def add_line(self, kind: str, text: str) -> None:
        if speaker := SPEAKERS.get(kind):
            self.log.appendPlainText(f"{speaker}: {text}")
        if kind in ("chat", "owner", "you"):
            self.to_chat = kind == "chat"
        elif kind == "fairy" and self.to_chat:
            self.main.minecraft_said(text)

    def show_state(self, state: str, message: str) -> None:
        self.state = state
        self.status.setText(message)
        self.refresh()

    def finished(self) -> None:
        worker, self.worker = self.worker, None
        if worker is not None:
            worker.deleteLater()
        self.state = "off"
        self.refresh()

    def shutdown(self) -> None:
        """Fairy is closing: the bot leaves first."""
        self.mod_start(False)
        if self.worker is not None:
            self.worker.leave()
            self.worker.wait(8000)
            self.finished()
