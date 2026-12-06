"""Pictures of the "feelings and habits" window with made-up feelings, for design review.

Offscreen, a temporary profile, nothing real is opened.

    python tools/mind_snapshots.py [--scale 1.5] [--themes dark,light] [--out FOLDER] [--off]
"""

import argparse
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path


def settle(app, seconds=0.4):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--themes", default="dark")
    parser.add_argument("--out", default="")
    parser.add_argument("--off", action="store_true", help="draw it with the feelings switched off")
    options = parser.parse_args()
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_SCALE_FACTOR"] = f"{options.scale:g}"
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from PySide6.QtWidgets import QApplication

    from fairy.core import Profile, Provider
    from fairy.credentials import Credentials
    from fairy.mind_ui import MindDialog
    from fairy.storage import Storage
    from fairy.window import MainWindow

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    out = Path(options.out or tempfile.mkdtemp(prefix="fairy-mind-"))
    out.mkdir(parents=True, exist_ok=True)
    taken = []
    for theme in [t.strip() for t in options.themes.split(",") if t.strip()]:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            store = Storage(Path(folder) / "review.sqlite3")
            store.save_settings(
                Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "review-model"),
                "th",
                theme,
            )
            for name, value in {
                "reply_sound": "0",
                "wake_sound": "0",
                "music_island": "0",
                "mind_on": "0" if options.off else "1",
            }.items():
                store.set_preference(name, value)
            window = MainWindow(store, Credentials("FairyAI-MindReview"))
            window.motion_enabled = False
            window.show()
            now = datetime.now()
            for words, ago in (("สวัสดี", 9), ("เก่งมากเลย 555 ตรง ๆ นะ ทำไมถึงเป็นแบบนี้?", 8)):
                window.mind.heard(words, now - timedelta(hours=ago))
            window.mind.finished(False, now - timedelta(hours=1))
            for days in (3, 2, 1):
                window.habits.note("Google Chrome", now - timedelta(days=days))
                window.habits.note("Notepad", now - timedelta(days=days))
            dialog = MindDialog(window)
            dialog.show()
            dialog.resize(dialog.width(), 1500)  # Tall, to see every card at once
            settle(app)
            tag = f"{theme}{'-off' if options.off else ''}"
            path = out / f"mind-{tag}-{options.scale:g}x.png"
            dialog.grab().save(str(path))
            taken.append(str(path))
            dialog.close()
            window.close()
    print("\n".join(taken))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
