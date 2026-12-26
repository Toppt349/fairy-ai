"""What the model is made of: the build order, and how each object is coloured."""
import os

PARTS = ["legs", "coat", "hands", "neck", "head", "hair"]

# texture -> width, height
DRAFT = int(os.environ.get("FAIRY3D_DRAFT", 1))  # 2 makes everything at half size, for a quick look
SIZES = {"body": (4096 // DRAFT, 4096 // DRAFT), "hair": (4096 // DRAFT, 4096 // DRAFT), "face": (2048 // DRAFT, 2048 // DRAFT)}

# first word(s) of the object's name -> texture, how it is painted, relative sharpness
PAINT = {
    "coat": ("body", "coat", 1), "collar": ("body", "coat", 1), "lapel": ("body", "coat", 1), "panel": ("body", "coat", 1), "sleeve": ("body", "coat", 1),
    "cuff": ("body", "coat", 1), "stocking": ("body", "stocking", 0.8), "boot.L": ("body", "boot", 1), "boot.R": ("body", "boot", 1), "heel": ("body", "boot", 0.8),
    "sole": ("body", "sole", 0.8), "thigh": ("body", "skin", 0.6), "neck": ("body", "skin", 1), "hand": ("body", "hand", 1.8), "sweater": ("body", "sweater", 0.7), "shorts": ("body", "shorts", 0.7),
    "belt": ("body", "belt", 0.8), "hair": ("hair", "hair", 1), "hair.within": ("hair", "hair", 0.4), "tiles": ("hair", "hair", 1), "headband": ("body", "band", 0.8), "star.L": ("body", "band", 0.8), "star.R": ("body", "band", 0.8),
    "face": ("face", "face", 1), "ear": ("face", "ear", 1), "eyewhite": ("face", "eyewhite", 1.2), "iris": ("face", "iris", 4), "lash": ("face", "lash", 1),
    "lashwedge": ("face", "lash", 1)}

# material -> colour of the parts that need no painting
FLAT = {"blue": "4A6BC4", "edge": "4B5597", "metal": "C9CAD6", "black": "23232F", "white": "FBFBFE", "button": "F1F0F6", "emblem": "F3E3E0", "line": "3A3845",
        "line_soft": "8F93B5", "faintline": "C6ADAB", "browline": "8D839B", "mouthline": "94757A", "lidrim": "EAD2CD",
        "belt": "2C55A8", "coat": "E9E8F0", "boot": "2B2B47", "strap": "32313E"}


def kind(name):
    """(how it is painted, relative sharpness) of an object, or None for plain parts."""
    words = name.split(".")
    for n in (2, 1):
        p = PAINT.get(".".join(words[:n]))
        if p:
            return p[1:]
    return None


def texture_of(name):
    words = name.split(".")
    if words[0] in ("belt", "star", "boot") and len(words) > (1 if words[0] == "belt" else 2):
        return "flat"  # belt edges, inner stars, boot piping
    for n in (2, 1):
        p = PAINT.get(".".join(words[:n]))
        if p:
            return p[0]
    return "flat"
