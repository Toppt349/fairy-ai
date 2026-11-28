import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from PySide6.QtGui import QColor, QDesktopServices, QImage
from PySide6.QtWidgets import QApplication

from fairy import project_tasks, screen_ask
from fairy.code_ui import Approval
from fairy.core import Profile, Provider
from fairy.providers import ChatProvider
from fairy.research import Source, source_rank
from fairy.storage import Storage
from tests import test_desktop as desktop


def add_distribution(root, version="1.0"):
    folder = root / ".venv" / "Lib" / "site-packages" / f"fairy_example-{version}.dist-info"
    folder.mkdir(parents=True)
    (folder / "METADATA").write_bytes(f"Name: fairy-example\nVersion: {version}\n\n".encode())


class ProjectTasks(unittest.IsolatedAsyncioTestCase):
    def test_clear_commands_resolve_the_package_and_reject_urls(self):
        self.assertEqual(
            project_tasks.request("เปิดโปรเจกต์นี้ แล้วตรวจเวอร์ชัน Fairy_Example"),
            ("open_check", "fairy-example"),
        )
        self.assertEqual(
            project_tasks.request("เช็กอีกที", previous="fairy-example"), ("check", "fairy-example")
        )
        self.assertIsNone(project_tasks.request("project check https://example.com/x"))
        self.assertIsNone(project_tasks.request("เช็กอีกที"))

    async def test_offline_reads_only_metadata_in_the_selected_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            add_distribution(root)
            with patch.object(project_tasks, "latest_release", new_callable=AsyncMock) as web:
                result = await project_tasks.check(root, "fairy-example", False, lambda *_: None, 8)
                web.assert_not_awaited()
            self.assertEqual(result, project_tasks.Release("fairy-example", "1.0"))
            add_distribution(root, "2.0")
            self.assertEqual(project_tasks.installed_version(root, "fairy-example"), "")

    async def test_public_request_sends_only_package_and_rejects_mismatched_metadata(self):
        def handle(request):
            self.assertEqual(str(request.url), "https://pypi.org/pypi/fairy-example/json")
            self.assertEqual(request.content, b"")
            return httpx.Response(200, json={"info": {"name": "other-project", "version": "2.0"}})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            self.assertEqual(
                await project_tasks.latest_release("fairy-example", client, 5), ("", "")
            )

    def test_saved_notes_and_source_links_stay_separate_after_reopen(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "store.sqlite3"
            db = Storage(path)
            db.set_project_note("first", "finish documentation")
            _, response = db.begin_turn(None, "project check fairy-example")
            sources = (("PyPI", "https://pypi.org/project/fairy-example/", "", ""),)
            db.finish_turn(
                response,
                "verified",
                "local_project",
                sources=sources,
                project_record=("first", "verified"),
            )
            db.set_project_note("second", "review tests")
            db.close()
            db = Storage(path)
            try:
                self.assertEqual(db.project_task("first")[:2], ("verified", sources))
                self.assertEqual(db.project_task("second"), ("", (), "", "review tests"))
                db.set_project_note("first", "edited")
                self.assertEqual(db.project_task("first")[3], "edited")
            finally:
                db.close()

    def test_freshness_ranking_prefers_valid_publication_dates(self):
        new = Source("Latest", "https://example.org/news", "A", "2026-11-24", "published")
        old = Source("Older", "https://example.org/old", "B", "2024-01-01", "published")
        future = Source("Bad date", "https://example.org/bad", "C", "3000-01-01", "published")
        self.assertGreater(source_rank(new, True), source_rank(old, True))
        self.assertGreater(source_rank(old, True), source_rank(future, True))


@unittest.skipUnless(os.name == "nt", "Windows Qt integration")
class ProjectWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model

    def project(self):
        root = (self.db.parent / "project").resolve()
        add_distribution(root)
        self.store.set_preference("code_root", str(root))
        self.store.set_preference("web_consent", "1")
        return root

    def test_open_check_approval_citation_and_project_recall(self):
        root = self.project()
        self.store.set_preference("desktop_launch", "1")
        window = self.window()
        source = "https://pypi.org/project/fairy-example/2.0/"
        with (
            patch.object(
                project_tasks, "latest_release", new=AsyncMock(return_value=("2.0", source))
            ),
            patch.object(QDesktopServices, "openUrl", return_value=True) as open_folder,
        ):
            self.assertTrue(window.send(quick_prompt="เปิดโปรเจกต์แล้วตรวจเวอร์ชัน fairy-example"))
            desktop.until(
                lambda: any(dialog.isVisible() for dialog in window.findChildren(Approval))
            )
            dialog = next(dialog for dialog in window.findChildren(Approval) if dialog.isVisible())
            dialog.accept()
            desktop.until(lambda: window.worker is None)
        self.assertEqual(open_folder.call_args.args[0].toLocalFile(), root.as_posix())
        previous = self.store.messages(window.conversation)[-1]
        self.assertIn("**1.0**", previous.content)
        self.assertIn("**2.0**", previous.content)
        self.assertEqual(previous.sources[0][1], source)
        self.assertEqual(window.project_request("เช็กอีกที"), ("check", "fairy-example"))
        self.assertTrue(window.send(quick_prompt="บันทึกงานค้างโปรเจกต์: ทดสอบอัปเดต"))
        desktop.until(lambda: window.worker is None)
        self.assertTrue(window.send(quick_prompt="เมื่อวานค้างตรงไหน"))
        desktop.until(lambda: window.worker is None)
        self.assertIn("ทดสอบอัปเดต", self.store.messages(window.conversation)[-1].content)

    def test_island_stops_project_while_waiting_for_save_confirmation(self):
        root = self.project()
        window = self.window()
        with patch.object(project_tasks, "latest_release", new=AsyncMock(return_value=("", ""))):
            self.assertTrue(window.send(quick_prompt="project check fairy-example"))
            desktop.until(
                lambda: any(dialog.isVisible() for dialog in window.findChildren(Approval))
            )
            window.island.expand(True)
            desktop.until(window.island.action.isEnabled)
            window.island.action.click()
            desktop.until(lambda: window.worker is None)
        self.assertEqual(self.store.messages(window.conversation)[-1].status, "cancelled")
        self.assertEqual(self.store.project_task(os.path.normcase(str(root))), ("", (), "", ""))

    def test_two_voice_turns_use_the_same_explicit_window_and_skip_desktop_capture(self):
        self.chat_model()
        window = self.window()
        window.voice.armed = True
        target = screen_ask.WindowTarget(123, 567, "Sample window")
        seen = []

        async def answer(provider, messages, *, system=None):
            seen.append(
                (
                    len(messages[-1].images),
                    any(m.content == "เห็นหน้าต่างตัวอย่าง" for m in messages[:-1]),
                )
            )
            yield "เห็นหน้าต่างตัวอย่าง"

        image = QImage(96, 64, QImage.Format.Format_RGB32)
        image.fill(QColor("#00b1ff"))
        with (
            patch.object(screen_ask, "window_targets", return_value=[target]),
            patch.object(window, "choose_voice_window", return_value=target) as chosen,
            patch.object(
                screen_ask, "capture_window", new=AsyncMock(return_value=image)
            ) as capture,
            patch.object(screen_ask, "grab", side_effect=AssertionError("desktop capture")),
            patch.object(ChatProvider, "stream", answer),
        ):
            for phrase in ("error นี้แก้ยังไง", "แล้วกดตรงไหน"):
                window.input.setPlainText(phrase)
                window.voice.pending = True
                self.assertTrue(window.send())
                desktop.until(lambda: not window.capturing and window.worker is None)
            chosen.assert_called_once()
        self.assertEqual([call.args[0] for call in capture.call_args_list], [target, target])
        self.assertEqual(seen, [(1, False), (1, True)])
        self.assertTrue(
            all(
                message.status == screen_ask.LOCAL_STATUS
                for message in self.store.messages(window.conversation)
            )
        )

    def test_voice_window_cloud_consent_is_required_even_with_automatic_images(self):
        self.store.save_settings(
            Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "vision"), "th", "dark"
        )
        self.store.set_preference("image_auto", "1")
        window = self.window()
        target = screen_ask.WindowTarget(123, 567, "Private editor")
        with (
            patch.object(screen_ask, "window_targets", return_value=[target]),
            patch.object(window, "choose_voice_window", return_value=target),
            patch.object(window, "confirm", return_value=False) as confirm,
            patch.object(screen_ask, "capture_window", new_callable=AsyncMock) as capture,
            patch.object(ChatProvider, "stream") as remote,
        ):
            window.input.setPlainText("error นี้แก้ยังไง")
            window.voice.pending = True
            self.assertTrue(window.send())
            desktop.until(lambda: not window.capturing and window.worker is None)
            confirm.assert_called_once()
            self.assertIn(target.title, confirm.call_args.args[1])
            capture.assert_not_called()
            remote.assert_not_called()
        self.assertIsNone(window.voice.window_target)

    def test_push_to_talk_interrupts_a_pending_voice_turn(self):
        window = self.window()
        window.voice.voice_turn = True
        window.worker = type("PendingWorker", (), {})()
        try:
            with patch.object(window, "stop_response") as stop:
                window.voice.press(island=True)
                stop.assert_called_once()
        finally:
            window.worker = None
        with patch.object(window.voice, "press") as press:
            window.voice.finished()
            press.assert_called_once_with(island=True)
