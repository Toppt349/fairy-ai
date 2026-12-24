"""Pictures of Fairy's own windows for design review: the main window and Fairy Island, in a few states.

Only Fairy's widgets are drawn (``QWidget.grab``), on Qt's offscreen platform, so nothing appears on the desktop and no
other window of the user's is ever captured. The data is a temporary, made-up profile: the user's real settings,
conversations and keys are never opened.

Usage (one run per scale, because Qt reads the scale when it starts):

    python tools/ui_snapshots.py                       # 100 %, both themes, 1366x768 and 1920x1080
    python tools/ui_snapshots.py --scale 1.5
    python tools/ui_snapshots.py --out D:/somewhere --themes dark

The pictures go to %LOCALAPPDATA%/Fairy AI/UI review/<date-time>/ unless --out says otherwise, with a list of what was
captured in index.txt.
"""

import argparse
import os
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

SIZES = ((1366, 768), (1920, 1080))
REPLY = (
    "พักสายตาง่าย ๆ สามข้อค่ะ\n\n"
    "1. ทุก 20 นาที มองไกล 20 ฟุตนาน 20 วินาที\n"
    "2. กะพริบตาบ่อย ๆ\n"
    "3. ปรับแสงจอให้ใกล้กับแสงในห้อง"
)


def arguments():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--scale", type=float, default=1.0, help="Screen scale, e.g. 1.0 or 1.5")
    parser.add_argument("--themes", default="dark,light", help="Comma-separated: dark, light")
    parser.add_argument("--out", default="", help="Folder for the pictures")
    parser.add_argument("--glass", default="off", help="Glass finish: clear, frosted or off")
    return parser.parse_args()


