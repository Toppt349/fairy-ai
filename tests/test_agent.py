import asyncio
import base64
import tempfile
import unittest
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import AsyncMock, patch

from PySide6.QtWidgets import QApplication

from fairy import agent
from fairy.agent import Agent, parse_action, screen_state
from fairy.core import Failure, FairyError
from fairy.desktop_control import DesktopError
from fairy.storage import Storage

QApplication.instance() or QApplication([])  # Grid labels need Qt's font database

SNAPSHOT = """Visible Displays: 0:DISPLAY1 (0,0,1920,1080) primary

Focused Window:
Name                          Depth  Status     Width  Height  Handle
---------------------------  ------  -------  -------  ------  ------
Home - Google Chrome              5  Normal      1900    1000  120003

Opened Windows:
Name                          Depth  Status     Width  Height  Handle
---------------------------  ------  -------  -------  ------  ------
Home - Google Chrome              5  Normal      1900    1000  120003
Untitled - Notepad                9  Normal       900     620  120009

UI Tree:
    desktop
    ├── window "Home - Google Chrome"
    │   ├── (900,115) combo box "Search"  [action: select]  [value:"coffee"]
    │   ├── (1200,115) button "Search button"  [action: click]
    │   ├── (684,227) group "​"  [action: click]
    │   ├── (700,300) button "Delete history"  [action: click]
    │   ├── (700,340) edit "Password"  [action: type]
    └── window "Untitled - Notepad"
        └── (400,300) document "Text editor"  [focused]
"""


def content(text):
    return {"content": [{"type": "text", "text": text}], "isError": False}


class FakeDesktop:
    def __init__(self):
        self.calls = []
        self.tools = {}

    async def status(self, **kwargs):
        pass

    async def call(self, tool, **args):
        self.calls.append((tool, args))
        if tool == "Snapshot":
            return content(SNAPSHOT)
        return content("OK")

    def actions(self):
        return [call for call in self.calls if call[0] != "Snapshot"]


