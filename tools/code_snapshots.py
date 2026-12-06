"""Pictures of Fairy's Code page with a made-up project and a made-up transcript, for design review.

Like ui_snapshots.py: offscreen, only Fairy's own widgets, temporary profile, nothing real is opened.

    python tools/code_snapshots.py [--scale 1.5] [--themes dark,light] [--out FOLDER]
"""

import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SIZES = ((1366, 768), (1920, 1080))
DIFF = (
    "--- a/app.py\n+++ b/app.py\n@@ -1,6 +1,9 @@\n def total(prices):\n-    return sum(prices)\n"
    "+    if not prices:\n+        return 0\n+    return round(sum(prices), 2)\n \n def main():\n     print(total([1, 2]))\n"
)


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
    options = parser.parse_args()
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_SCALE_FACTOR"] = f"{options.scale:g}"
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from PySide6.QtWidgets import QApplication

    from fairy.core import Profile, Provider
    from fairy.credentials import Credentials
    from fairy.storage import Storage
    from fairy.window import MainWindow

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    out = Path(options.out or tempfile.mkdtemp(prefix="fairy-code-"))
    out.mkdir(parents=True, exist_ok=True)
    taken = []
    for theme in [t.strip() for t in options.themes.split(",") if t.strip()]:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            project = Path(folder) / "shop-app"
            (project / "src").mkdir(parents=True)
            (project / "app.py").write_text(
                "def total(prices):\n    return sum(prices)\n", encoding="utf-8"
            )
            (project / "src" / "cart.py").write_text("x = 1\n", encoding="utf-8")
            (project / "README.md").write_text("# shop\n", encoding="utf-8")
            subprocess.run(["git", "init", "-q"], cwd=project, check=False)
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
                "code_root": str(project),
            }.items():
                store.set_preference(name, value)
            window = MainWindow(store, Credentials("FairyAI-CodeReview"))
            window.motion_enabled = False
            window.show()
            window.nav["code"].click()
            page = window.code_page
            for width, height in SIZES:
                tag = f"{theme}-{width}x{height}"
                window.resize(round(width / options.scale), round(height / options.scale))
                page.clear_feed()
                page.refresh_header()
                settle(app)

                def save(name):
                    settle(app)
                    path = out / f"{name}-{tag}-{options.scale:g}x.png"
                    window.grab().save(str(path))
                    taken.append(path.name)

                save("code-empty")
                from fairy.code_cards import UserCard

                page.add(UserCard("ช่วยแก้ฟังก์ชัน total ให้รับลิสต์ว่างได้ แล้วรันเทสต์"))
                page.handle(
                    {"type": "thought", "text": "ดูไฟล์ app.py ก่อนเพื่อเข้าใจว่า total ใช้ที่ไหนบ้าง"}
                )
                page.handle(
                    {
                        "type": "plan",
                        "steps": ["อ่าน app.py", "แก้ total ให้คืน 0 เมื่อว่าง", "รันเทสต์"],
                        "done": [0],
                    }
                )
                page.handle(
                    {
                        "type": "tool",
                        "id": 1,
                        "tool": "read",
                        "path": "app.py",
                        "start": 1,
                        "end": 12,
                    }
                )
                page.handle(
                    {
                        "type": "result",
                        "id": 1,
                        "ok": True,
                        "summary": "อ่านแล้ว 12 บรรทัด",
                        "output": "def total(prices):\n    return sum(prices)\n",
                    }
                )
                page.handle({"type": "tool", "id": 2, "tool": "search", "text": "total("})
                page.handle(
                    {
                        "type": "result",
                        "id": 2,
                        "ok": True,
                        "summary": "พบ 3 ที่",
                        "output": "app.py:1\nsrc/cart.py:9",
                    }
                )
                page.handle(
                    {
                        "type": "tool",
                        "id": 3,
                        "tool": "edit",
                        "path": "app.py",
                        "diff": DIFF,
                        "added": 3,
                        "removed": 1,
                        "new": False,
                        "test_file": False,
                    }
                )
                page.handle({"type": "decision", "id": 3, "state": "asking", "warn": False})
                save("code-edit-asking")
                page.handle({"type": "decision", "id": 3, "state": "applied"})
                page.handle(
                    {
                        "type": "result",
                        "id": 3,
                        "ok": True,
                        "summary": "แก้ app.py แล้ว (+3 −1)",
                        "output": "",
                    }
                )
                page.handle(
                    {"type": "tool", "id": 4, "tool": "run", "command": "python -m unittest -v"}
                )
                page.handle({"type": "decision", "id": 4, "state": "asking", "warn": True})
                save("code-command-asking")
                page.handle({"type": "decision", "id": 4, "state": "running"})
                page.handle(
                    {
                        "type": "result",
                        "id": 4,
                        "ok": False,
                        "summary": "ล้มเหลว (exit 1)",
                        "output": "FAIL: test_total_empty\nAssertionError: 0 != None\n" * 4,
                    }
                )
                page.handle(
                    {"type": "ask", "question": "จะให้แก้เทสต์ด้วยไหมคะ", "options": ["แก้เลย", "ไม่ต้อง"]}
                )
                page.scroll_to_end() if hasattr(page, "scroll_to_end") else None
                page.set_running(True)
                page.thinking.text = "กำลังรันคำสั่ง"
                save("code-running")
                page.set_running(False)
                from fairy.code_cards import Card
                from fairy.widgets import RenderedMessage

                answer = Card("ok")
                view = RenderedMessage()
                answer.column.addWidget(view)
                page.add(answer)
                view.display(
                    "แก้ `total` แล้วค่ะ ตอนนี้คืน `0` เมื่อรายการว่าง\n\n- เพิ่มการตรวจลิสต์ว่างใน `app.py`\n- เทสต์ยังล้มที่ `test_total_empty` เพราะเทสต์คาดว่าเป็น `None`\n\nอยากให้แก้เทสต์ให้ตรงไหมคะ",
                    markdown=True,
                )
                save("code-feed")
                page.history_button.click()
                save("code-history")
                page.files_button.click()
            window.close()
            store.close()
    (out / "index.txt").write_text("\n".join(taken) + "\n", encoding="utf-8")
    print(out)
    print("\n".join(taken))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
