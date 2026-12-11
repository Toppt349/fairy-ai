"""Fairy's own browser inside the app: how a request reaches it, what the worker says, and its window."""

import asyncio
import os
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu --no-sandbox")

from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QMessageBox  # noqa: E402

from fairy import web_pane  # noqa: E402
from fairy import worker as worker_module  # noqa: E402
from fairy.core import Message  # noqa: E402
from fairy.desktop_control import Command, browse_goal  # noqa: E402
from fairy.strings import Strings  # noqa: E402
from fairy.worker import ChatWorker  # noqa: E402
from tests.test_workroom import WorkroomTests  # noqa: E402


class Model:
    kind = ""

    async def stream(self, messages, *, system=None):
        yield "x"


def run(web, screen_ok=True):
    shown = []
    worker = ChatWorker(
        Model(),
        [Message("user", "ช่วยหน่อย")],
        desktop=(Command("browse", "หาราคาชา"), Strings("th")),
        web=web,
        screen_ok=screen_ok,
    )
    worker.delta.connect(shown.append)
    asyncio.run(worker.operation)
    return "".join(shown)


class RoutingTests(unittest.TestCase):
    def test_only_a_request_for_her_own_browser_is_a_browse_job(self):
        self.assertEqual(browse_goal("ใช้เบราว์เซอร์ของ Fairy หาราคาชา"), "ใช้เบราว์เซอร์ของ Fairy หาราคาชา")
        self.assertTrue(browse_goal("ค้นราคาชาในเบราว์เซอร์ของแฟรี่"))
        self.assertTrue(browse_goal("open the page in your browser and read it"))
        self.assertIsNone(browse_goal("เปิด Chrome แล้วหาราคาชา"))
        self.assertIsNone(browse_goal("เบราว์เซอร์ของ Fairy คืออะไร?"))


class WorkerTests(unittest.TestCase):
    def test_off_or_missing_browser_says_so_and_runs_nothing(self):
        with patch.object(worker_module, "run_web", AsyncMock()) as job:
            text = run(None)
        job.assert_not_awaited()
        self.assertIn("ยังปิดอยู่", text)

    def test_text_that_would_leave_the_pc_needs_the_usual_consent(self):
        with patch.object(worker_module, "run_web", AsyncMock()) as job:
            text = run(object(), screen_ok=False)
        job.assert_not_awaited()
        self.assertIn("หาราคาชา", text)

    def test_the_true_result_of_the_job_is_what_the_chat_shows(self):
        with patch.object(worker_module, "run_web", AsyncMock(return_value="ชา 40 บาท")) as job:
            text = run(object())
        self.assertEqual(text, "ชา 40 บาท")
        self.assertEqual(job.await_args.args[0], "หาราคาชา")


@unittest.skipUnless(web_pane.AVAILABLE, "PySide6-Addons is not installed")
class WindowTests(unittest.TestCase):
    setUpClass = classmethod(WorkroomTests.setUpClass.__func__)
    setUp = WorkroomTests.setUp
    window = WorkroomTests.window

    def profile(self):
        # Chromium keeps its files open until the process ends, so the folder is left to the system's temp cleaning
        return patch("fairy.web_window.profile_folder", return_value=tempfile.mkdtemp(prefix="fairy-web-test-"))

    def test_the_browser_window_is_made_on_first_use_with_its_own_profile_and_shows_steps(self):
        with self.profile():
            window = self.window()
            self.assertIsNone(window.web_window)
            box = window.browser_window()
            self.assertIs(box, window.browser_window())
            box.start("หาราคาชา")
            box.note("1. เปิด https://example.com")
            QTest.qWait(30)
            self.assertTrue(box.isVisible())
            self.assertEqual(box.steps.count(), 1)
            self.assertEqual(box.status.text(), "หาราคาชา")
            box.finish()
            self.assertEqual(box.status.text(), window.t("web_idle"))
            with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
                box.ask_clear()
            grab = box.grab()
            self.assertFalse(grab.isNull())

    def test_a_whole_turn_reads_types_presses_and_answers_in_the_real_window(self):
        from fairy import web_agent
        from tests.test_web_agent import Scripted, control
        from tests.web_site import Site, run_in_thread

        site = Site()
        self.addCleanup(site.close)
        with self.profile():
            window = self.window()
            box = window.browser_window()
            box.start("goal")
            shown = []
            model = Scripted(
                {"do": "open", "url": site.base + "index.html"},
                lambda reading: {"do": "type", "id": control("Search")(reading), "text": "tea"},
                lambda reading: {"do": "click", "id": control("Go")(reading)},
                lambda reading: {"do": "finish", "answer": "ok:" + str("Result for tea" in reading)},
            )
            worker = ChatWorker(
                model,
                [Message("user", "ช่วยหน่อย")],
                desktop=(Command("browse", "หาชา"), Strings("th")),
                web=box.web,
            )
            worker.delta.connect(shown.append)
            worker.web_note.connect(box.note)
            with patch.object(web_agent, "public_url", lambda url: url):
                run_in_thread(lambda: worker.operation)
            QTest.qWait(50)  # The signals from the worker thread are queued
            self.assertEqual("".join(shown), "ok:True")
            self.assertEqual(box.steps.count(), 3)
            self.assertIn("result.html", box.address.text())

    def test_the_room_has_a_button_that_opens_it(self):
        with self.profile():
            window = self.window()
            window.open_workroom()
            window.workroom.browser.click()
            QTest.qWait(30)
            self.assertTrue(window.web_window.isVisible())


if __name__ == "__main__":
    unittest.main()
