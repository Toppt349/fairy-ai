"""Board games: the rules, reading a drawn board, and playing to the end against a pretend site. Nothing is clicked."""

import asyncio
import random
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageDraw

from fairy.desktop_errors import DesktopError
from fairy.freefall import boards, games
from fairy.freefall.board_eye import HIDDEN, Reader, offered

CELL, LEFT, TOP = 60, 150, 70


def count(position, depth):
    return 1 if not depth else sum(count(position.play(move), depth - 1) for move in position.moves())


def drawn(kind, seen, box=None):
    """A page with a board on it, as a site draws it. seen: 1 own side, -1 the other, 0 empty."""
    size = 3 if kind == "xo" else 8
    image = Image.new("RGB", (900, 640), (238, 240, 243))
    pen = ImageDraw.Draw(image)
    pen.rectangle((20, 20, 120, 50), fill=(60, 120, 220))
    for square, piece in enumerate(seen):
        x, y = LEFT + square % size * CELL, TOP + square // size * CELL
        if kind != "xo":
            pen.rectangle((x, y, x + CELL - 1, y + CELL - 1), fill=(238, 217, 181) if (square % 8 + square // 8) % 2 == 0 else (125, 85, 60))
            if piece:
                pen.ellipse((x + 9, y + 9, x + CELL - 10, y + CELL - 10), fill=(250, 250, 250) if piece == 1 else (25, 25, 25))
        elif piece == 1:
            pen.line((x + 16, y + 16, x + 44, y + 44), fill=(200, 40, 40), width=7)
            pen.line((x + 44, y + 16, x + 16, y + 44), fill=(200, 40, 40), width=7)
        elif piece:
            pen.ellipse((x + 14, y + 14, x + 46, y + 46), outline=(40, 80, 200), width=7)
    if kind == "xo":
        for i in (1, 2):
            pen.line((LEFT + i * CELL, TOP, LEFT + i * CELL, TOP + 3 * CELL), fill=(40, 40, 40), width=4)
            pen.line((LEFT, TOP + i * CELL, LEFT + 3 * CELL, TOP + i * CELL), fill=(40, 40, 40), width=4)
    if box:
        pen.rectangle(box, fill=(255, 252, 240))
    return image


class Rules(unittest.TestCase):
    def test_the_number_of_moves_is_the_known_one(self):
        self.assertEqual([count(boards.Chess(), d) for d in (1, 2, 3)], [20, 400, 8902])
        self.assertEqual([count(boards.Draughts.start(3, 1), d) for d in (1, 2, 3, 4)], [7, 49, 302, 1469])

    def test_noughts_and_crosses_is_never_lost(self):
        chance = random.Random(4)
        for first in (1, -1):
            for _ in range(4):
                game = boards.XO()
                while game.moves():
                    game = game.play(boards.best(game, 0.3, []) if game.turn == first else chance.choice(game.moves()))
                self.assertGreaterEqual(game.winner() * first, 0)

    def test_a_queen_for_nothing_and_a_mate_are_taken(self):
        game = boards.Chess()
        for start, end in ((52, 36), (12, 28), (61, 34), (1, 18), (59, 31), (6, 21)):  # The scholar's mate, white to finish
            game = game.play(next(m for m in game.moves() if tuple(m[:2]) == (start, end)))
        end = game.play(boards.best(game, 0.5, []))
        self.assertEqual((end.moves(), end.winner()), ([], 1))


class Reading(unittest.TestCase):
    def test_boards_are_read_from_the_picture(self):
        chess = boards.Chess().seen()
        draughts = boards.Draughts.start(3, 1).seen()
        for kind, seen in (("chess", chess), ("draughts", draughts), ("xo", (0,) * 9), ("xo", (1, 0, -1, 0, 1, 0, 0, 0, -1))):
            with self.subTest(kind=kind, seen=seen):
                image = drawn(kind, seen)
                reader = Reader(kind, image)
                self.assertIsNotNone(reader.grid)
                self.assertEqual(tuple(reader.seen(image)), tuple(seen))
                x, y = reader.grid.middle(0)
                self.assertLess(max(abs(x - LEFT - CELL // 2), abs(y - TOP - CELL // 2)), CELL // 4)

    def test_the_pieces_a_pawn_may_become_are_found_and_words_are_not(self):
        before = drawn("chess", boards.Chess().seen())
        after = before.copy()
        pen = ImageDraw.Draw(after)
        pen.rectangle((200, 180, 560, 340), fill=(255, 252, 240))
        for left, right in ((230, 280), (290, 340), (350, 400), (410, 470)):  # "Please choose a piece"
            pen.rectangle((left, 200, right, 214), fill=(120, 0, 0))
        for x in (240, 310, 380, 450):
            pen.ellipse((x, 250, x + 44, 296), fill=(30, 30, 30))
        found = offered(before, after, CELL)
        self.assertEqual(len(found), 4)
        self.assertLess(max(abs(found[0][0] - 262), abs(found[0][1] - 273)), 8)
        self.assertEqual(offered(before, before, CELL), [])
        self.assertEqual(offered(before, drawn("chess", boards.Chess().play(boards.Chess().moves()[0]).seen()), CELL), [])

    def test_a_page_without_a_board_has_none(self):
        page = Image.new("RGB", (900, 640), (255, 255, 255))
        pen = ImageDraw.Draw(page)
        for row in range(12):
            pen.rectangle((60, 40 + row * 45, 60 + 40 * (row % 7 + 8), 58 + row * 45), fill=(70, 70, 80))
        for kind in ("chess", "xo"):
            self.assertIsNone(Reader(kind, page).grid)


class Site:
    """A web page with a game against a player who moves at random. It stands in for games.Table."""

    def __init__(self, kind, position, me=1, box_at_end="", stop_after=None):
        self.kind, self.start, self.me, self.position = kind, position, me, position
        self.box_at_end, self.stop_after = box_at_end, stop_after
        self.picked, self.jumped, self.games, self.moves, self.corner = None, [], 1, 0, (0, 0)
        self.chance = random.Random(7)
        self.session = SimpleNamespace(target=1, reader=self)
        self.over, self.invitation, self.looks, self.refusal, self.at_once = False, None, 0, "", False

    def picture(self):
        self.looks += 1
        box = (LEFT + 30, TOP + 60, LEFT + 420, TOP + 330) if self.over and self.box_at_end else self.invitation if self.looks > 3 else None
        halfway = self.kind == "draughts" and len(self.jumped) > 1
        return drawn(self.kind, (self.position.play(self.jumped) if halfway else self.position).seen(), box)

    async def page(self):
        rows = [("text", "Rules: you win when the other side cannot move", (0, 600, 300, 620), False)]
        if self.over:
            rows += [("text", self.box_at_end, (300, 200, 400, 220), False)]
            rows += [("button", "New game", (300, 300, 400, 330), False)] if self.games < 2 else []
        if self.invitation and self.refusal:
            left, top, *_ = self.invitation
            rows += [("button", "Play them", (left + 10, top + 5, left + 90, top + 25), False)]
            rows += [("button", self.refusal, (left + 100, top + 5, left + 180, top + 25), False)]
        return rows

    async def drag(self, start, end):
        pass

    async def click(self, *spots):
        for x, y in spots:
            if self.invitation and self.looks > 3 and self.invitation[0] <= x <= self.invitation[2] and self.invitation[1] <= y <= self.invitation[3]:
                assert self.refusal and x > self.invitation[0] + 100, "pressed on the box over the board"
                self.invitation = None
                continue
            if self.over:
                if 300 <= x <= 400 and 300 <= y <= 330:
                    self.position, self.over, self.moves, self.games = self.start, False, 0, self.games + 1
                continue
            size = 3 if self.kind == "xo" else 8
            square = (y - TOP) // CELL * size + (x - LEFT) // CELL
            self.jumped.append(square)
            moves = [tuple(m) for m in self.position.moves()]
            if self.at_once and len(self.jumped) == 2:  # This site only knows where a chain of jumps ends
                self.jumped = next((list(m) for m in moves if [m[0], m[-1]] == self.jumped), self.jumped[1:])
            if tuple(self.jumped) in moves:
                self.position, self.jumped, self.moves = self.position.play(tuple(self.jumped)), [], self.moves + 1
                if self.position.moves():
                    self.position = self.position.play(self.chance.choice(self.position.moves()))
                self.over = not self.position.moves() or self.moves == self.stop_after
            elif not any(m[: len(self.jumped)] == tuple(self.jumped) for m in moves):
                self.jumped = [square]


async def thinking(position, past):
    return tuple(boards.best(position, 0.1, past))


def play(site, again=""):
    agent = SimpleNamespace(log=[], progress=None, notify=lambda key: None)

    clock = [0.0]

    async def quick(seconds, _sleep=asyncio.sleep):
        clock[0] += seconds
        await _sleep(0)

    pretend = SimpleNamespace(monotonic=lambda: clock[0])
    with patch.object(games, "think", thinking), patch.object(games.asyncio, "sleep", quick), patch.object(games, "time", pretend):
        return asyncio.run(games.play(agent, site.session, site.kind, again, site)), agent


class Playing(unittest.TestCase):
    def test_noughts_and_crosses_until_one_game_is_won(self):
        site = Site("xo", boards.XO())
        (key, value), agent = play(site, "won")
        self.assertIn(key, ("desktop_game_won", "desktop_games_result"))
        self.assertTrue(agent.log)
        if key == "desktop_games_result":
            self.assertTrue(value.startswith("1-"), value)

    def test_draughts_goes_on_when_the_site_ends_the_game_with_a_box_over_the_board(self):
        site = Site("draughts", boards.Draughts.start(3, 1), box_at_end="You win the game!", stop_after=4)
        (key, _), agent = play(site)
        self.assertEqual((key, site.moves, len(agent.log)), ("desktop_game_won", 4, 3))  # The box hid what became of the last one
        site = Site("draughts", boards.Draughts.start(3, 1), box_at_end="You lose", stop_after=2)
        with patch.object(games, "FIND", 1):
            outcome, _ = play(site, "on")
        self.assertEqual((outcome, site.games, site.moves), (("desktop_game_no_next", "0-0-2"), 2, 2))  # The second one by itself

    def test_a_box_over_a_part_of_the_board_is_never_clicked(self):
        site = Site("draughts", boards.Draughts.start(3, 1))
        site.invitation = (LEFT + 20, TOP + 4 * CELL + 25, LEFT + 8 * CELL - 20, TOP + 5 * CELL + 20)  # Over the own front row
        with self.assertRaises(DesktopError) as caught:
            play(site)
        self.assertEqual((caught.exception.reason, site.moves, site.jumped), ("desktop_game_lost", 0, []))
        self.assertTrue(site.invitation)
        site.position, site.refusal, site.looks, site.games, site.over = site.start, "Not now", 0, 2, False
        site.box_at_end, site.stop_after = "You win!", 2
        self.assertEqual((play(site)[0][0], site.invitation), ("desktop_game_won", None))  # Refused, and then played
        site = Site("draughts", boards.Draughts.start(3, 1), box_at_end="You win!", stop_after=3)
        site.invitation = (LEFT + 2 * CELL, TOP + 25, LEFT + 6 * CELL, TOP + CELL - 5)  # Over the far row: play on
        self.assertEqual(play(site)[0][0], "desktop_game_won")

    def test_a_chain_of_jumps_is_made_step_by_step_or_at_once_as_the_site_wants(self):
        board = [0] * 64
        board[51], board[42], board[26] = 1, -1, -1
        for at_once in (False, True):
            site = Site("draughts", boards.Draughts.start(3, 1))
            site.position, site.at_once = boards.Draughts(board), at_once
            ready = Reader("draughts", drawn("draughts", site.start.seen()))
            with (
                self.subTest(at_once=at_once), patch.object(games, "Reader", return_value=ready),
                patch.object(games, "begin", return_value=site.position),
            ):  # fmt: skip
                self.assertEqual(play(site)[0], ("desktop_game_won", "1"))

    def test_a_box_that_hides_where_a_piece_came_from_is_refused(self):
        board = list(boards.Draughts.start(3, 1).board)
        board[17] = 0  # Two men can come here, from 8 and from 10, and both squares are under the box
        now = boards.Draughts(board, -1)
        options = {p.seen(): p for p in map(now.play, now.moves())}
        wanted = now.play((10, 17))
        hidden = tuple(HIDDEN if 8 <= i < 16 else v for i, v in enumerate(wanted.seen()))
        game = games.Game(SimpleNamespace(log=[]), SimpleNamespace(), "draughts")
        game.position, refused, clock = now, [], [0.0]

        async def look():
            return wanted.seen() if refused else hidden

        async def clear():
            refused.append(clock[0])
            return True

        async def quick(seconds, _sleep=asyncio.sleep):
            clock[0] += seconds
            await _sleep(0)

        game.look, game.clear = look, clear
        self.assertIsNone(game.nearly(hidden, options))
        pretend = SimpleNamespace(monotonic=lambda: clock[0])
        with patch.object(games.asyncio, "sleep", quick), patch.object(games, "time", pretend):
            self.assertIs(asyncio.run(game.wait(options, 5)), options[wanted.seen()])
        self.assertEqual(len(refused), 1)

    def test_a_game_that_has_begun_or_a_page_without_a_board_is_said_to_be_so(self):
        half = boards.Chess()
        for _ in range(6):
            half = half.play(half.moves()[0])
        site = Site("chess", half)
        for kind, table, reason in (("chess", site, "desktop_game_middle"), ("thai chess", site, "desktop_game_thai_chess")):
            table.kind = kind
            with patch.object(games, "FIND", 0), self.assertRaises(DesktopError) as caught:
                asyncio.run(games.play(SimpleNamespace(log=[], progress=None, notify=lambda key: None), table.session, kind, "", table))
            self.assertEqual(caught.exception.reason, reason)


if __name__ == "__main__":
    unittest.main()