class FakeModel:
    """Replies with canned text, one reply per turn, and records what it was shown."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.seen = []

    async def stream(self, messages, *, system=None):
        self.seen.append(([m.content for m in messages], system))
        yield self.replies.pop(0)


def drive(model, desktop=None):
    desktop = desktop or FakeDesktop()

    @asynccontextmanager
    async def connect():
        yield desktop

    return desktop, asyncio.run(Agent("do it", model, lambda _: None, connect=connect).run())


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control, agent.MAX_STEPS)
        agent.SETTLE = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(self.restore)

    def restore(self):
        agent.SETTLE, agent.initial_control, agent.MAX_STEPS = self.saved

    def test_reads_json_from_any_model_style(self):
        self.assertEqual(parse_action('{"do":"click","id":2}'), {"do": "click", "id": 2})
        self.assertEqual(
            parse_action('Sure!\n```json\n{"do": "type", "text": "a}b", "id": 1,}\n```'),
            {"do": "type", "text": "a}b", "id": 1},
        )
        self.assertEqual(parse_action('{"x":1} then {"do":"wait"}'), {"do": "wait"})
        self.assertIsNone(parse_action("I will click the button"))
        self.assertIsNone(parse_action('{"do": 3}'))

    def test_screen_state_numbers_only_front_window_elements(self):
        front, others, elements = screen_state(SNAPSHOT)
        self.assertEqual(front, "Home - Google Chrome")
        self.assertEqual(others, ["Home - Google Chrome", "Untitled - Notepad"])
        self.assertEqual(
            [(e.role, e.name, e.x, e.y) for e in elements][:2],
            [("combo box", "Search", 900, 115), ("button", "Search button", 1200, 115)],
        )
        self.assertNotIn("Text editor", [e.name for e in elements])
        self.assertEqual(elements[0].note, "coffee")

    def test_runs_checked_steps_and_reports_only_what_was_done(self):
        model = FakeModel(
            '{"do":"click","id":2}',
            '```json\n{"do":"type","id":1,"text":"lofi","enter":true}\n```',
            '{"do":"done","say":"ค้นหา lofi แล้ว"}',
        )
        desktop, (key, text) = drive(model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertIn("ค้นหา lofi แล้ว", text)
        self.assertIn("Home - Google Chrome", text)
        self.assertIn("คลิก “Search button”", text)
        self.assertIn("พิมพ์ “lofi”", text)
        self.assertEqual(
            desktop.actions(),
            [
                ("Click", {"loc": [1200, 115], "clicks": 1}),
                ("Type", {"text": "lofi", "loc": [900, 115], "press_enter": True}),
            ],
        )
        # Each turn sees a fresh screen; older screens are dropped from the history.
        last_turn, system = model.seen[-1]
        self.assertEqual(sum("Window in front:" in turn for turn in last_turn), 1)
        self.assertIn("ONE JSON", system)

    def test_changed_page_is_ready_on_the_first_snapshot(self):
        desktop = FakeDesktop()
        runner = Agent("do it", FakeModel(), lambda _: None)
        sleep = AsyncMock()
        with patch.object(agent.asyncio, "sleep", sleep):
            _, front, _, _ = asyncio.run(
                runner.observe_ready(desktop, ("previous window", frozenset()), grace=30.0)
            )
        self.assertEqual(front, "Home - Google Chrome")
        self.assertEqual(len(desktop.calls), 1)
        sleep.assert_not_awaited()

    def test_loading_title_and_thai_status_are_distinct_from_an_ordinary_button(self):
        for front, role, name, expected in (
            ("Loading… - Google Chrome", "button", "Search", True),
            ("Home - Google Chrome", "แถบสถานะ", "กำลังโหลดข้อมูล…", True),
            ("Home - Google Chrome", "button", "Loading", False),
        ):
            with self.subTest(front=front, role=role, name=name):
                self.assertEqual(
                    agent.page_loading(front, [agent.Element(100, 100, role, name)]), expected
                )

    def test_screen_verification_can_be_cancelled_during_the_wait(self):
        desktop = FakeDesktop()
        front, _, elements = screen_state(SNAPSHOT)

        async def cancel_while_waiting():
            verifying = asyncio.Event()

            def notify(status):
                if status == "desktop_verifying":
                    verifying.set()

            runner = Agent("do it", FakeModel(), notify)
            task = asyncio.create_task(
                runner.observe_ready(desktop, agent.page_state(front, elements), grace=30.0)
            )
            await asyncio.wait_for(verifying.wait(), timeout=1.0)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task

        asyncio.run(cancel_while_waiting())
        self.assertEqual(len(desktop.calls), 1)

    def test_loading_page_is_hidden_from_the_model_until_it_is_ready(self):
        class LoadingDesktop(FakeDesktop):
            async def call(self, tool, **args):
                result = await super().call(tool, **args)
                if tool != "Snapshot" or not self.actions():
                    return result
                if len(self.calls) == 3:
                    return content(
                        SNAPSHOT.replace('button "Search button"', 'text "กำลังโหลดข้อมูล…"')
                    )
                return content(
                    SNAPSHOT.replace('button "Search button"', 'heading "Search results"')
                )

        model = FakeModel('{"do":"click","id":2}', '{"do":"done"}')
        with patch.object(agent.asyncio, "sleep", AsyncMock()):
            desktop, (key, _) = drive(model, LoadingDesktop())
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(len(desktop.actions()), 1)
        self.assertEqual(len(model.seen), 2)
        self.assertIn("Search results", model.seen[-1][0][-1])
        self.assertNotIn("กำลังโหลด", model.seen[-1][0][-1])

    def test_busy_marker_can_clear_without_changing_the_page(self):
        class BusyDesktop(FakeDesktop):
            async def call(self, tool, **args):
                result = await super().call(tool, **args)
                if len(self.calls) == 1:
                    return content(
                        SNAPSHOT.replace('[value:"coffee"]', '[value:"coffee"] [busy: true]')
                    )
                return result

        desktop = BusyDesktop()
        runner = Agent("do it", FakeModel(), lambda _: None)
        front, _, elements = screen_state(SNAPSHOT)
        sleep = AsyncMock()
        with patch.object(agent.asyncio, "sleep", sleep):
            snapshot, _, _, _ = asyncio.run(
                runner.observe_ready(desktop, agent.page_state(front, elements), grace=0.9)
            )
        self.assertEqual(snapshot, SNAPSHOT)
        self.assertEqual(len(desktop.calls), 2)
        sleep.assert_awaited_once()

    def test_persistent_loading_stops_before_the_model_can_send_another_input(self):
        class BusyDesktop(FakeDesktop):
            async def call(self, tool, **args):
                result = await super().call(tool, **args)
                if tool == "Snapshot" and self.actions():
                    return content(SNAPSHOT.replace('group "​"', 'group "​" [busy]'))
                return result

        model = FakeModel('{"do":"click","id":2}', '{"do":"click","id":2}')
        desktop = BusyDesktop()
        with patch.object(agent, "LOADING_TIMEOUT", 0), self.assertRaises(DesktopError) as error:
            drive(model, desktop)
        self.assertEqual(error.exception.reason, "desktop_agent_stuck")
        self.assertIn("หน้าจอยังโหลดอยู่", error.exception.value)
        self.assertEqual(len(desktop.actions()), 1)
        self.assertEqual(len(model.seen), 1)

    def test_stale_click_is_skipped_if_its_fresh_snapshot_shows_loading(self):
        class BusyDesktop(FakeDesktop):
            async def call(self, tool, **args):
                result = await super().call(tool, **args)
                if len(self.calls) == 2 and tool == "Snapshot":
                    return content(SNAPSHOT.replace('group "​"', 'status "Loading page…"'))
                return result

        model = FakeModel(
            '{"do":"click","id":2}', '{"do":"done","evidence":"Home - Google Chrome"}'
        )
        with patch.object(agent, "CLICK_SNAPSHOT_AGE", 0):
            desktop, (key, _) = drive(model, BusyDesktop())
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [])
        self.assertTrue(any("current page is loading" in message for message in model.seen[-1][0]))

    def test_cannot_claim_success_before_doing_anything(self):
        model = FakeModel('{"do":"done","say":"finished"}', *['{"do":"stuck","say":"no idea"}'] * 3)
        with self.assertRaises(DesktopError) as err:
            drive(model)
        self.assertEqual(err.exception.reason, "desktop_agent_stuck")
        self.assertIn("no idea", err.exception.value)

    def test_can_finish_on_the_initial_page_with_visible_evidence(self):
        model = FakeModel('{"do":"done","evidence":"Home - Google Chrome","say":"already here"}')
        desktop, (key, text) = drive(model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertIn("already here", text)
        self.assertEqual(desktop.actions(), [])

    def test_already_selected_tab_is_skipped_when_addressed_by_pixels(self):
        class Selected(FakeDesktop):
            async def call(self, tool, **args):
                if tool == "Snapshot":
                    return content(
                        SNAPSHOT.replace(
                            'button "Search button"', 'tab item "Search button" [selected]'
                        )
                    )
                return await super().call(tool, **args)

        model = FakeModel(
            '{"do":"click","x":1201,"y":116}', '{"do":"done","evidence":"Search button"}'
        )
        desktop, (key, _) = drive(model, Selected())
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [])

    def test_duplicate_typing_on_the_same_page_is_skipped(self):
        model = FakeModel(
            '{"do":"type","id":1,"text":"Example"}',
            '{"do":"type","id":1,"text":"Example"}',
            '{"do":"done"}',
        )
        desktop, _ = drive(model)
        self.assertEqual(desktop.actions(), [("Type", {"text": "Example", "loc": [900, 115]})])
        self.assertTrue(
            any("already received the same text" in message for message in model.seen[-1][0])
        )

    def test_observed_feedback_survives_restart_and_guides_the_next_task(self):
        desktop = FakeDesktop()
        observed = set()

        @asynccontextmanager
        async def connect():
            yield desktop

        goal = "ค้นหากาแฟ"
        model = FakeModel('{"do":"click","id":2}', '{"do":"click","id":2}', '{"do":"done"}')
        asyncio.run(Agent(goal, model, lambda _: None, connect=connect, outcome=observed.add).run())
        self.assertEqual(observed, {("search", "unchanged"), ("search", "repeat_blocked")})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.sqlite3"
            store = Storage(path)
            store.record_desktop_lessons([*observed, *observed, ("search", "private screen text")])
            store.close()
            reopened = Storage(path)
            rows = reopened.desktop_lessons()
            reopened.close()
        self.assertEqual(sorted(rows), sorted([(*event, 1) for event in observed]))
        next_model = FakeModel('{"do":"done","evidence":"Home - Google Chrome"}')
        next_model.memory_context = "Saved task context from the local user."
        asyncio.run(
            Agent(goal, next_model, lambda _: None, connect=connect, previous_lessons=rows).run()
        )
        prompt = next_model.seen[0][0][0]
        self.assertIn("Re-numbered controls", prompt)
        self.assertIn("Saved task context", prompt)

    def test_repeated_click_uses_page_and_actual_target_instead_of_id_number(self):
        class ReorderedDesktop(FakeDesktop):
            async def call(self, tool, **args):
                result = await super().call(tool, **args)
                if tool == "Snapshot" and self.actions():
                    rows = SNAPSHOT.splitlines()
                    first = next(i for i, row in enumerate(rows) if 'combo box "Search"' in row)
                    rows[first], rows[first + 1] = (
                        rows[first + 1].replace("(1200,115)", "(1202,116)"),
                        rows[first],
                    )
                    return content("\n".join(rows))
                return result

        model = FakeModel(
            '{"do":"click","id":2}',
            '{"do":"click","id":1}',
            '{"do":"click","x":1203,"y":116}',
            '{"do":"done","evidence":"Home - Google Chrome","say":"done"}',
        )
        desktop, (_, text) = drive(model, ReorderedDesktop())
        self.assertEqual(desktop.actions(), [("Click", {"loc": [1200, 115], "clicks": 1})])
        self.assertIn("visible UI did not change", model.seen[1][0][-1])
        self.assertTrue(any("already received a click" in msg for msg in model.seen[-1][0]))
        self.assertEqual(text.count("คลิก"), 1)

    def test_selected_tab_is_not_clicked_again_but_controls_on_new_pages_work(self):
        class NavigatingDesktop(FakeDesktop):
            async def call(self, tool, **args):
                result = await super().call(tool, **args)
                if tool == "Snapshot":
                    tab = SNAPSHOT.replace('button "Search button"', 'tab item "Search button"')
                    if self.actions():
                        tab = tab.replace(
                            'tab item "Search button"', 'tab item "Search button" [selected]'
                        )
                    return content(tab)
                return result

        model = FakeModel(
            '{"do":"click","id":2}',
            '{"do":"click","id":2}',
            '{"do":"click","id":1}',
            '{"do":"done","evidence":"Search","say":"done"}',
        )
        desktop, _ = drive(model, NavigatingDesktop())
        self.assertEqual([args["loc"] for _, args in desktop.actions()], [[1200, 115], [900, 115]])
        self.assertIn("visible UI changed", model.seen[1][0][-1])
        self.assertTrue(any("already selected" in msg for msg in model.seen[-1][0]))

    def test_a_slow_plan_uses_the_controls_latest_coordinates(self):
        class SlowAgent(Agent):
            async def ask(self, history):
                self.observed_at -= agent.CLICK_SNAPSHOT_AGE + 1
                return await super().ask(history)

        class MovingDesktop(FakeDesktop):
            async def call(self, tool, **args):
                result = await super().call(tool, **args)
                if tool == "Snapshot" and len(self.calls) > 1:
                    return content(SNAPSHOT.replace("(1200,115)", "(1180,160)"))
                return result

        desktop = MovingDesktop()

        @asynccontextmanager
        async def connect():
            yield desktop

        model = FakeModel('{"do":"click","id":2}', '{"do":"done"}')
        key, _ = asyncio.run(SlowAgent("do it", model, lambda _: None, connect=connect).run())
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [("Click", {"loc": [1180, 160], "clicks": 1})])

    def test_risky_clicks_and_secret_fields_stop_for_the_user(self):
        for reply in (
            '{"do":"click","id":3}',  # Delete history
            '{"do":"type","id":4,"text":"hunter2"}',  # Password field
            '{"do":"click","id":4}',
            '{"do":"key","keys":"Win + R"}',
        ):
            with self.subTest(reply):
                desktop = FakeDesktop()
                with self.assertRaises(DesktopError) as err:
                    drive(FakeModel(reply), desktop)
                self.assertEqual(err.exception.reason, "desktop_agent_risky")
                self.assertEqual(desktop.actions(), [])

    def test_buttons_that_publish_or_throw_work_away_are_risky_in_both_languages(self):
        for name in (
            "โพสต์", "เผยแพร่", "ตอบกลับ", "กดโพสต์", "ไม่บันทึก", "Don't save", "Don’t Save", "Discard changes",
            "ปิดเครื่อง", "Shut down",
        ):  # fmt: skip
            self.assertTrue(agent.RISKY.search(name), name)
        for name in (
            "ดูโพสต์", "โพสต์ของ Somchai", "โพสต์ที่บันทึกไว้", "ดูการตอบกลับ 5 รายการ", "เผยแพร่แล้ว", "บันทึก", "ตกลง",
            "ปิดเครื่องคิดเลข", "ปิดเครื่องมือ", "ปิดเครื่องเล่นเพลง", "เปิดเครื่องคิดเลข",
        ):  # fmt: skip
            self.assertIsNone(agent.RISKY.search(name), name)

    def test_bad_replies_repeats_and_step_limit_end_the_turn(self):
        with self.assertRaises(DesktopError) as err:
            drive(FakeModel("I would like to", "hmm", "ok"))
        self.assertEqual(err.exception.reason, "desktop_agent_bad_reply")
        # The same step on a screen that never changes: nudged to try something else, then stopped.
        model = FakeModel(*['{"do":"scroll","dir":"down"}'] * 30)
        with self.assertRaises(DesktopError) as err:
            drive(model)
        self.assertEqual(err.exception.reason, "desktop_agent_stuck")
        self.assertIn("ทำขั้นเดิมซ้ำ", err.exception.value)
        self.assertIn("ซ้ำแล้วหน้าจอไม่เปลี่ยน", err.exception.value)
        self.assertTrue(any("did not change" in turn for turn in model.seen[-1][0]))
        agent.MAX_STEPS = 2
        with self.assertRaises(DesktopError) as err:
            drive(FakeModel('{"do":"key","keys":"tab"}', '{"do":"key","keys":"enter"}'))
        self.assertEqual(err.exception.reason, "desktop_agent_ask")  # Whether to go on

    def test_points_drag_and_hover_stay_on_screen_and_off_risky_controls(self):
        desktop, (key, text) = drive(
            FakeModel(
                '{"do":"click","x":960,"y":540,"double":true}',
                '{"do":"drag","from":[300,400],"to":[700,400]}',
                '{"do":"hover","id":2}',
                '{"do":"click","x":5000,"y":10}',
                '{"do":"click"}',
                '{"do":"drag","from":[10,10],"to":[5000,10]}',
                '{"do":"done","say":"ok"}',
            )
        )
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(
            desktop.actions(),
            [
                ("Click", {"loc": [960, 540], "clicks": 2}),
                ("Move", {"from_loc": [300, 400], "loc": [700, 400], "drag": True}),
                ("Move", {"loc": [1200, 115]}),
            ],
        )
        self.assertIn("ลากเมาส์จาก", text)
        for reply in (
            '{"do":"click","x":705,"y":302}',
            '{"do":"drag","from":[690,345],"to":[900,900]}',
        ):
            with self.subTest(reply):
                desktop = FakeDesktop()
                with self.assertRaises(DesktopError) as err:
                    drive(FakeModel(reply), desktop)
                self.assertEqual(err.exception.reason, "desktop_agent_risky")
                self.assertEqual(desktop.actions(), [])

    def test_model_sees_screen_size_and_element_positions(self):
        model = FakeModel('{"do":"done","say":"x"}', *['{"do":"stuck","say":"y"}'] * 3)
        with self.assertRaises(DesktopError):
            drive(model)
        shown = model.seen[0][0][0]
        self.assertIn("Screen: x 0 to 1919, y 0 to 1079", shown)
        self.assertIn('2. button "Search button" @1200,115', shown)

    def test_unknown_ids_are_fed_back_and_urls_are_checked(self):
        desktop, (key, _) = drive(
            FakeModel(
                '{"do":"click","id":99}',
                '{"do":"open_url","url":"http://localhost:8000"}',
                '{"do":"key","keys":"ctrl+l"}',
                '{"do":"done","say":"ok"}',
            )
        )
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [("Shortcut", {"shortcut": "ctrl+l"})])


def png_result():
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QColor, QImage

    image = QImage(400, 100, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    data = base64.b64encode(bytes(buffer.data())).decode()
    return {"content": [{"type": "image", "mimeType": "image/png", "data": data}]}


class SeeingDesktop(FakeDesktop):
    async def call(self, tool, **args):
        if tool == "Screenshot":
            self.calls.append((tool, args))
            return png_result()
        return await super().call(tool, **args)


class NativeModel:
    """Answers through native tool calls; counts screenshots; may refuse them."""

    def __init__(self, *calls, sees=True):
        self.calls = list(calls)
        self.sees = sees
        self.tools_ok = None
        self.can_see = None
        self.images = []

    async def act(self, messages, *, system, schema, description):
        count = sum(len(m.images) for m in messages)
        self.images.append(count)
        if count and not self.sees:
            raise FairyError(Failure.UNAVAILABLE)
        self.tools_ok = True
        return self.calls.pop(0), ""


class VisionAndNativeToolTests(unittest.TestCase):
    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control)
        agent.SETTLE = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(lambda: setattr(agent, "SETTLE", self.saved[0]))
        self.addCleanup(lambda: setattr(agent, "initial_control", self.saved[1]))

    def test_native_tool_calls_drive_the_loop(self):
        model = NativeModel({"do": "click", "id": 2}, {"do": "done", "say": "เสร็จ"})
        desktop, (key, _) = drive(model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [("Click", {"loc": [1200, 115], "clicks": 1})])
        # Plenty of controls on screen, so no screenshot was taken or sent.
        self.assertEqual(model.images, [0, 0])
        self.assertNotIn("Screenshot", [c[0] for c in desktop.calls])

    def test_text_reply_with_json_is_used_when_the_model_skips_the_tool(self):
        class Chatty(NativeModel):
            async def act(self, messages, *, system, schema, description):
                self.tools_ok = False
                return None, 'Sure: {"do":"key","keys":"tab"}'

            async def stream(self, messages, *, system=None):
                yield '{"do":"done","say":"ok"}'

        model = Chatty()
        desktop, (key, _) = drive(model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [("Shortcut", {"shortcut": "tab"})])

    def test_screenshot_goes_to_the_model_when_asked_and_points_use_image_pixels(self):
        model = NativeModel(
            {"do": "look"},
            {"do": "click", "image": True, "x": 100, "y": 50, "double": True},
            {"do": "done", "say": "ok"},
        )
        desktop, (key, text) = drive(model, SeeingDesktop())
        self.assertEqual(key, "desktop_agent_done")
        # Turn 1: no picture. Turn 2: attached after "look". Turn 3: dropped again.
        self.assertEqual(model.images, [0, 1, 0])
        # 400 px wide image of a 1920 px wide screen: factor 4.8, origin 0,0.
        self.assertEqual(desktop.actions()[-1], ("Click", {"loc": [480, 240], "clicks": 2}))
        self.assertIn("Screenshot", [c[0] for c in desktop.calls])

    def test_sparse_screens_attach_a_screenshot_and_blind_models_retry_as_text(self):
        class Sparse(SeeingDesktop):
            async def call(self, tool, **args):
                result = await super().call(tool, **args)
                if tool == "Snapshot":
                    text = result["content"][0]["text"]
                    keep = text.partition("UI Tree:")[0] + "UI Tree:\n    desktop\n"
                    return content(keep)
                return result

        seeing = NativeModel({"do": "done", "say": "x"}, *[{"do": "stuck", "say": "y"}] * 3)
        with self.assertRaises(DesktopError):
            drive(seeing, Sparse())
        self.assertEqual(seeing.images[0], 1)

        blind = NativeModel({"do": "key", "keys": "tab"}, {"do": "done", "say": "ok"}, sees=False)
        desktop, (key, _) = drive(blind, Sparse())
        self.assertEqual(key, "desktop_agent_done")
        self.assertIs(blind.can_see, False)
        # After the first refusal no more pictures are even taken.
        self.assertEqual(sum(c[0] == "Screenshot" for c in desktop.calls), 1)

    def test_a_model_that_times_out_on_a_picture_gets_no_more_pictures(self):
        class Sparse(SeeingDesktop):
            async def call(self, tool, **args):
                result = await super().call(tool, **args)
                if tool == "Snapshot":
                    text = result["content"][0]["text"]
                    return content(text.partition("UI Tree:")[0] + "UI Tree:\n    desktop\n")
                return result

        class SlowWithPictures(NativeModel):
            async def act(self, messages, *, system, schema, description):
                if any(m.images for m in messages):
                    self.images.append(1)
                    raise TimeoutError  # a small card taking minutes to read one picture
                self.images.append(0)
                return self.calls.pop(0), ""

        model = SlowWithPictures({"do": "key", "keys": "tab"}, {"do": "done", "say": "ok"})
        desktop, (key, _) = drive(model, Sparse())
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(model.images[:2], [1, 0])  # One timeout, then the UI tree alone
        self.assertNotIn(1, model.images[1:])
        self.assertEqual(sum(c[0] == "Screenshot" for c in desktop.calls), 1)

    def test_image_points_without_a_screenshot_are_refused(self):
        model = NativeModel(
            {"do": "click", "image": True, "x": 1, "y": 1},
            {"do": "key", "keys": "tab"},
            {"do": "done"},
        )
        desktop, (key, _) = drive(model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [("Shortcut", {"shortcut": "tab"})])


class FailingDesktop(FakeDesktop):
    """Windows-MCP's Type tool refuses a call without a place to type."""

    async def call(self, tool, **args):
        if tool == "Type":
            self.calls.append((tool, args))
            raise DesktopError("desktop_tool_error", "Either loc or label must be provided.")
        return await super().call(tool, **args)


