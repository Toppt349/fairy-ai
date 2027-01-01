import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image

from fairy import desktop_shortcuts
from fairy.core import FairyError
from fairy.desktop_control import command
from fairy.freefall import grounding, interrupt_win
from fairy.freefall.click_review import patches_match
from fairy.freefall.core.capture.gate import ChangeGate, encode_jpeg
from fairy.freefall.drive import FairyBrain
from fairy.freefall.input import chord


class ControlArchitectureTests(unittest.TestCase):
    def test_drag_checks_both_ends_and_ignores_distant_animation(self):
        current = Image.new("RGB", (1000, 600), "white")
        before = encode_jpeg(current)
        points = [(100, 100), (900, 500)]
        current.paste("black", (400, 300, 450, 350))
        self.assertTrue(patches_match(before, current, points))
        for x, y in points:
            moved = current.copy()
            moved.paste("black", (x, y, x + 20, y + 20))
            self.assertFalse(patches_match(before, moved, points))

    def test_local_grounding_opt_in_and_no_credential_copy(self):
        primary = SimpleNamespace(secret="not-a-token")
        with patch.dict(os.environ, FAIRY_GROUNDING_MODEL="", FAIRY_GROUNDING_URL=""):
            self.assertIs(grounding.crop_provider(primary), primary)
            os.environ["FAIRY_GROUNDING_MODEL"] = "fixture"
            reader = grounding.crop_provider(primary)
            self.assertTrue(reader.profile.local)
            self.assertEqual(reader.profile.model, "fixture")
            self.assertFalse(reader.secret or reader.memory_context)
            os.environ["FAIRY_GROUNDING_URL"] = "https://example.org/v1"
            with self.assertRaises(FairyError):
                grounding.crop_provider(primary)

    def test_watched_small_change_survives_global_gate(self):
        gate = ChangeGate(threshold=0.2, heartbeat_s=1)
        image = Image.new("RGB", (1280, 720), "white")
        gate.check(image, 0)
        changed = image.copy()
        changed.paste("black", (400, 350, 407, 357))
        self.assertFalse(gate.check(changed, 0.1)[0])
        gate.watch = (401, 352)
        self.assertTrue(gate.check(changed, 0.2)[1])
        self.assertFalse(gate.check(changed, 0.3)[0])

    def test_change_hook_wakes_only_for_relevant_events(self):
        user = Mock()
        monitor = Mock()
        notify, handles = interrupt_win.watch_changes(user, monitor)
        self.assertEqual(len(handles), 2)
        notify(None, 0x8000, 1, 0, 0, 0, 0)
        monitor.capture_wake.set.assert_not_called()
        notify(None, 0x800B, 1, 0, 0, 0, 0)
        monitor.capture_wake.set.assert_called_once()
        user.SetWinEventHook.return_value = None
        self.assertEqual(interrupt_win.watch_changes(user, monitor)[1], [])

    def test_app_skills_route_before_app_name_lookup(self):
        for goal, keys in (
            ("ไปแท็บแรก", "ctrl+1"),
            ("last browser tab", "ctrl+9"),
            ("ไปช่องที่อยู่โฟลเดอร์", "alt+d"),
            ("folder details view", "ctrl+shift+6"),
            ("เปิดช่องค้นหาไฟล์ใน VS Code", "ctrl+p"),
            ("ไปต้นเอกสาร", "ctrl+home"),
            ("ไปท้ายเอกสาร", "ctrl+end"),
            ("ไปชีตก่อนหน้า", "ctrl+pageup"),
            ("next worksheet", "ctrl+pagedown"),
            ("ค้นหาคำสั่งใน Blender", "f3"),
            ("ปรับภาพพอดีจอใน Photoshop", "ctrl+0"),
        ):
            with self.subTest(goal=goal):
                plan = command(goal, ())
                self.assertEqual((plan.action, plan.target), ("shortcut", keys))
                self.assertIn(keys, desktop_shortcuts.NAVIGATION)
                self.assertTrue(chord(keys))

    def test_stale_recovery_bounded_and_no_retry_after_uncertainty(self):
        nobody = SimpleNamespace(rescue=lambda: False)  # No cloud model to ask
        brain = SimpleNamespace(stale_retries=0, stale_since_seq=None, _seq_at_mutation=None,
                                killswitch=Mock(), feedback=[], provider=nobody)
        for seq in range(100):
            brain._seq_at_mutation = seq
            FairyBrain._stop_on_refused(brain, None, "Fresh observation required")
        brain.killswitch.trigger.assert_not_called()
        brain.feedback.clear()
        brain._seq_at_mutation = 100
        for _ in range(3):
            FairyBrain._stop_on_refused(brain, None, "Fresh observation required")
        self.assertEqual(len(brain.feedback), 2)
        brain.killswitch.trigger.assert_called_once()
        brain.killswitch.reset_mock()
        brain.stale_retries = 0
        FairyBrain._stop_on_refused(
            brain,
            None,
            "Fresh observation required; previous identical action was not visibly verified.",
        )
        brain.killswitch.trigger.assert_called_once()
