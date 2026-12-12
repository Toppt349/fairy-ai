"""The beat of the music, found from how loud the player is (its Windows audio meter), about 30 times a second.

The eye uses the tempo to sway in time and gives a small bounce on each hit (see eye_acts.py). The same thread
reads the five sound bands for the Island's bars (`spectrum.py`). Nothing is recorded or kept.
"""

import threading
from collections import deque
from statistics import median
from time import monotonic, sleep

from . import spectrum, sysfast

SLOWEST, FASTEST = 1.2, 0.3  # Seconds between hits that count as a tempo
FORGET = 8.0  # Hits older than this no longer say anything about the tempo
SILENT = 3.0  # No hit for this long: there is no tempo


class BeatTracker:
    def __init__(self):
        self.average = 0.0
        self.before = 0.0
        self.last = None
        self.onsets = 0
        self.gaps: deque[tuple[float, float]] = deque(maxlen=12)  # (when, seconds since the hit before)
        self.clock = 0.0

    def feed(self, level: float, now: float) -> bool:
        """Give the player's current peak level (0 to 1); True when it is a new hit."""
        if self.clock == 0.0 and self.before == 0.0:
            self.average = level  # Start from what is playing, so the first sound is not a hit
        self.clock = now
        hit = (
            level > self.average * 1.35 + 0.05
            and level > self.before
            and (self.last is None or now - self.last >= FASTEST * 0.8)
        )
        self.average += (level - self.average) * 0.08  # Slow follower: the level the music usually sits at
        self.before = level
        if hit:
            if self.last is not None:
                self.gaps.append((now, now - self.last))
            self.last = now
            self.onsets += 1
        return hit

    @property
    def period(self) -> float | None:
        """Seconds per beat, or None while it is not clear."""
        if self.last is None or self.clock - self.last > SILENT:
            return None
        recent = [gap for when, gap in self.gaps if self.clock - when <= FORGET and FASTEST <= gap <= SLOWEST]
        return median(recent) if len(recent) >= 4 else None


class BeatListener:
    """Reads the meter of the player's audio sessions on its own thread while music plays."""

    def __init__(self, app_of, peak=sysfast.app_peak, clock=monotonic, listen=None):
        self.app_of, self.peak, self.clock = app_of, peak, clock
        self.listen, self.ear, self.ear_after = listen, None, 0.0  # `listen` opens one program's loopback
        self.analyse = spectrum.Bands()
        self.bands = (None, 0.0)  # (five levels, when), for the Island
        self.tracker = BeatTracker()
        self.sessions, self.sessions_at = None, -10.0
        self.wanted = False
        self.thread = None

    def step(self, now: float) -> None:
        app = self.app_of()
        if not app:
            return
        if self.sessions is None or now - self.sessions_at > 3.0:  # The list of sessions is slow: not every frame
            self.sessions = sysfast.audio_sessions()
            self.sessions_at = now
        self.hear(app, now)
        level = self.peak(app, self.sessions)
        self.tracker.feed(level or 0.0, now)

    def hear(self, app: str, now: float) -> None:
        if self.listen is None or now < self.ear_after:
            return
        try:
            pid = spectrum.player_pid(app, self.sessions)
            if pid is None:  # Better no bars from the sound than somebody else's sound
                self.ear, self.bands = None, (None, now)
                return
            if self.ear is None or self.ear.pid != pid:
                self.ear = self.listen(pid)
            self.bands = (self.analyse.feed(self.ear.read(), self.ear.rate), now)
        except Exception:  # noqa: BLE001 (no loopback: the Island draws its own dance; the tempo goes on)
            self.ear, self.ear_after, self.bands = None, now + 5.0, (None, now)

    def run(self) -> None:
        while self.wanted:
            try:
                self.step(self.clock())
            except Exception:  # noqa: BLE001 (no meter just means no beat; never disturb the music)
                self.sessions = None
                sleep(2.0)
            sleep(0.03)
        self.ear = None  # Stop listening when the music stops

    def set_active(self, active: bool) -> None:
        if active and not self.wanted:
            self.wanted = True
            self.thread = threading.Thread(target=self.run, name="fairy-beat", daemon=True)
            self.thread.start()
        elif not active:
            self.wanted = False
