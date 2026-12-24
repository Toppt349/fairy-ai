"""How often a local model points at the right control. Uses drawn screens only: no mouse, keyboard or capture.

    .\\.venv\\Scripts\\python.exe tools\\click_bench.py MODEL [--space pixels|norm1000] [--tokens N] [--no-zoom] [--limit N]

Each screen is 1920x1080 and goes through the real Drive planner without UI Automation elements, as in a canvas,
game or remote desktop; --elements adds them, as in ordinary apps. A hit is a point inside the control's rectangle.
"""

import argparse
import asyncio
import os
import random
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image  # noqa: E402
from PySide6.QtCore import QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from fairy import local_llm  # noqa: E402
from fairy.agent import Element  # noqa: E402
from fairy.core import DEFAULT_ENDPOINTS, FairyError, Message, Profile, Provider  # noqa: E402
from fairy.desktop_errors import DesktopError  # noqa: E402
from fairy.freefall import drive  # noqa: E402
from fairy.freefall.core.brain.prompt import build_context, system_prompt  # noqa: E402
from fairy.freefall.core.capture.gate import downscale, encode_jpeg  # noqa: E402
from fairy.freefall.core.commands import LineParser  # noqa: E402
from fairy.freefall.core.types import Frame  # noqa: E402
from fairy.providers import ChatProvider  # noqa: E402

SIZE = (1920, 1080)
WORDS = (
    "Save Open Export Import Print Share Settings Profile Search Filter Refresh Upload Download Archive Rename "
    "Duplicate Preview Publish History Help บันทึก เปิดไฟล์ ส่งออก พิมพ์ แชร์ ตั้งค่า ค้นหา รีเฟรช ดาวน์โหลด อัปโหลด "
    "แก้ไข คัดลอก ดูตัวอย่าง ประวัติ ช่วยเหลือ"
).split()


def screen(seed):
    """A made-up window: menu bar, side list, a table and a toolbar. Returns the picture and {label: rectangle}."""
    rng = random.Random(seed)
    names = rng.sample(WORDS, 30)
    dark = seed % 2
    ink, paper, panel = ("#e8e8e8", "#1f2227", "#2d3138") if dark else ("#202020", "#fafafa", "#e6e9ee")
    image = QImage(*SIZE, QImage.Format.Format_RGB888)
    image.fill(QColor(paper))
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    boxes = {}

    def put(rect, size, fill=panel):
        name = names.pop()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(fill))
        p.drawRoundedRect(rect, 4, 4)
        p.setPen(QColor(ink))
        p.setFont(QFont(["Segoe UI", "Leelawadee UI"], size))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, name)
        boxes[name] = (rect.left(), rect.top(), rect.right() + 1, rect.bottom() + 1)

    for i in range(8):
        put(QRect(8 + i * 104, 4, 98, 24), 9)
    for i in range(8):
        put(QRect(12, 90 + i * 46, 200, 36), 11)
    for i in range(6):
        put(QRect(1240 + i * 112, 60, 104, 28), 10)
    for i in range(8):
        x, y = rng.randrange(260, 1700), 140 + i * 110
        w = rng.choice((84, 110, 150))
        put(QRect(x, y, w, rng.choice((22, 28, 36))), 10)
    p.end()
    return Image.frombytes("RGB", SIZE, bytes(image.constBits()), "raw", "RGB", image.bytesPerLine()), boxes


