"""Fast-path answers that Windows itself can give, so no screen reading or mouse is needed.

Per-app volume goes through the Windows audio sessions (pycaw) and the selected file in File Explorer
through the Shell windows (pywin32). Both libraries are the optional `control` extra; without them each
function raises Unavailable and the caller says so instead of guessing.
"""

import asyncio
import ctypes
import re

VOLUME = re.compile(
    r"^(?:ลด|เพิ่ม|ปรับ|ตั้ง|เร่ง|หรี่)?เสียง\s*(?P<app>[^\d%]+?)\s*(?:ลง|ขึ้น)?\s*"
    r"(?:เหลือ|เป็น|ไว้ที่|ที่|ถึง)?\s*(?P<n>\d{1,3})\s*(?:%|เปอร์เซ็นต์)?$|"
    r"^(?:set|turn|change)\s+(?P<app2>.+?)\s+volume\s+(?:down |up )?(?:to|at)\s+(?P<n2>\d{1,3})\s*%?$",
    re.I,
)
SELECTED_FILE = re.compile(
    r"^(?:(?:พาธ|path|ที่อยู่)(?:ของ)?ไฟล์ที่เลือก|ไฟล์ที่เลือก(?:อยู่)?(?:ใน(?:\s*file explorer|เอ็กซ์พลอเรอร์))?"
    r"(?:คือ(?:ไฟล์)?อะไร|อยู่ที่ไหน|path อะไร)|"
    r"(?:what(?:'s| is) )?the (?:path of the )?selected file(?:'s path)?(?: in file explorer)?|"
    r"selected file(?:'s)? path)[?？]?$",
    re.I,
)

# Windows media keys: they act on whatever player owns the media session (Spotify, a browser tab, ...)
MEDIA_KEYS = {
    "next": 0xB0,
    "previous": 0xB1,
    "playpause": 0xB3,
    "mute": 0xAD,
    "down": 0xAE,
    "up": 0xAF,
}
MEDIA = (
    (
        "next",
        r"(?:เล่น)?เพลงถัดไป|เพลงต่อไป|ข้ามเพลง|ข้ามไปเพลงถัดไป|(?:play )?(?:the )?next (?:song|track)|skip(?: (?:this|the) (?:song|track))?",
    ),
    (
        "previous",
        r"(?:เล่น)?เพลงก่อนหน้า|ย้อนเพลง|(?:play )?(?:the )?(?:previous|last) (?:song|track)|go back a (?:song|track)",
    ),
    (
        "playpause",
        r"หยุดเพลง(?:นี้)?(?:ไว้)?(?:ก่อน)?|พักเพลง|หยุดเล่น(?:เพลง)?|เล่นเพลงต่อ|เล่นต่อ|เล่นเพลง|ปิดเพลงชั่วคราว|pause(?: (?:the )?(?:music|song))?|resume(?: (?:the )?music)?|play(?: (?:the )?music)?",
    ),
    ("mute", r"ปิดเสียง|เปิดเสียง|mute|unmute"),
    ("down", r"ลดเสียงลง|เบาเสียงลง|เบาลง|volume down|turn (?:the )?volume down"),
    ("up", r"เพิ่มเสียงขึ้น|เร่งเสียง|เสียงดังขึ้น|volume up|turn (?:the )?volume up"),
)
MEDIA_PATTERNS = tuple(
    (
        name,
        re.compile(f"(?:{pattern})" + r"(?:\s*(?:ใน|ของ|บน|on|in)\s*(?P<app>[\w.]+))?[.!?]?", re.I),
    )
    for name, pattern in MEDIA
)
SESSION_CALLS = {
    "next": "try_skip_next_async",
    "previous": "try_skip_previous_async",
    "playpause": "try_toggle_play_pause_async",
}


def media_request(text: str):
    """(key, app or "") for a bare command; a song name in the sentence is a job for the agent, not a key press."""
    text = text.strip()
    for name, pattern in MEDIA_PATTERNS:
        if match := pattern.fullmatch(text):
            return name, match["app"] or ""
    return None


