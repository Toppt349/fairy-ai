"""Text and code files the user attaches to a message, by button or by dropping them on Fairy."""

import re
from dataclasses import dataclass
from pathlib import Path

MAX_BYTES = 32_000  # Per file, as before
MAX_FILES = 5
TEXT_SUFFIXES = frozenset(
    ".txt .md .markdown .rst .csv .tsv .json .jsonl .log .ini .cfg .conf .toml .yaml .yml .xml "
    ".html .htm .css .js .ts .tsx .jsx .py .pyi .java .kt .c .h .cpp .hpp .cs .go .rs .rb .php "
    ".swift .sql .sh .bat .cmd .ps1 .tex .srt".split()
)
SECRET_NAME = re.compile(
    r"(^|[\\/._-])(env|secrets?|passwords?|passwd|credentials?|tokens?|private[-_ ]?key|id_rsa|"
    r"apikeys?|api[-_ ]?keys?)([._-]|$)|\.(pem|pfx|p12|key|kdbx)$",
    re.I,
)


class AttachError(Exception):
    """Why a file could not be attached: unsupported, too_big, unreadable, binary, empty, folder."""

    def __init__(self, code, name=""):
        super().__init__(code)
        self.code = code
        self.name = name


@dataclass(frozen=True)
class Attachment:
    name: str
    text: str
    secret: bool  # The name looks like it holds passwords or keys

    @property
    def block(self):
        return f"\n[{self.name}]\n{self.text}"


def load(path):
    """Read one dropped or chosen file as text. Raises AttachError with a reason code."""
    path = Path(path)
    name = path.name or str(path)
    try:
        if path.is_dir():
            raise AttachError("folder", name)
        if path.suffix.casefold() not in TEXT_SUFFIXES:
            raise AttachError("unsupported", name)
        size = path.stat().st_size
        if size == 0:
            raise AttachError("empty", name)
        if size > MAX_BYTES:
            raise AttachError("too_big", name)
        data = path.read_bytes()
    except OSError:
        raise AttachError("unreadable", name) from None
    if b"\x00" in data:
        raise AttachError("binary", name)
    for encoding in ("utf-8-sig", "cp874"):  # Thai Windows editors often save as cp874
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise AttachError("binary", name)
    return Attachment(name, text, bool(SECRET_NAME.search(name)))


def total_length(attachments):
    return sum(len(item.block) for item in attachments)
