"""Opt-in Windows smoke test. Only interact with this program's disposable editor."""

import asyncio
import ctypes
import sys
from contextlib import asynccontextmanager
from ctypes import wintypes
from pathlib import Path
from unittest.mock import AsyncMock, patch

from PIL import Image
from PySide6.QtWidgets import QApplication, QLineEdit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fairy import apps  # noqa: E402
from fairy.agent import Agent  # noqa: E402
from fairy.freefall.session import Session  # noqa: E402


async def main():
    qt = QApplication([])
    editor = QLineEdit()
    editor.setWindowTitle("Fairy Freefall input check")
    editor.resize(460, 90)
    editor.show()
    qt.processEvents()
    editor.windowHandle().requestActivate()
    editor.activateWindow()
    editor.setFocus()
    hwnd = int(editor.winId())
    api = ctypes.WinDLL("user32")
    api.WindowFromPoint.restype = wintypes.HWND
    api.WindowFromPoint.argtypes = [wintypes.POINT]
    editor.raise_()
    api.SetForegroundWindow(wintypes.HWND(hwnd))
    qt.processEvents()
    rect = wintypes.RECT()
    if not api.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect)):
        raise RuntimeError("Editor unavailable")
    pt = wintypes.POINT((rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2)

    def verify():
        if api.WindowFromPoint(pt) != hwnd:
            raise RuntimeError("Test window obscured")
        if apps.foreground() != hwnd:
            raise RuntimeError("Test window lost focus")
        if not editor.hasFocus():
            raise RuntimeError("Editor not focused")

    for _ in range(120):
        qt.processEvents()
        if apps.foreground() == hwnd and editor.hasFocus() and api.WindowFromPoint(pt) == hwnd:
            break
        await asyncio.sleep(0.025)
    verify()
    session = Session()
    session.target = hwnd
    original = session.backend.post

    def guarded(event):
        if event.kind not in {"key_up", "mouse_up"}:
            verify()
        original(event)

    async def pump():
        while True:
            qt.processEvents()
            await asyncio.sleep(0.003)

    session.backend.post = guarded
    task = asyncio.create_task(pump())
    try:
        await session.status()
        await session.call("Click", loc=[pt.x, pt.y])
        qt.processEvents()
        await asyncio.sleep(0.06)

        # Only a deterministic provider and synthetic frames reach the planner.
        class Model:
            turns = 0

            async def stream(self, messages, *, system=None):
                if system.startswith("Verify"):
                    yield "YES" if editor.text() == "Fairy ไทย 123" else "NO"
                    return
                self.turns += 1
                yield 'type "Fairy ไทย 123"\n' if self.turns == 1 else 'done "typed"\n'

        @asynccontextmanager
        async def connection():
            yield session

        agent = Agent("Type Fairy ไทย 123", Model(), lambda _: None)
        agent.connect = connection
        agent.confirm_action = AsyncMock(return_value=True)
        snapshot = f'Focused Window:\nDemo  0  Normal  460  90  {hwnd}\nOpened Windows:\nUI Tree:\n ├── window "Demo"'
        posted = asyncio.Event()

        def post(event):
            guarded(event)
            posted.set()

        session.backend.post = post
        with (
            patch.object(session.reader, "snapshot", AsyncMock(return_value=snapshot)),
            patch(
                "fairy.freefall.drive.grab",
                side_effect=lambda _: Image.new(
                    "RGB", (800, 600), "white" if posted.is_set() else "black"
                ),
            ),
        ):
            result, _ = await agent.run()
            assert result == "desktop_agent_done"
            agent.confirm_action.assert_awaited_once()
        await asyncio.sleep(0.15)
        if editor.text() != "Fairy ไทย 123":
            raise RuntimeError(f"Text mismatch, received {len(editor.text())} characters")
        await session.call("Shortcut", shortcut="ctrl+a")
        await asyncio.sleep(0.15)
        if editor.selectedText() != editor.text():
            raise RuntimeError("Selection mismatch")
        await session.status()
        print("PASS: Freefall click, Thai/English typing and Ctrl+A on owned editor")
    finally:
        task.cancel()
        session.release()
        editor.close()


if __name__ == "__main__":
    asyncio.run(main())
