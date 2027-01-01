"""Finds a game board in a picture of the screen and reads who stands on which square. Only arithmetic on pixels, no model.

A square is empty when its middle has the colour of its own corners. Whose piece it is comes from its colour, learned
from the start of the game, where the own pieces are the ones at the bottom.
"""

from dataclasses import dataclass

import numpy as np

INK = 28  # How far a pixel must be from the colour of its square, of 255, to belong to a piece
ROCHESS_INK = 12  # Cream on pale blue differs by only 20-26. Web boards can have texture this strong.
OTHER = 45  # How far a corner of a square must be from the colour of such squares to be something else
HIDDEN = 2  # What a square counts as when something lies over a part of it


@dataclass(frozen=True)
class Grid:
    """size x size squares; left and top of the first one, and the side of one, in pixels of the picture."""

    left: float
    top: float
    cell: float
    size: int

    def middle(self, square):
        row, col = divmod(square, self.size)
        return round(self.left + (col + 0.5) * self.cell), round(self.top + (row + 0.5) * self.cell)


def _by(pixels):
    """How many pixels to take as one while looking for the board."""
    width = pixels.shape[1]
    return 1 if width < 700 else max(2, round(width / 640))


def _shrink(pixels, by):
    height, width = pixels.shape[0] // by * by, pixels.shape[1] // by * by
    return pixels[:height, :width].reshape(height // by, by, width // by, by, -1).mean(axis=(1, 3))


def _span(line, at):
    """The run of True values around this place."""
    first = last = at
    while first > 0 and line[first - 1]:
        first -= 1
    while last < len(line) - 1 and line[last + 1]:
        last += 1
    return first, last


def _lines_fit(edges, start, cell, count):
    """The start and side for which `count` lines, one side apart, lie best on the edges."""
    best = (-1.0, start, cell)
    strong = np.maximum(edges, np.maximum(np.roll(edges, 1), np.roll(edges, -1)))
    ks = np.arange(1, count + 1)
    for side in np.arange(cell * 0.95, cell * 1.05, 0.12):
        starts = np.arange(start - cell * 0.4, start + cell * 0.4, 0.5)
        at = np.rint(starts[:, None] + ks * side).astype(int)
        at = np.clip(at, 0, len(edges) - 1)
        # The weakest line counts too: one strong edge of the page must not decide
        score = strong[at].mean(axis=1) + strong[at].min(axis=1) + 0.2 * edges[at].mean(axis=1)
        n = int(score.argmax())
        best = max(best, (float(score[n]), float(starts[n]), float(side)))
    return best


def checkered(pixels):
    """The 8 x 8 board whose squares take turns light and dark, or None."""
    by = _by(pixels)
    small = _shrink(pixels.astype(np.float32), by)
    height, width, _ = small.shape
    signs = [1, -1] * 4
    found = []
    for cell in range(max(6, 22 // by), min(height, width) // 8 + 1):
        reach = 7 * cell
        rows = sum(s * small[k * cell: height - reach + k * cell] for k, s in enumerate(signs))
        both = sum(s * rows[:, k * cell: width - reach + k * cell] for k, s in enumerate(signs))
        contrast = np.abs(both).sum(axis=2) / 64
        at = int(contrast.argmax())
        found.append((float(contrast.flat[at]) * (1 + cell / 400), cell, at, contrast))
        if len(found) > 6:
            found.remove(min(found, key=lambda f: f[0]))
    # The best one first. Squares that the site marks can make a wrong size look better
    for score, cell, at, contrast in sorted(found, key=lambda f: -f[0]):
        if score >= 12 and (grid := _board(pixels, by, cell, at, contrast)):
            return grid
    return None


def _board(pixels, by, cell, at, contrast):
    """The board that lies about here, or None when it is something else."""
    y, x = divmod(at, contrast.shape[1])
    good = contrast > contrast[y, x] * 0.55
    left, right = _span(good[y], x)
    top, bottom = _span(good[:, x], y)
    left, top, cell = ((left + right + 1) / 2 - cell / 2) * by, ((top + bottom + 1) / 2 - cell / 2) * by, cell * by
    whole = pixels.astype(np.int16)

    def edges(axis, first, last):
        band = whole[max(0, first):last] if axis == 1 else whole[:, max(0, first):last]
        change = np.abs(np.diff(band, axis=axis)).max(axis=2)
        return np.minimum(change, 80).mean(axis=1 - axis)

    for _ in range(2):  # The first size may be so far off that the right one is beyond what one fit tries
        across, x0, wide = _lines_fit(edges(1, int(top), int(top + 8 * cell)), left - 1, cell, 7)
        down, y0, high = _lines_fit(edges(0, int(left), int(left + 8 * cell)), top - 1, cell, 7)
        if abs(wide - high) > cell * 0.04:
            return None
        left, top, cell = x0 + 1, y0 + 1, (wide + high) / 2
    side = cell
    grid = Grid(left, top, side, 8)
    share, better = _fits(pixels, grid), True
    while better:  # Empty rows look alike, so it may lie some rows and columns aside
        beside = [Grid(grid.left + dx * side, grid.top + dy * side, side, 8) for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0), (0, -2), (0, 2))]
        best, there = max(((_fits(pixels, g), g) for g in beside), key=lambda pair: pair[0])
        if better := best > share:
            share, grid = best, there
    return grid if _turns(pixels, grid) > 0.85 else None


def _fits(pixels, grid):
    """How well the board lies here. Its weakest row and column count too: the frame above it may have the colours, but no edges between squares."""
    if not (share := _turns(pixels, grid)):
        return 0.0
    weakest = []
    for picture, start, along in ((pixels, grid.left, grid.top), (pixels.swapaxes(0, 1), grid.top, grid.left)):
        lines = [round(start + k * grid.cell) for k in range(1, 8)]
        rows = [[round(along + (row + part) * grid.cell) for part in (0.1, 0.9)] for row in range(8)]
        change = [[np.abs(np.diff(picture[max(0, a) : b, x - 3 : x + 4], axis=1)).max(axis=(1, 2), initial=0).mean() for x in lines] for a, b in rows]
        middle = np.median(change, axis=1)
        weakest.append(middle.min() / max(1.0, np.median(middle)))
    return share + 0.2 * min(1.0, *map(float, weakest))


def _turns(pixels, grid):
    """How many of the squares, from 0 to 1, have two colours that take turns: not some other picture with a strong contrast."""
    if grid.left < -2 or grid.top < -2 or grid.left + 8 * grid.cell > pixels.shape[1] + 2 or grid.top + 8 * grid.cell > pixels.shape[0] + 2:
        return 0.0
    ground = np.array([_ground(pixels, grid, s) for s in range(64)])
    odd = np.array([(s // 8 + s % 8) % 2 for s in range(64)], bool)
    light, dark = np.median(ground[~odd], axis=0), np.median(ground[odd], axis=0)
    own = np.where(odd[:, None], dark, light)
    other = np.where(odd[:, None], light, dark)
    return float(np.mean(np.abs(ground - own).sum(axis=1) < np.abs(ground - other).sum(axis=1)))


def noughts(pixels):
    """The 3 x 3 board drawn with two lines each way or as nine boxes, or None."""
    whole = pixels.astype(np.int16)
    by = _by(pixels)

    def lines(axis):
        """Where the picture changes along this axis; the greatest of each by x by pixels, so that a thin line stays."""
        change = np.zeros(whole.shape[:2], bool)
        step = np.abs(np.diff(whole, axis=axis)).max(axis=2) > 10
        change[tuple(slice(0, n) for n in step.shape)] = step
        height, width = change.shape[0] // by * by, change.shape[1] // by * by
        small = change[:height, :width].reshape(height // by, by, width // by, by).any(axis=(1, 3))
        near = small.copy()
        for shift in (-2, -1, 1, 2):  # The gap between two boxes is a line of some width
            near |= np.roll(small, shift, axis=axis)
        return near

    upright, level = lines(1), lines(0)
    height, width = upright.shape
    down = np.vstack([np.zeros((1, width)), np.cumsum(upright, axis=0)]).astype(np.float32)
    along = np.hstack([np.zeros((height, 1)), np.cumsum(level, axis=1)]).astype(np.float32)
    best = (0.0,)
    for cell in range(max(12, 40 // by), min(height, width) // 3):
        reach = 3 * cell
        rows, cols = height - reach + 1, width - reach + 1
        tall = (down[reach:] - down[:-reach]) / reach  # Share of a line of three squares from here downwards
        wide = (along[:, reach:] - along[:, :-reach]) / reach
        inner = np.minimum(np.minimum(tall[:rows, cell:cell + cols], tall[:rows, 2 * cell:2 * cell + cols]),
                           np.minimum(wide[cell:cell + rows, :cols], wide[2 * cell:2 * cell + rows, :cols]))
        if inner.max() < 0.8:
            continue
        half = cell // 2
        busy = (tall[:rows, half:half + cols] + tall[:rows, cell + half:cell + half + cols]
                + wide[half:half + rows, :cols] + wide[cell + half:cell + half + rows, :cols]) / 4
        score = inner - 0.6 * busy
        # A longer table is no board: its lines go on beyond three squares
        for lines_of, sum_of, axis in ((upright, down, 0), (level, along, 1)):
            for side in (0, 1):
                if axis == 0:
                    y = np.arange(rows)[:, None] + (reach if side else -cell)
                    a, b = np.clip(y, 0, height), np.clip(y + cell, 0, height)
                    xs = np.arange(cols)[None, :]
                    on = np.minimum(*((sum_of[b, xs + k * cell] - sum_of[a, xs + k * cell]) / cell for k in (1, 2)))
                else:
                    x = np.arange(cols)[None, :] + (reach if side else -cell)
                    a, b = np.clip(x, 0, width), np.clip(x + cell, 0, width)
                    ys = np.arange(rows)[:, None]
                    on = np.minimum(*((sum_of[ys + k * cell, b] - sum_of[ys + k * cell, a]) / cell for k in (1, 2)))
                score = np.where(on > 0.75, 0, score)
        at = int(score.argmax())
        best = max(best, (float(score.flat[at]) + cell / 2000, cell, at, score))
    if best[0] < 0.8:  # Drawn boards and a real page give 0.86 to 1.03, a page with cards or a chess board 0.7 to 0.94
        return None
    _, cell, at, score = best
    # Several places next to each other are as good: the middle of them
    ys, xs = np.nonzero(score > score.flat[at] - 0.02)
    y, x = divmod(at, score.shape[1])
    close = (abs(ys - y) <= 5) & (abs(xs - x) <= 5)
    return Grid((xs[close].mean() + 0.5) * by, (ys[close].mean() + 0.5) * by, cell * by, 3)


def _patch(pixels, grid, square, x1, y1, x2, y2):
    row, col = divmod(square, grid.size)
    left, top = grid.left + col * grid.cell, grid.top + row * grid.cell
    return pixels[max(0, round(top + y1 * grid.cell)):max(1, round(top + y2 * grid.cell)),
                  max(0, round(left + x1 * grid.cell)):max(1, round(left + x2 * grid.cell))].reshape(-1, 3)


def _corners(pixels, grid, square):
    a, b = (0.06, 0.15) if grid.size == 8 else (0.12, 0.2)
    corners = [_patch(pixels, grid, square, *box) for box in ((a, a, b, b), (1 - b, a, 1 - a, b), (a, 1 - b, b, 1 - a), (1 - b, 1 - b, 1 - a, 1 - a))]
    return np.array([np.median(corner, axis=0) if len(corner) else (0, 0, 0) for corner in corners])


def _ground(pixels, grid, square):
    """The colour of the square itself: its four corners, where a piece does not reach. A letter in one is outvoted."""
    return np.median(_corners(pixels, grid, square), axis=0)


def _ink(pixels, grid, square, edge=0.2, threshold=INK):
    """(share of the middle that is not the colour of the square, the mean colour of that part)"""
    middle = _patch(pixels, grid, square, edge, edge, 1 - edge, 1 - edge)
    if not len(middle):
        return 0.0, np.zeros(3)
    inked = np.abs(middle - _ground(pixels, grid, square)).max(axis=1) > threshold
    return float(inked.mean()), middle[inked].mean(axis=0) if inked.any() else np.zeros(3)


def _blobs(ink):
    """The boxes (left, top, right, bottom) of what hangs together."""
    left, found = ink.copy(), []
    for y, x in zip(*np.nonzero(ink)):
        if not left[y, x]:
            continue
        left[y, x], edge, box = False, [(y, x)], [x, y, x, y]
        while edge:
            row, col = edge.pop()
            box = [min(box[0], col), min(box[1], row), max(box[2], col), max(box[3], row)]
            for r, c in ((row - 1, col), (row + 1, col), (row, col - 1), (row, col + 1)):
                if 0 <= r < left.shape[0] and 0 <= c < left.shape[1] and left[r, c]:
                    left[r, c] = False
                    edge.append((r, c))
        found.append(box)
    return found


def offered(before, after, cell):
    """The middles of four pictures of one size, in a row or a column, in a box that has just come up: the pieces a pawn
    may become. Or []."""
    by = max(1, int(cell // 14))
    old, new = (_shrink(np.asarray(image.convert("RGB"), np.float32), by) for image in (before, after))
    changed = np.abs(old - new).max(axis=2) > 24
    if not changed.any():
        return []
    shades = (new // 16).astype(int) @ np.array([256, 16, 1])
    ground = np.median(new[changed & (shades == np.bincount(shades[changed]).argmax())], axis=0)  # The box is mostly empty
    height, width, _ = new.shape
    ink = np.abs(np.asarray(after.convert("RGB"), np.float32)[:height * by, :width * by] - ground).max(axis=2) > INK
    ink = ink.reshape(height, by, width, by).any(axis=(1, 3))  # White pieces on white are only thin lines
    rows, cols = np.nonzero(changed & ~ink)
    top, left = rows.min(), cols.min()
    size, spots = cell / by, []
    for x1, y1, x2, y2 in _blobs(ink[top:rows.max() + 1, left:cols.max() + 1]):
        if max(x2 - x1, y2 - y1) + 1 < 1.6 * size and min(x2 - x1, y2 - y1) + 1 > 0.4 * size:  # A word is not that high
            spots.append(((x1 + x2 + 1) / 2 + left, (y1 + y2 + 1) / 2 + top))
    for along in (0, 1):
        for spot in spots:
            line = sorted((s for s in spots if abs(s[1 - along] - spot[1 - along]) < 0.3 * size), key=lambda s: s[along])
            gaps = [b[along] - a[along] for a, b in zip(line, line[1:])]
            if len(line) == 4 and max(gaps) - min(gaps) < 0.4 * size:
                return [(round(x * by), round(y * by)) for x, y in line]
    return []


class Reader:
    """Reads one board again and again."""

    def __init__(self, kind, image, *, roblox=False):
        self.threshold = ROCHESS_INK if roblox and kind == "chess" else INK
        pixels = np.asarray(image.convert("RGB"), np.float32)
        self.kind = kind
        self.grid = noughts(pixels) if kind == "xo" else checkered(pixels)
        self.sides = None  # The colour of the own pieces and of the others
        self.squares = None  # The colour of the two kinds of squares
        if self.grid and kind != "xo":
            self.learn(pixels)

    def learn(self, pixels):
        """The two colours, from pieces that stand apart at the top and at the bottom."""
        seen = [_ink(pixels, self.grid, s, threshold=self.threshold) for s in range(64)]
        groups = [[seen[s][1] for s in rows if seen[s][0] > 0.12] for rows in (range(48, 64), range(16))]
        if min(map(len, groups)) < 4 and not (groups := self.apart(seen)):
            return
        colours = [np.median(group, axis=0) for group in groups]
        if np.abs(colours[0] - colours[1]).max() > 40:
            self.sides = colours
        ground = np.array([_ground(pixels, self.grid, s) for s in range(64)])
        self.squares = [np.median(ground[[s for s in range(64) if (s // 8 + s % 8) % 2 == kind]], axis=0) for kind in (0, 1)]

    @staticmethod
    def apart(seen):
        """The colours of the own pieces and of the others late in a game, wherever they stand: the own ones are further down."""
        pieces = [(s // 8, colour) for s, (share, colour) in enumerate(seen) if share > 0.22]
        if len(pieces) < 2:
            return None
        colours = np.array([colour for _, colour in pieces])
        far = np.abs(colours[:, None] - colours[None]).sum(axis=2)
        one, two = np.unravel_index(far.argmax(), far.shape)
        first = far[one] <= far[two]
        rows = np.array([row for row, _ in pieces])
        groups = [colours[first], colours[~first]] if rows[first].mean() >= rows[~first].mean() else [colours[~first], colours[first]]
        return groups if all(map(len, groups)) else None

    def hidden(self, pixels, square):
        """Part of this square is covered: some of its corners have another colour. All four alike: the site marks it."""
        corners = _corners(pixels, self.grid, square)
        strange = np.abs(corners - self.squares[(square // 8 + square % 8) % 2]).max(axis=1) > OTHER
        return strange.sum() > 1 and np.ptp(corners, axis=0).max() > OTHER

    @property
    def light(self):
        """Whether the own pieces are the lighter ones."""
        return bool(self.sides[0].sum() > self.sides[1].sum())

    def seen(self, image):
        """1 for a piece of the own side (for XO: an X), -1 for the other (an O), 0 for an empty square, HIDDEN for a
        covered one."""
        pixels = np.asarray(image.convert("RGB"), np.float32)
        found = []
        threshold = self.threshold
        for square in range(self.grid.size ** 2):
            share, colour = _ink(pixels, self.grid, square, threshold=threshold)
            if self.kind == "xo":
                # An X has something in its middle, an O has not
                cross = _ink(pixels, self.grid, square, 0.44)[0] > 0.3
                found.append(0 if share < 0.03 else 1 if cross else -1)
            else:
                # A dot or a ring only marks where a piece may go: a piece is big and has a middle
                piece = share >= 0.22 and _ink(pixels, self.grid, square, 0.38, threshold)[0] >= 0.25
                # Some chess sets have a hollow queen. Require substantial ink
                # in both wider bands so destination dots still count as empty.
                if self.kind == "chess" and not piece and share >= 0.4:
                    piece = _ink(pixels, self.grid, square, 0.30, threshold)[0] >= 0.35
                mine, other = (float(np.abs(colour - side).sum()) for side in self.sides)
                found.append(HIDDEN if self.hidden(pixels, square) else 0 if not piece else 1 if mine < other else -1)
        return tuple(found)
