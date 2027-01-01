"""A local, per-game UCI process. Only board data crosses the pipe."""

import asyncio
import hashlib
import logging
import os
import subprocess

from ..paths import data_dir
from . import boards

LOG = logging.getLogger("fairy.desktop_control")
EXE = "stockfish-windows-x86-64-universal.exe"
SHA256 = "45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0"


def executable():
    path = data_dir() / "engines" / "sf19" / "stockfish" / EXE
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SHA256:
            raise ValueError("Unexpected chess executable")
    return path


def square(index):
    row, col = divmod(index, 8)
    return "abcdefgh"[col] + str(8 - row)


def notation(position, move):
    a, b = move
    pawn = abs(position.board[boards.INSIDE[a]]) == boards.PAWN
    return square(a) + square(b) + ("q" if pawn and b // 8 in (0, 7) else "")


def fen(position):
    rows = []
    for offset in range(0, 64, 8):
        row, empty = "", 0
        for i in boards.INSIDE[offset : offset + 8]:
            piece = position.board[i]
            if not piece:
                empty += 1
                continue
            if empty:
                row += str(empty)
                empty = 0
            symbol = " PNBRQK"[abs(piece)]
            row += symbol if piece > 0 else symbol.lower()
        rows.append(row + (str(empty) if empty else ""))
    side = "w" if position.turn == 1 else "b"
    rights = "".join(c for bit, c in enumerate("KQkq") if position.castle & (1 << bit))
    ep = square(boards.INSIDE.index(position.passant)) if position.passant else "-"
    return f"{'/'.join(rows)} {side} {rights or '-'} {ep} 0 1"


class Engine:
    def __init__(self):
        self.process = None
        self.disabled = False
        self.base = ""
        self.moves = []
        self.expected = None

    async def send(self, line):
        self.process.stdin.write((line + "\n").encode("ascii"))
        await self.process.stdin.drain()

    async def read(self, prefix):
        while line := await self.process.stdout.readline():
            line = line.decode("ascii", errors="replace").strip()
            if line.startswith(prefix):
                return line
        raise EOFError

    async def start(self):
        path = await asyncio.to_thread(executable)
        self.process = await asyncio.create_subprocess_exec(
            str(path),
            cwd=str(path.parent),
            creationflags=subprocess.CREATE_NO_WINDOW,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        await self.send("uci")
        await self.read("uciok")
        threads = min(4, max(1, (os.cpu_count() or 2) // 2))
        for key, value in (
            ("Threads", threads),
            ("Hash", 128),
            ("Skill Level", 20),
            ("UCI_LimitStrength", "false"),
        ):
            await self.send(f"setoption name {key} value {value}")
        await self.send("isready")
        await self.read("readyok")
        LOG.info("Chess: Stockfish 19 ready, threads=%d", threads)

    def sync(self, position):
        # Retain repetition history only if the real board confirms our move
        # and one legal reply. A resumed or changed game starts from its FEN.
        if self.expected is not None:
            for reply in self.expected.moves():
                if self.expected.play(reply).pack() == position.pack():
                    self.moves.append(notation(self.expected, reply))
                    return
        self.base = fen(position)
        self.moves.clear()

    async def choose(self, position, milliseconds=1000):
        if self.disabled:
            return None
        try:
            if self.process is None:
                async with asyncio.timeout(5):
                    await self.start()
            self.sync(position)
            legal = {notation(position, m): m for m in position.moves()}
            if not legal:
                return None
            history = " moves " + " ".join(self.moves) if self.moves else ""
            async with asyncio.timeout(milliseconds / 1000 + 1.5):
                await self.send("position fen " + self.base + history)
                # Fairy currently promotes to queen. Exclude moves its board cannot execute.
                await self.send(f"go movetime {milliseconds} searchmoves " + " ".join(legal))
                result = (await self.read("bestmove ")).split()[1]
            if result not in legal:
                raise ValueError("Unrecognised move")
            self.expected = position.play(legal[result])
            self.moves.append(result)
            LOG.info("Chess: Stockfish chose %s", result)
            return legal[result]
        except (OSError, TimeoutError, EOFError, ValueError, IndexError) as error:
            LOG.warning("Chess: using built-in search (%s)", type(error).__name__)
            self.disabled = True
            await self.close()
            return None

    async def close(self):
        process, self.process = self.process, None
        if process is None:
            return
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
        await process.communicate()
