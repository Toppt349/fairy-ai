"""An attached video as things a chat model can take: its speech as text, and a few still pictures with their times.

Everything is worked out on this PC; the pictures go only where the message itself goes.
"""

from pathlib import Path

from .audio_summary import format_timestamp, read_audio_for_document

FRAMES = {"local": 4, "online": 6}
LONGEST = 768


def moments(seconds: float, count: int) -> list[float]:
    """Times spread over a video, none at the very start or end, which are often black."""
    return [seconds * (index + 0.5) / count for index in range(count)]


def frames(path: str, count: int) -> list[tuple[float, bytes]]:
    """(time, JPEG) of `count` pictures spread over a video; fewer when some cannot be decoded, none on failure."""
    try:
        import av
    except ImportError:
        return []
    from PySide6.QtCore import QBuffer, QIODevice, Qt
    from PySide6.QtGui import QImage

    found = []
    try:
        with av.open(str(path)) as container:
            stream = next(iter(container.streams.video), None)
            if stream is None:
                return []
            seconds = (container.duration or 0) / 1_000_000
            for moment in moments(seconds, count) if seconds else [0.0]:
                container.seek(int(moment * 1_000_000))
                for frame in container.decode(stream):
                    if frame.time is not None and frame.time + 0.05 < moment:
                        continue  # A seek lands on the key frame before
                    data = frame.to_ndarray(format="rgb24")
                    height, width, _ = data.shape
                    image = QImage(data.tobytes(), width, height, width * 3, QImage.Format.Format_RGB888)
                    if max(width, height) > LONGEST:
                        image = image.scaled(
                            LONGEST, LONGEST, Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )  # fmt: skip
                    buffer = QBuffer()
                    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
                    image.save(buffer, "JPEG", 80)
                    found.append((moment, bytes(buffer.data())))
                    break
    except (av.FFmpegError, OSError, ValueError):
        pass  # What was decoded so far is still of use
    return found


def pictures_note(name: str, times: list[float]) -> str:
    said = ", ".join(format_timestamp(at) for at in times)
    return f"\n\n[{len(times)} ภาพที่แนบมาคือภาพนิ่งจากวิดีโอ {name} เรียงตามเวลา: {said}]"


def video_text(path: str, name: str, *, transcriber=None) -> str:
    """What is said in a video, with times, or a line that says why there are no words."""
    import av

    with av.open(str(Path(path))) as container:
        sound = bool(container.streams.audio)
        length = format_timestamp((container.duration or 0) / 1_000_000)
    if not sound:
        return f"[วิดีโอ: {name} · ความยาว {length} · ไม่มีเสียง]"
    try:
        text, _ = read_audio_for_document(path, name, transcriber=transcriber)
    except Exception:  # noqa: BLE001 - the speech reader is optional; the pictures still tell something
        return f"[วิดีโอ: {name} · ความยาว {length} · ถอดเสียงไม่สำเร็จ บอกผู้ใช้ด้วยว่าตอบจากภาพเท่านั้น]"
    return text.replace("[ไฟล์เสียง:", "[วิดีโอ:", 1)
