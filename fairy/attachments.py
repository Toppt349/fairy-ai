"""Files the user attaches to a message, by button or by dropping them on Fairy.

Small text files travel inside the message. Anything larger, and every PDF, Office document and
image, is only checked here and read later, in pieces, when the message is sent.
"""

import codecs
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

INLINE_CHARS = 6_000  # Longer text is read in pieces: a message holds 8,000 characters with the user's words
INLINE_BYTES = 32_000  # Text files up to this size are put straight into the message
MAX_SIZE = 1 << 30  # 1 GB: the largest file Fairy accepts
MAX_FILES = 5
TEXT_SUFFIXES = frozenset(
    ".txt .md .markdown .rst .csv .tsv .json .jsonl .log .ini .cfg .conf .toml .yaml .yml .xml "
    ".html .htm .css .js .ts .tsx .jsx .py .pyi .java .kt .c .h .cpp .hpp .cs .go .rs .rb .php "
    ".swift .sql .sh .bat .cmd .ps1 .tex .srt".split()
)
OFFICE_SUFFIXES = frozenset(".docx .xlsx .pptx .odt .ods .odp .rtf".split())
LEGACY_SUFFIXES = frozenset(".doc .xls .ppt".split())  # Binary Office files need other tools
IMAGE_SUFFIXES = frozenset(".png .jpg .jpeg .webp .gif .bmp".split())
PDF_SUFFIXES = frozenset({".pdf"})
AUDIO_SUFFIXES = frozenset(".mp3 .wav .m4a .ogg .flac .webm .aac .wma .opus".split())
VIDEO_SUFFIXES = frozenset(".mp4 .m4v .mov .mkv .avi .wmv".split())
VIDEO_HEAD = re.compile(rb"....(?:ftyp|moov|mdat|wide|free|skip)|\x1a\x45\xdf\xa3|RIFF|\x30\x26\xb2\x75", re.S)
KINDS = (
    ("text", TEXT_SUFFIXES),
    ("office", OFFICE_SUFFIXES),
    ("pdf", PDF_SUFFIXES),
    ("image", IMAGE_SUFFIXES),
    ("audio", AUDIO_SUFFIXES),
    ("video", VIDEO_SUFFIXES),
)
SECRET_NAME = re.compile(
    r"(^|[\\/._-])(env|secrets?|passwords?|passwd|credentials?|tokens?|private[-_ ]?key|id_rsa|"
    r"apikeys?|api[-_ ]?keys?)([._-]|$)|\.(pem|pfx|p12|key|kdbx)$",
    re.I,
)


class AttachError(Exception):
    """Why a file could not be attached: unsupported, legacy, too_big, unreadable, binary, empty,
    corrupt, limit or budget."""

    def __init__(self, code, name=""):
        super().__init__(code)
        self.code = code
        self.name = name


def size_text(size):
    for unit, step in (("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if size >= step:
            return f"{size / step:.1f} {unit}"
    return f"{size} B"


@dataclass(frozen=True)
class Attachment:
    name: str
    text: str  # The whole content for a small text file; empty for everything read later
    secret: bool  # The name looks like it holds passwords or keys
    path: str = ""
    kind: str = "text"  # text, office, pdf, image, audio, video or folder
    size: int = 0
    temp: bool = False  # A screen picture Fairy took itself; deleted when no longer needed

    @property
    def deferred(self):
        """True when the content is read only when the message is sent: long files, and tables, which are added up."""
        return self.kind != "text" or not self.text or Path(self.name).suffix.casefold() in {".csv", ".tsv"}

    @property
    def block(self):
        if self.deferred:
            # Only a marker: the content is summarised or looked at separately.
            return f"\n[{self.name} · {'folder' if self.kind == 'folder' else size_text(self.size)}]"
        return f"\n[{self.name}]\n{self.text}"


def kind_of(path):
    suffix = Path(path).suffix.casefold()
    for kind, suffixes in KINDS:
        if suffix in suffixes:
            return kind
    return None


SUPPORTED = TEXT_SUFFIXES | OFFICE_SUFFIXES | PDF_SUFFIXES | IMAGE_SUFFIXES | AUDIO_SUFFIXES | VIDEO_SUFFIXES


def decode(data):
    for encoding in ("utf-8-sig", "cp874"):  # Thai Windows editors often save as cp874
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return None


def looks_binary(head):
    """True when the start of a file is neither UTF-8 nor Thai Windows text."""
    try:
        codecs.getincrementaldecoder("utf-8-sig")().decode(head)  # A cut-off character is fine
        return False
    except UnicodeDecodeError:
        return decode(head[:4096]) is None


def load(path):
    """Check one dropped or chosen file. Raises AttachError with a reason code."""
    path = Path(path)
    name = path.name or str(path)
    try:
        if path.is_dir():
            return Attachment(name, "", False, str(path), "folder")
        kind = kind_of(path)
        if kind is None:
            raise AttachError(
                "legacy" if path.suffix.casefold() in LEGACY_SUFFIXES else "unsupported", name
            )
        size = path.stat().st_size
        if size == 0:
            raise AttachError("empty", name)
        if size > MAX_SIZE:
            raise AttachError("too_big", name)
        secret = bool(SECRET_NAME.search(name))
        with path.open("rb") as stream:
            head = stream.read(INLINE_BYTES + 1 if kind == "text" else 8)
    except OSError:
        raise AttachError("unreadable", name) from None
    if kind == "text":
        if b"\x00" in head:
            raise AttachError("binary", name)
        if size <= INLINE_BYTES:
            text = decode(head)
            if text is None:
                raise AttachError("binary", name)
            if len(text) <= INLINE_CHARS:
                return Attachment(name, text, secret, str(path), "text", size)
        # Larger text is read in pieces later; only check now that the start of it is text.
        if looks_binary(head):
            raise AttachError("binary", name)
    elif kind == "office":
        # OOXML and OpenDocument files are zip archives; RTF starts with "{\\rtf".
        if path.suffix.casefold() == ".rtf":
            if not head.startswith(b"{\\rtf"):
                raise AttachError("corrupt", name)
        elif not zipfile.is_zipfile(path):
            raise AttachError("corrupt", name)
    elif kind == "pdf" and not head.startswith(b"%PDF") or kind == "video" and not VIDEO_HEAD.match(head):
        raise AttachError("corrupt", name)
    return Attachment(name, "", secret, str(path), kind, size)


def chip_text(item, limit=22):
    """A short label for a file chip: the name, and the size for files that are read later."""
    shown = item.name if len(item.name) <= limit else item.name[: limit - 3] + "…"
    return f"{shown} · {size_text(item.size)}" if item.deferred and item.kind != "folder" else shown


def total_length(attachments):
    return sum(len(item.block) for item in attachments)
