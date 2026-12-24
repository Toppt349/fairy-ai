"""Ask about what is on the screen: take a picture of it and keep it only until the answer is in.

The picture is written to a temporary file so the ordinary attachment path can read it, and the
file is deleted as soon as the question is answered, the chip is removed, or Fairy closes.
"""

import asyncio
import ctypes
import os
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QImage, QPainter, QPen

FOLDER = Path(tempfile.gettempdir()) / "fairy-ai-screens"
PREFIX = "screen-"
MAX_AGE = 3600  # Pictures left behind by a crash are removed after an hour
LOCAL_STATUS = "local_window"
WINDOW_LIMIT = 9_000_000


@dataclass(frozen=True)
class WindowTarget:
    handle: int
    pid: int
    title: str


def window_targets() -> list[WindowTarget]:
    from .apps import app_windows, window_pid

    if sys.platform != "win32":
        return []
    return [
        WindowTarget(handle, pid, title)
        for handle, (title, _) in app_windows().items()
        if (pid := window_pid(handle)) not in (0, os.getpid())
    ]


class BitmapHeader(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD),
        ("width", wintypes.LONG),
        ("height", wintypes.LONG),
        ("planes", wintypes.WORD),
        ("bits", wintypes.WORD),
        ("compression", wintypes.DWORD),
        ("image_size", wintypes.DWORD),
        ("x_pels", wintypes.LONG),
        ("y_pels", wintypes.LONG),
        ("colors", wintypes.DWORD),
        ("important", wintypes.DWORD),
    ]


