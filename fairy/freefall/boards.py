"""XO, draughts and chess: the rules, and a good next move. No screen and no model here.

A position is told apart on the screen only by who stands where, so each one gives `seen()`: 1 for a piece of the first
side, -1 for the other, 0 for an empty square. Squares count from the top left corner, row by row.
`python -m fairy.freefall.boards` reads a position and answers with a move: the thinking must not hold up Fairy's window.
"""

import json
import sys
import time

WIN = 1_000_000
LINES = ((0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6))


class TimeUp(Exception):
    """No more time to think: the best move so far counts."""


class XO:
    """Three in a row. 1 is X, which begins."""

    kind = "xo"

    def __init__(self, board=(0,) * 9, turn=1):
        self.board, self.turn = tuple(board), turn

    def pack(self):
        return [self.board, self.turn]

    def seen(self):
        return self.board

    def moves(self):
        return [] if self.winner() else [(i,) for i, mark in enumerate(self.board) if not mark]

    def play(self, move):
        board = list(self.board)
        board[move[0]] = self.turn
        return XO(board, -self.turn)

    def winner(self):
        return next((self.board[a] for a, b, c in LINES if self.board[a] and self.board[a] == self.board[b] == self.board[c]), 0)

    def forced(self):
        return False

    def value(self):
        return 0

    def order(self, moves):
        return sorted(moves, key=lambda m: (m[0] != 4, m[0] % 2))  # The middle, then the corners

    captures = moves


