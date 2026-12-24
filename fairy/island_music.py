"""What is playing and its lyrics, for the music box beside the Dynamic Island (see music_card.py).

Everything comes from Windows' own media session (see media_session.py), read on this PC. The lyric line
needs the song's text; the only source is the free LRCLIB service, which is asked with the title, the artist and
the length of the song, so it is on by default (the user asked for that) and can be turned off in Settings, and it is never asked
for a song without a title.
"""

import json
import re
import threading
from time import monotonic
from urllib import error, parse, request

from PySide6.QtCore import QObject, QTimer, Signal

from . import media_session, sysfast
from .core import FairyError

WORD = re.compile(r"[^\s​]+\s*")
LRC_TIME = re.compile(r"\[(\d{1,3}):(\d{2})(?:[.:](\d{1,3}))?\]")
LYRICS_URL = "https://lrclib.net/api/get"


def parse_lrc(text: str) -> list[tuple[float, str]]:
    """Synced lyrics ("[01:23.45] words") as sorted (seconds, words); lines without words are kept as pauses."""
    lines = []
    for raw in (text or "").splitlines():
        stamps = list(LRC_TIME.finditer(raw))
        if not stamps:
            continue
        words = " ".join(raw[stamps[-1].end() :].split())
        for stamp in stamps:
            fraction = stamp[3] or "0"
            seconds = int(stamp[1]) * 60 + int(stamp[2]) + int(fraction) / 10 ** len(fraction)
            lines.append((seconds, words))
    return sorted(lines, key=lambda line: line[0])


def lyric_at(lines: list[tuple[float, str]], seconds: float) -> str:
    """The line being sung at `seconds`: the last one that has started; empty before the first and in a pause."""
    current = ""
    for start, words in lines:
        if start > seconds:
            break
        current = words
    return current


def line_timing(lines: list[tuple[float, str]], seconds: float):
    """(words, seconds since the line began, seconds its words are spread over) for the line being sung.

    The lyrics carry a time per line, not per word, so the words of a line are spread over the time to the next
    line: about 0.085 s a character (a sung line runs at 10-15 letters a second) plus half a second, never more than
    85 % of the gap, so the last word lands before the next line starts; a last line is given 6 s."""
    found = None
    for index, (start, words) in enumerate(lines):
        if start > seconds:
            break
        found = (index, start, words)
    if found is None or not found[2]:
        return "", 0.0, 1.0
    index, start, words = found
    end = lines[index + 1][0] if index + 1 < len(lines) else start + 6.0
    return words, seconds - start, max(0.4, min((end - start) * 0.85, len(words) * 0.085 + 0.5))


def split_words(text: str) -> list[str]:
    """The words of a line, each keeping its trailing space, so they join back to the text. Thai, which has no spaces,
    is cut at word boundaries."""
    from .thai_text import word_breaks

    return WORD.findall(word_breaks(text))


def lyric_next(lines: list[tuple[float, str]], seconds: float) -> str:
    """The next line with words after the one being sung, to show small and dim under it."""
    for start, words in lines:
        if start > seconds and words:
            return words
    return ""


def parse_time(text: str):
    """Seconds for "1:23", "83", "1:02:03", "1m30" or "90s"; None when it is not a time."""
    text = (text or "").strip().replace("：", ":").replace(" ", "")
    if not text:
        return None
    try:
        if ":" in text:
            parts = [float(p) for p in text.split(":")]
            if len(parts) > 3 or any(p < 0 for p in parts):
                return None
            seconds = 0.0
            for part in parts:
                seconds = seconds * 60 + part
            return seconds
        match = re.fullmatch(r"(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s?)?", text, re.I)
        if match and (match[1] or match[2]):
            return int(match[1] or 0) * 60 + float(match[2] or 0)
        return float(text) if float(text) >= 0 else None
    except ValueError:
        return None


