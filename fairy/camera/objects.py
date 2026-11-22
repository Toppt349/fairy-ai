"""Objects in the camera picture: a YOLOX detector run with onnxruntime, and a small tracker that follows them.

YOLOX (Megvii, Apache-2.0) is used instead of Ultralytics' YOLO models because those are AGPL-3.0, which does not fit an app
that is not itself AGPL. The model is the official `yolox_tiny.onnx` (COCO, 80 kinds of thing). It runs on the CPU with
onnxruntime, which the app already has for other jobs. Nothing leaves the computer, nothing is saved, and "person" is only a
box: there is no identification of anyone.

`ObjectDetector` loads the file when first used and gives it back with `close()`. `ObjectTracker` gives each thing a number
that stays the same while it stays in view, calls it stable after a few pictures, and reports when a stable thing appears or
goes. `held_by_hands` says which objects sit where a hand is: it is a position match in the picture, nothing more.
"""

from dataclasses import dataclass

from .models import ModelStore
from .trackers import ModelMissing

INPUT = 416
STRIDES = (8, 16, 32)
CONFIDENCE = 0.4
NMS_IOU = 0.45
MATCH_IOU = 0.25  # A box this much on top of last picture's box is the same thing
STABLE_HITS = 3  # Pictures a thing must be seen in before it counts
LOST_AFTER = 1.0  # Seconds without a match before a track is dropped
SMOOTH = 0.55  # Share of the new box in the shown box

COCO = (
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat", "traffic light",
    "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat", "dog", "horse", "sheep", "cow",
    "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella", "handbag", "tie", "suitcase", "frisbee",
    "skis", "snowboard", "sports ball", "kite", "baseball bat", "baseball glove", "skateboard", "surfboard",
    "tennis racket", "bottle", "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple",
    "sandwich", "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch",
    "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse", "remote", "keyboard", "cell phone",
    "microwave", "oven", "toaster", "sink", "refrigerator", "book", "clock", "vase", "scissors", "teddy bear",
    "hair drier", "toothbrush",
)  # fmt: skip
COCO_TH = (
    "คน", "จักรยาน", "รถยนต์", "มอเตอร์ไซค์", "เครื่องบิน", "รถบัส", "รถไฟ", "รถบรรทุก", "เรือ", "สัญญาณไฟจราจร",
    "หัวจ่ายน้ำดับเพลิง", "ป้ายหยุด", "เครื่องเก็บเงินที่จอดรถ", "ม้านั่ง", "นก", "แมว", "สุนัข", "ม้า", "แกะ", "วัว",
    "ช้าง", "หมี", "ม้าลาย", "ยีราฟ", "เป้สะพายหลัง", "ร่ม", "กระเป๋าถือ", "เนคไท", "กระเป๋าเดินทาง", "จานร่อน",
    "สกี", "สโนว์บอร์ด", "ลูกบอล", "ว่าว", "ไม้เบสบอล", "ถุงมือเบสบอล", "สเกตบอร์ด", "กระดานโต้คลื่น",
    "ไม้เทนนิส", "ขวด", "แก้วไวน์", "ถ้วย/แก้ว", "ส้อม", "มีด", "ช้อน", "ชาม", "กล้วย", "แอปเปิล",
    "แซนด์วิช", "ส้ม", "บรอกโคลี", "แครอท", "ฮอตดอก", "พิซซ่า", "โดนัท", "เค้ก", "เก้าอี้", "โซฟา",
    "ต้นไม้ในกระถาง", "เตียง", "โต๊ะอาหาร", "โถส้วม", "ทีวี", "แล็ปท็อป", "เมาส์", "รีโมต", "คีย์บอร์ด", "โทรศัพท์มือถือ",
    "ไมโครเวฟ", "เตาอบ", "เครื่องปิ้งขนมปัง", "อ่างล้างจาน", "ตู้เย็น", "หนังสือ", "นาฬิกา", "แจกัน", "กรรไกร", "ตุ๊กตาหมี",
    "ไดร์เป่าผม", "แปรงสีฟัน",
)  # fmt: skip
assert len(COCO) == len(COCO_TH) == 80


def thai_name(label: str) -> str:
    return COCO_TH[COCO.index(label)] if label in COCO else label


