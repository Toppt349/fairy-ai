"""The pictures of the install window, drawn here from Fairy's colours and the icon beside this file."""

from math import cos, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ASSETS = Path(__file__).resolve().parent.parent / "fairy" / "assets"
CYAN, VIOLET, WHITE = (98, 230, 255), (166, 139, 250), (238, 243, 255)


def stick(size: int) -> Image.Image:
    """The user's picture for the program and the installer: Fairy's USB stick."""
    with Image.open(Path(__file__).with_name("icon.png")) as icon:
        return icon.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)


def glow(size, centre, radius, color, strength):
    """A soft round light as a transparent layer."""
    y, x = np.ogrid[: size[1], : size[0]]
    away = np.hypot(x - centre[0], y - centre[1]) / radius
    layer = np.zeros((size[1], size[0], 4), np.uint8)
    layer[..., :3] = color
    layer[..., 3] = (np.clip(1 - away, 0, 1) ** 2 * 255 * strength).astype(np.uint8)
    return Image.fromarray(layer)


def rings(size, centre, radius):
    """Fairy's orbit: thin circles, tick marks and two bright arcs."""
    layer = Image.new("RGBA", (size[0] * 2, size[1] * 2))
    pen = ImageDraw.Draw(layer)
    cx, cy, r = centre[0] * 2, centre[1] * 2, radius * 2

    def box(k):
        return (cx - r * k, cy - r * k, cx + r * k, cy + r * k)

    pen.ellipse(box(1.0), outline=(*VIOLET, 70), width=3)
    pen.ellipse(box(1.34), outline=(*CYAN, 34), width=2)
    pen.arc(box(1.16), 200, 290, fill=(*CYAN, 220), width=5)
    pen.arc(box(1.16), 30, 95, fill=(*VIOLET, 200), width=5)
    for n in range(60):
        a, long = 2 * pi * n / 60, 1.31 if n % 5 else 1.28
        pen.line(
            [(cx + r * k * cos(a), cy + r * k * sin(a)) for k in (long, 1.34)],
            fill=(*CYAN, 60 if n % 5 else 150),
            width=3,
        )
    return layer.resize(size, Image.Resampling.LANCZOS)


def stars(size, count, seed):
    dice = np.random.default_rng(seed)
    layer = Image.new("RGBA", size)
    pen = ImageDraw.Draw(layer)
    for _ in range(count):
        x, y, r = dice.uniform(0, size[0]), dice.uniform(0, size[1]), dice.uniform(0.6, 2.2)
        tone = CYAN if dice.random() < 0.6 else VIOLET
        pen.ellipse((x - r, y - r, x + r, y + r), fill=(*tone, int(dice.uniform(30, 150))))
    return layer


def background(path: Path) -> None:
    size = (1200, 800)
    x = np.linspace(0, 1, size[0])[None, :, None]
    y = np.linspace(0, 1, size[1])[:, None, None]
    low, high = np.array([8, 11, 22]), np.array([32, 27, 70])
    base = low + (high - low) * ((x + y) / 2) ** 1.5
    image = Image.fromarray(np.broadcast_to(base, (size[1], size[0], 3)).astype(np.uint8)).convert(
        "RGBA"
    )
    for layer in (
        glow(size, (1180, 800), 620, VIOLET, 0.34),
        glow(size, (0, 0), 520, CYAN, 0.16),
        stars(size, 60, 5),
        rings(size, (1150, 770), 190),
    ):
        image.alpha_composite(layer)
    image.convert("RGB").save(path)


def side(path: Path) -> None:
    """The tall picture on the first and last pages: the stick in its orbit, and the name."""
    size = (492, 942)  # Three times Inno's 164 x 314
    image = Image.new("RGBA", size)
    centre = (246, 380)
    for layer in (
        glow(size, centre, 330, (60, 120, 255), 0.75),
        glow(size, centre, 240, CYAN, 0.30),
        stars(size, 46, 11),
        rings(size, centre, 160),
    ):
        image.alpha_composite(layer)
    image.alpha_composite(stick(380), (centre[0] - 190, centre[1] - 190))
    pen = ImageDraw.Draw(image)
    for text, weight, points, top, tone in (
        ("Fairy", "Bold", 92, 628, WHITE),
        ("ผู้ช่วย AI ของคุณ", "Medium", 34, 752, CYAN),
    ):
        font = ImageFont.truetype(str(ASSETS / "fonts" / f"IBMPlexSansThai-{weight}.ttf"), points)
        pen.text((246, top), text, font=font, fill=tone, anchor="ma")
    # The edges fade so that the picture has no frame
    fade = Image.new("L", size)
    ImageDraw.Draw(fade).rectangle((34, 34, size[0] - 34, size[1] - 34), fill=255)
    fade = fade.filter(ImageFilter.GaussianBlur(22))
    image.putalpha(ImageChops.multiply(image.getchannel("A"), fade))
    image.save(path)


def make(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    background(folder / "back.png")
    side(folder / "side.png")
    stick(174).save(folder / "small.png")
    stick(256).save(folder / "fairy.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
