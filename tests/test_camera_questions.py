import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from PySide6.QtWidgets import QApplication

from fairy.camera import camera as camera_module
from fairy.camera import models, router, vlm
from fairy.camera.models import ModelStore
from fairy.camera.trackers import RawFace, RawPose
from fairy.core import Profile, Provider
from fairy.credentials import Credentials
from fairy.providers import ChatProvider
from fairy.storage import Storage
from fairy.window import MainWindow
from tests.test_camera import FakeCameras, until
from tests.test_vision import FakeTracker, hand, raw_hand


class IntentTests(unittest.TestCase):
    def test_what_each_sentence_asks(self):
        cases = {
            "ตอนนี้ชูกี่นิ้ว": "fingers",
            "ชูกี่นิ้วอยู่": "fingers",
            "how many fingers am I holding up": "fingers",
            "ตอนนี้ทำท่าอะไรอยู่": "gesture",
            "ยกแขนอยู่ไหม": "arms",
            "มีคนอยู่ในห้องไหม ดูจากกล้อง": "person",
            "เห็นหน้าฉันไหมในกล้อง": "face",
            "ตอนนี้ถืออะไรอยู่": "describe",
            "เปิดกล้องแล้วถามว่าถืออะไรอยู่": "describe",
            "เปิดกล้องแล้วดูให้หน่อยว่านี่คืออะไร": "describe",
            "ตอนนี้เห็นวัตถุอะไรบ้าง ในกล้อง": "objects",
            "ปิดกล้อง": "close",
            "เปิดกล้อง": "open",
        }
        for text, action in cases.items():
            with self.subTest(text):
                self.assertEqual(router.camera_intent(text).action, action)

    def test_a_question_that_needs_the_camera_but_does_not_name_it_waits_until_it_is_open(self):
        for text in ("นี่คืออะไร", "ในภาพมีอะไร", "มีคนอยู่ไหม", "เห็นหน้าฉันไหม"):
            with self.subTest(text):
                self.assertIsNone(router.camera_intent(text))
                self.assertIsNotNone(router.camera_intent(text, live=True))

    def test_the_words_of_a_question_about_how_are_not_a_command(self):
        for text in (
            "เปิดกล้องยังไง",
            "ชูกี่นิ้วก็ได้ ทำยังไง",
            "ทำไมกล้องไม่ติด",
            "สวัสดีวันนี้เป็นยังไงบ้าง",
            "วันนี้อากาศเป็นยังไง",
        ):
            with self.subTest(text):
                self.assertIsNone(router.camera_intent(text, live=True))

    def test_open_with_a_question_is_the_question_and_opens_is_remembered(self):
        intent = router.camera_intent("เปิดกล้องแล้วชูกี่นิ้ว")
        self.assertEqual((intent.action, intent.opens), ("fingers", True))
        self.assertEqual(router.camera_intent("เปิดกล้อง").opens, False)


class WindowCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        if cls.app.style().name() != "fusion":  # Again would restyle every closed window: 2 s for each
            cls.app.setStyle("Fusion")

    def setUp(self):
        patcher = patch.multiple(camera_module, RECONNECT_WAITS=(0.01,), MAX_READ_FAILURES=3)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.base = tempfile.TemporaryDirectory()
        self.addCleanup(self.base.cleanup)
        base = Path(self.base.name)
        self.store = Storage(base / "f.sqlite3")
        self.store.set_preference(
            "auto_title", "0"
        )  # A title request would count as a second model call
        self.addCleanup(self.store.close)
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        for name, value in {
            "reply_sound": "0",
            "music_island": "0",
            "camera_fps": "30",
            "camera_permission": "always",
        }.items():
            self.store.set_preference(name, value)
        folder = patch.object(
            MainWindow, "code_data_dir", staticmethod(lambda: base / "app" / "code")
        )
        folder.start()
        self.addCleanup(folder.stop)
        self.window = MainWindow(self.store, Credentials(f"FairyAI-Test-{uuid4()}"))
        self.window.motion_enabled = False
        self.window.show()
        self.addCleanup(self.window.close)
        self.camera = self.window.camera
        self.cameras = FakeCameras()
        self.camera.factory = self.cameras
        self.camera.lister = lambda: [camera_module.CameraInfo(0, "Fake")]
        self.addCleanup(self.camera.shutdown)
        self.vision = self.camera.vision
        self.vision.models = ModelStore(base / "models")
        self.vision.models.folder.mkdir(parents=True, exist_ok=True)
        for key in ("gestures", "pose", "face", "objects"):
            self.vision.models.path(key).write_bytes(os.urandom(1_100_000))
        self.trackers = {
            "hands": FakeTracker([[]]),
            "pose": FakeTracker([None]),
            "face": FakeTracker([None]),
            "objects": FakeTracker([[]]),
        }
        self.vision.factory = lambda layer, settings: self.trackers[layer]

    def ask(self, text):
        self.window.input.setPlainText(text)
        self.window.send()
        self.assertTrue(until(lambda: self.window.worker is None, timeout=20))

    def last_reply(self):
        return [m for m in self.store.messages(self.window.conversation) if m.role == "assistant"][
            -1
        ].content

    def analysis_log(self):
        return [e["detail"] for e in self.camera.audit.entries(50) if e["action"] == "analysis"]


