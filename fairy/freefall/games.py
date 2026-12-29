"""Plays a board game by itself: read the board, think, click, wait for the answer, until the game is over.

The rules say which boards can follow the last one, so a picture is only believed when it is one of those. No model looks
at the screen and nothing leaves this computer.
"""

import asyncio
import ctypes
import json
import logging
import os
import re
import subprocess
import sys
import time
from collections import Counter
from ctypes import wintypes
from io import BytesIO
from pathlib import Path

from .. import apps, ocr_elements
from ..desktop_errors import ControlError, DesktopError
from . import boards
from ._win32 import point_hits_window
from .board_eye import HIDDEN, Reader, checkered, noughts, offered

LOG = logging.getLogger("fairy.desktop_control")
FIND = 20  # Seconds for a board to appear: the page may still be loading
PATIENCE = 600  # Seconds without any change until the other side counts as gone
LOST = 15  # Seconds of a board that cannot follow the last one: something covers it, or the game is over
COVERED = 3  # Squares that something may lie over
THINK = {"xo": 1.0, "draughts": 2.5, "chess": 2.5}
AGAIN = re.compile(
    r"(?:เริ่ม|เล่น)(?:เกม)?(?:ใหม่|อีก(?:ครั้ง|รอบ|เกม)?)|เกมใหม่|(?:start |play )?(?:a )?new (?:game|match|round)(?: of \w+)?(?: (?:against|with) the computer)?|(?:play|try) again"
    r"|re-?start(?: game)?|re-?match|re-?play|next (?:game|round)|new \d+ min", re.I
)

# Ways to say no to a box that lies over the board: an invitation, an advertisement, cookies
DECLINE = re.compile(
    r"not now|no,? thanks?|maybe later|later|dismiss|close(?: ad)?|(?:reject|decline)(?: all)?(?: cookies)?|[x×✕✖]"
    r"|ไม่ใช่ตอนนี้|ไว้(?:ทีหลัง|คราวหน้า)|ไม่(?:เป็นไร|สนใจ)|ปิด(?:โฆษณา)?|ปฏิเสธ(?:ทั้งหมด)?", re.I
)
# A box that asks for the opponent before the game: the easiest one that the site plays itself
EASY = re.compile(r"(?:[\w.]+ ){0,3}\(?(?:easy|beginner|ง่าย|มือใหม่)\)?", re.I)
LEVEL = re.compile(EASY.pattern.replace("easy", "easy|medium|normal|ปานกลาง"), re.I)  # On the way to the board, where one level may be all there is
# What stands before the board on a site's first page. Not "new game": it would throw away a game that is only covered
START = re.compile(
    r"(?:play|start)(?: (?:game|now|chess|checkers|draughts|(?:vs\.?|against|with) (?:the )?(?:computer|ai|cpu|bot)))?|(?:1|one|single) player"
    r"|(?:vs\.? )?computer|เริ่ม(?:เล่น|เกม)*|เล่น(?:เลย|เกม|กับคอม\S*)?", re.I
)
# What a site says when it ends the game, often in a box over the board
TOLD = (
    (-1, re.compile(r"\byou(?:'ve| have)? (?:lose|lost)\b|\b(?:computer|opponent|ai|bot) (?:wins|won)\b|defeat|แพ้", re.I)),
    (1, re.compile(r"\byou(?:'ve| have)? (?:win|won)\b|victory|ชนะ", re.I)),
    (0, re.compile(r"\bdraw\b|\btied?\b|stalemate|เสมอ", re.I)),
)


