"""Where finished presentations live while Fairy works with them: one folder per deck in the app's data folder.

Each folder keeps the .pptx, the deck as JSON (with its pictures as files), and a contact sheet picture that the
chat shows. Nothing is written anywhere the user did not choose except this folder; "save as" copies the file.
"""

import json
import secrets
import shutil
import time
from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt
from PySide6.QtGui import QImage

from . import paths
from .deck_model import Deck, from_json, to_json
from .deck_preview import contact_sheet, slides_images

KEEP = 30  # Decks kept; older ones are removed


def root() -> Path:
    if paths.portable_root():
        return paths.data_dir() / "decks"
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    return Path(base) / "decks"


def folder(deck_id: str) -> Path | None:
    """The deck's folder, or None when the id is not one of ours (an id is never trusted as a path)."""
    if not deck_id or not all(c.isalnum() or c == "-" for c in deck_id) or len(deck_id) > 40:
        return None
    path = root() / deck_id
    return path if path.is_dir() else None


def new_id() -> str:
    return time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(2)


def pptx_path(deck_id: str) -> Path | None:
    place = folder(deck_id)
    return place / "deck.pptx" if place and (place / "deck.pptx").is_file() else None


def save(deck: Deck) -> str:
    """Write the deck's files; returns its id."""
    from . import deck_pptx  # Imported here so the app starts even without python-pptx

    deck_id = new_id()
    place = root() / deck_id
    place.mkdir(parents=True)
    deck_pptx.write(deck, str(place / "deck.pptx"))
    data = to_json(deck)
    data["images"] = {}
    for number, slide in enumerate(deck.slides):
        if slide.image:
            (place / f"picture{number}.jpg").write_bytes(slide.image)
            data["images"][str(number)] = {"file": f"picture{number}.jpg", "credit": slide.credit}
    (place / "deck.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    images = slides_images(deck, 760)
    contact_sheet(images, 2, 680, 14).save(str(place / "sheet.png"))
    prune()
    return deck_id


def load(deck_id: str) -> Deck | None:
    place = folder(deck_id)
    if place is None or not (place / "deck.json").is_file():
        return None
    try:
        data = json.loads((place / "deck.json").read_text(encoding="utf-8"))
        deck = from_json(data)
    except (OSError, ValueError):
        return None
    if deck is None:
        return None
    from dataclasses import replace

    slides = list(deck.slides)
    for key, info in (data.get("images") or {}).items():
        try:
            number, path = int(key), place / Path(info["file"]).name
            if 0 <= number < len(slides) and path.is_file():
                slides[number] = replace(
                    slides[number], image=path.read_bytes(), credit=info.get("credit", "")
                )
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return replace(deck, slides=tuple(slides))


def sheet_image(deck_id: str, width: int, ratio: float = 1.0) -> QImage | None:
    """The deck's contact sheet scaled to `width` logical pixels, for showing in the chat."""
    place = folder(deck_id)
    if place is None:
        return None
    image = QImage(str(place / "sheet.png"))
    if image.isNull():
        return None
    scaled = image.scaledToWidth(round(width * ratio), Qt.TransformationMode.SmoothTransformation)
    scaled.setDevicePixelRatio(ratio)
    return scaled


def prune(keep: int = KEEP) -> None:
    try:
        folders = sorted(p for p in root().iterdir() if p.is_dir())
    except OSError:
        return
    for old in folders[:-keep]:
        shutil.rmtree(old, ignore_errors=True)
