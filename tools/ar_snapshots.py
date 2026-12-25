"""Pictures of the two AR views with made-up data, for design review.

Offscreen, a temporary profile, no real window is read and no camera is opened.

    python tools/ar_snapshots.py [--scale 1.5] [--themes dark,light] [--out FOLDER]
"""

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path


def settle(app, seconds=0.3):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--themes", default="dark")
    parser.add_argument("--out", default="")
    options = parser.parse_args()
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_SCALE_FACTOR"] = f"{options.scale:g}"
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter
    from PySide6.QtWidgets import QApplication

    from fairy.ar_screen import Overlay, Target
    from fairy.camera.ar_view import ArView
    from fairy.camera.objects import ObjectInfo, thai_name
    from fairy.core import Profile, Provider
    from fairy.credentials import Credentials
    from fairy.storage import Storage
    from fairy.window import MainWindow

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    out = Path(options.out or tempfile.mkdtemp(prefix="fairy-ar-"))
    out.mkdir(parents=True, exist_ok=True)
    taken = []

    def fake_screen() -> QImage:
        image = QImage(900, 560, QImage.Format.Format_ARGB32)
        image.fill(QColor("#EEF1F5"))
        p = QPainter(image)
        p.fillRect(0, 0, 900, 36, QColor("#2B3A4F"))
        p.setPen(QColor("#FFFFFF"))
        p.drawText(14, 24, "Notepad - notes.txt")
        for x, name in ((100, "Save"), (200, "Cancel"), (300, "Export")):
            p.fillRect(x, 80, 80, 30, QColor("#D8DEE8"))
            p.setPen(QColor("#222222"))
            p.drawText(x + 18, 100, name)
        p.end()
        return image

    def fake_camera() -> QImage:
        image = QImage(640, 480, QImage.Format.Format_RGB32)
        p = QPainter(image)
        gradient = QLinearGradient(0, 0, 640, 480)
        gradient.setColorAt(0, QColor("#5A6B7B"))
        gradient.setColorAt(1, QColor("#2A333D"))
        p.fillRect(0, 0, 640, 480, gradient)
        p.fillRect(140, 250, 90, 130, QColor("#C9B79C"))
        p.fillRect(380, 120, 150, 300, QColor("#8A6F5E"))
        p.end()
        return image

    for theme in [t.strip() for t in options.themes.split(",") if t.strip()]:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            store = Storage(Path(folder) / "review.sqlite3")
            store.save_settings(
                Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "review-model"), "th", theme
            )
            for name in ("reply_sound", "wake_sound", "music_island"):
                store.set_preference(name, "0")
            window = MainWindow(store, Credentials("FairyAI-ArReview"))
            window.motion_enabled = False
            window.show()

            # 1. Rings on the screen
            backdrop = fake_screen()
            for tag, targets in (
                ("one", [Target(100, 80, 80, 30, "Save", "button")]),
                ("many", [Target(100, 80, 80, 30, "Save", "button"), Target(300, 80, 80, 30, "Export", "button")]),
            ):
                overlay = Overlay(QRect(0, 0, 900, 560), targets, motion=False)
                overlay.show()
                settle(app, 0.1)
                layer = overlay.grab().toImage()
                canvas = backdrop.copy()
                p = QPainter(canvas)
                p.drawImage(0, 0, layer)
                p.end()
                path = out / f"screen-{tag}-{theme}-{options.scale:g}x.png"
                canvas.save(str(path))
                taken.append(str(path))
                overlay.close()

            # 2. Through the camera
            window.camera.state = "live"
            window.camera.vision.missing_for = lambda layer: []
            view = ArView(window)
            view.resize(900, 640)
            view.show()
            view.image = fake_camera()
            view.objects = [
                ObjectInfo(1, "cup", thai_name("cup"), 0.86, (0.22, 0.52, 0.36, 0.80), 9, True),
                ObjectInfo(2, "person", thai_name("person"), 0.93, (0.58, 0.23, 0.84, 0.88), 9, True),
            ]
            view.query = "แก้ว"
            view.caption = view.say_target()
            view.status.setText(window.t("ar_view_ready"))
            settle(app)
            path = out / f"camera-{theme}-{options.scale:g}x.png"
            view.grab().save(str(path))
            taken.append(str(path))

            # The same window with a translated text on the still
            from fairy.camera.ar_text import Block, Seen
            from fairy.translate_overlay import boxes_for

            said = {80: "บันทึก", 180: "ยกเลิก", 280: "ส่งออกไฟล์"}
            blocks = [Block("x", x + 38, 82, 52, 24, 20) for x in said]
            view.still = Seen(fake_screen(), blocks)
            pairs = list(zip(blocks, said.values(), strict=True))
            view.written = [(block, box) for block, box in zip(blocks, boxes_for(view.still.image, pairs), strict=True)]
            view.note = window.t("ar_text_done", n=3, m=3)
            view.refresh()
            settle(app)
            path = out / f"translated-{theme}-{options.scale:g}x.png"
            view.grab().save(str(path))
            taken.append(str(path))
            view.close()

            # 3. Hologram mode (a hand with a pinching thumb and index over the "this PC" card)
            from types import SimpleNamespace

            from fairy.camera.holo import HoloView

            holo = HoloView(window)
            holo.resize(1280, 720)
            holo.show()
            holo.image = fake_camera()
            hand_points = [(0.2 + 0.012 * (i % 5) + 0.02 * (i // 5), 0.62 - 0.045 * (i // 5) - 0.01 * (i % 5), 0.0) for i in range(21)]
            hand_points[4], hand_points[8] = (0.16, 0.42, 0.0), (0.17, 0.43, 0.0)
            holo.on_result(
                SimpleNamespace(
                    hands=[SimpleNamespace(points=hand_points, pinching=True, stable=None)],
                    objects=view.objects,
                )
            )
            from fairy.camera.holo import WindowCard
            from fairy.screen_ask import WindowTarget

            shot = fake_screen()
            card = WindowCard("window", "Notepad - notes.txt", 0.5, 0.62, w=452, h=300, target=WindowTarget(1, 1, "Notepad"))
            card.image, card.where = shot, (0, 0, shot.width(), shot.height())
            card.h = (card.w - 12) * shot.height() / shot.width() + 38
            holo.panels.append(card)
            holo.say("ดึง Notepad มาลอยแล้วค่ะ")
            holo.fill_panels()
            settle(app)
            path = out / f"holo-{theme}-{options.scale:g}x.png"
            holo.grab().save(str(path))
            taken.append(str(path))
            holo.release()
            holo.close()
            window.camera.state = "closed"
            window.close()
    print("\n".join(taken))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
