"""Board games: the rules, reading a drawn board, and playing to the end against a pretend site. Nothing is clicked."""

import asyncio
import random
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from fairy.desktop_errors import DesktopError
from fairy.freefall import board_eye, boards, games, resume
from fairy.freefall.board_eye import HIDDEN, Reader, offered

CELL, LEFT, TOP = 60, 150, 70


def setUpModule():
    folder = tempfile.TemporaryDirectory()  # Never the looks of the user's own games
    unittest.addModuleCleanup(folder.cleanup)
    swap = patch.object(resume, "data_dir", lambda: Path(folder.name))
    swap.start()
    unittest.addModuleCleanup(swap.stop)
    unittest.addModuleCleanup(resume.forget)


def lettered(position, me=1):
    """A chess board whose pieces have shapes of their own."""
    seen = games.facing(position.seen(), me == 1)
    image = drawn("chess", [0] * 64)
    pen, font = ImageDraw.Draw(image), ImageFont.load_default(46)
    for square, side in enumerate(seen):
        if side:
            piece = position.board[boards.INSIDE[square if me > 0 else 63 - square]]
            middle = (LEFT + (square % 8 + 0.5) * CELL, TOP + (square // 8 + 0.5) * CELL)
            pen.text(middle, " PNBRQK"[abs(piece)], font=font, anchor="mm", stroke_width=2, fill=(250, 250, 250) if piece > 0 else (15, 15, 15))
    return image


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


class Resuming(unittest.TestCase):
    def setUp(self):
        resume.forget()

    def test_a_few_moves_from_a_known_position_are_found(self):
        chance = random.Random(3)
        for start in (boards.Chess(), boards.Draughts.start(3, 1)):
            now = start
            for _ in range(5):
                now = now.play(chance.choice(now.moves()))
            self.assertEqual(resume.reach(start, now.seen(), seconds=20).pack()[0], now.pack()[0])

    def test_black_may_come_in_after_the_other_side_began_and_a_few_moves(self):
        now, chance = boards.Chess(), random.Random(8)
        for moved in range(1, 6):
            now = now.play(chance.choice(now.moves()))
            if moved in (1, 3, 5):
                image = lettered(now, -1)
                reader = Reader("chess", image)
                raw = reader.seen(image)
                self.assertFalse(reader.light)
                there = games.begin("chess", reader, raw) or resume.find("chess", np.asarray(image, np.float32), reader.grid, games.facing(raw, False), -1)
                self.assertEqual(there.board, now.board)

    def test_a_chess_game_half_way_is_read_from_the_outlines_of_a_set_seen_before(self):
        chance, half = random.Random(5), boards.Chess()
        for _ in range(40):
            half = half.play(chance.choice(half.moves()))
        for me in (1, -1):
            image = lettered(half, me)
            reader = Reader("chess", image)
            pixels = np.asarray(image, np.float32)
            with self.subTest(me=me):
                (resume.data_dir() / "chess-looks.json").unlink(missing_ok=True)
                self.assertIsNone(resume.read_chess(pixels, reader.grid, half.seen(), me))
                begin = lettered(boards.Chess(), me)
                resume.learn(np.asarray(begin, np.float32), Reader("chess", begin).grid, boards.Chess(), me)
                self.assertEqual(resume.read_chess(pixels, reader.grid, half.seen(), me).board, half.board)

    def test_a_game_that_was_left_goes_on_after_moves_of_the_user(self):
        site = Site("draughts", boards.Draughts.start(3, 1), box_at_end="You win!", stop_after=9)
        chance = random.Random(2)
        for _ in range(16):
            site.position = site.position.play(chance.choice(site.position.moves()))
        resume.keep("draughts", site.position, 1)
        for _ in range(2):
            site.position = site.position.play(chance.choice(site.position.moves()))
        resume.LAST.position.turn = -1  # A wrong guess whose turn it is does not hold it up
        self.assertEqual(resume.last_kind(), "draughts")
        self.assertEqual(play(site)[0][0], "desktop_game_won")
        self.assertGreater(site.moves, 2)
        self.assertIsNone(resume.last_kind())  # It is over

    def test_when_it_was_not_the_own_turn_the_answer_is_taken_over(self):
        board = [0] * 64
        board[60], board[42], board[3], board[21] = 1, 1, -1, -1
        game = games.Game(SimpleNamespace(log=[]), SimpleNamespace(), "draughts")
        game.position, game.unsure = boards.Draughts(board), True
        after = game.turned().play((3, 10))
        with patch.object(games, "think", AsyncMock(return_value=(60, 51))), patch.object(game, "look", AsyncMock(return_value=after.seen())):
            self.assertTrue(asyncio.run(game.move()))
        self.assertEqual((game.position.board, game.position.turn, game.moved, game.unsure), (after.board, 1, 0, False))

    def test_a_crown_is_told_from_a_man(self):
        board = [0] * 64
        board[60], board[42], board[44], board[26], board[3], board[21], board[5] = 1, 1, 1, 1, -1, -1, -1
        image = drawn("draughts", board)
        x, y = LEFT + 26 % 8 * CELL + 30, TOP + 26 // 8 * CELL + 30
        ImageDraw.Draw(image).polygon([(x - 12, y + 9), (x - 12, y - 9), (x, y), (x + 12, y - 9), (x + 12, y + 9)], fill=(200, 160, 40))
        position = resume.read_draughts(np.asarray(image, np.float32), Reader("draughts", image).grid, tuple(board))
        self.assertEqual([i for i, piece in enumerate(position.board) if abs(piece) == 2], [26])


class Playing(unittest.TestCase):
    def setUp(self):
        resume.forget()

    def test_noughts_and_crosses_until_one_game_is_won(self):
        site = Site("xo", boards.XO())
        (key, value), agent = play(site, "won")
        self.assertIn(key, ("desktop_game_won", "desktop_games_result"))
        self.assertTrue(agent.log)
        if key == "desktop_games_result":
            self.assertTrue(value.startswith("1-"), value)

    def test_another_round_begins_with_the_button_for_it_and_is_played_to_its_end(self):
        site = Site("xo", boards.XO(), box_at_end="You win!")
        play(site)
        self.assertTrue(site.over)
        (key, _), _ = play(site, "new")
        self.assertEqual((site.games, site.over, key.startswith("desktop_game_")), (2, True, True))
        self.assertGreater(site.moves, 2)
        self.assertTrue(games.AGAIN.fullmatch("Start a new game of Chess against the computer"))  # cardgames.io
        self.assertFalse(games.AGAIN.fullmatch("New game rules"))

    def test_a_start_page_before_the_board_is_passed_once_and_a_menu_link_is_not_pressed(self):
        site, pressed = Site("xo", boards.XO()), []
        board, blank = site.picture, Image.new("RGB", (900, 640), (30, 90, 30))
        site.picture = lambda: board() if len(pressed) == 2 else blank
        click = site.click

        async def page():
            if len(pressed) == 2:
                return []
            return [("hyperlink", "Play", (10, 10, 60, 30), False), ("button", "Play Online", (300, 250, 400, 280), False)] + [
                ("button", ("Play", "Medium")[len(pressed)], (300, 300, 400, 330), False)
            ]

        async def press(*spots):
            await click(*spots) if len(pressed) == 2 else pressed.append(spots)

        async def scroll(spot):
            self.fail("scrolled")

        site.page, site.click, site.scroll = page, press, scroll
        with patch.object(games.ocr_elements, "read_png_boxes", AsyncMock(return_value=[])):
            self.assertTrue(play(site)[0][0].startswith("desktop_game_"))
        self.assertEqual(pressed, [((350, 315),)] * 2)

    def test_a_site_that_ends_the_turn_after_one_jump_is_followed(self):
        board = [0] * 64
        board[51], board[42], board[26], board[1], board[60] = 1, -1, -1, -1, 1
        site = Site("draughts", boards.Draughts.start(3, 1), box_at_end="You win!", stop_after=2)
        site.position = boards.Draughts(board)
        ready = Reader("draughts", drawn("draughts", site.start.seen()))
        click = site.click

        async def one_jump(*spots):
            await click(*spots)
            if len(site.jumped) == 2 and not site.moves:  # The turn is over, and the other side moves
                site.position, site.jumped, site.moves = site.position.play(tuple(site.jumped)), [], 1
                site.position = site.position.play(site.position.moves()[0])

        site.click = one_jump
        with patch.object(games, "Reader", return_value=ready), patch.object(games, "begin", return_value=site.position):
            (key, _), agent = play(site)
        self.assertEqual((key, site.moves, len(agent.log) > 0), ("desktop_game_won", 2, True))

    def test_a_slow_site_is_waited_for_and_no_piece_is_dragged(self):
        site = Site("xo", boards.XO())
        show, late = site.picture, []

        def picture():  # For the first looks after a move the board is still in motion
            if site.moves == 1 and len(late) < 80:
                late.append(1)
                return drawn("xo", [1 if len(late) % 2 else 0] + [0] * 8)
            return show()

        async def drag(start, end):
            self.fail("dragged")

        site.picture, site.drag = picture, drag
        self.assertTrue(play(site)[0][0].startswith("desktop_game_"))
        self.assertEqual(len(late), 80)

    def test_the_result_over_the_board_after_the_last_move_is_the_end(self):
        board = [0] * 64
        board[17], board[10] = 1, -1  # Takes the last piece
        site = Site("draughts", boards.Draughts.start(3, 1), box_at_end="New record!")
        site.position = boards.Draughts(board)
        ready, show = Reader("draughts", drawn("draughts", site.start.seen())), site.picture
        site.picture = lambda: Image.new("RGB", (900, 640), (20, 20, 20)) if site.over else show()
        with patch.object(games, "Reader", return_value=ready), patch.object(games, "begin", return_value=site.position):
            self.assertEqual(play(site)[0], ("desktop_game_won", "1"))

    def test_a_reply_that_leaves_a_capture_is_understood(self):
        board = [0] * 64
        board[26], board[17], board[23], board[40] = 1, -1, -1, 1
        position = boards.Draughts(board, -1)
        left = position.play((23, 30))
        self.assertTrue(position.captures())
        self.assertNotIn((23, 30), position.moves())
        self.assertIn(left.seen(), games.answers(position))

    def test_a_board_on_a_dark_page_is_not_taken_a_row_aside(self):
        image = drawn("draughts", boards.Draughts.start(3, 1).seen())
        page = Image.new("RGB", image.size, (0, 0, 20))
        box = (LEFT, TOP, LEFT + 8 * CELL, TOP + 8 * CELL)
        page.paste(image.crop(box), box)
        reader = Reader("draughts", page)
        self.assertLess(abs(reader.grid.top - TOP), 4)
        self.assertIsNotNone(games.begin("draughts", reader, reader.seen(page)))

    def test_a_board_with_few_pieces_left_is_not_taken_rows_aside(self):
        seen = [0] * 64
        for square in (9, 10, 11, 13, 19, 54):
            seen[square] = -1
        for square in (1, 27, 30, 45, 48, 57, 59):
            seen[square] = 1
        image = drawn("chess", seen)
        ImageDraw.Draw(image).rectangle((0, 0, 900, TOP - 1), fill=(60, 35, 15))
        self.assertLess(abs(Reader("chess", image).grid.top - TOP), 4)

    def test_a_first_size_that_is_far_off_is_measured_again(self):
        image = drawn("chess", boards.Chess().seen())
        pixels, contrast = np.asarray(image, np.float32), np.zeros((640, 900))
        cell = round(CELL * 1.06)  # One fit reaches 5 percent
        contrast[TOP - 10, LEFT - 10] = 1
        grid = board_eye._board(pixels, 1, cell, (TOP - 10) * 900 + LEFT - 10, contrast)
        self.assertLess(abs(grid.cell - CELL), 0.3)

    def test_squares_that_the_site_marks_do_not_hide_the_board(self):
        image = drawn("chess", boards.Chess().seen())
        pen = ImageDraw.Draw(image)
        for square in [*range(48, 56), 57, 62]:
            x, y = LEFT + square % 8 * CELL, TOP + square // 8 * CELL
            pen.rectangle((x, y, x + CELL - 1, y + CELL - 1), fill=(240, 225, 205), outline=(255, 255, 255), width=3)
            pen.ellipse((x + 9, y + 9, x + CELL - 10, y + CELL - 10), fill=(250, 250, 250))
        grid = Reader("chess", image).grid
        self.assertLess(max(abs(grid.left - LEFT), abs(grid.top - TOP), abs(grid.cell - CELL) * 8), 6)

    def test_a_site_that_asks_for_the_opponent_first_gets_the_easy_one(self):
        for asked, outcome in (("(Easy)", "desktop_game_won"), ("(Hard)", "desktop_game_middle")):
            site = Site("chess", boards.Chess(), box_at_end="You win!", stop_after=2)
            site.invitation, site.refusal, site.looks = (LEFT + 20, TOP + 5 * CELL + 10, LEFT + 6 * CELL, TOP + 6 * CELL + 30), asked, 4
            with self.subTest(asked):
                if asked == "(Easy)":
                    self.assertEqual((play(site)[0][0], site.invitation), (outcome, None))
                else:
                    with patch.object(games, "FIND", 5), self.assertRaises(DesktopError) as caught:
                        play(site)
                    self.assertEqual((caught.exception.reason, site.moves), (outcome, 0))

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
        half, chance = boards.Chess(), random.Random(1)
        for _ in range(40):  # Beyond what can be tried out, and these pieces all look alike
            half = half.play(chance.choice(half.moves()))
        site = Site("chess", half)
        for kind, table, reason in (("chess", site, "desktop_game_middle"), ("thai chess", site, "desktop_game_thai_chess")):
            table.kind = kind
            with patch.object(games, "FIND", 0), self.assertRaises(DesktopError) as caught:
                asyncio.run(games.play(SimpleNamespace(log=[], progress=None, notify=lambda key: None), table.session, kind, "", table))
            self.assertEqual(caught.exception.reason, reason)


if __name__ == "__main__":
    unittest.main()
