"""Small pictures of attached images, for the chips before sending and the message after."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QImageReader, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

CHIP = 36  # A picture's height on a chip
SHOWN = 160  # And under a sent message


def preview(path: str, side: int) -> QPixmap | None:
    """The picture reduced to fit a square of `side`, or None when it cannot be read."""
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)  # Phone photos say which way up they are
    size = reader.size()
    if size.isValid() and max(size.width(), size.height()) > side:
        reader.setScaledSize(size.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    return None if image.isNull() else QPixmap.fromImage(image)


def decorate(chip, item) -> None:
    """Put the picture on an attached image's chip."""
    if item.kind == "image" and (picture := preview(item.path, CHIP * 2)):
        chip.setIcon(QIcon(picture))
        chip.setIconSize(QSize(CHIP, CHIP))
        chip.setMinimumHeight(CHIP + 10)


def taken(attachments) -> list[tuple[str, QPixmap]]:
    """(name, picture) of the images being sent, read now while the files are surely there."""
    return [
        (item.name, picture)
        for item in attachments
        if item.kind == "image" and (picture := preview(item.path, SHOWN * 2))
    ]


def row(pictures) -> QWidget:
    holder = QWidget()
    line = QHBoxLayout(holder)
    line.setContentsMargins(0, 2, 0, 2)
    line.setSpacing(8)
    for name, picture in pictures:
        shown = QLabel()
        shown.setObjectName("attachedPicture")
        scale = picture.devicePixelRatio()
        small = picture.scaled(
            int(SHOWN * scale),
            int(SHOWN * scale),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        shown.setPixmap(small)
        shown.setToolTip(name)
        shown.setAccessibleName(name)
        line.addWidget(shown)
    line.addStretch()
    return holder