class Draughts:
    """Draughts seen by the player at the bottom, who is 1 and moves up. A king is 2.

    long: Thai rules (makhos), where a king goes any distance and lands right behind what it takes."""

    kind = "draughts"

    def __init__(self, board, turn=1, long=False):
        self.board, self.turn, self.long, self.must = tuple(board), turn, long, False

    def pack(self):
        return [self.board, self.turn, self.long]

    @classmethod
    def start(cls, rows, odd):
        """rows of men for each side, on the squares where row + column is odd or even."""
        board = [0] * 64
        for square in range(64):
            if (square // 8 + square % 8) % 2 == odd:
                board[square] = -1 if square // 8 < rows else 1 if square // 8 >= 8 - rows else 0
        return cls(board, long=rows == 2)

    def seen(self):
        return tuple((p > 0) - (p < 0) for p in self.board)

    def _ways(self, piece):
        ahead = -1 if piece > 0 else 1
        return [(ahead, -1), (ahead, 1)] + ([(-ahead, -1), (-ahead, 1)] if abs(piece) == 2 else [])

    def _jumps(self, board, square, piece):
        """Every chain of captures of this piece, as paths of squares."""
        found = []
        if abs(piece) == 1 or not self.long:  # Most men have nobody to take: look at that first
            for down, right in self._ways(piece):
                row, col = square // 8 + 2 * down, square % 8 + 2 * right
                if 0 <= row < 8 and 0 <= col < 8 and not board[row * 8 + col] and board[square + 8 * down + right] * piece < 0:
                    break
            else:
                return found
        for down, right in self._ways(piece):
            row, col, over = square // 8, square % 8, None
            for _ in range(7 if self.long and abs(piece) == 2 else 2):
                row, col = row + down, col + right
                if not (0 <= row < 8 and 0 <= col < 8):
                    break
                here = board[row * 8 + col]
                if over is None:
                    if here * piece > 0:
                        break
                    if here:
                        over = row * 8 + col
                    elif not (self.long and abs(piece) == 2):
                        break
                    continue
                if here:
                    break
                landing = row * 8 + col
                after = list(board)
                after[square] = after[over] = 0
                crowned = abs(piece) == 1 and row == (0 if piece > 0 else 7)
                after[landing] = piece * 2 if crowned else piece
                further = [] if crowned else self._jumps(after, landing, piece)
                found += [(square, *path) for path in further] or [(square, landing)]
                break
        return found

    def captures(self):
        return [path for s, p in enumerate(self.board) if p * self.turn > 0 for path in self._jumps(self.board, s, p)]

    def moves(self):
        must = self.captures()
        self.must = bool(must)
        return must or self._steps()

    def replies(self):
        """What the other side may do on any site: some let a player leave a capture."""
        return self.captures() + self._steps()

    def _steps(self):
        found = []
        for square, piece in enumerate(self.board):
            if piece * self.turn <= 0:
                continue
            for down, right in self._ways(piece):
                row, col = square // 8 + down, square % 8 + right
                while 0 <= row < 8 and 0 <= col < 8 and not self.board[row * 8 + col]:
                    found.append((square, row * 8 + col))
                    if not (self.long and abs(piece) == 2):
                        break
                    row, col = row + down, col + right
        return found

    def play(self, move):
        board = list(self.board)
        piece = board[move[0]]
        for a, b in zip(move, move[1:]):
            down = (b // 8 > a // 8) - (b // 8 < a // 8)
            right = (b % 8 > a % 8) - (b % 8 < a % 8)
            for square in range(a, b, down * 8 + right):
                board[square] = 0
            board[b] = piece
        if abs(piece) == 1 and move[-1] // 8 == (0 if piece > 0 else 7):
            board[move[-1]] = piece * 2
        return Draughts(board, -self.turn, self.long)

    def winner(self):
        return 0 if self.moves() else -self.turn

    def forced(self):
        return self.must  # The search has just asked for the moves

    def value(self):
        sides, king = [0, 0], 330 if self.long else 160
        for square, piece in enumerate(self.board):
            if abs(piece) == 2:
                sides[piece < 0] += king + 6 - 2 * max(abs(square // 8 * 2 - 7), abs(square % 8 * 2 - 7))
            elif piece:
                gone = 7 - square // 8 if piece > 0 else square // 8
                sides[piece < 0] += 100 + gone + (10 if not gone else 0) + (3 if 1 < square % 8 < 6 else 0)
        # Being ahead counts for more the fewer pieces are left. This beat a plain difference 15 to 3, with 10 draws
        return int((sides[0] - sides[1]) * (1 + 300 / (sum(sides) + 300))) * self.turn

    def order(self, moves):
        return sorted(moves, key=len, reverse=True)


# Chess. The board has a rim of two squares, so that a piece that leaves it meets RIM.
RIM = 7
PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING = range(1, 7)
WORTH = (0, 100, 320, 330, 500, 900, 20_000)
RAYS = {
    KNIGHT: (-21, -19, -12, -8, 8, 12, 19, 21),
    BISHOP: (-11, -9, 9, 11),
    ROOK: (-10, -1, 1, 10),
    QUEEN: (-11, -10, -9, -1, 1, 9, 10, 11),
    KING: (-11, -10, -9, -1, 1, 9, 10, 11),
}
INSIDE = [21 + 10 * row + col for row in range(8) for col in range(8)]
HOME = {95: 3, 91: 2, 98: 1, 25: 12, 21: 8, 28: 4}  # A move from or to here ends these rights to castle


def _places(kind, late):
    """What a white piece gains from where it stands."""
    table = [0] * 120
    for square in INSIDE:
        row, col = square // 10 - 2, square % 10 - 1
        middle = 7 - abs(2 * row - 7) // 2 - abs(2 * col - 7) // 2  # 1 in the corner, 7 in the middle
        up = 6 - row
        table[square] = {
            PAWN: up * (14 if late else 4) + (10 * min(up, 3) if col in (3, 4) else 0) - (6 * up if col > 4 and not late else 0),
            KNIGHT: 9 * middle - 40,
            BISHOP: 5 * middle - 20 - (10 if row == 7 else 0),
            ROOK: (20 if row == 1 else 0) + (6 if col in (3, 4) else 0),
            QUEEN: 2 * middle - 8,
            KING: 9 * middle - 30 if late else (24 if row == 7 and col in (1, 2, 6) else 0) - 18 * (7 - row) - (8 if col in (3, 4) else 0),
        }[kind]
    return table


# TABLES[late][piece][square], for black pieces too: Python counts negative numbers from the end
TABLES = []
for _late in (False, True):
    _rows = [[0] * 120 for _ in range(13)]
    for _kind in range(PAWN, KING + 1):
        _white = [WORTH[_kind] + place for place in _places(_kind, _late)]
        _rows[_kind] = _white
        _rows[-_kind] = [-_white[(11 - square // 10) * 10 + square % 10] for square in range(120)]
    TABLES.append(_rows)


class Chess:
    """Chess, white at the bottom. 1 is white."""

    kind = "chess"

    def __init__(self, board=None, turn=1, castle=15, passant=0, late=None):
        if board is None:
            back = [ROOK, KNIGHT, BISHOP, QUEEN, KING, BISHOP, KNIGHT, ROOK]
            board = [RIM] * 120
            for i, square in enumerate(INSIDE):
                row, col = divmod(i, 8)
                board[square] = {0: -back[col], 1: -PAWN, 6: PAWN, 7: back[col]}.get(row, 0)
        self.board, self.turn, self.castle, self.passant = list(board), turn, castle, passant
        if late is None:
            late = sum(WORTH[abs(self.board[s])] for s in INSIDE if abs(self.board[s]) not in (PAWN, KING)) < 2900
        self.late = late
        tables = TABLES[late]
        self.score = sum(tables[self.board[s]][s] for s in INSIDE if self.board[s])

    def pack(self):
        return [self.board, self.turn, self.castle, self.passant]

    def seen(self):
        return tuple((self.board[s] > 0) - (self.board[s] < 0) for s in INSIDE)

    def _steps(self, taking=False):
        """Moves as (from, to) on the rimmed board; some may leave the king in check."""
        board, turn = self.board, self.turn
        found = []
        for a in INSIDE:
            piece = board[a] * turn
            if piece <= 0:
                continue
            if piece == PAWN:
                ahead = -10 * turn
                for b in (a + ahead - 1, a + ahead + 1):
                    if board[b] != RIM and (board[b] * turn < 0 or b == self.passant):
                        found.append((a, b))
                b = a + ahead
                if not board[b] and (not taking or b // 10 in (2, 9)):
                    found.append((a, b))
                    if a // 10 == (8 if turn > 0 else 3) and not board[b + ahead] and not taking:
                        found.append((a, b + ahead))
                continue
            for ray in RAYS[piece]:
                b = a + ray
                while (there := board[b]) != RIM and there * turn <= 0:
                    if there or not taking:
                        found.append((a, b))
                    if there or piece in (KNIGHT, KING):
                        break
                    b += ray
        if not taking and self.castle:
            king, short, far = (95, 1, 2) if turn > 0 else (25, 4, 8)
            if self.castle & short and not board[king + 1] and not board[king + 2] and not any(self._hit(s) for s in (king, king + 1)):
                found.append((king, king + 2))
            if self.castle & far and not any(board[king - 3:king]) and not any(self._hit(s) for s in (king, king - 1)):
                found.append((king, king - 2))
        return found

    def _hit(self, square, by=None):
        """Whether this side (else the one not to move) attacks the square."""
        board, by = self.board, by or -self.turn
        if PAWN * by in (board[square + 10 * by - 1], board[square + 10 * by + 1]):
            return True
        if any(board[square + ray] == KNIGHT * by for ray in RAYS[KNIGHT]):
            return True
        for ray in RAYS[KING]:
            b, near = square + ray, True
            while not board[b]:
                b, near = b + ray, False
            piece = board[b]
            if piece != RIM and piece * by > 0:
                piece *= by
                if piece == QUEEN or piece == (ROOK if ray in RAYS[ROOK] else BISHOP) or near and piece == KING:
                    return True
        return False

    def _after(self, move):
        a, b = move
        new = Chess.__new__(Chess)
        board = new.board = self.board[:]
        tables = TABLES[self.late]
        piece, taken = board[a], board[b]
        score = self.score - tables[piece][a]
        if taken:
            score -= tables[taken][b]
        board[a], board[b] = 0, piece
        passant = 0
        if piece == PAWN or piece == -PAWN:
            if b == self.passant:
                over = b + 10 * piece
                score -= tables[board[over]][over]
                board[over] = 0
            elif abs(a - b) == 20:
                passant = (a + b) // 2
            elif b // 10 in (2, 9):  # shortcut: always a queen, also for the other side; the picture cannot tell
                board[b] = piece = QUEEN * piece
        elif (piece == KING or piece == -KING) and abs(a - b) == 2:
            corner, beside = (a + 3, a + 1) if b > a else (a - 4, a - 1)
            rook = board[corner]
            score += tables[rook][beside] - tables[rook][corner]
            board[corner], board[beside] = 0, rook
        new.score = score + tables[piece][b]
        new.turn, new.passant, new.late = -self.turn, passant, self.late
        new.castle = self.castle & ~(HOME.get(a, 0) | HOME.get(b, 0)) if self.castle else 0
        return new

    def checked(self, side):
        return self._hit(self.board.index(KING * side), -side)

    def _legal(self):
        return [m for m in self._steps() if not self._after(m).checked(self.turn)]

    def moves(self):
        return [tuple(INSIDE.index(s) for s in m) for m in self._legal()]

    def play(self, move):
        after = self._after(tuple(INSIDE[s] for s in move))
        return Chess(after.board, after.turn, after.castle, after.passant)

    def winner(self):
        return 0 if self._legal() or not self.checked(self.turn) else -self.turn


class Search:
    """Look ahead, one move deeper each time, until the time is up."""

    def __init__(self, seconds, past=()):
        self.ends, self.count, self.table = time.monotonic() + seconds, 0, {}
        self.past = set(past)  # Positions this game had before: coming back to them ends in a draw

    def tick(self):
        self.count += 1
        if not self.count & 255 and time.monotonic() > self.ends:
            raise TimeUp

    def board(self, position, depth, low, high, ply):
        """The value of an XO or draughts position for the side to move."""
        self.tick()
        moves = position.moves()
        if not moves:
            won = position.winner()
            return won * position.turn * (WIN - ply)
        if depth <= 0 and not position.forced():
            return position.value()
        key = (position.board, position.turn)
        depth_seen, kind, value, first = self.table.get(key, (-99, 0, 0, None))
        if depth_seen >= depth and (kind == 0 or kind > 0 and value >= high or kind < 0 and value <= low):
            return value
        moves = position.order(moves)
        if first in moves:
            moves.remove(first)
            moves.insert(0, first)
        best, choice, floor = -WIN * 2, None, low
        for move in moves:
            value = -self.board(position.play(move), depth - 1, -high, -max(low, best), ply + 1)
            if value > best:
                best, choice = value, move
            if best >= high:
                break
        self.table[key] = depth, 1 if best >= high else -1 if best <= floor else 0, best, choice
        return best

    def chess(self, position, depth, low, high, ply):
        """The same for chess. A move that leaves the king to be taken answers with a value beyond WIN."""
        self.tick()
        board, turn = position.board, position.turn
        key = (tuple(board), turn, position.castle, position.passant)
        depth_seen, kind, value, first = self.table.get(key, (-99, 0, 0, None))
        if depth_seen >= depth and (kind == 0 or kind > 0 and value >= high or kind < 0 and value <= low):
            return value
        quiet = depth <= 0
        best, choice, floor = -WIN * 2, None, low
        if quiet:
            best = position.score * turn
            if best >= high:
                return best
        steps = position._steps(taking=quiet)
        for _, b in steps:
            if board[b] == -KING * turn:
                return WIN * 2
        steps.sort(key=lambda m: -(10 * abs(board[m[1]]) - abs(board[m[0]]) if board[m[1]] else 0) - (1000 if m == first else 0))
        for step in steps:
            after = position._after(step)
            value = -self.chess(after, depth - 1, -high, -max(low, best), ply + 1)
            if value > best:
                best, choice = value, step
            if best >= high:
                break
        if best <= -WIN * 2 + 1 and not quiet:  # Every move loses the king: mate, or no move at all
            best = -(WIN - ply) if position.checked(turn) else 0
        self.table[key] = depth, 1 if best >= high else -1 if best <= floor else 0, best, choice
        return best


def best(position, seconds=3.0, past=()):
    """The move to make, or None when there is none. past: pack() of the positions so far, as text."""
    moves = position.moves()
    if len(moves) < 2:
        return moves[0] if moves else None
    if hasattr(position, "order"):
        moves = position.order(moves)
    search = Search(seconds, past)
    look = search.chess if position.kind == "chess" else search.board
    choice = moves[0]
    try:
        for depth in range(1, 60):
            values, top = [], -WIN * 3
            for move in moves:
                after = position.play(move)
                if json.dumps(after.pack()) in search.past:
                    value = 0
                else:
                    value = -look(after, depth - 1, -WIN * 3, -top, 1)
                values.append((value, move))
                top = max(top, value)
            values.sort(key=lambda v: -v[0])
            moves = [move for _, move in values]
            choice = moves[0]
            if abs(top) > WIN - 100 or position.kind == "xo" and depth > 9:
                break  # It is decided
    except TimeUp:
        if values and max(values, key=lambda v: v[0])[0] > -WIN + 100:  # The best of the last round was looked at first
            choice = max(values, key=lambda v: v[0])[1]
    return choice


KINDS = {"xo": XO, "draughts": Draughts, "chess": Chess}


def main():
    ask = json.load(sys.stdin)
    print(json.dumps(best(KINDS[ask["kind"]](*ask["position"]), ask["seconds"], ask["past"])))


if __name__ == "__main__":
    main()
