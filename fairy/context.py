"""What the user is looking at: the front window and the text selected in it, for "what does this mean?".

Read only, and only when the user asks about "this" in words (`wanted`) and has switched it on. A password box, a
window whose title looks secret and Fairy's own windows are never read. Nothing here is stored.
"""

import re
from dataclasses import dataclass

from .agent import SECRET

TITLE_CHARS = 120
SELECTION_CHARS = 600
# "what is this / this one / this page / here": the sentence points at something on the screen
POINTS = re.compile(
    r"(?:อันนี้|ตัวนี้|นี่คือ|นี่แปลว่า|หน้านี้|ตรงนี้|ข้อความนี้|ที่เลือก|ที่ไฮไลต์|ในหน้าต่างนี้|หน้าต่างนี้)"
    r"|\b(?:this one|this page|this window|this text|what is this|what does this|selected|highlighted)\b",
    re.I,
)


@dataclass(frozen=True)
class Facts:
    title: str
    app: str
    selected: str


def wanted(text: str) -> bool:
    return bool(POINTS.search(text or ""))


def _name(pid, process) -> str:
    try:
        return process(pid).name() if process else ""
    except Exception:  # noqa: BLE001 - the program ended or access was denied
        return ""


def active_window(library=None, process=None) -> Facts | None:
    """The front window's title, program and selected text; None when it should not be read."""
    if library is None:
        try:
            import uiautomation as library
        except ImportError:
            return None
    if process is None:
        try:
            import psutil

            process = psutil.Process
        except ImportError:
            process = None
    try:
        with library.UIAutomationInitializerInThread():
            front = library.GetForegroundControl()
            title = " ".join((getattr(front, "Name", "") or "").split())
            if front is None or not title or title.startswith("Fairy") or SECRET.search(title):
                return None
            selected = ""
            focused = library.GetFocusedControl()
            if focused is not None and not getattr(focused, "IsPassword", False):
                pattern = getattr(focused, "GetTextPattern", lambda: None)()
                ranges = pattern.GetSelection() if pattern else []
                selected = " ".join(" ".join(r.GetText(SELECTION_CHARS) for r in ranges).split())
            return Facts(
                title[:TITLE_CHARS],
                _name(getattr(front, "ProcessId", 0), process),
                selected[:SELECTION_CHARS],
            )
    except Exception:  # noqa: BLE001 - any COM failure means: say nothing about the screen
        return None


def as_prompt_line(facts: Facts | None, language: str = "th") -> str:
    if facts is None:
        return ""
    app = f" ({facts.app})" if facts.app else ""
    if language.startswith("th"):
        line = f"หน้าต่างที่ผู้ใช้กำลังดู: “{facts.title}”{app}"
        return line + (f"\nข้อความที่เลือกไว้: “{facts.selected}”" if facts.selected else "")
    line = f'The window the user is looking at: "{facts.title}"{app}'
    return line + (f'\nSelected text: "{facts.selected}"' if facts.selected else "")
