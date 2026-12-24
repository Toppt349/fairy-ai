"""Drop-to-Island Magic: file classification and 1-click contextual prompt suggestions.

100% Qt-free so it can be tested and reused without PySide6.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

IMAGE_SUFFIXES: frozenset[str] = frozenset(
    {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
)
DOCUMENT_SUFFIXES: frozenset[str] = frozenset(
    {".pdf", ".docx", ".xlsx", ".pptx", ".odt", ".rtf", ".txt", ".md"}
)
AUDIO_SUFFIXES: frozenset[str] = frozenset(
    {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".webm", ".aac", ".wma", ".opus"}
)
CODE_SUFFIXES: frozenset[str] = frozenset(
    {
        ".py",
        ".js",
        ".ts",
        ".tsx",
        ".jsx",
        ".html",
        ".css",
        ".java",
        ".go",
        ".rs",
        ".c",
        ".cpp",
        ".h",
        ".json",
        ".yaml",
        ".yml",
        ".toml",
        ".sql",
        ".sh",
        ".ps1",
    }
)


@dataclass(frozen=True)
class DropAction:
    """A 1-click contextual suggestion chip shown after dropping/attaching files."""

    label: str
    prompt: str
    glyph: str


def _classify_one(path: str | Path) -> str:
    suffix = Path(path).suffix.lower()
    if suffix in IMAGE_SUFFIXES:
        return "image"
    if suffix in DOCUMENT_SUFFIXES:
        return "document"
    if suffix in AUDIO_SUFFIXES:
        return "audio"
    if suffix in CODE_SUFFIXES:
        return "code"
    return "mixed"


def classify_files(paths: Sequence[str | Path]) -> str:
    """Classify attached file paths into 'image', 'document', 'audio', 'code', or 'mixed'."""
    if not paths:
        return "mixed"
    kinds = {_classify_one(p) for p in paths}
    if len(kinds) == 1:
        only = next(iter(kinds))
        if only in ("image", "document", "audio", "code"):
            return only
    return "mixed"


_ACTIONS_TH: dict[str, tuple[DropAction, ...]] = {
    "image": (
        DropAction(
            label="อธิบายภาพนี้",
            prompt="ช่วยอธิบายรายละเอียดของภาพที่แนบมานี้ให้หน่อย",
            glyph="camera",
        ),
        DropAction(
            label="แปลข้อความในภาพนี้เป็นไทย",
            prompt="ช่วยอ่านและแปลข้อความทั้งหมดในภาพนี้เป็นภาษาไทยให้หน่อย",
            glyph="web",
        ),
    ),
    "document": (
        DropAction(
            label="สรุป 5 ประเด็นสำคัญ",
            prompt="ช่วยสรุป 5 ประเด็นสำคัญจากไฟล์ที่แนบมานี้ให้เข้าใจง่าย",
            glyph="file",
        ),
        DropAction(
            label="ทำสไลด์จากไฟล์นี้ 6 หน้า",
            prompt="ช่วยทำสไลด์นำเสนอ 6 หน้าจากเนื้อหาในไฟล์ที่แนบมานี้",
            glyph="spark",
        ),
        DropAction(
            label="แปลเนื้อหาเป็นไทย",
            prompt="ช่วยแปลเนื้อหาในไฟล์ที่แนบมานี้เป็นภาษาไทยอย่างเป็นธรรมชาติ",
            glyph="web",
        ),
    ),
    "audio": (
        DropAction(
            label="สรุปให้เข้าใจง่าย",
            prompt=(
                "ช่วยสรุปไฟล์เสียงที่แนบมานี้ให้อ่านเข้าใจง่ายที่สุด แบ่งเป็น "
                "1) สรุปสั้น ๆ 2-3 บรรทัด 2) ประเด็นสำคัญเป็นข้อ ๆ พร้อมช่วงเวลา "
                "3) ข้อสรุป/สิ่งที่ต้องทำต่อ 4) อธิบายศัพท์ยากให้เข้าใจง่าย"
            ),
            glyph="voice",
        ),
        DropAction(
            label="สรุปประชุม + สิ่งที่ต้องทำ",
            prompt="ช่วยสรุปการประชุมจากไฟล์เสียงนี้ แยกหัวข้อ ข้อตกลง และรายการสิ่งที่ต้องทำต่อ (Action Items) ให้ชัดเจน",
            glyph="activity",
        ),
        DropAction(
            label="ถอดเสียงละเอียดพร้อมเวลา",
            prompt="ช่วยเรียบเรียงบทถอดเสียงจากไฟล์นี้ให้อ่านง่าย พร้อมแบ่งหัวข้อและช่วงเวลา [MM:SS]",
            glyph="file",
        ),
    ),
    "code": (
        DropAction(
            label="ตรวจหาบั๊กและจุดเสี่ยง",
            prompt="ช่วยตรวจสอบโค้ดในไฟล์ที่แนบมา เพื่อหาบั๊ก จุดเสี่ยงด้านความปลอดภัย และข้อเสนอแนะในการปรับปรุง",
            glyph="wrench",
        ),
        DropAction(
            label="อธิบายการทำงานของโค้ดนี้",
            prompt="ช่วยอธิบายโครงสร้างและการทำงานของโค้ดในไฟล์ที่แนบมานี้ทีละขั้นตอน",
            glyph="teach",
        ),
    ),
    "mixed": (
        DropAction(
            label="สรุปไฟล์ที่แนบทั้งหมด",
            prompt="ช่วยสรุปภาพรวมและสาระสำคัญของไฟล์ที่แนบมาทั้งหมดให้หน่อย",
            glyph="folder",
        ),
        DropAction(
            label="เปรียบเทียบข้อมูลในไฟล์เหล่านี้",
            prompt="ช่วยเปรียบเทียบความเหมือน ความต่าง และจุดที่เชื่อมโยงกันของไฟล์ที่แนบมาเหล่านี้",
            glyph="bench",
        ),
    ),
}

_ACTIONS_EN: dict[str, tuple[DropAction, ...]] = {
    "image": (
        DropAction(
            label="Describe this image",
            prompt="Describe the details of the attached image.",
            glyph="camera",
        ),
        DropAction(
            label="Translate text in image",
            prompt="Read and translate all text in the attached image into English.",
            glyph="web",
        ),
    ),
    "document": (
        DropAction(
            label="Summarize 5 key points",
            prompt="Summarize the 5 key points from the attached document clearly.",
            glyph="file",
        ),
        DropAction(
            label="Create 6-slide deck",
            prompt="Create a 6-slide presentation from the attached document.",
            glyph="spark",
        ),
        DropAction(
            label="Translate content",
            prompt="Translate the content of the attached document into natural English.",
            glyph="web",
        ),
    ),
    "audio": (
        DropAction(
            label="Summarize simply",
            prompt=(
                "Summarize this audio file clearly and simply: "
                "1) 2-3 line TL;DR, 2) key points with timestamps, "
                "3) decisions & action items, 4) plain explanation of any technical terms."
            ),
            glyph="voice",
        ),
        DropAction(
            label="Meeting notes & actions",
            prompt="Turn this audio recording into structured meeting notes with decisions and action items.",
            glyph="activity",
        ),
        DropAction(
            label="Clean transcript",
            prompt="Clean up and format the timestamped transcript of this audio file with topic headings.",
            glyph="file",
        ),
    ),
    "code": (
        DropAction(
            label="Find bugs & risks",
            prompt="Review the attached code for bugs, security risks, and concrete improvements.",
            glyph="wrench",
        ),
        DropAction(
            label="Explain this code",
            prompt="Explain the structure and step-by-step behavior of the attached code.",
            glyph="teach",
        ),
    ),
    "mixed": (
        DropAction(
            label="Summarize all attached files",
            prompt="Summarize the overview and key takeaways across all attached files.",
            glyph="folder",
        ),
        DropAction(
            label="Compare these files",
            prompt="Compare the similarities, differences, and connections across these attached files.",
            glyph="bench",
        ),
    ),
}


def suggest_actions(
    paths: Sequence[str | Path], language: str = "th"
) -> list[DropAction]:
    """Return 2-3 tailored 1-click actions for the attached files, or [] if empty."""
    if not paths:
        return []
    kind = classify_files(paths)
    table = _ACTIONS_EN if str(language).lower().startswith("en") else _ACTIONS_TH
    return list(table[kind])