def grab_window(target: WindowTarget) -> QImage | None:
    """Ask only the authorized window to paint to a private GDI bitmap. No desktop fallback."""
    from .apps import user32, window_pid

    if (
        sys.platform != "win32"
        or target.pid in (0, os.getpid())
        or window_pid(target.handle) != target.pid
    ):
        return None
    user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    user32.IsIconic.argtypes = (wintypes.HWND,)
    user32.IsWindowVisible.argtypes = (wintypes.HWND,)
    rect = wintypes.RECT()
    if (
        not user32.IsWindowVisible(target.handle)
        or user32.IsIconic(target.handle)
        or not user32.GetWindowRect(target.handle, ctypes.byref(rect))
    ):
        return None
    width, height = rect.right - rect.left, rect.bottom - rect.top
    if width <= 0 or height <= 0 or width * height > WINDOW_LIMIT:
        return None

    gdi = ctypes.WinDLL("gdi32", use_last_error=True)
    gdi.CreateCompatibleDC.argtypes = (wintypes.HDC,)
    gdi.CreateCompatibleDC.restype = wintypes.HDC
    gdi.CreateDIBSection.argtypes = (
        wintypes.HDC,
        ctypes.POINTER(BitmapHeader),
        wintypes.UINT,
        ctypes.POINTER(ctypes.c_void_p),
        wintypes.HANDLE,
        wintypes.DWORD,
    )
    gdi.CreateDIBSection.restype = wintypes.HBITMAP
    gdi.SelectObject.argtypes = (wintypes.HDC, wintypes.HANDLE)
    gdi.SelectObject.restype = wintypes.HANDLE
    gdi.DeleteObject.argtypes = (wintypes.HANDLE,)
    gdi.DeleteDC.argtypes = (wintypes.HDC,)
    user32.PrintWindow.argtypes = (wintypes.HWND, wintypes.HDC, wintypes.UINT)
    user32.PrintWindow.restype = wintypes.BOOL

    dc = gdi.CreateCompatibleDC(None)
    if not dc:
        return None
    bitmap = old = None
    try:
        bits = ctypes.c_void_p()
        header = BitmapHeader(ctypes.sizeof(BitmapHeader), width, -height, 1, 32)
        bitmap = gdi.CreateDIBSection(dc, ctypes.byref(header), 0, ctypes.byref(bits), None, 0)
        if not bitmap or not bits:
            return None
        old = gdi.SelectObject(dc, bitmap)
        if not old:
            return None
        size = width * height * 4
        ctypes.memset(bits, 0x16, size)
        if not user32.PrintWindow(target.handle, dc, 0):
            return None
        if window_pid(target.handle) != target.pid:
            return None
        buffer = ctypes.string_at(bits, size)
        if (
            len(
                {
                    buffer[offset : offset + 3]
                    for offset in range(0, size, max(4, (size // 512) & ~3))
                }
            )
            < 2
        ):
            return None
        return QImage(buffer, width, height, width * 4, QImage.Format.Format_RGB32).copy()
    finally:
        if old:
            gdi.SelectObject(dc, old)
        if bitmap:
            gdi.DeleteObject(bitmap)
        gdi.DeleteDC(dc)


async def capture_window(target: WindowTarget) -> QImage | None:
    """Keep the blocking Windows call outside Fairy and stop it on cancellation or timeout."""
    if sys.platform != "win32" or target.pid == os.getpid():
        return None
    # Launch the interpreter directly so cancellation kills the renderer, even in a venv.
    executable = Path(sys._base_executable).with_name("python.exe")
    launcher = Path(sys.executable).with_name("python.exe")
    try:
        process = await asyncio.create_subprocess_exec(
            str(executable),
            "-m",
            "fairy.screen_ask",
            str(target.handle),
            str(target.pid),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
            env=dict(os.environ, __PYVENV_LAUNCHER__=str(launcher)),
        )
    except OSError:
        return None
    try:
        async with asyncio.timeout(4):
            data, _ = await process.communicate()
    except TimeoutError:
        return None
    finally:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.wait()
    image = QImage.fromData(data, "PNG") if process.returncode == 0 and data else QImage()
    return None if image.isNull() else image


def screen_under_cursor():
    """The screen the mouse is on (the one the user is looking at), else the main one."""
    return QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()


def grab(screen=None) -> QImage | None:
    screen = screen or screen_under_cursor()
    if screen is None:
        return None
    image = screen.grabWindow(0).toImage()
    return None if image.isNull() else image


def pointer_view(image, x, y):
    """Compose context and magnified detail from one frame, in native pixels."""
    if not image.valid(x, y):
        return None
    image = image.copy()
    image.setDevicePixelRatio(1)
    w, h = min(280, image.width()), min(200, image.height())
    left = max(0, min(image.width() - w, x - w // 2))
    top = max(0, min(image.height() - h, y - h // 2))
    painter = QPainter(image)
    painter.setPen(QPen(QColor("#f42458"), 3))
    painter.drawEllipse(x - 12, y - 12, 24, 24)
    painter.end()
    full = image.scaled(900, 700, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    zoom = image.copy(left, top, w, h).scaledToWidth(420, Qt.SmoothTransformation)
    result = QImage(full.width() + zoom.width(), max(full.height(), zoom.height()), QImage.Format_RGB32)
    result.fill(Qt.black)
    painter = QPainter(result)
    painter.drawImage(0, 0, full)
    painter.drawImage(full.width(), 0, zoom)
    painter.end()
    return result


def grab_pointed(allowed):
    pos = QCursor.pos()
    screen = QGuiApplication.screenAt(pos)
    if screen is None or (allowed is not None and screen.name() not in allowed):
        return None
    rect = screen.geometry()
    image = grab(screen)
    if image is None:
        return None
    x = (pos.x() - rect.x()) * image.width() // rect.width()
    y = (pos.y() - rect.y()) * image.height() // rect.height()
    return screen.name(), image, x, y


def save(image: QImage) -> Path | None:
    """Write the picture as a JPEG in the temporary folder; None when it cannot be saved."""
    try:
        FOLDER.mkdir(parents=True, exist_ok=True)
        path = FOLDER / f"{PREFIX}{time.strftime('%H%M%S')}-{time.monotonic_ns() % 10**6}.jpg"
    except OSError:
        return None
    return (
        path
        if image.convertToFormat(QImage.Format.Format_RGB32).save(str(path), "JPEG", 88)
        else None
    )


def discard(path) -> None:
    try:
        Path(path).unlink(missing_ok=True)
    except OSError:
        pass


def sweep() -> None:
    """Delete old screen pictures that an earlier run did not get to remove."""
    try:
        for path in FOLDER.glob(PREFIX + "*.jpg"):
            if time.time() - path.stat().st_mtime > MAX_AGE:
                discard(path)
    except OSError:
        pass


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(1)
    image = grab_window(WindowTarget(int(sys.argv[1]), int(sys.argv[2]), ""))
    output = QBuffer()
    output.open(QIODevice.OpenModeFlag.WriteOnly)
    if image is None or not image.save(output, "PNG"):
        sys.exit(1)
    sys.stdout.buffer.write(bytes(output.data()))
