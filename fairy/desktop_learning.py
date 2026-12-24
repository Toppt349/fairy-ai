"""Bounded local feedback from observed desktop actions, without UI or conversation text."""

import re

# Desktop programs a goal can name. Websites that live inside a browser (YouTube) are not counted as a
# second program, so "open YouTube in Chrome" stays one task. The order is only the reporting order.
APPS = {
    "notepad": re.compile(r"notepad|โน้?๊?ตแพ็?ด|โน๊ตแพด", re.I),
    "calculator": re.compile(r"calculator|\bcalc\b|เครื่องคิดเลข|แคลคูเลเตอร์", re.I),
    "explorer": re.compile(r"file explorer|\bexplorer\b|ไฟล์เอ็กซ์พลอเรอร์|\bthis pc\b", re.I),
    "chrome": re.compile(r"\bchrome\b|โครม|โคลม", re.I),
    "edge": re.compile(r"microsoft edge|\bedge\b|เอดจ์", re.I),
    "firefox": re.compile(r"firefox|ไฟร์ฟอกซ์", re.I),
    "spotify": re.compile(r"spotify|สปอติฟาย", re.I),
    "word": re.compile(r"microsoft word|\bms word\b|word document|เวิร์ด", re.I),
    "excel": re.compile(r"\bexcel\b|เอ็กเซล", re.I),
    "paint": re.compile(r"\bms ?paint\b|microsoft paint|โปรแกรมเพนท์", re.I),
    "settings": re.compile(r"windows settings|\bsettings\b|การตั้งค่า|ตั้งค่า", re.I),
}
# Settings pages also exist inside apps ("Chrome settings"), so they never make a goal multi-app on their own.
IN_APP = {"settings"}
WEB_APPS = {
    "youtube": re.compile(r"youtube|ยูทูป|ยูทูบ", re.I),
}

