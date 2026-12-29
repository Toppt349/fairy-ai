"""What each step saw and where it pressed: one folder a job with pictures and a line of JSON for every step. On this PC only."""

import itertools
import json
import logging
import shutil
import time
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw

from .core.act.mapping import Mapping
from .core.redact import redact
from .targeting import SECRET, changed_pixels

LOG = logging.getLogger("fairy.desktop_control")
KEEP = 10  # Jobs


def marked(frame, xy, bounds=None):
    """The picture the step was chosen on, as JPEG, with a red circle at the real place of the press and a box around its control."""
    mapping = Mapping.for_frame(frame)
    with Image.open(BytesIO(frame.jpeg)) as image:
        image = image.convert("RGB")
    pen = ImageDraw.Draw(image)
    if spot := xy and mapping.to_shot(*xy):
        x, y = spot
        if bounds:
            left, top = mapping.to_shot(bounds[0], bounds[1]) or (0, 0)
            right, bottom = mapping.to_shot(bounds[2] - 1, bounds[3] - 1) or (image.width - 1, image.height - 1)
            pen.rectangle((left, top, max(left, right), max(top, bottom)), outline="orange", width=2)
        pen.ellipse((x - 16, y - 16, x + 16, y + 16), outline="red", width=4)
        pen.ellipse((x - 2, y - 2, x + 2, y + 2), fill="red")
    out = BytesIO()
    image.save(out, format="JPEG", quality=80)
    return out.getvalue()


class Trace:
    def __init__(self, root):
        root = Path(root)
        root.mkdir(parents=True, exist_ok=True)
        jobs = sorted(p for p in root.glob("20*-*") if p.is_dir())
        for old in jobs[: max(0, len(jobs) - KEEP + 1)]:
            shutil.rmtree(old, ignore_errors=True)
        now = time.strftime("%Y%m%d-%H%M%S")
        self.folder = next(p for n in itertools.count(1) if not (p := root / f"{now}-{n:02d}").exists())
        self.count = 0
        self.open = None  # The step still waiting for its picture afterwards

    def step(self, frame, cmd, aim, planner, before, error, latency_ms):
        """aim: (x, y), where it came from, and the control's rectangle. before: the step's own words, what was done until then,
        and how many steps were left. The picture is left out when a secret box is on the screen."""
        self.after(frame)
        self.count += 1
        secret = any(SECRET.search(item.name) for item in planner.elements)
        xy, source, bounds = aim or (None, "none", None)
        subgoal, done, left = before
        typed = cmd.verb == "type"
        self.open = frame, secret, {
            "step": self.count,
            "goal": redact(planner.agent.goal),
            "subgoal": redact(subgoal),
            "completed_steps": [] if secret else [redact(text) for text in done if not text.startswith("type ")],
            "remaining": left,
            "context_state": {"window": planner.session.target, "controls": len(planner.elements)},
            "action": f"type [{len(cmd.args.get('text', ''))} characters]" if typed else cmd.as_written.strip()[:200],
            "reason": "" if secret or not planner.chosen else f"{planner.chosen.role} {planner.chosen.name[:60]!r}",
            "coordinate": xy,
            "coordinate_source": source,
            "latency_ms": round(latency_ms),
            "warning": planner.warning or planner.click_feedback.strip(),
            "stuck_flag": bool(planner.warning or planner.misses >= 2),
            "error": "typing refused" if typed and error else error,
        }
        planner.warning = ""
        if not secret:
            self.write(f"{self.count:02d}-before.jpg", marked(frame, xy, bounds))

    def after(self, frame):
        """The screen as it is now is the result of the step before."""
        if not self.open or frame is None:
            return
        (before, secret, row), self.open = self.open, None
        row["pixel_diff"] = changed_pixels(before.jpeg, frame.jpeg)
        if not secret:
            self.write(f"{row['step']:02d}-after.jpg", frame.jpeg)
        self.write("steps.jsonl", (json.dumps(row, ensure_ascii=False) + "\n").encode())

    def write(self, name, data):
        self.folder.mkdir(exist_ok=True)  # Only now: a job without a step must not push out one with pictures
        with (self.folder / name).open("ab") as file:
            file.write(data)


def begin(root):
    """A full disk or a locked folder must not stop the job itself."""
    try:
        return Trace(root) if root else None
    except OSError as error:
        LOG.info("Freefall step pictures not kept: %s", type(error).__name__)
        return None