class ToolErrorTests(unittest.TestCase):
    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control)
        agent.SETTLE = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(lambda: setattr(agent, "SETTLE", self.saved[0]))
        self.addCleanup(lambda: setattr(agent, "initial_control", self.saved[1]))

    def test_typing_without_a_target_is_not_sent_and_the_model_is_told(self):
        model = FakeModel(
            '{"do":"type","text":"lofi"}', '{"do":"type","id":1,"text":"lofi"}', '{"do":"done"}'
        )
        desktop, (key, _) = drive(model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(desktop.actions(), [("Type", {"text": "lofi", "loc": [900, 115]})])
        self.assertIn("Give the id of the text box", model.seen[1][0][-2])

    def test_a_focused_box_is_the_default_typing_target(self):
        class Focused(FakeDesktop):
            async def call(self, tool, **args):
                result = await super().call(tool, **args)
                if tool == "Snapshot":
                    text = result["content"][0]["text"].replace(
                        '[value:"coffee"]', '[value:"coffee"] [focused]'
                    )
                    return content(text)
                return result

        desktop, _ = drive(FakeModel('{"do":"type","text":"x"}', '{"do":"done"}'), Focused())
        self.assertEqual(desktop.actions(), [("Type", {"text": "x", "loc": [900, 115]})])

    def test_tool_errors_go_back_to_the_model_and_five_in_a_row_stop_the_turn(self):
        model = FakeModel(*[f'{{"do":"type","id":1,"text":"{letter}"}}' for letter in "abcde"])
        with self.assertRaises(DesktopError) as err:
            drive(model, FailingDesktop())
        self.assertEqual(err.exception.reason, "desktop_agent_stuck")
        self.assertIn("Either loc or label must be provided.", err.exception.value)
        self.assertIn("Failed: Either loc or label", model.seen[1][0][-2])


TWO_DISPLAYS = SNAPSHOT.replace(
    "Visible Displays: 0:DISPLAY1 (0,0,1920,1080) primary",
    "Visible Displays: 0:\\\\.\\DISPLAY1 (1920,0,3840,1080); "
    "1:\\\\.\\DISPLAY2 (0,0,1920,1080) primary",
)


class TwoMonitors(FakeDesktop):
    async def call(self, tool, **args):
        if tool == "Snapshot":
            self.calls.append((tool, args))
            return content(TWO_DISPLAYS)
        return await super().call(tool, **args)


class DisplayAndPointerTests(unittest.TestCase):
    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control, agent.GLIDE)
        agent.SETTLE = 0
        agent.GLIDE = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(self.restore)

    def restore(self):
        agent.SETTLE, agent.initial_control, agent.GLIDE = self.saved

    def run_agent(self, model, desktop, **options):
        @asynccontextmanager
        async def connect():
            yield desktop

        agent_run = Agent("go", model, lambda _: None, connect=connect, **options)
        return asyncio.run(agent_run.run())

    def test_listed_displays_are_parsed_with_their_names(self):
        self.assertEqual(
            agent.parse_displays(TWO_DISPLAYS),
            [
                (0, "\\\\.\\DISPLAY1", (1920, 0, 3840, 1080)),
                (1, "\\\\.\\DISPLAY2", (0, 0, 1920, 1080)),
            ],
        )

    def test_only_the_allowed_display_is_seen_and_clicked(self):
        desktop = TwoMonitors()
        model = FakeModel(
            '{"do":"click","x":2500,"y":300}',
            '{"do":"click","x":500,"y":300}',
            '{"do":"done","say":"ok"}',
        )
        key, _ = self.run_agent(model, desktop, displays=frozenset({"\\\\.\\DISPLAY2"}))
        self.assertEqual(key, "desktop_agent_done")
        snapshots = [args for tool, args in desktop.calls if tool == "Snapshot"]
        # One probe without the control tree, then every real look is limited to display 1.
        self.assertNotIn("display", snapshots[0])
        self.assertTrue(all(args["display"] == [1] for args in snapshots[1:]))
        # The click on the other monitor was refused; the one on the allowed monitor was sent.
        self.assertEqual(desktop.actions(), [("Click", {"loc": [500, 300], "clicks": 1})])

    def test_a_missing_display_stops_before_any_action(self):
        desktop = TwoMonitors()
        with self.assertRaises(DesktopError) as err:
            self.run_agent(FakeModel(), desktop, displays=frozenset({"\\\\.\\DISPLAY9"}))
        self.assertEqual(err.exception.reason, "desktop_agent_no_display")
        self.assertEqual(desktop.actions(), [])

    def test_the_ai_pointer_glides_then_clicks_and_hides_at_the_end(self):
        events = []
        model = FakeModel(
            '{"do":"click","id":2}',
            '{"do":"drag","from":[300,400],"to":[700,400]}',
            '{"do":"type","id":1,"text":"x"}',
            '{"do":"done","say":"ok"}',
        )
        self.run_agent(model, FakeDesktop(), cursor=lambda *event: events.append(event))
        self.assertEqual(
            events,
            [
                ("glide", 1200, 115),
                ("click", 1200, 115),
                ("glide", 300, 400),
                ("press", 300, 400),
                ("glide", 700, 400),
                ("release", 700, 400),
                ("glide", 900, 115),
                ("click", 900, 115),
                ("type", 900, 115),
                ("rest", 0, 0),
                ("hide", 0, 0),
            ],
        )

    def test_each_step_is_reported_with_its_number_before_it_runs(self):
        steps = []
        model = FakeModel(
            '{"do":"click","id":2}', '{"do":"key","keys":"tab"}', '{"do":"done","say":"ok"}'
        )

        @asynccontextmanager
        async def connect():
            yield FakeDesktop()

        agent_run = Agent(
            "go", model, lambda _: None, connect=connect, progress=lambda *a: steps.append(a)
        )
        asyncio.run(agent_run.run())
        self.assertEqual(
            steps, [("คลิก “Search button”", 1, agent.MAX_STEPS), ("กดปุ่ม tab", 2, agent.MAX_STEPS)]
        )

    def test_without_a_pointer_nothing_waits_or_draws(self):
        desktop = FakeDesktop()
        self.run_agent(FakeModel('{"do":"click","id":2}', '{"do":"done"}'), desktop)
        self.assertEqual(desktop.actions(), [("Click", {"loc": [1200, 115], "clicks": 1})])


