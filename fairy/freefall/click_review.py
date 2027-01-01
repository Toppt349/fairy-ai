"""Windows adaptation of Opensky 0.9.9 app/controls/review.js (MIT)."""

from io import BytesIO
from math import ceil

from PIL import Image, ImageChops

from .core.capture.gate import encode_jpeg


def patch_matches(observation, current, x, y, *, region=None):
    """Compare the proposed click neighborhood under identical JPEG settings."""
    return patches_match(observation, current, [(x, y)], region=region)


def patches_match(observation, current, points, *, region=None):
    """Check all endpoints against one capture and one JPEG encoding."""
    with Image.open(BytesIO(observation)) as before:
        if before.size != current.size:
            return False
        with Image.open(BytesIO(encode_jpeg(current))) as after:
            return all(_matches(before, after, x, y, region) for x, y in points)


def _matches(before, after, x, y, region):
    width, height = before.size
    if not (0 <= x < width and 0 <= y < height):
        return False
    w, h = min(width, 240), min(height, 108)
    left = min(width - w, max(0, round(x - w / 2)))
    top = min(height - h, max(0, round(y - h / 2)))
    box = left, top, left + w, top + h
    if region is not None:
        x1, y1, x2, y2 = region
        box = max(0, x1 - 4), max(0, y1 - 4), min(width, x2 + 4), min(height, y2 + 4)
        w, h = box[2] - box[0], box[3] - box[1]
    old = before.crop(box).convert("RGB")
    new = after.crop(box)
    delta = ImageChops.difference(old, new)
    limit = min(320, ceil(w * h * 0.003))
    if region is not None:
        limit = max(78, limit)
    changed = 0
    red, green, blue = delta.split()
    for r, g, b in zip(red.tobytes(), green.tobytes(), blue.tobytes()):
        if r + g + b > 84:
            changed += 1
            if changed > limit:
                return False
    return True
