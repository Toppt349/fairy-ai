"""The twenty 3D pictures the Dynamic Island can show while Fairy thinks; the user picks one.

Points are turned in space with plain arithmetic, sorted far to near and drawn with QPainter: no 3D library, no
picture files, no graphics card. `t` is time in seconds and the same `t` always draws the same picture, as in
`loader25d`, whose three blocks stay as one more choice. Each drawing gets the painter with its origin in the middle,
`R` (the unit length in pixels) and the two theme colours as (red, green, blue).
"""

from functools import lru_cache
from math import cos, pi, sin, sqrt

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)

from . import loader25d

TAU = 2 * pi
GOLDEN = 2.39996  # Radians between neighbours that spread points evenly
WHITE, NIGHT = (255, 255, 255), (8, 14, 60)
LIGHT, SECOND = (-0.45, -0.62, 0.64), (0.75, 0.35, 0.45)  # Where the two lamps stand
ROUND, FLAT = Qt.PenCapStyle.RoundCap, Qt.PenCapStyle.FlatCap


def mix(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def ink(tone, alpha=1.0) -> QColor:
    r, g, b = (max(0, min(255, round(v))) for v in tone)
    return QColor(r, g, b, max(0, min(255, round(255 * alpha))))


def pen(tone, width, alpha=1.0, cap=ROUND) -> QPen:
    return QPen(ink(tone, alpha), width, Qt.PenStyle.SolidLine, cap, Qt.PenJoinStyle.RoundJoin)


def spin(p, ax, ay, az=0.0):
    x, y, z = p
    y, z = y * cos(ax) - z * sin(ax), y * sin(ax) + z * cos(ax)
    x, z = x * cos(ay) + z * sin(ay), -x * sin(ay) + z * cos(ay)
    return x * cos(az) - y * sin(az), x * sin(az) + y * cos(az), z


def smooth(k):
    k = max(0.0, min(1.0, k))
    return k * k * (3 - 2 * k)


@lru_cache(maxsize=512)
def chance(i):
    """The same "random" number, 0 to 1, for the same whole number."""
    return (sin(i * 127.1 + 3.7) * 43758.5453) % 1.0


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def fill(p, brush):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(brush)


def disc(p, x, y, r, brush):
    fill(p, brush)
    r = max(0.35, r)
    p.drawEllipse(QPointF(x, y), r, r)


def glow(p, x, y, r, tone, alpha):
    light = QRadialGradient(x, y, r)
    light.setColorAt(0, ink(tone, alpha))
    light.setColorAt(1, ink(tone, 0))
    disc(p, x, y, r, light)


def ball(p, x, y, r, tone):
    light = QRadialGradient(QPointF(x, y), r, QPointF(x - r * 0.35, y - r * 0.4))
    light.setColorAt(0, ink(mix(tone, WHITE, 0.85)))
    light.setColorAt(0.35, ink(tone))
    light.setColorAt(1, ink(mix(tone, NIGHT, 0.72)))
    disc(p, x, y, r, light)


def line(p, R, a, b):
    p.drawLine(QPointF(a[0] * R, a[1] * R), QPointF(b[0] * R, b[1] * R))


def shape(R, points):
    return QPolygonF([QPointF(q[0] * R, q[1] * R) for q in points])


def spark(p, x, y, r, tone, alpha):
    fill(p, ink(tone, alpha))
    star = []
    for i in range(8):
        a, reach = i * pi / 4 - pi / 2, r * 0.24 if i % 2 else r
        star.append(QPointF(x + cos(a) * reach, y + sin(a) * reach))
    p.drawPolygon(QPolygonF(star))


def in_depth(items):
    """Run (depth, drawing) pairs, the far ones first."""
    for _, draw in sorted(items, key=lambda item: item[0]):
        draw()


def solid(p, R, faces, violet, edge=0.3):
    """Flat faces of a closed body: (corners, a point inside, colour, extra light)."""
    seen = []
    for corners, heart, tone, extra in faces:
        a, b, c = corners[:3]
        u, w = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
        n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
        long = sqrt(dot(n, n)) or 1.0
        middle = [sum(q[k] for q in corners) / len(corners) for k in range(3)]
        side = -1 if dot(n, [middle[k] - heart[k] for k in range(3)]) < 0 else 1
        n = [v * side / long for v in n]
        if n[2] > -0.02:
            seen.append((middle[2], corners, n, tone, extra))
    for _, corners, n, tone, extra in sorted(seen, key=lambda face: face[0]):
        first, second = max(0.0, dot(n, LIGHT)), max(0.0, dot(n, SECOND))
        color = mix(mix(NIGHT, tone, 0.16 + first * 1.05), violet, second * 0.45)
        color = mix(color, WHITE, min(1.0, max(0.0, first - 0.62) * 1.2 + extra))
        p.setBrush(ink(color))
        p.setPen(pen(mix(color, WHITE, 0.5), 0.4, edge) if edge else pen(color, 0.7))
        p.drawPolygon(shape(R, corners))


def cord(p, R, points, tone, thick, light):
    """A round cord: the far half first, and in each half the dark edges under all of the light."""
    deep = max(max(abs(q[2]) for q in points), 0.01)
    last = len(points) - 1
    bits = [
        ((a[2] + b[2]) / 2, a, b, (i + 1) / last)
        for i, (a, b) in enumerate(zip(points, points[1:]))
    ]
    bits.sort(key=lambda bit: bit[0])
    for front in (False, True):
        for edge in (True, False):
            for z, a, b, at in bits:
                if (z > 0) is not front:
                    continue
                near, base = (z / deep + 1) / 2, tone(at)
                wide = R * thick * (0.65 + 0.55 * near)
                if edge:
                    p.setPen(pen(mix(base, NIGHT, 0.78 - 0.3 * near), max(1.4, wide * 1.3)))
                    line(p, R, a, b)
                else:
                    p.setPen(
                        pen(
                            mix(mix(base, NIGHT, 0.58 - 0.52 * near), WHITE, light(at)),
                            max(0.9, wide * 0.8),
                        )
                    )
                    up = wide * 0.12
                    p.drawLine(QPointF(a[0] * R, a[1] * R - up), QPointF(b[0] * R, b[1] * R - up))


# ---- Stars and space ----


def saturn(p, R, t, A, V):
    lean = 1.18 + 0.1 * sin(t * 0.8)
    count = 40

    def half(front):
        for r, tone, wide in ((0.78, A, 0.1), (0.95, V, 0.09), (1.13, mix(A, V, 0.4), 0.06)):
            for i in range(count):
                a = i / count * TAU
                q = spin((cos(a) * r, sin(a) * r, 0), lean, 0, -0.38)
                if (q[2] > 0) is not front:
                    continue
                b = a + TAU / count * 1.15
                run = max(0.0, cos(a - t * 2.2 + r * 2)) ** 5
                color = mix(mix(tone, NIGHT, 0.12 if front else 0.5), WHITE, run * 0.75)
                p.setPen(pen(color, max(1.0, R * wide), cap=FLAT))
                line(p, R, q, spin((cos(b) * r, sin(b) * r, 0), lean, 0, -0.38))

    half(False)
    glow(p, 0, 0, R * 0.85, A, 0.3)
    ball(p, 0, 0, R * 0.5, mix(A, (40, 120, 255), 0.35))
    half(True)


def atom(p, R, t, A, V):
    def core():
        glow(p, 0, 0, R * 0.6, V, 0.5)
        ball(p, 0, 0, R * (0.23 + 0.02 * sin(t * 4)), V)

    def ring(a, b):
        p.setPen(pen(mix(A, NIGHT, 0.62 - 0.3 * a[2]), max(0.7, R * 0.028)))
        line(p, R, a, b)

    def tail(q, k, first):
        if first:
            ball(p, q[0] * R, q[1] * R, R * 0.125 * (1 + 0.25 * q[2]), A)
        else:
            disc(
                p,
                q[0] * R,
                q[1] * R,
                R * 0.1 * k * (1 + 0.25 * q[2]),
                ink(mix(A, WHITE, k * 0.5), k * 0.55),
            )

    items = [(0, core)]
    for k in range(3):
        turned = k * pi / 3 + t * 0.3
        path = [spin((cos(i / 28 * TAU), sin(i / 28 * TAU), 0), 1.22, 0, turned) for i in range(29)]
        items += [(a[2], lambda a=a, b=b: ring(a, b)) for a, b in zip(path, path[1:])]
        head = t * (2.4 + k * 0.35) + k * 2.1
        for i in range(8, -1, -1):
            a = head - i * 0.11
            q = spin((cos(a), sin(a), 0), 1.22, 0, turned)
            items.append((q[2] + 0.01, lambda q=q, k=1 - i / 9, first=i == 0: tail(q, k, first)))
    in_depth(items)


def galaxy(p, R, t, A, V):
    count = 80 if R < 20 else 170
    stars = []
    for i in range(count):
        r = 0.12 + 1.05 * sqrt((i + 0.5) / count)
        a = i % 2 * pi + r * 3.6 - t * 1.1 + (chance(i) - 0.5) * (0.9 - 0.45 * r)
        flat = (chance(i + 200) - 0.5) * 0.16 * (1.2 - r)
        stars.append((spin((cos(a) * r, sin(a) * r, flat), 1.02, 0, -0.3), r, chance(i + 40)))
    glow(p, 0, 0, R * 0.95, V, 0.22)
    for (x, y, z), r, k in sorted(stars, key=lambda star: star[0][2]):
        near = (z + 1.1) / 2.2
        tone = mix(mix(WHITE, A, min(1.0, r * 1.6)), V, max(0.0, r - 0.55) * 1.5)
        disc(p, x * R, y * R, R * (0.03 + 0.032 * near * (0.5 + k)), ink(tone, 0.35 + 0.65 * near))
    glow(p, 0, 0, R * 0.42, WHITE, 0.95)


def eclipse(p, R, t, A, V):
    sun, count = t * 1.35, 60 if R < 20 else 120
    glow(p, cos(sun) * R * 0.35, sin(sun) * R * 0.35, R * 1.12, A, 0.5)
    for i in range(count):
        a = i / count * TAU
        k = (0.5 + 0.5 * cos(a - sun)) ** 3
        wide = R * (0.03 + 0.19 * k)
        r = R * 0.78 + wide / 2
        b = a + TAU / count * 1.3
        p.setPen(pen(mix(mix(V, A, k), WHITE, k * k * 0.8), max(0.8, wide), 0.3 + 0.7 * k, FLAT))
        p.drawLine(QPointF(cos(a) * r, sin(a) * r), QPointF(cos(b) * r, sin(b) * r))
    moon = QRadialGradient(
        QPointF(0, 0), R * 0.8, QPointF(cos(sun) * R * 0.62, sin(sun) * R * 0.62)
    )
    moon.setColorAt(0, ink((52, 92, 190)))
    moon.setColorAt(0.45, ink((14, 22, 74)))
    moon.setColorAt(1, ink((2, 4, 18)))
    disc(p, 0, 0, R * 0.79, moon)


# ---- Fairy magic ----


def bezier(a, b, c, d, k):
    m = 1 - k
    return tuple(
        m**3 * a[i] + 3 * m * m * k * b[i] + 3 * m * k * k * c[i] + k**3 * d[i] for i in (0, 1)
    )


WINGS = (  # Two curves each: out to the tip, and back
    ((0, 0.05), (0.35, -1.15), (1.35, -1.3), (1.18, -0.42), (1.05, 0.1), (0.4, 0.2), (0, 0.08)),
    ((0, 0.1), (0.5, 0.1), (1.0, 0.3), (0.82, 0.78), (0.62, 1.15), (0.15, 0.7), (0, 0.16)),
)


def wings(p, R, t, A, V):
    flap = 0.18 + 0.95 * (0.5 + 0.5 * sin(t * 5))
    lift = sin(t * 5 - 0.8) * 0.05
    parts = []
    for side in (-1, 1):

        def put(q, side=side):
            return spin((side * q[0] * cos(flap), q[1] + lift, q[0] * sin(flap)), -0.12, 0.32)

        for curve, tone in zip(WINGS, (A, V)):
            out = [bezier(*curve[:4], i / 9) for i in range(10)]
            back = [bezier(*curve[3:], i / 9) for i in range(1, 10)]
            veins = [put(bezier(*curve[:4], k)) for k in (0.3, 0.55, 0.8)]
            parts.append(
                (
                    put((0.8, 0))[2],
                    [put(q) for q in out + back],
                    put((0, 0.1)),
                    put(curve[3]),
                    veins,
                    tone,
                )
            )
    for _, edge, root, tip, veins, tone in sorted(parts, key=lambda part: part[0]):
        skin = QLinearGradient(root[0] * R, root[1] * R, tip[0] * R, tip[1] * R)
        skin.setColorAt(0, ink(WHITE, 0.75))
        skin.setColorAt(0.35, ink(tone, 0.6))
        skin.setColorAt(1, ink(mix(tone, (60, 70, 230), 0.35), 0.72))
        p.setBrush(skin)
        p.setPen(pen(mix(tone, WHITE, 0.55), max(0.7, R * 0.028), 0.95))
        p.drawPolygon(shape(R, edge))
        p.setPen(pen(WHITE, max(0.4, R * 0.014), 0.35))
        for vein in veins:
            line(p, R, root, vein)
    glow(p, 0, (0.1 + lift) * R, R * 0.34, WHITE, 0.9)


def dust(p, R, t, A, V):
    small = R < 20
    count = 16 if small else 34

    def at(s):
        return 1.18 * sin(s * 1.5), 0.62 * sin(s * 3 + 0.5), cos(s * 1.5)

    items = []
    for i in range(count, 0, -1):
        born = int(t * count / 1.7) - i
        s = born * 1.7 / count
        life = (t - s) / 1.75
        if life > 1:
            continue
        x, y, z = at(s)
        x += (chance(born % 256) - 0.5) * 0.5 * life
        y += (chance((born + 77) % 256) - 0.4) * 0.55 * life
        size = (
            R
            * (0.34 if small else 0.2)
            * (1 - life * 0.6)
            * (0.8 + 0.3 * z)
            * (0.6 + 0.6 * chance(born % 256 + 5))
        )
        tone = mix(mix(WHITE, A, min(1.0, life * 2.4)), V, max(0.0, life - 0.4) * 1.6)
        alpha = min(1.0, (1 - life) * 1.5) * (0.55 + 0.45 * sin(t * 11 + born * 2.3))
        items.append(
            (
                z,
                lambda x=x, y=y, size=size, tone=tone, a=alpha: spark(
                    p, x * R, y * R, size, tone, a
                ),
            )
        )
    x, y, z = at(t)

    def head():
        glow(p, x * R, y * R, R * 0.4, A, 0.8)
        spark(p, x * R, y * R, R * ((0.42 if small else 0.3) + 0.05 * sin(t * 9)), WHITE, 1)
        disc(p, x * R, y * R, R * 0.085, ink(WHITE))

    in_depth([*items, (z + 0.05, head)])


def seer(p, R, t, A, V):
    r = R * 0.95
    glass = QRadialGradient(0, 0, r)
    glass.setColorAt(0.1, ink((28, 40, 130)))
    glass.setColorAt(0.7, ink((10, 16, 62)))
    glass.setColorAt(1, ink((58, 104, 190)))
    disc(p, 0, 0, r, glass)
    p.save()
    inside = QPainterPath()
    inside.addEllipse(QPointF(0, 0), r * 0.97, r * 0.97)
    p.setClipPath(inside, Qt.ClipOperation.IntersectClip)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
    glow(p, sin(t) * R * 0.3, cos(t * 0.8) * R * 0.25, R * 0.75, V, 0.5)
    glow(p, -sin(t * 0.9) * R * 0.35, -cos(t) * R * 0.25, R * 0.6, A, 0.5)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
    count = 40 if R < 20 else 64
    turns = [i / count * TAU for i in range(count + 1)]
    loop = [
        spin((0.66 * cos(a), 0.3 * sin(a * 2 + t * 1.6), 0.66 * sin(a)), 0.35, t * 0.9)
        for a in turns
    ]
    lit = (t * 0.5) % 1
    cord(
        p,
        R,
        loop,
        lambda at: mix(A, V, 0.5 + 0.5 * cos(at * TAU)),
        0.13,
        lambda at: 0.35 + 0.4 * max(0.0, cos((at - lit) * TAU)),
    )
    for i in range(5 if R < 20 else 11):
        x, y, _ = spin([(chance(i + k) - 0.5) * 1.4 for k in (0, 9, 18)], 0.2, t * 0.5)
        spark(
            p,
            x * R,
            y * R,
            R * (0.12 if R < 20 else 0.09),
            WHITE,
            0.35 + 0.65 * max(0.0, sin(t * 4 + i * 2)),
        )
    p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(pen(mix(A, WHITE, 0.4), max(0.7, R * 0.025), 0.85))
    p.drawEllipse(QPointF(0, 0), r, r)
    shine(p, -r * 0.42, -r * 0.52, r * 0.24, r * 0.11, 0.75)


def shine(p, x, y, wide, high, alpha):
    p.save()
    p.translate(x, y)
    p.rotate(-38)
    fill(p, ink(WHITE, alpha))
    p.drawEllipse(QPointF(0, 0), wide, high)
    p.restore()


def lotus(p, R, t, A, V):
    opened = 0.5 - 0.5 * cos(t * 1.3)
    leaves = []
    for count, long, start, off, tone in ((7, 1.12, 0.3, 0, V), (6, 0.86, 0.1, 0.45, A)):
        for i in range(count):
            a = i / count * TAU + off + t * 0.25
            edges = ([], [])
            for step in range(7):
                k = step / 6
                wide = sin(pi * k**0.8) * 0.36 * long
                lean = (start + opened * 0.95) * (0.55 + 0.45 * k)
                r, y = k * long * sin(lean), -k * long * cos(lean) + 0.45
                for side, edge in zip((-1, 1), edges):
                    q = (cos(a) * r - sin(a) * wide * side, y, sin(a) * r + cos(a) * wide * side)
                    edge.append(spin(q, -0.5, 0))
            leaf = edges[0] + edges[1][::-1]
            depth = sum(q[2] for q in leaf) / len(leaf)
            leaves.append(
                (depth + (0.12 if tone == A else 0), leaf, edges[0][0], edges[0][-1], tone)
            )
    lamp = False
    for z, leaf, base, tip, tone in sorted(leaves, key=lambda item: item[0]):
        if z > 0.1 and not lamp:
            glow(p, 0, R * 0.12, R * (0.35 + 0.35 * opened), WHITE, 0.4 + 0.55 * opened)
            lamp = True
        near = max(0.0, min(1.0, (z + 1) / 2))
        skin = QLinearGradient(base[0] * R, base[1] * R, tip[0] * R, tip[1] * R)
        skin.setColorAt(0, ink(mix(tone, NIGHT, 0.72), 0.93))
        skin.setColorAt(1, ink(mix(mix(tone, WHITE, 0.35), NIGHT, 0.5 * (1 - near)), 0.93))
        p.setBrush(skin)
        p.setPen(pen(WHITE, max(0.4, R * 0.012), 0.3 * near))
        p.drawPolygon(shape(R, leaf))


# ---- Solids ----


CORNERS = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
SIDES = ((0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5))


def tesseract(p, R, t, A, V):
    inner, bars = 0.3 + 0.1 * sin(t * 2), []
    ax, ay = 0.5 + 0.15 * sin(t * 0.7), t * 0.85
    outside, inside = ([spin([v * h for v in c], ax, ay) for c in CORNERS] for h in (0.64, inner))
    for i in range(8):
        for bit in (1, 2, 4):
            if not i & bit:
                bars.append((outside[i], outside[i | bit], A, 0.085))
                bars.append((inside[i], inside[i | bit], V, 0.075))
        bars.append((outside[i], inside[i], mix(A, V, 0.5), 0.035))
    glow(p, 0, 0, R * 0.7, V, 0.35)
    for a, b, tone, wide in sorted(bars, key=lambda bar: bar[0][2] + bar[1][2]):
        near = ((a[2] + b[2]) / 2 + 1) / 2
        color = mix(mix(tone, NIGHT, 0.7 * (1 - near)), WHITE, 0.3 * near**2)
        p.setPen(pen(color, max(0.8, R * wide * (0.6 + 0.6 * near))))
        line(p, R, a, b)


def puzzle(p, R, t, A, V):
    step = int(t / 0.95)
    turned = smooth((t / 0.95 - step) * 1.35) * pi / 2
    axis, side = step % 3, 1 if step % 2 else -1
    i, j = ((1, 2), (2, 0), (0, 1))[axis]
    faces = []
    for cell in CORNERS:
        corners = []
        for c in CORNERS:
            q = [cell[k] * 0.35 + c[k] * 0.32 for k in range(3)]
            if cell[axis] == side:
                q[i], q[j] = (
                    q[i] * cos(turned) - q[j] * sin(turned),
                    q[i] * sin(turned) + q[j] * cos(turned),
                )
            corners.append(spin(q, 0.55, t * 0.35 + 0.7))
        heart = [sum(q[k] for q in corners) / 8 for k in range(3)]
        tone = A if cell[0] * cell[1] * cell[2] > 0 else V
        faces += [([corners[k] for k in face], heart, tone, 0) for face in SIDES]
    solid(p, R, faces, V, 0.35)


def twenty_faces():
    f = (1 + sqrt(5)) / 2
    points = [q for a in (-1, 1) for b in (-f, f) for q in ((0, a, b), (a, b, 0), (b, 0, a))]
    points = [[v / sqrt(1 + f * f) for v in q] for q in points]
    near = [[sum((x - y) ** 2 for x, y in zip(a, b)) < 1.2 for b in points] for a in points]
    return [
        (points[i], points[j], points[k])
        for i in range(12)
        for j in range(i + 1, 12)
        for k in range(j + 1, 12)
        if near[i][j] and near[j][k] and near[i][k]
    ]


GEM = twenty_faces()


def gem(p, R, t, A, V):
    glow(p, 0, 0, R * 1.1, A, 0.18)
    faces = []
    for i, face in enumerate(GEM):
        flash = max(0.0, sin(t * 2.4 + chance(i) * TAU)) ** 8 * 0.8
        turned = [spin(q, 0.4 + t * 0.35, t * 0.8) for q in face]
        faces.append((turned, (0, 0, 0), A if i % 2 else V, flash))
    solid(p, R, faces, V, 0.45)


def donut(p, R, t, A, V):
    around, across = (16, 7) if R < 20 else (26, 10)
    ax, ay, az = 1.0 + 0.45 * sin(t * 0.9), 0.5 * sin(t * 0.7), t * 0.5
    grid = []
    for i in range(around):
        u = i / around * TAU
        row = []
        for j in range(across):
            v = j / across * TAU
            r = 0.7 + 0.33 * cos(v)
            row.append(spin((r * cos(u), r * sin(u), 0.33 * sin(v)), ax, ay, az))
        grid.append(row)
    faces = []
    for i in range(around):
        u = (i + 0.5) / around * TAU
        heart = spin((0.7 * cos(u), 0.7 * sin(u), 0), ax, ay, az)
        tone, flash = mix(A, V, 0.5 - 0.5 * cos(u)), max(0.0, cos(u - t * 2.4)) ** 14 * 0.7
        here, there = grid[i], grid[(i + 1) % around]
        for j in range(across):
            k = (j + 1) % across
            faces.append(((here[j], there[j], there[k], here[k]), heart, tone, flash))
    solid(p, R, faces, V, 0)


# ---- Lines and waves ----


def helix(p, R, t, A, V):
    count, big = (10, 1.35) if R < 20 else (13, 1.15)

    def rung(a, b):
        p.setPen(pen(mix(mix(A, V, 0.5), NIGHT, 0.45), max(0.7, R * 0.035)))
        line(p, R, a, b)

    def bead(q, tone):
        ball(
            p,
            q[0] * R,
            q[1] * R,
            R * (0.105 + 0.04 * q[2]) * big,
            mix(tone, NIGHT, 0.3 * (1 - q[2])),
        )

    items = []
    for i in range(count):
        x = (i / (count - 1) - 0.5) * 2.7
        a = x * 2.5 + t * 2
        one, two = (x, sin(a) * 0.62, cos(a)), (x, -sin(a) * 0.62, -cos(a))
        items.append((-2, lambda one=one, two=two: rung(one, two)))
        items += [(q[2], lambda q=q, tone=tone: bead(q, tone)) for q, tone in ((one, A), (two, V))]
    in_depth(items)


def coil(p, R, t, A, V):
    long = 0.78 + 0.3 * sin(t * 2.6)
    count, wide = 80 if R < 20 else 120, 0.6 / sqrt(long + 0.15)
    points = []
    for i in range(count + 1):
        k = i / count
        a = k * TAU * 5 + t * 0.8
        points.append(spin(((k - 0.5) * 2.35 * long, cos(a) * wide, sin(a) * 0.6), 0, 0.42, -0.12))
    run = (t * 0.5) % 1
    cord(
        p,
        R,
        points,
        lambda at: mix(A, V, at),
        0.15,
        lambda at: max(0.0, cos((at - run) * pi)) ** 60 * 0.9,
    )


def sheet(p, R, t, A, V):
    wide, deep = (9, 5) if R < 20 else (13, 8)
    for j in range(deep):
        z = (j / (deep - 1) - 0.5) * 1.9
        near = (z + 0.95) / 1.9
        for i in range(wide):
            x = (i / (wide - 1) - 0.5) * 2.6
            up = 0.5 * sin(x * 2.1 + t * 2.6) * cos(z * 1.6 - t * 1.3)
            qx, qy, _ = spin((x, -up * 0.8, z), -0.62, 0)
            far, k = 0.82 + 0.2 * near, up + 0.5
            tone = mix(mix(V, A, k), WHITE, max(0.0, k - 0.7) * 1.6)
            size = R * (0.04 + 0.05 * near) * (0.75 + 0.5 * k)
            disc(p, qx * R * far, qy * R * far, size, ink(tone, 0.35 + 0.65 * near))


def whirl(p, R, t, A, V):
    count = 60 if R < 20 else 120
    dots = []
    for i in range(count):
        k = ((i + 0.5) / count - t * 0.09) % 1
        r, a = 0.1 + 0.92 * k**1.35, i * GOLDEN + t * (3.1 - 1.4 * k)
        dots.append((spin((cos(a) * r, (1 - 2 * k) * 0.95, sin(a) * r), 0.36, 0, 0.1), k))
    for (x, y, z), k in sorted(dots, key=lambda item: item[0][2]):
        near = (z + 1) / 2
        tone = mix(mix(WHITE, A, min(1.0, k * 3)), V, max(0.0, k - 0.4) * 1.5)
        alpha = min(1.0, k * 7, (1 - k) * 7) * (0.3 + 0.7 * near)
        disc(p, x * R, y * R, R * (0.03 + 0.045 * near), ink(tone, alpha))


@lru_cache(maxsize=2)
def web(small):
    """Points spread over a ball, and which of them are joined."""
    count, reach = (11, 1.12) if small else (16, 0.92)
    points = []
    for i in range(count):
        y = 1 - 2 * (i + 0.5) / count
        points.append((cos(i * GOLDEN) * sqrt(1 - y * y), y, sin(i * GOLDEN) * sqrt(1 - y * y)))
    near = [
        (i, j)
        for i in range(count)
        for j in range(i + 1, count)
        if sqrt(sum((a - b) ** 2 for a, b in zip(points[i], points[j]))) < reach
    ]
    return points, near


def net(p, R, t, A, V):
    points, joined = web(R < 20)
    now = [spin(q, 0.3, t * 0.6) for q in points]

    def thread(i, j, near):
        a, b = now[i], now[j]
        p.setPen(pen(mix(A, NIGHT, 0.82 - 0.45 * near), max(0.6, R * 0.024)))
        line(p, R, a, b)
        if chance(i * 7 + j * 13) > 0.45:  # A thought on its way
            k = (t * 0.7 + chance(i * 31 + j)) % 1
            x, y, _ = mix(a, b, k)
            disc(p, x * R, y * R, R * 0.055, ink(WHITE, near * sin(pi * k)))

    def knot(i, q):
        fire, near = max(0.0, sin(t * 2.3 + i * 1.7)) ** 6, (q[2] + 1) / 2
        if fire > 0.2:
            glow(p, q[0] * R, q[1] * R, R * 0.3, A, fire * 0.7 * near)
        tone = mix(mix(A if i % 3 else V, NIGHT, 0.6 * (1 - near)), WHITE, fire * 0.6)
        ball(p, q[0] * R, q[1] * R, R * 0.1 * (0.65 + 0.5 * near + 0.3 * fire), tone)

    items = []
    for i, j in joined:
        z = (now[i][2] + now[j][2]) / 2
        items.append((z, lambda i=i, j=j, near=(z + 1) / 2: thread(i, j, near)))
    items += [(q[2] + 0.02, lambda i=i, q=q: knot(i, q)) for i, q in enumerate(now)]
    in_depth(items)


# ---- Waiting ----


def book(p, R, t, A, V):
    def view(x, y, z):
        x, y, z = spin((x, y, z), -0.86, 0)
        return x, y + 0.28, z

    def leaf(angle, tone, bend, alpha=1.0):
        far, close, x, y = [], [], 0.0, 0.0
        for i in range(8):
            far.append(view(x, y, -0.74))
            close.append(view(x, y, 0.74))
            a = angle + bend * (i / 7 - 0.5)
            x, y = x + cos(a) * 0.16, y - sin(a) * 0.16
        paper = QLinearGradient(far[0][0] * R, 0, (far[-1][0] or 0.01) * R, 0)
        paper.setColorAt(0, ink(mix(tone, NIGHT, 0.5), alpha))
        paper.setColorAt(0.35, ink(tone, alpha))
        paper.setColorAt(1, ink(mix(tone, WHITE, 0.3), alpha))
        p.setBrush(paper)
        p.setPen(pen(WHITE, max(0.5, R * 0.016), 0.5))
        p.drawPolygon(shape(R, far + close[::-1]))

    glow(p, 0, R * 0.1, R, A, 0.16)
    leaf(-0.1, mix(V, NIGHT, 0.45), 0)
    leaf(pi + 0.1, mix(A, NIGHT, 0.45), 0)
    leaf(0.07, mix(V, WHITE, 0.25), 0.25)
    leaf(pi - 0.07, mix(A, WHITE, 0.25), -0.25)
    for k in sorted(((t * 0.55 + i / 3) % 1 for i in range(3)), key=lambda k: -abs(k - 0.5)):
        a = smooth(k) * pi
        leaf(0.1 + a * 0.936, mix(V, A, smooth(k)), 0.9 * sin(a), 0.95)


def bounce(p, R, t, A, V):
    for i, tone in enumerate((A, mix(A, V, 0.5), V)):
        k = (t * 0.95 - i * 0.17) % 1
        high, hit = 4 * k * (1 - k), max(0.0, 1 - min(k, 1 - k) * 11)
        x, r, floor = (i - 1) * 0.86 * R, R * 0.31, R * 0.8
        p.save()
        p.translate(x, floor)
        p.scale(1, 0.26)
        glow(p, 0, 0, r * (1.5 - 0.5 * high), tone, 0.75 - 0.5 * high)
        p.restore()
        p.save()
        p.translate(x, floor - r * (1 - 0.3 * hit) - high * R * 1.12)
        p.scale(1 + 0.22 * hit, 1 - 0.3 * hit)
        ball(p, 0, 0, r, tone)
        shine(p, -r * 0.34, -r * 0.42, r * 0.2, r * 0.12, 0.8)
        p.restore()


def hourglass(p, R, t, A, V):
    k = t / 4 % 1
    run, flip = min(1.0, k / 0.78), smooth((k - 0.8) / 0.2) * 180
    w, h = 0.62 * R, 0.92 * R

    def wide(y):
        return 0.06 * R + (w * 0.9 - 0.06 * R) * sin(min(1.0, abs(y) / h) * pi / 2) ** 1.25

    def side(start, end):
        levels = [start + (end - start) * i / 12 for i in range(13)]
        return QPolygonF(
            [QPointF(-wide(y), y) for y in levels] + [QPointF(wide(y), y) for y in levels[::-1]]
        )

    def across(*stops):
        light = QLinearGradient(-w, 0, w, 0)
        for at, tone, alpha in stops:
            light.setColorAt(at, ink(tone, alpha))
        return light

    p.save()
    p.rotate(flip)
    p.setBrush(across((0, A, 0.34), (0.3, WHITE, 0.13), (0.7, V, 0.08), (1, V, 0.36)))
    p.setPen(pen(mix(A, WHITE, 0.35), max(0.8, R * 0.035), 0.8))
    p.drawPolygon(side(-h, h))
    sand = across((0, WHITE, 1), (0.35, A, 1), (1, mix(V, NIGHT, 0.3), 1))
    top, low = -h * 0.72 * sqrt(1 - run), h - h * 0.62 * sqrt(run)
    fill(p, sand)
    if run < 0.995:
        p.drawPolygon(side(top, 0))
        if not flip:
            p.drawRect(QRectF(-max(0.5, R * 0.025), 0, max(1.0, R * 0.05), low))
        fill(p, ink(mix(A, WHITE, 0.55)))
        p.drawEllipse(QPointF(0, top), wide(top), wide(top) * 0.24)
        fill(p, sand)
    if run > 0.02:
        level = low + R * 0.07
        p.drawPolygon(side(level, h))
        p.drawEllipse(QPointF(0, level), wide(level), R * 0.13 * sqrt(run) + 1)
    for y, tone in ((-h, A), (h, V)):
        p.setBrush(ink(mix(tone, NIGHT, 0.35)))
        p.setPen(pen(mix(tone, WHITE, 0.4), max(0.8, R * 0.035)))
        p.drawEllipse(QPointF(0, y), w * 1.08, w * 0.27)
    p.restore()


BLOCKS, DEFAULT = "blocks", "wings"
STILL = 2.3  # The moment shown without motion: wings spread, lotus open
SHAPES = {  # In the order the user sees them; each name is the text "shape_<key>"
    "wings": wings,
    "dust": dust,
    "seer": seer,
    "lotus": lotus,
    "saturn": saturn,
    "atom": atom,
    "galaxy": galaxy,
    "eclipse": eclipse,
    "tesseract": tesseract,
    "puzzle": puzzle,
    "gem": gem,
    "donut": donut,
    "helix": helix,
    "coil": coil,
    "sheet": sheet,
    "whirl": whirl,
    "net": net,
    "book": book,
    "bounce": bounce,
    "hourglass": hourglass,
}
KEYS = (*SHAPES, BLOCKS)


def known(key: str) -> str:
    return key if key in KEYS else DEFAULT


def after(key: str) -> str:
    """The next choice, and the first again after the last."""
    return KEYS[(KEYS.index(known(key)) + 1) % len(KEYS)]


def paint(painter: QPainter, rect: QRectF, t: float, colors, key: str) -> None:
    """The chosen picture in the middle of `rect`; the three blocks fill their own 44 by 30 box."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(rect.center())
    size = rect.height() / 30
    if known(key) == BLOCKS:
        painter.scale(size, size)
        loader25d.paint_thinking(painter, QRectF(-22, -15, 44, 30), t, colors)
    else:
        tones = (QColor(value).getRgb()[:3] for value in (colors.accent, colors.violet))
        SHAPES[known(key)](painter, 12.2 * size, t, *tones)
    painter.restore()