class AimingTests(unittest.TestCase):
    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control, agent.GLIDE)
        agent.SETTLE = agent.GLIDE = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(self.restore)

    def restore(self):
        agent.SETTLE, agent.initial_control, agent.GLIDE = self.saved

    def test_grid_cells_map_to_image_boxes_and_bad_cells_are_refused(self):
        from fairy.vision import cell_box, grid_size

        self.assertEqual(grid_size(1920, 1080), (10, 6))
        self.assertEqual(grid_size(400, 100), (6, 2))
        self.assertEqual(cell_box("A1", 1920, 1080), (0, 0, 192, 180))
        self.assertEqual(cell_box(" j6 ", 1920, 1080), (1728, 900, 1920, 1080))
        for bad in ("K1", "A7", "A0", "AA", "", None, 3):
            self.assertIsNone(cell_box(bad, 1920, 1080), bad)

    def test_screenshot_gets_a_grid_and_small_captures_are_enlarged(self):
        from PySide6.QtGui import QImage

        from fairy.vision import screenshot_jpeg

        plain, width, height = screenshot_jpeg(png_result())
        gridded, _, _ = screenshot_jpeg(png_result(), grid=True)
        self.assertNotEqual(plain, gridded)
        data, width, height = screenshot_jpeg(png_result(), grid=True, min_width=640)
        self.assertEqual((width, height), (640, 160))
        self.assertEqual(QImage.fromData(data).width(), 640)

    def test_a_grid_cell_becomes_a_screen_click(self):
        model = NativeModel(
            {"do": "look"}, {"do": "click", "cell": "C1"}, {"do": "done", "say": "ok"}
        )
        desktop, (key, text) = drive(model, SeeingDesktop())
        self.assertEqual(key, "desktop_agent_done")
        # A 6 x 2 grid over a 400 px image of a 1920 px screen: C1 is centred at (166.5, 25).
        self.assertEqual(desktop.actions()[-1], ("Click", {"loc": [799, 120], "clicks": 1}))
        self.assertIn("ช่อง C1", text)

    def test_zoom_captures_a_region_and_aiming_inside_it_maps_back(self):
        model = NativeModel(
            {"do": "look"},
            {"do": "zoom", "cell": "C1"},
            {"do": "click", "cell": "A1"},
            {"do": "done", "say": "ok"},
        )
        desktop, _ = drive(model, SeeingDesktop())
        shots = [args for tool, args in desktop.calls if tool == "Screenshot"]
        self.assertNotIn("region", shots[0])
        # C1 grown by 15%, clamped to the screen: 590,0 to 1008,276.
        self.assertEqual(shots[1]["region"], [590, 0, 1008, 276])
        # The zoomed picture is enlarged to 640 px, so each image pixel is 418/640 screen pixels.
        x = round(590 + (0 + 106.5 / 2 + 0) * 418 / 640 * 1)
        self.assertEqual(model.images, [0, 1, 1, 0])
        click = desktop.actions()[-1]
        self.assertEqual(click[0], "Click")
        self.assertAlmostEqual(click[1]["loc"][0], 625, delta=2)
        self.assertAlmostEqual(click[1]["loc"][1], 26, delta=2)
        del x

    def test_zoom_without_a_screenshot_or_on_a_bad_cell_is_explained(self):
        model = FakeModel('{"do":"zoom","cell":"A1"}', *['{"do":"stuck","say":"x"}'] * 3)
        with self.assertRaises(DesktopError):
            drive(model)
        self.assertIn("Cannot zoom", model.seen[1][0][-2])

    def test_the_tool_schema_lists_zoom_and_cells_but_no_batch(self):
        properties = agent.ACT_SCHEMA["properties"]
        self.assertTrue({"zoom", "look"} <= set(properties["do"]["enum"]))
        self.assertNotIn("batch", properties["do"]["enum"])
        self.assertTrue({"cell", "from_cell", "to_cell"} <= set(properties))
        self.assertNotIn("steps", properties)
        self.assertNotIn("batch", agent.SYSTEM)