class Table:
    """The window with the board: its picture, and clicks on it."""

    def __init__(self, agent, session):
        self.agent, self.session = agent, session
        self.corner = (0, 0)

    def picture(self):
        """The window in front, as far as it is on a screen that may be read."""
        from .session import grab

        self.session.check()
        rect = wintypes.RECT()
        if not ctypes.windll.user32.GetWindowRect(wintypes.HWND(self.session.target), ctypes.byref(rect)):
            raise DesktopError("desktop_no_window")
        shown = [
            (max(rect.left, b[0]), max(rect.top, b[1]), min(rect.right, b[2]), min(rect.bottom, b[3])) for b in self.session.boxes
        ]
        shown = [b for b in shown if b[0] < b[2] and b[1] < b[3]]
        if not shown:
            raise DesktopError("desktop_no_window")
        box = max(shown, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
        self.corner = box[:2]
        return grab([box])

    async def click(self, *spots):
        """Click these places of the last picture one after the other."""
        agent, session = self.agent, self.session
        for number, (x, y) in enumerate(spots):
            if number:
                await asyncio.sleep(0.35)
            if agent.pause and await agent.pause(session):
                await session.status()
            x, y = x + self.corner[0], y + self.corner[1]
            if not point_hits_window(session.target, x, y):
                raise ControlError("desktop_target")
            agent.point("click", (x, y))
            agent.notify("desktop_mouse_busy")
            try:
                await session.call("Click", loc=[x, y])
            finally:
                agent.notify("desktop_mouse_done")
        agent.point("rest", (0, 0))

    async def scroll(self, spot):
        await self.session.call("Scroll", loc=[spot[0] + self.corner[0], spot[1] + self.corner[1]], direction="down", wheel_times=3)

    async def drag(self, start, end):
        x, y = self.corner
        await self.session.call("Drag", from_loc=[start[0] + x, start[1] + y], to_loc=[end[0] + x, end[1] + y])


def alike(seen, board):
    """This is that board, but for a few squares that something lies over."""
    return seen.count(HIDDEN) <= 8 and all(a in (b, HIDDEN) for a, b in zip(seen, board))


def answers(position):
    """{what is seen: position} after each thing the side to move may do."""
    return {p.seen(): p for p in map(position.play, getattr(position, "replies", position.moves)())}


def begin(kind, reader, seen):
    """The position this board shows, as the side at the bottom sees it, or None. Without the past of a game only its
    start is certain: a pawn and a queen look alike to the reader."""
    if kind == "xo":
        crosses, rings = seen.count(1), seen.count(-1)
        return boards.XO(seen, 1 if crosses <= rings else -1) if abs(crosses - rings) < 2 else None
    if kind == "chess":
        light = reader.light
        seen = facing(seen, light)
        start = boards.Chess()
        if light:
            return start if alike(seen, start.seen()) else None
        # White moves first, and may have done so already
        return next((p for p in (start, *map(start.play, start.moves())) if alike(seen, p.seen())), None)
    for rows in (2, 3):
        for odd in (0, 1):
            start = boards.Draughts.start(rows, odd)
            # No piece ever stands on the other half of the squares: that is something over the board
            men = tuple(HIDDEN if v and (i // 8 + i % 8) % 2 != odd else v for i, v in enumerate(seen))
            if alike(men, start.seen()):
                return start
            start.turn = -1
            if answer := next((p for p in map(start.play, start.moves()) if alike(men, p.seen())), None):
                return answer
    return None


def facing(seen, light):
    """A chess board as white sees it: the reader counts from the top left and calls the own side 1."""
    return seen if light else tuple(v if v == HIDDEN else -v for v in reversed(seen))


async def think(position, past):
    if position.kind == "xo":
        return await asyncio.to_thread(boards.best, position, THINK["xo"])
    # A process of its own: two seconds of pure Python would make Fairy's window stutter
    process = await asyncio.create_subprocess_exec(
        str(Path(sys._base_executable).with_name("python.exe")), "-m", "fairy.freefall.boards",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        cwd=str(Path(__file__).parents[2]), creationflags=subprocess.CREATE_NO_WINDOW,
        env=dict(os.environ, __PYVENV_LAUNCHER__=str(Path(sys.executable).with_name("python.exe"))),
    )
    ask = {"kind": position.kind, "position": position.pack(), "seconds": THINK[position.kind], "past": past}
    try:
        async with asyncio.timeout(THINK[position.kind] + 20):
            answer, _ = await process.communicate(json.dumps(ask).encode())
        return tuple(json.loads(answer))
    except (TimeoutError, ValueError, TypeError):
        raise DesktopError("desktop_game_stuck") from None
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()


class Game:
    """One game on one board."""

    def __init__(self, agent, table, kind):
        self.agent, self.table, self.kind = agent, table, kind
        self.reader = self.position = None
        self.me, self.moved, self.past = 1, 0, []
        self.before = set()  # What was written in the window when the game began, such as the rules
        self.first = True  # Later the board has been in sight: no looking further down the page
        self.closed = 0  # Boxes over the board that were declined
        self.pressed = Counter()  # And where: some do not go away
        self.size = (1 << 16, 1 << 16)  # Of the picture: Windows also lists what lies outside of the window

    async def look(self):
        """What stands on the board, once two pictures in a row agree. None: it still moves."""
        before = None
        for _ in range(6):
            image = await asyncio.to_thread(self.table.picture)
            seen = await asyncio.to_thread(self.reader.seen, image)
            if seen == before:
                return facing(seen, self.me == 1) if self.kind == "chess" else seen
            before = seen
            await asyncio.sleep(0.15)
        return None

    async def sit_down(self):
        """Find the board and know its position."""
        ends, found = time.monotonic() + FIND, False
        looks, done = 0, set()
        while True:
            image = await asyncio.to_thread(self.table.picture)
            self.size = image.size
            reader = await asyncio.to_thread(Reader, self.kind, image)
            if reader.grid and (reader.sides or self.kind == "xo"):
                found, self.reader = True, reader
                self.me = 1 if self.kind != "chess" or reader.light else -1
                seen = await self.look()
                position = seen and begin(self.kind, reader, facing(seen, self.me == 1) if self.kind == "chess" else seen)
                if position and position.moves():
                    self.position = position
                    self.me = position.turn if self.kind == "xo" else self.me
                    LOG.info("Game %s: board found, square %.0f px", self.kind, reader.grid.cell)
                    return
            looks = 0 if reader.grid else looks + 1
            if reader.grid and "cut" not in done and reader.grid.top + (reader.grid.size + 1) * reader.grid.cell > image.height:
                done.add("cut")  # Its last rows may be below the window
                await self.table.scroll((image.width // 2, image.height // 2))
                await asyncio.sleep(1.5)
                continue
            if not reader.grid and looks > 3 and len(done) < 8 and await self.enter(image, done):
                ends = time.monotonic() + FIND  # The next page may load as long
                await asyncio.sleep(1.5)
                continue
            if time.monotonic() > ends:
                raise DesktopError("desktop_game_middle" if found else "desktop_game_no_board")
            if not await self.clear() and not (found and await self.clear(EASY)):
                await asyncio.sleep(0.5)

    async def enter(self, image, done):
        """No board is in sight: press what leads to it, once each, or look further down the page. True: something was done."""
        rows, (across, down) = await self.table.session.reader.page() or (), self.table.corner
        named = [((b[0] + b[2]) // 2 - across, (b[1] + b[3]) // 2 - down, name) for role, name, b, _ in rows if role == "button"]
        data = BytesIO()
        image.convert("RGB").save(data, "BMP")
        links = [b for role, _, b, _ in rows if role == "hyperlink"]  # "Play" in a menu leads to another page
        drawn = [  # A game that draws its buttons lists none
            (x, y, box.text) for box in await ocr_elements.read_png_boxes(data.getvalue())
            for x, y in [(box.x + box.width // 2, box.y + box.height // 2)]
            if not any(b[0] <= x + across <= b[2] and b[1] <= y + down <= b[3] for b in links)
        ]
        for x, y, name in named + drawn:
            name = re.sub(r"^\W+|\W+$", "", name).casefold()
            if name not in done and (START.fullmatch(name) or LEVEL.fullmatch(name)) and 0 < x < image.width and 0 < y < image.height:
                done.add(name)
                LOG.info("Game %s: no board yet, a button that leads to it was pressed", self.kind)
                await self.table.click((x, y))
                return True
        if self.first and len(done) < 2 and not any(isinstance(d, str) for d in done):  # After a start button the board comes where that was
            done.add(len(done))
            LOG.info("Game %s: no board yet, looked further down", self.kind)
            await self.table.scroll((image.width // 2, image.height // 2))
            return True
        return False

    def spot(self, square):
        return self.reader.grid.middle(63 - square if self.kind == "chess" and self.me < 0 else square)

    async def wait(self, options, seconds):
        """The first of these boards that shows up, or None. options: {what is seen: position}"""
        ends, strange = time.monotonic() + seconds, None
        while time.monotonic() < ends:
            seen = await self.look()
            if seen in options:
                return options[seen]
            if seen is None or not self.differs(seen):
                strange = None
            else:
                strange = strange or time.monotonic()
                if time.monotonic() - strange > 1.2 and self.kind != "xo":
                    if likely := self.nearly(seen, options):
                        return likely
                    if len(self.differs(seen)) <= COVERED:
                        await self.clear()  # A box may hide where a piece came from
                        strange = None  # Or nothing has moved yet
                        continue
                if time.monotonic() - strange > LOST or time.monotonic() - strange > 2 and await self.told() is not None:
                    raise DesktopError("desktop_game_lost")
                if time.monotonic() - strange > 2 and not await self.clear():  # An advertisement may have pushed the board aside
                    await self.find_again()
            await asyncio.sleep(0.25)
        return None

    def differs(self, seen, board=None):
        """The squares that are not as on this board, or as in the present position, as far as they can be seen."""
        return [i for i, (a, b) in enumerate(zip(seen, board or self.position.seen())) if a not in (b, HIDDEN)]

    def nearly(self, seen, options):
        """The one board that explains every change, when something small lies over a square or two, such as "Check!"."""
        now, fits = self.position.seen(), []
        for board, position in options.items():
            wrong = self.differs(seen, board)
            changed = [i for i, (a, b) in enumerate(zip(board, now)) if a != b and seen[i] != HIDDEN]
            if changed and len(wrong) <= COVERED and not set(changed) & set(wrong):
                fits.append((len(wrong), position))
        fits.sort(key=lambda fit: fit[0])
        return fits[0][1] if len(fits) == 1 or fits and fits[0][0] < fits[1][0] else None

    async def clear(self, words=DECLINE):
        """Say no to a box over the board, or choose these words in it, so that the game can go on. True: something was pressed."""
        if self.closed >= 20:
            return False
        grid = self.reader and self.reader.grid
        across, down = self.table.corner
        for role, name, (left, top, right, bottom), _ in await self.table.session.reader.page() or ():
            if words is DECLINE and role not in ("button", "hyperlink") or not words.fullmatch(name.strip(" .!")):
                continue
            x, y = (left + right) // 2 - across, (top + bottom) // 2 - down
            if grid and not (0 < x - grid.left < grid.size * grid.cell and 0 < y - grid.top < grid.size * grid.cell):
                continue
            if self.pressed[name, x, y] >= 2 or not (0 < x < self.size[0] and 0 < y < self.size[1]):
                continue
            self.pressed[name, x, y] += 1
            self.closed += 1
            LOG.info("Game %s: a box over the board was %s", self.kind, "declined" if words is DECLINE else "answered")
            await self.table.click((x, y))
            await asyncio.sleep(0.5)
            return True
        return False

    async def told(self):
        """The result as the window says it: 1 won, 0 drawn, -1 lost, or None. Only words that came up since the start."""
        words = [name for _, name, *_ in await self.table.session.reader.page() or () if name not in self.before]
        return next((result for result, pattern in TOLD if any(len(w) < 80 and pattern.search(w) for w in words)), None)

    async def find_again(self):
        import numpy as np

        def work():
            pixels = np.asarray(self.table.picture().convert("RGB"), np.float32)
            return noughts(pixels) if self.kind == "xo" else checkered(pixels)

        self.reader.grid = await asyncio.to_thread(work) or self.reader.grid

    async def move(self):
        """Make the best move. False: the board did not take it."""
        move = await think(self.position, self.past)
        after = self.position.play(move)
        # The answer may come before the next look
        options = {after.seen(): after} | answers(after)
        if self.kind == "xo" and not any(self.position.seen()):  # On an empty board the site says who is X
            turned = boards.XO([-v for v in after.board], after.turn * -1)
            options |= {turned.seen(): turned} | {p.seen(): p for p in map(turned.play, turned.moves())}
        ends = time.monotonic() + LOST
        while True:  # Never click on something that lies over the board, such as an invitation to another game
            seen = await self.look()
            if seen and not set(self.differs(seen)) & set(move) and not any(seen[square] == HIDDEN for square in move):
                break
            if time.monotonic() > ends:
                raise DesktopError("desktop_game_lost")
            if not await self.clear():
                await asyncio.sleep(0.5)
        self.agent.notify("desktop_acting")
        spots = [self.spot(square) for square in move]
        crowned = self.kind == "chess" and move[1] // 8 in (0, 7) and abs(self.position.board[boards.INSIDE[move[0]]]) == boards.PAWN
        picture = await asyncio.to_thread(self.table.picture) if crowned else None
        await self.table.click(*spots[:2])
        if crowned:
            await self.crown(picture, spots[1])
        now = None
        for number in range(2, len(spots)):  # The piece has to arrive before its next jump
            halfway = self.position.play(move[:number])
            options = answers(halfway) | options  # Some sites end the turn after one jump
            now = await self.wait(options | {halfway.seen(): halfway}, 3)
            if now is None:  # Some sites take the whole chain at once: from the start to its end
                await self.table.click(spots[0], spots[-1])
                break
            if now is not halfway:
                break  # The site made the other jumps itself
            now = None
            await self.table.click(spots[number])
        now = now or await self.wait(options, 4)
        if now is None and crowned:
            await self.table.click(spots[1])
            now = await self.wait(options, 3)
        seen = now or await self.look()
        if now is None and (seen is None or self.differs(seen)):  # Something happened: the site took the move and is slow, or shows its result
            now = after if seen and not after.moves() else await self.wait(options, LOST)
        elif now is None and len(spots) == 2:  # Some boards only know dragging
            await self.table.drag(*spots)
            now = await self.wait(options, 3)
        if now is None:
            return False
        if self.kind == "xo" and now.board[move[0]] != self.me:
            self.me = -self.me
        self.past.append(json.dumps(after.pack()))
        self.position, self.moved = now, self.moved + 1
        self.agent.log.append(f"{self.kind} {self.moved}: {'-'.join(map(str, move))}")
        if self.agent.progress:
            self.agent.progress(self.agent.log[-1], self.moved, 0)
        return True

    async def crown(self, before, spot):
        """Take the queen when the site asks what the pawn becomes: she is the first one, or on the square itself."""
        await asyncio.sleep(1)
        after, cell = await asyncio.to_thread(self.table.picture), self.reader.grid.cell
        choices = await asyncio.to_thread(offered, before, after, cell)
        LOG.info("Game chess: a pawn is through, %d pieces to choose from", len(choices))
        near = [c for c in choices if max(abs(c[0] - spot[0]), abs(c[1] - spot[1])) < cell * 0.6]
        if choices:
            await self.table.click((near or choices)[0])

    async def play(self):
        """1 won, 0 drawn, -1 lost."""
        await self.sit_down()
        self.before = {name for _, name, *_ in await self.table.session.reader.page() or ()}
        try:
            return await self.moves()
        except DesktopError as error:
            if error.reason not in ("desktop_game_lost", "desktop_game_stuck") or (result := await self.told()) is None:
                raise
            return result

    async def moves(self):
        stuck = 0
        while self.position.moves():
            if self.position.turn == self.me and not stuck:
                if await self.move():
                    continue
                stuck = 1
                if self.moved:  # A board that no longer takes a legal move: the site has ended the game
                    raise DesktopError("desktop_game_stuck")
            # At the start the other side may be the one to begin
            waiting = self.position
            if stuck:
                waiting = type(waiting)(*waiting.pack())
                waiting.turn = -waiting.turn
            self.agent.notify("desktop_game_waiting")
            answer = await self.wait(answers(waiting), 30 if stuck else PATIENCE)
            if answer is None:
                raise DesktopError("desktop_game_stuck" if stuck else "desktop_game_silent")
            self.position, stuck = answer, 0
        return self.position.winner() * self.me


async def next_game(table, before):
    """Start another game with the button for it, first of all one that came up with the result."""
    await asyncio.sleep(2)  # The result is shown first
    hits = [
        (name in before, box)
        for role, name, box, _ in await table.session.reader.page() or ()
        if role in ("button", "hyperlink") and AGAIN.fullmatch(name.strip(" .!…"))
    ]
    if hits:
        left, top, right, bottom = min(hits, key=lambda hit: hit[0])[1]
        table.corner = (0, 0)
        await table.click(((left + right) // 2, (top + bottom) // 2))
    return bool(hits)


async def play(agent, session, kind, again="", table=None):
    """One game, or game after game: again is "won" (until one is won) or "on" (until the user stops it). "new": one, after the button for it."""
    if kind == "thai chess":
        raise DesktopError("desktop_game_thai_chess")
    table = table or Table(agent, session)
    if not table.session.target:
        table.session.target = apps.foreground()
    fresh = again != "new"
    if again == "new":  # The last one may still lie there, finished
        await next_game(table, set())
        again = ""
    tally = {1: 0, 0: 0, -1: 0}
    while True:
        game = Game(agent, table, kind)
        game.first = fresh and not sum(tally.values())
        agent.notify("desktop_game_board")
        try:
            result = await game.play()
        except DesktopError as error:
            if sum(tally.values()) and error.reason in ("desktop_game_middle", "desktop_game_no_board"):
                return "desktop_game_no_next", f"{tally[1]}-{tally[0]}-{tally[-1]}"  # Some sites ask for the opponent first
            raise
        tally[result] += 1
        LOG.info("Game %s over: %d after %d moves", kind, result, game.moved)
        if not again or again == "won" and result == 1:
            break
        if not await next_game(table, game.before) and kind == "xo":
            await table.click(game.spot(4))  # A board without such a button often starts again when it is clicked
    if sum(tally.values()) > 1:
        return "desktop_games_result", f"{tally[1]}-{tally[0]}-{tally[-1]}"
    return {1: "desktop_game_won", 0: "desktop_game_drawn", -1: "desktop_game_lost_result"}[result], str(game.moved)
