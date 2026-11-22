"""Reading a request about the camera, and answering it from what the camera tools really report.

This is the Vision router: it looks at the words, then at what the camera service can really do right now, and picks the
tool. Opening and closing go to the camera service; "how many fingers", "which gesture", "is anyone there", "arms up" and
"do you see my face" go to the hand, body and face analysis (switched on for the question and back off afterwards); "what
am I holding" and "describe this" send a fresh picture to the chat model. It never says the camera is open unless the
service reports a live frame, never answers from guesswork, and says plainly what is missing (no OpenCV, no camera,
permission refused, a model file not downloaded yet).
"""

import re
import time
from collections import Counter
from dataclasses import dataclass

from PySide6.QtCore import QEventLoop, QTimer

from .geometry import FINGER_NAMES_TH
from .gestures import gesture_name

I = re.IGNORECASE  # noqa: E741 (short on purpose in the tables below)

# "เปิด" (open) contains "ปิด" (close), so a close word must not be the end of "เปิด"
OPEN = re.compile(
    r"(?:เปิด|เริ่ม|open|start|turn\s*on)\s*(?:ใช้งาน\s*)?(?:the\s+|my\s+)?(?:กล้อง|เว็บแคม|webcam|camera)",
    I,
)
CLOSE = re.compile(
    r"(?:(?<!เ)ปิด|หยุด|close|stop|turn\s*off)\s*(?:ใช้งาน\s*)?(?:the\s+|my\s+)?(?:กล้อง|เว็บแคม|webcam|camera)",
    I,
)
CAMERA = re.compile(r"กล้อง|เว็บแคม|webcam|camera", I)
QUESTION = re.compile(r"ยังไง|อย่างไร|ทำไม|\bhow (?:do|to|can|does)\b|\bwhy\b", I)

FINGERS = re.compile(r"กี่นิ้ว|นับนิ้ว|นิ้ว.{0,8}(?:กี่|เท่าไหร่|เท่าไร)|how many fingers|count.{0,12}fingers", I)
GESTURE = re.compile(
    r"ท่า(?:ทาง)?.{0,8}(?:อะไร|ไหน|ไรอยู่)|ทำท่า.{0,6}อะไร|what gesture|which gesture", I
)
ARMS = re.compile(r"ยกแขน|แขน.{0,6}(?:กี่|ยก|ไหน)|arms? (?:up|raised)", I)
PERSON = re.compile(
    r"มีคน|เห็นคน|คน.{0,4}อยู่(?:ไหม|มั้ย|หรือเปล่า)|ใคร.{0,4}อยู่|is (?:there )?(?:anyone|a person|someone)|anyone (?:there|in)",
    I,
)
FACE = re.compile(r"เห็นหน้า|หน้าฉัน|หน้าตรง|มองกล้อง|see my face|face (?:visible|detected)", I)
DESCRIBE = re.compile(
    r"ถืออะไร|นี่คืออะไร|นี้คืออะไร|เห็นอะไร|มีอะไร(?:อยู่)?(?:บน|ใน|ตรง|ข้าง|ด้าน)|ในภาพ|อธิบายภาพ|ภาพตรงหน้า|อะไรอยู่|"
    r"what(?:'s| is| am i)? (?:this|holding|in front|on the)|describe|what do you see|what am i holding",
    I,
)
LOOK = re.compile(r"ดู|อะไร|นี่คือ|เห็น|อธิบาย|ถ่าย|what|see|look|describe|photo", I)
MAX_LENGTH = 110

# What each question needs: the analysis layers that can answer it, best first.
NEEDS = {
    "fingers": ("hands",),
    "gesture": ("hands",),
    "arms": ("pose",),
    "person": ("pose", "face"),
    "face": ("face",),
}
LAYER_NAMES = {"hands": "มือและท่าทาง", "pose": "โครงร่างตัว", "face": "จุดบนใบหน้า"}
SIDES = {"Left": "มือซ้าย", "Right": "มือขวา"}
# The questions that only make sense about the camera, even when it is not open yet.
CAMERA_ONLY = {"fingers", "gesture", "arms"}


@dataclass(frozen=True)
class CameraIntent:
    action: str  # open, close, fingers, gesture, arms, person, face or describe
    wants_view: bool = False  # Kept for "open and look": the question is then "describe"
    opens: bool = False  # The words also ask to open the camera


