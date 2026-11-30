"""Deciding whether the name was called, in steps, so that a natural way of saying it counts.

The old check had one strict gate: a clearly isolated "Fairy", or a close match to the user's learned take.
Anything a little different (a casual voice, "hey Fairy", a quiet room that cut the first syllable) was thrown
away silently, which felt like Fairy not listening, while a very clear voice was needed to get through.

Now there are steps:
1. Clear: the strict checks pass. Wake at once, as before.
2. Close: a detector thinks it was probably the name (a keyword candidate, or the learned take only a little
   too far away). When both detectors think so, wake. When only one does, say so and remember how it sounded.
3. Said again: a second close one within a few seconds that sounds like the first is clearly a deliberate call.
   Wake, and when the user has a learned voice, add this way of saying it to it.
Other speech stays ignored, because one detector's close call alone never wakes Fairy.
"""

from dataclasses import dataclass
from time import monotonic

from .wake_voice import distance, features

WINDOW = 8.0  # Seconds in which a second close call confirms the first
SIMILAR = 0.5  # How near two takes of the same word are (other words sit at 0.65 and more)


@dataclass(frozen=True)
class Decision:
    wake: bool = False
    hint: bool = False  # Heard something close: tell the user to say it again
    learned: bool = False  # This way of saying it was added to the learned voice
    reason: str = "ignored"


def level(detector, pcm: bytes) -> str:
    """ "yes", "maybe" or "no" from a detector (one that only says yes or no counts as yes or no)."""
    graded = getattr(detector, "verdict", None)
    if graded is not None:
        return graded(pcm)
    return "yes" if detector.matches(pcm) else "no"


class WakeJudge:
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.pending = None  # (time, features) of the last close call

    def consider(self, pcm: bytes, keyword=None, personal=None) -> Decision:
        verdicts = [
            level(detector, pcm) for detector in (keyword, personal) if detector is not None
        ]
        if "yes" in verdicts:
            self.pending = None
            return Decision(wake=True, reason="clear")
        if "maybe" not in verdicts:
            return Decision()
        if verdicts == ["maybe", "maybe"]:
            self.pending = None
            return Decision(wake=True, reason="agreed")
        now = self.clock()
        found = features(pcm)
        if self.repeats(found, now):
            self.pending = None
            learned = bool(personal is not None and found is not None and personal.add(found))
            return Decision(wake=True, learned=learned, reason="repeated")
        self.pending = (now, found)
        return Decision(hint=True, reason="close")

    def repeats(self, found, now: float) -> bool:
        if self.pending is None or found is None:
            return False
        stamp, earlier = self.pending
        if now - stamp > WINDOW or earlier is None:
            return False
        return distance(found, earlier) <= SIMILAR