# Checked in this order: the first family whose words appear wins. "multi_app" goes first because a goal that
# moves between programs needs that plan more than the hint of any single step inside it.
TASKS = {
    "multi_app": re.compile(
        r"แล้ว(?:ค่อย)?(?:เปิด|สลับไป|ไปที่)|จากนั้น(?:ค่อย)?(?:เปิด|ไปที่|ไป|สลับ)|"
        r"(?:คัดลอก|ก๊อปปี้|ก็อปปี้|copy).{0,60}?(?:ไปวาง|มาวาง|วางใน|วางลง)|"
        r"\bthen (?:open|switch to|go to)\b|\bcopy\b.{0,60}?\b(?:to|into)\b(?!\s+(?:the\s+)?clipboard)|\bpaste (?:it )?(?:into|in)\b",
        re.I,
    ),
    "search": re.compile(r"ค้นหา|เสิร์ช|\b(?:search|find)\b", re.I),
    "edit": re.compile(
        r"แก้ไข|แก้คำ|แก้ข้อความ|แก้ตัวเลข|แก้เลข|แทนที่|ลบคำ|เปลี่ยน(?!หน้า).{1,60}?เป็น|"
        r"\b(?:replace|edit|modify|rename)\b",
        re.I,
    ),
    "text": re.compile(r"พิมพ์|กรอก|เขียนข้อความ|\b(?:type|enter text|fill)\b", re.I),
    "media": re.compile(
        r"เล่นเพลง|เปิดเพลง|ฟังเพลง|หยุดเพลง|เพลงถัดไป|เปิดคลิป|เล่นคลิป|ดูคลิป|หยุดคลิป|ยูทูป|ยูทูบ|"
        r"\b(?:play|pause|resume|youtube|spotify|music|video|song)\b",
        re.I,
    ),
    "settings": re.compile(
        r"ตั้งค่า|เปิดโหมด|ปิดโหมด|โหมดมืด|โหมดสว่าง|\b(?:settings?|preferences|toggle|dark mode)\b",
        re.I,
    ),
    "navigate": re.compile(r"เปิด|สลับ|ไปหน้า|เปลี่ยนหน้า|\b(?:open|switch|navigate)\b", re.I),
}
HINTS = {
    "unchanged": "If a click leaves the visible page unchanged, wait for loading or choose a different control.",
    "repeat_blocked": "Match the current control by name and position. Re-numbered controls can be the same button.",
    "stale_target": "Re-read the screen after moving or switching windows. Use the latest element ID before clicking.",
    "already_visible": "Compare the goal with the visible title and labels first. Finish immediately if it is already visible.",
    "tool_error": "After a tool error, observe again and choose a different supported action instead of repeating the input.",
}
TASK_HINTS = {
    "search": "Find the search field, enter the query once, then verify the results match the query before clicking.",
    "text": "Use the intended focused editor or its current ID. For typing-only tasks omit enter unless the user explicitly asks to press it. Verify the visible value before typing again.",
    "navigate": "Check the current window and selected tab before switching or reopening the same destination.",
    "edit": "Locate the exact old text first. Select only that text (double-click a word, or ctrl+a for the whole field) and type the replacement once, then verify the new value.",
    "media": "Prefer the app's own play, pause and next controls or a direct search URL. Pick the item in the main content area and verify that playback state changed.",
    "settings": "Open the settings page by name, find the exact option, and change only that one toggle. Never change unrelated options; verify the new state.",
    "multi_app": "Finish each app's part before switching. Note the value you need from the first app, switch by name, then verify it arrived in the second app.",
    "general": "Choose the tool that moves the current task forward. Verify the next UI state before acting again.",
}
EXAMPLES = {
    "search": 'Example: the page already shows Results for Blue River. Finish with {"do":"done","evidence":"Results for Blue River"}.',
    "text": 'Example: the Subject edit already shows Meeting notes. Finish with {"do":"done","evidence":"Meeting notes"} instead of typing it twice.',
    "navigate": 'Example: the active tab and heading both say History and the goal is History. Finish with {"do":"done","evidence":"History"}.',
    "edit": 'Example: to change 2026 to 2027 in a focused editor, press {"do":"key","keys":"ctrl+h"} or select the word, then {"do":"type","text":"2027"} and check the value shows 2027.',
    "media": 'Example: the player already shows the requested song with a Pause button. Finish with {"do":"done","evidence":"Pause"}.',
    "settings": 'Example: the Dark mode switch already reads On and the goal is dark mode. Finish with {"do":"done","evidence":"Dark mode On"}.',
    "multi_app": 'Example: Calculator shows 1000. {"do":"switch","name":"Notepad"} then {"do":"type","text":"1000"} and finish when Notepad shows 1000.',
}


def apps_in(goal: str) -> list[str]:
    """The desktop programs a goal names, in the order they first appear."""
    text = goal or ""
    found = []
    for name, patt in APPS.items():
        if match := patt.search(text):
            found.append((match.start(), name))
    return [name for _, name in sorted(found)]


def task_family(goal: str) -> str:
    goal = goal or ""
    programs = [name for name in apps_in(goal) if name not in IN_APP]
    if TASKS["multi_app"].search(goal) or len(programs) >= 2:
        return "multi_app"
    return next(
        (key for key, patt in TASKS.items() if key != "multi_app" and patt.search(goal)), "general"
    )


def guidance(family: str, rows) -> str:
    family = family if family in TASK_HINTS else "general"
    scores = {}
    for task, outcome, count in rows:
        if outcome in HINTS and task in {family, "general"}:
            scores[outcome] = scores.get(outcome, 0) + count * (2 if task == family else 1)
    lessons = sorted(scores, key=lambda key: (-scores[key], key))[:2]
    return "\n".join(
        line
        for line in (TASK_HINTS[family], *(HINTS[key] for key in lessons), EXAMPLES.get(family))
        if line
    )
