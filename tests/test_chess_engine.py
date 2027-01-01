import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fairy.freefall import boards, chess_engine, games
from tests import OWN_DATA


def play(*moves):
    position = boards.Chess()
    for move in moves:
        assert move in position.moves()
        position = position.play(move)
    return position


class ChessEngine(unittest.IsolatedAsyncioTestCase):
    def test_coordinates_and_special_moves(self):
        self.assertEqual(
            chess_engine.fen(play()), "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        )
        self.assertEqual(chess_engine.notation(play(), (60, 62)), "e1g1")
        self.assertEqual(chess_engine.notation(play(), (8, 0)), "a7a8q")
        self.assertEqual(chess_engine.notation(play(), (51, 59)), "d2d1q")
        pos = play((52, 36), (8, 16), (36, 28), (11, 27))
        self.assertIn(" w KQkq d6 ", chess_engine.fen(pos))
        self.assertIn((28, 19), pos.moves())
        pos = play((52, 36), (12, 28), (60, 52))
        self.assertIn(" b kq - ", chess_engine.fen(pos))

    async def test_missing_engine_falls_back_once(self):
        engine = chess_engine.Engine()
        with patch.object(chess_engine, "executable", side_effect=FileNotFoundError) as lookup:
            self.assertIsNone(await engine.choose(play()))
            self.assertIsNone(await engine.choose(play()))
            lookup.assert_called_once()

    async def test_illegal_response_cannot_reach_the_mouse(self):
        engine = chess_engine.Engine()
        engine.process = SimpleNamespace(returncode=1, communicate=AsyncMock())
        engine.send = AsyncMock()
        engine.read = AsyncMock(return_value="bestmove e2e8")
        self.assertIsNone(await engine.choose(play()))
        self.assertTrue(engine.disabled)
        self.assertIsNone(engine.process)

    async def test_history_requires_confirmed_reply(self):
        engine = chess_engine.Engine()
        engine.process = object()
        engine.send = AsyncMock()
        engine.read = AsyncMock(side_effect=["bestmove e2e4", "bestmove g1f3 ponder b8c6"])
        self.assertEqual(await engine.choose(play()), (52, 36))
        self.assertEqual(await engine.choose(play((52, 36), (12, 28))), (62, 45))
        self.assertEqual(engine.moves, ["e2e4", "e7e5", "g1f3"])
        engine.sync(play((51, 35)))
        self.assertEqual(engine.moves, [])

    async def test_stop_closes_game_engine(self):
        game = games.Game(SimpleNamespace(goal="play chess"), SimpleNamespace(), "chess")
        engine = chess_engine.Engine()
        engine.close = AsyncMock()
        game._play = AsyncMock(side_effect=asyncio.CancelledError)
        with (
            patch.object(chess_engine, "Engine", return_value=engine),
            self.assertRaises(asyncio.CancelledError),
        ):
            await game.play()
        engine.close.assert_awaited_once()
        self.assertIsNone(game.engine)

    async def test_real_stockfish_mate_both_colours(self):
        self.enterContext(patch.object(chess_engine, "data_dir", return_value=OWN_DATA))
        try:
            chess_engine.executable()
        except FileNotFoundError:
            self.skipTest("Optional local Stockfish is absent")
        engine = chess_engine.Engine()
        try:
            white = play((52, 36), (12, 28), (61, 34), (1, 18), (59, 31), (6, 21))
            black = play((53, 45), (12, 28), (54, 38))
            for pos in (white, black):
                move = await engine.choose(pos, 200)
                self.assertIn(move, pos.moves())
                self.assertEqual(pos.play(move).winner(), pos.turn)
            process = engine.process
        finally:
            await engine.close()
        self.assertIsNotNone(process.returncode)

    async def test_game_uses_stockfish_after_opening_and_stops_on_cancel(self):
        self.enterContext(patch.object(chess_engine, "data_dir", return_value=OWN_DATA))
        try:
            chess_engine.executable()
        except FileNotFoundError:
            self.skipTest("Optional local Stockfish is absent")
        pos = play((51, 35), (6, 21))
        agent = SimpleNamespace(goal="play chess", notify=lambda *_: None)
        table = SimpleNamespace(roblox=True, drag=AsyncMock(side_effect=asyncio.CancelledError))
        game = games.Game(agent, table, "chess")
        game.sit_down = AsyncMock()
        game.look = AsyncMock(return_value=pos.seen())
        game.position = pos
        game.spot = lambda s: s
        with (
            patch.object(games, "think", AsyncMock(side_effect=AssertionError)),
            self.assertRaises(asyncio.CancelledError),
        ):
            await game.play()
        table.drag.assert_awaited_once()
        self.assertIn(table.drag.await_args.args, pos.moves())
        self.assertIsNone(game.engine)
