"""Summarising attached documents piece by piece with whichever chat model the user chose."""

import asyncio
import time
from contextlib import aclosing

from . import tables
from .core import FairyError, Message
from .documents import DocumentError, read_pieces

CALL_TIMEOUT = 120  # Seconds for one summary of one piece
STAGE_SECONDS = 420  # Seconds for all pieces of all files before Fairy answers with what it has
NOTE_LIMIT = 1600  # Characters kept from the summary of one piece
JOIN_LIMIT = {"local": 7000, "online": 30000}  # Notes are folded together until they fit
WHOLE = {"local": 6000, "online": 30000}  # Files no longer than this together are given as they are

MAP_SYSTEM = (
    "You read one excerpt of a larger document and write short notes for someone who will answer "
    "questions about the whole document. Write 3 to 6 bullet points in the language of the excerpt. "
    "Keep names, numbers, dates, amounts and headings exactly. Use only what the excerpt says. Do not "
    "address the reader and do not add an introduction. When a question is given, put every fact that helps to answer "
    "it first."
)
FOLD_SYSTEM = (
    "You merge notes about parts of one document into shorter notes. Keep every name, number, date "
    "and amount, and keep the order. Use bullet points in the language of the notes. Add nothing new."
)


async def collect(provider, prompt, system, limit=NOTE_LIMIT):
    """One non-streamed answer from the model, cut at `limit` characters."""
    parts, size = [], 0
    async with (
        asyncio.timeout(CALL_TIMEOUT),
        aclosing(provider.stream([Message("user", prompt)], system=system)) as stream,
    ):
        async for chunk in stream:
            parts.append(chunk)
            size += len(chunk)
            if size > limit:
                break
    return "".join(parts).strip()[:limit]


async def fold(provider, notes, room):
    """Merge notes in groups until they fit, so a long document still fits one final prompt."""
    while len("\n".join(notes)) > room and len(notes) > 1:
        groups = [notes[i : i + 4] for i in range(0, len(notes), 4)]
        merged = []
        for group in groups:
            try:
                merged.append(await collect(provider, "\n\n".join(group), FOLD_SYSTEM, NOTE_LIMIT))
            except (FairyError, TimeoutError):
                merged.append("\n".join(group)[:NOTE_LIMIT])
        if len(merged) >= len(notes):
            break
        notes = merged
    return notes


def percent(covered):
    value = covered * 100
    return f"{value:.2f}" if value < 1 else f"{value:.0f}"


async def summarize_files(provider, items, progress, *, local_model, question=""):
    """Notes for each attached file. Returns (text for the final prompt, coverage lines).

    progress(text, done, total) is called after every piece. DocumentError stops the whole
    request, because a file that cannot be read would otherwise be answered as if it were empty.
    """
    started = time.monotonic()
    readings = []
    for item in items:
        # Reading touches the disk and may parse a large file, so it stays off the event loop.
        readings.append((item, await asyncio.to_thread(read_pieces, item, local_model=local_model, question=question)))
    sums = [await asyncio.to_thread(tables.facts, item.path, item.name) for item in items]
    size = sum(len(chunk) for _, reading in readings for chunk in reading.chunks)
    if size <= WHOLE["local" if local_model else "online"] and all(r.covered >= 0.995 and r.exact for _, r in readings):
        # Notes about a short file only lose words, and cost a request for every piece
        coverage = [(item.name, len(r.chunks), len(r.chunks), r.covered, r.exact) for item, r in readings]
        whole = [
            "\n".join(filter(None, (f"### {item.name}", fact, *r.chunks)))
            for (item, r), fact in zip(readings, sums, strict=True)
        ]
        return "\n\n".join(whole), coverage
    total = sum(len(reading.chunks) for _, reading in readings)
    done, sections, coverage = 0, [], []
    asked = f"Question the notes are for: {question[:300]}\n\n" if question else ""
    for (item, reading), fact in zip(readings, sums, strict=True):
        notes, skipped = [], 0
        for index, chunk in enumerate(reading.chunks, 1):
            if time.monotonic() - started > STAGE_SECONDS:
                skipped = len(reading.chunks) - index + 1
                break
            progress(item.name, done, total)
            try:
                note = await collect(
                    provider, f"{asked}Excerpt {index} of {len(reading.chunks)}:\n\n{chunk}", MAP_SYSTEM
                )
            except (FairyError, TimeoutError):
                note = ""
            if note:
                notes.append(note)
            done += 1
        progress(item.name, done, total)
        if not notes:
            raise DocumentError("failed", item.name)
        notes = await fold(provider, notes, JOIN_LIMIT["local" if local_model else "online"])
        read_share = reading.covered * (len(notes) and 1)
        coverage.append(
            (
                item.name,
                len(reading.chunks) - skipped,
                len(reading.chunks),
                read_share,
                reading.exact,
            )
        )
        sections.append("\n".join(filter(None, (f"### {item.name}", fact, *notes))))
    return "\n\n".join(sections), coverage


def coverage_line(name, used, planned, covered, exact):
    share = ("≈" if not exact else "") + percent(covered) + "%"
    return f"{name}: อ่าน {used}/{planned} ส่วนที่สุ่มกระจายทั้งไฟล์ (ราว {share} ของเนื้อหา)"


def final_prompt(question, notes, coverage, images=0):
    """The message the chat model answers: the user's question with the notes beside it."""
    lines = "\n".join(coverage_line(*row) for row in coverage)
    partial = any(row[3] < 0.995 for row in coverage)
    advice = (
        " The notes cover only part of the file. Say so clearly and do not state facts about parts "
        "that were not read."
        if partial
        else " Say nothing about these notes or how they were made."
    )
    return (
        f"{question}\n\n[Notes written from the attached files]\n{notes}\n\n[Coverage]\n{lines}\n"
        f"[End of notes]\nAnswer the question from the notes{' and the attached pictures' if images else ''} only.{advice}"
    )
