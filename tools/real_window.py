# ruff: noqa: E402, E701, E702, E731
"""The real Fairy window with a COPY of the user's data: types each request into the chat box, presses Enter, prints the answer.
Microphone is kept off. argv: seconds, requests..."""

import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
limit, goals = float(sys.argv[1]), sys.argv[2:]
from fairy.freefall._win32 import ensure_dpi_aware

ensure_dpi_aware()
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

real = Path(os.environ["LOCALAPPDATA"]) / "Fairy AI"
tmp = Path(tempfile.mkdtemp(prefix="fairywin"))
a = sqlite3.connect(f"file:{(real / 'fairy.sqlite3').as_posix()}?mode=ro", uri=True)
b = sqlite3.connect(tmp / "fairy.sqlite3")
a.backup(b)
b.execute(
    "update preferences set value='0' where name in ('voice_auto','voice_greet','voice_duplex','companion_voice')"
)
b.commit()
a.close()
b.close()
app = QApplication([])
app.setApplicationName("Fairy AI")
app.setStyle("Fusion")
app.setQuitOnLastWindowClosed(False)
from fairy import apps
from fairy.credentials import Credentials
from fairy.storage import Storage
from fairy.window import MainWindow

T = time.monotonic()
say = lambda *x: print(f"{time.monotonic() - T:5.1f}", *x, flush=True)
store = Storage(tmp / "fairy.sqlite3")
w = MainWindow(store, Credentials())
w.voice.start = lambda *a, **k: say("(microphone kept off)")
w.show()
w.raise_()
w.activateWindow()
QTest.qWait(500)
w.select_input_mode(True)
say("control mode, model", w.profile.model, "local", w.profile.local, "|", w.status.text())
if not w.profile.local:
    say("NOT LOCAL, stopping")
    os._exit(2)
threading.Thread(
    target=lambda: (time.sleep(limit + 12), print("HARD STOP", flush=True), os._exit(3)),
    daemon=True,
).start()


def wait(done, until):
    while not done() and time.monotonic() - T < until:
        QTest.qWait(60)
    return done()


for g in goals:
    if time.monotonic() - T > limit - 8:
        say("no time left for", g[:40])
        break
    w.show()
    w.raise_()
    w.activateWindow()
    apps.user32.SetForegroundWindow(int(w.winId()))
    w.input.setPlainText(g)
    w.input.setFocus()
    QTest.qWait(250)
    say("SEND", g[:60], "| front is Fairy", apps.foreground() == int(w.winId()))
    began = time.monotonic()
    QTest.keyClick(w.input, Qt.Key.Key_Return)
    QTest.qWait(80)
    k = w.worker
    seen = []
    if k is None:
        say("  no worker; status:", w.status.text())
        continue
    k.outcome.connect(lambda st, r: seen.append((st, str(r))))
    k.progress.connect(lambda p: say("   ", p if isinstance(p, str) else p))
    ok = wait(lambda: w.worker is None, limit)
    m = store.messages(w.conversation, limit=2)
    say(
        "  ANSWER" if ok else "  STILL RUNNING",
        f"{time.monotonic() - began:.1f}s",
        [(x.status, x.content[:260]) for x in m if x.role == "assistant"],
        "outcome",
        seen,
        "| status:",
        w.status.text()[:120],
    )
    if not ok:
        w.stop_response()
        wait(lambda: w.worker is None, limit + 5)
try:
    w.quit_fairy()
except Exception as e:
    say("quit", type(e).__name__)
QTest.qWait(700)
say("closed")
shutil.rmtree(tmp, ignore_errors=True)
os._exit(0)