def settle(app, seconds=0.4):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def main() -> int:
    options = arguments()
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_SCALE_FACTOR"] = f"{options.scale:g}"
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

    from PySide6.QtWidgets import QApplication

    from fairy import local_llm
    from fairy.core import Message, Profile, Provider
    from fairy.credentials import Credentials
    from fairy.model_files import Library, load_catalog
    from fairy.storage import Storage
    from fairy.window import MainWindow

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    base = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "Fairy AI" / "UI review"
    out = Path(options.out) if options.out else base / stamp
    out.mkdir(parents=True, exist_ok=True)
    taken: list[str] = []

    def save(widget, name):
        settle(app)
        picture = widget.grab()
        path = out / f"{name}-{options.scale:g}x.png"
        if picture.isNull() or not picture.save(str(path)):
            print("could not capture", name, file=sys.stderr)
            return
        taken.append(f"{path.name}  {picture.width()}x{picture.height()} px")

    for theme in [t.strip() for t in options.themes.split(",") if t.strip()]:
        with tempfile.TemporaryDirectory() as folder:
            # The models page shows an empty library, not the models of this PC.
            local_llm._shared = local_llm.LocalEngine(
                Library(Path(folder) / "Fairy AI"), load_catalog()
            )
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
                "camera_permission": "never",  # A picture of the page, never of the camera
            }.items():
                store.set_preference(name, value)
            store.set_preference("card_style", options.glass)
            window = MainWindow(store, Credentials(f"FairyAI-Review-{stamp}"))
            window.motion_enabled = False
            window.show()
            island = window.island
            for width, height in SIZES:
                tag = f"{theme}-{width}x{height}"
                window.resize(round(width / options.scale), round(height / options.scale))
                window.switch_page(0)
                save(window, f"main-home-{tag}")
                conversation, response = store.begin_turn(None, "แนะนำวิธีพักสายตาหน่อย")
                store.finish_turn(response, REPLY, "complete")
                window.conversation = conversation
                window.render_chat()
                window.switch_page(1)
                save(window, f"main-chat-{tag}")
                window.add_message(Message("user", "แล้วควรพักนานแค่ไหน"))
                window.show_typing(window.add_message(Message("assistant", "", "active")))
                window.scroll_to_end()
                save(window, f"main-chat-waiting-{tag}")
                window.render_chat()
                from fairy.asking import Question

                narrow = window.add_message(Message("assistant", "เลือกอันไหนคะ", "complete"))
                window.show_question(
                    narrow,
                    Question(
                        "เลือกอันไหนคะ",
                        (
                            "เปิดโฟลเดอร์ดาวน์โหลดแล้วเรียงไฟล์ตามวันที่",
                            "ค้นหาไฟล์รายงานประจำเดือน",
                            "ยกเลิก",
                            "อย่างอื่น",
                        ),
                        "",
                    ),
                )
                window.scroll_to_end()
                save(window, f"main-chat-question-{tag}")
                window.render_chat()
                for route in ("usage", "bench"):
                    window.navigate(route)
                    save(window, f"main-{route}-{tag}")
                if tag.endswith("1366x768"):
                    for route, dialog_name in (("hardware", "Hardware"), ("activity", None)):
                        from fairy.workspace import Hardware

                        box = Hardware(window) if route == "hardware" else window.activity_dialog()
                        box.show()
                        save(box, f"dialog-{route}-{theme}")
                        box.close()
                        box.deleteLater()
                from fairy.tool_check import ToolCheckDialog

                check = ToolCheckDialog(window)
                check.show()
                for _ in range(400):
                    if check.worker is None:
                        break
                    time.sleep(0.03)
                    app.processEvents()
                save(check, f"dialog-toolcheck-{tag}")
                check.close()
                if "teach" in window.nav:
                    window.nav["teach"].click()
                    window.teach_page.map.boxes["persona"].click()
                    save(window, f"main-teach-{tag}")
                if "code" in window.nav:
                    window.nav["code"].click()
                    save(window, f"main-code-{tag}")
                if "vision" in window.nav:
                    window.nav["vision"].click()
                    save(window, f"main-vision-{tag}")
                    page = getattr(window, "vision_page", None)
                    bar = page.page_scroll.verticalScrollBar() if page is not None else None
                    if bar is not None and bar.maximum() > 0:  # Stacked: also show the lower part
                        settle(app)
                        bar.setValue(bar.maximum())
                        save(window, f"main-vision-lower-{tag}")
                        bar.setValue(0)
            window.open_settings()
            page = window.settings_page
            tabs = [tab for tab, *_ in page.TABS]  # What the first section is divided into
            for key in [*tabs, *(key for key in page.index_buttons if key != "models")]:
                page.show_section(key)
                save(window, f"settings-{key}-{theme}")
            window.close_settings()
            island.expand(False)
            save(island, f"island-idle-{theme}")
            island.expand(True)
            save(island, f"island-open-{theme}")
            island.set_state("waiting")
            save(island, f"island-thinking-{theme}")
            island.begin_reply()
            island.append_reply(REPLY)
            island.finish_reply("complete", tail="")
            island.set_state("complete")
            island.expand(True)
            save(island, f"island-reply-{theme}")
            island.expand(False)
            save(island, f"island-complete-pill-{theme}")
            island.set_state("error")
            save(island, f"island-error-pill-{theme}")
            from fairy.asking import Question

            island.set_state("idle")
            for name, answers in (
                ("short", ("ใช่", "ไม่")),
                (
                    "long",
                    (
                        "เปิดโฟลเดอร์ดาวน์โหลดแล้วเรียงไฟล์ตามวันที่แก้ไขล่าสุด",
                        "ค้นหาไฟล์ที่ชื่อมีคำว่ารายงานประจำเดือนในทุกโฟลเดอร์",
                        "ยกเลิก",
                        "อย่างอื่น",
                        "อีกอย่าง",
                    ),
                ),
            ):
                question = Question("เอาแบบไหนคะ", answers, "")
                island.begin_reply()
                island.append_reply("เอาแบบไหนคะ")
                island.finish_reply("complete", tail="", question=question)
                save(island, f"island-question-{name}-{theme}")
                island.clear_question()
            island.say_notice(
                "บันทึกขั้นตอน “เปิดเครื่องคิดเลข” แล้วค่ะ (3 ขั้น) สั่งซ้ำได้ด้วย “ทำขั้นตอน เปิดเครื่องคิดเลข”"
            )
            save(island, f"island-notice-long-{theme}")
            island.clear_notice()
            voice = window.voice
            voice.armed, voice.state = True, "listening"
            voice.listening_since = time.monotonic()
            island.sync()
            save(island, f"island-listening-pill-{theme}")
            voice.armed, voice.state = False, "off"
            window.camera.state = "live"  # Only the rim's colour is drawn: no camera is opened
            island.sync()
            save(island, f"island-camera-pill-{theme}")
            window.camera.state = "closed"
            island.sync()
            window.close()
            store.close()
    (out / "index.txt").write_text(
        f"Fairy UI review {stamp}, scale {options.scale:g}\n" + "\n".join(taken) + "\n",
        encoding="utf-8",
    )
    print(out)
    print("\n".join(taken))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