@dataclass(frozen=True)
class Answer:
    text: str = ""  # A finished answer in Thai
    picture: bool = False  # Or: a fresh picture should go to the chat model with the question


def camera_intent(text: str, live: bool = False) -> CameraIntent | None:
    """What a sentence asks of the camera, or None for anything else. `live`: the camera is open right now."""
    text = (text or "").strip()
    if not text or len(text) > MAX_LENGTH or QUESTION.search(text):
        return None
    if CLOSE.search(text):
        return CameraIntent("close")
    opens = bool(OPEN.search(text))
    mentions = bool(CAMERA.search(text))
    for action, pattern in (
        ("fingers", FINGERS),
        ("gesture", GESTURE),
        ("arms", ARMS),
        ("person", PERSON),
        ("face", FACE),
        ("describe", DESCRIBE),
    ):
        if pattern.search(text) and (
            action in CAMERA_ONLY or live or mentions or opens or "ถืออะไร" in text
        ):
            return CameraIntent(action, opens=opens)
    if opens:
        return CameraIntent("describe", opens=True) if LOOK.search(text) else CameraIntent("open")
    return None


# -- running a request -----------------------------------------------------------------------------------


def wait_for(signal, count: int, timeout: float, keep) -> list:
    """Collect up to `count` values a signal sends (those `keep` accepts) within `timeout` seconds, with the app running."""
    found: list = []
    loop = QEventLoop()

    def take(value):
        if keep(value):
            found.append(value)
            if len(found) >= count:
                loop.quit()

    signal.connect(take)
    QTimer.singleShot(int(timeout * 1000), loop.quit)
    loop.exec()
    signal.disconnect(take)
    return found


def ensure_live(camera, source: str) -> str:
    """ "" when the camera is live; otherwise the sentence that says why not."""
    if camera.state == "live":
        return ""
    state = camera.open_and_wait(source)
    if state == "live":
        return ""
    from .service import ERRORS

    if camera.detail == "denied" or (state == "closed" and not camera.active):
        return "ยังไม่ได้เปิดกล้องค่ะ เพราะไม่ได้รับอนุญาต"
    return "เปิดกล้องไม่ได้ค่ะ: " + ERRORS.get(camera.detail, "กล้องมีปัญหา")


def analyse(camera, layers, source: str, count: int = 6, timeout: float = 10.0):
    """Fresh analysis results for these layers. The layer is switched on for the question and off again after it
    (the models are loaded only for as long as it takes). Returns (results, layer_used, message)."""
    vision = camera.vision
    layer = next((name for name in layers if not vision.missing_for(name)), None)
    if layer is None:
        wanted = LAYER_NAMES[layers[0]]
        return (
            [],
            None,
            f"ต้องมีไฟล์โมเดลของ “{wanted}” ก่อนค่ะ ไปที่หน้า “กล้องและการมองเห็น” เปิดสวิตช์นั้นแล้วกดดาวน์โหลด (ผมไม่ดาวน์โหลดเองโดยไม่ถามค่ะ)",
        )
    started = time.monotonic()
    was_on = layer in vision.layers()
    if not was_on:
        vision.set_layer(layer, True, source)
    try:
        results = wait_for(
            vision.result, count, timeout, lambda a: layer in a.layers and a.stamp >= started
        )
    finally:
        if not was_on:
            vision.set_layer(layer, False, source)
    if not results:
        return [], layer, "ตรวจจากกล้องไม่ทันค่ะ (ยังไม่มีภาพที่ประมวลผลเสร็จ) ลองอีกครั้ง"
    return results, layer, ""


def describe_fingers(results) -> str:
    """The finger count that most pictures agree on, per hand, in words."""
    by_hand: dict[str, list] = {}
    for result in results:
        for hand in result.hands:
            by_hand.setdefault(hand.label, []).append(hand)
    if not by_hand:
        return "ตอนนี้ไม่เห็นมือในภาพค่ะ ลองยกมือให้อยู่ในกรอบกล้อง"
    parts, total = [], 0
    for label, hands in sorted(by_hand.items()):
        count = Counter(h.count for h in hands).most_common(1)[0][0]
        shape = [h for h in hands if h.count == count][-1]
        out = [FINGER_NAMES_TH[name] for name, value in shape.fingers.items() if value]
        total += count
        parts.append(
            f"{SIDES.get(label, label)} {count} นิ้ว" + (f" ({' '.join(out)})" if out else "")
        )
    seen = len(by_hand)
    return "เห็น " + ", ".join(parts) + (f" รวม {total} นิ้ว" if seen > 1 else "") + " ค่ะ"


