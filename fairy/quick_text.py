"""Quick help with a piece of text: "แปลอันนี้", "สรุปอันนี้", and the key that grabs the selected text.

The text comes from what the user selected when they pressed the key, or else from the clipboard. It is read only
when the user asks (the key, or one of these short commands), kept in memory, never stored, and a copy that the
source app marked as private (a password manager) is never read.
"""

import re

LIMIT = 4000  # Characters passed on; more is cut and the user is told
PRIVATE_FORMATS = (
    "ExcludeClipboardContentFromMonitorProcessing",
    "Clipboard Viewer Ignore",
)
VERB = r"(?:แปล|สรุป|อธิบาย|ขยายความ|แก้คำผิด|ตรวจคำผิด|เรียบเรียง|translate|summari[sz]e|explain|proofread|fix)"
THIS = r"(?:อันนี้|ข้อความนี้|ที่คัดลอก(?:ไว้)?|ที่เลือก(?:ไว้)?|this|this text|what i copied|the selection)"
COMMAND = re.compile(
    rf"^\s*(?:ช่วย)?({VERB})\s*(?:ให้หน่อย\s*)?{THIS}\s*(?:หน่อย|ให้หน่อย|ค่ะ|ครับ|นะ)?\s*[.!?]?\s*$", re.I
)


def command(text: str) -> str | None:
    """The verb of a short "do X to this text" sentence, or None. Long or mixed sentences are ordinary chat."""
    match = COMMAND.match(text or "")
    return match[1].lower() if match and len(text) <= 40 else None


def readable(formats, text: str) -> str:
    """The text to use from the clipboard, or "" when it is empty or the source app marked it private."""
    if any(name in PRIVATE_FORMATS for name in formats):
        return ""
    return (text or "").strip()


def cut(text: str) -> tuple[str, bool]:
    """(the text within the limit, whether it was cut)."""
    return (text[:LIMIT], len(text) > LIMIT)


def as_prompt_line(text: str, language: str = "th") -> str:
    shown, was_cut = cut(text)
    if language.startswith("th"):
        note = " (ตัดมาเฉพาะช่วงแรก)" if was_cut else ""
        return f"ข้อความที่ผู้ใช้หมายถึงด้วยคำว่า “อันนี้”{note}:\n“{shown}”"
    note = " (only the first part)" if was_cut else ""
    return f'The text the user means by "this"{note}:\n"{shown}"'
