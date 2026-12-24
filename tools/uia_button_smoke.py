"""Opt-in Windows UIA test. Only invoke the two buttons in our own child process."""

import asyncio
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def fixture(index):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import QApplication, QHBoxLayout, QPushButton, QWidget

    app = QApplication([])
    if not 0 <= index < len(app.screens()):
        print("unavailable", flush=True)
        return
    window = QWidget()
    window.setWindowTitle("Fairy UIA fixture")
    layout = QHBoxLayout(window)
    count = 0

    def clicked(name):
        nonlocal count
        count += 1
        print(name, flush=True)
        if count == 3:
            QTimer.singleShot(150, app.quit)

    for label in ("Left", "Right"):
        button = QPushButton(label)
        button.setObjectName("fixture" + label)
        if hasattr(button, "setAccessibleIdentifier"):
            button.setAccessibleIdentifier("fixture" + label)
        button.clicked.connect(lambda checked=False, name=label: clicked(name))
        layout.addWidget(button)
    window.resize(360, 80)
    window.move(app.screens()[index].availableGeometry().center() - window.rect().center())
    window.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    window.show()

    def ready():
        if window.screen() != app.screens()[index]:
            app.quit()
            return
        print(int(window.winId()), os.getpid(), flush=True)

    QTimer.singleShot(300, ready)
    QTimer.singleShot(12000, app.quit)
    app.exec()


async def test(index):
    from fairy import apps, uia
    from fairy.agent import screen_state

    child = await asyncio.create_subprocess_exec(
        sys.executable, __file__, "--fixture", str(index), stdout=subprocess.PIPE
    )
    try:
        async with asyncio.timeout(10):
            ready = await child.stdout.readline()
            if ready.strip() == b"unavailable":
                print(f"SKIP display {index} is not connected")
                return
            if not ready:
                raise RuntimeError("Test window could not start on requested display")
            hwnd, pid = map(int, ready.split())

            def check():
                if child.returncode is not None or apps.window_pid(hwnd) != pid:
                    raise RuntimeError("Test window no longer owned by the fixture")

            check()
            # Isolate only the root lookup so this test never needs to grab user focus.
            from types import SimpleNamespace

            api = uia.Internal().library()

            def root():
                check()
                return api.ControlFromHandle(hwnd)

            reader = uia.Internal(
                SimpleNamespace(
                    GetForegroundControl=root,
                    GetRootControl=lambda: SimpleNamespace(GetChildren=lambda: [root()]),
                    UIAutomationInitializerInThread=api.UIAutomationInitializerInThread,
                )
            )
            for expected in ("Right", "Left", "Right"):
                check()
                tree = await asyncio.to_thread(reader._guarded, reader._snapshot)
                check()
                buttons = [
                    e
                    for e in screen_state(tree or "")[2]
                    if e.role == "button" and e.name == expected
                ]
                if len(buttons) != 1 or not buttons[0].automation_id:
                    raise RuntimeError("Missing unique test AutomationId")
                hit = buttons[0]
                receipt = await reader.invoke_exact(
                    expected,
                    hit.x,
                    hit.y,
                    pid,
                    check,
                    automation_id=hit.automation_id,
                    hwnd=hwnd,
                    bounds=hit.bounds,
                )
                if not receipt:
                    raise RuntimeError(f"UIA receipt {receipt} for {hit}")
                if (await child.stdout.readline()).strip().decode() != expected:
                    raise RuntimeError("Unexpected button")
                print(index, hit.automation_id, hit.bounds, "OK")
            await child.wait()
    finally:
        if child.returncode is None:
            child.terminate()
        await child.wait()


if __name__ == "__main__":
    if "--fixture" in sys.argv:
        fixture(int(sys.argv[-1]))
    elif os.name == "nt":
        asyncio.run(test(int(sys.argv[1]) if len(sys.argv) > 1 else 0))
