"""MediaPipe Tasks, wrapped: hands (with gestures), body pose and face landmarks.

Each tracker loads its model file only when it is first used and gives it back with `close()`. They take an RGB picture
as a numpy array and a strictly rising time in milliseconds (the video running mode wants that) and return plain
tuples, so the rest of the code never touches MediaPipe objects. Faces are only geometry: there is no identification and
no reading of expressions (blend shapes are left off).
"""

from dataclasses import dataclass, field
from math import isfinite

from .models import ModelStore


class ModelMissing(Exception):
    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


@dataclass(frozen=True)
class RawHand:
    label: str  # "Left" or "Right" as the user would name the hand (the picture is the mirror view)
    score: float
    points: list  # 21 (x, y) in 0..1
    gesture: str | None = None
    gesture_score: float = 0.0
    world_points: tuple = ()


@dataclass(frozen=True)
class RawPose:
    points: list  # 33 (x, y, visibility)


@dataclass(frozen=True)
class RawFace:
    points: list  # 478 (x, y)
    matrix: list | None = field(default=None)  # 4x4 face transform, for the head's direction


def mp_image(rgb):
    import mediapipe as mp

    return mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)


def base(store: ModelStore, key: str):
    from mediapipe.tasks.python import BaseOptions

    if not store.has(key):
        raise ModelMissing(key)
    return BaseOptions(model_asset_path=str(store.path(key)))


class HandTracker:
    """Hands, and (when `gestures`) the gesture each hand is making, from one model."""

    def __init__(self, store: ModelStore, *, gestures=True, hands=2, confidence=0.5):
        from mediapipe.tasks.python import vision

        self.gestures = gestures
        mode = vision.RunningMode.VIDEO
        common = dict(
            num_hands=hands,
            min_hand_detection_confidence=confidence,
            min_hand_presence_confidence=min(confidence, 0.3),
        )
        if gestures:
            options = vision.GestureRecognizerOptions(
                base_options=base(store, "gestures"),
                running_mode=mode,
                min_tracking_confidence=confidence,
                **common,
            )
            self.model = vision.GestureRecognizer.create_from_options(options)
        else:
            options = vision.HandLandmarkerOptions(
                base_options=base(store, "hands"),
                running_mode=mode,
                min_tracking_confidence=confidence,
                **common,
            )
            self.model = vision.HandLandmarker.create_from_options(options)

    def detect(self, rgb, stamp_ms: int) -> list[RawHand]:
        image = mp_image(rgb)
        result = (
            self.model.recognize_for_video(image, stamp_ms)
            if self.gestures
            else self.model.detect_for_video(image, stamp_ms)
        )
        hands = []
        world_hands = getattr(result, "hand_world_landmarks", ()) or ()
        for index, landmarks in enumerate(result.hand_landmarks):
            side = result.handedness[index][0]
            gesture = (
                result.gestures[index][0]
                if self.gestures and index < len(result.gestures) and result.gestures[index]
                else None
            )
            world = (
                tuple((p.x, p.y, p.z) for p in world_hands[index])
                if index < len(world_hands)
                else ()
            )
            if (
                len(world) != 21
                or world[0] == world[9]
                or not all(isfinite(v) for p in world for v in p)
            ):
                world = ()
            hands.append(
                RawHand(
                    side.category_name,
                    float(side.score),
                    [(p.x, p.y) for p in landmarks],
                    gesture.category_name if gesture else None,
                    float(gesture.score) if gesture else 0.0,
                    world,
                )
            )
        return hands

    def close(self) -> None:
        self.model.close()


class PoseTracker:
    def __init__(self, store: ModelStore, *, confidence=0.5):
        from mediapipe.tasks.python import vision

        options = vision.PoseLandmarkerOptions(
            base_options=base(store, "pose"),
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=confidence,
            min_pose_presence_confidence=confidence,
            min_tracking_confidence=confidence,
        )
        self.model = vision.PoseLandmarker.create_from_options(options)

    def detect(self, rgb, stamp_ms: int) -> RawPose | None:
        result = self.model.detect_for_video(mp_image(rgb), stamp_ms)
        if not result.pose_landmarks:
            return None
        return RawPose([(p.x, p.y, float(p.visibility or 0.0)) for p in result.pose_landmarks[0]])

    def close(self) -> None:
        self.model.close()


class FaceTracker:
    def __init__(self, store: ModelStore, *, confidence=0.5):
        from mediapipe.tasks.python import vision

        options = vision.FaceLandmarkerOptions(
            base_options=base(store, "face"),
            running_mode=vision.RunningMode.VIDEO,
            num_faces=1,
            min_face_detection_confidence=confidence,
            min_face_presence_confidence=confidence,
            min_tracking_confidence=confidence,
            output_face_blendshapes=False,  # No reading of expressions
            output_facial_transformation_matrixes=True,
        )
        self.model = vision.FaceLandmarker.create_from_options(options)

    def detect(self, rgb, stamp_ms: int) -> RawFace | None:
        result = self.model.detect_for_video(mp_image(rgb), stamp_ms)
        if not result.face_landmarks:
            return None
        matrix = (
            result.facial_transformation_matrixes[0].tolist()
            if result.facial_transformation_matrixes
            else None
        )
        return RawFace([(p.x, p.y) for p in result.face_landmarks[0]], matrix)

    def close(self) -> None:
        self.model.close()


def connections():
    """The lines to draw between landmarks, as lists of (start, end) index pairs."""
    from mediapipe.tasks.python import vision

    def pairs(group):
        return [(c.start, c.end) for c in group]

    return {
        "hand": pairs(vision.HandLandmarksConnections.HAND_CONNECTIONS),
        "pose": pairs(vision.PoseLandmarksConnections.POSE_LANDMARKS),
        "face": pairs(vision.FaceLandmarksConnections.FACE_LANDMARKS_CONTOURS),
    }