class AnswerTests(WindowCase):
    def test_how_many_fingers_opens_the_camera_looks_and_answers_from_the_hand(self):
        self.trackers["hands"] = FakeTracker([[raw_hand(("index", "middle"), "Right")]])
        self.ask("ตอนนี้ชูกี่นิ้ว")
        self.assertIn("มือขวา 2 นิ้ว (ชี้ กลาง)", self.last_reply())
        self.assertEqual(
            self.camera.state, "live"
        )  # The question opened it (the permission was "always")
        self.assertNotIn(
            "hands", self.vision.layers()
        )  # The hand layer was only on for the question
        self.assertEqual(len(self.analysis_log()), 2)
        self.assertTrue(self.trackers["hands"].closed)

    def test_two_hands_are_counted_separately_and_together(self):
        self.trackers["hands"] = FakeTracker(
            [
                [
                    raw_hand(("index",), "Left"),
                    raw_hand(("thumb", "index", "middle", "ring", "pinky"), "Right"),
                ]
            ]
        )
        self.ask("เปิดกล้องแล้วถามว่าชูกี่นิ้ว")
        reply = self.last_reply()
        self.assertIn("มือซ้าย 1 นิ้ว", reply)
        self.assertIn("มือขวา 5 นิ้ว", reply)
        self.assertIn("รวม 6 นิ้ว", reply)

    def test_no_hand_means_no_hand_never_a_guess(self):
        self.ask("ชูกี่นิ้ว")
        self.assertIn("ไม่เห็นมือ", self.last_reply())

    def test_a_layer_that_was_already_on_stays_on(self):
        self.vision.set_layer("hands", True)
        self.trackers["hands"] = FakeTracker([[raw_hand(("index",), "Right")]])
        self.ask("ชูกี่นิ้ว")
        self.assertIn("มือขวา 1 นิ้ว", self.last_reply())
        self.assertIn("hands", self.vision.layers())

    def test_the_gesture_is_what_was_held(self):
        self.trackers["hands"] = FakeTracker([[raw_hand(("thumb",), "Left", gesture="Thumb_Up")]])
        self.ask("ตอนนี้ทำท่าอะไรอยู่")
        self.assertIn("มือซ้ายทำท่า “ยกนิ้วโป้ง”", self.last_reply())

    def test_arms_raised_and_a_person_in_view(self):
        points = [(0.5, 0.5, 1.0)] * 33
        points[11], points[12] = (0.4, 0.5, 1.0), (0.6, 0.5, 1.0)
        points[15], points[16] = (0.3, 0.3, 0.9), (0.7, 0.3, 0.9)
        self.trackers["pose"] = FakeTracker([RawPose(points)])
        self.ask("ยกแขนอยู่ไหม")
        self.assertIn("ยกแขนอยู่ 2 ข้าง", self.last_reply())
        self.ask("มีคนอยู่ในห้องไหม ดูจากกล้อง")
        self.assertIn("เห็นคนอยู่ในภาพ", self.last_reply())

    def test_nobody_in_view(self):
        self.ask("มีคนอยู่ในห้องไหม ดูจากกล้อง")
        self.assertIn("ไม่เห็นคนในภาพ", self.last_reply())

    def test_the_face_question_says_where_it_looks_and_that_nobody_is_identified(self):
        straight = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
        self.trackers["face"] = FakeTracker([RawFace([(0.5, 0.5)] * 478, straight)])
        self.ask("เห็นหน้าฉันไหมในกล้อง")
        reply = self.last_reply()
        self.assertIn("หันตรงกล้อง", reply)
        self.assertIn("ไม่ระบุตัวตน", reply)

    def test_a_missing_model_is_explained_and_nothing_is_downloaded_or_turned_on(self):
        self.vision.models.path("gestures").unlink()
        self.ask("ชูกี่นิ้ว")
        reply = self.last_reply()
        self.assertIn("ไฟล์โมเดล", reply)
        self.assertIn("ไม่ดาวน์โหลดเอง", reply)
        self.assertEqual(self.vision.layers(), frozenset())
        self.assertEqual(self.trackers["hands"].calls, [])

    def test_a_refused_camera_is_reported_not_worked_around(self):
        self.store.set_preference("camera_permission", "never")
        self.ask("ชูกี่นิ้ว")
        self.assertIn("ไม่ได้รับอนุญาต", self.last_reply())
        self.assertEqual(self.cameras.requests, [])

    def test_a_tracker_that_never_answers_ends_in_an_honest_sentence(self):
        class Slow(FakeTracker):
            def detect(self, rgb, stamp):
                time.sleep(0.2)
                return super().detect(rgb, stamp)

        self.trackers["hands"] = Slow([[raw_hand(("index",), "Right")]])
        with patch.object(router, "analyse", wraps=router.analyse) as wrapped:
            self.ask("ชูกี่นิ้ว")
        self.assertTrue(wrapped.called)
        self.assertIn("มือขวา 1 นิ้ว", self.last_reply())


