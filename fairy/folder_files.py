"""A folder the user attached, told to a chat model: exact counts, the names, and the text that fits the question.

Read only. Links are not followed, and files named like secrets are listed but never opened.
"""

import os
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

from .attachments import SECRET_NAME, AttachError, load, size_text
from .folder_index import SKIP_FOLDERS

MOST_FILES = 20_000
SECONDS = 8
NAMES = 40  # Files listed by name
LIST_CHARS = 2000
TEXT_CHARS = {"local": 3600, "online": 12_000}
OPENED = 12  # Files looked into for the question


def scan(root: str) -> tuple[list[tuple[str, int, float]], int, bool]:
    """([(path inside the folder, size, changed)], folders, whether everything was seen)."""
    files, folders, pending, until = [], 0, [root], time.monotonic() + SECONDS
    while pending:
        try:
            entries = list(os.scandir(pending.pop()))
        except OSError:
            continue
        for entry in entries:
            try:
                if entry.is_symlink():
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if entry.name not in SKIP_FOLDERS:
                        folders += 1
                        pending.append(entry.path)
                    continue
                info = entry.stat(follow_symlinks=False)
            except OSError:
                continue
            files.append((os.path.relpath(entry.path, root), info.st_size, info.st_mtime))
            if len(files) >= MOST_FILES or time.monotonic() > until:
                return files, folders, False
    return files, folders, True


def listing(name: str, files, folders: int, complete: bool) -> str:
    def line(file):
        path, size, changed = file
        return f"{path} · {size_text(size)} · {datetime.fromtimestamp(changed):%Y-%m-%d %H:%M}"

    if not files:
        return f"[โฟลเดอร์ {name}: ไม่มีไฟล์ มีโฟลเดอร์ย่อย {folders}]"
    kinds = Counter(Path(path).suffix.casefold() or "ไม่มีนามสกุล" for path, *_ in files)
    lines = [
        f"[โฟลเดอร์ {name}: {len(files):,} ไฟล์ ในโฟลเดอร์ย่อย {folders:,} โฟลเดอร์ รวม {size_text(sum(f[1] for f in files))}"
        + ("" if complete else " · ใหญ่มาก นับได้แค่บางส่วน")
        + " · ตัวเลขนับโดยโปรแกรม ถูกต้อง]",
        "ชนิดไฟล์: " + ", ".join(f"{kind} {count:,}" for kind, count in kinds.most_common(12)),
        "ไฟล์ใหญ่สุด: " + line(max(files, key=lambda f: f[1])),
        "ไฟล์ที่แก้ล่าสุด: " + line(max(files, key=lambda f: f[2])),
        "รายชื่อไฟล์:" if len(files) <= NAMES else f"รายชื่อไฟล์ ({NAMES} จาก {len(files):,} ไฟล์):",
    ]
    lines += [f"- {line(file)}" for file in sorted(files)[:NAMES]]
    text = "\n".join(lines)
    return text if len(text) <= LIST_CHARS else text[:LIST_CHARS].rsplit("\n", 1)[0] + "\n- …"


def folder_text(root: str, name: str, question: str = "", *, local_model: bool = True) -> str:
    """Everything a model is told about a folder: the list, then the parts of its files nearest to the question."""
    from .documents import DocumentError, read_pieces
    from .research import excerpt, query_words

    files, folders, complete = scan(root)
    told = listing(name, files, folders, complete)
    words = query_words(question)
    openable = []
    for path, size, _ in files:
        if SECRET_NAME.search(path) or size > 5_000_000:
            continue
        named = sum(word in path.casefold() for word in words)
        openable.append((-named, size, path))
    texts = []
    until = time.monotonic() + SECONDS
    for negative, _, path in sorted(openable)[: OPENED * 4]:
        if len(texts) >= OPENED or time.monotonic() > until:
            break
        try:
            item = load(Path(root, path))
            if item.kind not in ("text", "office", "pdf"):
                continue
            text = item.text or "\n".join(read_pieces(item, local_model=local_model).chunks)
        except (AttachError, DocumentError):
            continue
        low = text.casefold()
        texts.append((negative - sum(word in low for word in words), path, text))
    room = TEXT_CHARS["local" if local_model else "online"]
    texts.sort(key=lambda each: each[0])  # Files with the question's words first
    share = max(600, room // max(1, len(texts)))
    for _, path, text in texts:
        if room < 200:
            break
        part = excerpt(text, question, min(room, share if len(texts) > 1 else room))
        told += f"\n\n--- {path}{'' if len(part) >= len(text) else ' (บางส่วน)'} ---\n{part}"
        room -= len(part)
    return told
