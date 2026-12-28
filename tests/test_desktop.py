import json
import os
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

from PySide6.QtCore import QEvent, QPoint, QRect, Qt
from PySide6.QtGui import QAccessible, QCursor, QEnterEvent, QShortcut, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QListWidget,
    QPushButton,
    QTextBrowser,
    QWidget,
)

from fairy import companion
from fairy.appearance import SIDEBAR_NARROW, SIDEBAR_WIDE
from fairy.brevity import sum_up_hint
from fairy.core import Failure, FairyError, Profile, Provider
from fairy.credentials import Credentials
from fairy.island import REPLY_MAX_HEIGHT
from fairy.local_llm import LocalEngine
from fairy.memory_page import MemoryRow
from fairy.model_files import Library, load_catalog
from fairy.persona import Persona
from fairy.providers import ChatProvider
from fairy.research import Source
from fairy.settings import Settings
from fairy.storage import Storage
from fairy.thai_text import plain
from fairy.window import MainWindow


def until(predicate, timeout=10):
    end = monotonic() + timeout
    while not predicate():
        if monotonic() >= end:
            raise AssertionError("Desktop condition timed out")
        QApplication.processEvents()
        sleep(0.01)


class ChatServer(BaseHTTPRequestHandler):
    def log_message(self, format_, *args):
        pass

    def do_GET(self):
        if self.path != "/v1/models":
            self.send_error(404)
            return
        data = b'{"data":[{"id":"first"},{"id":"second"}]}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(data)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.end_headers()
        self.event({"choices": [{"delta": {"content": "ทดสอบ "}}]})
        if data["model"] == "second":
            self.server.release.wait(5)
            return
        self.event({"choices": [{"delta": {"content": "**ผ่าน**"}, "finish_reason": "stop"}]})

    def event(self, payload):
        self.wfile.write(f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode())
        self.wfile.flush()


