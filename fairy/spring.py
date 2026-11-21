"""A damped scalar spring in logical units and seconds."""

from dataclasses import dataclass
from math import ceil


@dataclass
class Spring:
    stiffness: float
    damping: float
    mass: float = 1.0
    tolerance: float = 0.001
    value: float = 0.0
    target: float = 0.0
    velocity: float = 0.0

    def snap(self, value):
        self.value = self.target = value
        self.velocity = 0.0

    @property
    def settled(self):
        return self.value == self.target and self.velocity == 0.0

    def advance(self, seconds):
        if self.settled or seconds <= 0:
            return
        # Substeps keep retargeting stable across late Windows timer deliveries.
        steps = max(1, ceil(seconds * 240))
        dt = seconds / steps
        for _ in range(steps):
            force = self.stiffness * (self.target - self.value) - self.damping * self.velocity
            self.velocity += dt * force / self.mass
            self.value += dt * self.velocity
        if (
            abs(self.value - self.target) < self.tolerance
            and abs(self.velocity) < 12 * self.tolerance
        ):
            self.snap(self.target)