def clock(seconds: float) -> str:
    seconds = max(0, int(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


def fetch_lyrics(title: str, artist: str, duration: float) -> list[tuple[float, str]]:
    """Ask LRCLIB for the synced lyrics of this song; [] when there are none or the service cannot be reached."""
    query = {"track_name": title, "artist_name": artist}
    if duration:
        query["duration"] = str(round(duration))
    url = LYRICS_URL + "?" + parse.urlencode(query)
    try:
        with request.urlopen(
            request.Request(url, headers={"User-Agent": "FairyAI"}), timeout=6
        ) as page:
            return parse_lrc(json.load(page).get("syncedLyrics") or "")
    except (error.URLError, OSError, ValueError, AttributeError):
        return []


class Lyrics(QObject):
    """Finds the lyrics of the current song once (in a thread) and keeps them until the song changes."""

    ready = Signal()

    def __init__(self, parent=None, fetch=fetch_lyrics):
        super().__init__(parent)
        self.fetch = fetch
        self.key = None
        self.busy = False  # Asking for the lyrics now
        self.lines: list[tuple[float, str]] = []

    def want(self, track, allowed: bool) -> None:
        key = (track.title, track.artist) if track is not None and track.title and allowed else None
        if key == self.key:
            return
        self.key, self.lines, self.busy = key, [], key is not None
        if key is None:
            return
        threading.Thread(
            target=self.run, args=(key, track.duration), name="fairy-lyrics", daemon=True
        ).start()

    def run(self, key, duration) -> None:
        lines = self.fetch(key[0], key[1], duration)
        if key == self.key:  # The song may have changed meanwhile
            self.lines, self.busy = lines, False
            self.ready.emit()


class MusicState(QObject):
    """What is playing, its lyrics and the lyric settings, polled five times a second; the box beside the island paints it."""

    line_changed = Signal()  # The lyric now sung changed (also while the island is folded)

    def __init__(self, island):
        super().__init__(island)
        self.island = island
        self.main = island.main
        self.lyrics = Lyrics(self)
        self.tick = QTimer(self, interval=200)
        self.tick.timeout.connect(self.refresh)
        self.current = ""  # The lyric being sung now, for the folded island too
        self.allowed, self.card_on, self.offset = True, True, 0.0  # The settings, read every 2 s
        self.prefs_at = -10.0
        self.level, self.level_until, self.wanted_level = (
            1.0,
            0.0,
            None,
        )  # The player's own volume (0..1)
        self.setting = self.reading = False
        self.read_at = -10.0
        self.tick.start()

    def track(self):
        newest = getattr(self.main.media, "newest", None)
        return newest or self.main.track

    def refresh(self) -> None:
        main = self.main
        track = self.track()
        playing = main.playing_track() is not None
        if monotonic() - self.prefs_at > 2.0:
            try:
                store = main.store
                self.allowed = store.preference("music_lyrics", "1") == "1"
                self.card_on = store.preference("music_card", "1") == "1"
                self.offset = int(store.preference("music_lyrics_offset", "0")) / 1000
            except FairyError:  # The store is closing; try again next tick
                return
            except ValueError:
                self.offset = 0.0
            self.prefs_at = monotonic()
        if playing and self.card_on and monotonic() - self.read_at > 1.5:
            self.read_at = monotonic()
            self.read_volume()
        allowed = playing and self.allowed
        paused = track is not None and (track.title, track.artist) == self.lyrics.key
        if not (paused and self.allowed):  # A pause keeps the lyrics of the song
            self.lyrics.want(track if playing else None, allowed)
        line = (
            lyric_at(self.lyrics.lines, track.now() + self.offset)
            if playing and track and self.lyrics.lines
            else ""
        )
        if line != self.current:
            self.current = line
            self.line_changed.emit()

    def seek(self, seconds: float) -> None:
        """Jump the player to `seconds` (clamped to the song). The box shows the new place at once; the real position
        is read back within half a second."""
        track = self.track()
        if track is None or not track.title:
            return
        seconds = max(0.0, min(seconds, track.duration or seconds))
        from dataclasses import replace

        moved = replace(track, position=seconds, read_at=monotonic())
        self.main.media.newest = moved
        threading.Thread(
            target=self.run_seek, args=(track.app, seconds), name="fairy-seek", daemon=True
        ).start()

    def run_seek(self, app: str, seconds: float) -> None:
        import asyncio

        try:
            asyncio.run(media_session.seek(app, seconds))
        except (OSError, RuntimeError, ImportError):
            pass  # No player to answer; the next reading puts the old position back

    def player_app(self) -> str:
        track = self.track()
        return track.app if track is not None and track.title else ""

    def set_volume(self, share: float) -> None:
        """Set the volume of the player itself (YouTube's browser or Spotify), not the whole PC; the slider moves at once."""
        share = max(0.0, min(1.0, share))
        self.level = share
        self.level_until = (
            monotonic() + 3.0
        )  # Ignore older readings while the new one is being applied
        self.wanted_level = share
        if not self.setting:
            self.setting = True
            threading.Thread(
                target=self.run_volume, args=(self.player_app(),), name="fairy-volume", daemon=True
            ).start()

    def run_volume(self, app: str) -> None:
        try:
            while True:
                share, self.wanted_level = self.wanted_level, None
                if share is None:
                    break
                try:
                    sysfast.set_app_volume(app, round(share * 100))
                except (OSError, sysfast.Unavailable):
                    pass  # The player makes no sound now; the slider shows what it was told
        finally:
            self.setting = False

    def read_volume(self) -> None:
        """Ask (in a thread) how loud the player is; the answer lands in `level`."""
        app = self.player_app()
        if not app or self.reading:
            return
        self.reading = True
        threading.Thread(
            target=self.run_read, args=(app,), name="fairy-volume-read", daemon=True
        ).start()

    def run_read(self, app: str) -> None:
        try:
            level = sysfast.get_app_volume(app)
        except (OSError, sysfast.Unavailable):
            level = None
        finally:
            self.reading = False
        if level is not None and monotonic() > self.level_until:
            self.level = level

    def press(self, name: str) -> None:
        try:
            sysfast.press_media(name)
        except (OSError, sysfast.Unavailable):
            pass  # No player to answer; the page keeps showing what Windows says
