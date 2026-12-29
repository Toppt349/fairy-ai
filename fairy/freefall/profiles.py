"""How often the loop looks and how long it waits. A fast layer for games in real time has its place here, but none is built yet."""

from typing import NamedTuple, Protocol


class Profile(NamedTuple):
    fps: int  # Looks a second
    answer: float  # Seconds to wait for the first change after a press
    settle: float  # Seconds at most while a large part of the screen still changes


SPEEDS = {"fast": Profile(8, 0.4, 0.35), "balanced": Profile(4, 0.8, 1.0), "deliberate": Profile(4, 1.2, 1.0)}
MODES = {
    "ui_mode": SPEEDS["balanced"],
    "turn_based_mode": SPEEDS["deliberate"],
    "hybrid_realtime_mode": None,  # Needs a FastLayer
}


class FastLayer(Protocol):
    """Reacts by itself between two looks of the slow model, which only sets the intent ("dodge left", "hold fire")."""

    def react(self, frame, intent: str) -> list:
        """Input events for this frame. They go through GuardedBackend, so the stop keys and the window check hold here too."""


def profile(name):
    """The profile of a mode or of a speed from Settings."""
    if name in MODES and MODES[name] is None:
        raise NotImplementedError(f"{name} has no fast layer yet")
    return MODES.get(name) or SPEEDS.get(name) or SPEEDS["balanced"]