class FinalCheck(unittest.TestCase):
    """A done that quotes evidence must quote what is on the screen now."""

    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control)
        agent.SETTLE = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(
            lambda: (
                setattr(agent, "SETTLE", self.saved[0]),
                setattr(agent, "initial_control", self.saved[1]),
            )
        )

    def test_evidence_that_is_not_on_the_screen_is_pushed_back_once_then_accepted(self):
        model = FakeModel(
            '{"do":"click","id":2}',
            '{"do":"done","evidence":"Display is 100"}',
            '{"do":"done","evidence":"Display is 100"}',
        )
        _, (key, _) = drive(model)
        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(len(model.seen), 3)
        self.assertTrue(any("not on the current screen" in m for m in model.seen[2][0]))

    def test_visible_evidence_or_none_is_accepted_at_once(self):
        for done in ('{"do":"done","evidence":"Search button"}', '{"do":"done","say":"ok"}'):
            model = FakeModel('{"do":"click","id":2}', done)
            _, (key, _) = drive(model)
            self.assertEqual((key, len(model.seen)), ("desktop_agent_done", 2))


class PlanPreview(unittest.TestCase):
    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control)
        agent.SETTLE = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(
            lambda: (
                setattr(agent, "SETTLE", self.saved[0]),
                setattr(agent, "initial_control", self.saved[1]),
            )
        )

    def run_goal(self, goal, model, preview):
        desktop = FakeDesktop()

        @asynccontextmanager
        async def connect():
            yield desktop

        return desktop, asyncio.run(
            Agent(goal, model, lambda _: None, connect=connect, preview=preview).run()
        )

    def test_a_refused_plan_stops_before_anything_is_touched(self):
        shown = []

        async def preview(steps):
            shown.append(steps)
            return False

        model = FakeModel("1. open the app\n2. type the text")
        with self.assertRaises(DesktopError) as caught:
            self.run_goal("open Chrome and then search for coffee", model, preview)
        self.assertEqual(shown, [["open the app", "type the text"]])
        self.assertIn("ยกเลิกตามแผน", str(caught.exception.value))

    def test_an_approved_plan_is_given_to_the_model_with_the_goal(self):
        async def preview(steps):
            return True

        model = FakeModel(
            "1. click search\n2. type lofi", '{"do":"click","id":2}', '{"do":"done","say":"ok"}'
        )
        desktop, (key, _) = self.run_goal("open Chrome and then search for lofi", model, preview)
        self.assertEqual(key, "desktop_agent_done")
        self.assertTrue(any("Approved plan" in message for message in model.seen[1][0]))

    def test_a_single_step_goal_or_no_preview_asks_nothing(self):
        async def never(steps):
            raise AssertionError("asked")

        model = FakeModel('{"do":"click","id":2}', '{"do":"done","say":"ok"}')
        self.assertEqual(self.run_goal("open Notepad", model, never)[1][0], "desktop_agent_done")
        model = FakeModel('{"do":"click","id":2}', '{"do":"done","say":"ok"}')
        self.assertEqual(
            self.run_goal("open Chrome and then search coffee", model, None)[1][0],
            "desktop_agent_done",
        )

    def test_an_unusable_plan_does_not_block_the_task(self):
        async def never(steps):
            raise AssertionError("asked")

        model = FakeModel("I cannot plan this", '{"do":"click","id":2}', '{"do":"done","say":"ok"}')
        self.assertEqual(
            self.run_goal("open Chrome and then search coffee", model, never)[1][0],
            "desktop_agent_done",
        )


