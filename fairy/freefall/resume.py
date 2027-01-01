"""Goes on with a board game that has already begun. The reader only sees whose piece stands where, not which piece it is.

So the position comes from the game that Fairy left, or from the start with a few moves tried out, or, for chess, from the
outlines of the pieces, learned whenever Fairy sees the start of a game with that set. No model, nothing leaves this computer.
"""

import json
import logging
import time
from types import SimpleNamespace

import numpy as np
from PIL import Image

from ..paths import data_dir
from . import boards
from .board_eye import HIDDEN, INK, _ground

LOG = logging.getLogger("fairy.desktop_control")
SIDE = 48  # Pixels of an outline
LOOKS = 12  # Sets of pieces to remember
LAST = None  # The game that Fairy played last and that is not over
CHESS_SAVE = "chess-position.json"


def saved_chess():
    """Local last position, never a screenshot. Rebuild the rim instead of trusting file offsets."""
    if LAST and LAST.kind == "chess" and time.monotonic() - LAST.at <= 7 * 86400:
        return LAST
    try:
        path = data_dir() / CHESS_SAVE
        if path.stat().st_size > 2048:
            return None
        at, me, bottom, cells, turn, castle, ep = json.loads(path.read_text(encoding="utf-8"))
        age = time.time() - at
        if not 0 <= age <= 7 * 86400 or not all(type(n) is int for n in (me, bottom, turn, castle, ep)):
            return None
        if not {me, bottom, turn} <= {-1, 1} or not 0 <= castle <= 15 or ep and ep not in boards.INSIDE[16:24] + boards.INSIDE[40:48]:
            return None
        if not isinstance(cells, list) or len(cells) != 64 or not all(type(c) is int and abs(c) <= 6 for c in cells):
            return None
        if cells.count(6) != 1 or cells.count(-6) != 1 or any(abs(c)==1 for c in cells[:8]+cells[-8:]):
            return None
        board = [boards.RIM] * 120
        for place, piece in zip(boards.INSIDE, cells):
            board[place] = piece
        position = boards.Chess(board, turn, castle, ep)
        if position.checked(-turn):
            return None
        return SimpleNamespace(kind="chess", position=position, me=me, bottom=bottom, at=time.monotonic()-age)
    except (OSError, ValueError, TypeError, OverflowError):
        return None


def keep(kind, position, me, bottom=None):
    global LAST
    LAST = SimpleNamespace(kind=kind, position=position, me=me, bottom=bottom or me, at=time.monotonic())
    if kind == "chess":
        cells = [position.board[i] for i in boards.INSIDE]
        record = [time.time(), me, LAST.bottom, cells, position.turn, position.castle, position.passant]
        try:
            path = data_dir() / CHESS_SAVE
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix(".tmp")
            temp.write_text(json.dumps(record), encoding="utf-8")
            temp.replace(path)
        except OSError:
            LOG.warning("Chess position kept in memory only")


def forget():
    global LAST
    if LAST is None or LAST.kind == "chess":
        try:
            (data_dir() / CHESS_SAVE).unlink(missing_ok=True)
        except OSError:
            LOG.warning("Cannot clear chess position")
    LAST = None


def last_kind(seconds=1800):
    """Which game Fairy left a short while ago, or None."""
    last = LAST or saved_chess()
    return last.kind if last and time.monotonic() - last.at < seconds else None


def reach(start, seen, plies=8, seconds=2.0):
    """The one position with this look that a few moves of both sides lead to, or None."""
    ends, found = time.monotonic() + seconds, {}
    each = 2 if start.kind == "chess" else 4  # Squares that a move may change; a chain of jumps changes more

    def go(position, left):
        off = sum(a not in (b, HIDDEN) for a, b in zip(seen, position.seen()))
        if not left:
            if not off:
                found.setdefault(json.dumps(position.pack()[:2]), position)
        elif off <= each * left + 2:
            if time.monotonic() > ends:
                raise boards.TimeUp
            for move in getattr(position, "replies", position.moves)():
                go(position.play(move), left - 1)

    try:
        for left in range(plies + 1):
            go(start, left)
            if found:
                return next(iter(found.values())) if len(found) == 1 else None
    except boards.TimeUp:
        pass
    return None


