import asyncio
import random
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import numpy as np
from PIL import Image, ImageDraw

from fairy.desktop_control import command
from fairy.freefall import boards, games, resume, steps
from fairy.freefall.input import dispatch
from tests.test_boards import CELL, LEFT, TOP, drawn, lettered


class ChessResume(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(resume, "data_dir", lambda: self.root))
        self.enterContext(patch.object(resume, "LAST", None))

    def game(self, goal, position, bottom):
        table = SimpleNamespace(
            picture=lettered(position, bottom).copy,
            click=AsyncMock(),
            drag=AsyncMock(),
            corner=(0, 0),
            session=SimpleNamespace(reader=SimpleNamespace(page=AsyncMock(return_value=[]))),
        )
        return games.Game(
            SimpleNamespace(goal=goal, notify=lambda *_: None, log=[], progress=None),
            table,
            "chess",
        )

    def test_opponent_is_not_another_round(self):
        for text in (
            "กดเล่นหมากรุกต่อให้หน่อย",
            "เล่นเกมหมากรุกให้จบให้หน่อย",
            "เล่นหมากรุกให้จบให้หน่อย",
            "เล่น หมาก รุก ต่อ ฝั่ง ตรง ข้าม เริ่ม เล่น ก่อน",
            "เล่นหมากรุกต่อจากเดิม อีกฝ่ายเดินก่อน",
            "เล่นหมากรุก อีกฝั่งเริ่มก่อนแล้ว",
            "ฝั่งนั้นเริ่มก่อน เล่นหมากรุกต่อ",
            "เล่นหมากรุกต่อ ศัตรูเดินไปแล้ว",
            "ต่อเกมหมากรุก",
            "resume chess",
            "เล่นหมากรุกต่อจากเดิม",
        ):
            with self.subTest(text=text):
                self.assertEqual(steps.going_on(text), ("game", "chess", ""))
                self.assertEqual(command(text, []).action, "agent")
        self.assertEqual(steps.going_on("เล่นหมากรุกอีกรอบ"), ("game", "chess", "new"))

    def test_spoken_chess_variants_reach_the_board(self):
        for text in (
            "เล่นหมากลุกหน้าจอหนี้ให้หน่อย", "งั้นเล่นหมากลุกหน้านี้ให้หน่อย",
            "อ๋อเล่นหมากลุกน่าเนี่ยให้หน่อยได้ไหม", "เล่นหมากลุกให้หน่อย",
            "เล่นหมากลุกเกมนี้ให้ชนะให้หน่อย", "เล่นหมากลุกหน้านี้ให้จบให้หน่อย",
            "เล่นหมาก ลุกต่อ ฝั่งตรงข้ามเล่นก่อน",
        ):
            plan = command(text, [])
            self.assertEqual(plan.action, "agent", text)
            self.assertEqual(steps.going_on(plan.target)[:2], ("game", "chess"))
            self.assertIn("หมากรุก", plan.target)
        for text in ("อย่าเล่นหมากลุก", "พิมพ์ว่าเล่นหมากลุก", "เล่นหมากลุกยังไง", "เล่นหมากลุกไทย"):
            self.assertNotEqual((steps.going_on(text) or ())[:2], ("game", "chess"))

    async def test_opponent_starts_with_e4_on_either_orientation(self):
        position = boards.Chess().play((52, 36))
        for bottom in (1, -1):
            resume.forget()
            game = self.game("เล่นหมากรุกต่อ อีกฝ่ายเริ่มก่อน", position, bottom)
            await asyncio.wait_for(game.sit_down(begun=True), 5)
            self.assertEqual((game.me, game.position.turn), (-1, -1))
            self.assertEqual(game.spot(12), game.reader.grid.middle(12 if bottom == 1 else 51))
            game.table.click.assert_not_called()
            after = position.play((12, 28))
            game.table.click.side_effect = lambda *_: setattr(
                game.table, "picture", lettered(after, bottom).copy
            )
            with patch.object(games, "think", AsyncMock(return_value=(12, 28))):
                self.assertTrue(await asyncio.wait_for(game.move(), 5))
            game.table.click.assert_awaited_once_with(game.spot(12), game.spot(28))
            self.assertEqual(game.position.pack(), after.pack())
            self.assertEqual(game.position.turn, 1)

    async def test_real_engine_replies_to_white_without_waiting(self):
        for bottom, goal in ((1, "กดเล่นหมากรุกต่อให้หน่อย"), (-1, "เล่นเกมหมากรุกให้จบให้หน่อย")):
            resume.forget()
            position = boards.Chess().play((52, 36))
            game = self.game(goal, position, bottom)

            def accept(source, target):
                points = [game.spot(i) for i in range(64)]
                move = points.index(source), points.index(target)
                self.assertIn(move, position.moves())
                game.table.picture = lettered(position.play(move), bottom).copy

            def notice(key):
                if key == "desktop_game_waiting":
                    self.assertEqual(game.moved, 1)
                    raise asyncio.CancelledError

            game.table.click.side_effect = accept
            game.agent.notify = notice
            with self.assertRaises(asyncio.CancelledError):
                await asyncio.wait_for(game.play(), 15)
            game.table.click.assert_awaited_once()
            self.assertEqual((game.me, game.position.turn), (-1, 1))

    async def test_spoken_opponent_first_with_spaces(self):
        game = self.game("เล่น หมาก รุก ต่อ ฝั่ง ตรง ข้าม เริ่ม เล่น ก่อน", boards.Chess(), 1)
        self.assertTrue(game.as_black)
        self.assertTrue(game.resuming)
        resume.keep("chess", boards.Chess(), -1)
        self.assertEqual(command("เล่นต่อ", []).target, "เล่นหมากรุกต่อจากเดิม")
        self.assertEqual(command("เล่นต่อ", []).action, "agent")

    async def test_black_waits_before_white_moves(self):
        initial = boards.Chess()
        game = self.game("เล่นหมากรุก อีกฝ่ายเริ่มก่อน", initial, 1)
        await asyncio.wait_for(game.sit_down(begun=True), 5)
        self.assertEqual((game.position.turn, game.me), (1, -1))
        game.wait = AsyncMock(return_value=initial.play((52, 36)))
        game.move = AsyncMock(side_effect=asyncio.CancelledError)
        with self.assertRaises(asyncio.CancelledError):
            await game.moves()
        game.wait.assert_awaited_once()
        self.assertEqual(game.position.turn, -1)
        game.table.click.assert_not_called()

    async def test_restart_after_opponent_move_late_in_game(self):
        randomizer = random.Random(5)
        pos = boards.Chess()
        for _ in range(40):
            pos = pos.play(randomizer.choice(pos.moves()))
        next_pos = pos.play(pos.moves()[0])
        for bottom in (1, -1):
            resume.keep("chess", pos, -1, bottom)
            resume.LAST = None
            self.assertEqual(resume.last_kind(), "chess")
            self.assertEqual(command("เล่นต่อจากเดิม", []).action, "agent")
            game = self.game("เล่นหมากรุกต่อจากเดิม", next_pos, bottom)
            await asyncio.wait_for(game.sit_down(begun=True), 5)
            self.assertEqual(game.position.pack(), next_pos.pack())
            self.assertEqual((game.me, game.bottom), (-1, bottom))
            self.assertFalse(game.unsure)
            game.table.click.assert_not_called()
            resume.forget()
            self.assertIsNone(resume.saved_chess())

    def test_weak_knight_match_requires_two_clear_bishop_matches(self):
        fits = [(0.73, boards.KNIGHT), (0.70, boards.BISHOP)]
        shape = np.ones(20, dtype=bool)
        first = {boards.BISHOP: shape, boards.KNIGHT: np.arange(20) < 13}
        second = {boards.BISHOP: np.arange(20) < 18, boards.KNIGHT: np.arange(20) < 15}
        self.assertEqual(resume._resolve_outline(fits, shape, [first]), boards.KNIGHT)
        self.assertEqual(resume._resolve_outline(fits, shape, [first, second]), boards.BISHOP)
        opposite = {boards.KNIGHT: shape, boards.BISHOP: np.arange(20) < 13}
        self.assertEqual(resume._resolve_outline(fits, shape, [first, second, opposite]), boards.KNIGHT)

    async def test_textured_web_board_resumes_without_scroll(self):
        pos = boards.Chess().play((52, 36)).play((12, 28))
        image = drawn("chess", pos.seen()).crop((0, 0, 900, TOP + 8 * CELL + 8))
        pen = ImageDraw.Draw(image)
        for i, side in enumerate(pos.seen()):
            if not side:
                x, y = LEFT + i % 8 * CELL, TOP + i // 8 * CELL
                colour = tuple(c - 18 for c in image.getpixel((x, y)))
                pen.rectangle((x + 12, y + 12, x + CELL - 12, y + CELL - 12), colour)
        game = self.game("เล่นหมากรุกต่อ", pos, 1)
        game.table.picture = image.copy
        game.table.scroll = AsyncMock(side_effect=AssertionError)
        with patch.object(games, "begin", return_value=None):
            await asyncio.wait_for(game.sit_down(begun=True), 6)
        self.assertEqual(game.position.board, pos.board)
        game.table.scroll.assert_not_awaited()

    async def test_rochess_cream_on_pale_blue(self):
        position = boards.Chess().play((52, 36))
        image = Image.new("RGB", (640, 640))
        draw = ImageDraw.Draw(image)
        for i, piece in enumerate(games.facing(position.seen(), False)):
            x, y = i % 8 * 80, i // 8 * 80
            colour = [(227, 234, 242), (95, 127, 160)][(i % 8 + i // 8) % 2]
            draw.rectangle((x, y, x+79, y+79), (178, 160, 250) if i in (11, 27) else colour)
            if piece:
                fill = (70, 66, 65) if piece == 1 else (249, 244, 234)
                draw.ellipse((x+15, y+15, x+65, y+65), fill, "black", width=5)
        game = self.game("เล่นหมากรุกให้จบ", position, -1)
        game.roblox = True
        game.table.picture = image.copy
        with patch.object(games, "aborted", AsyncMock(return_value=False)):
            await game.sit_down(begun=True)
        self.assertEqual(game.position.pack(), position.pack())
        self.assertEqual((game.bottom, game.me, game.position.turn), (-1, -1, -1))
        game.table.drag.side_effect = asyncio.CancelledError
        with patch.object(games, "think", AsyncMock(side_effect=AssertionError)), self.assertRaises(asyncio.CancelledError):
            await game.move()
        game.table.drag.assert_awaited_once_with(game.spot(12), game.spot(28))
        game.table.click.assert_not_called()

    async def test_rochess_after_c4_never_repeats_a_drag(self):
        pos = boards.Chess().play((50, 34))
        after = pos.play((12, 28))
        for mode in ("drag", "unchanged", "late", "blocked"):
            resume.forget()
            game = self.game("เล่นหมากรุกหน้านี้ให้จบให้หน่อย", pos, -1)
            game.roblox = True
            with patch.object(games, "aborted", AsyncMock(return_value=False)), patch.object(
                games, "think", AsyncMock(side_effect=AssertionError)
            ):
                await game.sit_down(begun=True)
                first = after if mode == "drag" else None
                game.wait = AsyncMock(return_value=first)
                covered = (games.HIDDEN,) + pos.seen()[1:]
                final = {"blocked": covered, "late": after.seen()}.get(mode, pos.seen())
                game.look = AsyncMock(side_effect=[pos.seen(), final])
                if mode in ("blocked", "unchanged"):
                    with self.assertRaises(games.DesktopError) as caught:
                        await game.move()
                    self.assertEqual(caught.exception.reason, "desktop_game_stuck")
                    self.assertEqual(game.position.pack(), pos.pack())
                else:
                    self.assertTrue(await game.move())
                    self.assertEqual(game.position.pack(), after.pack())
                game.table.drag.assert_awaited_once_with(game.spot(12), game.spot(28))
                game.table.click.assert_not_called()

    async def test_white_opens_immediately_and_stops_without_a_board_change(self):
        game = self.game("เล่นหมากรุก", boards.Chess(), 1)
        game.roblox = True
        game.wait = AsyncMock(return_value=None)
        with patch.object(games, "aborted", AsyncMock(return_value=False)), patch.object(
            games, "think", AsyncMock(side_effect=AssertionError)
        ), self.assertRaises(games.DesktopError) as caught:
            await game.play()
        self.assertEqual(caught.exception.reason, "desktop_game_stuck")
        game.table.drag.assert_awaited_once_with(game.spot(51), game.spot(35))
        game.table.click.assert_not_called()
        self.assertEqual(game.moved, 0)

    async def test_rochess_g3_reply_verified_from_new_board(self):
        pos = boards.Chess().play((54, 46))
        after = pos.play((11, 27))
        game = self.game("เล่นหมากรุกให้จบ", pos, -1)
        game.roblox = True
        game.table.drag.side_effect = lambda *_: setattr(game.table, "picture", lettered(after, -1).copy)
        with patch.object(games, "aborted", AsyncMock(return_value=False)), patch.object(
            games, "think", AsyncMock(side_effect=AssertionError)
        ):
            await game.sit_down(begun=True)
            self.assertTrue(await game.move())
        game.table.drag.assert_awaited_once_with(game.spot(11), game.spot(27))
        game.table.click.assert_not_called()
        self.assertEqual(game.position.pack(), after.pack())

    async def test_board_drag_stops_on_target_and_releases_on_cancel(self):
        for cancel in (False, True):
            events = []
            cursor = [50, 80]

            def relative(dx, dy):
                cursor[0] += dx
                cursor[1] += dy

            backend = SimpleNamespace(post=events.append, cursor_position=lambda: tuple(cursor), move_relative=relative)

            def check():
                if cancel and events and events[-1].kind == "mouse_down" and cursor[1] < 80:
                    raise asyncio.CancelledError

            args = dict(from_loc=[50, 80], to_loc=[50, 30], board_drag=True)
            with patch("asyncio.sleep", AsyncMock()):
                action = dispatch(backend, check, [(0, 0, 100, 100)], "Drag", args)
                if cancel:
                    with self.assertRaises(asyncio.CancelledError):
                        await action
                else:
                    await action
                    self.assertEqual(cursor, [50, 30])
            self.assertEqual([e.kind for e in events[:2]], ["mouse_move", "mouse_down"])
            self.assertEqual(events[-1].kind, "mouse_up")

    async def test_missed_source_never_presses_mouse(self):
        events = []
        backend = SimpleNamespace(post=events.append, cursor_position=lambda: (5, 5), move_relative=lambda *_: None)
        with self.assertRaises(OSError):
            await dispatch(backend, lambda: None, [(0, 0, 100, 100)], "Drag",
                           dict(from_loc=[50, 80], to_loc=[50, 30], board_drag=True))
        self.assertEqual([e.kind for e in events], ["mouse_move"])

    async def test_long_drag_centres_both_diagonals_and_files_under_acceleration(self):
        paths = [
            ((1310, 879), (566, 135)),  # g2-a8 on a 124 px board
            ((566, 1003), (566, 135)),  # a1-a8
            ((566, 1003), (1434, 135)),
            ((1434, 135), (566, 1003)),
            ((-1434, 135), (-566, 1003)),
        ]
        for start, end in paths:
            for gain in (0.4, 1.0, 1.55, 2.25):
                with self.subTest(start=start, end=end, gain=gain):
                    cursor, events, steps = list(start), [], []

                    def post(event):
                        if event.x is not None:
                            cursor[:] = [event.x, event.y]
                        events.append(event.kind)

                    def relative(dx, dy):
                        steps.append((dx, dy))
                        scale = gain if max(abs(dx), abs(dy)) >= 4 else 1.0
                        cursor[0] += round(dx * scale)
                        cursor[1] += round(dy * scale)

                    backend = SimpleNamespace(post=post, cursor_position=lambda: tuple(cursor), move_relative=relative)
                    with patch("asyncio.sleep", AsyncMock()):
                        await dispatch(backend, lambda: None, [(-1920, 0, 1920, 1080)], "Drag",
                                       dict(from_loc=start, to_loc=end, board_drag=True))
                    self.assertLessEqual(max(abs(a-b) for a, b in zip(cursor, end)), 2)
                    self.assertGreater(len(steps), 16)
                    self.assertLessEqual(max(abs(n) for step in steps for n in step), 16)
                    self.assertEqual(events.count("mouse_down"), 1)
                    self.assertEqual(events.count("mouse_up"), 1)
                    self.assertEqual(events[-1], "mouse_up")

    async def test_blocked_drag_returns_to_source_before_release(self):
        events = []
        start = (1310, 879)
        backend = SimpleNamespace(post=events.append, cursor_position=lambda: start, move_relative=lambda *_: None)
        with patch("asyncio.sleep", AsyncMock()), self.assertRaises(OSError):
            await dispatch(backend, lambda: None, [(0, 0, 1920, 1080)], "Drag",
                           dict(from_loc=start, to_loc=(566, 135), board_drag=True))
        self.assertEqual((events[-2].x, events[-2].y), start)
        self.assertEqual(events[-1].kind, "mouse_up")

    async def test_aborted_before_click(self):
        game = self.game("เล่นหมากรุก", boards.Chess(), -1)
        game.roblox = True
        boxes = [SimpleNamespace(text="Game aborted")]
        with patch.object(games.ocr_elements, "read_png_boxes", AsyncMock(return_value=boxes)):
            with self.assertRaises(games.DesktopError) as caught:
                await game.play()
        self.assertEqual(caught.exception.reason, "desktop_chess_aborted")
        game.table.click.assert_not_called()

    async def test_first_drag_selects_pawn_then_only_destination_is_clicked(self):
        for pos, move, marks in (
            (boards.Chess(), (51, 35), (35, 43)),
            (boards.Chess().play((52, 36)), (12, 28), (20, 28)),
        ):
            for bottom in (1, -1):
                game = self.game("เล่นหมากรุก", pos, bottom)
                game.roblox, game.me, game.bottom, game.position = True, pos.turn, bottom, pos
                game.reader = SimpleNamespace(grid=SimpleNamespace(middle=lambda i: i))
                marked = list(pos.seen())
                for index in marks:
                    marked[index] = -pos.turn
                after = pos.play(move)
                game.look = AsyncMock(side_effect=[
                    pos.seen(), tuple(marked), tuple(marked), tuple(marked), after.seen(),
                ])
                self.assertTrue(await game.move())
                game.table.drag.assert_awaited_once_with(game.spot(move[0]), game.spot(move[1]))
                game.table.click.assert_awaited_once_with(game.spot(move[1]))
                self.assertEqual(game.position.pack(), after.pack())
                self.assertEqual(game.moved, 1)

    async def test_late_opening_and_ambiguous_marks_do_not_click(self):
        pos, move = boards.Chess(), (51, 35)
        game = self.game("เล่นหมากรุก", pos, 1)
        game.roblox, game.position = True, pos
        marked = list(pos.seen())
        marked[35] = marked[43] = -1
        after = pos.play(move)
        game.look = AsyncMock(side_effect=[tuple(marked), after.seen()])
        self.assertIs(await game.wait({after.seen(): after}, 1, opening=move), after)
        game.table.click.assert_not_called()
        for square, value in ((51, 0), (35, 0), (20, 1), (43, games.HIDDEN)):
            changed = marked.copy()
            changed[square] = value
            self.assertFalse(game.selected_opening(tuple(changed), move))
        game.moved = 1
        self.assertFalse(game.selected_opening(tuple(marked), move))

    async def test_board_click_releases_on_cancel(self):
        events = []
        backend = SimpleNamespace(post=lambda event: events.append(event.kind), move_relative=lambda *_: None,
                                  cursor_position=lambda: (51, 50))
        with patch("asyncio.sleep", AsyncMock(side_effect=[None, None, asyncio.CancelledError])):
            with self.assertRaises(asyncio.CancelledError):
                await dispatch(backend, lambda: None, [(0, 0, 100, 100)], "Click", dict(loc=[50, 50], board_click=True))
        self.assertEqual(events, ["mouse_move", "mouse_down", "mouse_up"])

    def test_corrupt_save_is_ignored(self):
        (self.root / resume.CHESS_SAVE).write_text("[]")
        self.assertIsNone(resume.saved_chess())

    async def test_midgame_first_move_flips_side_automatically_when_unsure(self):
        """When joining mid-game without specifying color, a failed first move flips self.me and retries."""
        pos = boards.Chess().play((52, 36)).play((12, 28))  # 1. e4 e5 (White to move)
        game = self.game("เล่นหมากรุกต่อ", pos, 1)
        game.position = pos
        game.me = 1  # Guessed White, but user is actually Black
        game.unsure = True
        game.side_unsure = True

        attempted_sides = []

        async def fake_move():
            attempted_sides.append((game.me, game.position.turn))
            if game.me == 1:
                return False  # Opponent's piece did not move
            game.moved += 1
            raise asyncio.CancelledError  # Confirmed flipped to Black and attempted Black's move

        game.move = fake_move
        with self.assertRaises(asyncio.CancelledError):
            await game.moves()
        self.assertEqual(attempted_sides, [(1, 1), (-1, -1)])
        self.assertEqual(game.me, -1)
        self.assertFalse(game.side_unsure)

    async def test_midgame_resume_find_retries_flipped_orientation(self):
        """When reader.light guesses wrong orientation mid-game, sit_down retries resume.find flipped."""
        pos = boards.Chess().play((52, 36)).play((12, 28))
        game = self.game("เล่นหมากรุกต่อ", pos, -1)
        calls = []

        def fake_find(kind, pixels, grid, seen, bottom, *, roblox):
            self.assertFalse(roblox)
            calls.append(bottom)
            return pos if bottom == -1 else None

        with (
            patch.object(games, "begin", return_value=None),
            patch.object(resume, "find", side_effect=fake_find),
            patch.object(games.Reader, "light", new_callable=unittest.mock.PropertyMock, return_value=True),
        ):
            await asyncio.wait_for(game.sit_down(begun=True), 5)

        self.assertEqual(calls, [1, -1])
        self.assertEqual(game.bottom, -1)
        self.assertEqual(game.me, -1)
        self.assertTrue(game.side_unsure)
