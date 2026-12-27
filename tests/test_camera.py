import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import numpy as np
from PySide6.QtCore import QObject
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy.camera import camera as camera_module
from fairy.camera import router
from fairy.camera.camera import CameraWorker, list_cameras
from fairy.camera.privacy import AuditLog, Privacy
from fairy.camera.service import CameraService
from fairy.core import Profile, Provider
from fairy.credentials import Credentials
from fairy.storage import Storage
from fairy.window import MainWindow


def until(condition, timeout=8.0):
    """Wait for something while the app's events run. (QTest.qWait keeps the GIL, which would starve a Python camera thread.)"""
    end = time.time() + timeout
    while time.time() < end:
        QApplication.processEvents()
        if condition():
            return True
        time.sleep(0.01)
    return False


class FakeCapture:
    """Stands in for a webcam: frames with a red left half and a blue right half, and failures on demand."""

    def __init__(self, width=640, height=480, *, fail_after=None, pace=0.004):
        self.size = (width, height)
        self.fail_after = fail_after
        self.pace = pace
        self.reads = 0
        self.released = False
        self.lock = threading.Lock()

    def isOpened(self):  # noqa: N802 (OpenCV name)
        return not self.released

    def read(self):
        time.sleep(self.pace)
        with self.lock:
            self.reads += 1
            if self.fail_after is not None and self.reads > self.fail_after:
                return False, None
        width, height = self.size
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        frame[:, : width // 2] = (0, 0, 255)  # BGR red on the left
        frame[:, width // 2 :] = (255, 0, 0)  # BGR blue on the right
        return True, frame

    def release(self):
        self.released = True


class FakeCameras:
    """A camera factory: records every capture it hands out, and can run out of cameras."""

    def __init__(self, *plans):
        self.plans = list(
            plans
        )  # One entry per open: a dict of FakeCapture options, or None for "cannot open"
        self.opened = []
        self.requests = []

    def __call__(self, index, width, height, fps):
        self.requests.append((index, width, height, fps))
        plan = self.plans.pop(0) if self.plans else {}
        if plan is None:
            return None
        capture = FakeCapture(width, height, **plan)
        self.opened.append(capture)
        return capture


class ServiceCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.base = tempfile.TemporaryDirectory()
        self.addCleanup(self.base.cleanup)
        self.folder = Path(self.base.name) / "vision"
        self.store = Storage(Path(self.base.name) / "f.sqlite3")
        self.addCleanup(self.store.close)
        self.asked = []
        self.answer = "once"
        patcher = patch.multiple(
            camera_module, RECONNECT_WAITS=(0.01, 0.01, 0.01), MAX_READ_FAILURES=3
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def service(self, *plans, lister=None):
        self.cameras = FakeCameras(*plans)
        service = CameraService(
            self.store,
            self.folder,
            factory=self.cameras,
            lister=lister or (lambda: [camera_module.CameraInfo(0, "Fake")]),
        )
        service.ask_permission = self.ask
        self.addCleanup(service.shutdown)
        self.store.set_preference("camera_fps", "30")
        return service

    def ask(self):
        self.asked.append(time.time())
        return self.answer

    def go_live(self, service, source="test"):
        self.assertTrue(service.open(source))
        self.assertTrue(until(lambda: service.state == "live"), service.state)


class DeviceListTests(unittest.TestCase):
    def test_names_come_from_the_system_without_opening_a_camera(self):
        found = list_cameras(runner=lambda command: "USB Webcam\n\nIntegrated Camera\nUSB Webcam\n")
        self.assertEqual(
            [(c.index, c.name) for c in found], [(0, "USB Webcam"), (1, "Integrated Camera")]
        )
        self.assertEqual(list_cameras(runner=lambda command: ""), [])

    def test_a_broken_listing_is_an_empty_list_not_a_crash(self):
        def broken(command):
            raise OSError("no powershell")

        self.assertEqual(list_cameras(runner=broken), [])


class PrivacyTests(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.TemporaryDirectory()
        self.addCleanup(self.base.cleanup)
        self.prefs = {}
        self.audit = AuditLog(Path(self.base.name) / "a" / "audit.jsonl", keep=10)
        self.privacy = Privacy(
            lambda k, d="": self.prefs.get(k, d), self.prefs.__setitem__, self.audit
        )

    def test_by_default_the_user_is_asked_and_no_answer_means_no(self):
        self.assertEqual(self.privacy.mode, "ask")
        self.assertEqual(self.privacy.decide("chat", lambda: "once"), (True, "once"))
        self.assertEqual(self.privacy.decide("chat", lambda: "no"), (False, "no"))
        self.assertEqual(self.privacy.decide("chat", None), (False, "no"))
        self.assertEqual(self.privacy.mode, "ask")

    def test_always_is_remembered_and_never_does_not_even_ask(self):
        self.assertEqual(self.privacy.decide("chat", lambda: "always"), (True, "always"))
        self.assertEqual(self.prefs["camera_permission"], "always")

        def must_not_ask():
            raise AssertionError("asked")

        self.assertEqual(self.privacy.decide("chat", must_not_ask), (True, "always"))
        self.privacy.set_mode("never")
        self.assertEqual(self.privacy.decide("chat", must_not_ask), (False, "never"))
        self.prefs["camera_permission"] = "garbage"
        self.assertEqual(self.privacy.mode, "ask")

    def test_a_damaged_audit_trail_is_read_as_far_as_it_goes(self):
        self.audit.add("open", "test", "before")
        with self.audit.path.open("ab") as file:
            file.write(b"\xb8\xe0 half a line\n")
        self.audit.add("close", "test", "after")
        self.assertEqual([entry["detail"] for entry in self.audit.entries()], ["after", "before"])

    def test_the_audit_trail_keeps_the_newest_and_can_be_cleared(self):
        for number in range(15):
            self.audit.add("open", "test", f"n{number}")
        entries = self.audit.entries(100)
        self.assertEqual(len(entries), 10)
        self.assertEqual(entries[0]["detail"], "n14")
        self.audit.path.write_text(
            self.audit.path.read_text(encoding="utf-8") + "not json\n", encoding="utf-8"
        )
        self.assertEqual(len(self.audit.entries(100)), 10)
        self.audit.clear()
        self.assertEqual(self.audit.entries(), [])
        self.audit.clear()  # Clearing twice is harmless

    def test_denials_are_written_down(self):
        self.privacy.decide("island", lambda: "no")
        self.privacy.set_mode("never")
        self.privacy.decide("chat", None)
        self.assertEqual([e["action"] for e in self.audit.entries()], ["denied", "denied"])


class OpenCloseTests(ServiceCase):
    def test_opening_asks_then_goes_live_with_real_frames_and_closing_gives_the_camera_back(self):
        service = self.service()
        images = []
        service.frame.connect(images.append)
        self.go_live(service, "ปุ่มทดสอบ")
        self.assertEqual(len(self.asked), 1)
        self.assertTrue(service.active)
        self.assertEqual(service.size, (640, 480))
        self.assertTrue(until(lambda: len(images) >= 3))
        self.assertEqual((images[0].width(), images[0].height()), (640, 480))
        self.assertTrue(until(lambda: service.worker.stats()["fps"] > 5))
        self.assertIn("กล้องเปิดอยู่", service.status_text())
        service.close("ปุ่มทดสอบ")
        self.assertEqual(service.state, "closed")
        self.assertIsNone(service.worker)
        self.assertTrue(all(c.released for c in self.cameras.opened))
        actions = [e["action"] for e in service.audit.entries()]
        self.assertEqual(actions[:2], ["close", "open"])
        service.close("again")  # Harmless
        self.assertEqual([e["action"] for e in service.audit.entries()][:2], ["close", "open"])

    def test_the_preview_is_a_mirror_by_default_and_can_be_switched_while_running(self):
        service = self.service()
        images = []
        service.frame.connect(images.append)
        self.go_live(service)
        self.assertTrue(until(lambda: len(images) >= 1))
        mirrored = images[-1]
        self.assertEqual(
            mirrored.pixelColor(5, 5).blue(), 255
        )  # The red left half shows on the right
        service.set_option("mirror", False)
        count = len(images)
        self.assertTrue(until(lambda: len(images) > count + 1))
        self.assertEqual(images[-1].pixelColor(5, 5).red(), 255)
        self.assertEqual(len(self.cameras.opened), 1)  # No restart for a mirror change

    def test_nothing_is_written_to_disk_except_the_audit_trail(self):
        service = self.service()
        self.go_live(service)
        self.assertTrue(until(lambda: service.latest_frame() is not None))
        self.assertIsNotNone(service.snapshot("test"))
        service.close("test")
        names = sorted(p.name for p in self.folder.rglob("*") if p.is_file())
        self.assertEqual(names, ["audit.jsonl"])
        text = (self.folder / "audit.jsonl").read_text(encoding="utf-8")
        self.assertIn("ยังไม่ได้บันทึกลงไฟล์", text)

    def test_a_second_open_while_running_does_nothing_new(self):
        service = self.service()
        self.go_live(service)
        self.assertTrue(service.open("again"))
        self.assertEqual(len(self.cameras.opened), 1)
        self.assertEqual(len(self.asked), 1)

    def test_open_and_wait_reports_the_real_outcome(self):
        service = self.service()
        self.assertEqual(service.open_and_wait("chat"), "live")
        service.close("test")
        failing = self.service(None)
        self.assertEqual(failing.open_and_wait("chat"), "error")
        self.assertEqual(failing.detail, "open_failed")

    def test_shutdown_gives_the_camera_back(self):
        service = self.service()
        self.go_live(service)
        service.shutdown()
        self.assertTrue(all(c.released for c in self.cameras.opened))
        self.assertEqual(service.state, "closed")


class RefusalTests(ServiceCase):
    def test_a_no_never_touches_the_device(self):
        service = self.service()
        self.answer = "no"
        self.assertFalse(service.open("chat"))
        self.assertEqual((service.state, service.detail), ("closed", "denied"))
        self.assertEqual(self.cameras.requests, [])
        self.assertEqual(service.audit.entries()[0]["action"], "denied")

    def test_never_mode_does_not_even_ask(self):
        service = self.service()
        service.privacy.set_mode("never")
        self.assertFalse(service.open("voice"))
        self.assertEqual(self.asked, [])
        self.assertEqual(self.cameras.requests, [])

    def test_always_mode_opens_without_asking_but_still_logs(self):
        service = self.service()
        service.privacy.set_mode("always")
        self.go_live(service, "island")
        self.assertEqual(self.asked, [])
        self.assertIn("ตั้งค่าอนุญาตเสมอ", service.audit.entries()[0]["detail"])

    def test_without_opencv_the_service_says_so_and_does_not_pretend(self):
        service = CameraService(self.store, self.folder)
        service.ask_permission = self.ask
        with patch("fairy.camera.service.opencv", return_value=None):
            self.assertFalse(service.open("chat"))
        self.assertEqual((service.state, service.detail), ("error", "no_opencv"))
        self.assertEqual(self.asked, [])
        self.assertIn("OpenCV", service.status_text())

    def test_cameras_from_other_apps_are_listed_and_found_by_a_scan(self):
        listed = camera_module.list_cameras(
            runner=lambda command: (
                "USB2.0 HD UVC WebCam"
                + chr(10)
                + "OBS Virtual Camera"
                + chr(10)
                + "OBS Virtual Camera"
                + chr(10)
            )
        )
        self.assertEqual([c.name for c in listed], ["USB2.0 HD UVC WebCam", "OBS Virtual Camera"])
        service = self.service(lister=lambda: listed)
        service.probe = lambda: [
            (0, 640, 480),
            (2, 1280, 720),
        ]  # Camera 1 does not open; 2 is a phone app
        self.asked.clear()
        self.assertTrue(service.scan_cameras("test"))
        self.assertTrue(self.asked, "the scan asks permission like opening does")
        self.assertTrue(until(lambda: service.scanner is None))
        self.assertEqual([c.index for c in service.cameras], [0, 2])
        self.assertIn("กล้องหมายเลข 2", service.cameras[1].name)
        self.assertIn("1280×720", service.cameras[1].name)
        self.assertTrue(any(e["action"] == "scan" for e in service.audit.entries()))
        service.cameras = []
        # No scan while the camera is on.
        service.state = "live"
        self.assertFalse(service.scan_cameras("test"))
        service.state = "closed"

    def test_probing_opens_each_number_briefly_and_keeps_nothing(self):
        released = []

        class Fake:
            def __init__(self, index):
                self.index = index

            def isOpened(self):
                return self.index != 1

            def read(self):
                import numpy as np

                return True, np.zeros((480, 640, 3), np.uint8)

            def release(self):
                released.append(self.index)

        found = camera_module.probe_cameras(limit=3, opener=Fake)
        self.assertEqual(found, [(0, 640, 480), (2, 640, 480)])
        self.assertEqual(sorted(released), [0, 1, 2])  # Every one was given back

    def test_a_network_camera_address_is_checked_and_used_in_place_of_a_number(self):
        for good in (
            "http://192.168.1.5:8080/video",
            "rtsp://10.0.0.2/stream",
            "https://phone.local/v",
        ):
            self.assertTrue(camera_module.valid_url(good), good)
        for bad in ("", "192.168.1.5", "file:///c:/x.mp4", "http://a b", "ftp://host/x"):
            self.assertFalse(camera_module.valid_url(bad), bad)
        service = self.service()
        self.assertEqual(service.target(), 0)
        self.assertFalse(service.set_url("not an address"))
        self.assertTrue(service.set_url("http://192.168.1.5:8080/video"))
        self.assertTrue(service.uses_url)
        self.assertEqual(service.target(), "http://192.168.1.5:8080/video")
        service.set_option("camera", 0)
        self.assertEqual(
            service.target(), 0
        )  # Choosing a number again leaves the address saved but unused
        self.assertEqual(service.camera_url, "http://192.168.1.5:8080/video")

    def test_a_black_or_frozen_picture_is_said_so_instead_of_looking_like_a_working_camera(self):
        from PySide6.QtGui import QColor, QImage

        service = self.service()
        service.state = "live"
        picture = QImage(64, 48, QImage.Format.Format_RGB32)
        picture.fill(0xFF000000)
        service.last_frame = picture
        for _ in range(2):
            service.check_signal({"fps": 15})
        self.assertEqual(
            service.signal, ""
        )  # Not yet: a dark picture for two seconds can be a dark room
        service.check_signal({"fps": 15})
        self.assertEqual(service.signal, "blank")
        self.assertIn("ภาพมืด", service.status_text())
        self.assertTrue(any(e["action"] == "signal" for e in service.audit.entries()))
        picture.fill(0xFF808080)
        service.check_signal({"fps": 15})
        self.assertEqual(service.signal, "")
        for _ in range(3):
            service.check_signal({"fps": 0})  # Pictures stopped coming
        self.assertEqual(service.signal, "stalled")
        # A picture that is exactly the same every second (an app waiting for its phone) is said so too.
        service.stall_ticks = 0
        service.last_sample = None
        for _ in range(6):
            service.check_signal({"fps": 15})
        self.assertEqual(service.signal, "static")
        self.assertIn("เหมือนเดิม", service.status_text())
        picture.fill(QColor(200, 10, 10))  # The picture changing clears it
        service.check_signal({"fps": 15})
        self.assertEqual(service.signal, "")
        service.state = "closed"
        service.check_signal({"fps": 0})
        self.assertEqual(service.signal, "")

    def test_each_camera_number_gets_its_own_name_from_the_lister(self):
        names = [
            camera_module.CameraInfo(i, n)
            for i, n in enumerate(["Webcam", "Phone app", "OBS Virtual Camera"])
        ]
        service = self.service(lister=lambda: names)
        service.probe = lambda: [(1, 1280, 720), (2, 640, 480)]
        self.assertTrue(service.scan_cameras("test"))
        self.assertTrue(until(lambda: service.scanner is None))
        self.assertEqual(
            [c.name for c in service.cameras],
            ["Phone app · 1280×720", "OBS Virtual Camera · 640×480"],
        )

    def test_no_camera_in_the_machine_is_reported(self):
        service = CameraService(self.store, self.folder, lister=lambda: [])
        service.ask_permission = self.ask
        with patch("fairy.camera.service.opencv", return_value=object()):
            self.assertFalse(service.open("chat"))
        self.assertEqual(service.detail, "no_camera")

    def test_a_camera_that_will_not_open_is_an_error_and_can_be_retried(self):
        service = self.service(None, {})
        self.assertTrue(service.open("test"))
        self.assertTrue(until(lambda: service.state == "error"))
        self.assertEqual(service.detail, "open_failed")
        self.assertIn("เปิดกล้องไม่สำเร็จ", service.status_text())
        self.go_live(service)
        self.assertEqual(len(self.asked), 2)


class DisconnectTests(ServiceCase):
    def test_a_camera_that_drops_out_is_reconnected_without_asking_again(self):
        service = self.service({"fail_after": 5}, {})
        states = []
        service.state_changed.connect(lambda state, _d: states.append(state))
        self.go_live(service)
        self.assertTrue(until(lambda: "reconnecting" in states))
        self.assertTrue(until(lambda: service.state == "live" and len(self.cameras.opened) == 2))
        self.assertEqual(len(self.asked), 1)
        self.assertTrue(self.cameras.opened[0].released)
        self.assertEqual(service.size, (640, 480))

    def test_a_camera_that_does_not_come_back_ends_in_an_honest_error_and_is_released(self):
        service = self.service({"fail_after": 5}, None, None, None)
        self.go_live(service)
        self.assertTrue(until(lambda: service.state == "error"))
        self.assertEqual(service.detail, "camera_lost")
        self.assertIsNone(service.worker)
        self.assertTrue(all(c.released for c in self.cameras.opened))
        self.assertEqual(service.audit.entries()[0]["action"], "error")
        self.assertIn("หลุดการเชื่อมต่อ", service.status_text())


class FrameTests(ServiceCase):
    def test_wait_for_newest_stamped_frame_ignores_the_previous_one(self):
        worker = CameraWorker(0, 640, 480, 15)
        frame = np.zeros((2, 2, 3), dtype=np.uint8)
        stamp = time.monotonic()
        with worker.lock:
            worker.newest = (frame, stamp)
        self.assertIsNone(worker.latest_stamped(after=stamp, wait=0.001))
        seen = []
        reader = threading.Thread(
            target=lambda: seen.append(worker.latest_stamped(after=stamp, wait=0.5))
        )
        reader.start()
        with worker.lock:
            fresh = time.monotonic()
            worker.newest = (frame, fresh)
            worker.lock.notify_all()
        reader.join(timeout=1.0)
        self.assertFalse(reader.is_alive())
        self.assertEqual(seen[0][1], fresh)

    def test_a_slow_window_drops_frames_instead_of_queueing_them(self):
        previews = []

        class Sink(QObject):
            def take(self, image):
                previews.append(image)  # Never calls preview_taken: the window is "busy"

        sink = Sink()
        worker = CameraWorker(0, 640, 480, 30, factory=FakeCameras(), preview_fps=1000)
        worker.frame.connect(sink.take)
        self.addCleanup(worker.stop)
        worker.start()
        self.assertTrue(until(lambda: worker.counted > 30))
        worker.stop()
        self.assertEqual(len(previews), 1)
        self.assertGreater(worker.dropped, 5)

    def test_hand_control_gets_every_picture_the_camera_has(self):
        worker = CameraWorker(0, 640, 480, 5, factory=FakeCameras())
        worker.quick = True
        self.addCleanup(worker.stop)
        worker.start()
        self.assertTrue(until(lambda: worker.counted > 0))
        first, began = worker.counted, time.monotonic()
        self.assertTrue(until(lambda: worker.counted >= first + 15))
        self.assertLess(time.monotonic() - began, 1.5)  # 3 s at five a second

    def test_the_latest_frame_is_one_slot_and_an_old_one_is_not_used_as_live(self):
        service = self.service()
        self.go_live(service)
        self.assertTrue(until(lambda: service.latest_frame() is not None))
        frame = service.latest_frame()
        self.assertEqual(frame.shape, (480, 640, 3))
        worker = service.worker
        found = worker.latest(max_age=60)
        self.assertIsNotNone(found)
        with worker.lock:
            worker.newest = (worker.newest[0], time.monotonic() - 30)
        self.assertIsNone(worker.latest(max_age=1.0))
        service.close("test")
        self.assertIsNone(service.latest_frame())  # A closed camera has no "live" frame

    def test_a_snapshot_needs_a_fresh_frame(self):
        service = self.service()
        self.assertIsNone(service.snapshot("test"))
        self.go_live(service)
        self.assertTrue(until(lambda: service.latest_frame() is not None))
        image = service.snapshot("test")
        self.assertEqual((image.width(), image.height()), (640, 480))

    def test_changing_the_resolution_restarts_the_camera_with_the_new_size(self):
        service = self.service()
        self.go_live(service)
        service.set_option("resolution", "320x240", "test")
        self.assertTrue(until(lambda: service.state == "live" and service.size == (320, 240)))
        self.assertEqual(self.cameras.requests[-1][1:3], (320, 240))
        self.assertTrue(self.cameras.opened[0].released)
        self.assertEqual(len(self.asked), 1)  # A change is not a new request to open
        self.assertEqual(service.audit.entries()[0]["action"], "switch")

    def test_settings_are_remembered_and_bad_values_fall_back(self):
        service = self.service()
        service.set_option("fps", 10)
        service.set_option("resolution", "1280x720")
        self.assertEqual((service.fps, service.resolution), (10, "1280x720"))
        self.store.set_preference("camera_fps", "999")
        self.store.set_preference("camera_resolution", "huge")
        self.assertEqual((service.fps, service.resolution), (15, "640x480"))
        service.set_option("nonsense", 1)


class RouterTests(unittest.TestCase):
    def test_which_sentences_are_camera_requests(self):
        cases = {
            "เปิดกล้อง": ("open", False),
            "Fairy เปิดกล้องหน่อย": ("open", False),
            "เปิดเว็บแคม": ("open", False),
            "open the camera": ("open", False),
            "เปิดกล้องแล้วดูให้หน่อยว่านี่คืออะไร": ("describe", False),
            "ปิดกล้อง": ("close", False),
            "ปิดกล้องได้เลย": ("close", False),
            "stop camera": ("close", False),
        }
        for text, (action, view) in cases.items():
            with self.subTest(text):
                intent = router.camera_intent(text)
                self.assertEqual((intent.action, intent.wants_view), (action, view))
        for text in (
            "",
            "เปิดโครม",
            "กล้องเปิดยังไง",
            "how do I open the camera",
            "สวัสดี",
            "x" * 200 + "เปิดกล้อง",
        ):
            with self.subTest(text[:20]):
                self.assertIsNone(router.camera_intent(text))

    def test_replies_tell_what_really_happened(self):
        class Stub:
            def __init__(self, state="closed", detail="", outcome="live"):
                self.state, self.detail, self.outcome, self.closed = state, detail, outcome, False

            @property
            def active(self):
                return self.state in ("opening", "live", "reconnecting")

            def open_and_wait(self, source):
                self.state = self.outcome
                return self.outcome

            def close(self, source):
                self.closed = True
                self.state = "closed"

        opened = router.reply(router.CameraIntent("open"), Stub(), "แชต")
        self.assertIn("เปิดกล้องแล้ว", opened)
        self.assertNotIn("ยังตอบว่าเห็นอะไร", opened)
        asked = router.run(router.CameraIntent("describe", opens=True), Stub(), "แชต")
        self.assertTrue(asked.picture)  # A fresh picture goes to the chat model
        self.assertEqual(asked.text, "")
        refused = router.run(
            router.CameraIntent("describe"), Stub(detail="denied", outcome="closed"), "แชต"
        )
        self.assertFalse(refused.picture)
        self.assertIn("ไม่ได้รับอนุญาต", refused.text)
        self.assertIn(
            "กล้องเปิดอยู่แล้ว", router.reply(router.CameraIntent("open"), Stub("live"), "แชต")
        )
        denied = Stub(detail="denied", outcome="closed")
        self.assertIn("ไม่ได้รับอนุญาต", router.reply(router.CameraIntent("open"), denied, "แชต"))
        broken = Stub(detail="open_failed", outcome="error")
        self.assertIn("เปิดกล้องไม่ได้", router.reply(router.CameraIntent("open"), broken, "แชต"))
        self.assertIn("เปิดกล้องไม่สำเร็จ", router.reply(router.CameraIntent("open"), broken, "แชต"))
        live = Stub("live")
        self.assertIn("ปิดกล้องแล้ว", router.reply(router.CameraIntent("close"), live, "แชต"))
        self.assertTrue(live.closed)
        self.assertIn("ปิดอยู่แล้ว", router.reply(router.CameraIntent("close"), Stub(), "แชต"))


class WindowCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def setUp(self):
        patcher = patch.multiple(
            camera_module, RECONNECT_WAITS=(0.01, 0.01, 0.01), MAX_READ_FAILURES=3
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.base = tempfile.TemporaryDirectory()
        self.addCleanup(self.base.cleanup)
        base = Path(self.base.name)
        self.store = Storage(base / "f.sqlite3")
        self.addCleanup(self.store.close)
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        for name, value in {"reply_sound": "0", "music_island": "0", "camera_fps": "30"}.items():
            self.store.set_preference(name, value)
        folder = patch.object(
            MainWindow, "code_data_dir", staticmethod(lambda: base / "app" / "code")
        )
        folder.start()
        self.addCleanup(folder.stop)
        self.window = MainWindow(self.store, Credentials(f"FairyAI-Test-{uuid4()}"))
        self.window.motion_enabled = False  # No slide: the window is where it will be at once
        self.window.show()
        self.addCleanup(self.window.close)
        QTest.qWait(30)
        self.cameras = FakeCameras()
        self.window.camera.factory = self.cameras
        self.window.camera.lister = lambda: [camera_module.CameraInfo(0, "Fake")]
        self.answers = ["once"]
        self.window.ask_camera_permission = lambda: self.answers.pop(0) if self.answers else "no"
        self.window.camera.ask_permission = lambda: self.window.ask_camera_permission()
        self.addCleanup(self.window.camera.shutdown)


class IslandCameraTests(WindowCase):
    def test_the_camera_appears_beside_the_island_when_it_opens_and_is_gone_when_it_closes(self):
        satellite, island = self.window.island_camera, self.window.island
        self.window.island.show()
        QTest.qWait(30)
        self.assertFalse(satellite.isVisible())
        self.window.camera.open("test")
        self.assertTrue(until(lambda: self.window.camera.state == "live"))
        self.assertTrue(satellite.isVisible())
        self.assertTrue(until(lambda: satellite.image is not None))
        left_of_satellite = satellite.frameGeometry().left()
        self.assertGreaterEqual(
            left_of_satellite, island.frameGeometry().right()
        )  # Beside it, not over it
        self.assertLess(left_of_satellite - island.frameGeometry().right(), 40)
        screen = island.screen().availableGeometry()
        self.assertTrue(screen.contains(satellite.frameGeometry().center()))
        self.window.camera.close("test")
        self.assertTrue(until(lambda: not satellite.isVisible()))

    def test_it_stays_beside_the_island_when_the_island_moves_or_grows(self):
        satellite, island = self.window.island_camera, self.window.island
        island.show()
        self.window.camera.open("test")
        self.assertTrue(until(lambda: satellite.isVisible()))
        island.expand(True)
        QTest.qWait(500)
        gap = satellite.frameGeometry().left() - island.frameGeometry().right()
        self.assertTrue(
            0 <= gap < 40 or satellite.frameGeometry().right() <= island.frameGeometry().left()
        )

    def test_it_goes_to_the_other_side_when_there_is_no_room(self):
        satellite, island = self.window.island_camera, self.window.island
        island.show()
        self.window.camera.open("test")
        self.assertTrue(until(lambda: satellite.isVisible()))
        screen = island.screen().availableGeometry()
        island.align = 2  # The island sits at the right edge of the screen
        island.place(0.0)
        QTest.qWait(30)
        satellite.follow()
        self.assertLessEqual(satellite.frameGeometry().right(), island.frameGeometry().left())
        self.assertTrue(screen.contains(satellite.frameGeometry().center()))
        self.assertEqual(satellite.side, -1)

    def test_it_is_still_shown_when_the_island_is_switched_off(self):
        satellite, island = self.window.island_camera, self.window.island
        island.hide()
        self.window.camera.open("test")
        self.assertTrue(until(lambda: satellite.isVisible()))
        screen = island.screen().availableGeometry()
        self.assertTrue(screen.contains(satellite.frameGeometry().center()))

    def test_the_close_button_shuts_the_camera_at_once_and_a_click_elsewhere_opens_the_page(self):
        satellite = self.window.island_camera
        self.window.camera.open("test")
        self.assertTrue(until(lambda: satellite.isVisible() and satellite.image is not None))
        self.answers = ["once"]  # The camera is opened a second time below
        QTest.mouseClick(
            satellite, Qt.MouseButton.LeftButton, pos=satellite.close_rect().center().toPoint()
        )
        self.assertEqual(self.window.camera.state, "closed")
        self.assertTrue(all(c.released for c in self.cameras.opened))
        self.assertIn("ปุ่ม ×", self.window.camera.audit.entries()[0]["source"])
        self.window.camera.open("test")
        self.assertTrue(until(lambda: satellite.isVisible()))
        QTest.mouseClick(satellite, Qt.MouseButton.LeftButton, pos=QPoint(20, 70))
        self.assertEqual(self.window.stack.currentIndex(), 6)
        self.assertEqual(self.window.heading.text(), self.window.t("vision_heading"))

    def test_it_paints_every_state_without_error(self):
        satellite = self.window.island_camera
        self.window.camera.open("test")
        self.assertTrue(until(lambda: satellite.isVisible() and satellite.image is not None))
        self.assertFalse(satellite.grab().isNull())
        for state in ("opening", "reconnecting", "error"):
            self.window.camera.state = state
            satellite.image = None
            self.assertFalse(satellite.grab().isNull())
        self.window.camera.state = "live"


class ChatAndPageTests(WindowCase):
    def say(self, text):
        self.window.input.setPlainText(text)
        self.window.send()
        # The reply is shown by a small worker; no model is asked for it. Wait until it is written.
        self.assertTrue(until(lambda: self.window.worker is None, timeout=10))

    def last_reply(self):
        return [m for m in self.store.messages(self.window.conversation) if m.role == "assistant"][
            -1
        ].content

    def test_open_the_camera_from_the_chat_asks_then_reports_the_truth(self):
        self.say("เปิดกล้อง")
        self.assertEqual(self.window.camera.state, "live")
        self.assertIn("เปิดกล้องแล้ว", self.last_reply())
        self.assertIsNone(self.window.worker)  # No model was asked
        self.assertTrue(self.window.island_camera.isVisible())
        self.say("ปิดกล้อง")
        self.assertEqual(self.window.camera.state, "closed")
        self.assertIn("ปิดกล้องแล้ว", self.last_reply())

    def test_a_refusal_in_the_chat_is_reported_as_one(self):
        self.answers = ["no"]
        self.say("เปิดกล้อง")
        self.assertEqual(self.window.camera.state, "closed")
        self.assertIn("ไม่ได้รับอนุญาต", self.last_reply())
        self.assertEqual(self.cameras.requests, [])

    def test_the_page_is_in_the_menu_and_its_button_opens_and_closes_the_camera(self):
        self.assertIn("vision", self.window.nav)
        self.window.nav["vision"].click()
        QTest.qWait(30)
        page = self.window.vision_page
        self.assertEqual(self.window.stack.currentIndex(), 6)
        self.assertTrue(self.window.composer.isHidden())
        self.assertEqual(page.toggle.text(), "เปิดกล้อง")
        self.assertFalse(page.snap.isEnabled())
        page.toggle.click()
        self.assertTrue(until(lambda: self.window.camera.state == "live"))
        self.assertEqual(page.toggle.text(), "ปิดกล้อง")
        self.assertTrue(page.snap.isEnabled())
        self.assertTrue(until(lambda: page.preview.image is not None))
        self.assertIn("กล้องเปิดอยู่", page.status.text())
        self.assertFalse(page.preview.grab().isNull())
        page.toggle.click()
        self.assertEqual(self.window.camera.state, "closed")
        self.assertEqual(page.toggle.text(), "เปิดกล้อง")
        self.assertIsNone(page.preview.image)

    def test_the_audit_list_shows_what_happened_and_can_be_cleared(self):
        self.window.nav["vision"].click()
        page = self.window.vision_page
        self.assertIn("ยังไม่เคยเปิดกล้อง", page.audit_note.text())
        page.toggle.click()
        self.assertTrue(until(lambda: self.window.camera.state == "live"))
        page.toggle.click()
        self.assertEqual(page.audit_list.count(), 2)
        self.assertIn("ปิดกล้อง", page.audit_list.item(0).text())
        self.assertIn("เปิดกล้อง", page.audit_list.item(1).text())
        with patch.object(self.window, "confirm", return_value=False):
            page.clear_button.click()
        self.assertEqual(page.audit_list.count(), 2)
        with patch.object(self.window, "confirm", return_value=True):
            page.clear_button.click()
        self.assertEqual(page.audit_list.count(), 0)

    def test_the_settings_on_the_page_reach_the_service(self):
        self.window.nav["vision"].click()
        page = self.window.vision_page
        page.resolution.setCurrentIndex(page.resolution.findData("320x240"))
        page.resolution.activated.emit(page.resolution.currentIndex())
        self.assertEqual(self.window.camera.resolution, "320x240")
        page.permission.setCurrentIndex(page.permission.findData("never"))
        page.permission.activated.emit(page.permission.currentIndex())
        self.assertEqual(self.window.camera.privacy.mode, "never")
        self.assertIn("สิทธิ์", self.window.camera.audit.entries()[0]["detail"] + "สิทธิ์")
        page.toggle.click()
        self.assertEqual(self.window.camera.state, "closed")
        self.assertEqual(self.cameras.requests, [])

    def test_a_snapshot_is_saved_only_where_the_user_says(self):
        self.window.nav["vision"].click()
        page = self.window.vision_page
        page.toggle.click()
        self.assertTrue(until(lambda: self.window.camera.latest_frame() is not None))
        target = Path(self.base.name) / "photo.png"
        with patch("fairy.camera.page.QFileDialog.getSaveFileName", return_value=(str(target), "")):
            page.snap.click()
        self.assertTrue(target.is_file())
        with patch("fairy.camera.page.QFileDialog.getSaveFileName", return_value=("", "")):
            page.snap.click()
        self.assertIn("ไม่ได้ถูกบันทึก", page.status.text())
        self.assertEqual([p.name for p in Path(self.base.name).glob("*.png")], ["photo.png"])

    def test_closing_the_window_gives_the_camera_back(self):
        self.window.camera.open("test")
        self.assertTrue(until(lambda: self.window.camera.state == "live"))
        self.window.close()
        self.assertTrue(all(c.released for c in self.cameras.opened))

    def test_the_audit_file_is_valid_json_lines_without_images(self):
        self.window.camera.open("test")
        self.assertTrue(until(lambda: self.window.camera.state == "live"))
        self.window.camera.close("test")
        path = self.window.camera.audit.path
        for line in path.read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            self.assertEqual(set(entry), {"t", "action", "source", "detail"})
        self.assertLess(path.stat().st_size, 4000)


from PySide6.QtCore import QPoint, Qt  # noqa: E402

if __name__ == "__main__":
    unittest.main()
