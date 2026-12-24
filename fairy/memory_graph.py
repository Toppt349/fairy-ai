"""How the memories connect, and where each one sits in the model brain.

Pure maths, no Qt: `links` finds which memories are related (shared words, the same category, saved close in
time) and `place` gives each memory a fixed point inside a brain-shaped space so the picture is the same every
time the page opens. The 3D view (`brain_view.py`) only draws what is computed here.
"""

import math
import re
import zlib
from dataclasses import dataclass

from .memory import grams

# Where each category lives in the brain. x: left (-) to right (+), y: down (-) to up (+), z: back (-) to front (+).
ANCHORS = {
    "goals": (0.0, 0.55, 0.85),
    "work": (-0.45, 0.35, 0.8),
    "projects": (0.45, 0.35, 0.8),
    "tech": (0.0, 0.85, -0.1),
    "profile": (0.0, 0.6, 0.2),
    "likes": (-0.9, -0.25, 0.15),
    "people": (0.9, -0.25, 0.15),
    "events": (0.0, 0.25, -0.9),
    "feelings": (0.0, -0.3, 0.35),
    "habits": (-0.35, -0.65, -0.75),
    "health": (0.4, -0.5, -0.45),
    "style": (-0.6, 0.1, 0.6),
    "other": (0.0, 0.0, 0.0),
}
HEMISPHERE = (0.22, 0.0, 0.0)  # Centre offset of each half of the brain
RADII = (0.4, 0.5, 0.78)  # Half width, half height, half length of one half
LATIN = re.compile(r"[A-Za-z][A-Za-z0-9+#.]{2,}|\d{2,}")
MAX_PER_NODE = 3
MIN_WEIGHT = 0.2


@dataclass(frozen=True)
class Link:
    a: int
    b: int
    weight: float


def unit(x: float, y: float, z: float) -> tuple[float, float, float]:
    length = math.sqrt(x * x + y * y + z * z) or 1.0
    return x / length, y / length, z / length


def noise(key: str, salt: str) -> float:
    """A stable number in -1..1 from a text, so a memory always lands in the same place."""
    return (zlib.crc32((salt + key).encode("utf-8")) % 20001) / 10000 - 1


def surface(direction, depth: float = 1.0, side: float | None = None):
    """The point on the brain's surface (shrunk towards the middle by `depth`) in a direction."""
    x, y, z = unit(*direction)
    side = (1.0 if x >= 0 else -1.0) if side is None else side
    # Gentle folds, like the ridges of a brain, so the shape is not a plain egg.
    fold = 1 + 0.045 * math.sin(9 * y + 3 * z) * math.cos(7 * x + 2 * z)
    return (
        side * HEMISPHERE[0] + RADII[0] * x * fold * depth,
        RADII[1] * y * fold * depth,
        RADII[2] * z * fold * depth,
    )


def place(item) -> tuple[float, float, float]:
    """A fixed place for a memory: near its category's part of the brain, spread out by its text."""
    ax, ay, az = ANCHORS.get(item.category, ANCHORS["other"])
    key = f"{item.id}:{item.text}"
    spread = 0.55 if item.category != "other" else 1.6
    direction = (
        ax + spread * noise(key, "x"),
        ay + spread * noise(key, "y"),
        az + spread * noise(key, "z"),
    )
    if item.category == "other":
        direction = (noise(key, "x"), noise(key, "y"), noise(key, "z"))
    depth = 0.72 + 0.26 * (0.5 + 0.5 * noise(key, "d"))
    return surface(direction, depth)


def words(text: str) -> set[str]:
    return {w.casefold() for w in LATIN.findall(text)}


def similarity(a, b) -> float:
    """0..1: how related two memories are."""
    ga, gb = grams(a.text), grams(b.text)
    overlap = len(ga & gb) / len(ga | gb) if ga | gb else 0.0
    value = overlap
    if words(a.text) & words(b.text):
        value += 0.3
    if a.category == b.category and a.category != "other":
        value += 0.1
    if abs(a.at - b.at) < 86400:
        value += 0.05
    return min(1.0, value)


def links(items) -> list[Link]:
    """The strongest connections, at most three from each memory, none weaker than the minimum."""
    items = list(items)
    best: dict[int, list[tuple[float, int]]] = {item.id: [] for item in items}
    for i, a in enumerate(items):
        for b in items[i + 1 :]:
            weight = similarity(a, b)
            if weight >= MIN_WEIGHT:
                best[a.id].append((weight, b.id))
                best[b.id].append((weight, a.id))
    chosen: dict[tuple[int, int], float] = {}
    for node, rows in best.items():
        for weight, other in sorted(rows, reverse=True)[:MAX_PER_NODE]:
            chosen[(min(node, other), max(node, other))] = weight
    return [Link(a, b, w) for (a, b), w in sorted(chosen.items())]


def neighbours(found: list[Link], node: int) -> set[int]:
    return {link.b if link.a == node else link.a for link in found if node in (link.a, link.b)}


def brain_points(count: int = 520) -> list[tuple[float, float, float]]:
    """Dots that outline the brain (two halves, a cerebellum and a stem) for the picture's shell."""
    points = []
    golden = math.pi * (3 - math.sqrt(5))
    half = count // 2
    for side in (-1, 1):
        for i in range(half):
            y = 1 - 2 * (i + 0.5) / half
            ring = math.sqrt(max(0.0, 1 - y * y))
            angle = i * golden
            x, z = math.cos(angle) * ring, math.sin(angle) * ring
            if (
                side * x >= -0.25
            ):  # The outer part of each half; the middle is the fissure between them
                points.append(surface((x, y, z), side=side))
    for i in range(70):  # Cerebellum: a small flattened ball behind and below
        y = 1 - 2 * (i + 0.5) / 70
        ring = math.sqrt(max(0.0, 1 - y * y))
        angle = i * golden
        points.append(
            (0.26 * math.cos(angle) * ring, -0.4 + 0.14 * y, -0.52 + 0.2 * math.sin(angle) * ring)
        )
    for i in range(14):  # Brain stem
        points.append((0.02 * math.cos(i), -0.62 - 0.012 * i * 3, -0.2 + 0.015 * math.sin(i)))
    return points


def brain_wire(
    rings: int = 7, meridians: int = 10, steps: int = 30
) -> list[list[tuple[float, float, float]]]:
    """Lines over the brain's surface (like a globe's grid), cut where they would cross the middle gap."""
    lines = []
    for side in (-1, 1):
        for r in range(rings):
            y = -0.78 + 1.56 * r / (rings - 1)
            ring = math.sqrt(1 - y * y)
            run = []
            for i in range(steps + 1):
                angle = 2 * math.pi * i / steps
                x, z = math.cos(angle) * ring, math.sin(angle) * ring
                if side * x >= -0.3:
                    run.append(surface((x, y, z), side=side))
                elif len(run) > 1:
                    lines.append(run)
                    run = []
                else:
                    run = []
            if len(run) > 1:
                lines.append(run)
        for m in range(meridians):
            angle = math.pi * m / meridians
            run = []
            for i in range(steps + 1):
                lat = -math.pi / 2 + math.pi * i / steps
                x = math.cos(lat) * math.cos(angle)
                y = math.sin(lat)
                z = math.cos(lat) * math.sin(angle)
                if side * x >= -0.3:
                    run.append(surface((x, y, z), side=side))
                elif len(run) > 1:
                    lines.append(run)
                    run = []
                else:
                    run = []
            if len(run) > 1:
                lines.append(run)
    return lines
