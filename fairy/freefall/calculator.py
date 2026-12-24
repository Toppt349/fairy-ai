"""Deterministic Calculator lane for short explicitly requested arithmetic."""

import asyncio
import re
import threading
import time
from dataclasses import dataclass

from .. import apps
from ..desktop_errors import DesktopError
from ..schedule import DIGITS

OPS = {
    "+": ("plusButton", lambda a, b: a + b),
    "บวก": ("plusButton", lambda a, b: a + b),
    "-": ("minusButton", lambda a, b: a - b),
    "ลบ": ("minusButton", lambda a, b: a - b),
    "*": ("multiplyButton", lambda a, b: a * b),
    "×": ("multiplyButton", lambda a, b: a * b),
    "x": ("multiplyButton", lambda a, b: a * b),
    "คูณ": ("multiplyButton", lambda a, b: a * b),
    "/": ("divideButton", lambda a, b: a // b),
    "÷": ("divideButton", lambda a, b: a // b),
    "หาร": ("divideButton", lambda a, b: a // b),
}

WORDS = {word: n for n, word in enumerate(DIGITS, 1)} | {"ศูนย์": 0, "เอ็ด": 1, "ยี่": 2}
UNITS = {"แสน": 100_000, "หมื่น": 10_000, "พัน": 1000, "ร้อย": 100, "สิบ": 10}
WORD = "|".join((*WORDS, *UNITS))
SPOKEN = re.compile(rf"(?:{WORD})(?:\s*(?:{WORD}))*")


def in_digits(match):
    """"สองร้อยห้าสิบ" as "250". Said digit by digit it stays as it is."""
    total, digit = 0, None
    for word in re.findall(WORD, match[0]):
        if word in UNITS:
            total += (1 if digit is None else digit) * UNITS[word]
            digit = None
        elif digit is not None:
            return match[0]
        else:
            digit = WORDS[word]
    return str(total + (digit or 0))


@dataclass(frozen=True)
class Calculation:
    buttons: tuple[str, ...]
    answer: int


def parse(goal):
    match = re.fullmatch(
        r"(?:(?:เปิด(?:โปรแกรม)?\s*(?:เครื่องคิดเลข|calculator)\s*(?:แล้ว|จากนั้น)?\s*)?"
        r"(?:กด|คำนวณ|calculate|press)\s*(?:(?:ใน|ที่)?\s*เครื่องคิดเลข\s*)?)([0-9]{1,6})\s*([+*×x/÷-]|บวก|ลบ|คูณ|หาร)\s*"
        r"([0-9]{1,6})\s*(?:=|เท่ากับ)?\s*(?:เท่าไหร่|เท่าไร)?\s*(?:ครับ|ค่ะ|หน่อย|please)?[.\s]*",
        SPOKEN.sub(in_digits, goal.strip()),
        re.I,
    )
    if not match:
        return None
    left, op, right = match.groups()
    button, calculate = OPS[op.casefold()]
    a, b = int(left), int(right)
    if button == "divideButton" and (not b or a % b):
        return None
    return Calculation(
        (
            "clearButton",
            *("num" + digit + "Button" for digit in left),
            button,
            *("num" + digit + "Button" for digit in right),
            "equalButton",
        ),
        calculate(a, b),
    )


def _display_number(name):
    numbers = re.findall(r"[-−]?[0-9]+(?:[,\s\u00a0][0-9]{3})*", name)
    if len(numbers) != 1:
        return None
    return int(re.sub(r"[,\s\u00a0]", "", numbers[0]).replace("−", "-"))


def foreground_calculator():
    hwnd = apps.foreground()
    row = apps.app_windows().get(hwnd)
    app = apps.App("Calculator", "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App")
    return hwnd if row and apps.window_belongs(app, hwnd, *row) else None


async def execute(session, calculation):
    """Return None before mutation if UIA is unavailable; after posting, require verification."""
    hwnd = foreground_calculator()
    if hwnd is None:
        return None
    session.target = hwnd
    session.validate_target("Shortcut", {})
    session.check()
    reader = session.reader
    ua = reader.library()
    if ua is None:
        return None
    stopped = threading.Event()
    began = threading.Event()
    dispatch_lock = threading.Lock()

    def check():
        if stopped.is_set():
            raise RuntimeError("Cancelled")
        session.check()

    def work():
        root = ua.ControlFromHandle(hwnd)
        result = root.TextControl(AutomationId="CalculatorResults", searchDepth=14)
        if not result.Exists(0.15):
            return None
        controls = {}
        for name in dict.fromkeys(calculation.buttons):
            control = root.ButtonControl(AutomationId=name, searchDepth=14)
            if name == "clearButton" and not control.Exists(0.15):  # After a result only CE is there
                control = root.ButtonControl(AutomationId="clearEntryButton", searchDepth=14)
            if not control.Exists(0.15) or not control.IsEnabled or control.IsOffscreen:
                return None
            pattern = control.GetInvokePattern()
            if pattern is None:
                return None
            controls[name] = pattern
        check()
        for name in calculation.buttons:
            with dispatch_lock:
                check()
                began.set()
            controls[name].Invoke(waitTime=0.03)  # Its own 0.5 s a press outlasts the limit below
        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline:
            check()
            if _display_number(result.Name) == calculation.answer:
                return calculation.answer
            time.sleep(0.035)
        raise DesktopError("desktop_unverified")

    try:
        async with asyncio.timeout(5):
            return await asyncio.to_thread(reader._guarded, work)
    except Exception:
        with dispatch_lock:
            stopped.set()
            attempted = began.is_set()
        if attempted:
            raise DesktopError("desktop_unverified") from None
        return None
    finally:
        with dispatch_lock:
            stopped.set()
