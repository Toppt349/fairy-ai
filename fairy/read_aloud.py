"""Manual playback for a single completed Fairy answer."""

from PySide6.QtCore import QSize, Qt

from .icons import icon
from .thai_text import plain
from .widgets import ActionButton


class ReadAloudButton(ActionButton):
    def __init__(self, main):
        super().__init__("")
        self.main = main
        self.words = ""
        self.setObjectName("readAloud")
        self.setProperty("iconButton", True)
        self.setFixedSize(28, 28)
        self.setIconSize(QSize(16, 16))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.playback_changed(None)
        self.hide()
        self.clicked.connect(self.toggle_audio)
        main.voice.reading_changed.connect(self.playback_changed)

    def ready(self, view):
        # Capture rendered words before the UI appends links and citations.
        self.words = plain(view.toPlainText()).replace("\ufffc", "").strip()
        self.setVisible(bool(self.words))

    def playback_changed(self, current):
        if getattr(self, "playing", None) == (current is self):
            return
        self.playing = current is self
        label = self.main.t("stop_reading" if self.playing else "read_aloud")
        self.setToolTip(label)
        self.setAccessibleName(label)
        colors = self.main.colors
        self.setIcon(
            icon(
                "stop" if self.playing else "volume",
                colors.accent if self.playing else colors.muted,
                16,
                self.main.devicePixelRatioF(),
            )
        )

    def toggle_audio(self):
        voice = self.main.voice
        if self.playing:
            voice.stop_speaking()
            return
        if not self.words:
            return
        if getattr(self.main, "_live_session_cloud", False) or voice.voice_turn or voice.pending:
            voice.tell("read_aloud_busy")
            return
        if voice.process and voice.armed and voice.state in ("armed", "speaking"):
            voice.write("speak_reply", voice.speech(self.words))
        elif voice.read_only or (not voice.process and voice.state == "off"):
            voice.start(False, reply=voice.speech(self.words))
            if not voice.process:
                return
        else:
            voice.tell("read_aloud_busy")
            return
        voice.reading_changed.emit(self)
