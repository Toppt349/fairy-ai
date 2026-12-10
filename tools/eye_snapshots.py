"""Pictures of the eye's bigger moments (awake, drowsy, asleep, glitch, swaying, squashed) and what a frame costs.

    .\\.venv\\Scripts\\python.exe tools\\eye_snapshots.py OUTPUT.png
"""

import os
import sys
from time import perf_counter
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from fairy.eye_acts import Body  # noqa: E402
from fairy.eye_motion import AnimatedEye  # noqa: E402

MOMENTS = (
    ("awake", Body()),
    ("drowsy", Body(lid=0.35)),
    ("asleep", Body(lid=0.88)),
    ("glitch", Body(glitch=1.0)),
    ("sway", Body(tilt=6.0, sway=1.0)),
    ("land", Body(squash=(1.12, 0.82))),
)


def main() -> None:
    app = QApplication.instance() or QApplication([])
    out = sys.argv[1] if len(sys.argv) > 1 else "eye-moments.png"
    fake = SimpleNamespace(
        worker=None, motion_enabled=True, quality="Premium",
        colors=SimpleNamespace(danger="#ff5566", accent="#31d4ff"), playing_track=lambda: None,
    )
    parent = QWidget()
    parent.resize(1, 1)
    sheet = QImage(6 * 190, 2 * 200, QImage.Format.Format_ARGB32)
    sheet.fill(QColor(12, 18, 36))
    painter = QPainter(sheet)
    painter.setPen(QColor("white"))
    painter.setFont(QFont("Segoe UI", 9))
    for row, size in enumerate((160, 40)):
        for column, (name, body) in enumerate(MOMENTS):
            eye = AnimatedEye(parent, fake, interactive=size < 60)
            eye.resize(size, size)
            eye.alive.stop()
            eye.body = body
            eye.show()
            app.processEvents()
            painter.drawImage(column * 190 + 15, row * 200 + 10, eye.grab().toImage())
            painter.drawText(column * 190 + 15, row * 200 + 190, f"{name} {size}px")
            eye.close()
    painter.end()
    sheet.save(out)
    eye = AnimatedEye(parent, fake)
    eye.resize(160, 160)
    eye.show()
    eye.alive.stop()
    for label, on in (("acts off", False), ("acts on", True)):
        eye.acts_on = on
        eye.acts_prefs_at = float("inf")  # Keep what was set here
        start = perf_counter()
        for _ in range(300):
            eye.live()
            eye.grab()
        print(f"{label}: {(perf_counter() - start) / 300 * 1000:.2f} ms per frame (update + paint, offscreen)")
    print("saved", out, Qt.AlignmentFlag.AlignLeft is not None)


if __name__ == "__main__":
    main()
