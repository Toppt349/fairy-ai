"""Bounded local feedback from observed desktop actions, without UI or conversation text."""

import re

TASKS = {
    "search": re.compile(r"ค้นหา|เสิร์ช|\b(?:search|find)\b", re.I),
    "text": re.compile(r"พิมพ์|กรอก|เขียนข้อความ|\b(?:type|enter text|fill)\b", re.I),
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
    "general": "Choose the tool that moves the current task forward. Verify the next UI state before acting again.",
}
EXAMPLES = {
    "search": 'Example: the page already shows Results for Blue River. Finish with {"do":"done","evidence":"Results for Blue River"}.',
    "text": 'Example: the Subject edit already shows Meeting notes. Finish with {"do":"done","evidence":"Meeting notes"} instead of typing it twice.',
    "navigate": 'Example: the active tab and heading both say History and the goal is History. Finish with {"do":"done","evidence":"History"}.',
}


def task_family(goal: str) -> str:
    return next((key for key, patt in TASKS.items() if patt.search(goal)), "general")


def guidance(family: str, rows) -> str:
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
