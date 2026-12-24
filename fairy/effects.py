"""Fairy's sound effects: short synthesizer sounds made here (no recordings), for buttons, the Island and the opening.

Nothing plays until `start` is called by the real app, so tests and tools stay silent.
"""

import json
import tempfile
import wave
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QTimer, QUrl
try:
    from PySide6.QtMultimedia import QSoundEffect
except ImportError:  # PySide6-Essentials omits QtMultimedia; sounds stay silent without PySide6-Addons
    QSoundEffect = None
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractSlider,
    QApplication,
    QCheckBox,
    QComboBox,
    QMenu,
)

from .reply_sound import chime_wave, wake_wave

RATE = 44_100
VOLUME = 60  # Percent, until the user chooses
SWEEP_MS = 1000  # How often new buttons are found; a brand-new one is silent for at most this long
SMALL = ("tap", "on", "off", "select", "tick", "menu")  # Not played over the user's own speech
GROUPS = {name: "sound_buttons" for name in SMALL}
GROUPS |= {
    name: "sound_island" for name in ("open", "close", "send", "notice", "alert", "error", "drop")
}
GROUPS |= {name: "sound_opening" for name in ("rise", "leap", "hit", "land", "burst")}
NAMES = (*GROUPS, "reply", "wake")


def synth(seconds, low, high=None, *, bend=1.0, depth=1.5, ratio=2.0, fade=6.0, attack=0.004):
    """One FM note gliding from `low` to `high` Hz; `depth` is how metallic it is, `fade` how fast it dies."""
    t = np.arange(round(RATE * seconds)) / RATE
    k = (t / seconds) ** bend
    pitch = low * ((high or low) / low) ** k
    phase = 2 * np.pi * np.cumsum(pitch) / RATE
    body = np.exp(-fade * t / seconds)
    tone = np.sin(phase + depth * body * np.sin(ratio * phase))
    tone += 0.35 * np.sin(1.006 * phase) + 0.2 * np.sin(0.5 * phase)
    edge = np.minimum(1, np.minimum(t / attack, (seconds - t) / 0.012))
    return tone * body * np.clip(edge, 0, 1)


def mix(*parts):
    """(start second, level, samples) parts laid over each other."""
    out = np.zeros(max(round(RATE * at) + len(wave_) for at, _, wave_ in parts))
    for at, level, wave_ in parts:
        first = round(RATE * at)
        out[first : first + len(wave_)] += level * wave_
    return out


def echo(samples, delay=0.11, again=0.35, times=4):
    return mix(*((n * delay, again**n, samples) for n in range(times + 1)))


def swell(seconds):
    """The rise: a soft chord gliding up, with a sparkle climbing over it."""
    parts = []
    for pitch in (110, 164.81, 220, 277.18):
        note = synth(seconds, pitch * 0.5, pitch, bend=0.6, depth=0.8, ratio=1.0, fade=0.4)
        t = np.linspace(0, 1, len(note))
        parts.append((0, 0.5, note * t**1.4))
    for n, pitch in enumerate((554.37, 659.25, 880, 1108.73, 1318.51)):
        parts.append((0.45 + 0.17 * n, 0.12 + 0.03 * n, synth(0.5, pitch, depth=2.2, fade=7)))
    return mix(*parts)


def whoosh(seconds):
    noise = np.random.default_rng(7).normal(size=round(RATE * seconds))
    t = np.linspace(0, 1, len(noise))
    soft = np.convolve(noise, np.hanning(24) / 12, "same") * np.sin(np.pi * t**1.6) ** 2
    return mix((0, 0.5, soft), (0, 0.5, synth(seconds, 180, 1400, bend=2, fade=1.2) * t))


def bells():
    chord = (440, 554.37, 659.25, 830.61, 987.77)
    notes = [
        (0.035 * n, 0.5, synth(1.1, p, depth=2.4, ratio=3.01, fade=5)) for n, p in enumerate(chord)
    ]
    return echo(mix((0, 1.0, synth(0.3, 220, 70, fade=5)), *notes), 0.16, 0.32, 3)