class ServiceRetryTests(unittest.TestCase):
    """A busy or rate-limited model service gets another try; a wrong key does not."""

    def agent(self, failures):
        calls = []

        class Fake(Agent):
            async def _ask(self, history):
                calls.append(1)
                if len(calls) <= len(failures):
                    raise FairyError(failures[len(calls) - 1])
                return '{"do":"done"}'

        return Fake("goal", None, lambda *_: None), calls

    def run_ask(self, failures):
        fake, calls = self.agent(failures)
        waits = {
            code: (0,) * len(tries) for code, tries in agent.RETRY_WAITS.items()
        }  # Same count, no waiting
        with patch.dict(agent.RETRY_WAITS, waits):
            try:
                return asyncio.run(fake.ask([])), len(calls)
            except FairyError as error:
                return error.code, len(calls)

    def test_rate_limit_and_busy_service_are_asked_again(self):
        self.assertEqual(
            self.run_ask([Failure.RATE_LIMIT, Failure.UNAVAILABLE]), ('{"do":"done"}', 3)
        )

    def test_a_wrong_key_or_endless_trouble_is_given_back(self):
        self.assertEqual(self.run_ask([Failure.AUTH]), (Failure.AUTH, 1))
        self.assertEqual(self.run_ask([Failure.TIMEOUT, Failure.TIMEOUT]), (Failure.TIMEOUT, 2))