def _grow(seed, inside):
    """Everything inside that hangs together with the seed."""
    now = seed & inside
    while True:
        wide = now.copy()
        wide[1:] |= now[:-1]
        wide[:-1] |= now[1:]
        wide[:, 1:] |= now[:, :-1]
        wide[:, :-1] |= now[:, 1:]
        wide &= inside
        if (wide == now).all():
            return now
        now = wide


def outline(pixels, grid, square):
    """The piece on this square as a filled shape: a white piece on a light square is only a thin line."""
    row, col = divmod(square, 8)
    left, top, right, bottom = (grid.left + (col + 0.03) * grid.cell, grid.top + (row + 0.03) * grid.cell,
                                grid.left + (col + 0.97) * grid.cell, grid.top + (row + 0.97) * grid.cell)  # fmt: skip
    x, y, r, b = map(round, (left, top, right, bottom))
    cell = Image.fromarray(pixels[max(0,y):b, max(0,x):r].astype(np.uint8)).resize((SIDE, SIDE))
    ink = np.abs(np.asarray(cell, np.float32) - _ground(pixels, grid, square)).max(axis=2) > INK
    edge = np.ones((SIDE, SIDE), bool)
    edge[1:-1, 1:-1] = False
    shape = ~_grow(edge, ~ink)
    middle = np.zeros((SIDE, SIDE), bool)
    middle[SIDE // 3 : -SIDE // 3, SIDE // 3 : -SIDE // 3] = True
    shape = _grow(middle, shape)  # Without the letters and badges in the corners
    if not shape.any():
        return shape
    # Moved to the middle: the board is not found to the pixel each time
    moves = [SIDE // 2 - (int(places.min()) + int(places.max()) + 1) // 2 for places in np.nonzero(shape)]
    return np.roll(shape, moves, axis=(0, 1))


def _same(a, b):
    return float((a & b).sum() / max(1, (a | b).sum()))


def _file():
    return data_dir() / "chess-looks.json"


def looks():
    """[{piece: outline}], the newest set first. A piece is as in boards.Chess, a black one below 0."""
    try:
        return [
            {int(piece): np.unpackbits(np.frombuffer(bytes.fromhex(bits), np.uint8)).astype(bool).reshape(SIDE, SIDE) for piece, bits in look.items()}
            for look in json.loads(_file().read_text(encoding="utf-8"))
        ]
    except (OSError, ValueError, AttributeError):
        return []


def learn(pixels, grid, position, me):
    """Remember what the pieces of this set look like, from a position that is certain and has all of them."""
    look = {}
    for square, place in enumerate(boards.INSIDE):
        if (piece := position.board[place]) and piece not in look:
            look[piece] = outline(pixels, grid, square if me > 0 else 63 - square)
    if len(look) < 12 or any(_same(look[a], look[b]) > 0.98 for a in look for b in look if a < b and a * b > 0):
        return  # Not all of them, or a set whose pieces cannot be told apart by their outline
    others = [old for old in looks() if set(old) != set(look) or min(_same(look[p], old[p]) for p in look) < 0.9]
    text = json.dumps([{p: np.packbits(shape).tobytes().hex() for p, shape in each.items()} for each in [look, *others][:LOOKS]])
    try:
        _file().parent.mkdir(parents=True, exist_ok=True)
        _file().write_text(text, encoding="utf-8")
    except OSError as error:
        LOG.info("The look of the chess pieces was not saved: %s", type(error).__name__)


def _resolve_outline(fits, shape, sets):
    """Only reconsider a weak near-tie when independent saved outlines agree."""
    score, piece = fits[0]
    if len(fits) < 2 or score >= 0.8 or score - fits[1][0] > 0.05:
        return piece
    votes = []
    for look in sets:
        matches = sorted(((_same(shape, sample), p) for p, sample in look.items() if p * piece > 0), reverse=True)
        if len(matches) >= 2 and matches[0][0] >= 0.88 and matches[0][0] - matches[1][0] >= 0.08:
            votes.append(matches[0][1])
    if len(votes) >= 2 and len(set(votes)) == 1 and votes[0] == fits[1][1]:
        return votes[0]
    return piece


def read_chess(pixels, grid, seen, me, *, roblox=False):
    """The position as the outlines tell it, or None when no known set fits every piece. seen: as white sees the board."""
    shapes = {i: outline(pixels, grid, i if me > 0 else 63 - i) for i, side in enumerate(seen) if side}
    best = (0.0, None)
    sets = looks()
    for look in sets:
        board, sure = [boards.RIM] * 120, []
        for i, place in enumerate(boards.INSIDE):
            board[place] = 0
            if seen[i]:
                fits = sorted(((_same(shapes[i], shape), piece) for piece, shape in look.items() if piece * seen[i] > 0), reverse=True)
                board[place] = fits[0][1] if roblox else _resolve_outline(fits, shapes[i], sets)
                sure.append(fits[0][0])
        kings = board.count(boards.KING) == board.count(-boards.KING) == 1
        pawns = any(abs(board[boards.INSIDE[i]]) == boards.PAWN for i in (*range(8), *range(56, 64)))
        if kings and not pawns and min(sure) > 0.7:
            best = max(best, (sum(sure) / len(sure), board), key=lambda b: b[0])
    if best[0] < 0.88:  # On real sites 0.93 and more with the right set, 0.83 and less with another one
        return None
    board = best[1]
    # Whether a king has moved before cannot be seen: the other side may still castle, the own side does without
    king, far, near, rights = (25, 21, 28, (8, 4)) if me > 0 else (95, 91, 98, (2, 1))
    castle = 0
    if board[king] == -boards.KING * me:
        castle = sum(right for corner, right in zip((far, near), rights) if board[corner] == -boards.ROOK * me)
    position = boards.Chess(board, me, castle)
    return boards.Chess(board, -me, castle) if position.checked(-me) else position  # It cannot be the turn of the one who gives check


def _face(pixels, grid, square):
    """The middle of a piece, small: a crown shows there."""
    side = grid.cell * 0.4
    x, y = grid.middle(square)
    box = tuple(round(v) for v in (x - side / 2, y - side / 2, x + side / 2, y + side / 2))
    return np.asarray(Image.fromarray(pixels.astype(np.uint8)).crop(box).resize((12, 12)), np.float32)


def read_draughts(pixels, grid, seen):
    """The position with every piece a man, but for those that look unlike the others of their side or stand where no man can."""
    places = [i for i, side in enumerate(seen) if side]
    if len({(i // 8 + i % 8) % 2 for i in places}) != 1 or not 0 < seen.count(1) <= 12 or not 0 < seen.count(-1) <= 12:
        return None
    board = list(seen)
    for side in (1, -1):
        mine = [i for i in places if seen[i] == side]
        faces = [_face(pixels, grid, i) for i in mine]
        usual = np.median(faces, axis=0)
        far = [float(np.abs(face - usual).mean()) for face in faces]
        for i, off in zip(mine, far):
            if len(mine) > 2 and off > 3 + 4 * float(np.median(far)) or i // 8 == (0 if side > 0 else 7):
                board[i] = 2 * side
    return boards.Draughts(board, long=False)


def find(kind, pixels, grid, seen, me, *, roblox=False):
    """The position of a game that has begun, or None. Whose turn it is stays a guess: a pawn may have come in one move or in two.
    seen: chess as white sees it."""
    if kind not in ("chess", "draughts") or seen.count(HIDDEN) > (2 if kind == "chess" else 0):
        return None
    last = saved_chess() if kind == "chess" else LAST
    position = reach(last.position, seen) if last and (last.kind, last.bottom) == (kind, me) else None
    if position:
        LOG.info("Game %s: goes on from where it was left", kind)
        return position
    starts = [boards.Chess()] if kind == "chess" else [boards.Draughts.start(rows, odd) for rows in (3, 2) for odd in (0, 1)]
    for start in starts:
        for start.turn in (1,) if kind == "chess" else (1, -1):  # Either side may begin at draughts
            if position := reach(start, seen, seconds=2 / len(starts)):
                LOG.info("Game %s: goes on from a few moves after the start", kind)
                if kind == "chess" and HIDDEN not in seen:
                    learn(pixels, grid, position, me)
                return position
    if HIDDEN in seen:
        return None
    if position := read_chess(pixels, grid, seen, me, roblox=roblox) if kind == "chess" else read_draughts(pixels, grid, seen):
        LOG.info("Game %s: goes on from what the pieces look like", kind)
    return position