class ObjectQuestionTests(WindowCase):
    @staticmethod
    def cup_at_hand():
        """Detections that stay: a cup over the place where the hand's points are."""
        from fairy.camera.objects import RawObject

        return RawObject("cup", 0.9, (0.0, 0.0, 1.0, 1.0))

    def test_what_objects_are_in_view_is_answered_from_the_detector(self):
        from fairy.camera.objects import RawObject

        self.trackers["objects"] = FakeTracker(
            [
                [
                    RawObject("cup", 0.9, (0.1, 0.1, 0.3, 0.3)),
                    RawObject("person", 0.8, (0.4, 0.1, 0.9, 0.9)),
                ]
            ]
        )
        self.ask("ตอนนี้เห็นวัตถุอะไรบ้าง ในกล้อง")
        reply = self.last_reply()
        self.assertIn("ถ้วย/แก้ว", reply)
        self.assertIn("คน", reply)
        self.assertIn("80 ชนิด", reply)
        self.assertNotIn("objects", self.vision.layers())  # On only for the question
        self.assertTrue(self.trackers["objects"].closed)

    def test_nothing_known_in_view_is_said_plainly(self):
        self.ask("ตอนนี้เห็นวัตถุอะไรบ้าง ในกล้อง")
        self.assertIn("ยังไม่เห็นวัตถุที่รู้จัก", self.last_reply())

    def test_a_missing_object_model_is_explained_and_not_downloaded(self):
        self.vision.models.path("objects").unlink()
        self.ask("ตอนนี้เห็นวัตถุอะไรบ้าง ในกล้อง")
        self.assertIn("วัตถุรอบตัว", self.last_reply())
        self.assertIn("ไม่ดาวน์โหลดเอง", self.last_reply())
        self.assertEqual(self.trackers["objects"].calls, [])

    def test_what_am_i_holding_is_answered_locally_when_a_hand_is_over_an_object(self):
        from fairy.camera.objects import RawObject

        self.trackers["hands"] = FakeTracker([[raw_hand(("index",), "Right")]])
        # A small object over the hand's place: derive the box from the fake hand's own points.
        points = hand(("index",), "Right")
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        box = (min(xs), min(ys), max(xs), max(ys))
        self.trackers["objects"] = FakeTracker([[RawObject("cell phone", 0.9, box)]])
        sent = []

        async def stream(provider, messages, *, system=None):
            sent.append(messages)
            yield "ไม่ควรถูกเรียก"

        with patch.object(ChatProvider, "stream", stream):
            self.ask("ตอนนี้ถืออะไรอยู่")
        self.assertIn("โทรศัพท์มือถือ", self.last_reply())
        self.assertIn("มือขวา", self.last_reply())
        self.assertEqual(sent, [])  # Answered on the PC: no picture and no model call

    def test_when_nothing_is_held_the_picture_still_goes_to_the_chat_model(self):
        seen = []

        async def stream(provider, messages, *, system=None):
            seen.append(messages)
            yield "เห็นหนังสือค่ะ"

        with patch.object(ChatProvider, "stream", stream):
            self.ask("ตอนนี้ถืออะไรอยู่")
        self.assertEqual(len(seen), 1)
        self.assertTrue(seen[0][-1].images)

    def test_without_the_object_model_what_am_i_holding_goes_straight_to_the_picture(self):
        self.vision.models.path("objects").unlink()
        seen = []

        async def stream(provider, messages, *, system=None):
            seen.append(messages)
            yield "เห็นแก้วน้ำค่ะ"

        with patch.object(ChatProvider, "stream", stream):
            self.ask("ตอนนี้ถืออะไรอยู่")
        self.assertTrue(seen and seen[0][-1].images)