@dataclass(frozen=True)
class RawObject:
    label: str
    score: float
    box: tuple  # (x0, y0, x1, y1) in 0..1 of the picture


@dataclass
class ObjectInfo:
    track_id: int
    label: str
    label_th: str
    score: float
    box: tuple
    frames: int  # Pictures it has been seen in
    stable: bool


# -- the detector ---------------------------------------------------------------------------------


def letterbox(rgb):
    """The picture as YOLOX wants it: BGR floats 0..255, CHW, scaled to fit 416x416 and padded with grey.
    Returns (array, scale)."""
    import cv2
    import numpy as np

    height, width = rgb.shape[:2]
    scale = min(INPUT / height, INPUT / width)
    resized = cv2.resize(
        rgb,
        (max(1, int(width * scale)), max(1, int(height * scale))),
        interpolation=cv2.INTER_LINEAR,
    )
    canvas = np.full((INPUT, INPUT, 3), 114, np.uint8)
    canvas[: resized.shape[0], : resized.shape[1]] = resized
    bgr = canvas[:, :, ::-1]
    return np.ascontiguousarray(bgr.transpose(2, 0, 1), dtype=np.float32)[None], scale


def grids():
    """Cell positions and strides for every output row (the model gives raw offsets)."""
    import numpy as np

    cells, steps = [], []
    for stride in STRIDES:
        size = INPUT // stride
        x, y = np.meshgrid(np.arange(size), np.arange(size))
        cells.append(np.stack((x, y), 2).reshape(-1, 2))
        steps.append(np.full((size * size, 1), stride))
    return np.concatenate(cells, 0).astype(np.float32), np.concatenate(steps, 0).astype(np.float32)


def iou(a, b) -> float:
    left, top = max(a[0], b[0]), max(a[1], b[1])
    right, bottom = min(a[2], b[2]), min(a[3], b[3])
    inside = max(0.0, right - left) * max(0.0, bottom - top)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inside
    return inside / union if union > 0 else 0.0


def non_maximum(items, limit=40):
    """Keep the best box of each overlapping group of the same kind."""
    kept = []
    for item in sorted(items, key=lambda i: -i.score):
        if all(item.label != k.label or iou(item.box, k.box) < NMS_IOU for k in kept):
            kept.append(item)
        if len(kept) >= limit:
            break
    return kept


def decode(output, scale, width, height, confidence=CONFIDENCE) -> list:
    """Raw model output (1, 3549, 85) -> RawObject list with boxes in 0..1 of the original picture."""
    import numpy as np

    rows = np.asarray(output)[0].astype(np.float32)
    cells, steps = grids()
    if rows.shape[0] != cells.shape[0]:
        raise ValueError("unexpected output size")
    centre = (rows[:, :2] + cells) * steps
    size = np.exp(np.clip(rows[:, 2:4], -10, 10)) * steps
    classes = rows[:, 5:]
    best = classes.argmax(1)
    score = rows[:, 4] * classes[np.arange(len(rows)), best]
    keep = np.nonzero(score >= confidence)[0]
    found = []
    for index in keep:
        cx, cy = centre[index]
        w, h = size[index]
        box = (
            min(1.0, max(0.0, (cx - w / 2) / scale / width)),
            min(1.0, max(0.0, (cy - h / 2) / scale / height)),
            min(1.0, max(0.0, (cx + w / 2) / scale / width)),
            min(1.0, max(0.0, (cy + h / 2) / scale / height)),
        )
        if box[2] - box[0] > 0.01 and box[3] - box[1] > 0.01:
            found.append(RawObject(COCO[int(best[index])], float(score[index]), box))
    return non_maximum(found)


class ObjectDetector:
    """YOLOX-tiny through onnxruntime. Raises ModelMissing when the file has not been downloaded."""

    def __init__(self, store: ModelStore, *, confidence=CONFIDENCE, threads=2):
        import onnxruntime as ort

        if not store.has("objects"):
            raise ModelMissing("objects")
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.log_severity_level = 3
        self.session = ort.InferenceSession(
            str(store.path("objects")), options, providers=["CPUExecutionProvider"]
        )
        self.input = self.session.get_inputs()[0].name
        self.confidence = max(0.2, confidence)

    def detect(self, rgb, _stamp_ms=0) -> list:
        height, width = rgb.shape[:2]
        tensor, scale = letterbox(rgb)
        output = self.session.run(None, {self.input: tensor})[0]
        return decode(output, scale, width, height, self.confidence)

    def close(self) -> None:
        self.session = None


