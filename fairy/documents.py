"""Reading attached files in pieces: text of any size, Office documents, PDF and images.

A model cannot take a 1 GB file, so a large file is sampled: pieces spread over the whole file are
read and summarised one by one, and the share of the file that was actually read is reported.
"""

import re
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

from .attachments import AttachError, decode

BUDGET_SECONDS = 25  # Reading one file may take this long before Fairy uses what it has
UNZIP_CAP = 400 << 20  # Never expand more than this much from one archive member
RTF_CAP = 50 << 20
LOCAL = {"chunk": 3500, "chunks": 12}  # Small local models have small context windows
ONLINE = {"chunk": 12000, "chunks": 24}


class DocumentError(Exception):
    """A file that cannot be read: no_pdf_reader, encrypted, empty or failed."""

    def __init__(self, code, name=""):
        super().__init__(code)
        self.code = code
        self.name = name


@dataclass
class Reading:
    chunks: list[str]
    covered: float  # Share of the file the chunks represent, between 0 and 1
    exact: bool = True  # False when the share is an estimate
    notes: list[str] = field(default_factory=list)


def split_text(text, size):
    """Cut text into pieces of about `size` characters at paragraph, line or word boundaries."""
    pieces, start = [], 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            for mark in ("\n\n", "\n", " "):
                cut = text.rfind(mark, start + size // 2, end)
                if cut > 0:
                    end = cut + len(mark)
                    break
        piece = text[start:end].strip()
        if piece:
            pieces.append(piece)
        start = end
    return pieces


def spread(items, count):
    """`count` items spread evenly over the list, always including the first and the last."""
    if len(items) <= count:
        return list(items)
    if count == 1:
        return [items[0]]
    return [items[round(i * (len(items) - 1) / (count - 1))] for i in range(count)]


# --- plain text of any size ---------------------------------------------------------------


def read_text(path, size, chunk, count):
    """Pieces taken evenly across the file, so a 1 GB log is sampled from start to end."""
    width = chunk * 3  # Bytes: up to three per Thai character
    full = size <= width * count
    offsets = (
        list(range(0, size, width))
        if full
        else [round(i * (size - width) / (count - 1)) for i in range(count)]
    )
    pieces, taken = [], 0
    with Path(path).open("rb") as stream:
        for offset in offsets:
            stream.seek(offset)
            data = stream.read(width)
            taken += len(data)
            text = decode(data) or data.decode("utf-8", errors="replace")
            if offset and "\n" in text[:300]:
                text = text.split("\n", 1)[1]  # Drop the line that was cut in half
            if offset + width < size and "\n" in text:
                text = text.rsplit("\n", 1)[0]
            text = text.strip()
            if text:
                pieces.extend(split_text(text, chunk) if full else [text[:chunk]])
    kept = spread(pieces, count)
    if full:
        return Reading(kept, min(1.0, sum(map(len, kept)) / max(1, sum(map(len, pieces)))))
    return Reading(kept, min(1.0, taken / size))


# --- Office documents -----------------------------------------------------------------------


def members(path, pattern):
    with zipfile.ZipFile(path) as archive:
        names = [n for n in archive.namelist() if re.fullmatch(pattern, n)]
    return sorted(names, key=lambda n: [int(d) for d in re.findall(r"\d+", n)] or [0])


class Limited:
    """A file-like wrapper that stops a zip bomb: no more than the cap is ever read."""

    def __init__(self, stream, cap):
        self.stream, self.left = stream, cap

    def read(self, count=-1):
        count = self.left if count is None or count < 0 else min(count, self.left)
        data = self.stream.read(count)
        self.left -= len(data)
        return data


def local(tag):
    return tag.rsplit("}", 1)[-1]


def xml_paragraphs(path, member, paragraph, text_tags, breaks=()):
    """Paragraphs of text from one XML member of an archive, streamed so memory stays small."""
    with zipfile.ZipFile(path) as archive, archive.open(member) as raw:
        buffer = []
        for _, element in ET.iterparse(Limited(raw, UNZIP_CAP), events=("end",)):
            name = local(element.tag)
            if name in text_tags:
                buffer.append(element.text or "")
            elif name == "tab":
                buffer.append("\t")
            elif name in breaks:
                buffer.append("\n")
            elif name == paragraph:
                line = "".join(buffer).strip()
                buffer.clear()
                element.clear()
                if line:
                    yield line


def docx_units(path):
    for member in members(path, r"word/document\.xml"):
        yield from xml_paragraphs(path, member, "p", {"t"}, {"br", "cr"})


def pptx_units(path):
    for number, member in enumerate(members(path, r"ppt/slides/slide\d+\.xml"), 1):
        yield f"[สไลด์ {number}]"
        yield from xml_paragraphs(path, member, "p", {"t"})


def odf_units(path):
    with zipfile.ZipFile(path) as archive, archive.open("content.xml") as raw:
        for _, element in ET.iterparse(Limited(raw, UNZIP_CAP), events=("end",)):
            if local(element.tag) in {"p", "h"}:
                line = "".join(element.itertext()).strip()
                element.clear()
                if line:
                    yield line


def column(reference):
    """The place of a cell like "C7" in its row, counted from 0; 0 when the file does not say."""
    place = 0
    for letter in re.match(r"[A-Z]{0,3}", reference)[0]:
        place = place * 26 + ord(letter) - 64
    return max(0, place - 1)


def xlsx_units(path):
    shared = []
    with zipfile.ZipFile(path) as archive:
        if "xl/sharedStrings.xml" in archive.namelist():
            with archive.open("xl/sharedStrings.xml") as raw:
                for _, element in ET.iterparse(Limited(raw, UNZIP_CAP), events=("end",)):
                    if local(element.tag) == "si":
                        shared.append(
                            "".join(t.text or "" for t in element.iter() if local(t.tag) == "t")
                        )
                        element.clear()
                        if len(shared) > 500_000:
                            break
    for number, member in enumerate(members(path, r"xl/worksheets/sheet\d+\.xml"), 1):
        yield f"[ชีต {number}]"
        with zipfile.ZipFile(path) as archive, archive.open(member) as raw:
            row, kind, value = [], "", ""
            for event, element in ET.iterparse(Limited(raw, UNZIP_CAP), events=("start", "end")):
                name = local(element.tag)
                if event == "start":
                    if name == "c":
                        kind, value = element.get("t", ""), ""
                        # An empty cell is left out of the file: without this the next ones slide under its heading
                        row.extend([""] * (column(element.get("r", "")) - len(row)))
                    continue
                if name in {"v", "t"} and element.text is not None:
                    value = element.text
                elif name == "c":
                    row.append(
                        shared[int(value)]
                        if kind == "s" and value.isdigit() and int(value) < len(shared)
                        else value
                    )
                    element.clear()
                elif name == "row":
                    line = "\t".join(row).rstrip("\t")
                    row = []
                    element.clear()
                    if line.strip():
                        yield line


def rtf_units(path):
    data = Path(path).read_bytes()[:RTF_CAP].decode("cp1252", errors="replace")
    data = re.sub(r"\{\\\*[^{}]*\}", "", data)
    data = re.sub(r"\\u(-?\d+)\??", lambda m: chr(int(m[1]) % 65536), data)
    data = re.sub(
        r"\\'([0-9a-fA-F]{2})", lambda m: bytes([int(m[1], 16)]).decode("cp874", "replace"), data
    )
    data = re.sub(r"\\(par|line)\b ?", "\n", data)
    data = re.sub(r"\\[a-zA-Z]+-?\d* ?|[{}]", "", data)
    yield from (line.strip() for line in data.splitlines() if line.strip())


OFFICE_READERS = {
    ".docx": docx_units,
    ".pptx": pptx_units,
    ".xlsx": xlsx_units,
    ".odt": odf_units,
    ".ods": odf_units,
    ".odp": odf_units,
    ".rtf": rtf_units,
}


def pooled(units, chunk, count, deadline):
    """Gather chunks from a stream of paragraphs, then spread the ones kept over what was read."""
    chunks, buffer, size, characters = [], [], 0, 0
    stop = chunk * count * 3  # Reading far more than will be used only wastes time
    truncated = False
    for unit in units:
        buffer.append(unit)
        size += len(unit) + 1
        characters += len(unit)
        if size >= chunk:
            chunks.extend(split_text("\n".join(buffer), chunk))
            buffer, size = [], 0
        if characters > stop or time.monotonic() > deadline:
            truncated = True
            break
    if buffer:
        chunks.extend(split_text("\n".join(buffer), chunk))
    return chunks, truncated


def read_office(path, chunk, count, name):
    reader = OFFICE_READERS[Path(path).suffix.casefold()]
    try:
        chunks, truncated = pooled(reader(path), chunk, count, time.monotonic() + BUDGET_SECONDS)
    except (zipfile.BadZipFile, ET.ParseError, KeyError, OSError) as error:
        raise DocumentError("failed", name) from error
    if not chunks:
        raise DocumentError("empty", name)
    kept = spread(chunks, count)
    covered = (
        len(kept) / len(chunks) if not truncated else min(0.99, len(kept) / max(len(chunks), 1))
    )
    return Reading(kept, covered, exact=not truncated)


# --- PDF ------------------------------------------------------------------------------------


def read_pdf(path, chunk, count, name):
    try:
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError
    except ImportError:
        raise DocumentError("no_pdf_reader", name) from None
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            raise DocumentError("encrypted", name)
        total = len(reader.pages)
        picks = spread(list(range(total)), count * 2)
        chunks, deadline = [], time.monotonic() + BUDGET_SECONDS
        read = 0
        for index in picks:
            text = (reader.pages[index].extract_text() or "").strip()
            read += 1
            if text:
                chunks.append(f"[หน้า {index + 1}]\n" + text[: chunk * 2])
            if time.monotonic() > deadline:
                break
    except DocumentError:
        raise
    except (PyPdfError, OSError, ValueError, KeyError, RecursionError) as error:
        raise DocumentError("failed", name) from error
    if not chunks:
        raise DocumentError("empty", name)  # A scanned PDF has no text layer
    pieces = []
    for text in chunks:
        pieces.extend(split_text(text, chunk)[:2])
    return Reading(spread(pieces, count), min(1.0, read / max(total, 1)))


# --- entry point -----------------------------------------------------------------------------


def read_pieces(item, *, local_model=True, question=""):
    """The pieces of an attached file to summarise, and how much of the file they cover."""
    limits = LOCAL if local_model else ONLINE
    chunk, count = limits["chunk"], limits["chunks"]
    if item.kind == "text":
        return read_text(item.path, item.size, chunk, count)
    if item.kind == "office":
        return read_office(item.path, chunk, count, item.name)
    if item.kind == "pdf":
        return read_pdf(item.path, chunk, count, item.name)
    if item.kind == "audio":
        from . import audio_summary

        try:
            text, _ = audio_summary.read_audio_for_document(item.path, item.name)
        except Exception as exc:  # noqa: BLE001
            raise DocumentError("failed", item.name) from exc
        pieces = split_text(text, chunk)
        return Reading(spread(pieces, count), 1.0 if len(pieces) <= count else count / len(pieces))
    if item.kind == "video":
        from .video_files import video_text

        try:
            pieces = split_text(video_text(item.path, item.name), chunk)
        except Exception as exc:  # noqa: BLE001 - a broken file fails in as many ways as there are formats
            raise DocumentError("failed", item.name) from exc
        return Reading(spread(pieces, count), 1.0 if len(pieces) <= count else count / len(pieces))
    if item.kind == "folder":
        from .folder_files import folder_text

        return Reading([folder_text(item.path, item.name, question, local_model=local_model)], 1.0)
    raise DocumentError("failed", item.name)


# --- images ---------------------------------------------------------------------------------


def image_jpeg(path, name="", *, longest=1600, limit=4_000_000):
    """A reduced JPEG of an image for a model that can see, or AttachError if it cannot be read."""
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QImageReader

    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid() and max(size.width(), size.height()) > longest:
        scale = longest / max(size.width(), size.height())
        reader.setScaledSize(size * scale)
    image = reader.read()
    if image.isNull():
        raise AttachError("corrupt", name or Path(path).name)
    for quality in (82, 70, 55):
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "JPEG", quality)
        if len(buffer.data()) <= limit:
            return bytes(buffer.data())
    raise AttachError("too_big", name or Path(path).name)
