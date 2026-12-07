"""Drive a control through its UI Automation pattern, without moving the mouse.

Only used when the control can be found again by its name at the place the screen reading gave, and its pattern
accepts the action. Every method returns a short receipt, or None when the mouse (or the keyboard) must be used
instead: a game or a canvas, a password box, a control that moved or has another name, or no library installed.
Set FAIRY_UIA=0 to switch this path off.
"""

import asyncio
import ctypes
import logging
import os
import re
import time

LOG = logging.getLogger("fairy.desktop_control")  # Same file as the Windows-MCP log
INVISIBLE = re.compile("[​-‏⁠﻿]")
SCAN_SECONDS = 1.5  # A slow tree is not worth waiting for: the Windows-MCP snapshot is the fallback
SCAN_ELEMENTS = 60
SCAN_BUDGET = 0.8  # Walking a big web page can take seconds; the Windows-MCP snapshot takes about half a second
SCAN_TEXTS = 12  # A result shown as text (a calculator display) must be readable, but a page of text must not crowd out the buttons
SLOW_PAUSE = 60  # Seconds a window that could not be read quickly goes straight to Windows-MCP
ROLES = {
    "ButtonControl": "button", "EditControl": "edit", "CheckBoxControl": "check box",
    "RadioButtonControl": "radio button", "ComboBoxControl": "combo box", "ListItemControl": "list item",
    "MenuItemControl": "menu item", "TabItemControl": "tab item", "HyperlinkControl": "hyperlink",
    "TreeItemControl": "tree item", "DocumentControl": "document", "SliderControl": "slider",
    "SplitButtonControl": "split button", "TextControl": "text",
}  # fmt: skip
ACTION_SECONDS = (
    3.0  # An Invoke that opens a dialog may not return until it closes: the click still happened
)


def enabled() -> bool:
    return os.environ.get("FAIRY_UIA", "1") != "0"


def same_name(seen: str, wanted: str) -> bool:
    seen, wanted = INVISIBLE.sub("", seen or "").strip(), INVISIBLE.sub("", wanted or "").strip()
    # Fairy's list cuts a name at 60 characters and labels an empty one "(no label)"
    return bool(seen and wanted) and (seen.startswith(wanted) or wanted.startswith(seen))


def _pattern(control, getter):
    """The pattern, or None: a typed control only has the getters of its own patterns."""
    try:
        return (getattr(control, getter, None) or (lambda: None))()
    except Exception:  # noqa: BLE001 - the control went away while it was read
        return None