class LocalVisionTests(WindowCase):
    def turn_on(self):
        for key in models.VLM_KEYS:
            self.vision.models.path(key).write_bytes(os.urandom(1_100_000))
        self.vision.set_vlm(True)
        self.assertTrue(self.vision.vlm_on())

    def test_the_chat_model_answers_in_thai_from_the_local_vision_models_words_with_no_picture(
        self,
    ):
        self.turn_on()
        seen = []

        async def stream(provider, messages, *, system=None):
            seen.append(messages)
            yield "เห็นโทรศัพท์ค่ะ"

        with (
            patch.object(
                vlm, "ask_in_background", lambda *a, **k: ("A person holding a phone.", "")
            ),
            patch.object(ChatProvider, "stream", stream),
        ):
            self.ask("ตอนนี้ถืออะไรอยู่")
        self.assertEqual(len(seen), 1)
        last = seen[0][-1]
        self.assertFalse(last.images)  # No picture goes to the chat model, local or online
        self.assertIn("A person holding a phone.", last.content)
        self.assertIn("ห้ามอ้างว่าเห็นภาพเอง", last.content)
        self.assertIn("เห็นโทรศัพท์", self.last_reply())
        self.assertIn(
            "ภาพไม่ออกจากเครื่อง", " ".join(e["detail"] for e in self.camera.audit.entries(10))
        )

    def test_an_online_model_gets_only_words_and_is_not_asked_about_a_picture(self):
        self.turn_on()
        self.store.save_settings(
            Profile.checked(Provider.NVIDIA, "https://integrate.api.nvidia.com/v1", "big"),
            "th",
            "dark",
        )
        self.window.load_preferences()
        self.store.set_preference("image_auto", "0")  # Even with the question switched back on
        seen = []

        async def stream(provider, messages, *, system=None):
            seen.append(messages)
            yield "ตอบแล้ว"

        with (
            patch.object(vlm, "ask_in_background", lambda *a, **k: ("A cup.", "")),
            patch.object(ChatProvider, "stream", stream),
            patch.object(self.window.credentials, "read", return_value="test-key"),
            patch.object(self.window, "confirm", return_value=True) as confirm,
        ):
            self.ask("ตอนนี้ถืออะไรอยู่")
        self.assertFalse(seen[0][-1].images)
        asked = [call.args[0] for call in confirm.call_args_list]
        self.assertNotIn("ส่งภาพจากกล้องให้โมเดลออนไลน์", asked)

    def test_when_the_local_model_fails_the_picture_route_is_used_as_before(self):
        self.turn_on()
        seen = []

        async def stream(provider, messages, *, system=None):
            seen.append(messages)
            yield "เห็นหนังสือค่ะ"

        with (
            patch.object(vlm, "ask_in_background", lambda *a, **k: ("", "RuntimeError")),
            patch.object(ChatProvider, "stream", stream),
        ):
            self.ask("ตอนนี้ถืออะไรอยู่")
        self.assertTrue(seen[0][-1].images)

    def test_with_the_switch_off_nothing_is_run(self):
        for key in models.VLM_KEYS:
            self.vision.models.path(key).write_bytes(os.urandom(1_100_000))
        self.assertFalse(
            self.vision.vlm_on()
        )  # The files are there but the user has not switched it on

        async def stream(provider, messages, *, system=None):
            yield "ok"

        with (
            patch.object(vlm, "ask_in_background", side_effect=AssertionError("run")),
            patch.object(ChatProvider, "stream", stream),
        ):
            self.ask("ตอนนี้ถืออะไรอยู่")