def describe_gesture(results) -> str:
    stable = Counter()
    raw = Counter()
    for result in results:
        for hand in result.hands:
            if hand.stable:
                stable[(hand.label, hand.stable)] += 1
            elif hand.gesture and hand.gesture != "None" and hand.gesture_score >= 0.6:
                raw[(hand.label, hand.gesture)] += 1
    chosen = stable or raw
    if not chosen:
        seen = any(r.hands for r in results)
        return "เห็นมือแต่ยังไม่เห็นท่าที่ชัดเจนค่ะ ลองทำท่าค้างไว้สักครู่" if seen else "ตอนนี้ไม่เห็นมือในภาพค่ะ"
    (label, gesture), _ = chosen.most_common(1)[0]
    return f"เห็น{SIDES.get(label, label)}ทำท่า “{gesture_name(gesture)}” ค่ะ"


def answer_question(intent: CameraIntent, camera, source: str) -> str:
    problem = ensure_live(camera, source)
    if problem:
        return problem
    results, layer, message = analyse(camera, NEEDS[intent.action], source)
    if message:
        return message
    if intent.action == "fingers":
        return describe_fingers(results)
    if intent.action == "gesture":
        return describe_gesture(results)
    if intent.action == "arms":
        pose = [r.pose.stable_raised for r in results if r.pose is not None]
        if not pose:
            return "ตอนนี้ไม่เห็นร่างกายในภาพค่ะ"
        raised = pose[-1]  # The newest steady reading: a pose must hold for a few pictures first
        return "ไม่ได้ยกแขนค่ะ" if raised == 0 else f"ยกแขนอยู่ {raised} ข้างค่ะ"
    if intent.action == "person":
        seen = sum(1 for r in results if (r.pose is not None) or (r.face is not None))
        basis = "ร่างกาย" if layer == "pose" else "ใบหน้า"
        if seen * 2 >= len(results):
            return f"เห็นคนอยู่ในภาพค่ะ (ตรวจจาก{basis})"
        return f"ไม่เห็นคนในภาพค่ะ (ตรวจจาก{basis}เท่านั้น ถ้าอยู่ไกลหรือถูกบังอาจตรวจไม่เจอ)"
    faces = [r.face for r in results if r.face is not None]
    if not faces:
        return "ไม่เห็นใบหน้าในภาพค่ะ"
    facing = faces[-1].facing_camera
    where = {True: "หันตรงกล้อง", False: "หันไปทางอื่น", None: ""}[facing]
    return f"เห็นใบหน้า {where} ค่ะ (ตรวจแค่ตำแหน่ง ไม่ระบุตัวตน)".replace("  ", " ")


def run(intent: CameraIntent, camera, source: str) -> Answer:
    """Carry the request out and describe the true result in Thai (or ask for a picture to be sent to the model)."""
    if intent.action == "close":
        if not camera.active:
            return Answer("กล้องปิดอยู่แล้วค่ะ")
        camera.close(source)
        return Answer("ปิดกล้องแล้วค่ะ และคืนอุปกรณ์กล้องให้ระบบเรียบร้อย")
    if intent.action == "open":
        if camera.state == "live":
            return Answer("กล้องเปิดอยู่แล้วค่ะ")
        problem = ensure_live(camera, source)
        return Answer(
            problem or "เปิดกล้องแล้วค่ะ จะมีกล้องเล็ก ๆ โผล่ข้าง Fairy Island และปิดได้ทุกเมื่อด้วยปุ่ม ×"
        )
    if intent.action == "describe":
        problem = ensure_live(camera, source)
        return Answer(problem) if problem else Answer(picture=True)
    return Answer(answer_question(intent, camera, source))


def reply(intent: CameraIntent, camera, source: str) -> str:
    """The text answer for any intent that has one (a picture request is answered by the chat model instead)."""
    return run(intent, camera, source).text