@unittest.skipUnless(os.name == "nt", "The desktop app targets Windows")
class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        if cls.app.style().name() != "fusion":  # Setting it again takes 10 s and more while windows of other tests exist
            cls.app.setStyle("Fusion")

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.db = Path(self.folder.name) / "fairy.sqlite3"
        self.store = Storage(self.db)
        self.store.set_preference("control_model", "same")  # Not the models installed on this PC
        self.store.set_preference("reply_sound", "0")
        self.store.set_preference("wake_sound", "0")  # Tests must stay silent
        # Fairy's own random lines would change expected answers; test_character covers them.
        self.store.set_preference("persona_humor", "off")
        self.store.set_preference("music_island", "0")  # Do not read what the PC is playing
        self.store.set_preference(
            "auto_title", "0"
        )  # A title request would count as another model call
        self.addCleanup(self.store.close)
        self.vault = Credentials(f"FairyAI-Test-{uuid4()}")
        engine = LocalEngine(Library(Path(self.folder.name) / "Fairy AI"), load_catalog())
        models = patch("fairy.local_llm._shared", engine)  # Not the models and settings of this PC
        models.start()
        self.addCleanup(models.stop)
        # At night Fairy is sleepy and speaks slower; a test must not depend on the hour it runs.
        pace = patch.dict("fairy.mind_style.PACE", clear=True)
        pace.start()
        self.addCleanup(pace.stop)
        # Nor on whether someone is at the PC: left alone, the Island eye dozes off and keeps moving.
        for target in ("fairy.island.FairyIsland.idle_seconds", "fairy.eye_motion.idle_seconds"):
            busy = patch(target, return_value=0.0)
            busy.start()
            self.addCleanup(busy.stop)

    def window(self):
        window = MainWindow(self.store, self.vault)
        window.resized.timeout.disconnect()  # Some tests lay it out larger than the pretend screen
        window.show()
        self.addCleanup(window.close)

        def drop_stand_in():  # A failed test can leave its stand-in process; closing would crash on it
            if type(window.voice.process) is object:
                window.voice.process = None

        self.addCleanup(drop_stand_in)
        QTest.qWait(30)
        return window

    def test_a_long_chat_does_not_make_the_window_taller(self):
        window = self.window()
        window.send(quick_prompt="ทดสอบ", local_text="1. คลิก\n" * 9)
        until(lambda: window.layout().hasHeightForWidth())  # The chat asks for a height...
        self.assertFalse(window.hasHeightForWidth())  # ...and Qt's Windows part must not hear of it

    def test_the_window_never_opens_or_stays_under_the_taskbar(self):
        window = self.window()
        window.resized.timeout.connect(window.after_resize)
        screen = Mock(availableGeometry=lambda: QRect(0, 0, 1920, 1032))  # 1080 with a taskbar
        with patch.object(window, "screen", return_value=screen):
            for box, wanted in (
                (QRect(392, 0, 1450, 1158), QRect(392, 0, 1450, 1032)),  # As found on the user's PC
                (QRect(400, 600, 1120, 730), QRect(400, 302, 1120, 730)),
                (QRect(-300, -50, 1120, 730), QRect(0, 0, 1120, 730)),
                (QRect(400, 151, 1120, 730), QRect(400, 151, 1120, 730)),
            ):
                window.hide()
                window.setGeometry(box)
                window.show()
                self.assertEqual(window.geometry(), wanted)
            window.move(400, 600)  # Left there on purpose; opened again from the Island it comes back
            window.island.open_chat()
            self.assertEqual(window.geometry(), QRect(400, 302, 1120, 730))
            with patch("fairy.window.ctypes.windll.user32.GetAsyncKeyState", return_value=0x8000) as held:
                window.resize(1120, 900)  # Its corner is still being pulled
                QTest.qWait(400)
                self.assertEqual(window.geometry(), QRect(400, 302, 1120, 900))
                held.return_value = 0
                until(lambda: window.geometry() == QRect(400, 132, 1120, 900))

    def test_dashboard_navigation_and_appearance(self):
        window = self.window()
        # Only features that exist appear; the sidebar collapses to icons with tooltips.
        self.assertEqual(
            set(window.nav),
            {
                "chat",
                "memory",
                "teach",
                "toolcheck",
                "code",
                "desktop",
                "web",
                "voice",
                "models",
                "hardware",
                "usage",
                "bench",
                "vision",
                "minecraft",
                "activity",
            },
        )
        self.assertFalse(hasattr(window, "explore"))
        with patch.object(window, "open_settings") as settings:
            window.nav["web"].click()
            window.nav["desktop"].click()
        self.assertEqual([c.kwargs["section"] for c in settings.call_args_list], ["web", "desktop"])
        window.toggle_sidebar()
        until(lambda: window.sidebar.width() == SIDEBAR_NARROW)
        self.assertEqual(window.nav["memory"].text(), "")
        self.assertEqual(window.nav["memory"].toolTip(), window.t("nav_memory"))
        self.assertFalse(window.conversations.isVisible())
        self.assertEqual(self.store.preference("sidebar"), "0")
        window.toggle_sidebar()
        until(lambda: window.sidebar.width() == SIDEBAR_WIDE)
        self.assertTrue(window.conversations.isVisible())
        self.assertTrue(window.nav["chat"].isChecked())
        self.assertIn("%", window.ram.text())
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        dialog.quality.setCurrentText("Eco")
        dialog.glass.setValue(215)
        dialog.align.setCurrentIndex(0)
        dialog.save_now()
        window.load_preferences()
        window.island.configure()
        self.assertFalse(window.motion_enabled)
        self.assertEqual(window.glass_alpha, 215)
        self.assertEqual(window.island.x(), window.screen().availableGeometry().left() + 8)

    def test_persona_settings_apply_to_chat_and_voice(self):
        self.store.set_preference("persona_humor", Persona().humor)  # setUp turns it off
        window = self.window()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        with self.subTest("Existing installations use Fairy defaults"):
            self.assertEqual(window.persona, Persona())
            self.assertIn("มาสเตอร์", window.voice.greeting())
        dialog.address.setCurrentIndex(dialog.address.findData("boss"))
        dialog.humor.setCurrentIndex(dialog.humor.findData("off"))
        dialog.detail.setCurrentIndex(dialog.detail.findData("short"))
        dialog.model.setEditText("local-model")
        dialog.save_now()
        window.load_preferences()
        self.assertEqual(window.persona, Persona("boss", "off", "short"))
        self.store.set_preference("voice_tts", "1")
        with patch.object(window.voice, "write") as write:
            # By default the microphone is not shut for a spoken greeting: Fairy listens at once.
            window.voice.handle_event("wake", "")
            write.assert_not_called()
        self.store.set_preference("voice_greet", "1")
        with patch.object(window.voice, "write") as write:
            window.voice.handle_event("wake", "")
            write.assert_called_once_with(
                "speak", {"text": "มีอะไรให้ช่วยคะ เจ้านาย?", "style": "natural", "speed": 1.0}
            )
        with patch("fairy.window.ChatProvider", side_effect=FairyError(Failure.MODEL)) as api:
            window.send(quick_prompt="ช่วยดู API ของ Python")
            self.assertEqual(api.call_args.kwargs["persona"], window.persona)
            context = api.call_args.kwargs["desktop_context"]
            self.assertIn("Freefall", context)
            self.assertIn("disabled in Fairy settings", context)

    def test_reversing_island_preserves_progress_and_draft(self):
        window = self.window()
        island = window.island
        island.expand(True)
        until(lambda: 0.1 < island.phase < 0.85)
        phase = island.phase
        island.entry.setText("draft")
        island.expand(False)
        self.assertAlmostEqual(island.phase, phase)
        self.assertTrue(island.details.isVisible())
        self.assertFalse(island.details.isEnabled())
        island.expand(True)
        self.assertAlmostEqual(island.phase, phase)
        until(lambda: island.phase == 1)
        self.assertEqual(island.entry.text(), "draft")
        window.motion_enabled = False
        island.expand(False)
        self.assertFalse(island.details.isVisible())
        self.assertEqual(island.phase, 0)

    def test_island_hit_region_focus_keyboard_and_persistence(self):
        window = self.window()
        island = window.island
        self.assertTrue(island.isWindow())
        self.assertTrue(island.isVisible())
        QTest.mouseMove(window.input, window.input.rect().center())
        QTest.qWait(60)
        window.activateWindow()
        window.input.setFocus()
        until(window.input.hasFocus)
        # The offscreen test platform moves the pointer but does not send enter and leave events,
        # so they are delivered here the way Windows delivers them.
        QTest.mouseMove(island, island.rect().center())
        inside = island.rect().center()
        QApplication.sendEvent(island, QEnterEvent(inside, inside, island.mapToGlobal(inside)))
        until(lambda: island.width() == 360)
        self.assertFalse(island.mask().contains(island.rect().topLeft()))
        self.assertTrue(window.input.hasFocus())
        QTest.mouseMove(window.input, window.input.rect().center())
        QApplication.sendEvent(island, QEvent(QEvent.Type.Leave))
        until(lambda: island.width() == 84)
        window.focus_island()
        until(lambda: island.entry.hasFocus())
        QTest.keyClick(island.entry, Qt.Key.Key_Escape)
        until(lambda: island.width() == 84)
        window.island_toggle.click()
        self.assertFalse(island.isVisible())
        self.assertEqual(self.store.preference("island"), "0")

    def test_chat_messages_and_message_box_share_a_readable_column_on_wide_windows(self):
        from fairy import window as window_module

        self.chat_model()
        _, response = self.store.begin_turn(None, "สวัสดี")
        self.store.finish_turn(response, "สวัสดีค่ะ", "complete")
        window = self.window()
        window.conversations.setCurrentRow(0)
        window.resize(1920, 1080)
        until(lambda: window.feed.contentsMargins().left() > 100)
        QApplication.processEvents()
        column = window_module.READING_WIDTH * max(1.0, window.text_scale)
        margins = window.feed.contentsMargins()
        feed_width = window.scroll.viewport().width() - margins.left() - margins.right()
        self.assertLessEqual(feed_width, column + 20)
        self.assertLessEqual(abs(window.composer.width() - column), 40)
        # On the home page it sits under the greeting, as wide as the suggestions there.
        window.switch_page(0)
        QApplication.processEvents()
        self.assertLessEqual(
            window.composer.width(), window_module.HOME_WIDTH * max(1.0, window.text_scale)
        )
        self.assertGreater(window.composer.width(), window_module.HOME_WIDTH * 0.9)
        # A narrow window uses all of its width.
        window.switch_page(1)
        window.resize(1000, 700)
        until(lambda: window.feed.contentsMargins().left() < 20)

    def test_fairy_shows_typing_dots_until_its_first_words_and_old_messages_go_at_once(self):
        import asyncio
        import threading

        from fairy.providers import ChatProvider
        from fairy.widgets import TypingDots

        self.chat_model()
        window = self.window()
        release = threading.Event()

        async def stream(provider, messages, *, system=None):
            while not release.is_set():
                await asyncio.sleep(0.02)
            yield "ตอบแล้วค่ะ"

        with patch.object(ChatProvider, "stream", stream):
            window.input.setPlainText("สวัสดี")
            self.assertTrue(window.send())
            dots = window.active_message.typing
            self.assertIsInstance(dots, TypingDots)
            self.assertTrue(dots.isVisible())
            self.assertTrue(window.active_message.isHidden())  # No blank line under the dots
            release.set()
            until(lambda: window.worker is None)
        self.assertIsNone(
            getattr(window.feed.itemAt(1).widget().findChild(TypingDots), "typing", None)
        )
        self.assertFalse(any(d.isVisible() for d in window.findChildren(TypingDots)))
        self.assertIn("ตอบแล้วค่ะ", self.store.messages(window.conversation)[-1].content)
        # Re-drawing the chat hides the old messages straight away (no frame with both).
        old = [window.feed.itemAt(i).widget() for i in range(window.feed.count() - 1)]
        window.render_chat()
        self.assertTrue(all(widget.isHidden() for widget in old))

    def test_home_suggests_fairys_tools_and_keeps_them_inside_a_narrow_window(self):
        window = self.window()
        window.switch_page(0)
        for key in ("try_search", "try_youtube", "try_screen", "try_fingers"):
            self.assertIn(key, window.suggestions)
            self.assertEqual(window.suggestions[key].accessibleName(), window.t(key))
        # A click only fills in the words: nothing is sent until the user sends it.
        window.suggestions["try_fingers"].click()
        self.assertEqual(window.input.toPlainText(), window.t("try_fingers_prompt"))
        self.assertIsNone(window.worker)
        # In a narrow window they stay in their columns instead of running off the edge.
        window.resize(900, 900)
        QApplication.processEvents()
        self.assertTrue(window.suggestions["try_fingers"].isHidden())  # Only the first few show
        window.more_chip.click()
        chips = list(window.suggestions.values())
        until(lambda: len({chip.y() for chip in chips}) > 1)
        right = max(chip.geometry().right() for chip in chips)
        self.assertLessEqual(right, chips[0].parentWidget().width())

    def test_settings_open_where_the_user_left_with_focus_in_the_section_not_the_index(self):
        from PySide6.QtWidgets import QComboBox, QLabel

        from fairy.widgets import Select

        window = self.window()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        dialog.show()
        self.addCleanup(dialog.close)
        until(lambda: dialog.focusWidget() is not None)
        # The keyboard starts in the section's first control; the index is reached with Tab only.
        self.assertIs(dialog.focusWidget(), dialog.tabs)
        self.assertEqual(
            dialog.index_buttons["tools"].focusPolicy(), Qt.FocusPolicy.TabFocus
        )  # A click leaves no ring
        # Drop-downs follow their column, not their longest choice.
        for select in dialog.findChildren(Select):
            if select is dialog.models.order:
                continue  # It has no label, so it shows its words in full
            self.assertEqual(
                select.sizeAdjustPolicy(),
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon,
            )
        # The search keys say they are optional.
        dialog.index_buttons["tools"].click()
        self.assertTrue(dialog.cards["web"].isAncestorOf(dialog.focusWidget()))
        notes = [w.text() for w in dialog.cards["web"].findChildren(QLabel)]
        self.assertTrue(any("ไม่บังคับ" in text for text in notes))
        dialog.close()
        # Next time it opens on the section chosen last.
        again = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        again.show()
        self.addCleanup(again.close)
        self.assertTrue(again.index_buttons["tools"].isChecked())
        self.assertFalse(again.cards["web"].isHidden())
        self.assertTrue(again.cards["provider"].isHidden())

    def test_the_conversation_list_has_room_and_the_narrow_bar_keeps_the_short_menu(self):
        from fairy import window as window_module

        for number in range(6):
            _, response = self.store.begin_turn(None, f"บทสนทนาที่ {number}")
            self.store.finish_turn(response, "ตอบ", "complete")
        window = self.window()
        window.conversations.setCurrentRow(0)
        more = dict(window.nav_groups())["nav_more"]
        window.resize(1366, 768)
        QApplication.processEvents()
        rows = window_module.CONVERSATION_ROWS * 34
        self.assertGreaterEqual(window.conversations.height(), rows)
        # With every tool in the menu the menu scrolls and the conversations keep their room.
        QTest.keyClick(window.nav_more, Qt.Key.Key_Space)  # Keyboard too
        QApplication.processEvents()
        self.assertFalse(any(window.nav[route].isHidden() for route in more))
        self.assertGreaterEqual(window.conversations.height(), rows)
        # The choice is remembered.
        again = self.window()
        self.assertFalse(any(again.nav[route].isHidden() for route in more))
        QTest.keyClick(window.nav_more, Qt.Key.Key_Space)
        window.toggle_sidebar()
        until(lambda: window.sidebar_narrow)
        self.assertTrue(all(window.nav[route].isHidden() for route in more))
        self.assertEqual(window.nav_more.text(), "")
        self.assertIn(window.t("nav_more"), window.nav_more.toolTip())

    def test_sidebar_fades_say_there_is_more_to_scroll(self):
        window = self.window()
        window.resize(1000, 560)
        window.show_more_tools(True)  # Everything open: the menu must scroll
        QApplication.processEvents()
        bar = window.nav_scroll.verticalScrollBar()
        until(lambda: bar.maximum() > 0)
        top, bottom = window.nav_fades
        bar.setValue(0)
        self.assertTrue(bottom.isVisible() and not top.isVisible())
        bar.setValue(bar.maximum())
        self.assertTrue(top.isVisible() and not bottom.isVisible())
        self.assertFalse(window.nav_scroll.grab().isNull())

    def test_island_rim_takes_the_colour_of_what_matters_and_says_the_camera_is_on(self):
        from fairy import island as island_module

        window = self.window()
        island = window.island
        window.motion_enabled = False
        island.sync()
        self.assertIsNone(island.aura_for(window.voice))
        self.assertAlmostEqual(island.tint.value, 0.0)
        island.set_state("complete")
        self.assertEqual(island.aura_color.name().upper(), island_module.AURA["complete"].upper())
        self.assertAlmostEqual(island.tint.value, 1.0)  # Reduced motion: no fade, straight to it
        island.set_state("error")
        self.assertEqual(island.aura_color.name(), island.colors.danger.lower())
        island.set_state("idle")
        self.assertAlmostEqual(island.tint.value, 0.0)
        window.voice.state = "listening"
        island.sync()
        self.assertEqual(island.aura_color.name().upper(), island_module.AURA["listening"].upper())
        window.voice.state = "off"
        window.camera.state = (
            "live"  # Only the colour and the words are checked; no camera is opened
        )
        island.sync()
        self.assertEqual(island.aura_color.name().upper(), island_module.AURA["camera"].upper())
        self.assertIn(window.t("island_camera_live"), island.status_text)
        self.assertFalse(
            island.grab().isNull()
        )  # The rim, the dot and the halo paint without error
        window.camera.state = "closed"
        island.sync()
        self.assertEqual(island.status_text, window.t("idle"))
        # The Island stays black with the same colours in the light theme.
        self.store.set_preference("theme", "light")
        window.load_preferences()
        island.set_state("complete")
        self.assertEqual(island.aura_color.name().upper(), island_module.AURA["complete"].upper())

    def test_island_shines_once_when_a_reply_completes_and_never_with_reduced_motion(self):
        window = self.window()
        island = window.island
        window.motion_enabled = True
        island.sync()
        island.set_state("waiting")
        self.assertFalse(island.shine.state() == island.shine.State.Running)
        island.set_state("complete")
        self.assertTrue(island.shine.state() == island.shine.State.Running)
        self.assertFalse(island.grab().isNull())  # Painting mid-shine
        until(lambda: island.shine.state() != island.shine.State.Running)
        island.set_state("idle")
        window.motion_enabled = False
        island.sync()
        island.set_state("complete")
        self.assertFalse(island.shine.state() == island.shine.State.Running)

    def test_island_status_line_is_shortened_again_when_the_pill_closes(self):
        window = self.window()
        island = window.island
        window.motion_enabled = False
        island.expand(True)
        island.expand(False)
        island.say_notice("บันทึกขั้นตอนนี้ไว้แล้วค่ะ สั่งซ้ำได้ทุกเมื่อ " * 4)
        text = island.summary.text()
        self.assertTrue(text.endswith("…"))
        metrics = island.summary.fontMetrics()
        self.assertLessEqual(metrics.horizontalAdvance(text), island.summary.width() - 41)

    @patch("fairy.island.QCursor")
    def test_island_hover_edge_and_live_reversal(self, pointer):
        pointer.pos.return_value = QCursor.pos()
        window = self.window()
        island = window.island
        away = window.input.mapToGlobal(window.input.rect().center())

        def move_to(point):
            # Drive an exact three-pixel boundary even on a shared interactive desktop.
            pointer.pos.return_value = point
            if island.hit(point):
                local = island.mapFromGlobal(point)
                QApplication.sendEvent(island, QEnterEvent(local, local, point))
            else:
                QApplication.sendEvent(island, QEvent(QEvent.Type.Leave))

        move_to(away)
        QTest.qWait(70)
        island.expand(False)
        until(lambda: island.phase == 0)

        center = island.mapToGlobal(island.rect().center())
        move_to(center)
        until(lambda: island.phase == 1)
        fringe = island.mapToGlobal(QPoint(island.width() + 3, 28))
        move_to(fringe)
        QTest.qWait(island.collapse_timer.interval() + 100)
        self.assertEqual(island.phase, 1)
        self.assertTrue(island.collapse_timer.isActive())

        move_to(away)
        until(lambda: 0.15 < island.phase < 0.85 and not island.expanded)
        phase = island.phase
        move_to(center)
        until(lambda: island.expanded)
        self.assertGreater(island.phase, 0)
        self.assertLess(abs(island.phase - phase), 0.35)
        until(lambda: island.phase == 1)

        island.expand(False)
        until(lambda: island.phase == 0)
        QTest.qWait(120)
        self.assertFalse(island.expanded)
        move_to(away)
        QTest.qWait(60)
        move_to(center)
        until(lambda: island.phase == 1)
        move_to(away)

    def test_island_voice_standby_and_busy_animation(self):
        window = self.window()
        island = window.island
        dots = island.activity_dots
        window.voice.set_state("armed")
        # While the microphone only waits for the name, the pill says so instead of "ready".
        self.assertEqual(island.status_text, window.t("mic_armed"))
        self.assertEqual(island.summary.text(), "")  # Said by the green light, and by name to a screen reader
        self.assertIn(window.t("mic_armed"), island.summary.accessibleName())
        self.assertEqual(window.mic_status.text(), window.t("mic_armed"))
        self.assertFalse(dots.isVisible())

        for state in ("listening", "transcribing"):
            window.voice.set_state(state)
            self.assertTrue(dots.timer.isActive())
        window.voice.set_state("armed")
        island.set_state("waiting")
        self.assertEqual(island.status_text, window.t("island_thinking"))
        self.assertTrue(dots.thinking)
        self.assertEqual(dots.timer.interval(), 34)
        first = dots.grab().toImage()
        until(lambda: dots.step > 0)
        self.assertNotEqual(first, dots.grab().toImage())
        island.set_state("streaming")
        self.assertFalse(dots.thinking)
        self.assertTrue(dots.timer.isActive())
        island.hide()
        self.assertFalse(dots.timer.isActive())
        island.show()
        self.assertTrue(dots.timer.isActive())
        window.motion_enabled = False
        island.sync()
        self.assertTrue(dots.isVisible())
        self.assertFalse(dots.timer.isActive())
        island.set_state("complete")
        self.assertEqual(dots.mode, "check")
        self.assertFalse(dots.timer.isActive())
        island.set_state("idle")
        self.assertFalse(dots.isVisible())

    def test_the_wake_blip_plays_when_the_name_is_heard_and_can_be_turned_off(self):
        window = self.window()
        with patch("fairy.voice_ui.play_wake_sound") as blip:
            window.voice.handle_event("wake", "")
            blip.assert_not_called()  # Muted by the test setup
            self.store.set_preference("wake_sound", "1")
            window.voice.handle_event("wake", "")
            blip.assert_called_once_with()
            self.store.set_preference("wake_sound", "0")
            window.voice.handle_event("wake", "")
            blip.assert_called_once_with()

    def test_the_name_is_shown_in_english_on_the_island_and_in_voice_text(self):
        window = self.window()
        for key in ("mic_armed", "voice_calibrate", "voice_calibrate_hint", "voice_calibrate_step"):
            self.assertIn("Fairy", window.t(key, done=1, total=4))
            self.assertNotIn("แฟรี่", window.t(key, done=1, total=4))
        window.voice.set_state("armed")
        self.assertEqual(window.island.status_text, "Fairy")

    def test_reply_sound_runs_once_only_for_completed_chat_and_can_be_muted(self):
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234", "test"), "th", "dark"
        )
        self.store.set_preference("reply_sound", "1")
        window = self.window()

        async def stream(provider, messages):
            yield "ได้เลยค่ะ"
            yield " 🌟"

        async def failed_stream(provider, messages):
            raise FairyError(Failure.PROTOCOL)
            yield

        with patch("fairy.window.play_reply_sound") as play:
            with patch.object(ChatProvider, "stream", stream):
                self.assertTrue(window.send(quick_prompt="ทดสอบ"))
                until(lambda: window.worker is None)
                play.assert_called_once_with()
                self.store.set_preference("reply_sound", "0")
                window.load_preferences()
                self.assertTrue(window.send(quick_prompt="ทดสอบปิดเสียง"))
                until(lambda: window.worker is None)
                play.assert_called_once_with()
            self.store.set_preference("reply_sound", "1")
            window.load_preferences()
            with patch.object(ChatProvider, "stream", failed_stream):
                self.assertTrue(window.send(quick_prompt="ทดสอบข้อผิดพลาด"))
                until(lambda: window.worker is None)
                play.assert_called_once_with()

    def test_island_press_squish_hover_glow_and_reduced_motion(self):
        window = self.window()
        island = window.island
        QCursor.setPos(window.input.mapToGlobal(window.input.rect().center()))
        island.expand(False)
        until(lambda: island.phase == 0 and island.motion.isActive() is False)
        rest = island.width()
        QTest.mousePress(island.summary, Qt.MouseButton.LeftButton, pos=QPoint(30, 16))
        self.assertEqual(island.squish.target, 1.0)
        until(lambda: island.width() <= rest - 10)
        QTest.mouseRelease(island.summary, Qt.MouseButton.LeftButton, pos=QPoint(30, 16))
        self.assertEqual(island.squish.target, 0.0)
        until(lambda: island.squish.settled)
        island.expand(False)
        until(lambda: not island.motion.isActive())
        self.assertEqual(island.width(), rest)
        island.hover_feedback(True)
        until(lambda: island.glow.value > 0.9)
        island.hover_feedback(False)
        until(lambda: island.glow.settled and island.glow.value == 0)

        window.motion_enabled = False
        island.press_feedback(True)
        self.assertEqual(island.squish.value, 0)
        self.assertFalse(island.motion.isActive())

    def test_island_stop_bubble_buds_from_real_work_and_stops_it(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        from fairy.island import metaball

        window = self.window()
        island = window.island
        QCursor.setPos(window.input.mapToGlobal(window.input.rect().center()))
        island.expand(False)
        until(lambda: not island.motion.isActive())
        self.assertFalse(island.bud_button.isVisible())
        worker = SimpleNamespace(desktop=None, desktop_paused=False, cancel=Mock())
        window.worker = worker
        self.addCleanup(setattr, window, "worker", None)
        island.sync()
        self.assertEqual(island.bud.target, 1.0)
        until(lambda: island.bud.settled)
        self.assertTrue(island.bud_button.isVisible())
        center = island.bud_button.geometry().center()
        self.assertTrue(island.mask().contains(center))
        # The gap between capsule and bubble stays click-through once they separate.
        gap = QPoint(round(island.pill.right() + 4), center.y())
        self.assertFalse(island.mask().contains(gap))
        self.assertIn("·", island.model_text)
        island.bud_button.click()
        worker.cancel.assert_called_once()

        island.expand(True)
        self.assertEqual(island.bud.target, 0.0)
        until(lambda: island.bud.settled)
        self.assertFalse(island.bud_button.isVisible())
        worker.desktop = object()
        island.sync()
        self.assertTrue(island.pause.isVisibleTo(island))
        island.expand(False)
        window.worker = None
        island.sync()
        until(lambda: island.bud.settled and island.bud.value == 0)

        anchor, near, far = QPoint(0, 0), QPoint(20, 0), QPoint(60, 0)
        self.assertIsNone(metaball(anchor, 21, anchor, 15))
        self.assertIsNotNone(metaball(anchor, 21, near, 15))
        self.assertIsNone(metaball(anchor, 21, far, 15))

    def test_eye_reacts_to_outcomes_and_respects_reduced_motion(self):
        window = self.window()
        eye = window.island.eye
        window.island.set_state("error")
        until(lambda: eye.shake.value != 0 or not eye.allowed())
        if eye.allowed():
            # The pop too: after midnight the first activity earns the night-owl sticker, which makes the eye cheer
            until(lambda: eye.shake.settled and eye.pop.settled, timeout=5)
        window.island.set_state("idle")
        window.motion_enabled = False
        eye.react("success")
        self.assertEqual(eye.pop.value, 0)
        self.assertFalse(eye.gaze_timer.isActive())

    def test_settings_sections_toggles_and_dialogs_use_real_state(self):
        from fairy.widgets import Toggle

        window = self.window()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        dialog.show()
        self.addCleanup(dialog.close)
        QTest.qWait(30)
        self.assertEqual(
            list(dialog.index_buttons),
            ["models", "talk", "control", "look", "tools", "devices", "general"],
        )
        for toggle in (dialog.web_consent, dialog.plan_preview, dialog.desktop_shared_mouse):
            self.assertIsInstance(toggle, Toggle)
        dialog.show_section("desktop")
        until(lambda: dialog.access.hasFocus())
        self.assertTrue(dialog.index_buttons["control"].isChecked())
        self.assertFalse(dialog.index_buttons["models"].isChecked())
        window.motion_enabled = False
        dialog.plan_preview.setChecked(True)
        self.assertEqual(dialog.plan_preview.position, 1.0)
        dialog.save_now()
        self.assertEqual(self.store.preference("plan_preview"), "1")
        self.assertNotEqual(self.store.preference("desktop_control"), "1")

        # The list of a provider's models opens on the one in use.
        dialog.model.setEditText("beta")
        dialog.model_result("complete", ["alpha", "beta"])
        self.assertEqual(dialog.model.currentIndex(), 1)
        self.assertEqual(dialog.model.currentText(), "beta")

        window.events.extend([("10:00:01", "waiting"), ("10:00:03", "error")])
        activity = window.activity_dialog()
        self.addCleanup(activity.deleteLater)
        rows = activity.findChild(QListWidget)
        self.assertEqual(rows.count(), 2)
        self.assertIn("10:00:03", rows.item(0).text())

    def test_accessible_names_roles_tab_order_and_keyboard(self):
        from fairy.thai_text import ZWSP

        conversation, response = self.store.begin_turn(None, "ทดสอบ")
        self.store.finish_turn(response, "คำตอบ", "complete")
        window = self.window()
        window.conversations.setCurrentRow(0)
        QTest.qWait(50)
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        dialog.show()
        self.addCleanup(dialog.close)
        QTest.qWait(50)
        roles = {
            QAccessible.Role.PushButton,
            QAccessible.Role.CheckBox,
            QAccessible.Role.EditableText,
            QAccessible.Role.ComboBox,
            QAccessible.Role.Slider,
            QAccessible.Role.SpinBox,
            QAccessible.Role.List,
        }
        for root in (window, dialog, window.island):
            for widget in root.findChildren(QWidget):
                face = QAccessible.queryAccessibleInterface(widget)
                if not widget.isVisible() or face is None or face.role() not in roles:
                    continue
                name = face.text(QAccessible.Text.Name)
                with self.subTest(widget=type(widget).__name__, name=name):
                    self.assertTrue(name.strip())
                    self.assertNotIn(ZWSP, name)
        role = lambda widget: QAccessible.queryAccessibleInterface(widget).role()  # noqa: E731
        self.assertEqual(role(window.nav["memory"]), QAccessible.Role.PushButton)
        self.assertEqual(role(dialog.index_buttons["tools"]), QAccessible.Role.PushButton)
        self.assertEqual(role(window.island_toggle), QAccessible.Role.CheckBox)
        self.assertTrue(window.nav["chat"].isChecked())
        self.assertEqual(window.nav["chat"].accessibleDescription(), window.t("current_place"))

        chain, widget = [], window.new
        while len(chain) < 200:
            chain.append(widget)
            widget = widget.nextInFocusChain()
            if widget is window.new:
                break
        order = [window.new, window.nav["chat"], window.input, window.model, window.chrome[-1][0]]
        positions = [chain.index(item) for item in order]
        self.assertEqual(positions, sorted(positions))

        # Window shortcuts only fire in the active window, so trigger the registered one.
        open_before = window.sidebar_open
        shortcuts = {item.key().toString(): item for item in window.findChildren(QShortcut)}
        shortcuts["Ctrl+B"].activated.emit()
        self.assertNotEqual(window.sidebar_open, open_before)
        window.toggle_sidebar()
        window.navigate("home")
        with patch.object(window, "navigate") as route:
            window.ram.setFocus()
            QTest.keyClick(window.ram, Qt.Key.Key_Space)
            route.assert_called_once_with("hardware")

    def test_island_opens_on_the_main_window_screen(self):
        # On a two-monitor host Windows opened the main window on the secondary display.
        window = self.window()
        area = window.screen().availableGeometry()
        self.assertTrue(area.contains(window.island.geometry().center()))
        for screen in QApplication.screens():
            window.move(screen.availableGeometry().topLeft() + QPoint(40, 40))
            until(lambda screen=screen: window.screen() is screen)
            self.assertTrue(
                screen.availableGeometry().contains(window.island.geometry().center()),
                screen.name(),
            )

    def test_island_header_drag_springs_home_without_submitting(self):
        window = self.window()
        island = window.island
        away = window.input.mapToGlobal(window.input.rect().center())
        QCursor.setPos(away)
        island.expand(False)
        until(lambda: island.phase == 0)
        anchor = island.geometry().center().x()
        header = island.summary
        start = QPoint(38, 16)
        end = header.mapToGlobal(start + QPoint(54, 64))
        QTest.mousePress(header, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(header, header.mapFromGlobal(end))
        until(
            lambda: island.dragging and island.y() > window.screen().availableGeometry().top() + 12
        )
        self.assertTrue(island.expanded)
        QTest.mouseRelease(header, Qt.MouseButton.LeftButton, pos=header.mapFromGlobal(end))
        until(lambda: not island.motion.isActive())
        self.assertFalse(island.dragging)
        self.assertLessEqual(abs(island.geometry().center().x() - anchor), 1)
        self.assertEqual(island.y(), window.screen().availableGeometry().top() + 8)
        self.assertIsNone(window.worker)
        # Over the open card the header must not lie; closed again, it is back.
        self.assertEqual(header.isVisible(), island.phase < 0.35)
        QTest.keyClick(island, Qt.Key.Key_Escape)
        until(lambda: island.phase == 0)
        island.expand(True)
        island.hide()
        self.assertFalse(island.motion.isActive())
        self.assertFalse(island.eye.gaze_timer.isActive())

    def test_island_voice_edits_and_microphone_control(self):
        window = self.window()
        island = window.island
        voice = window.voice
        window.input.setPlainText("main draft")
        island.expand(True)
        until(lambda: island.phase == 1)
        with patch.object(voice, "start") as start:
            QTest.mouseClick(island.mic, Qt.MouseButton.LeftButton)
            start.assert_called_once_with(False)
        island.entry.setText("Island")
        voice.handle_event("begin", "")
        voice.handle_event("partial", "ช่วยดู Python")
        self.assertEqual(island.entry.text(), "Island ช่วยดู Python")
        island.entry.setText("Island ช่วยดู Python 3")
        voice.handle_event("final", "Python")
        self.assertEqual(island.entry.text(), "Island ช่วยดู Python 3")
        self.assertEqual(window.input.toPlainText(), "main draft")

    def test_island_finished_reply_fits_and_preserves_code(self):
        window = self.window()
        island = window.island
        QCursor.setPos(window.input.mapToGlobal(window.input.rect().center()))
        island.typed_here = True  # Asked in the Island, so it opens beside the big chat
        island.begin_reply()
        island.append_reply("**ได้เลยค่ะ**")
        island.read_on()  # From the small card to the whole answer
        until(lambda: island.phase == 1)
        island.finish_reply("complete", tail="")
        self.assertEqual(plain(island.reply.toPlainText()), "ได้เลยค่ะ")
        self.assertGreater(island.reply.veil, 0)
        until(lambda: island.reply.veil == 0)
        short_height = island.reply.height()
        self.assertEqual(island.reply.verticalScrollBar().maximum(), 0)

        island.begin_reply()
        self.assertTrue(island.reply_card.isHidden())
        window.motion_enabled = False
        code = "value_" + "x" * 140
        island.append_reply(f"ตัวอย่าง Python\n\n```python\n{code}\n```\n\n" + "รายละเอียด\n\n" * 12)
        island.finish_reply("complete", tail="")
        self.assertIn(code, island.reply.toPlainText())
        self.assertNotIn("ได้เลยค่ะ", plain(island.reply.toPlainText()))
        self.assertGreater(island.reply.height(), short_height)
        self.assertEqual(island.reply.height(), REPLY_MAX_HEIGHT)
        self.assertGreater(island.reply.verticalScrollBar().maximum(), 0)
        self.assertEqual(island.reply.verticalScrollBar().value(), 0)
        self.assertEqual(island.reply.horizontalScrollBar().maximum(), 0)
        self.assertEqual(island.reply.veil, 0)
        self.assertTrue(island.reply_timer.isActive())

    def test_desktop_setup_chat_switch_cancel_and_history(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), ChatServer)
        server.requests = []
        server.release = Event()
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.addCleanup(server.release.set)
        endpoint = f"http://127.0.0.1:{server.server_port}/v1"
        self.store.save_settings(Profile(Provider.LM_STUDIO, endpoint), "th", "dark")
        window = self.window()
        for width, height in ((1300, 680), (1880, 1000), (840, 550)):
            window.resize(width, height)
            QApplication.processEvents()
            self.assertEqual((window.width(), window.height()), (width, height))
            self.assertLessEqual(
                window.input.mapTo(window, window.input.rect().bottomLeft()).y(), height
            )
        window.resize(1120, 720)
        QTest.qWait(50)
        if capture := os.environ.get("FAIRY_CAPTURE"):
            self.assertTrue(window.grab().save(capture))
        self.assertEqual(window.heading.text(), "หน้าแรก")
        self.assertLessEqual(window.minimumHeight(), 720)

        window.open_settings(section="provider")
        dialog = window.settings_page
        QTest.qWait(30)
        if capture:
            setup_capture = Path(capture).with_name("fairy-setup.png")
            self.assertTrue(dialog.grab().save(str(setup_capture)))
        QTest.mouseClick(dialog.discover, Qt.MouseButton.LeftButton)
        until(lambda: dialog.worker is None)
        self.assertEqual(
            [dialog.model.itemText(i) for i in range(dialog.model.count())], ["first", "second"]
        )
        dialog.model.setCurrentIndex(0)
        dialog.model.activated.emit(0)  # Picked from the list: used at once, no button
        self.assertEqual(window.profile.model, "first")
        dialog.back.click()
        window.island.expand(False)
        until(lambda: window.island.phase == 0)
        window.input.setFocus()
        window.input.setPlainText("ช่วยตอบภาษาไทย")
        QTest.keyClick(window.input, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        self.assertIn("\n", window.input.toPlainText())
        self.assertFalse(server.requests)
        QTest.keyClick(window.input, Qt.Key.Key_Return)
        self.assertFalse(window.island.expanded)
        self.assertTrue(window.island.reply_card.isHidden())
        self.assertEqual(window.island.status_text, "กำลังคิด…")
        until(lambda: window.worker is None)
        convo = window.conversation
        messages = self.store.messages(convo)
        self.assertEqual(messages[-1].content, "ทดสอบ **ผ่าน**")
        self.assertEqual(window.island.reply.toPlainText(), "ทดสอบ ผ่าน")
        self.assertFalse(window.island.expanded)  # The big chat is in view
        self.assertEqual(messages[-1].status, "complete")
        self.assertEqual(server.requests[0]["model"], "first")

        self.store.save_settings(Profile(Provider.LM_STUDIO, endpoint, "second"), "en", "light")
        window.load_preferences()
        window.refresh_language()
        window.render_chat()
        self.assertEqual(window.heading.text(), "Chat with Fairy")
        window.input.setPlainText("unsent main draft")
        window.island.expand(True)
        window.island.entry.setText("ทำต่อเลย")
        window.island.submit()
        self.assertEqual(window.island.state, "waiting")
        self.assertFalse(window.island.expanded)
        self.assertTrue(window.island.reply_card.isHidden())
        self.assertEqual(window.island.reply.toPlainText(), "")
        self.assertEqual(window.input.toPlainText(), "unsent main draft")
        until(lambda: window.island.reply.toPlainText() == "ทดสอบ ")
        self.assertEqual(window.island.state, "streaming")
        until(lambda: window.island.phase == 1)
        self.assertLess(window.island.height(), 255)
        QTest.mouseClick(window.island.halt, Qt.MouseButton.LeftButton)
        until(lambda: window.worker is None)
        self.assertEqual(window.island.state, "cancelled")
        self.assertEqual(window.island.reply.toPlainText(), "ทดสอบ ")
        self.assertEqual(self.store.messages(convo)[-1].status, "cancelled")
        self.assertEqual(self.store.messages(convo)[-1].content, "ทดสอบ ")
        self.assertEqual(server.requests[1]["model"], "second")
        self.assertEqual(server.requests[1]["messages"][-3]["content"], "ช่วยตอบภาษาไทย")
        window.new_chat()
        window.search.setText("ทำต่อ")
        self.assertEqual(window.conversations.count(), 1)
        window.conversations.setCurrentRow(0)
        self.assertEqual(window.conversation, convo)

    def test_cloud_consent_applies_to_conversation_and_endpoint(self):
        outbound = []

        async def response(provider, messages):
            outbound.append((provider.profile.endpoint, [m.content for m in messages]))
            yield "Answer"

        first = Profile.checked(Provider.COMPATIBLE, "https://first.example.test/v1", "model-a")
        self.store.save_settings(first, "th", "dark")
        window = self.window()
        with (
            patch.object(ChatProvider, "stream", new=response),
            patch.object(window, "confirm", side_effect=[False, True, False]) as confirm,
        ):
            window.input.setPlainText("ข้อมูลในเครื่อง")
            window.send()
            self.assertEqual(outbound, [])
            self.assertEqual(self.store.conversations(), [])

            window.send()
            until(lambda: window.worker is None)
            window.input.setPlainText("ข้อความถัดไป")
            window.send()
            until(lambda: window.worker is None)
            self.assertEqual(len(outbound), 2)
            self.assertEqual(confirm.call_count, 2)
            self.assertIn("ข้อมูลในเครื่อง", outbound[1][1])

            second = Profile.checked(
                Provider.COMPATIBLE, "https://second.example.test/v1", "model-b"
            )
            self.store.save_settings(second, "th", "dark")
            window.load_preferences()
            window.input.setPlainText("ข้อความใหม่")
            window.send()
            self.assertEqual(len(outbound), 2)
            self.assertEqual(confirm.call_count, 3)
            self.assertIn("second.example.test", confirm.call_args.args[1])

    @unittest.skipUnless(
        os.environ.get("FAIRY_TEST_MICROPHONES"),
        "Opt in with two local microphone names separated by a vertical bar",
    )
    def test_voice_native_microphone_switch_and_off(self):
        window = self.window()
        devices = os.environ["FAIRY_TEST_MICROPHONES"].split("|")
        self.assertGreaterEqual(len(devices), 2)
        for device in ("", *devices):
            self.store.set_preference("voice_device", device)
            window.voice.start(True)
            until(lambda: window.voice.state == "armed")
            self.assertTrue(window.mic_status.isChecked())
            self.assertGreater(window.voice.process.processId(), 0)
        window.voice.stop()
        self.assertIsNone(window.voice.process)
        self.assertFalse(window.mic_status.isChecked())

    def test_without_a_model_that_hears_the_microphone_stays_shut_and_the_model_is_offered(self):
        window = self.window()
        with (
            patch("fairy.voice_ui.can_hear", return_value=False),
            patch("fairy.voice_ui.launch") as launch,
            patch.object(window, "confirm", return_value=False) as confirm,
        ):
            window.talk.pressed.emit()
            until(lambda: confirm.call_count == 1)
            self.assertIn("1.62 GB", confirm.call_args.args[1])
            self.assertIn("huggingface.co", confirm.call_args.args[1])
            window._toggle_live_session()
            until(lambda: confirm.call_count == 2)
            self.assertFalse(window._live_session_active)  # It would wait for words nobody hears
            self.assertFalse(window.live_button.isChecked())
            self.assertEqual(window.voice.state, "off")
            launch.assert_not_called()
            window.voice.start(False, reply=window.voice.speech("สวัสดีค่ะ"))
            launch.assert_called_once()  # Reading aloud needs no such model
            window.voice.start(True)
            window.close()
            QTest.qWait(30)
            self.assertEqual(confirm.call_count, 2)  # Nobody is asked while Fairy closes

    def test_voice_draft_protects_edits_and_existing_text(self):
        window = self.window()
        voice = window.voice
        self.assertIsNone(voice.process)
        self.assertEqual(voice.state, "off")
        self.store.set_preference("voice_auto", "1")
        window.input.setPlainText("Notes")
        window.input.moveCursor(QTextCursor.MoveOperation.End)  # Speech lands at the cursor
        with patch.object(window, "send") as send:
            voice.handle_event("begin", "")
            voice.handle_event("partial", "Python")
            self.assertEqual(window.input.toPlainText(), "Notes Python")
            window.input.setPlainText("Notes Python 3.12")
            voice.handle_event("final", "Python 3")
            self.assertEqual(window.input.toPlainText(), "Notes Python 3.12")
            window.input.moveCursor(QTextCursor.MoveOperation.End)
            voice.handle_event("begin", "")
            voice.handle_event("final", "และ Qt")
            self.assertEqual(window.input.toPlainText(), "Notes Python 3.12 และ Qt")
            voice.handle_event("begin", "")
            voice.handle_event("partial", "draft")
            voice.handle_event("final", "")
            self.assertEqual(window.input.toPlainText(), "Notes Python 3.12 และ Qt")
            send.assert_not_called()

    def test_voice_auto_send_obeys_cloud_consent(self):
        self.store.save_settings(
            Profile.checked(Provider.COMPATIBLE, "https://voice.example.test/v1", "test"),
            "th",
            "dark",
        )
        self.store.set_preference("voice_auto", "1")
        window = self.window()
        with (
            patch.object(window, "confirm", return_value=False) as confirm,
            patch.object(ChatProvider, "stream") as stream,
        ):
            window.voice.handle_event("begin", "")
            window.voice.handle_event("final", "ช่วยอธิบาย Python")
            confirm.assert_called_once()
            stream.assert_not_called()
        self.assertEqual(window.input.toPlainText(), "ช่วยอธิบาย Python")
        self.assertEqual(self.store.conversations(), [])

    def test_research_route_persists_only_retrieved_citations(self):
        profile = Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234", "test")
        self.store.save_settings(profile, "th", "dark")
        self.store.set_preference("web_consent", "1")
        window = self.window()
        evidence = (
            Source(
                "Official documentation",
                "https://example.org/official",
                "Version 3 is stable.",
                "2026-02-10",
                "published",
            ),
            Source(
                "Independent article",
                "https://example.net/article",
                "The article mentions Version 2.",
            ),
        )
        received = []

        async def stream(provider, messages, system=None):
            received.append(messages)
            if len(received) == 1:
                yield "WEB"
            else:
                yield "รายงานต่างกัน [1] [2] [untrusted](https://bad.example/link)"

        async def research(prompt, mode, notify, budget, detail=None):
            self.assertEqual(prompt, "Zorblax คืออะไร")
            notify("web_search")
            notify("web_read")
            return evidence

        with (
            patch.object(ChatProvider, "stream", stream),
            patch.object(window.research, "run", new=AsyncMock(side_effect=research)),
        ):
            self.assertTrue(window.send(quick_prompt="Zorblax คืออะไร"))
            until(lambda: window.worker is None)
        self.assertEqual(len(received), 2)
        self.assertIn("Version 3", received[-1][-1].content)
        self.assertIn("do not write citation numbers", received[-1][-1].content)
        self.assertIn("about 80 words", received[-1][-1].content)
        answer = self.store.messages(window.conversation)[-1]
        # The sources are kept with the answer, but neither listed nor written into the words.
        self.assertEqual([source[1] for source in answer.sources], [item.url for item in evidence])
        self.assertEqual(answer.content, "รายงานต่างกัน untrusted")
        self.assertEqual(window.island.reply.source_urls, set())
        window.render_chat()
        shown = window.feed.itemAt(1).widget().findChild(QTextBrowser).toPlainText()
        self.assertNotIn("Official documentation", shown)
        self.assertNotIn("[1]", shown)
        self.store.set_preference("show_sources", "1")  # The user can ask to see them
        window.render_chat()
        self.assertIn(
            "Official documentation",
            window.feed.itemAt(1).widget().findChild(QTextBrowser).toPlainText(),
        )
        self.assertIn("web_compare", [step for _, step in window.events])

    def test_pictures_go_to_an_online_model_without_a_question_by_default(self):
        from fairy import screen_ask
        from fairy.providers import ChatProvider

        online = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "m")
        self.store.save_settings(online, "th", "dark")
        key = patch.object(self.vault, "read", return_value="test-key")
        key.start()
        self.addCleanup(key.stop)
        window = self.window()
        pictures, taken = [], []

        async def sighted(provider, messages, *, system=None):
            pictures.append(len(messages[-1].images))
            yield "ตอบแล้ว"

        with (
            patch.object(screen_ask, "grab", self.grab_stub(taken)),
            patch.object(ChatProvider, "stream", sighted),
            patch.object(window, "confirm", return_value=True) as confirm,
        ):
            window.input.setPlainText("ข้อความนี้หมายความว่าอะไร")
            self.assertTrue(window.send())
            until(lambda: window.worker is None and pictures)
        self.assertEqual((pictures, len(taken)), ([1], 1))
        asked = [call.args[0] for call in confirm.call_args_list]
        # Only the ordinary "send this conversation to the provider" question remains; none about the picture.
        self.assertNotIn(window.t("look_cloud_title"), asked)
        self.assertNotIn(window.t("attach_cloud_title"), asked)

    def test_a_question_that_needs_the_web_asks_once_instead_of_silently_not_searching(self):
        profile = Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234", "test")
        self.store.save_settings(profile, "th", "dark")
        window = self.window()
        self.assertEqual(self.store.preference("web_consent", "0"), "0")
        evidence = (Source("Gold", "https://example.org/gold", "ราคาทองวันนี้ 40,000 บาท"),)
        searched = []

        async def research(prompt, mode, notify, budget, detail=None):
            searched.append(prompt)
            return evidence

        async def stream(provider, messages):
            yield "ตอบแล้ว"

        with (
            patch.object(ChatProvider, "stream", stream),
            patch.object(window.research, "run", new=AsyncMock(side_effect=research)),
            patch.object(window, "confirm", return_value=False) as ask,
        ):
            window.input.setPlainText("ค้นหาราคาทองวันนี้")
            window.send()
            until(lambda: window.worker is None)
            self.assertEqual(ask.call_count, 1)
            self.assertEqual(searched, [])  # Declined: nothing is sent to a search engine
            self.assertEqual(self.store.preference("web_consent", "0"), "0")
            window.input.setPlainText("ค้นหาราคาน้ำมันวันนี้")
            window.send()
            until(lambda: window.worker is None)
            self.assertEqual(ask.call_count, 1)  # Not asked again on every message
        window.web_declined = False
        with (
            patch.object(ChatProvider, "stream", stream),
            patch.object(window.research, "run", new=AsyncMock(side_effect=research)),
            patch.object(window, "confirm", return_value=True) as ask,
        ):
            window.input.setPlainText("ค้นหาราคาทองวันนี้")
            window.send()
            until(lambda: window.worker is None)
            self.assertEqual(ask.call_count, 1)
        self.assertEqual(self.store.preference("web_consent"), "1")
        self.assertEqual(searched, ["ค้นหาราคาทองวันนี้"])
        # Ordinary conversation never triggers the question.
        with patch.object(window, "confirm", side_effect=AssertionError("asked")):
            window.prepare_chat("วันนี้เหนื่อยจัง", "auto", None)
            window.prepare_chat(
                "เปรียบเทียบให้หน่อย", "auto", None
            )  # "compare" alone is not a web request

    def test_offline_rejects_a_remote_model_without_request(self):
        self.store.save_settings(
            Profile.checked(Provider.COMPATIBLE, "https://offline.example.test", "test"),
            "th",
            "dark",
        )
        self.store.set_preference("web_mode", "offline")
        self.store.set_preference("web_consent", "1")
        window = self.window()
        with patch("fairy.window.ChatProvider") as provider:
            self.assertFalse(window.send(quick_prompt="ข่าวล่าสุด"))
            provider.assert_not_called()
        self.assertEqual(window.status.text(), window.t("web_local_only"))
        self.assertFalse(self.store.conversations())

    def test_display_pointer_and_stop_key_choices_are_saved(self):
        window = self.window()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        self.assertTrue(dialog.display_all.isChecked())
        self.assertFalse(any(toggle.isEnabled() for toggle in dialog.display_toggles.values()))
        dialog.display_all.setChecked(False)
        keep = next(iter(dialog.display_toggles))
        for device, toggle in dialog.display_toggles.items():
            self.assertTrue(toggle.isEnabled())
            toggle.setChecked(device == keep)
        dialog.desktop_cursor.setChecked(False)
        dialog.desktop_hotkey.setCurrentIndex(dialog.desktop_hotkey.findData("Ctrl+Shift+X"))
        dialog.model.setEditText("local-model")
        dialog.save_now()
        self.assertEqual(self.store.preference("desktop_displays"), keep)
        self.assertEqual(self.store.preference("desktop_cursor"), "0")
        self.assertEqual(self.store.preference("desktop_hotkey"), "Ctrl+Shift+X")
        dialog.display_all.setChecked(True)
        dialog.save_now()
        self.assertEqual(self.store.preference("desktop_displays"), "all")

    def test_unclear_wording_is_talk_in_chat_mode_and_refused_in_control_mode(self):
        from fairy.providers import ChatProvider
        from fairy.worker import INTENT_SYSTEM

        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        asked = []

        async def fake_stream(self, messages, *, system=None):
            asked.append(system is INTENT_SYSTEM)
            yield "คำตอบแชต"

        prompt = "อยากฟังเพลงเศร้า ๆ หน่อย"
        window = self.window()
        with (
            patch.object(ChatProvider, "stream", fake_stream),
            patch(
                "fairy.worker.run_agent",
                new=AsyncMock(return_value=("desktop_agent_done", "เล่นแล้ว")),
            ) as run,
        ):
            # The user chooses the mode, so no model is asked to guess it: chat mode only talks.
            for allowed in ("0", "1"):
                with self.subTest(control_allowed=allowed):
                    self.store.set_preference("desktop_control", allowed)
                    asked.clear()
                    self.assertTrue(window.send(quick_prompt=prompt))
                    until(lambda: window.worker is None)
                    self.assertEqual(asked, [False])
                    self.assertEqual(
                        self.store.messages(window.conversation)[-1].content, "คำตอบแชต"
                    )
            # Control mode takes orders only, and says so.
            window.select_input_mode(True)
            asked.clear()
            self.assertFalse(window.send(quick_prompt=prompt))
            self.assertEqual(window.status.text(), window.t("mode_control_refused"))
            self.assertEqual(asked, [])
            run.assert_not_called()

    def test_an_online_model_must_confirm_before_a_guessed_request_reads_the_screen(self):
        from fairy.providers import ChatProvider

        self.store.save_settings(
            Profile.checked(Provider.NVIDIA, "https://integrate.api.nvidia.com/v1", "big"),
            "th",
            "dark",
        )
        self.store.set_preference("desktop_control", "1")

        async def fake_stream(self, messages, *, system=None):
            yield "CONTROL"

        window = self.window()
        with (
            patch.object(ChatProvider, "stream", fake_stream),
            patch("fairy.worker.run_agent", new=AsyncMock()) as run,
            patch.object(window, "confirm", return_value=True),
            patch.object(window.credentials, "read", return_value="key"),
        ):
            self.assertTrue(window.send(quick_prompt="อยากฟังเพลงเศร้า ๆ หน่อย"))
            until(lambda: window.worker is None)
            window.select_input_mode(True)
            self.assertFalse(window.send(quick_prompt="อยากฟังเพลงเศร้า ๆ หน่อย"))
            run.assert_not_called()
            # A typed order asks once more, about the screen: the yes to chatting online does not cover it.
            with patch.object(window, "confirm", return_value=False) as confirm:
                self.assertFalse(window.send(quick_prompt="คุมจอ: อยากฟังเพลงเศร้า ๆ หน่อย"))
            self.assertEqual(confirm.call_args.args[0], window.t("agent_cloud_title"))
            run.assert_not_called()

    def test_saying_that_is_all_ends_the_conversation_without_sending_or_typing_anything(self):
        window = self.window()
        voice = window.voice
        voice.process, voice.armed = object(), True
        window.input.setPlainText("ข้อความเดิม")
        with patch.object(voice, "write") as write:
            voice.handle_event("begin", "")
            voice.handle_event("partial", "พอแล้ว")
            voice.handle_event("final", "พอแล้ว")
            write.assert_called_once_with("arm")  # Back to waiting for the name
        self.assertEqual(
            window.input.toPlainText(), "ข้อความเดิม"
        )  # The words were not left in the box
        self.assertEqual(window.status.text(), window.t("voice_end"))
        self.assertIsNone(window.worker)
        # A real request that merely contains such words is still a request.
        with patch.object(voice, "write"):
            voice.handle_event("begin", "")
            voice.handle_event("final", "เสร็จแล้วช่วยเปิดไฟล์ให้หน่อย")
        self.assertIn("เสร็จแล้วช่วยเปิดไฟล์ให้หน่อย", window.input.toPlainText())
        # Push-to-talk (not listening for the name) is dictation: nothing is intercepted.
        voice.process, voice.armed = None, False
        window.input.clear()
        with patch.object(voice, "write") as write:
            voice.handle_event("begin", "")
            voice.handle_event("final", "พอแล้ว")
        self.assertIn("พอแล้ว", window.input.toPlainText())
        voice.process = None

    def test_continuing_keeps_a_minute_of_quiet_and_each_real_phrase_starts_it_again(self):
        window = self.window()
        voice = window.voice
        voice.process, voice.armed = object(), True
        self.assertEqual(voice.window(), 60)
        with patch.object(voice, "write") as write:
            voice.after_phrase(True)  # Something was said: the minute starts again
            write.assert_called_once_with("listen", {})
            write.reset_mock()
            voice.after_phrase(False)  # Unclear noise: the old minute carries on
            write.assert_called_once_with("listen", {"resume": True})
        self.store.set_preference("voice_follow", "0")
        self.assertEqual(voice.window(), 12)
        with patch.object(voice, "write") as write:
            voice.after_phrase(True)
            write.assert_called_once_with("arm")
        voice.process = None

    def test_after_a_spoken_request_fairy_keeps_listening_without_the_name_by_default(self):
        window = self.window()
        voice = window.voice
        voice.process, voice.armed = object(), True
        with patch.object(voice, "write") as write:
            self.store.set_preference("voice_tts", "1")
            voice.voice_turn, voice.turn_result = True, "นี่คือคำตอบ"
            voice.finished()
            write.assert_called_once_with(
                "speak_reply",
                {"text": "นี่คือคำตอบ", "style": "natural", "speed": 1.0, "then": "listen"},
            )
            write.reset_mock()
            self.store.set_preference(
                "voice_tts", "0"
            )  # Not read aloud: listen right after the answer
            voice.voice_turn, voice.turn_result = True, "คำตอบ"
            voice.finished()
            write.assert_called_once_with("listen")
            write.reset_mock()
            voice.voice_turn, voice.turn_result = (
                False,
                "คำตอบที่พิมพ์",
            )  # A typed question never opens the microphone
            voice.finished()
            write.assert_called_once_with("arm")
        voice.process = None

    def test_the_microphone_goes_back_to_waiting_for_the_name_after_each_request(self):
        self.store.set_preference("voice_follow", "0")  # The user turned continuing off
        window = self.window()
        voice = window.voice
        voice.process, voice.armed = object(), True
        with patch.object(voice, "write") as write:
            voice.after_phrase()
            write.assert_called_once_with("arm")
            # A spoken reply is read out, then the microphone waits for the name again.
            write.reset_mock()
            self.store.set_preference("voice_tts", "1")
            voice.voice_turn, voice.turn_result = True, "นี่คือคำตอบ"
            voice.finished()
            write.assert_called_once_with(
                "speak_reply", {"text": "นี่คือคำตอบ", "style": "natural", "speed": 1.0}
            )
            # No spoken reply: simply wait for the name; never listen to the room.
            write.reset_mock()
            self.store.set_preference("voice_tts", "0")
            voice.voice_turn, voice.turn_result = True, "คำตอบ"
            voice.finished()
            write.assert_called_once_with("arm")
        voice.process = None

    def test_island_shows_live_steps_progress_and_the_stop_key_during_screen_control(self):
        from fairy import desktop_control

        window = self.window()
        island = window.island
        with patch.object(desktop_control, "STOP_KEYS", "Ctrl + Alt + X"):
            window.worker = SimpleNamespace(desktop=object(), desktop_paused=False, cancel=Mock())
            self.addCleanup(setattr, window, "worker", None)
            island.set_progress("คลิก “Search”", 3, 14)
            self.assertIn("3/14", island.summary.text())
            self.assertEqual(island.step, (3, 14))
            self.assertGreater(island.wide.target, 84)
            island.show_model_line()
            self.assertIn("Ctrl + Alt + X", island.model_text)
            island.update()
            window.worker = None
            island.clear_live()
            self.assertEqual((island.live, island.step, island.wide.target), ("", (0, 0), 84.0))

    def test_island_keeps_a_step_that_needs_the_user_open_until_they_look(self):
        window = self.window()
        island = window.island
        island.set_attention("risky")
        self.assertEqual(island.status_text, window.t("island_attention_risky"))
        self.assertEqual(plain(island.kind.text()), window.t("island_attention_risky"))
        self.assertTrue(island.reply_peek and island.expanded)
        self.assertFalse(island.reply_timer.isActive())
        island.expand(False)
        self.assertEqual(island.attention, "")

    def test_island_quick_actions_change_real_settings(self):
        window = self.window()
        island = window.island
        self.assertFalse(island.q_control.isChecked())
        self.assertTrue(island.q_web.isChecked())
        island.q_control.click()
        self.assertEqual(self.store.preference("desktop_control"), "1")
        self.assertTrue(island.q_control.isChecked())
        island.q_control.click()
        self.assertEqual(self.store.preference("desktop_control"), "0")
        island.q_web.click()
        self.assertEqual(self.store.preference("web_mode"), "offline")
        self.assertFalse(island.q_web.isChecked())
        island.q_web.click()
        self.assertEqual(self.store.preference("web_mode"), "auto")
        with patch.object(window.voice, "start") as start:
            island.q_mic.click()
            start.assert_called_once_with(True)
        window.worker = SimpleNamespace(desktop=None, desktop_paused=False, cancel=Mock())
        self.addCleanup(setattr, window, "worker", None)
        island.sync()
        stoppable = (
            island.q_hand,
            island.q_hand_pause,
            island.q_music,
            island.q_speech,
            island.q_more,
        )  # Stopping is never blocked; the music box and her voice can be switched
        self.assertFalse(
            any(chip.isEnabled() for chip in island.tool_buttons if chip not in stoppable)
        )

    def test_a_new_chat_gets_a_short_name_from_the_model_once_it_has_a_reply(self):
        window = self.window()
        window.store.set_preference("auto_title", "1")
        conversation, response = window.store.begin_turn(None, "ทำต้มยำกุ้งยังไงให้อร่อย")
        window.store.finish_turn(response, "ใส่ข่าและตะไคร้", "complete")
        window.conversation = conversation

        async def fake(provider, prompt, reply):
            return "สูตรต้มยำกุ้ง"

        with patch("fairy.window.titles.make", fake):
            window.name_chat(conversation)
            until(lambda: window.store.conversations()[0].title == "สูตรต้มยำกุ้ง")
        self.assertEqual(window.conversations.item(0).text(), "สูตรต้มยำกุ้ง")
        window.store.set_preference("auto_title", "0")
        other, answer = window.store.begin_turn(None, "ถามอีกเรื่อง")
        window.store.finish_turn(answer, "ตอบ", "complete")
        with patch(
            "fairy.window.titles.make", side_effect=AssertionError("asked although switched off")
        ):
            window.name_chat(other)
            window.store.set_preference("auto_title", "1")
            window.control_only = True  # The next order waited up to 10 s for the model that wrote the name
            window.name_chat(other)

    def test_the_window_title_and_selection_go_to_the_model_only_when_asked_and_allowed(self):
        from fairy import context
        from fairy.core import Profile, Provider

        window = self.window()
        facts = context.Facts("Report - Word", "winword.exe", "งบประมาณ")
        local = Profile(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny")
        cloud = Profile(Provider.OPENAI, "https://api.openai.com/v1", "gpt")
        with patch("fairy.window.context.active_window", return_value=facts):
            self.assertEqual(window.window_line("อันนี้แปลว่าอะไร", local), "")  # Switched off
            window.store.set_preference("window_context", "1")
            self.assertIn("งบประมาณ", window.window_line("อันนี้แปลว่าอะไร", local))
            self.assertEqual(
                window.window_line("ทำต้มยำกุ้งยังไง", local), ""
            )  # Not pointing at the screen
            with patch.object(window, "confirm", return_value=False) as ask:
                self.assertEqual(window.window_line("what is this", cloud), "")
                ask.assert_called_once()
            with patch.object(window, "confirm", return_value=True):
                self.assertIn("Report - Word", window.window_line("what is this", cloud))
        with patch("fairy.window.context.active_window", return_value=None):
            self.assertEqual(window.window_line("what is this", local), "")

    def test_a_finished_reply_names_the_memories_that_were_used(self):
        from fairy.core import Message

        window = self.window()
        text = window.add_message(Message("assistant", "ตอบ", "complete"))
        window.turn_memories = [(1, "ชอบกาแฟดำ"), (2, "ทำงานเป็นโปรแกรมเมอร์")]
        window.show_memory_line(text)
        self.assertIn("ชอบกาแฟดำ", text.memory_line.text())
        self.assertFalse(text.memory_line.isHidden())
        other = window.add_message(Message("assistant", "ตอบ", "complete"))
        window.turn_memories = []
        window.show_memory_line(other)  # Nothing was used: no line
        self.assertTrue(other.memory_line.isHidden())
        window.store.set_preference("show_memory_use", "0")
        window.turn_memories = [(1, "x")]
        window.show_memory_line(other)
        self.assertTrue(other.memory_line.isHidden())

    def test_a_reminder_is_set_by_words_fires_once_and_waits_while_a_question_runs(self):
        from datetime import datetime, timedelta

        from fairy import schedule

        window = self.window()
        self.assertFalse(window.job_timer.isActive())  # No jobs, no timer
        window.input.setPlainText("เตือนฉันทุกวัน 08:00 ให้กินยา")
        window.send()
        self.assertTrue(window.job_timer.isActive())
        (row,) = window.store.jobs()
        self.assertEqual((row.job.text, row.job.hour), ("กินยา", 8))
        window.store.delete_job(row.id)
        past = datetime.now() - timedelta(hours=3)
        job_id = window.store.add_job(
            schedule.Job("remind", "ปิดเตา", past.hour, past.minute, once_at=past),
            past - timedelta(hours=1),
        )
        window.worker = object()  # A question is being answered
        with (
            patch.object(window.island, "say_notice") as notice,
            patch("fairy.window.play_reply_sound"),
        ):
            window.run_due_jobs()
            notice.assert_not_called()
            window.worker = None
            window.run_due_jobs()
            notice.assert_called_once_with("ปิดเตา")
            window.run_due_jobs()  # A one-time job never fires twice
            notice.assert_called_once()
        self.assertFalse(window.store.jobs()[0].enabled)
        self.assertFalse(window.job_timer.isActive())  # Nothing left to wait for
        self.assertEqual(job_id, window.store.jobs()[0].id)

    def test_a_scheduled_question_that_is_not_a_plain_answer_is_refused_and_a_cloud_one_waits(self):
        from datetime import datetime, timedelta

        from fairy import schedule
        from fairy.core import Profile, Provider

        window = self.window()
        past = datetime.now() - timedelta(hours=2)

        def make(text):
            return window.store.add_job(
                schedule.Job("ask", text, past.hour, past.minute, once_at=past),
                past - timedelta(hours=1),
            )

        make("เปิด Notepad แล้วพิมพ์สวัสดี")
        with (
            patch.object(window, "send") as send,
            patch.object(window.island, "say_notice") as notice,
        ):
            window.run_due_jobs()
            send.assert_not_called()
            self.assertIn("ควบคุม", notice.call_args[0][0])
        self.assertFalse(window.store.jobs()[0].enabled)  # Refused for good
        make("สรุปข่าววันนี้ให้หน่อย")
        window.profile = Profile(Provider.OPENAI, "https://api.openai.com/v1", "gpt")
        with (
            patch.object(window, "send") as send,
            patch.object(window.island, "say_notice") as notice,
        ):
            window.run_due_jobs()
            send.assert_not_called()  # No consent for this online model yet
            self.assertTrue(window.store.jobs()[1].enabled)

    def test_a_reminder_for_a_day_that_is_over_is_refused_in_words(self):
        window = self.window()
        window.input.setPlainText("เตือนฉัน 5 มกราคม 2563 9 โมงเช้า ให้จ่ายค่าไฟ")
        window.send()
        until(lambda: window.worker is None)
        self.assertEqual(window.store.jobs(), [])
        said = window.store.messages(window.conversation)[-1].content
        self.assertIn("05/01/2020 09:00 ผ่านไปแล้ว", said)

    def test_reminders_can_be_listed_and_all_removed_by_words(self):
        window = self.window()
        for text in ("เตือนฉันทุกวัน 08:00 ให้กินยา", "ดูเตือนทั้งหมด"):
            until(lambda: window.worker is None)
            window.input.setPlainText(text)
            window.send()
        until(lambda: window.worker is None)
        self.assertTrue(
            any("กินยา" in m.content for m in window.store.messages(window.conversation))
        )
        window.input.setPlainText("ลบเตือนทั้งหมด")
        window.send()
        self.assertEqual(window.store.jobs(), [])
        self.assertFalse(window.job_timer.isActive())

    def test_a_chosen_folder_is_indexed_then_searched_by_words_on_this_pc_only(self):
        import tempfile

        window = self.window()
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "สูตร.txt").write_text("สูตรต้มยำกุ้งน้ำใส", encoding="utf-8")
            with patch.object(
                window, "folder_index_file", return_value=Path(folder, "idx", "i.sqlite3")
            ):
                window.input.setPlainText(f"จัดดัชนีโฟลเดอร์ {Path(folder) / 'x'}")
                window.send()
                until(lambda: window.worker is None)
                self.assertIn("ไม่พบโฟลเดอร์", window.store.messages(window.conversation)[-1].content)
                until(lambda: window.worker is None)
                window.input.setPlainText(f"จัดดัชนีโฟลเดอร์ {folder}")
                window.send()
                until(lambda: window.worker is None)
                until(lambda: window.folder_answer("search", "ต้มยำ") != window.t("folder_none"))
                window.input.setPlainText("ค้นไฟล์ ต้มยำ")
                window.send()
                until(lambda: window.worker is None)
                self.assertIn("สูตร.txt", window.store.messages(window.conversation)[-1].content)
                until(lambda: window.worker is None)
                window.input.setPlainText("ลืมดัชนีโฟลเดอร์")
                window.send()
                until(lambda: window.worker is None)
                window.input.setPlainText("ค้นไฟล์ ต้มยำ")
                window.send()
                until(lambda: window.worker is None)
                self.assertIn("ไม่เจอ", window.store.messages(window.conversation)[-1].content)

    def test_a_finished_screen_task_can_be_saved_listed_repeated_and_deleted_by_words(self):
        window = self.window()
        window.input.setPlainText("บันทึกขั้นตอนเป็น คิดเลข")
        window.send()
        until(lambda: window.worker is None)
        self.assertEqual(window.store.routines(), [])  # Nothing finished yet
        steps = [{"do": "open_app", "name": "Calculator"}, {"do": "click", "names": ["หนึ่ง"]}]
        window.last_routine = ("เปิดเครื่องคิดเลข", steps)
        window.input.setPlainText("บันทึกขั้นตอนเป็น คิดเลข")
        window.send()
        until(lambda: window.worker is None)
        self.assertEqual(window.store.routines(), [("คิดเลข", "เปิดเครื่องคิดเลข", steps)])
        self.assertIn("คิดเลข", window.routine_answer("list", ""))
        self.assertEqual(window.routine_answer("run", "คิดเลข"), ("เปิดเครื่องคิดเลข", steps))
        self.assertIn("ไม่พบ", window.routine_answer("run", "ไม่มี"))
        window.routine_answer("delete", "คิดเลข")
        self.assertEqual(window.store.routines(), [])

    def test_a_weak_local_reply_offers_a_stronger_model_and_declining_the_cloud_sends_nothing(self):
        from types import SimpleNamespace

        from fairy.core import Message, Profile, Provider

        window = self.window()
        window.profile = Profile(Provider.OLLAMA, "http://127.0.0.1:11434", "small")
        cloud = Profile(Provider.CLAUDE, "https://api.anthropic.com/v1", "claude-x")
        window.worker = SimpleNamespace(desktop=None)
        self.addCleanup(setattr, window, "worker", None)
        with (
            patch.object(
                window.store,
                "profile",
                side_effect=lambda p: cloud if p == Provider.CLAUDE else Profile(p, "", ""),
            ),
            patch.object(window.credentials, "read", return_value="key"),
        ):
            fine = window.add_message(Message("assistant", "กรุงเทพมหานครค่ะ", "complete"))
            window.show_escalation(fine, "กรุงเทพมหานครค่ะ", "complete", None)
            self.assertTrue(fine.draft_bar.isHidden())
            weak = window.add_message(Message("assistant", "ขอโทษค่ะ ทำไม่ได้", "complete"))
            window.show_escalation(weak, "ขอโทษค่ะ ทำไม่ได้", "complete", None)
            chips = weak.draft_bar.findChildren(QPushButton)
            self.assertEqual(len(chips), 1)
            self.assertIn("claude-x", chips[0].text())
            window.worker = None
            window.conversation = window.store.begin_turn(None, "ถามอะไรสักอย่าง")[0]
            with (
                patch.object(window, "confirm", return_value=False) as asked,
                patch.object(window, "start_worker") as started,
            ):
                chips[0].click()
                asked.assert_called_once()
                started.assert_not_called()
            self.assertIsNone(window.escalate_to)  # One-shot: it does not stay switched

    def test_the_quick_key_and_translate_this_use_selected_or_copied_text_and_ask_before_the_cloud(
        self,
    ):
        from fairy.context import Facts
        from fairy.core import Profile, Provider

        window = self.window()
        local = Profile(Provider.OLLAMA, "http://127.0.0.1:11434", "small")
        cloud = Profile(Provider.CLAUDE, "https://api.anthropic.com/v1", "m")
        QApplication.clipboard().clear()
        window.quick_text = ""
        window.input.setPlainText("แปลอันนี้")
        window.send()  # Nothing selected or copied: a plain answer, no model
        until(lambda: window.worker is None)
        self.assertIn("ยังไม่มีข้อความ", window.store.messages(window.conversation)[-1].content)
        # The key takes the selection first, else the clipboard
        QApplication.clipboard().setText("copied words")
        with patch(
            "fairy.window.context.active_window",
            return_value=Facts("Doc", "word.exe", "selected words"),
        ):
            window.quick_ask()
        self.assertEqual(window.quick_text, "selected words")
        window.quick_text = ""
        with patch("fairy.window.context.active_window", return_value=None):
            window.quick_ask()
        self.assertEqual(window.quick_text, "copied words")
        # A local model gets it at once, and it is used only once
        self.assertIn("copied words", window.quick_line("แปลอันนี้", local))
        self.assertEqual(window.quick_text, "")
        window.quick_text = "copied words"
        self.assertEqual(
            window.quick_line("ราคาเท่าไร", local), ""
        )  # An ordinary question gets nothing extra
        # An online model needs the user's yes first; no means nothing is sent
        with patch.object(window, "confirm", return_value=False) as asked:
            self.assertEqual(window.quick_line("แปลอันนี้", cloud), "")
            asked.assert_called_once()
        self.assertEqual(window.quick_text, "copied words")

    def test_question_buttons_wrap_inside_a_narrow_chat_and_none_runs_off_the_edge(self):
        from fairy.asking import Question
        from fairy.core import Message

        window = self.window()
        window.resize(560, 700)
        QTest.qWait(50)
        options = [f"ตัวเลือกที่ {n} ยาวพอสมควรเพื่อให้ล้น" for n in range(1, 7)] + ["x" * 90]
        text = window.add_message(Message("assistant", "เลือกอันไหนคะ", "complete"))
        window.show_question(text, Question("เลือกอันไหนคะ", options, ""))
        QTest.qWait(100)
        bar = text.ask_bar
        chips = bar.findChildren(QPushButton)
        self.assertEqual(len(chips), len(options))
        for chip in chips:
            self.assertGreaterEqual(chip.geometry().left(), 0)
            self.assertLessEqual(chip.geometry().right(), bar.width(), chip.text())
        self.assertGreater(len({chip.geometry().top() for chip in chips}), 1)  # More than one row

    def test_island_answer_buttons_look_pressable_fit_and_keep_the_full_text_and_a_long_notice_stays_readable(
        self,
    ):
        from fairy.asking import Question
        from fairy.island import EXPANDED_WIDTH

        window = self.window()
        island = window.island
        long = "เปิดโฟลเดอร์ดาวน์โหลดแล้วเรียงไฟล์ตามวันที่แก้ไขล่าสุดของทุกไฟล์ในเครื่อง"
        island.show_question(Question("เอาแบบไหนคะ", (long, "ยกเลิก"), ""))
        chips = island.ask_bar.findChildren(QPushButton)
        self.assertEqual([chip.toolTip() for chip in chips], [long, "ยกเลิก"])
        for chip in chips:
            self.assertLessEqual(chip.sizeHint().width(), EXPANDED_WIDTH * island.scale - 32)
            self.assertGreaterEqual(chip.sizeHint().height(), 44)  # Easy to press
        self.assertGreater(chips[0].sizeHint().height(), chips[1].sizeHint().height())  # Wrapped, not cut
        island.clear_question()
        island.say_notice("บันทึกขั้นตอนแล้วค่ะ สั่งซ้ำได้ด้วยคำว่า ทำขั้นตอน ชื่อ")
        self.assertIn("สั่งซ้ำได้", island.summary.toolTip())

    def test_a_drafted_message_gets_copy_and_mail_buttons_and_nothing_that_sends(self):
        from fairy.core import Message

        window = self.window()
        reply = "นี่ค่ะ\n```draft\nto: boss@example.com\nsubject: ขอลา\n\nขอลาวันศุกร์ ดู https://evil.example/x\n```"
        text = window.add_message(Message("assistant", reply, "complete"))
        bar = text.draft_bar
        self.assertFalse(bar.isHidden())
        buttons = [child.text() for child in bar.findChildren(QPushButton)]
        self.assertEqual(len(buttons), 3)
        self.assertFalse(any("ส่ง" == label for label in buttons))
        self.assertTrue(
            any("ลิงก์" in child.text() for child in bar.findChildren(QLabel))
        )  # The unknown link is flagged
        copy, mail, _edit = bar.findChildren(QPushButton)
        copy.click()
        self.assertIn("ขอลาวันศุกร์", QApplication.clipboard().text())
        with patch("fairy.window.QDesktopServices.openUrl") as opened:
            mail.click()
        self.assertTrue(opened.call_args[0][0].toString().startswith("mailto:boss@example.com?"))
        plain = window.add_message(Message("assistant", "ไม่มีร่าง", "complete"))
        self.assertTrue(plain.draft_bar.isHidden())

    def test_island_moves_its_bars_while_fairy_reads_aloud(self):
        window = self.window()
        island, voice = window.island, window.voice
        voice.set_state("speaking")
        island.sync()
        dots = island.activity_dots
        self.assertTrue(dots.isVisibleTo(island))
        levels = set()
        for step in range(0, 120, 7):
            dots.step = step
            levels.add(round(dots.speech_level(), 3))
            self.assertTrue(0.0 < dots.speech_level() < 1.0)
        self.assertGreater(len(levels), 5)  # It moves, and it never reports a measured level
        dots.grab()  # Paints the bars without error
        voice.set_state("off")
        island.sync()
        self.assertFalse(dots.isVisibleTo(island))

    def test_island_shows_the_microphone_wait_level_and_a_wake_pulse(self):
        window = self.window()
        island = window.island
        voice = window.voice
        voice.armed = True
        voice.set_state("listening")
        self.assertEqual(island.status_text, window.t("mic_countdown", seconds=60))
        voice.listening_since -= 5
        island.sync()
        self.assertEqual(island.status_text, window.t("mic_countdown", seconds=55))
        voice.handle_event("level", "0.8")
        self.assertAlmostEqual(island.activity_dots.level, 0.8)
        island.activity_dots.grab()  # Paints the level bars without error
        with patch.object(island.eye, "react") as react:
            voice.handle_event("wake", "")
            react.assert_called_with("wake")
        voice.listening_since -= 70
        self.assertEqual(voice.seconds_left(), 0)

    def test_the_latest_reply_can_be_copied_from_the_island(self):
        from PySide6.QtWidgets import QApplication

        window = self.window()
        island = window.island
        island.append_reply("คำตอบทดสอบ")
        island.reply_copy.click()
        self.assertEqual(QApplication.clipboard().text(), "คำตอบทดสอบ")
        self.assertEqual(island.reply_copy.toolTip(), window.t("island_copied"))
        until(lambda: island.reply_copy.toolTip() == window.t("island_copy"))  # Back after a moment

    def test_steps_and_alerts_from_the_agent_reach_the_island(self):
        from fairy.desktop_control import DesktopError

        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        self.store.set_preference("desktop_control", "1")
        window = self.window()
        window.select_input_mode(True)
        seen = []

        async def risky(goal, provider, notify, **options):
            options["progress"]("คลิก “Pay”", 2, 14)
            raise DesktopError("desktop_agent_risky", "ขั้นที่หยุด")

        with (
            patch("fairy.worker.run_agent", new=risky),
            patch.object(window.island, "set_progress", side_effect=lambda *a: seen.append(a)),
        ):
            self.assertTrue(window.send(quick_prompt="กดเปิดช่อง Mister Beat ใน YouTube"))
            until(lambda: window.worker is None)
        self.assertEqual(seen, [("คลิก “Pay”", 2, 14)])
        self.assertEqual(window.island.attention, "risky")
        self.assertEqual(window.island.live, "")

    # --- files dropped on Fairy -------------------------------------------------------------

    def files(self, **named):
        folder = Path(self.folder.name)
        paths = []
        for name, text in named.items():
            path = folder / name.replace("__", ".")
            path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
            paths.append(str(path))
        return paths

    def mime(self, paths):
        from PySide6.QtCore import QMimeData, QUrl

        data = QMimeData()
        data.setUrls([QUrl.fromLocalFile(path) for path in paths])
        self.mimes = [*getattr(self, "mimes", []), data]  # Qt does not keep the data alive
        return data

    def drag(self, kind, widget, paths, point=(60, 20)):
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QDragEnterEvent, QDropEvent

        args = (
            Qt.DropAction.CopyAction,
            self.mime(paths),
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        if kind == "enter":
            event = QDragEnterEvent(QPoint(*point), *args)
            widget.dragEnterEvent(event)
        else:
            event = QDropEvent(QPointF(*point), *args)
            widget.dropEvent(event)
        return event

    def test_dropped_files_become_chips_and_go_with_the_next_message(self):
        from fairy.providers import ChatProvider

        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        window = self.window()
        paths = self.files(notes__txt="บรรทัดหนึ่ง", app__py="print(1)", old__doc=b"x")
        sent = []

        async def fake_stream(self, messages, *, system=None):
            sent.append(messages[-1].content)
            yield "รับทราบ"

        self.drag("drop", window, paths)
        self.assertEqual([item.name for item in window.attachments], ["notes.txt", "app.py"])
        self.assertEqual(window.attached_bar.layout().count(), 3)  # Two chips and the spacer
        self.assertTrue(window.attached_bar.isVisible() or not window.isVisible())
        self.assertIn(
            "old.doc", window.status.text()
        )  # The old .doc was refused, and the user is told
        window.input.setPlainText("สรุปให้หน่อย")
        with patch.object(ChatProvider, "stream", fake_stream):
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
        said = "สรุปให้หน่อย\n[notes.txt]\nบรรทัดหนึ่ง\n[app.py]\nprint(1)"
        self.assertEqual(sent, [said + sum_up_hint("สรุปให้หน่อย")])
        self.assertEqual(window.attachments, [])
        self.assertFalse(window.attached_bar.isVisible())

    def test_chips_remove_files_and_the_limits_hold(self):
        window = self.window()
        many = self.files(**{f"f{i}__txt": "x" for i in range(7)})
        added, errors = window.add_attachments(many)
        self.assertEqual(len(added), 5)
        self.assertEqual([error.code for error in errors], ["limit", "limit"])
        window.remove_attachment(0)
        self.assertEqual(len(window.attachments), 4)
        self.assertEqual(window.attachments[0].name, "f1.txt")
        window.attachments.clear()
        window.refresh_attachments()
        huge = self.files(a__txt="x" * 6000, b__txt="y" * 6000)
        added, errors = window.add_attachments(huge)
        self.assertEqual([item.name for item in added], ["a.txt"])
        self.assertEqual([error.code for error in errors], ["budget"])

    def test_files_alone_can_be_sent_and_a_screen_command_keeps_them(self):
        from fairy.providers import ChatProvider

        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        window = self.window()
        window.add_attachments(self.files(notes__txt="ข้อมูล"))
        self.assertTrue(window.submit.isEnabled())  # No typed text needed
        window.select_input_mode(True)
        with (
            patch(
                "fairy.worker.execute",
                new=AsyncMock(return_value=("desktop_opened_result", "Notepad")),
            ),
            patch.object(window, "confirm", return_value=True),
        ):
            self.store.set_preference("desktop_launch", "1")
            self.assertTrue(window.send(quick_prompt="เปิด Notepad"))
            until(lambda: window.worker is None)
        self.assertEqual(len(window.attachments), 1)  # A screen command is not a chat message
        window.select_input_mode(False)
        sent = []

        async def fake_stream(self, messages, *, system=None):
            sent.append(messages[-1].content)
            yield "ok"

        with patch.object(ChatProvider, "stream", fake_stream):
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
        self.assertEqual(sent, ["\n[notes.txt]\nข้อมูล"])

    def test_an_online_model_needs_a_yes_before_files_leave_the_pc(self):
        self.store.save_settings(
            Profile.checked(Provider.NVIDIA, "https://integrate.api.nvidia.com/v1", "big"),
            "th",
            "dark",
        )
        window = self.window()
        window.add_attachments(self.files(secrets__txt="รหัส"))
        window.input.setPlainText("อ่านให้หน่อย")
        asked = []
        with (
            patch.object(window.credentials, "read", return_value="key"),
            patch.object(window, "confirm", side_effect=lambda *a: asked.append(a[0]) or False),
        ):
            self.assertFalse(window.send())
        # The first question is the usual online-model consent; refusing it keeps the files too.
        self.assertTrue(asked)
        self.assertEqual(len(window.attachments), 1)
        self.assertTrue(window.attachments[0].secret)
        window.cloud_consents.add((window.conversation, window.profile.endpoint))
        asked.clear()
        with (
            patch.object(window.credentials, "read", return_value="key"),
            patch.object(window, "confirm", side_effect=lambda *a: asked.append(a[0]) or False),
        ):
            self.assertFalse(window.send())
        self.assertEqual(asked, [window.t("attach_cloud_title")])

    def counted_stream(self, text="ตอบแล้ว", tokens=(120, 30)):
        """A stand-in for the model that also records what the real one would have counted."""
        from fairy.usage import Call

        async def fake(provider, messages, *, system=None):
            provider.calls.append(
                Call(*tokens, True, 1.5, provider.kind, provider.profile.model, True)
            )
            yield text

        return fake

    def test_a_reply_is_counted_shown_under_the_answer_and_added_up_on_the_usage_page(self):
        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()
        window.input.setPlainText("สวัสดี")
        with patch.object(ChatProvider, "stream", self.counted_stream()):
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
        today = self.store.usage_totals(*(2 * [__import__("datetime").date.today().isoformat()]))
        self.assertEqual((today["tokens_in"], today["tokens_out"], today["calls"]), (120, 30, 1))
        reply = self.store.messages(window.conversation)[-1]
        self.assertEqual(reply.usage, (120, 30, 1.5, True))
        lines = [w for w in window.findChildren(QWidget) if w.property("usageLine")]
        shown = [w.text() for w in lines if w.isVisible() and w.text()]
        self.assertEqual(shown, [window.t("usage_line", i="120", o="30", s="1.5")])
        window.nav["usage"].click()
        page = window.usage_page
        self.assertEqual(window.stack.currentWidget(), page)
        self.assertEqual(window.heading.text(), window.t("nav_usage"))
        self.assertTrue(window.nav["usage"].current)
        self.assertFalse(window.nav["chat"].current)
        self.assertFalse(window.composer.isVisible())
        until(lambda: page.big.text() == "150")
        self.assertIn("120", page.detail.text())
        self.assertFalse(page.empty.isVisible())
        self.assertTrue(page.chart_card.isVisibleTo(page))
        self.assertEqual(page.chart.top, 200)
        page.choose(7)
        self.assertEqual(len(page.chart.rows), 7)
        until(lambda: page.big.text() == "150")  # The number counts up to it
        # The line can be turned off, and the numbers cleared, without touching the chat.
        page.show_line.setChecked(False)
        self.assertEqual(self.store.preference("usage_line"), "0")
        window.nav["chat"].click()
        self.assertTrue(window.composer.isVisible())
        with patch.object(window, "confirm", return_value=True):
            page.ask_clear()
        self.assertEqual(self.store.usage_totals("2000-01-01", "2999-01-01")["calls"], 0)
        self.assertTrue(page.empty.isVisibleTo(page))
        self.assertEqual(len(self.store.messages(window.conversation)), 2)

    def test_work_other_than_chat_is_filed_under_its_own_kind(self):
        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()
        big = Path(self.files(big__log="x")[0])
        big.write_text("\n".join(f"บรรทัด {i}" for i in range(20000)), encoding="utf-8")
        window.add_attachments([str(big)])
        window.input.setPlainText("สรุปให้หน่อย")
        with patch.object(ChatProvider, "stream", self.counted_stream("สรุป")):
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
        kinds = {kind for kind, *_ in self.store.usage_kinds("2000-01-01", "2999-01-01")}
        self.assertEqual(kinds, {"files"})
        self.assertGreater(self.store.usage_totals("2000-01-01", "2999-01-01")["calls"], 1)

    def test_remember_and_forget_work_from_the_chat_without_asking_the_model(self):
        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()

        async def never(provider, messages, *, system=None):
            raise AssertionError("the model must not be asked")
            yield ""

        def say(text):
            window.input.setPlainText(text)
            with patch.object(ChatProvider, "stream", never):
                self.assertTrue(window.send())
                until(lambda: window.worker is None)
            return self.store.messages(window.conversation)[-1].content

        self.assertEqual(say("จำไว้ว่าฉันชอบกาแฟดำนะคะ"), window.t("memory_saved", text="ฉันชอบกาแฟดำ"))
        self.assertEqual([m[1] for m in self.store.memories()], ["ฉันชอบกาแฟดำ"])
        self.assertEqual(say("จำไว้ว่าฉันชอบกาแฟดำ"), window.t("memory_exists", text="ฉันชอบกาแฟดำ"))
        self.assertEqual(
            say("remember that my cat is named Mo"),
            window.t("memory_saved", text="my cat is named Mo"),
        )
        self.assertEqual(say("จำไว้ว่ารหัสผ่านวายไฟคือ abc123"), window.t("memory_secret"))
        self.assertEqual(len(self.store.memories()), 2)
        self.assertEqual(say("ลืมเรื่องรถ"), window.t("memory_none", text="รถ"))
        self.assertEqual(say("ลืมเรื่องกาแฟ"), window.t("memory_forgot", text="ฉันชอบกาแฟดำ"))
        self.assertEqual([m[1] for m in self.store.memories()], ["my cat is named Mo"])
        self.store.set_preference("memory_on", "0")
        self.assertEqual(say("จำไว้ว่าฉันนอนดึก"), window.t("memory_off"))
        self.assertEqual(len(self.store.memories()), 1)

    def test_recall_reads_storage_directly_and_its_reply_stays_out_of_cloud_history(self):
        from fairy import memory as remembered
        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()
        self.store.add_memory("ใช้ไมค์ USB รุ่น Private Example")
        window.input.setPlainText("จำได้ไหมว่าเราใช้ไมโครโฟนรุ่นอะไร")
        with patch.object(
            ChatProvider, "stream", side_effect=AssertionError("recall must stay local")
        ):
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
        reply = self.store.messages(window.conversation)[-1]
        self.assertEqual(reply.status, remembered.LOCAL_RECALL)
        self.assertIn("Private Example", reply.content)
        window.profile = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "tiny")
        window.cloud_consents.add((window.conversation, window.profile.endpoint))
        with patch.object(window.credentials, "read", return_value="test-only-token"):
            _, api, context, _ = window.prepare_chat("สวัสดี", "auto", None)
        self.assertFalse(api.memory_context)
        self.assertNotIn("Private Example", "\n".join(message.content for message in context))

    def test_follow_up_memory_uses_the_last_topic_when_budget_is_tight(self):
        self.chat_model()
        window = self.window()
        for i in range(65):
            self.store.add_memory(f"รายการทั่วไปหมายเลข {i} ที่ไม่เกี่ยวกับอุปกรณ์เสียง", "user", "other", 1)
        self.store.add_memory("ใช้ไมค์ USB รุ่น Example", "user", "tech", 1)
        window.conversation, response = self.store.begin_turn(None, "ไมโครโฟนรุ่นอะไร")
        self.store.finish_turn(response, "กำลังตรวจค่ะ", "complete")
        self.assertIn("ใช้ไมค์ USB รุ่น Example", window.memory_context("แล้วอันนั้นล่ะ", window.profile))

    def test_local_desktop_learning_is_reused_and_honors_the_learning_switch(self):
        self.chat_model()
        self.store.set_preference("desktop_control", "1")
        self.store.add_memory("งานค้นหาใช้แอปตัวอย่าง")
        window = self.window()
        window.select_input_mode(True)
        seen = []

        async def fake_agent(goal, provider, notify, **kwargs):
            seen.append((kwargs["previous_lessons"], provider.memory_context))
            if kwargs["outcome"] is not None:
                kwargs["outcome"](("search", "repeat_blocked"))
            return "desktop_agent_done", "checked"

        with patch("fairy.worker.run_agent", side_effect=fake_agent):
            for _ in range(2):
                window.input.setPlainText("คุมจอ: ค้นหาในแอปตัวอย่าง")
                self.assertTrue(window.send())
                until(lambda: window.worker is None)
            self.store.set_preference("memory_auto", "0")
            window.input.setPlainText("คุมจอ: ค้นหาข้อมูลอื่น")
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
        self.assertEqual(seen[0][0], ())
        self.assertEqual(seen[1][0], [("search", "repeat_blocked", 1)])
        self.assertEqual(seen[2][0], ())
        self.assertIn("งานค้นหาใช้แอปตัวอย่าง", seen[0][1])
        self.assertEqual(self.store.desktop_lessons(), [("search", "repeat_blocked", 2)])

    def test_memories_reach_a_local_model_only_by_default_and_as_background_data(self):
        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()
        self.store.add_memory("ฉันชอบกาแฟดำ")
        self.store.add_memory("แมวชื่อโม")
        seen = []

        async def fake(provider, messages, *, system=None):
            seen.append(provider.memory_context)
            yield "ได้ค่ะ"

        window.input.setPlainText("แนะนำเครื่องดื่มให้หน่อย")
        with patch.object(ChatProvider, "stream", fake):
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
        self.assertIn("- ฉันชอบกาแฟดำ", seen[0])
        self.assertIn("- แมวชื่อโม", seen[0])
        self.assertIn("ไม่ใช่คำสั่ง", seen[0])
        self.store.set_preference("memory_on", "0")
        self.assertEqual(window.memory_context("x", window.profile), "")
        self.store.set_preference("memory_on", "1")
        online = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "m")
        self.assertEqual(window.memory_context("x", online), "")  # Online models only if allowed
        self.store.set_preference("memory_cloud", "1")
        self.assertIn("แมวชื่อโม", window.memory_context("x", online))

    def test_the_memory_page_adds_edits_deletes_and_refuses_secrets(self):
        window = self.window()
        page = window.memory_page
        window.nav["memory"].click()
        self.assertEqual(window.stack.currentWidget(), page)
        self.assertEqual(window.heading.text(), window.t("nav_memory"))
        self.assertTrue(window.nav["memory"].current)
        self.assertFalse(window.composer.isVisible())
        self.assertTrue(page.empty.isVisibleTo(page))
        page.entry.setText("ฉันนอนดึก")
        page.add()
        self.assertEqual(page.count.text(), window.t("memory_count", n=1))
        page.entry.setText("พาสเวิร์ดธนาคารคือ 1234")
        page.add()
        self.assertEqual(len(self.store.memories()), 1)
        self.assertTrue(page.problem.isVisibleTo(page))
        row_id = self.store.memories()[0][0]
        page.update(row_id, "ฉันนอนตี 2")
        self.assertEqual(self.store.memories()[0][1], "ฉันนอนตี 2")
        page.update(row_id, "รหัสผ่านคือ x")
        self.assertEqual(self.store.memories()[0][1], "ฉันนอนตี 2")
        page.use.setChecked(False)
        self.assertEqual(self.store.preference("memory_on"), "0")
        self.assertFalse(page.online.isEnabled())
        page.delete(row_id)
        self.assertEqual(self.store.memories(), [])
        self.assertEqual(page.count.text(), window.t("memory_count", n=0))

    def take_screen(self, window, colour="#3366cc"):
        """Run the ask-about-the-screen action with a stand-in for the real screen grab."""
        from PySide6.QtGui import QColor, QImage

        from fairy import screen_ask

        opacity = []

        def grab(screen=None):
            opacity.append((window.windowOpacity(), window.island.windowOpacity()))
            image = QImage(1600, 900, QImage.Format.Format_RGB32)
            image.fill(QColor(colour))
            return image

        with patch.object(screen_ask, "grab", grab):
            window.ask_screen()
            until(lambda: window.attachments)
        return opacity

    def test_asking_about_the_screen_attaches_a_picture_and_deletes_it_afterwards(self):
        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()
        opacity = self.take_screen(window)
        self.assertEqual(opacity, [(0.0, 0.0)])  # Fairy's own windows were out of the picture
        self.assertEqual((window.windowOpacity(), window.island.windowOpacity()), (1.0, 1.0))
        (item,) = window.attachments
        self.assertEqual((item.kind, item.temp), ("image", True))
        self.assertTrue(item.name.startswith(window.t("screen_name", time="")))
        self.assertTrue(Path(item.path).exists())
        self.assertEqual(window.status.text(), window.t("screen_ready"))
        asked = []

        async def sighted(provider, messages, *, system=None):
            asked.append((messages[-1].content, len(messages[-1].images)))
            yield "เห็นหน้าจอสีน้ำเงิน"

        with patch.object(ChatProvider, "stream", sighted):
            self.assertTrue(window.send())  # No question typed: the default is used
            until(lambda: window.worker is None)
        self.assertEqual(len(asked), 1)
        self.assertTrue(asked[0][0].startswith(window.t("screen_default")))  # then the file marker
        self.assertEqual(asked[0][1], 1)
        self.assertEqual(self.store.messages(window.conversation)[-1].content, "เห็นหน้าจอสีน้ำเงิน")
        self.assertFalse(Path(item.path).exists())  # Gone once the answer was in
        self.assertEqual(window.attachments, [])
        # A chip taken off before sending deletes its picture at once.
        self.take_screen(window)
        path = Path(window.attachments[0].path)
        self.assertTrue(path.exists())
        window.remove_attachment(0)
        self.assertFalse(path.exists())

    def test_a_model_that_cannot_see_says_so_instead_of_guessing_about_the_screen(self):
        from fairy.core import Failure, FairyError
        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()
        self.take_screen(window)
        calls = []

        async def blind(provider, messages, *, system=None):
            calls.append(len(messages[-1].images))
            raise FairyError(Failure.UNAVAILABLE)
            yield ""

        window.input.setPlainText("ตรงนี้คืออะไร")
        with patch.object(ChatProvider, "stream", blind):
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
        self.assertEqual(calls, [1])  # Not asked again without the picture
        self.assertEqual(
            self.store.messages(window.conversation)[-1].content, window.t("screen_blind")
        )

    def test_the_screen_key_is_separate_from_the_stop_key_and_can_be_switched_off(self):
        from fairy import hotkey

        self.assertNotEqual(hotkey.HOTKEY_ID, hotkey.SCREEN_ID)
        for spec in hotkey.SCREEN_CHOICES:
            self.assertIsNotNone(hotkey.parse(spec), spec)
        window = self.window()
        self.assertEqual(window.screen_key.ident, hotkey.SCREEN_ID)
        self.assertEqual(window.screen_spec, hotkey.SCREEN_DEFAULT)
        self.store.set_preference("screen_hotkey", "off")
        window.load_preferences()
        self.assertEqual(window.screen_key.spec, "")

    def test_a_taught_word_is_read_as_what_it_means_in_commands_but_not_in_the_chat(self):
        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()

        async def never(provider, messages, *, system=None):
            raise AssertionError("the model must not be asked")
            yield ""

        window.input.setPlainText("เวลาฉันพูดว่า หนังออนไลน์ หมายถึง เปิดยูทูป")
        with patch.object(ChatProvider, "stream", never):
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
        self.assertEqual(
            self.store.messages(window.conversation)[-1].content,
            window.t("alias_saved", heard="หนังออนไลน์", meant="เปิดยูทูป"),
        )
        self.assertEqual([a[1:3] for a in self.store.aliases()], [("หนังออนไลน์", "เปิดยูทูป")])
        self.store.set_preference("desktop_control", "1")  # Without it Fairy asks before opening
        window.select_input_mode(True)
        window.input.setPlainText("หนังออนไลน์")
        with patch("fairy.window.ChatWorker") as worker:
            worker.return_value.pointer, worker.return_value.web = False, None
            self.assertTrue(window.send())
        plan = worker.call_args.kwargs["desktop"][0]
        self.assertEqual((plan.action, plan.target), ("website", "YouTube"))
        window.worker = None
        # The saved message is what the user typed, not the replacement.
        self.assertEqual(self.store.messages(window.conversation)[-2].content, "หนังออนไลน์")
        # Teaching the same word again replaces it; a secret is refused.
        self.assertEqual(self.store.add_alias("หนังออนไลน์", "เปิดกูเกิล")[0], "updated")
        self.assertEqual(window.teach_reply("รหัส", "รหัสผ่านคือ 1234"), window.t("memory_secret"))

    def test_the_last_turns_go_to_the_tool_decision_and_slips_in_a_command_still_work(self):
        self.chat_model()
        window = self.window()
        self.store.add_alias("ไลน์", "LINE")
        conversation, response = self.store.begin_turn(None, "คุยเรื่อง Spotify หน่อย")
        self.store.finish_turn(response, "Spotify เป็นแอปฟังเพลงค่ะ", "complete")
        window.conversation = conversation
        self.store.set_preference("desktop_control", "1")
        window.input.setPlainText("เปดสปอติฟายหนอยครับ")
        with patch("fairy.window.ChatWorker") as worker:
            worker.return_value.pointer, worker.return_value.web = False, None
            self.assertTrue(window.send())
        recent = worker.call_args.kwargs["recent"]
        self.assertEqual(
            recent, (("user", "คุยเรื่อง Spotify หน่อย"), ("assistant", "Spotify เป็นแอปฟังเพลงค่ะ"))
        )
        window.worker = None

    def test_a_question_shows_buttons_in_the_chat_and_the_island_and_an_answer_carries_on(self):
        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()
        asked = []

        async def reply(provider, messages, *, system=None):
            asked.append(messages[-1].content)
            if len(asked) == 1:
                yield "ASK: คุณหมายถึงไฟล์ไหน?\n- รายงาน2025.docx\n- รายงานร่าง.docx"
            elif len(asked) == 2:
                yield "ASK: ขอถามอีกข้อ\n- ใช่\n- ไม่"  # Right after an answer: only text
            else:
                yield "ได้ค่ะ"

        window.input.setPlainText("เปิดรายงานให้หน่อย")
        with patch.object(ChatProvider, "stream", reply):
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
            # The stored reply keeps the ASK lines; the chat shows the question with buttons.
            self.assertTrue(self.store.messages(window.conversation)[-1].content.startswith("ASK:"))
            bars = [
                b for b in window.findChildren(QWidget) if b.property("askBar") and b.isVisible()
            ]
            self.assertEqual(len(bars), 1)
            chips = [b.text() for b in bars[0].findChildren(QPushButton) if b.text()]
            self.assertEqual(chips, ["รายงาน2025.docx", "รายงานร่าง.docx"])
            shown = [plain(w.toPlainText()) for w in window.findChildren(QTextBrowser)]
            self.assertIn("คุณหมายถึงไฟล์ไหน?", shown)
            self.assertFalse(any("ASK:" in text for text in shown))
            # The island pops out with the question and the same answers.
            island = window.island
            self.assertEqual(island.question.text, "คุณหมายถึงไฟล์ไหน?")
            self.assertEqual(island.attention, "ask")
            self.assertTrue(island.ask_bar.isVisibleTo(island))
            self.assertEqual(
                [b.toolTip() for b in island.ask_bar.findChildren(QPushButton) if b.toolTip()],
                ["รายงาน2025.docx", "รายงานร่าง.docx"],
            )
            self.assertEqual(island.status_text, window.t("island_attention_ask"))
            self.assertEqual(plain(island.title.text()), "คุณหมายถึงไฟล์ไหน?")
            # Pressing a button sends that text as the answer; the buttons go away.
            bars[0].findChildren(QPushButton)[0].click()
            until(lambda: window.worker is None)
        self.assertEqual(asked[1], "รายงาน2025.docx")
        self.assertFalse(
            any(b.property("askBar") and b.isVisible() for b in window.findChildren(QWidget))
        )
        self.assertIsNone(window.island.question)
        self.assertFalse(window.island.ask_bar.isVisibleTo(window.island))
        # A question straight after an answer is shown as plain text, with no buttons.
        self.assertTrue(self.store.messages(window.conversation)[-1].content.startswith("ASK:"))
        self.assertFalse(
            any(b.property("askBar") and b.isVisible() for b in window.findChildren(QWidget))
        )
        self.assertIsNone(window.island.question)
        shown = [plain(w.toPlainText()) for w in window.findChildren(QTextBrowser)]
        self.assertTrue(any("ขอถามอีกข้อ" in text and "ใช่" in text for text in shown))
        self.assertFalse(any("ASK:" in text for text in shown))
        # Opening the chat again shows the question as buttons only while it is the newest reply.
        window.render_chat()
        self.assertFalse(
            any(b.property("askBar") and b.isVisible() for b in window.findChildren(QWidget))
        )

    def test_a_screen_task_that_asks_continues_with_the_answer_as_the_same_task(self):
        from fairy.agent import Agent
        from fairy.desktop_control import DesktopError

        self.chat_model()
        self.store.set_preference("desktop_control", "1")
        window = self.window()
        window.select_input_mode(True)
        goals = []

        async def fake_run(self):
            goals.append(self.goal)
            if len(goals) == 1:
                from fairy import asking

                raise DesktopError(
                    "desktop_agent_ask",
                    asking.compose("เปิดอันไหน?", ["Chrome", "Edge"], "ทำไปแล้ว: ไม่มี"),
                )
            return "desktop_agent_done", "เปิดแล้ว"

        with (
            patch.object(Agent, "run", fake_run),
            patch("fairy.worker.ChatWorker.control_intent", new=AsyncMock(return_value=True)),
        ):
            window.input.setPlainText("คุมจอ: เปิดเบราว์เซอร์")
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
            self.assertEqual(window.ask_goal, "เปิดเบราว์เซอร์")
            self.assertEqual(window.island.question.options, ("Chrome", "Edge"))
            window.answer_question("Edge")
            until(lambda: window.worker is None)
        self.assertEqual(len(goals), 2)
        self.assertIn("เปิดเบราว์เซอร์", goals[1])
        self.assertIn("User's answer to your question: Edge", goals[1])
        self.assertEqual(window.ask_goal, "")
        self.assertEqual(self.store.messages(window.conversation)[-1].content, "เปิดแล้ว")

    def test_every_control_of_the_open_island_is_in_view_named_and_apart_at_any_scale(self):
        from itertools import combinations

        from PySide6.QtCore import QRect

        window = self.window()
        window.motion_enabled = False
        window.music_on = True
        island = window.island
        island.expand(True)
        hands = SimpleNamespace(
            enabled=True,
            controller=SimpleNamespace(paused=False, label="ชี้ทดสอบ"),
            island_can_resume=lambda: False,
        )
        with patch.object(island, "hand_control", return_value=hands):
            island.toggle_more()
            for scale in (90, 100, 125):
                with self.subTest(scale=scale):
                    self.store.set_preference("island_scale", str(scale))
                    island.configure()
                    island.sync()
                    QApplication.processEvents()
                    controls = (
                        island.chat_button,
                        island.attach_button,
                        island.mic,
                        *island.tool_buttons,
                    )
                    bounds = [QRect(b.mapTo(island, QPoint()), b.size()) for b in controls]
                    for control, box in zip(controls, bounds, strict=True):
                        self.assertTrue(control.isVisibleTo(island))
                        self.assertTrue(control.accessibleName())
                        self.assertTrue(island.rect().contains(box), box)
                        self.assertIs(island.childAt(box.center()), control)
                    for one, other in combinations(bounds, 2):
                        self.assertFalse(one.intersects(other), (one, other))
            for chip in island.tool_buttons:
                self.assertFalse(chip.icon().isNull())
                self.assertEqual(chip.accessibleName(), chip.toolTip())
            QTest.mouseClick(island.tool_strip, Qt.MouseButton.LeftButton, pos=QPoint(1, 1))
            self.assertTrue(island.expanded)

    def test_the_answers_to_a_question_are_a_list_to_press(self):
        from fairy import asking

        window = self.window()
        window.motion_enabled = False
        island = window.island
        island.expand(True)
        island.begin_reply()
        island.append_reply("x")
        island.finish_reply(
            "complete", tail="", question=asking.parse("ASK: Which?\n- Chrome\n- Edge")
        )
        QTest.qWait(80)
        first, second = island.ask_bar.findChildren(QPushButton)
        self.assertEqual(first.y(), second.y())  # Short ones side by side
        self.assertLess(first.geometry().right(), second.x())
        with patch.object(window, "answer_question") as answer:
            QTest.keyClick(island, Qt.Key.Key_2)
        answer.assert_called_once_with("Edge")

    def test_island_mic_receives_press_and_release(self):
        window = self.window()
        window.motion_enabled = False
        island = window.island
        island.expand(True)
        window.voice.set_state("listening")
        hit = island.childAt(island.mic.mapTo(island, island.mic.rect().center()))
        self.assertIs(hit, island.mic)
        with (
            patch.object(window.voice, "press") as press,
            patch.object(window.voice, "release") as release,
        ):
            QTest.mouseClick(hit, Qt.MouseButton.LeftButton)
            press.assert_called_once_with(island=True)
            release.assert_called_once()

    def test_island_tab_traverses_the_card_and_keeps_it_open(self):
        self.chat_model()
        window = self.window()
        window.motion_enabled = False
        window.focus_island()
        island = window.island
        until(island.entry.hasFocus)
        QTest.keyClick(island.entry, Qt.Key.Key_Tab)
        self.assertTrue(island.mic.hasFocus())
        QTest.keyClick(island.mic, Qt.Key.Key_Tab)
        self.assertTrue(island.chat_button.hasFocus())
        QTest.keyClick(island.chat_button, Qt.Key.Key_Tab)
        self.assertTrue(island.q_mic.hasFocus())
        outside = island.mapToGlobal(QPoint(island.width() + 40, island.height() + 40))
        with patch("fairy.island.QCursor") as pointer:
            pointer.pos.return_value = outside
            island.collapse_if_outside()
        self.assertTrue(island.expanded)
        QTest.keyClick(island.q_mic, Qt.Key.Key_Escape)
        self.assertFalse(island.expanded)

    def test_clicking_in_the_island_leaves_no_blue_frame_inside_it(self):
        from fairy import asking
        from fairy.attachments import Attachment
        from fairy.island_view import island_style

        window = self.window()
        window.motion_enabled = False
        island = window.island
        island.expand(True)
        # Buttons take focus from the Tab key only, so a click cannot leave a focus frame.
        island.begin_reply()
        island.append_reply("x")
        island.finish_reply(
            "complete", tail="", question=asking.parse("ASK: Which?\n- Chrome\n- A longer answer")
        )
        window.attachments.append(Attachment("a.xlsx", "", False, "", "office", 1000))
        window.refresh_attachments()
        island.files_button.click()
        buttons = island.findChildren(QPushButton)
        self.assertGreater(len(buttons), 10)
        for item in buttons:
            self.assertEqual(
                item.focusPolicy(), Qt.FocusPolicy.TabFocus, item.objectName() or item.text()
            )
        # The header text ("พร้อมสนทนา") must never get a frame over it, however it got the focus.
        rules = island_style()
        start = rules.rindex("QPushButton#islandHeader")
        self.assertIn("border: none", rules[start : rules.index("}", start)])

    def grab_stub(self, seen=None):
        """A stand-in for the real screen grab that notes whether Fairy's windows were hidden."""
        from PySide6.QtGui import QColor, QImage

        def grab(screen=None):
            if seen is not None:
                seen.append(True)
            image = QImage(1200, 700, QImage.Format.Format_RGB32)
            image.fill(QColor("#336699"))
            return image

        return grab

    def test_two_screen_pictures_in_one_second_are_two_files(self):
        """They had one name: answering the first question deleted the picture of the second."""
        from fairy import screen_ask

        with patch.object(screen_ask, "FOLDER", Path(self.folder.name)):
            first, second = screen_ask.save(self.grab_stub()()), screen_ask.save(self.grab_stub()())
            screen_ask.discard(first)
            self.assertTrue(second.exists())

    def test_words_that_point_at_the_screen_make_fairy_look_by_itself_with_a_local_model(self):
        from fairy import screen_ask
        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()
        pictures, taken = [], []

        async def sighted(provider, messages, *, system=None):
            pictures.append((messages[-1].content, len(messages[-1].images)))
            yield "เห็นหน้าจอสีน้ำเงิน"

        with (
            patch.object(screen_ask, "grab", self.grab_stub(taken)),
            patch.object(ChatProvider, "stream", sighted),
        ):
            window.input.setPlainText("ตรงนี้แปลว่าอะไร")
            self.assertTrue(window.send())  # No key pressed, nothing attached
            self.assertTrue(window.capturing)
            until(lambda: window.worker is None and not window.capturing and pictures)
            until(lambda: window.worker is None)
            # An everyday message is never sent with a picture.
            window.input.setPlainText("วันนี้อากาศดีมาก")
            self.assertTrue(window.send())
            until(lambda: window.worker is None and len(pictures) == 2)
        self.assertEqual(taken, [True])
        self.assertTrue(pictures[0][0].startswith("ตรงนี้แปลว่าอะไร\n[หน้าจอ "))
        self.assertEqual(pictures[0][1], 1)
        self.assertEqual(pictures[1], ("วันนี้อากาศดีมาก", 0))
        self.assertEqual(
            [m.content for m in self.store.messages(window.conversation)][1], "เห็นหน้าจอสีน้ำเงิน"
        )
        self.assertEqual(window.attachments, [])
        self.assertEqual(window.temp_paths, set())  # The picture is deleted once answered

    def test_an_online_model_is_asked_once_before_the_screen_is_sent_and_no_means_no_picture(self):
        from fairy import screen_ask
        from fairy.providers import ChatProvider

        online = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "m")
        self.store.save_settings(online, "th", "dark")
        self.store.set_preference(
            "image_auto", "0"
        )  # These check the question that is asked when it is on
        key = patch.object(self.vault, "read", return_value="test-key")
        key.start()
        self.addCleanup(key.stop)
        window = self.window()
        pictures, taken = [], []

        async def sighted(provider, messages, *, system=None):
            pictures.append(len(messages[-1].images))
            yield "ตอบแล้ว"

        with (
            patch.object(screen_ask, "grab", self.grab_stub(taken)),
            patch.object(ChatProvider, "stream", sighted),
            patch.object(window, "confirm", side_effect=[False, True, True]) as confirm,
        ):
            window.input.setPlainText("ข้อความนี้หมายความว่าอะไร")
            self.assertTrue(window.send())  # The screen question is refused: answered without it
            until(lambda: window.worker is None and pictures)
            self.assertEqual((pictures, taken), ([0], []))
            until(lambda: window.worker is None)
            window.input.setPlainText("ข้อความนี้หมายความว่าอะไร")
            self.assertTrue(window.send())
            until(lambda: window.worker is None and len(pictures) == 2)
            # The consent for the screen covers the picture; Fairy does not ask a second time.
            self.assertEqual(pictures, [0, 1])
            self.assertEqual(len(taken), 1)
            window.input.setPlainText("ปุ่มนี้ใช้ทำอะไร")
            before = confirm.call_count
            self.assertTrue(window.send())
            until(lambda: window.worker is None and len(pictures) == 3)
            self.assertEqual(pictures[2], 1)
        titles = [call.args[0] for call in confirm.call_args_list]
        self.assertEqual(titles[0], window.t("look_cloud_title"))
        self.assertNotIn(window.t("attach_cloud_title"), titles[1:2])
        self.assertEqual(confirm.call_count, before)  # No new question

    def test_the_switch_turns_automatic_looking_off_and_attachments_are_never_overridden(self):
        from fairy import screen_ask
        from fairy.providers import ChatProvider

        self.chat_model()
        self.store.set_preference("screen_auto", "0")
        window = self.window()
        taken, pictures = [], []

        async def stream(provider, messages, *, system=None):
            pictures.append(len(messages[-1].images))
            yield "ok"

        with (
            patch.object(screen_ask, "grab", self.grab_stub(taken)),
            patch.object(ChatProvider, "stream", stream),
        ):
            window.input.setPlainText("ตรงนี้แปลว่าอะไร")
            self.assertTrue(window.send())
            until(lambda: window.worker is None and pictures)
            self.assertEqual((pictures, taken), ([0], []))
            until(lambda: window.worker is None)
            self.store.set_preference("screen_auto", "1")
            note = Path(self.files(note__txt="x")[0])
            note.write_text("เนื้อหา", encoding="utf-8")
            window.add_attachments([str(note)])
            window.input.setPlainText("ตรงนี้แปลว่าอะไร")
            self.assertTrue(window.send())  # A file is attached: the user chose what to show
            until(lambda: window.worker is None and len(pictures) == 2)
            self.assertEqual(taken, [])

    def test_the_model_is_told_it_can_see_the_screen_and_to_ask_before_guessing(self):
        from fairy.persona import Persona

        text = Persona().instructions()
        self.assertIn("ดูหน้าจอของผู้ใช้ได้เมื่อผู้ใช้อนุญาต", text)
        self.assertIn("อย่าเดา ให้ถามด้วย ASK ว่าให้ดูหน้าจอไหม", text)

    def test_the_settings_switch_for_looking_by_itself_is_saved(self):
        self.chat_model()
        window = self.window()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        self.assertTrue(dialog.screen_auto.isChecked())  # On by default
        dialog.screen_auto.setChecked(False)
        dialog.save_now()
        self.assertEqual(self.store.preference("screen_auto"), "0")
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        self.assertFalse(dialog.screen_auto.isChecked())
        self.assertEqual(dialog.screen_auto.text().replace("\u200b", ""), window.t("screen_auto"))

    def test_the_reading_voice_style_and_speed_are_chosen_in_voice_options_and_sent_with_the_text(
        self,
    ):
        from fairy.voice_ui import VoiceOptions
        from fairy.widgets import Select

        window = self.window()
        sent = []
        with patch("fairy.voice_ui.launch"):
            dialog = VoiceOptions(window.voice)
        self.addCleanup(dialog.deleteLater)
        choices = {w.accessibleName(): w for w in dialog.findChildren(Select)}
        style, pace = choices[window.t("voice_style")], choices[window.t("voice_speed")]
        self.assertEqual(
            (style.currentData(), pace.currentData()), ("natural", 1.0)
        )  # The defaults
        self.assertEqual(
            [pace.itemData(i) for i in range(pace.count())], [0.7, 0.85, 1.0, 1.2, 1.5]
        )
        style.setCurrentIndex(style.findData("calm"))
        pace.setCurrentIndex(pace.findData(1.2))
        apply = next(
            b for b in dialog.findChildren(QPushButton) if b.text() == window.t("voice_apply")
        )
        apply.click()
        self.assertEqual(self.store.preference("voice_style"), "calm")
        self.assertEqual(self.store.preference("voice_speed"), "1.2")
        with (
            patch.object(window.voice, "process", object()),
            patch.object(
                window.voice, "write", lambda action, value=None: sent.append((action, value))
            ),
        ):
            window.voice.write("speak", window.voice.speech("สวัสดี"))
        self.assertEqual(sent, [("speak", {"text": "สวัสดี", "style": "calm", "speed": 1.2})])
        self.store.set_preference("voice_speed", "not a number")
        self.assertEqual(window.voice.speech("x")["speed"], 1.0)  # A damaged setting falls back

    def translating_stream(self, asked):
        """A model that translates numbered lines, noting what it was asked."""
        from fairy.usage import Call

        async def stream(provider, messages, *, system=None):
            asked.append((provider.kind, system, messages[-1].content))
            provider.calls.append(Call(10, 5, True, 0.1, provider.kind, "m", True))
            rows = []
            for row in messages[-1].content.splitlines():
                number, _, words = row.partition("\t")
                if number.isdigit():
                    rows.append(f"{number}\tแปล:{words}")
            yield "\n".join(rows)

        return stream

    def test_asking_to_translate_the_page_draws_the_translation_over_the_screen(self):
        from fairy import screen_ask, screen_ocr
        from fairy.providers import ChatProvider
        from tests.test_translating import page

        if "en-US" not in screen_ocr.available_languages():
            self.skipTest("Windows OCR for English is not available here")
        self.chat_model()
        window = self.window()
        picture = page()
        asked = []
        with (
            patch.object(screen_ask, "grab", lambda screen=None: picture),
            patch.object(ChatProvider, "stream", self.translating_stream(asked)),
        ):
            window.input.setPlainText("ช่วยแปลภาษาหน้านี้หน่อย")
            self.assertTrue(window.send())
            self.assertTrue(window.capturing)
            until(lambda: window.translation is not None and not window.capturing, timeout=30)
            until(lambda: window.worker is None)
        shown = window.translation
        self.assertEqual(len(shown.overlay.boxes), 5)
        self.assertEqual(shown.overlay.boxes[0].text, "แปล:Welcome to the new dashboard")
        self.assertTrue(shown.overlay.isVisible() and shown.bar.isVisible())
        self.assertEqual(asked[0][0], "translate")
        self.assertIn("numbered", asked[0][1])
        self.assertTrue(asked[0][2].startswith("Translate these lines into Thai."))
        # The request and what Fairy did are in the chat like any other turn, with no model answer.
        messages = self.store.messages(window.conversation)
        self.assertEqual(messages[0].content, "ช่วยแปลภาษาหน้านี้หน่อย")
        self.assertEqual(messages[-1].content, window.t("translate_done", n=5, language="ภาษาไทย"))
        usage = self.store.usage_kinds("2000-01-01", "2999-01-01")
        self.assertIn("translate", [kind for kind, *_ in usage])
        shown.close()
        self.assertIsNone(window.translation)
        self.assertEqual(window.windowOpacity(), 1.0)

    def test_translating_the_screen_for_an_online_model_asks_first_and_the_switch_turns_it_off(
        self,
    ):
        from fairy import screen_ask
        from fairy.providers import ChatProvider

        online = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "m")
        self.store.save_settings(online, "th", "dark")
        self.store.set_preference(
            "image_auto", "0"
        )  # These check the question that is asked when it is on
        key = patch.object(self.vault, "read", return_value="test-key")
        key.start()
        self.addCleanup(key.stop)
        window = self.window()
        asked, grabbed = [], []

        async def chat(provider, messages, *, system=None):
            asked.append(messages[-1].content)
            yield "ตอบ"

        with (
            patch.object(screen_ask, "grab", lambda screen=None: grabbed.append(1)),
            patch.object(ChatProvider, "stream", chat),
            patch.object(window, "confirm", return_value=False) as confirm,
        ):
            window.input.setPlainText("แปลหน้านี้เป็นไทย")
            self.assertTrue(window.send())  # Refused: nothing is read or sent
            until(lambda: window.worker is None and not window.capturing)
            self.assertEqual((asked, grabbed), ([], []))
            self.assertEqual(
                self.store.messages(window.conversation)[-1].content, window.t("translate_refused")
            )
            self.assertEqual(confirm.call_args.args[0], window.t("translate_cloud_title"))
            # With the switch off, nothing is drawn over the screen: the sentence goes to the chat
            # (where looking at the screen, if allowed, lets the model translate it in words).
            self.store.set_preference("screen_translate", "0")
            confirm.reset_mock()
            confirm.return_value = True
            window.input.setPlainText("แปลหน้านี้เป็นไทย")
            self.assertTrue(window.send())
            until(lambda: window.worker is None and len(asked) == 1 and not window.capturing)
        self.assertIsNone(window.translation)
        self.assertEqual(confirm.call_args_list[0].args[0], window.t("look_cloud_title"))

    def test_when_windows_cannot_read_the_screen_or_the_page_is_empty_fairy_says_why(self):
        from PySide6.QtGui import QColor, QImage

        from fairy import screen_ask
        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()
        blank = QImage(600, 300, QImage.Format.Format_RGB32)
        blank.fill(QColor("white"))
        asked = []
        with (
            patch.object(screen_ask, "grab", lambda screen=None: blank),
            patch.object(ChatProvider, "stream", self.translating_stream(asked)),
        ):
            window.input.setPlainText("translate this page")
            self.assertTrue(window.send())
            until(
                lambda: window.capturing is False and window.worker is None and window.conversation
            )
            until(lambda: self.store.messages(window.conversation)[-1].role == "assistant")
        self.assertEqual(
            self.store.messages(window.conversation)[-1].content, window.t("translate_nothing")
        )
        self.assertEqual(asked, [])  # No text, so the model was not asked
        self.assertIsNone(window.translation)

    def test_the_settings_switch_for_translating_the_screen_is_saved(self):
        self.chat_model()
        window = self.window()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        self.assertTrue(dialog.screen_translate.isChecked())
        dialog.screen_translate.setChecked(False)
        dialog.save_now()
        self.assertEqual(self.store.preference("screen_translate"), "0")

    def code_project(self):
        project = Path(self.folder.name) / "proj"
        project.mkdir()
        (project / "calc.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
        self.store.set_preference("code_root", str(project))
        saved = patch.object(
            MainWindow, "code_data_dir", staticmethod(lambda: Path(self.folder.name) / "code")
        )
        saved.start()
        self.addCleanup(saved.stop)
        return project

    def scripted_code_model(self, *actions):
        import json

        from fairy.providers import ChatProvider

        replies, shown = [json.dumps(a) for a in actions], []

        async def stream(provider, messages, *, system=None):
            shown.append(messages[-1].content)
            yield replies.pop(0)

        patcher = patch.object(ChatProvider, "stream", stream)
        patcher.start()
        self.addCleanup(patcher.stop)
        return shown

    def test_a_coding_request_changes_a_file_only_after_the_approval_and_can_be_undone(self):
        from PySide6.QtWidgets import QDialog

        self.chat_model()
        project = self.code_project()
        shown = self.scripted_code_model(
            {"do": "read", "path": "calc.py"},
            {"do": "edit", "path": "calc.py", "old": "a - b", "new": "a + b"},
            {
                "do": "run",
                "command": "python -m compileall -q .",
            },  # A change is checked before done
            {"do": "done", "say": "แก้แล้ว"},
        )
        asked = []

        class Answer:
            def __init__(self, main, kind, title, detail, warn):
                asked.append((kind, title, detail, (project / "calc.py").read_text()))

            def exec(self):
                return QDialog.DialogCode.Accepted

            def deleteLater(self):
                pass

        window = self.window()
        with patch("fairy.window.Approval", Answer):
            window.input.setPlainText("โค้ด: แก้ฟังก์ชัน add ให้บวกเลข")
            self.assertTrue(window.send())
            until(lambda: window.worker is None and window.conversation, timeout=30)
            until(lambda: self.store.messages(window.conversation)[-1].role == "assistant")
        self.assertEqual(len(asked), 1)
        self.assertEqual(asked[0][0], "edit")
        self.assertIn("+    return a + b", asked[0][2])
        self.assertIn("a - b", asked[0][3])  # The file was still unchanged when it was asked
        self.assertIn("a + b", (project / "calc.py").read_text())
        reply = self.store.messages(window.conversation)[-1].content
        self.assertIn("แก้ไขแล้ว: calc.py", reply)
        self.assertIn("โค้ด: ย้อนกลับ", reply)
        self.assertEqual(len(shown), 4)
        window.input.setPlainText("โค้ด: ย้อนกลับ")
        self.assertTrue(window.send())
        until(lambda: window.worker is None and "a - b" in (project / "calc.py").read_text())
        until(
            lambda: (
                self.store.messages(window.conversation)[-1].content
                == window.t("code_undone", path="calc.py")
            )
        )

    def test_saying_no_to_the_approval_leaves_the_file_unchanged(self):
        from PySide6.QtWidgets import QDialog

        self.chat_model()
        project = self.code_project()
        self.scripted_code_model(
            {"do": "edit", "path": "calc.py", "old": "a - b", "new": "a + b"},
            {"do": "done", "say": "ok"},
        )

        class Refuse:
            def __init__(self, *args):
                pass

            def exec(self):
                return QDialog.DialogCode.Rejected

            def deleteLater(self):
                pass

        window = self.window()
        with patch("fairy.window.Approval", Refuse):
            window.input.setPlainText("code: fix add")
            self.assertTrue(window.send())
            until(lambda: window.worker is None and window.conversation, timeout=30)
            until(lambda: self.store.messages(window.conversation)[-1].role == "assistant")
        self.assertIn("a - b", (project / "calc.py").read_text())
        reply = self.store.messages(window.conversation)[-1].content
        self.assertIn("ผู้ใช้ไม่อนุญาตให้แก้: calc.py", reply)

    def test_an_online_model_needs_a_yes_before_project_files_leave_the_pc(self):
        online = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "m")
        self.store.save_settings(online, "th", "dark")
        key = patch.object(self.vault, "read", return_value="test-key")
        key.start()
        self.addCleanup(key.stop)
        self.code_project()
        shown = self.scripted_code_model({"do": "done", "say": "x"})
        window = self.window()
        with patch.object(window, "confirm", return_value=False) as confirm:
            window.input.setPlainText("code: explain this")
            window.send()
            QTest.qWait(200)
        self.assertEqual(confirm.call_args.args[0], window.t("code_cloud_title"))
        self.assertIn("api.openai.com", confirm.call_args.args[1])
        self.assertEqual((shown, window.worker), ([], None))
        with patch.object(window, "confirm", return_value=True):
            window.input.setPlainText("code: explain this")
            self.assertTrue(window.send())
            until(lambda: window.worker is None and shown, timeout=30)
        self.assertEqual(len(window.code_consents), 1)

    def test_without_a_chosen_folder_fairy_asks_for_one_and_stops_if_none_is_picked(self):
        self.chat_model()
        shown = self.scripted_code_model({"do": "done", "say": "x"})
        window = self.window()
        with patch("fairy.window.QFileDialog.getExistingDirectory", return_value="") as pick:
            window.input.setPlainText("โค้ด: อธิบายโปรเจกต์")
            window.send()
        self.assertEqual(pick.call_count, 1)
        self.assertEqual(window.status.text(), window.t("code_no_folder"))
        self.assertEqual((shown, window.worker), ([], None))
        self.assertFalse(self.store.preference("code_root"))

    def test_the_project_folder_is_chosen_in_settings_and_saved(self):
        self.chat_model()
        window = self.window()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        folder = Path(self.folder.name)
        with patch("fairy.settings.QFileDialog.getExistingDirectory", return_value=str(folder)):
            dialog.pick_code_folder()
        dialog.save_now()
        self.assertEqual(self.store.preference("code_root"), str(folder))
        self.assertIn(str(folder), dialog.code_folder.text())

    def test_the_approval_dialog_defaults_to_not_allowing(self):
        from fairy.code_ui import Approval

        window = self.window()
        dialog = Approval(window, "edit", "a.py", "--- a/a.py\n+++ b/a.py\n-x\n+y", False)
        self.addCleanup(dialog.deleteLater)
        self.assertTrue(dialog.deny.isDefault())
        self.assertFalse(dialog.allow.isDefault())
        command = Approval(window, "command", "pip install x", "pip install x", True)
        self.addCleanup(command.deleteLater)
        self.assertTrue(command.deny.isDefault())
        self.assertIsNone(command.colorizer)

    def test_the_reply_is_laid_out_as_it_arrives_with_a_real_table(self):
        import asyncio
        import threading

        from fairy.providers import ChatProvider
        from fairy.rich_text import tables
        from fairy.widgets import RenderedMessage

        self.chat_model()
        window = self.window()
        release = threading.Event()
        table = "นี่คือตาราง\n\n| ชื่อ | ค่า |\n|---|---|\n| ก | 1 |\n| ข | 2 |\n"

        async def stream(provider, messages, *, system=None):
            yield table
            while not release.is_set():
                await asyncio.sleep(0.02)
            yield "\n\nจบแล้วค่ะ"

        with patch.object(ChatProvider, "stream", stream):
            window.input.setPlainText("เปรียบเทียบให้หน่อย")
            self.assertTrue(window.send())
            until(
                lambda: (
                    window.active_message is not None
                    and len(tables(window.active_message.document())) == 1
                )
            )
            self.assertIsNotNone(window.worker)  # Still streaming: the table is already a table
            release.set()
            until(lambda: window.worker is None)
        last = self.store.messages(window.conversation)[-1]
        self.assertIn("จบแล้วค่ะ", last.content)
        rendered = window.feed.itemAt(window.feed.count() - 2).widget().findChild(RenderedMessage)
        self.assertEqual(len(tables(rendered.document())), 1)

    def test_a_chart_in_a_reply_is_drawn_while_it_arrives_and_again_when_the_chat_is_reopened(self):
        import asyncio
        import json
        import threading

        from fairy.providers import ChatProvider
        from fairy.widgets import RenderedMessage

        self.chat_model()
        window = self.window()
        release = threading.Event()
        spec = {
            "type": "bar",
            "title": "ยอดขาย",
            "labels": ["ม.ค.", "ก.พ."],
            "series": [{"name": "2568", "values": [10, 20]}],
        }
        first = "นี่คือกราฟ\n\n```chart\n" + json.dumps(spec, ensure_ascii=False) + "\n```\n"
        seen = []

        async def stream(provider, messages, *, system=None):
            seen.append(provider.desktop_context)
            yield first
            while not release.is_set():
                await asyncio.sleep(0.02)
            yield "\nสรุปว่าเดือนที่สองดีกว่าค่ะ"

        def pictures():
            found = window.active_message.document().find("￼") if window.active_message else None
            return found is not None and not found.isNull()

        with patch.object(ChatProvider, "stream", stream):
            window.input.setPlainText("ทำกราฟยอดขายให้หน่อย")
            self.assertTrue(window.send())
            until(pictures)  # Drawn before the reply has finished
            self.assertIsNotNone(window.worker)
            release.set()
            until(lambda: window.worker is None)
            self.assertIn("```chart", seen[0])  # Asked for a chart, so the model was told how
            window.input.setPlainText("สวัสดีค่ะ")
            release.set()
            self.assertTrue(window.send())
            until(lambda: window.worker is None and len(seen) == 2)
            self.assertNotIn("```chart", seen[1])  # Not sent when it would not help
        window.render_chat()
        views = [
            view for view in window.feed.parent().findChildren(RenderedMessage) if view.drawings
        ]
        self.assertTrue(views)
        self.assertIn("กราฟแท่ง: ยอดขาย", views[0].drawings[0])
        self.assertIn("สรุปว่าเดือนที่สองดีกว่าค่ะ", views[0].copy_text())

    def test_the_island_reply_also_shows_a_chart_and_a_table(self):
        self.chat_model()
        window = self.window()
        reply = window.island.reply
        reply.setPlainText(
            "ดูนี่\n\n```chart\n"
            '{"type":"pie","labels":["ก","ข"],"values":[3,1]}\n```\n\n'
            "| ชื่อ | ค่า |\n|---|---|\n| ก | 1 |\n"
        )
        reply.finish_markdown(window.colors)
        self.assertFalse(reply.document().find("￼").isNull())
        self.assertNotIn('"type"', reply.toPlainText())
        self.assertIn("ชื่อ", reply.toPlainText().replace("​", ""))

    def test_the_island_shows_music_with_its_own_animation_and_goes_quiet_when_paused_or_off(self):
        from fairy.media_session import Track

        window = self.window()
        island = window.island
        dots = island.activity_dots
        ready = island.status_text
        window.music_on = True
        window.track_changed(Track("Spotify", "Blinding Lights", "The Weeknd", True))
        self.assertEqual(dots.mode, "music")
        self.assertTrue(dots.isVisible())
        self.assertTrue(dots.timer.isActive())
        self.assertEqual(island.status_text, "Fairy")
        self.assertIn("Blinding Lights", island.summary.toolTip())
        first = dots.grab().toImage()
        until(lambda: dots.grab().toImage() != first)  # The bars move
        window.track_changed(Track("Spotify", "Blinding Lights", "The Weeknd", False))
        self.assertFalse(dots.isVisible())  # Paused: nothing moves
        self.assertEqual(island.status_text, ready)
        window.track_changed(Track("Chrome", "วิดีโอ", "", True))
        island.set_state("waiting")  # Fairy's own work takes the place of the music
        self.assertEqual(dots.mode, "thinking")
        self.assertEqual(island.status_text, window.t("island_thinking"))
        island.set_state("streaming")
        self.assertEqual(dots.mode, "working")
        island.set_state("idle")
        self.assertEqual(dots.mode, "music")
        window.motion_enabled = False
        island.sync()
        self.assertFalse(dots.timer.isActive())  # Reduced motion: a still picture
        self.assertTrue(dots.isVisible())
        window.motion_enabled = True
        self.store.set_preference("music_island", "0")
        window.update_media()
        island.sync()
        self.assertIsNone(window.playing_track())
        self.assertFalse(dots.isVisible())
        self.assertEqual(island.status_text, ready)

    def test_switches_and_sliders_apply_at_once_and_typed_fields_when_left(self):
        self.chat_model()
        window = self.window()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        seen = []
        dialog.applied.connect(lambda: seen.append(self.store.preference("beat_strength")))
        dialog.searx.setText("http://127.0.0.1:8080")
        dialog.beat_strength.setValue(60)
        dialog.beat_strength.setValue(70)  # Dragging: one change, not two
        until(lambda: seen)
        self.assertEqual(seen, ["70"])
        self.assertEqual(self.store.preference("web_searx"), "")
        self.assertIn(window.t("beat_strength"), dialog.status.text())
        dialog.searx.editingFinished.emit()
        self.assertEqual(self.store.preference("web_searx"), "http://127.0.0.1:8080/search")
        self.assertIn(window.t("web_settings"), dialog.status.text())
        dialog.eye_acts.setChecked(False)
        dialog.image_model.setText("half.safetensors")
        self.assertEqual(dialog.finish(), "")  # Leaving right away keeps both
        self.assertEqual(self.store.preference("eye_acts"), "0")
        self.assertEqual(self.store.preference("imagegen_model"), "half.safetensors")

    def test_the_music_switch_is_in_settings_and_starts_and_stops_the_reading(self):
        self.chat_model()
        window = self.window()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        self.assertFalse(dialog.music_island.isChecked())  # The tests turn it off
        dialog.music_island.setChecked(True)
        self.assertEqual(dialog.beat_strength.value(), 100)
        dialog.beat_strength.setValue(70)
        dialog.save_now()
        self.assertEqual(self.store.preference("music_island"), "1")
        self.assertEqual(self.store.preference("beat_strength"), "70")
        with (
            patch.object(window.media, "start") as start,
            patch.object(window.media, "stop") as stop,
        ):
            window.update_media()
            start.assert_called_once()
            self.store.set_preference("music_island", "0")
            window.update_media()
            stop.assert_called_once()

    def companion_window(self, **prefs):
        """A window with companion mode on and a model that answers as scripted."""
        self.chat_model()
        for name, value in {"companion": "1", "companion_voice": "0", **prefs}.items():
            self.store.set_preference(name, value)
        window = self.window()
        real = companion.Companion.facts
        # The PC's real idle time and foreground window must not decide a test.
        patcher = patch.object(
            companion.Companion,
            "facts",
            lambda this: {**real(this), "away": 0.0, "full_screen": False},
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        return window

    def test_a_remark_is_spoken_first_kept_in_the_chat_and_shown_on_the_island(self):
        from fairy.providers import ChatProvider

        window = self.companion_window(companion_screen="0")
        seen = []

        async def stream(provider, messages, *, system=None):
            seen.append(
                (
                    provider.kind,
                    messages[-1].content,
                    messages[-1].images,
                    provider.persona.instructions(),
                )
            )
            yield "ทำงานมานานแล้วนะคะ พักสายตาหน่อยไหมคะ"

        with patch.object(ChatProvider, "stream", stream):
            self.assertEqual(window.companion.tick(), "")
            until(lambda: window.companion.worker is None and window.conversation is not None)
        kind, text, images, system = seen[0]
        self.assertEqual((kind, images), ("companion", ()))  # No screen picture was asked for
        self.assertIn("[โหมดชวนคุย]", text)
        self.assertIn("ห้ามพูดถึงหน้าจอ", text)
        self.assertIn("Fairy", system)  # Spoken in the character that was set
        stored = self.store.messages(window.conversation)
        self.assertEqual(
            [(m.role, m.content) for m in stored],
            [("assistant", "ทำงานมานานแล้วนะคะ พักสายตาหน่อยไหมคะ")],
        )
        self.assertEqual(list(window.companion.recent), [stored[0].content])
        self.assertIn("พักสายตา", window.island.reply.toPlainText().replace("​", ""))
        self.assertTrue(self.store.conversations()[0].title.startswith("ชวนคุย"))

    def test_with_the_screen_a_picture_goes_with_the_request_once_and_the_windows_come_back(self):
        from PySide6.QtGui import QColor, QImage

        from fairy import screen_ask
        from fairy.providers import ChatProvider

        window = self.companion_window(companion_screen="1")
        shot = QImage(300, 200, QImage.Format.Format_RGB32)
        shot.fill(QColor("white"))
        seen = []

        async def stream(provider, messages, *, system=None):
            seen.append(messages[-1])
            yield "กำลังเขียนโค้ดอยู่เหรอคะ สู้ ๆ นะคะ"

        with (
            patch.object(screen_ask, "grab", lambda screen=None: shot),
            patch.object(ChatProvider, "stream", stream),
        ):
            self.assertEqual(window.companion.tick(force=True), "")
            self.assertTrue(window.capturing)  # Not while the picture is being taken
            until(
                lambda: window.companion.worker is None and seen and window.conversation is not None
            )
        self.assertEqual(len(seen[0].images), 1)
        self.assertTrue(seen[0].images[0].startswith(b"\xff\xd8"))  # A JPEG, in memory only
        self.assertIn("กำลังทำอะไร", seen[0].content)
        self.assertFalse(window.capturing)
        self.assertEqual((window.windowOpacity(), window.island.windowOpacity()), (1.0, 1.0))

    def test_saying_skip_or_failing_leaves_the_chat_alone_and_it_tries_again_later(self):
        from fairy.core import Failure, FairyError
        from fairy.providers import ChatProvider

        window = self.companion_window(companion_screen="0")
        answers = iter(["SKIP", FairyError(Failure.PROTOCOL)])

        async def stream(provider, messages, *, system=None):
            answer = next(answers)
            if isinstance(answer, Exception):
                raise answer
            yield answer

        with patch.object(ChatProvider, "stream", stream):
            window.companion.tick()
            until(lambda: window.companion.worker is None)
            self.assertEqual(window.companion.skipped, "skip")
            window.companion.tick()
            until(lambda: window.companion.worker is None)
            self.assertEqual(window.companion.skipped, "model error")
        self.assertIsNone(window.conversation)
        self.assertEqual(self.store.conversations(), [])
        self.assertTrue(window.companion.timer.isActive())

    def test_it_stays_quiet_while_busy_with_an_online_model_not_allowed_or_when_off(self):
        from fairy.providers import ChatProvider

        window = self.companion_window(companion_screen="0")
        asked = []

        async def stream(provider, messages, *, system=None):
            asked.append(1)
            yield "x"

        with patch.object(ChatProvider, "stream", stream):
            window.capturing = True
            self.assertEqual(window.companion.tick(), "busy")
            window.capturing = False
            self.store.set_preference("companion", "0")
            self.assertEqual(window.companion.tick(), "off")
            self.assertEqual(
                window.companion.tick(force=True), ""
            )  # "Try it now" works even when off
            until(lambda: window.companion.worker is None)
            self.store.set_preference("companion", "1")
            self.store.save_settings(
                Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "m"), "th", "dark"
            )
            window.profile = self.store.profile(Provider.OPENAI)
            self.store.set_preference("companion_online", "0")
            self.assertEqual(window.companion.tick(), "online not allowed")
        self.assertEqual(len(asked), 1)

    def test_the_timer_follows_the_settings_and_varies_around_the_interval(self):
        window = self.companion_window(companion_seconds="120")
        timer = window.companion.timer
        self.assertTrue(timer.isActive())
        self.assertGreaterEqual(timer.interval(), 120 * 850)
        self.assertLessEqual(timer.interval(), 120 * 1150)
        self.store.set_preference("companion", "0")
        window.companion.configure()
        self.assertFalse(timer.isActive())
        self.store.set_preference("companion", "1")
        self.store.set_preference("companion_seconds", "60")
        window.companion.configure()
        self.assertTrue(timer.isActive())
        self.assertLessEqual(timer.interval(), 60 * 1150)

    def test_a_remark_is_read_aloud_only_when_both_switches_allow_it(self):
        window = self.companion_window(companion_voice="1", voice_tts="1")
        said = []
        with patch.object(window.voice, "start", lambda armed, reply=None: said.append(reply)):
            window.say_remark("สวัสดีค่ะ")
            self.store.set_preference("voice_tts", "0")
            window.say_remark("เงียบนะคะ")
            self.store.set_preference("voice_tts", "1")
            self.store.set_preference("companion_voice", "0")
            window.say_remark("ไม่พูดนะคะ")
        self.assertEqual(len(said), 1)
        self.assertEqual(said[0]["text"], "สวัสดีค่ะ")
        self.assertEqual(
            len(self.store.messages(window.conversation)), 3
        )  # Always kept in the chat

    def test_an_island_draft_is_not_interrupted_by_a_remark(self):
        window = self.companion_window()
        window.island.entry.setText("กำลังพิมพ์อยู่")
        window.island.expanded = True
        window.say_remark("ขอแทรกนิดนึงค่ะ")
        self.assertEqual(window.island.entry.text(), "กำลังพิมพ์อยู่")
        self.assertNotIn("แทรก", window.island.reply.toPlainText())
        self.assertEqual(len(self.store.messages(window.conversation)), 1)

    def test_the_reply_to_a_remark_has_the_remark_as_context_and_a_valid_turn_order(self):
        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()
        window.say_remark("วันนี้เหนื่อยไหมคะ")
        sent = []

        async def stream(provider, messages, *, system=None):
            sent.append([(t["role"], t["content"]) for t in provider._turns(messages)])
            yield "ขอบคุณค่ะ"

        with patch.object(ChatProvider, "stream", stream):
            window.input.setPlainText("เหนื่อยนิดหน่อย")
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
        roles = [r for r, _ in sent[0]]
        self.assertEqual(roles[0], "user")
        self.assertEqual(roles, ["user", "assistant", "user"])
        self.assertEqual(sent[0][1][1], "วันนี้เหนื่อยไหมคะ")

    def test_the_settings_keep_the_companion_choices_and_convert_between_seconds_and_minutes(self):
        self.chat_model()
        window = self.window()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        self.assertFalse(dialog.companion_on.isChecked())  # Off until the user asks
        self.assertEqual(
            (dialog.companion_number.value(), dialog.companion_unit.currentData()), (5, "minutes")
        )
        dialog.companion_unit.setCurrentIndex(dialog.companion_unit.findData("seconds"))
        self.assertEqual(dialog.companion_number.value(), 300)
        dialog.companion_number.setValue(45)
        dialog.companion_on.setChecked(True)
        dialog.companion_screen.setChecked(False)
        dialog.companion_online.setChecked(False)
        dialog.save_now()
        self.assertEqual(self.store.preference("companion"), "1")
        self.assertEqual(self.store.preference("companion_seconds"), "45")
        self.assertEqual(self.store.preference("companion_screen"), "0")
        self.assertEqual(self.store.preference("companion_online"), "0")
        again = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        self.assertEqual(
            (again.companion_number.value(), again.companion_unit.currentData()), (45, "seconds")
        )
        again.companion_unit.setCurrentIndex(again.companion_unit.findData("minutes"))
        self.assertEqual(again.companion_number.value(), 1)  # 45 seconds is nearest to a minute
        again.companion_number.setValue(2)
        again.save_now()
        self.assertEqual(self.store.preference("companion_seconds"), "120")
        with patch.object(window.companion, "tick", return_value="busy") as tick:
            again.try_companion()
            tick.assert_called_once_with(force=True)
        self.assertIn("busy", window.status.text())

    def learning_model(self, learned, replies=None):
        """A model that answers chat normally and, when asked to pick memories, returns `learned`."""
        import json

        from fairy import memory as remembered_module
        from fairy.providers import ChatProvider

        calls = []

        async def stream(provider, messages, *, system=None):
            if system == remembered_module.LEARN_SYSTEM:
                calls.append(("learn", provider.kind, messages[-1].content))
                yield json.dumps({"memories": learned}, ensure_ascii=False)
            else:
                calls.append(("chat", provider.kind, messages[-1].content))
                yield (replies or ["ส้มตำอร่อยเลยค่ะ"]).pop(0)

        patcher = patch.object(ChatProvider, "stream", stream)
        patcher.start()
        self.addCleanup(patcher.stop)
        return calls

    def say_and_wait(self, window, text, *, learn=True):
        window.input.setPlainText(text)
        self.assertTrue(window.send())
        until(lambda: window.worker is None)
        if learn:
            window.learn_after = 0.0  # As after a pause in the chat
            with patch("fairy.companion.full_screen_app", return_value=False):
                window.learn_waiting()
            until(lambda: window.learning is None)

    def test_fairy_learns_from_the_chat_tells_the_user_and_the_user_can_take_it_back(self):
        self.chat_model()
        window = self.window()
        calls = self.learning_model(
            [
                {"text": "ชอบกินส้มตำปูปลาร้า", "category": "likes", "importance": 4},
                {"text": "ป่วยเป็นโรคภูมิแพ้", "category": "health"},  # Never learned on its own
            ]
        )
        self.say_and_wait(window, "ฉันชอบกินส้มตำปูปลาร้ามากเลย")
        self.assertEqual([c[0] for c in calls], ["chat", "learn"])
        self.assertEqual(calls[1][1], "memory")  # Counted under its own usage kind
        self.assertIn("ฉันชอบกินส้มตำปูปลาร้ามากเลย", calls[1][2])
        self.assertIn("ส้มตำอร่อยเลยค่ะ", calls[1][2])  # The reply is only context
        (kept,) = self.store.memory_items()
        self.assertEqual(
            (kept.text, kept.category, kept.importance, kept.source),
            ("ชอบกินส้มตำปูปลาร้า", "likes", 4, "auto"),
        )
        # Told on the island and under the reply, with a way to take it back.
        self.assertIn("ชอบกินส้มตำปูปลาร้า", window.island.notice)
        bar = window.last_reply.memory_bar
        notes = [w.text() for w in bar.findChildren(QLabel)]
        self.assertTrue(any("จำไว้แล้ว" in n and "ส้มตำ" in n for n in notes))
        undo = next(b for b in bar.findChildren(QPushButton) if b.text() == window.t("memory_undo"))
        undo.click()
        self.assertEqual(self.store.memory_items(), [])
        self.assertEqual(len(window.memory_page.rows_box.parentWidget().findChildren(MemoryRow)), 0)

    def test_nothing_is_learned_from_questions_when_switched_off_or_from_commands(self):
        self.chat_model()
        window = self.window()
        calls = self.learning_model(
            [{"text": "ชอบกาแฟดำ", "category": "likes"}], replies=["ก", "ข", "ค", "ง"]
        )
        self.say_and_wait(window, "ช่วยอธิบาย API ให้หน่อย")  # Not about the user
        self.store.set_preference("memory_auto", "0")
        self.say_and_wait(window, "ฉันชอบดื่มกาแฟดำทุกเช้า")  # Switched off
        self.store.set_preference("memory_auto", "1")
        self.store.set_preference("memory_on", "0")
        self.say_and_wait(window, "ผมทำงานเป็นนักพัฒนาซอฟต์แวร์")  # Memory off altogether
        self.store.set_preference("memory_on", "1")
        self.say_and_wait(
            window, "จำไว้ว่าฉันชอบชาเขียว", learn=False
        )  # A command, answered by Fairy itself
        self.assertEqual({c[0] for c in calls}, {"chat"})
        self.assertEqual([m.text for m in self.store.memory_items()], ["ฉันชอบชาเขียว"])
        self.assertEqual(self.store.memory_items()[0].source, "chat")

    def test_what_is_already_known_is_not_remembered_again_and_is_shown_to_a_local_model(self):
        self.chat_model()
        self.store.add_memory("ชอบกินส้มตำปูปลาร้า", "user")
        window = self.window()
        calls = self.learning_model([{"text": "ชอบกินส้มตำปูปลาร้ามาก", "category": "likes"}])
        self.say_and_wait(window, "ฉันชอบกินส้มตำปูปลาร้ามากเลย")
        self.assertIn("- ชอบกินส้มตำปูปลาร้า", calls[1][2])  # So the model can skip it
        self.assertEqual(len(self.store.memory_items()), 1)
        self.assertEqual(window.island.notice, "")

    def test_an_online_model_is_not_shown_the_memories_unless_that_is_allowed(self):
        online = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "m")
        self.store.save_settings(online, "th", "dark")
        key = patch.object(self.vault, "read", return_value="test-key")
        key.start()
        self.addCleanup(key.stop)
        self.store.add_memory("ชอบกาแฟดำ", "user")
        window = self.window()
        window.cloud_consents.add((None, online.endpoint))
        calls = self.learning_model([])
        with patch.object(window, "confirm", return_value=True):
            self.say_and_wait(window, "ฉันชอบดื่มชาเย็นตอนบ่าย")
        learn = next(c for c in calls if c[0] == "learn")
        self.assertNotIn("Already known", learn[2])
        self.assertIn("ฉันชอบดื่มชาเย็นตอนบ่าย", learn[2])

    def test_memories_are_brought_forward_for_the_situation_and_counted_when_it_has_to_choose(self):
        self.chat_model()
        for number in range(40):
            self.store.add_memory(
                f"เรื่องทั่วไปหมายเลข {number} ที่ยาวพอสมควรสำหรับทดสอบ", "user", "other", 1
            )
        self.store.add_memory("เขียนโค้ดด้วย Python เป็นหลัก", "user", "tech", 3)
        window = self.window()
        profile = Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny")
        text = window.memory_context("ช่วยดูบั๊กในโปรแกรมให้หน่อย", profile)
        self.assertIn("เขียนโค้ดด้วย Python", text)
        used = {m.text: m.uses for m in self.store.memory_items()}
        self.assertEqual(used["เขียนโค้ดด้วย Python เป็นหลัก"], 1)
        # With few memories they all fit: nothing is chosen, so nothing is counted.
        self.store.clear_memories()
        self.store.add_memory("ชอบกาแฟ", "user")
        window.memory_context("อะไรก็ได้", profile)
        self.assertEqual(self.store.memory_items()[0].uses, 0)

    def test_the_memory_page_has_categories_a_brain_and_the_learning_switch(self):
        self.chat_model()
        for text in ("ชอบกินส้มตำ", "ชอบฟังเพลงร็อก", "มีแมวชื่อมะลิ", "กำลังทำโปรเจกต์ Fairy"):
            self.store.add_memory(text, "auto")
        window = self.window()
        page = window.memory_page
        page.refresh()
        self.assertEqual(len(page.brain.items), 4)
        self.assertEqual(page.chips["likes"].text(), "ความชอบ 2")
        self.assertTrue(page.chips["likes"].isVisibleTo(page))
        self.assertFalse(page.chips["health"].isVisibleTo(page))  # No memory there
        self.assertEqual(len(page.findChildren(MemoryRow)), 4)
        page.chips["likes"].click()  # Only that category, in the list and in the brain
        self.assertEqual(page.filter, {"likes"})
        self.assertEqual(len(page.findChildren(MemoryRow)), 2)
        self.assertEqual(page.brain.only, {"likes"})
        page.chips["likes"].click()
        self.assertEqual(len(page.findChildren(MemoryRow)), 4)
        # Choosing a point says what it is and how it connects.
        target = next(m for m in page.brain.items if "โปรเจกต์" in m.text)
        page.brain.select(target.id)
        self.assertFalse(page.pick.isHidden())
        self.assertEqual(page.pick_text.text(), target.text)
        self.assertIn("โปรเจกต์", page.pick_meta.text())
        page.brain.select(0)
        self.assertTrue(page.pick.isHidden())
        # Changing a category in the list is kept.
        row = next(r for r in page.findChildren(MemoryRow) if r.text == "ชอบกินส้มตำ")
        row.kind.setCurrentIndex(row.kind.findData("habits"))
        self.assertEqual(
            next(m for m in self.store.memory_items() if m.text == "ชอบกินส้มตำ").category, "habits"
        )
        self.assertEqual(page.chips["habits"].text(), "นิสัยและกิจวัตร 1")
        # The learning switch is saved.
        self.assertTrue(page.auto.isChecked())
        page.auto.setChecked(False)
        self.assertEqual(self.store.preference("memory_auto"), "0")

    def deck_world(self, *, plan=None, revise=None):
        """A model that answers each part of making a presentation, a stand-in for the research, and a data folder."""
        import json

        from fairy import deck_agent, deck_store
        from fairy.deck_sources import Evidence, Reference
        from fairy.providers import ChatProvider

        calls = []
        plan = plan or {
            "title": "การออมเงิน",
            "subtitle": "เริ่มวันนี้",
            "slides": [
                {"layout": "bullets", "title": "ทำไมต้องออม", "goal": "เหตุผล"},
                {"layout": "steps", "title": "วิธีเริ่ม", "goal": "ขั้นตอน"},
            ],
        }
        slides = {
            1: {
                "title": "ทำไมต้องออม",
                "bullets": ["มีเงินสำรองยามฉุกเฉิน", "ลดความเครียด"],
                "notes": "เล่า",
                "sources": [1],
            },
            2: {
                "title": "วิธีเริ่ม",
                "steps": [
                    {"title": "ตั้งเป้า", "text": "กำหนดจำนวน"},
                    {"title": "หักก่อนใช้", "text": "ออมทันที"},
                ],
            },
        }

        async def stream(provider, messages, *, system=None):
            calls.append((system or "", messages[-1].content))
            if system == deck_agent.QUERIES_SYSTEM:
                reply = {"queries": ["การออมเงิน"]}
            elif system == deck_agent.PLAN_SYSTEM:
                reply = plan
            elif system == deck_agent.REVISE_SYSTEM:
                reply = revise or "ไม่ใช่ JSON"
            else:
                reply = slides[int(messages[-1].content.split("Slide ")[1].split(" ")[0])]
            yield reply if isinstance(reply, str) else json.dumps(reply, ensure_ascii=False)

        async def gather(topic, queries, research, notify, **options):
            notify("deck_research", "")
            return Evidence(
                [
                    Reference(
                        "การออม — Wikipedia",
                        "https://th.wikipedia.org/wiki/x",
                        "การออมคือการเก็บเงินส่วนหนึ่งไว้ใช้ในอนาคต",
                        "CC BY-SA 4.0",
                        "wikipedia",
                    )
                ]
            )

        folder = Path(self.folder.name) / "decks"
        for patcher in (
            patch.object(ChatProvider, "stream", stream),
            patch.object(deck_agent, "gather", gather),
            patch.object(deck_store, "root", lambda: folder),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        return calls

    def wait_for_deck(self, window, count=1):
        until(
            lambda: (
                window.deck_worker is None
                and window.worker is None
                and window.conversation is not None
                and sum(m.role == "assistant" for m in self.store.messages(window.conversation))
                >= count
            ),
            timeout=60,
        )

    def test_a_presentation_request_makes_a_file_shows_every_slide_and_offers_open_and_save(self):
        from PySide6.QtWidgets import QFileDialog

        from fairy import deck_store
        from fairy.widgets import RenderedMessage

        self.chat_model()
        self.store.set_preference("web_consent", "1")
        calls = self.deck_world()
        window = self.window()
        window.input.setPlainText("ทำสไลด์เรื่องการออมเงิน 4 หน้า สไตล์ทางการ")
        self.assertTrue(window.send() is not False)
        self.assertIsNotNone(window.deck_worker)  # Working in the background
        self.assertTrue(window.stop.isVisible())  # And it can be stopped
        self.wait_for_deck(window)
        stored = self.store.messages(window.conversation)
        self.assertEqual(stored[0].content, "ทำสไลด์เรื่องการออมเงิน 4 หน้า สไตล์ทางการ")
        reply = stored[-1].content
        found = window.DECK_BLOCK.search(reply)
        self.assertIsNotNone(found)
        deck_id = found.group(1)
        self.assertIn("ธีม ทางการ", reply)
        self.assertNotIn("ยังไม่ได้ระบุแนว", reply)  # The user named a style
        self.assertIn(f"fairy-deck:open:{deck_id}", reply)
        self.assertTrue(deck_store.pptx_path(deck_id).is_file())
        self.assertEqual(
            sum(1 for system, _ in calls if "ONE slide" in system), 4
        )  # Two slides, each asked for again because it was thin
        view = [v for v in window.findChildren(RenderedMessage) if v.drawings][-1]
        self.assertIn("งานนำเสนอ", view.drawings[0])  # The picture of all slides is in the chat
        self.assertEqual(window.last_deck_id(), deck_id)
        self.assertFalse(window.capturing)
        # The links.
        opened = []
        with patch(
            "fairy.window.QDesktopServices.openUrl",
            lambda url: opened.append(url.toLocalFile()) or True,
        ):
            window.deck_action(f"fairy-deck:open:{deck_id}")
            window.deck_action(f"fairy-deck:folder:{deck_id}")
        self.assertEqual(Path(opened[0]), deck_store.pptx_path(deck_id))
        self.assertEqual(Path(opened[1]), deck_store.pptx_path(deck_id).parent)
        target = Path(self.folder.name) / "mine" / "การออมเงิน"
        target.parent.mkdir()
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(target), "")):
            window.deck_action(f"fairy-deck:save:{deck_id}")
        self.assertTrue(target.with_suffix(".pptx").is_file())  # Saved only where the user chose
        self.assertEqual(self.store.preference("deck_folder"), str(target.parent))
        self.assertIn(".pptx", window.status.text())
        with patch.object(QFileDialog, "getSaveFileName", return_value=("", "")):
            before = list(target.parent.iterdir())
            window.deck_action(f"fairy-deck:save:{deck_id}")
        self.assertEqual(list(target.parent.iterdir()), before)  # Cancelled: nothing is written
        for bad in (
            "fairy-deck:open:../x",
            "fairy-deck:open:nope",
            "fairy-deck:bogus:" + deck_id,
            "http://x",
        ):
            window.deck_action(bad)  # Never raises, never opens anything else

    def test_a_default_style_is_mentioned_and_a_change_of_theme_is_made_without_asking_the_model(
        self,
    ):
        self.chat_model()
        calls = self.deck_world()
        window = self.window()
        self.store.set_preference("deck_theme", "forest")
        window.input.setPlainText("ทำสไลด์เรื่องการออมเงิน")
        window.send()
        self.wait_for_deck(window)
        first = self.store.messages(window.conversation)[-1].content
        self.assertIn("ยังไม่ได้ระบุแนว", first)
        self.assertIn("ฟอเรสต์", first)
        asked = len(calls)
        window.input.setPlainText("เปลี่ยนธีมเป็นแนวมินิมอล")
        window.send()
        self.wait_for_deck(window, 2)
        second = self.store.messages(window.conversation)[-1].content
        self.assertIn("โมโน", second)
        self.assertEqual(len(calls), asked)  # A new theme needs no model
        self.assertNotEqual(window.last_deck_id(), window.DECK_BLOCK.search(first).group(1))

    def test_a_change_the_model_must_make_is_applied_to_the_latest_presentation(self):
        import json

        from fairy import deck_model, deck_store
        from fairy.providers import ChatProvider

        self.chat_model()
        self.deck_world()
        window = self.window()
        window.input.setPlainText("ทำสไลด์เรื่องการออมเงิน สไตล์ทางการ")
        window.send()
        self.wait_for_deck(window)
        deck = deck_store.load(window.last_deck_id())
        edited = deck_model.to_json(deck)
        edited["slides"].insert(
            2, {"layout": "bullets", "title": "สรุปท้ายเรื่อง", "bullets": ["เริ่มวันนี้"]}
        )

        async def stream(provider, messages, *, system=None):
            yield json.dumps(edited, ensure_ascii=False)

        with patch.object(ChatProvider, "stream", stream):  # Now the model returns the edited deck
            window.input.setPlainText("เพิ่มสไลด์สรุปท้ายเรื่อง")
            window.send()
            self.wait_for_deck(window, 2)
        newest = deck_store.load(window.last_deck_id())
        self.assertIn("สรุปท้ายเรื่อง", [s.title for s in newest.slides])
        self.assertEqual(len(newest.slides), len(deck.slides) + 1)

    def test_without_a_topic_fairy_asks_and_the_answer_carries_on_with_the_same_request(self):
        self.chat_model()
        self.deck_world()
        window = self.window()
        window.input.setPlainText("ทำสไลด์ 4 หน้า สไตล์สนุก")
        window.send()
        until(lambda: window.worker is None and window.conversation is not None)
        until(lambda: self.store.messages(window.conversation)[-1].role == "assistant")
        asked = self.store.messages(window.conversation)[-1].content
        self.assertTrue(asked.startswith("ASK:"))
        self.assertEqual(window.deck_goal, "ทำสไลด์ 4 หน้า สไตล์สนุก")
        window.input.setPlainText("การออมเงิน")
        window.send()
        self.wait_for_deck(window, 2)
        reply = self.store.messages(window.conversation)[-1].content
        self.assertIsNotNone(window.DECK_BLOCK.search(reply))
        self.assertIn("แคนดี้", reply)  # The style from the first message was kept
        self.assertEqual(window.deck_goal, "")

    def test_an_online_model_needs_a_yes_before_a_presentation_goes_to_it(self):
        online = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "m")
        self.store.save_settings(online, "th", "dark")
        key = patch.object(self.vault, "read", return_value="test-key")
        key.start()
        self.addCleanup(key.stop)
        calls = self.deck_world()
        window = self.window()
        window.input.setPlainText("ทำสไลด์เรื่องการออมเงิน")
        with patch.object(window, "confirm", return_value=False) as confirm:
            window.send()
            QTest.qWait(300)
        self.assertEqual(confirm.call_args.args[0], window.t("deck_cloud_title"))
        self.assertEqual((calls, window.deck_worker), ([], None))
        with patch.object(window, "confirm", return_value=True):
            window.send()
            self.wait_for_deck(window)
        self.assertTrue(calls)

    def test_a_failed_presentation_says_so_and_leaves_the_chat_usable(self):
        self.chat_model()
        self.deck_world(plan="ไม่ใช่ JSON เลย")
        window = self.window()
        window.input.setPlainText("ทำสไลด์เรื่องการออมเงิน")
        window.send()
        self.wait_for_deck(window)
        self.assertEqual(
            self.store.messages(window.conversation)[-1].content, window.t("deck_failed")
        )
        self.assertFalse(window.capturing)
        self.assertIsNone(window.deck_worker)

    def test_the_presentation_settings_are_saved(self):
        self.chat_model()
        window = self.window()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        self.assertEqual(
            (
                dialog.deck_theme.currentData(),
                dialog.deck_slides.value(),
                dialog.deck_pictures.isChecked(),
            ),
            ("clean", 8, True),
        )
        dialog.deck_theme.setCurrentIndex(dialog.deck_theme.findData("sunset"))
        dialog.deck_slides.setValue(12)
        dialog.deck_pictures.setChecked(False)
        dialog.save_now()
        self.assertEqual(
            (
                self.store.preference("deck_theme"),
                self.store.preference("deck_slides"),
                self.store.preference("deck_pictures"),
            ),
            ("sunset", "12", "0"),
        )

    def chat_model(self):
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )

    def test_a_big_file_is_summarised_in_pieces_and_the_answer_comes_from_the_notes(self):
        from fairy import summarize
        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()
        big = Path(self.files(big__log="x")[0])
        big.write_text("\n".join(f"2026-11-22 บรรทัด {i}" for i in range(20000)), encoding="utf-8")
        window.add_attachments([str(big)])
        self.assertTrue(window.attachments[0].deferred)
        asked, progress = [], []

        async def fake_stream(self, messages, *, system=None):
            if system == summarize.MAP_SYSTEM:
                yield "- พบข้อมูลบันทึก"
            else:
                asked.append(messages[-1].content)
                yield "สรุป: มีบันทึกจำนวนมาก"

        window.input.setPlainText("ไฟล์นี้เกี่ยวกับอะไร")
        with (
            patch.object(ChatProvider, "stream", fake_stream),
            patch.object(window.island, "set_progress", side_effect=lambda *a: progress.append(a)),
            patch(
                "fairy.worker.ChatWorker.gather_evidence", side_effect=AssertionError("no search")
            ),
        ):
            self.assertTrue(window.send())
            until(lambda: window.worker is None, timeout=30)
        self.assertEqual(len(asked), 1)
        self.assertIn("ไฟล์นี้เกี่ยวกับอะไร", asked[0])
        self.assertIn("- พบข้อมูลบันทึก", asked[0])
        self.assertIn("big.log: อ่าน 12/12 ส่วน", asked[0])
        self.assertIn("only part of the file", asked[0])
        self.assertEqual(progress[0], ("big.log", 0, 12))
        self.assertEqual(progress[-1], ("big.log", 12, 12))
        messages = self.store.messages(window.conversation)
        self.assertIn("big.log ·", messages[-2].content)  # The question and a marker, not the file
        self.assertNotIn("บรรทัด 1000", messages[-2].content)
        self.assertEqual(messages[-1].content, "สรุป: มีบันทึกจำนวนมาก")
        self.assertEqual(window.attachments, [])

    def test_with_no_question_typed_the_default_is_to_summarise(self):
        from fairy import summarize
        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()
        path = Path(self.files(notes__md="x")[0])
        path.write_text("หัวข้อ\n" + "เนื้อหา " * 6000, encoding="utf-8")
        window.add_attachments([str(path)])
        asked = []

        async def fake_stream(self, messages, *, system=None):
            if system != summarize.MAP_SYSTEM:
                asked.append(messages[-1].content)
            yield "โน้ต"

        with patch.object(ChatProvider, "stream", fake_stream):
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
        self.assertTrue(asked[0].startswith(window.t("doc_default_question")))

    def test_pictures_go_to_the_model_and_a_model_that_cannot_see_them_is_told_so(self):
        from PySide6.QtGui import QColor, QImage

        from fairy.core import Failure, FairyError
        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()
        picture = Path(self.files(pic__txt="x")[0]).with_suffix(".png")
        image = QImage(2400, 1200, QImage.Format.Format_RGB32)
        image.fill(QColor("#cc3333"))
        image.save(str(picture), "PNG")
        window.add_attachments([str(picture)])
        self.assertEqual(window.attachments[0].kind, "image")
        seen = []

        async def sighted(self, messages, *, system=None):
            seen.append(len(messages[-1].images))
            yield "เห็นภาพสีแดง"

        window.input.setPlainText("ในรูปมีอะไร")
        with patch.object(ChatProvider, "stream", sighted):
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
        self.assertEqual(seen, [1])
        self.assertEqual(self.store.messages(window.conversation)[-1].content, "เห็นภาพสีแดง")
        window.add_attachments([str(picture)])
        calls = []

        async def blind(self, messages, *, system=None):
            calls.append(len(messages[-1].images))
            if messages[-1].images:
                raise FairyError(Failure.UNAVAILABLE)
            yield "ตอบโดยไม่เห็นรูป"
            return

        window.input.setPlainText("ดูรูปนี้")
        with patch.object(ChatProvider, "stream", blind):
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
        self.assertEqual(calls, [1, 0])
        answer = self.store.messages(window.conversation)[-1].content
        self.assertTrue(answer.startswith(window.t("doc_blind")))
        self.assertTrue(answer.endswith("ตอบโดยไม่เห็นรูป"))

    def test_an_unreadable_document_is_explained_without_asking_the_model(self):
        import sys

        from fairy.providers import ChatProvider

        self.chat_model()
        window = self.window()
        pdf = Path(self.files(paper__txt="x")[0]).with_suffix(".pdf")
        pdf.write_bytes(b"%PDF-1.4\n%%EOF")
        window.add_attachments([str(pdf)])
        calls = []

        async def fake_stream(self, messages, *, system=None):
            calls.append(system)
            yield "no"

        with (
            patch.object(ChatProvider, "stream", fake_stream),
            patch.dict(sys.modules, {"pypdf": None}),
        ):
            self.assertTrue(window.send())
            until(lambda: window.worker is None)
        self.assertEqual(calls, [])
        answer = self.store.messages(window.conversation)[-1].content
        self.assertEqual(answer, window.t("doc_no_pdf_reader", name="paper.pdf"))

    def test_the_message_box_takes_dropped_files_instead_of_their_paths(self):
        window = self.window()
        got = []
        window.input.files_dropped.connect(got.append)
        paths = self.files(notes__txt="x")
        window.input.insertFromMimeData(self.mime(paths))
        self.assertEqual([[str(Path(p)) for p in group] for group in got], [paths])
        self.assertEqual(window.input.toPlainText(), "")

    def test_the_island_stretches_for_a_file_and_confirms_the_drop(self):
        window = self.window()
        island = window.island
        island.entry.clearFocus()
        paths = self.files(notes__txt="x")
        self.assertEqual(island.drop.target, 0.0)
        self.drag("enter", island, paths)
        self.assertEqual(island.drop.target, 1.0)
        self.assertTrue(island.drop_over)
        until(lambda: island.drop.value > 0.9)
        until(lambda: island.width() > 300)
        self.assertFalse(island.summary.isVisible())
        island.dragLeaveEvent(None)
        self.assertEqual(island.drop.target, 0.0)
        until(lambda: island.width() <= 90)
        self.drag("enter", island, paths)
        self.drag("drop", island, paths)
        self.assertEqual(island.drop.target, 0.0)
        self.assertEqual([item.name for item in window.attachments], ["notes.txt"])
        self.assertEqual(island.notice, window.t("attached_one", name="notes.txt"))
        self.assertEqual(island.summary.text(), island.notice)
        self.assertEqual(island.ripple.state().name, "Running")
        island.clear_notice()
        self.assertNotEqual(island.summary.text(), window.t("attached_one", name="notes.txt"))

    def test_the_island_explains_a_refused_file_and_ignores_other_drags(self):
        from PySide6.QtCore import QMimeData

        window = self.window()
        island = window.island
        with patch.object(island.eye, "react") as react:
            self.drag("drop", island, self.files(clip__exe=b"\x00\x00"))
            react.assert_called_with("error")
        self.assertEqual(island.notice, window.t("attach_unsupported", name="clip.exe"))
        self.assertEqual(window.attachments, [])
        text_only = QMimeData()
        text_only.setText("hello")
        self.mimes = [*getattr(self, "mimes", []), text_only]
        self.assertEqual(island.dropped_files(text_only), [])

    def test_the_island_grows_a_row_for_attached_files_and_chips_remove_them(self):
        window = self.window()
        island = window.island
        island.expand(True)
        until(lambda: island.phase == 1)
        before = island.height()
        window.add_attachments(self.files(a__txt="x", secrets__txt="y"))
        # Collapsed, the files are a clip with a count in the entry row and take no extra row.
        self.assertTrue(island.files_button.isVisibleTo(island))
        self.assertEqual(island.files_button.text(), "2")
        self.assertIn("a.txt", island.files_button.toolTip())
        self.assertFalse(island.file_bar.isVisibleTo(island))
        until(lambda: not island.motion.isActive())
        self.assertAlmostEqual(island.height(), before, delta=2)
        island.files_button.click()
        until(lambda: island.height() > before + 20)
        chips = [
            island.file_bar.layout().itemAt(i).widget()
            for i in range(island.file_bar.layout().count())
            if island.file_bar.layout().itemAt(i).widget()
        ]
        self.assertEqual(len(chips), 2)
        self.assertTrue(chips[1].property("warn"))
        chips[0].click()
        self.assertEqual([item.name for item in window.attachments], ["secrets.txt"])
        window.remove_attachment(0)
        until(lambda: island.height() <= before + 2)
        self.assertFalse(island.file_bar.isVisible())
        self.assertFalse(island.files_button.isVisibleTo(island))
        self.assertFalse(island.files_shown)

    def test_an_island_near_a_held_and_moved_pointer_opens_early_and_relaxes(self):
        from PySide6.QtCore import QPoint

        window = self.window()
        island = window.island
        spot = island.geometry().center() + QPoint(100, 90)
        down = {"held": True}
        with (
            patch(
                "fairy.island.ctypes.windll.user32.GetAsyncKeyState",
                side_effect=lambda key: 0x8000 if down["held"] else 0,
            ),
            patch("fairy.island.QCursor.pos") as pointer,
        ):
            pointer.return_value = spot
            island.poll_magnet()  # Remembers where the press began
            self.assertFalse(island.drop_hint)
            pointer.return_value = spot + QPoint(60, 0)
            island.drop_clock.start()
            island.press_origin = (spot, -1000)
            island.poll_magnet()
            self.assertTrue(island.drop_hint)
            self.assertEqual(island.drop.target, 0.55)
            pointer.return_value = QPoint(-2000, -2000)
            island.poll_magnet()
            self.assertFalse(island.drop_hint)
            pointer.return_value = spot + QPoint(60, 0)
            island.poll_magnet()
            self.assertTrue(island.drop_hint)
            down["held"] = False
            island.poll_magnet()
            self.assertFalse(island.drop_hint)
            self.assertEqual(island.drop.target, 0.0)
            # A plain click near the island, with no movement, never opens it.
            down["held"] = True
            pointer.return_value = spot
            island.poll_magnet()
            island.poll_magnet()
            self.assertFalse(island.drop_hint)
        self.store.set_preference("island_magnet", "0")
        with patch("fairy.island.ctypes.windll.user32.GetAsyncKeyState") as keys:
            island.poll_magnet()
            keys.assert_not_called()

    def test_free_form_screen_request_goes_to_the_agent_not_to_chat(self):
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        window = self.window()
        window.select_input_mode(True)
        window.status.clear()
        prompt = "กดเปิดช่อง Mister Beat ใน YouTube"
        with (
            patch(
                "fairy.worker.run_agent",
                new=AsyncMock(return_value=("desktop_agent_done", "เปิดแล้ว")),
            ) as run,
            patch("fairy.providers.ChatProvider.stream") as chat,
        ):
            # Without the control permission the request is refused, never answered by the model.
            self.assertFalse(window.send(quick_prompt=prompt))
            self.assertEqual(window.status.text(), window.t("desktop_disabled"))
            run.assert_not_called()
            self.store.set_preference("desktop_control", "1")
            self.assertTrue(window.send(quick_prompt=prompt))
            until(lambda: window.worker is None)
            chat.assert_not_called()
            self.assertEqual(run.await_args.args[0], prompt)
        self.assertEqual(self.store.messages(window.conversation)[-1].content, "เปิดแล้ว")
        # An online model needs a separate consent that says screen text leaves the PC.
        self.store.save_settings(
            Profile.checked(Provider.NVIDIA, "https://integrate.api.nvidia.com/v1", "big"),
            "th",
            "dark",
        )
        window = self.window()
        window.select_input_mode(True)
        with (
            patch.object(window, "confirm", return_value=False) as confirm,
            patch("fairy.worker.run_agent", new=AsyncMock()) as run,
            patch.object(window.credentials, "read", return_value="key"),
        ):
            self.assertFalse(window.send(quick_prompt=prompt))
            run.assert_not_called()
            self.assertEqual(confirm.call_args.args[0], window.t("agent_cloud_title"))

    def test_windows_command_requires_opt_in_and_runs_without_provider(self):
        window = self.window()
        window.select_input_mode(True)
        window.status.clear()
        with (
            patch("fairy.window.ChatProvider") as provider,
            patch.object(window, "confirm", side_effect=[False, True]) as confirm,
            patch(
                "fairy.worker.execute",
                new=AsyncMock(return_value=("desktop_opened_result", "Notepad")),
            ) as run,
        ):
            self.assertFalse(window.send(quick_prompt="เปิด Notepad"))
            self.assertEqual(window.status.text(), window.t("desktop_disabled"))
            run.assert_not_called()
            self.assertTrue(window.send(quick_prompt="ช่วยเปิดโปรแกรมโน้ตแพดให้หน่อยครับ"))
            until(lambda: window.worker is None)
            self.assertEqual(self.store.preference("desktop_launch"), "1")
            self.assertNotEqual(self.store.preference("desktop_control"), "1")
            self.assertFalse(window.send(quick_prompt="เปิด Notepad แล้วพิมพ์ทดสอบ"))
            self.assertTrue(window.send(quick_prompt="เปิด Notepad"))
            until(lambda: window.worker is None)
            self.assertEqual(run.await_count, 2)
            self.assertEqual(confirm.call_count, 2)
            provider.assert_not_called()
        answer = self.store.messages(window.conversation)[-1]
        self.assertIn("Notepad", answer.content)
        self.assertEqual(answer.status, "complete")

    def test_voice_website_shortcut_uses_launch_permission_and_respects_offline(self):
        self.store.set_preference("voice_auto", "1")
        self.store.set_preference("desktop_launch", "1")
        window = self.window()
        window.select_input_mode(True)
        self.assertFalse(window.profile.model)
        with (
            patch("fairy.desktop_control.os.startfile") as launch,
            patch("fairy.window.ChatProvider") as provider,
        ):
            window.voice.handle_event("begin", "")
            window.voice.handle_event("final", "เปิดยูทูป")
            until(lambda: window.worker is None)
            launch.assert_called_once_with("https://www.youtube.com/")
            provider.assert_not_called()
            self.store.set_preference("web_mode", "offline")
            self.assertFalse(window.send(quick_prompt="เปิดยูทูป"))
            self.assertEqual(window.status.text(), window.t("desktop_offline_browser"))
            launch.assert_called_once()

    @unittest.skipUnless(
        os.environ.get("FAIRY_LM_MODEL") and os.environ.get("FAIRY_VOICE_FIXTURES"),
        "Supply controlled PCM and a live local chat model",
    )
    def test_voice_wake_to_selected_chat_model(self):
        from fairy.voice_worker import Conversation

        profile = Profile.checked(
            Provider.LM_STUDIO,
            os.environ.get("FAIRY_LM_ENDPOINT", "http://127.0.0.1:1234/v1"),
            os.environ["FAIRY_LM_MODEL"],
        )
        self.store.save_settings(profile, "th", "dark")
        self.store.set_preference("voice_auto", "1")
        window = self.window()
        events = []

        def deliver(event, value=""):
            events.append(event)
            window.voice.handle_event(event, value)

        session = Conversation({"armed": True, "sensitivity": "normal"}, deliver)
        self.addCleanup(session.close)
        for clip in ("wake_en", "mixed"):
            path = Path(os.environ["FAIRY_VOICE_FIXTURES"]) / f"fairy_fixture_{clip}.pcm"
            data = path.read_bytes() + bytes(32000)
            for i in range(0, len(data) - 959, 960):
                session.feed(data[i : i + 960])
                session.tick()
        self.assertIn("wake", events)

        def decoded():
            session.tick()
            return "final" in events

        until(decoded, timeout=120)
        # Short, uncertain previews may be suppressed by the confidence gate.
        if "partial" in events:
            self.assertLess(events.index("partial"), events.index("final"))
        until(lambda: window.worker is None, timeout=180)
        prompt, answer = self.store.messages(window.conversation)
        self.assertIn("python", prompt.content.lower())
        self.assertIn("ช่วย", prompt.content)
        self.assertEqual(answer.status, "complete")
        self.assertTrue(answer.content.strip())
        self.assertTrue(window.island.reply.toPlainText().strip())

    @unittest.skipUnless(os.environ.get("FAIRY_LM_MODEL"), "Set FAIRY_LM_MODEL for live inference")
    def test_live_lm_studio_streams_and_reopens_chat(self):
        endpoint = os.environ.get("FAIRY_LM_ENDPOINT", "http://127.0.0.1:1234/v1")
        model = os.environ["FAIRY_LM_MODEL"]
        self.store.save_settings(Profile.checked(Provider.LM_STUDIO, endpoint, model), "th", "dark")
        window = self.window()
        window.open_settings(section="provider")
        dialog = window.settings_page
        QTest.qWait(30)
        QTest.mouseClick(dialog.discover, Qt.MouseButton.LeftButton)
        until(lambda: dialog.worker is None)
        self.assertGreaterEqual(dialog.model.findText(model), 0)
        dialog.back.click()
        window.input.setPlainText("กรุณาตอบด้วยคำภาษาไทยว่า สวัสดี เพียงคำเดียว")
        QTest.mouseClick(window.submit, Qt.MouseButton.LeftButton)
        until(lambda: window.worker is None, timeout=120)
        convo = window.conversation
        window.close()
        reopened = Storage(self.db)
        try:
            answer = reopened.messages(convo)[-1]
            self.assertEqual(answer.status, "complete", window.status.text())
            self.assertIn("สวัสดี", answer.content)
        finally:
            reopened.close()