async def ask(provider, picture, goal, args, controls=()):
    """One planner turn on this picture. Returns the desktop point it would click, or None."""
    session = SimpleNamespace(
        boxes=[(0, 0, *SIZE)], displays=["d"], target=7, check=lambda: None,
        call=AsyncMock(return_value=""), browser_binding=None,
    )  # fmt: skip
    agent = SimpleNamespace(
        provider=provider, goal=goal, steps=[], notify=lambda *_: None, language="th",
        drive_options={"drive_json": args.format},
    )
    planner = drive.Planner(agent, session)
    if args.space:
        planner.coordinate_space = args.space
    if args.no_zoom:
        planner.refine_click = AsyncMock(side_effect=lambda line, frame: line)
    small = downscale(picture, args.edge)
    frame = Frame(encode_jpeg(small), *small.size, 0, display=drive.capture_geometry(session.boxes))
    frame.meta["foreground"] = 7
    system = system_prompt(planner.coordinate_space, platform="windows", app_client=True, draw=False)
    context = build_context(
        task=goal, frame=frame, turn=1, max_turns=12, held="none", confirmed=[], feedback=[], space=planner.coordinate_space
    )
    parser = LineParser(width=frame.width, height=frame.height, space=planner.coordinate_space)
    with (
        patch.object(drive, "grab", lambda boxes: picture),
        patch.object(drive.apps, "foreground", lambda: 7),
        patch.object(drive.displays, "list_displays", lambda: ["d"]),
        patch.object(drive, "focused_boxes", lambda boxes, hwnd: boxes),
        patch.object(drive, "snapshot_text", lambda raw: raw),
        patch.object(drive, "screen_state", lambda *_: ("Demo", "", list(controls))),
        patch.object(drive.targeting, "ocr_hints", AsyncMock(return_value=[])),
    ):
        reply = []
        messages = [Message("system", system), Message("user", context)]
        async for part in planner.stream(messages, images=[frame], max_tokens=256):
            reply.append(part)
            for cmd in parser.feed(part):
                if getattr(cmd, "verb", "") in ("click", "double"):
                    return drive.Mapping.for_frame(frame).to_global(cmd.args["x"], cmd.args["y"]), "".join(reply)
    return None, "".join(reply)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model")
    parser.add_argument("--space", choices=("pixels", "norm1000"))
    parser.add_argument("--tokens", type=int, help="least image tokens given to the engine")
    parser.add_argument("--format", choices=("auto", "json", "lines"), default="auto", help="action format, as in Settings")
    parser.add_argument("--no-zoom", action="store_true")
    parser.add_argument("--edge", type=int, default=1280, help="long side of the picture sent")
    parser.add_argument("--elements", action="store_true", help="list the controls, as Windows UI Automation does")
    parser.add_argument("--thai", action="store_true", help="only Thai labels")
    parser.add_argument("--limit", type=int, default=24)
    parser.add_argument("--show", action="store_true", help="print each answer")
    args = parser.parse_args()
    QApplication.instance() or QApplication([])
    for file in ("segoeui.ttf", "LeelawUI.ttf"):
        QFontDatabase.addApplicationFont(str(Path(os.environ["SystemRoot"], "Fonts", file)))
    if args.tokens:
        plain = local_llm.server_args
        local_llm.server_args = lambda *a, **k: [*plain(*a, **k), "--image-min-tokens", str(args.tokens)]
    provider = ChatProvider(Profile(Provider.FAIRY, DEFAULT_ENDPOINTS[Provider.FAIRY], args.model))
    provider.kind, provider.effort = "control", "none"
    hit = miss = none = 0
    seconds, off = [], []
    try:
        await provider.ready()
        print("device", local_llm.shared().stats())
        for index in range(args.limit):
            picture, boxes = screen(index // 4)
            name = random.Random(index).choice(sorted(n for n in boxes if not args.thai or not n.isascii()))
            left, top, right, bottom = boxes[name]
            controls = [
                Element((b[0] + b[2]) // 2, (b[1] + b[3]) // 2, "button", n, bounds=b) for n, b in boxes.items()
            ] if args.elements else []  # fmt: skip
            started = time.perf_counter()
            try:
                spot, raw = await ask(provider, picture, f'คลิก "{name}"', args, controls)
            except (FairyError, DesktopError, TimeoutError) as exc:  # A failed turn counts as no click
                spot, raw = None, repr(exc)
            seconds.append(time.perf_counter() - started)
            if spot is None:
                none += 1
            else:
                inside = left <= spot[0] < right and top <= spot[1] < bottom
                hit, miss = hit + inside, miss + (not inside)
                off.append(max(abs(spot[0] - (left + right) / 2), abs(spot[1] - (top + bottom) / 2)))
            if args.show:
                print(name, (left, top, right, bottom), spot, repr(raw[:120]))
    finally:
        local_llm.shared().close()
    off.sort()
    print(
        f"{args.model} space={args.space or 'auto'} format={args.format} tokens={args.tokens} zoom={not args.no_zoom} edge={args.edge} thai={args.thai} elements={args.elements}: "
        f"hit {hit}/{args.limit}, wrong {miss}, no click {none}, "
        f"median error {off[len(off) // 2] if off else 0:.0f}px, {sum(seconds) / len(seconds):.1f}s each"
    )


if __name__ == "__main__":
    asyncio.run(main())