if __name__ == "__main__":
    unittest.main()


class Replay(unittest.TestCase):
    def setUp(self):
        self.saved = (agent.SETTLE, agent.initial_control)
        agent.SETTLE = 0

        async def ready(mcp, notify, *, wait):
            return None

        agent.initial_control = ready
        self.addCleanup(
            lambda: (
                setattr(agent, "SETTLE", self.saved[0]),
                setattr(agent, "initial_control", self.saved[1]),
            )
        )

    def run_replay(self, steps, outcomes):
        desktop = FakeDesktop()

        @asynccontextmanager
        async def connect():
            yield desktop

        subject = Agent("goal", FakeModel(), lambda _: None, connect=connect)
        done = iter(outcomes)

        async def act(mcp, step, elements, front):
            return next(done)

        subject.act = act
        return asyncio.run(subject.replay(steps))

    def test_a_routine_runs_every_step_and_does_not_claim_the_goal_was_reached(self):
        key, text = self.run_replay(
            [{"do": "key", "keys": "a"}, {"do": "key", "keys": "b"}], ["Pressed", "Pressed"]
        )
        self.assertEqual(key, "desktop_agent_done")
        self.assertIn("ยังไม่ได้ตรวจผล", text)

    def test_a_failing_step_stops_it_and_says_how_far_it_got(self):
        steps = [{"do": "key", "keys": k} for k in "abcd"]
        with self.assertRaises(DesktopError) as caught:
            self.run_replay(steps, ["Pressed", "Pressed", "Failed: no such button", "Pressed"])
        self.assertIn("ทำถึงขั้น 2 จาก 4", str(caught.exception.value))