def firework():
    """A soft pop, then sparks crackling away."""
    noise = np.random.default_rng(3).normal(size=round(RATE * 0.5))
    pop = np.convolve(noise, np.hanning(40) / 20, "same") * np.exp(
        -np.arange(len(noise)) / RATE * 11
    )
    sparks = [
        (0.10 + 0.07 * n, 0.22, synth(0.22, p, depth=2.8, ratio=3.01, fade=8))
        for n, p in enumerate((1318.5, 987.8, 1661.2, 1108.7, 1480, 880, 659.3))
    ]
    return echo(mix((0, 0.9, synth(0.3, 190, 60, fade=6)), (0, 0.6, pop), *sparks), 0.13, 0.3, 3)


def read_tuning(text: str) -> dict[str, tuple[int, int]]:
    """The saved volume (0..100) and pitch (-12..12 half steps) of each sound; anything odd is left out."""
    try:
        saved = json.loads(text or "{}")
        return {
            name: (max(0, min(100, int(saved[name][0]))), max(-12, min(12, int(saved[name][1]))))
            for name in NAMES
            if name in saved
        }
    except (ValueError, TypeError, IndexError, KeyError):
        return {}


def recipes() -> dict[str, tuple[float, np.ndarray]]:
    """Every sound: how loud it peaks (0..1 of full scale) and its samples."""
    return {
        "tap": (0.22, synth(0.07, 1250, 820, fade=7)),
        "on": (0.24, mix((0, 1, synth(0.09, 660)), (0.06, 1, synth(0.13, 990)))),
        "off": (0.22, mix((0, 1, synth(0.09, 880)), (0.06, 1, synth(0.13, 587)))),
        "select": (0.20, synth(0.10, 880, 1040)),
        "tick": (0.14, synth(0.04, 1500, depth=0.6)),
        "menu": (0.16, synth(0.11, 520, 780)),
        "open": (0.22, echo(synth(0.20, 330, 700, fade=4), 0.08, 0.3, 2)),
        "close": (0.18, synth(0.18, 620, 300, fade=4)),
        "send": (0.26, echo(mix((0, 1, synth(0.16, 520, 1400, fade=4)), (0.05, 0.5, synth(0.16, 780, 2100, fade=4))), 0.09, 0.3, 2)),
        "notice": (0.26, echo(mix((0, 1, synth(0.22, 659.25)), (0.09, 1, synth(0.3, 987.77))), 0.12)),
        "alert": (0.30, mix(*((0.16 * n, 1, synth(0.15, 880, 830, depth=2.5)) for n in range(2)))),
        "error": (0.28, mix((0, 1, synth(0.16, 330, depth=3)), (0.13, 1, synth(0.26, 233, depth=3)))),
        "drop": (0.28, echo(synth(0.22, 900, 260, fade=5))),
        "rise": (0.34, swell(1.55)),
        "leap": (0.30, whoosh(0.42)),
        "hit": (0.36, synth(0.34, 300, 120, fade=6, depth=2.5, ratio=1.41)),
        "land": (0.42, bells()),
        "burst": (0.40, firework()),
    }  # fmt: skip


def wav(peak: float, samples: np.ndarray) -> np.ndarray:
    loudest = float(np.max(np.abs(samples))) or 1.0
    return (samples / loudest * peak * 32767).astype("<i2")


