"""Qt-free 720p screen-change streamer for real-time multimodal AI sessions.

Captures the desktop via Pillow (`ImageGrab`), downscales to max 1280px wide (720p), encodes as
compact JPEG, and compares a tiny 96x60 grayscale thumbnail so frames are only emitted when the
screen actually changes (or on a slow heartbeat), saving 70-90% of bandwidth/tokens.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from .freefall.gate import ChangeGate, encode_jpeg


@dataclass(frozen=True)
class ScreenFrame:
    """One captured 720p JPEG frame with its original screen dimensions."""

    jpeg: bytes
    screen_width: int
    screen_height: int
    width: int
    height: int
    captured_at: float


def frame_diff(prev_thumb: bytes | None, cur_thumb: bytes) -> float:
    """Normalized mean absolute pixel difference (0.0..1.0) between two equal-size grayscale thumbs."""
    if prev_thumb is None or len(prev_thumb) != len(cur_thumb) or not cur_thumb:
        return 1.0
    total = sum(abs(a - b) for a, b in zip(prev_thumb, cur_thumb))
    return total / (len(cur_thumb) * 255.0)


def encode_image(
    image,
    *,
    max_width: int = 1280,
    quality: int = 68,
) -> tuple[bytes, bytes, int, int, int, int]:
    """Resize a PIL Image to <= max_width, returning (jpeg_bytes, 32x18_gray_thumb, orig_w, orig_h, w, h)."""
    from PIL import Image

    rgb = image.convert("RGB")
    orig_w, orig_h = rgb.size
    if orig_w > max_width:
        new_h = max(1, round(orig_h * (max_width / orig_w)))
        scaled = rgb.resize((max_width, new_h), Image.Resampling.BILINEAR)
    else:
        scaled = rgb
    w, h = scaled.size
    thumb = scaled.convert("L").resize((32, 18), Image.Resampling.BILINEAR).tobytes()
    return encode_jpeg(scaled, quality), thumb, orig_w, orig_h, w, h


class ScreenChangeStreamer:
    """Stateful screen sampler that only emits a JPEG frame when the screen visibly changes."""

    def __init__(
        self,
        *,
        max_width: int = 1280,
        quality: int = 68,
        change_threshold: float = 0.015,
        heartbeat_s: float = 8.0,
        grabber=None,
    ) -> None:
        self.max_width = max_width
        self.quality = quality
        self.change_threshold = change_threshold
        self.heartbeat_s = heartbeat_s
        self._grabber = grabber
        self.reset()

    def reset(self) -> None:
        self.gate = ChangeGate(self.change_threshold * 255, self.heartbeat_s)
        self._size = None

    def _grab(self):
        if self._grabber is not None:
            return self._grabber()
        from PIL import ImageGrab

        return ImageGrab.grab()

    def poll(self, *, force: bool = False, now: float | None = None) -> ScreenFrame | None:
        """Capture once; return a ScreenFrame only if changed, forced, or past heartbeat."""
        ts = time.monotonic() if now is None else now
        try:
            image = self._grab()
        except Exception:  # noqa: BLE001
            return None
        if image is None:
            return None
        if force or self._size != image.size:
            self.reset()
        if not self.gate.check(image, ts)[0]:
            return None
        self._size = image.size
        jpeg, _, orig_w, orig_h, w, h = encode_image(
            image, max_width=self.max_width, quality=self.quality
        )
        return ScreenFrame(
            jpeg=jpeg,
            screen_width=orig_w,
            screen_height=orig_h,
            width=w,
            height=h,
            captured_at=ts,
        )