# -- following things between pictures ---------------------------------------------------------------


@dataclass
class Track:
    track_id: int
    label: str
    box: tuple
    score: float
    hits: int
    first: float
    last: float
    seen_now: bool = True
    announced: bool = False


class ObjectTracker:
    def __init__(self):
        self.tracks: dict[int, Track] = {}
        self.counter = 0

    def update(self, found, now: float):
        """Match this picture's boxes to what was followed. Returns (infos of stable things in view, events)."""
        events = []
        free = set(self.tracks)
        pairs = sorted(
            (
                (iou(item.box, self.tracks[tid].box), index, tid)
                for index, item in enumerate(found)
                for tid in self.tracks
                if self.tracks[tid].label == item.label
            ),
            reverse=True,
        )
        used = set()
        for overlap, index, tid in pairs:
            if overlap < MATCH_IOU or index in used or tid not in free:
                continue
            used.add(index)
            free.discard(tid)
            track, item = self.tracks[tid], found[index]
            track.box = tuple(SMOOTH * n + (1 - SMOOTH) * o for n, o in zip(item.box, track.box))
            track.score, track.hits, track.last, track.seen_now = (
                item.score,
                track.hits + 1,
                now,
                True,
            )
        for index, item in enumerate(found):
            if index not in used:
                self.counter += 1
                self.tracks[self.counter] = Track(
                    self.counter, item.label, item.box, item.score, 1, now, now
                )
        for tid in free:
            self.tracks[tid].seen_now = False
        for tid in list(self.tracks):
            track = self.tracks[tid]
            if not track.seen_now and now - track.last > LOST_AFTER:
                if track.announced:
                    events.append(f"object:left:{thai_name(track.label)}")
                del self.tracks[tid]
        infos = []
        for track in self.tracks.values():
            stable = track.hits >= STABLE_HITS
            if stable and not track.announced:
                track.announced = True
                events.append(f"object:appeared:{thai_name(track.label)}")
            if stable and track.seen_now:
                infos.append(
                    ObjectInfo(
                        track.track_id, track.label, thai_name(track.label), track.score,
                        track.box, track.hits, True,
                    )
                )  # fmt: skip
        infos.sort(key=lambda i: -(i.box[2] - i.box[0]) * (i.box[3] - i.box[1]))
        return infos, events

    def reset(self) -> None:
        self.tracks.clear()


# -- which objects are where a hand is ----------------------------------------------------------------


def box_of(points, pad=0.15):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    return (min(xs) - pad * w, min(ys) - pad * h, max(xs) + pad * w, max(ys) + pad * h)


def held_by_hands(objects, hands):
    """[(object, hand label)] for objects lying over a hand's place in the picture, best overlap first.

    A person is never "held", and a thing many times larger than the hand (a table, a sofa) is the background."""
    found = []
    for hand in hands:
        area_box = box_of(hand.points)
        hand_area = max(1e-6, (area_box[2] - area_box[0]) * (area_box[3] - area_box[1]))
        for item in objects:
            if item.label == "person":
                continue
            size = (item.box[2] - item.box[0]) * (item.box[3] - item.box[1])
            if size > 8 * hand_area:
                continue
            left, top = max(area_box[0], item.box[0]), max(area_box[1], item.box[1])
            right, bottom = min(area_box[2], item.box[2]), min(area_box[3], item.box[3])
            inside = max(0.0, right - left) * max(0.0, bottom - top)
            share = inside / min(hand_area, max(size, 1e-6))
            if share >= 0.3:
                found.append((share, item, hand.label))
    found.sort(key=lambda row: -row[0])
    seen, out = set(), []
    for _, item, label in found:
        if item.track_id not in seen:
            seen.add(item.track_id)
            out.append((item, label))
    return out


def summary(objects) -> str:
    """ "แก้วน้ำ ×1, คน ×2" for the things in view."""
    counts: dict[str, int] = {}
    for item in objects:
        counts[item.label_th] = counts.get(item.label_th, 0) + 1
    return ", ".join(f"{name} ×{count}" if count > 1 else name for name, count in counts.items())
