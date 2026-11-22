"""Reading a request about the camera, and answering it from what really happened.

This is the first part of the Vision router: it looks at the words, then at what the camera service can really do
right now. It never says the camera is open unless the service reports a live frame, and it says plainly what is
missing (no OpenCV, no camera, permission refused, or a feature that does not exist yet).
"""

import re
from dataclasses import dataclass

# "เปิด" (open) contains "ปิด" (close), so a close word must not be the end of "เปิด"
OPEN = re.compile(
    r"(?:เปิด|เริ่ม|open|start|turn\s*on)\s*(?:ใช้งาน\s*)?(?:the\s+|my\s+)?(?:กล้อง|เว็บแคม|webcam|camera)",
    re.IGNORECASE,
)
CLOSE = re.compile(
    r"(?:(?<!เ)ปิด|หยุด|close|stop|turn\s*off)\s*(?:ใช้งาน\s*)?(?:the\s+|my\s+)?(?:กล้อง|เว็บแคม|webcam|camera)",
    re.IGNORECASE,
)
LOOK = re.compile(r"ดู|อะไร|นี่คือ|เห็น|อธิบาย|ถ่าย|what|see|look|describe|photo", re.IGNORECASE)
QUESTION = re.compile(r"ยังไง|อย่างไร|ทำไม|\bhow\b|\bwhy\b", re.IGNORECASE)
MAX_LENGTH = 90


@dataclass(frozen=True)
class CameraIntent:
    action: str  # "open" or "close"
    wants_view: bool = False  # Also asks what the camera sees (not possible yet)


def camera_intent(text: str) -> CameraIntent | None:
    """A request to open or close the camera, or None for anything else."""
    text = (text or "").strip()
    if not text or len(text) > MAX_LENGTH or QUESTION.search(text):
        return None
    if CLOSE.search(text):
        return CameraIntent("close")
    if OPEN.search(text):
        return CameraIntent("open", wants_view=bool(LOOK.search(text)))
    return None


def reply(intent: CameraIntent, camera, source: str) -> str:
    """Carry the request out through the camera service and describe the true result in Thai."""
    if intent.action == "close":
        if not camera.active:
            return "กล้องปิดอยู่แล้วค่ะ"
        camera.close(source)
        return "ปิดกล้องแล้วค่ะ และคืนอุปกรณ์กล้องให้ระบบเรียบร้อย"
    if camera.state == "live":
        done = "กล้องเปิดอยู่แล้วค่ะ"
    else:
        state = camera.open_and_wait(source)
        if state != "live":
            if camera.detail == "denied" or (state == "closed" and not camera.active):
                return "ยังไม่ได้เปิดกล้องค่ะ เพราะไม่ได้รับอนุญาต"
            from .service import ERRORS

            return "เปิดกล้องไม่ได้ค่ะ: " + ERRORS.get(camera.detail, "กล้องมีปัญหา")
        done = "เปิดกล้องแล้วค่ะ จะมีกล้องเล็ก ๆ โผล่ข้าง Fairy Island และปิดได้ทุกเมื่อด้วยปุ่ม ×"
    if intent.wants_view:
        done += "\nแต่ตอนนี้ Fairy ยังตอบว่าเห็นอะไรในภาพไม่ได้ค่ะ (ส่วนมองภาพด้วย AI ยังไม่ได้เปิดใช้) จะไม่เดาให้ว่าเห็นอะไร"
    return done