class Player(QObject):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.known: dict[str, QSoundEffect] = {}
        self.allowed: dict[str, bool] = {}
        self.folder = tempfile.TemporaryDirectory(
            prefix="fairy-sounds-", ignore_cleanup_errors=True
        )
        self.tuning: dict[str, tuple[int, int]] = {}
        folder = self.path = Path(self.folder.name)
        for name, recipe in recipes().items():
            with wave.open(str(folder / f"{name}.wav"), "wb") as file:
                file.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
                file.writeframes(wav(*recipe).tobytes())
        (folder / "reply.wav").write_bytes(chime_wave())
        (folder / "wake.wav").write_bytes(wake_wave())
        for file in folder.glob("*.wav"):
            effect = QSoundEffect(self)
            effect.setSource(QUrl.fromLocalFile(str(file)))
            self.known[file.stem] = effect
        self.configure()
        self.sweeper = QTimer(self, interval=SWEEP_MS)
        self.sweeper.timeout.connect(self.sweep)
        self.sweeper.start()
        self.sweep()

    def configure(self) -> None:
        pref = self.main.store.preference
        master = pref("sounds", "1") == "1"
        groups = {g: pref(g, "1") == "1" for g in set(GROUPS.values())}
        self.allowed = {n: master and groups.get(GROUPS.get(n), True) for n in self.known}
        self.tuning = read_tuning(pref("sound_tuning"))
        self.set_volume(pref("sound_volume", str(VOLUME)))

    def set_volume(self, percent) -> None:
        try:
            level = max(0, min(100, int(percent))) / 100
        except ValueError:
            level = VOLUME / 100
        for name, effect in self.known.items():
            own, pitch = self.tuning.get(name, (100, 0))
            effect.setVolume(
                (level * own / 100) ** 1.6
            )  # The ear hears loudness in steps, not evenly
            self.set_pitch(name, pitch)

    def set_pitch(self, name: str, steps: int) -> None:
        """The same sound played faster or slower, so it is higher or lower."""
        file = self.path / f"{name}{steps or ''}.wav"
        source = QUrl.fromLocalFile(str(file))
        if self.known[name].source() == source:
            return
        if not file.exists():
            with wave.open(str(self.path / f"{name}.wav"), "rb") as base:
                params, frames = base.getparams(), base.readframes(base.getnframes())
            samples = np.frombuffer(frames, "<i2")
            at = np.arange(0, len(samples) - 1, 2 ** (steps / 12))
            with wave.open(str(file), "wb") as out:
                out.setparams(params)
                out.writeframes(
                    np.interp(at, np.arange(len(samples)), samples).astype("<i2").tobytes()
                )
        self.known[name].setSource(source)

    def play(self, name: str) -> None:
        listening = getattr(getattr(self.main, "voice", None), "state", "") == "listening"
        if self.allowed.get(name) and not (listening and name in SMALL):
            self.known[name].play()

    def sweep(self) -> None:
        """Give every button, switch, list, slider and menu its sound, once each."""
        for top in QApplication.topLevelWidgets():
            for kind in (QAbstractButton, QComboBox, QAbstractSlider, QMenu):
                found = top.findChildren(kind)
                if isinstance(top, kind):
                    found.append(top)
                for item in found:
                    if not item.property("fairySound"):
                        item.setProperty("fairySound", True)
                        self.connect_sound(item)

    def connect_sound(self, item) -> None:
        if isinstance(item, QCheckBox):
            item.clicked.connect(self.flip)
        elif isinstance(item, QAbstractButton):
            item.clicked.connect(self.tap)
        elif isinstance(item, QComboBox):
            item.activated.connect(self.choose)
        elif isinstance(item, QMenu):
            item.aboutToShow.connect(self.menu)
            item.triggered.connect(self.choose)
        else:
            item.sliderReleased.connect(self.tick)

    def tap(self, *_):
        self.play("tap")

    def flip(self, on):
        self.play("on" if on else "off")

    def choose(self, *_):
        self.play("select")

    def menu(self):
        self.play("menu")

    def tick(self):
        self.play("tick")


player: Player | None = None


def start(main) -> None:
    global player
    if QSoundEffect is None:
        return
    player = Player(main)


def play(name: str) -> bool:
    """Play one sound. False when the app's sound engine is not running."""
    if player is None:
        return False
    player.play(name)
    return True


def configure() -> None:
    if player is not None:
        player.configure()


def preview(percent: int, on: bool, tuning: dict, name: str = "notice") -> None:
    """What is being tried in Settings, before it is saved."""
    if player is not None:
        player.tuning = tuning
        player.set_volume(percent if on else 0)
        player.known[name].play()
