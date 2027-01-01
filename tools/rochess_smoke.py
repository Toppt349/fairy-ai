"""Opt-in test of one Fairy opening move on a visible RoChess bot board."""

import argparse
import asyncio
import logging
import re
import sys
import tempfile
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fairy import apps, ocr_elements  # noqa: E402
from fairy.freefall import boards, games, resume  # noqa: E402
from fairy.freefall.session import Session  # noqa: E402


async def check(bot, play):
    session = Session()
    session.target = apps.foreground()
    if not session.target or apps.window_title(session.target) != "Roblox":
        raise SystemExit("Roblox must be in front")
    agent = SimpleNamespace(goal="play chess", notify=lambda *_: None, point=lambda *_: None, pause=None, log=[], progress=None)
    table = games.Table(agent, session)
    table.roblox = True
    try:
        await session.status()
        image = table.picture()
        data = BytesIO()
        image.save(data, "BMP")
        boxes = await ocr_elements.read_png_boxes(data.getvalue())
        labels = [b.text.strip() for b in boxes]
        if not any(re.fullmatch(r"vs\.?\s+" + re.escape(bot), label, re.I) for label in labels):
            raise SystemExit("Expected bot heading missing")
        if not any(label.lower() == "hint" for label in labels):
            raise SystemExit("Practice controls missing")
        game = games.Game(agent, table, "chess")
        await game.sit_down(begun=True)
        if game.bottom != 1 or game.position.pack() != boards.Chess().pack() or await game.look() != boards.Chess().seen():
            raise SystemExit("Expected initial position, White below")
        print("Bot and starting position confirmed", game.spot(51), game.spot(35))
        if play:
            if not await game.move():
                raise SystemExit("No verified move")
            print("Verified", agent.log)
            reply = game.position if game.position.turn == 1 else await game.wait(games.answers(game.position), 5)
            print("Bot reply verified:", reply is not None)
    finally:
        session.release()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bot", required=True)
    parser.add_argument("--play-one", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    with tempfile.TemporaryDirectory() as root, patch.object(resume, "data_dir", lambda: Path(root)):
        asyncio.run(check(args.bot, args.play_one))
