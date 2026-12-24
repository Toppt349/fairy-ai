"""What music or video is playing on this PC, as Windows itself reports it.

Spotify, a browser tab with YouTube, and most players tell Windows what they play (the same information
the volume pop-up shows). Fairy only reads the title, the artist and whether it is playing or paused,
about every two seconds, on this PC; no sound is recorded and nothing is sent anywhere. The reading
stops when the setting is off.
"""

import asyncio
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from time import monotonic

from PySide6.QtCore import QObject, Signal

POLL_SECONDS = 0.5

APPS = {
    "spotify": "Spotify",
    "chrome": "Chrome",
    "msedge": "Edge",
    "firefox": "Firefox",
    "brave": "Brave",
    "opera": "Opera",
    "vlc": "VLC",
    "zunemusic": "Media Player",
    "microsoft.media.player": "Media Player",
    "applemusic": "Apple Music",
    "itunes": "iTunes",
}


@dataclass(frozen=True)
class Track:
    app: str
    title: str
    artist: str
    playing: bool
    # Where the song is, in seconds, and when that was read; they are not part of "the same song" so the
    # island is not told about a new track every two seconds.
    position: float = field(default=0.0, compare=False)
    duration: float = field(default=0.0, compare=False)
    read_at: float = field(default_factory=monotonic, compare=False)
    cover: bytes = field(default=b"", repr=False)  # The picture Windows has for it; may arrive late

    def now(self) -> float:
        """The position now: what was read, moved on by the time since while it plays."""
        moved = self.position + (monotonic() - self.read_at if self.playing else 0.0)
        return min(moved, self.duration) if self.duration else moved

    def line(self) -> str:
        """ "Title — Artist" for the island, or just the title."""
        return f"{self.title} — {self.artist}" if self.artist else self.title


def friendly_app(identifier: str) -> str:
    """A short app name from Windows' id such as "Spotify.exe" or "Chrome"."""
    key = (identifier or "").lower().rsplit("\\", 1)[-1].removesuffix(".exe")
    for part, name in APPS.items():
        if part in key:
            return name
    return (identifier or "").removesuffix(".exe") or "?"


def pick(candidates: list[Track]) -> Track | None:
    """The track to show: one that is playing, else the first one Windows lists."""
    for track in candidates:
        if track.playing and track.title:
            return track
    return candidates[0] if candidates else None


COVER_SECONDS = 3.0  # Players often give the new picture a moment after the new title
COVER_BYTES = 4_000_000
covers: dict = {}  # The last song read: (app, title, artist) -> (when, picture)


async def read_cover(reference) -> bytes:
    """The bytes of a thumbnail reference; empty when there is none or it is very large."""
    from winrt.windows.storage.streams import DataReader

    if reference is None:
        return b""
    stream = await reference.open_read_async()
    size = stream.size
    if not 0 < size <= COVER_BYTES:
        return b""
    reader = DataReader(stream.get_input_stream_at(0))
    await reader.load_async(size)
    data = bytearray(size)
    reader.read_bytes(data)
    return bytes(data)


async def cover_of(key, properties) -> bytes:
    when, picture = covers.get(key, (-COVER_SECONDS, b""))
    if monotonic() - when >= COVER_SECONDS:
        try:
            picture = await read_cover(properties.thumbnail) or picture
        except (OSError, RuntimeError, ImportError, AttributeError):
            pass
        covers.clear()
        covers[key] = (monotonic(), picture)
    return picture


async def read_track(picture: bool = True) -> Track | None:
    """The track now playing (or, if everything is paused, the one Windows calls current)."""
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as Manager,
    )
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
    )

    manager = await Manager.request_async()
    found = []
    current = manager.get_current_session()
    sessions = list(manager.get_sessions())
    if current is not None:
        sessions.sort(key=lambda s: s.source_app_user_model_id != current.source_app_user_model_id)
    for session in sessions:
        try:
            properties = await session.try_get_media_properties_async()
            playing = session.get_playback_info().playback_status == Status.PLAYING
        except OSError:
            continue
        title = " ".join((properties.title or "").split())[:120]
        artist = " ".join((properties.artist or "").split())[:80]
        try:
            line = session.get_timeline_properties()
            position = line.position.total_seconds()
            if playing:
                # The position is as of `last_updated_time` (Spotify reports it rarely): add the time since.
                since = (datetime.now(timezone.utc) - line.last_updated_time).total_seconds()
                position += max(0.0, min(since, 600.0))
            duration = max(0.0, (line.end_time - line.start_time).total_seconds())
        except (OSError, AttributeError, TypeError):
            position = duration = 0.0
        app = friendly_app(session.source_app_user_model_id)
        found.append(
            Track(
                app,
                title,
                artist,
                playing,
                position,
                duration,
                cover=await cover_of((app, title, artist), properties) if playing and picture else b"",
            )
        )
    return pick(found)


async def seek(app: str, seconds: float) -> bool:
    """Ask the player of `app` (a friendly name such as "Spotify" or "Chrome") to jump to `seconds`."""
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as Manager,
    )

    sessions = list((await Manager.request_async()).get_sessions())
    wanted = [s for s in sessions if friendly_app(s.source_app_user_model_id) == app]
    for session in wanted or sessions[:0]:
        try:
            if await session.try_change_playback_position_async(
                round(max(0.0, seconds) * 10_000_000)
            ):
                return True
        except OSError:
            continue
    return False


class MediaWatcher(QObject):
    """Polls Windows in a background thread and says `changed` (a Track or None) when it differs."""

    changed = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.thread: threading.Thread | None = None
        self.stop_flag = threading.Event()
        self.newest: Track | None = None
        self.last: object = False  # Not a Track or None, so the first reading is always announced

    def start(self) -> None:
        if self.thread is not None and self.thread.is_alive():
            return
        self.stop_flag.clear()
        self.last = False
        self.thread = threading.Thread(target=self.run, name="fairy-media", daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.stop_flag.set()
        self.thread = None

    def run(self) -> None:
        try:
            asyncio.run(self.poll())
        except Exception:  # Windows without the parts, or a failure: just no music shown
            self.announce(None)

    async def poll(self) -> None:
        while not self.stop_flag.is_set():
            try:
                self.announce(await read_track())
            except (OSError, RuntimeError, ImportError):
                self.announce(None)
            await asyncio.sleep(POLL_SECONDS)

    def announce(self, track) -> None:
        self.newest = track  # Every reading, for the media page's progress bar
        if track != self.last and not self.stop_flag.is_set():
            self.last = track
            self.changed.emit(track)