def press_media(name: str, app: str = "") -> None:
    """The media key goes to whatever Windows treats as the current player; a named app gets its own session."""
    if app and name in SESSION_CALLS:
        return asyncio.run(_session_press(name, app))
    code = MEDIA_KEYS[name]
    user32 = ctypes.windll.user32
    user32.keybd_event(code, 0, 0, 0)
    user32.keybd_event(code, 0, 2, 0)  # Key up


async def _session_press(name, app):
    try:
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as Manager,
        )
    except ImportError:
        raise Unavailable("winrt") from None
    for session in (await Manager.request_async()).get_sessions():
        if app.casefold().removesuffix(".exe") in session.source_app_user_model_id.casefold():
            if await getattr(session, SESSION_CALLS[name])():
                return
            break
    raise Unavailable(app)


class Unavailable(Exception):
    """The library or the thing asked about is not there."""


def volume_request(text: str):
    """(app, percent) for 'ลดเสียง Chrome เหลือ 20%' or 'set Chrome volume to 20%', else None."""
    if not (match := VOLUME.fullmatch(text.strip())):
        return None
    app = (match["app"] or match["app2"]).strip(" '\"“”")
    percent = int(match["n"] or match["n2"])
    return (app, min(100, percent)) if app else None


def asks_selected_file(text: str) -> bool:
    return bool(SELECTED_FILE.fullmatch(text.strip()))


def _sessions():
    try:
        import comtypes
        from pycaw.pycaw import AudioUtilities
    except ImportError:
        raise Unavailable("pycaw") from None
    comtypes.CoInitialize()
    return AudioUtilities.GetAllSessions()


def audio_sessions():
    """The Windows audio sessions (slow to list: keep the result for a few seconds)."""
    return _sessions()


def app_peak(app: str, sessions=None) -> float | None:
    """How loud the program named `app` is right now (0..1, its audio meter); None when it has no audio session."""
    from pycaw.pycaw import IAudioMeterInformation

    wanted, peaks = app.casefold().removesuffix(".exe"), []
    for session in _sessions() if sessions is None else sessions:
        process = session.Process
        name = process.name() if process else ""
        if name and wanted in name.casefold():
            peaks.append(session._ctl.QueryInterface(IAudioMeterInformation).GetPeakValue())
    return max(peaks) if peaks else None


def set_app_volume(app: str, percent: int, sessions=None) -> list[str]:
    """Set the volume of every audio session whose program name contains `app`; returns the names changed."""
    wanted, changed = app.casefold().removesuffix(".exe"), []
    for session in _sessions() if sessions is None else sessions:
        process = session.Process
        name = process.name() if process else ""
        if name and wanted in name.casefold():
            session.SimpleAudioVolume.SetMasterVolume(percent / 100, None)
            changed.append(name)
    if not changed:
        raise Unavailable(app)
    return changed


def get_app_volume(app: str, sessions=None) -> float | None:
    """The loudest volume (0..1) among the audio sessions of the program named `app`; None when it makes no sound."""
    wanted, levels = app.casefold().removesuffix(".exe"), []
    for session in _sessions() if sessions is None else sessions:
        process = session.Process
        name = process.name() if process else ""
        if name and wanted in name.casefold():
            levels.append(session.SimpleAudioVolume.GetMasterVolume())
    return max(levels) if levels else None


def selected_files(shell=None, foreground=None) -> list[str]:
    """Paths selected in File Explorer: the front Explorer window first, else the first one with a selection."""
    try:
        import win32com.client
        import win32gui
    except ImportError:
        if shell is None:
            raise Unavailable("pywin32") from None
    shell = shell or win32com.client.Dispatch("Shell.Application")
    front = foreground if foreground is not None else win32gui.GetForegroundWindow()
    windows = sorted(shell.Windows(), key=lambda window: window.HWND != front)  # Front one first
    for window in windows:
        try:
            paths = [item.Path for item in window.Document.SelectedItems()]
        except Exception:  # noqa: BLE001 - Internet Explorer windows and closed windows have no Document
            continue
        if paths:
            return paths
    raise Unavailable("selection")


async def run(function, *arguments):
    return await asyncio.to_thread(function, *arguments)