class Internal:
    def __init__(self, automation=None):
        self._automation = automation
        self.clock = time.monotonic
        self._slow = {}  # Window title -> until when to skip the scan

    def library(self):
        if self._automation is None:
            try:
                import uiautomation
            except ImportError:
                return None
            self._automation = uiautomation
        return self._automation

    async def click(self, name: str, x: int, y: int) -> str | None:
        return await self._run(self._click, name, x, y)

    async def type(self, name: str, x: int, y: int, text: str, *, clear: bool) -> str | None:
        return await self._run(self._type, name, x, y, text, clear)

    async def snapshot(self) -> str | None:
        """The front window as a Windows-MCP style snapshot, read straight through UI Automation (about 0.1 s).

        None means: use the Windows-MCP snapshot (nothing readable, a slow tree, an elevated window, no library)."""
        if not enabled() or self.library() is None:
            return None
        try:
            async with asyncio.timeout(SCAN_SECONDS):
                return await asyncio.to_thread(self._guarded, self._snapshot)
        except Exception as error:  # noqa: BLE001 - any failure means: ask Windows-MCP instead
            LOG.info("UIA scan failed: %s", type(error).__name__)
            return None

    def _snapshot(self):
        ua = self.library()
        front = ua.GetForegroundControl()
        if front is None or not (title := (front.Name or "").strip()):
            return None
        if self._slow.get(title, 0) > self.clock():
            return None
        deadline = self.clock() + SCAN_BUDGET
        found, texts = [], []

        def walk(control, depth):
            if len(found) >= SCAN_ELEMENTS or depth > 25:
                return
            if self.clock() > deadline:
                raise TimeoutError
            for child in control.GetChildren():
                if len(found) >= SCAN_ELEMENTS:
                    return
                if child.IsOffscreen:
                    continue
                if role := ROLES.get(child.ControlTypeName):
                    box = child.BoundingRectangle
                    if role == "text" and (
                        len(texts) >= SCAN_TEXTS or not any(c.isalnum() for c in child.Name or "")
                    ):
                        pass
                    elif box.right > box.left and box.bottom > box.top:
                        texts.append(0) if role == "text" else None
                        found.append(
                            (child, role, (box.left + box.right) // 2, (box.top + box.bottom) // 2)
                        )
                if (
                    role != "button"
                ):  # Its children are only the face of the button (a glyph, the digit again)
                    walk(child, depth + 1)

        try:
            walk(front, 0)
        except TimeoutError:
            found = []
        if not found:  # Too slow or nothing readable (a game, a canvas): do not try again at once
            self._slow[title] = self.clock() + SLOW_PAUSE
            return None
        rows = []
        for child, role, x, y in found:
            name = " ".join((child.Name or "").replace('"', "'").split())[:60]
            extra = ""
            if role in {"edit", "combo box", "document"} and (
                pattern := _pattern(child, "GetValuePattern")
            ):
                extra += f' [value:"{" ".join((pattern.Value or "").replace(chr(34), chr(39)).split())[:40]}"]'
            if role in {"tab item", "list item", "radio button", "menu item"} and (
                pattern := _pattern(child, "GetSelectionItemPattern")
            ):
                extra += " [selected]" if pattern.IsSelected else ""
            if role in {"edit", "document"} and child.HasKeyboardFocus:
                extra += " [focused]"
            rows.append(f'    │   ├── ({x},{y}) {role} "{name}"{extra}')
        windows = [
            window
            for window in ua.GetRootControl().GetChildren()
            if window.Name and not window.IsOffscreen
        ]

        def line(window):
            rect = window.BoundingRectangle
            return (
                f"{window.Name.strip()[:60]}  0  Normal  {rect.right - rect.left}  "
                f"{rect.bottom - rect.top}  {window.NativeWindowHandle}"
            )

        left, top, width, height = (
            ctypes.windll.user32.GetSystemMetrics(n) for n in (76, 77, 78, 79)
        )
        header = ["Name  Depth  Status  Width  Height  Handle"]
        parts = [
            f"Visible Displays: 0:DISPLAY1 ({left},{top},{left + width},{top + height}) primary",
            "",
            "Focused Window:",
            *header,
            line(front),
            "",
            "Opened Windows:",
            *header,
            *(line(window) for window in windows[:15]),
            "",
            "UI Tree:",
            "    desktop",
            f'    ├── window "{title}"',
            *rows,
        ]
        return "\n".join(parts) + "\n"

    async def _run(self, work, *arguments):
        if not enabled() or self.library() is None:
            return None
        try:
            async with asyncio.timeout(ACTION_SECONDS):
                receipt = await asyncio.to_thread(self._guarded, work, *arguments)
        except TimeoutError:
            receipt = "invoke" if work == self._click else None
        except Exception as error:  # noqa: BLE001 - any COM or library failure means: use the mouse
            LOG.info("UIA %s failed: %s", work.__name__, type(error).__name__)
            return None
        LOG.info("UIA %s: %s", work.__name__, receipt or "not drivable, using the mouse")
        return receipt

    def _guarded(self, work, *arguments):
        with self.library().UIAutomationInitializerInThread():
            return work(*arguments)

    def _chain(self, name, x, y):
        """The control at the point and its parents, kept while they carry the name (a button's own label counts)."""
        control, found = self.library().ControlFromPoint(x, y), []
        for _ in range(4):
            if control is None:
                break
            if same_name(control.Name, name):
                found.append(control)
            control = control.GetParentControl()
        return found

    def _click(self, name, x, y):
        for control in self._chain(name, x, y):
            if not control.IsEnabled or control.IsOffscreen:
                return None
            # A typed control (a ButtonControl, a GroupControl) only has the getters for its own patterns
            for receipt, getter, act in (
                ("invoke", "GetInvokePattern", "Invoke"),
                ("select", "GetSelectionItemPattern", "Select"),
                ("toggle", "GetTogglePattern", "Toggle"),
            ):
                if (get := getattr(control, getter, None)) and (pattern := get()):
                    getattr(pattern, act)()
                    return receipt
        return None

    def _type(self, name, x, y, text, clear):
        found = self._chain(name, x, y)
        control = found[0] if found else None
        if control is None or not control.IsEnabled or control.IsOffscreen or control.IsPassword:
            return None
        pattern = getattr(control, "GetValuePattern", lambda: None)()
        if pattern is None or pattern.IsReadOnly:
            return None
        control.SetFocus()
        wanted = text if clear else (pattern.Value or "") + text
        pattern.SetValue(wanted)
        return "value" if pattern.Value == wanted else None