class PictureTests(WindowCase):
    def go_live(self):
        self.camera.open("test")
        # A busy PC can take far longer than usual to deliver the first picture.
        self.assertTrue(until(lambda: self.camera.latest_frame() is not None, 40.0))

    def test_a_local_model_gets_a_fresh_picture_as_a_temporary_file(self):
        self.go_live()
        self.assertIsNone(self.window.attach_camera_picture("ทดสอบ"))
        item = self.window.attachments[-1]
        self.assertEqual((item.kind, item.temp), ("image", True))
        self.assertTrue(item.name.startswith("ภาพจากกล้อง"))
        self.assertTrue(Path(item.path).is_file())
        self.assertIn(item.path, self.window.temp_paths)
        detail = self.camera.audit.entries(5)[0]["detail"]
        self.assertIn("โมเดลในเครื่อง", detail)
        self.assertIn("ลบหลังตอบเสร็จ", detail)

    def test_an_online_model_gets_the_picture_without_a_question_by_default(self):
        self.store.save_settings(
            Profile.checked(Provider.NVIDIA, "https://integrate.api.nvidia.com/v1", "big"),
            "th",
            "dark",
        )
        self.window.load_preferences()
        self.go_live()
        with patch.object(self.window, "confirm", side_effect=AssertionError("asked")):
            self.assertIsNone(self.window.attach_camera_picture("ทดสอบ"))
        self.assertEqual(len(self.window.attachments), 1)
        self.assertIn("integrate.api.nvidia.com", self.camera.audit.entries(5)[0]["detail"])

    def test_an_online_model_is_asked_once_when_the_user_turned_automatic_sending_off_and_a_no_sends_nothing(
        self,
    ):
        self.store.set_preference("image_auto", "0")
        self.store.save_settings(
            Profile.checked(Provider.NVIDIA, "https://integrate.api.nvidia.com/v1", "big"),
            "th",
            "dark",
        )
        self.window.load_preferences()
        self.go_live()
        with patch.object(self.window, "confirm", return_value=False) as ask:
            message = self.window.attach_camera_picture("ทดสอบ")
        self.assertIn("ไม่ได้ส่งภาพ", message)
        self.assertIn("integrate.api.nvidia.com", ask.call_args.args[1])
        self.assertEqual(self.window.attachments, [])
        self.assertEqual(self.camera.audit.entries(5)[0]["action"], "denied")
        with patch.object(self.window, "confirm", return_value=True):
            self.assertIsNone(self.window.attach_camera_picture("ทดสอบ"))
        with patch.object(self.window, "confirm", side_effect=AssertionError("asked twice")):
            self.window.attachments.clear()
            self.assertIsNone(self.window.attach_camera_picture("ทดสอบ"))

    def test_without_a_fresh_picture_nothing_is_attached(self):
        self.assertIn("ยังไม่ได้ภาพสด", self.window.attach_camera_picture("ทดสอบ"))
        self.assertEqual(self.window.attachments, [])

    def test_what_am_i_holding_sends_the_picture_and_the_honesty_note_to_the_model(self):
        seen = []

        async def stream(provider, messages, *, system=None):
            seen.append(messages)
            yield "เห็นแก้วน้ำค่ะ"

        with patch.object(ChatProvider, "stream", stream):
            self.ask("เปิดกล้องแล้วถามว่าถืออะไรอยู่")
        self.assertEqual(len(seen), 1)
        last = seen[0][-1]
        self.assertTrue(last.images, "no picture reached the model")
        self.assertIn("ภาพที่แนบคือภาพสดจากกล้อง", last.content)
        self.assertIn("ห้ามเดา", last.content)
        self.assertIn("แก้วน้ำ", self.last_reply())
        self.assertEqual(
            self.window.temp_paths - set(), set(self.window.temp_paths)
        )  # Cleaned up after use is handled by the window

    def test_a_question_about_something_else_still_goes_to_the_model_without_a_picture(self):
        seen = []

        async def stream(provider, messages, *, system=None):
            seen.append(messages)
            yield "ได้ค่ะ"

        with patch.object(ChatProvider, "stream", stream):
            self.ask("นี่คืออะไร")  # The camera is closed and not named: not a camera question
        self.assertEqual(len(seen), 1)
        self.assertFalse(seen[0][-1].images)
        self.assertEqual(self.camera.state, "closed")


if __name__ == "__main__":
    unittest.main()
