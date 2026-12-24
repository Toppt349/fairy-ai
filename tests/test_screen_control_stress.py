"""Heavy stress & regression tests for Fairy AI screen-control continuity, UIA backoff,
MouseTakeoverGuard false-positive prevention, open_app recovery, OCR hook, and multi-turn sessions.
"""

from __future__ import annotations

import asyncio
import json
import time
import unittest
from contextlib import asynccontextmanager
from unittest.mock import patch

from fairy import agent, copilot_guide, desktop_session, play_media, routines, uia
from fairy.desktop_control import App


def _snapshot(front: str, others: list[str], rows: list[str]) -> str:
    header = ["Name  Depth  Status  Width  Height  Handle"]
    front_line = f"{front}  0  Normal  1280  720  101"
    other_lines = [f"{w}  0  Normal  1280  720  {200 + i}" for i, w in enumerate(others)]
    return "\n".join(
        [
            "Visible Displays: 0:DISPLAY1 (0,0,1920,1080) primary",
            "",
            "Focused Window:",
            *header,
            front_line,
            "",
            "Opened Windows:",
            *header,
            front_line,
            *other_lines,
            "",
            "UI Tree:",
            "    desktop",
            f'    ├── window "{front}"',
            *rows,
            "",
        ]
    )


class _FakeMCP:
    def __init__(self, snapshots: list[str]):
        self.snapshots = list(snapshots)
        self.calls: list[tuple[str, dict]] = []
        self.idx = 0

    async def status(self, **kwargs):
        return {"ok": True}

    async def call(self, tool: str, **kwargs):
        self.calls.append((tool, kwargs))
        if tool == "Snapshot":
            snap = self.snapshots[min(self.idx, len(self.snapshots) - 1)]
            if self.idx < len(self.snapshots) - 1:
                self.idx += 1
            return {"content": [{"type": "text", "text": snap}]}
        if tool == "Screenshot":
            return {"data": b"fake-jpeg-bytes"}
        return "OK"


class _ScriptedProvider:
    can_see = False
    tools_ok = False
    effort = "medium"
    kind = "chat"

    def __init__(self, replies: list[dict]):
        self.replies = [json.dumps(r, ensure_ascii=False) for r in replies]
        self.seen_messages: list[list] = []

    async def stream(self, messages, system=""):
        self.seen_messages.append(messages)
        reply = self.replies.pop(0) if self.replies else '{"do":"done","say":"finished"}'
        yield reply


class _FakeUIA:
    """Simulates UIA-only clicks and typing that do NOT move the physical mouse."""

    def __init__(self, click_names: set[str], type_names: set[str]):
        self.click_names = click_names
        self.type_names = type_names
        self.clicks: list[str] = []
        self.types: list[tuple[str, str]] = []

    async def snapshot(self):
        return None

    async def click(self, name: str, x: int, y: int):
        if name in self.click_names:
            self.clicks.append(name)
            return "invoke"
        return None

    async def type(self, name: str, x: int, y: int, text: str, *, clear: bool):
        if name in self.type_names:
            self.types.append((name, text))
            return "value"
        return None


class ScreenControlStressTests(unittest.IsolatedAsyncioTestCase):
    async def test_heavy_10_step_mixed_run_zero_false_mouse_takeover(self):
        """10-step mixed run (UIA clicks, mouse clicks, UIA type, 3-step chain, key, scroll)
        with stationary physical mouse at (100, 100) must NEVER false-trigger MouseTakeoverGuard.
        """
        rows_base = [
            '    │   ├── (500,200) button "Play"',
            '    │   ├── (600,200) button "Settings"',
            '    │   ├── (700,200) edit "Search"',
            '    │   ├── (800,200) button "Next"',
            '    │   ├── (900,200) button "CanvasBtn"',
        ]
        snaps = [
            _snapshot(f"Studio App - Step {i}", ["Notepad"], rows_base + [f'    │   ├── (400,400) text "State {i}"'])
            for i in range(15)
        ]
        mcp = _FakeMCP(snaps)

        @asynccontextmanager
        async def connect():
            yield mcp

        replies = [
            {"do": "click", "id": 1},  # UIA click (Play) -> physical mouse stays at (100,100)
            {"do": "type", "id": 3, "text": "Fairy test", "submit": True},  # UIA type + Enter
            {"do": "click", "id": 5},  # Physical mouse click (CanvasBtn)
            {
                "do": "chain",
                "sequence": [
                    {"do": "click", "id": 2},
                    {"do": "scroll", "dir": "down"},
                    {"do": "key", "keys": "ctrl+l"},
                ],
            },
            {"do": "click", "id": 4},  # UIA click (Next)
            {"do": "key", "keys": "enter"},
            {"do": "done", "evidence": "State", "say": "Completed all steps"},
        ]
        provider = _ScriptedProvider(replies)
        fake_uia = _FakeUIA(click_names={"Play", "Settings", "Next"}, type_names={"Search"})

        guard = copilot_guide.MouseTakeoverGuard(threshold_px=75)
        guard.reset(initial_pos=(100, 100))
        cursor_events: list[tuple[str, int, int]] = []
        clock_now = [100.0]

        def on_cursor(kind: str, x: int, y: int):
            cursor_events.append((kind, x, y))
            if kind != "uia_click" and kind != "hide" and (x or y):
                guard.note_fairy_move(x, y, now=clock_now[0])
            # Simulate takeover timer polling right after & 1s after every event with stationary mouse
            clock_now[0] += 0.2
            assert not guard.check_human_takeover((100, 100), now=clock_now[0]), (
                f"False takeover during settle on {kind}"
            )
            clock_now[0] += 0.8
            assert not guard.check_human_takeover((100, 100), now=clock_now[0]), (
                f"False takeover after settle on {kind}"
            )
            clock_now[0] += 0.2
            assert not guard.check_human_takeover((100, 100), now=clock_now[0]), (
                f"False takeover on steady mouse after {kind}"
            )

        ag = agent.Agent(
            "กด Play พิมพ์ค้นหา กด CanvasBtn แล้วตั้งค่าต่อ",
            provider,
            lambda _s: None,
            connect=connect,
            cursor=on_cursor,
            internal=fake_uia,
            pace=lambda: 0.2,
        )
        key, text = await ag.run()
        self.assertEqual(key, "desktop_agent_done")
        self.assertIn("Completed all steps", text)
        self.assertFalse(guard.triggered)
        self.assertIn("Play", fake_uia.clicks)
        self.assertIn("Settings", fake_uia.clicks)
        self.assertIn("Next", fake_uia.clicks)
        self.assertTrue(any(k == "uia_click" for k, _, _ in cursor_events))
        # Now verify real human movement (>= 75px) DOES trigger takeover immediately
        self.assertTrue(guard.check_human_takeover((260, 180), now=clock_now[0] + 0.2))

    async def test_uia_timeout_caches_slow_window_on_first_failure(self):
        """A hanging UIA COM call must time out only ONCE and cache the window, skipping subsequent scans in 0s."""
        calls = {"count": 0}

        class _SlowAutomation:
            class UIAutomationInitializerInThread:
                def __enter__(self):
                    return self

                def __exit__(self, *a):
                    return False

            def GetForegroundControl(self):
                calls["count"] += 1
                time.sleep(0.25)  # Exceeds patched SCAN_SECONDS=0.05
                return None

        internal = uia.Internal(automation=_SlowAutomation())
        with (
            patch.object(uia, "SCAN_SECONDS", 0.05),
            patch.object(uia, "_foreground_title", return_value="YouTube - Google Chrome"),
        ):
            t0 = time.perf_counter()
            first = await internal.snapshot()
            self.assertIsNone(first)
            self.assertEqual(calls["count"], 1)

            # Next 9 scans must short-circuit immediately without touching COM/thread!
            t1 = time.perf_counter()
            for _ in range(9):
                self.assertIsNone(await internal.snapshot())
            elapsed_cached = time.perf_counter() - t1
            self.assertEqual(calls["count"], 1)
            self.assertLess(elapsed_cached, 0.05)

        # Even when Chrome switches to a DIFFERENT tab title, per-app cache ("google chrome") skips UIA in 0s!
        with (
            patch.object(uia, "SCAN_SECONDS", 0.05),
            patch.object(uia, "_foreground_title", return_value="Lo-Fi Hip Hop - YouTube - Google Chrome"),
        ):
            self.assertIsNone(await internal.snapshot())
            self.assertEqual(calls["count"], 1)

    async def test_open_app_already_open_switches_or_continues_without_20s_crash(self):
        """Calling open_app on an already-focused or already-open app (like HoYoPlay) must NOT wait 20s or crash."""
        rows = ['    │   ├── (960,820) button "Start Game"']
        snaps = [
            _snapshot("HoYoPlay", ["Chrome"], rows),
            _snapshot("HoYoPlay", ["Chrome"], rows),
            _snapshot("Genshin Impact", ["HoYoPlay"], ['    │   ├── (500,500) text "Running"']),
        ]
        mcp = _FakeMCP(snaps)

        @asynccontextmanager
        async def connect():
            yield mcp

        launcher_called = {"n": 0}

        async def fake_launcher(*_a, **_kw):
            launcher_called["n"] += 1
            return None  # Would normally raise desktop_launch_unverified!

        replies = [
            {"do": "open_app", "name": "HoYoPlay"},  # Already focused -> must NOT call launcher or crash!
            {"do": "click", "id": 1},  # Click Start Game
            {"do": "done", "evidence": "Running", "say": "กด Start Game แล้วค่ะ"},
        ]
        provider = _ScriptedProvider(replies)
        fake_apps = [App("HoYoPlay", "HoYoPlay.App"), App("Chrome", "Chrome.App")]

        with patch.object(agent.installed, "get", return_value=fake_apps):
            ag = agent.Agent(
                "กด Start Game ใน HoYoPlay",
                provider,
                lambda _s: None,
                connect=connect,
                launcher=fake_launcher,
                internal=None,
                pace=lambda: 0.2,
            )
            key, text = await ag.run()

        self.assertEqual(key, "desktop_agent_done")
        self.assertEqual(launcher_called["n"], 0)
        self.assertTrue(any(tool == "Click" for tool, _ in mcp.calls))

    async def test_open_app_unverified_launch_recovers_instead_of_crashing(self):
        """If open_app times out waiting for a brand-new window, Agent receives a tool message and keeps going."""
        rows = ['    │   ├── (960,820) button "Start Game"']
        snaps = [
            _snapshot("Desktop", [], rows),
            _snapshot("HoYoPlay", [], rows),
            _snapshot("Genshin Impact", [], ['    │   ├── (500,500) text "Running"']),
        ]
        mcp = _FakeMCP(snaps)

        @asynccontextmanager
        async def connect():
            yield mcp

        async def unverified_launcher(*_a, **_kw):
            return None

        replies = [
            {"do": "open_app", "name": "HoYoPlay"},
            {"do": "click", "id": 1},
            {"do": "done", "evidence": "Running", "say": "เปิดและกดเริ่มเกมแล้วค่ะ"},
        ]
        provider = _ScriptedProvider(replies)
        fake_apps = [App("HoYoPlay", "HoYoPlay.App")]

        with patch.object(agent.installed, "get", return_value=fake_apps):
            ag = agent.Agent(
                "เปิด HoYoPlay แล้วกด Start Game",
                provider,
                lambda _s: None,
                connect=connect,
                launcher=unverified_launcher,
                internal=None,
                pace=lambda: 0.2,
            )
            key, text = await ag.run()

        self.assertEqual(key, "desktop_agent_done")
        self.assertIn("เปิดและกดเริ่มเกมแล้ว", text)

    def test_multi_turn_desktop_session_continuity_across_apps(self):
        """DesktopSession keeps app-agnostic follow-up continuity across Chrome -> Notepad -> HoYoPlay."""
        sess = desktop_session.DesktopSession()
        with patch.object(desktop_session, "foreground_window_title", return_value="YouTube - Google Chrome"):
            sess.record("เปิด YouTube", "เปิด YouTube แล้วค่ะ")
        self.assertTrue(sess.active())
        cmd1 = desktop_session.followup_command("กดคลิปที่ 3 ให้หน่อย", session_active=sess.active())
        self.assertIsNotNone(cmd1)
        self.assertEqual(cmd1.action, "agent")
        self.assertIn("YouTube - Google Chrome", sess.context_note())

        with patch.object(desktop_session, "foreground_window_title", return_value="Untitled - Notepad"):
            sess.record("พิมพ์ว่า สวัสดี 2026", "พิมพ์แล้วค่ะ")
        cmd2 = desktop_session.followup_command("เปลี่ยนข้างหลังที่เขียนว่า 2026 เป็น 2027", session_active=sess.active())
        self.assertIsNotNone(cmd2)
        self.assertEqual(cmd2.action, "agent")
        self.assertIn("Untitled - Notepad", sess.context_note())

        with patch.object(desktop_session, "foreground_window_title", return_value="HoYoPlay"):
            sess.record("เปิดเกม Genshin Impact", "เปิด HoYoPlay แล้วค่ะ")
        cmd3 = desktop_session.followup_command("กด Start Game ปุ่มสีเหลือง", session_active=sess.active())
        self.assertIsNotNone(cmd3)
        self.assertEqual(cmd3.action, "agent")

        # Ordinary chat questions must still NOT be hijacked into screen control
        self.assertIsNone(desktop_session.followup_command("AI คืออะไรอธิบายหน่อย", session_active=sess.active()))

    def test_youtube_first_video_not_hidden_by_45_chrome_and_sidebar_links(self):
        """On a dense YouTube page with 45 top-bar & sidebar channel links, main-viewport video cards must stay visible."""
        chrome_and_sidebar = [
            f'    │   ├── ({40 + (i % 4) * 40},{60 + (i // 4) * 30}) hyperlink "SidebarChannel{i}"'
            for i in range(45)
        ]
        main_videos = [
            '    │   ├── (480,320) hyperlink "Lo-Fi Hip Hop Radio - Beats to Relax/Study to"',
            '    │   ├── (920,320) hyperlink "Chill Jazz Coffee Shop Ambience 3 Hours"',
            '    │   ├── (1360,320) hyperlink "Deep Focus Coding Music Playlist 2026"',
        ]
        snap = _snapshot("YouTube - Google Chrome", [], chrome_and_sidebar + main_videos)
        _, _, elements = agent.screen_state(snap, goal="กดเล่นคลิปวิดีโอแรก")
        names = [e.name for e in elements]
        self.assertIn("Lo-Fi Hip Hop Radio - Beats to Relax/Study to", names)
        self.assertIn("Chill Jazz Coffee Shop Ambience 3 Hours", names)
        self.assertIn("Deep Focus Coding Music Playlist 2026", names)

    async def test_kv_cache_immutable_prefix_preserved_across_turns(self):
        """History prefix turns must stay byte-for-byte identical across steps so KV-Cache hits."""
        rows = ['    │   ├── (500,200) button "Next"']
        snaps = [
            _snapshot("Wizard - Step 1", [], rows),
            _snapshot("Wizard - Step 2", [], rows),
            _snapshot("Wizard - Done", [], ['    │   ├── (500,200) text "Finished"']),
        ]
        mcp = _FakeMCP(snaps)

        @asynccontextmanager
        async def connect():
            yield mcp

        replies = [
            {"do": "click", "id": 1},
            {"do": "click", "id": 1},
            {"do": "done", "evidence": "Finished", "say": "เสร็จแล้ว"},
        ]
        snapshots_of_sys: list[str] = []

        class _RecordingProvider(_ScriptedProvider):
            async def stream(self, messages, system=""):
                snapshots_of_sys.append(system)
                async for chunk in super().stream(messages, system=system):
                    yield chunk

        provider = _RecordingProvider(replies)
        ag = agent.Agent(
            "กดถัดไปสองรอบ",
            provider,
            lambda _s: None,
            connect=connect,
            internal=None,
            pace=lambda: 0.2,
        )
        key, _ = await ag.run()
        self.assertEqual(key, "desktop_agent_done")
        self.assertGreaterEqual(len(snapshots_of_sys), 3)
        # System prompt (Rules + Goal + Guidance) must stay byte-for-byte identical across every turn for KV-Cache hits!
        self.assertEqual(snapshots_of_sys[0], snapshots_of_sys[1])
        self.assertEqual(snapshots_of_sys[0], snapshots_of_sys[2])
        self.assertIn("Goal: กดถัดไปสองรอบ", snapshots_of_sys[0])

    def test_smart_routine_matching_and_expanded_steps(self):
        """routines.keep supports open_url/click(name)/scroll and match_saved finds natural repeats."""
        self.assertEqual(
            routines.keep({"do": "open_url", "url": "https://youtube.com"}, "Opened"),
            {"do": "open_url", "url": "https://youtube.com"},
        )
        self.assertIsNone(routines.keep({"do": "open_url", "url": "file:///C:/secret.txt"}, "Opened"))
        self.assertEqual(
            routines.keep({"do": "click", "name": "Play"}, "Clicked Play"),
            {"do": "click", "name": "Play"},
        )
        self.assertEqual(
            routines.keep({"do": "scroll", "dir": "down"}, "Scrolled down"),
            {"do": "scroll", "dir": "down"},
        )
        saved = [
            ("เปิดเพลงชิล", "เปิด YouTube แล้วเปิดเพลงชิล ๆ", [{"do": "open_url", "url": "https://youtube.com"}]),
            ("งานเช้า", "เปิด Notepad แล้วพิมพ์สรุป", [{"do": "open_app", "name": "Notepad"}]),
        ]
        hit = routines.match_saved("ช่วยเปิด YouTube แล้วเปิดเพลงชิล ๆ หน่อยครับ", saved)
        self.assertIsNotNone(hit)
        self.assertEqual(hit[0], "เปิดเพลงชิล")
        self.assertIsNone(routines.match_saved("อากาศวันนี้เป็นยังไง", saved))

    def test_slow_ai_mouse_move_during_busy_action_never_triggers_takeover(self):
        """Even if a physical Click/Type/Drag takes 3 seconds and moves the OS mouse 900px, takeover must NOT fire."""
        guard = copilot_guide.MouseTakeoverGuard(threshold_px=75)
        guard.reset(initial_pos=(100, 100))

        guard.begin_fairy_action(now=1.0)
        # During a 3-second MCP Click/Type, the physical mouse jumps across the screen multiple times
        self.assertFalse(guard.check_human_takeover((100, 100), now=1.5))
        self.assertFalse(guard.check_human_takeover((550, 320), now=2.5))
        self.assertFalse(guard.check_human_takeover((900, 500), now=4.0))

        # Action ends at t=4.0 -> settle window 0.55s -> locks new anchor at (900, 500)
        guard.end_fairy_action(now=4.0)
        self.assertFalse(guard.check_human_takeover((900, 500), now=4.3))
        self.assertFalse(guard.check_human_takeover((900, 500), now=4.7))  # Locks anchor=(900,500)
        self.assertFalse(guard.check_human_takeover((910, 505), now=4.9))  # Small jitter -> OK
        # Now human grabs the mouse and moves 150px away -> instant takeover!
        self.assertTrue(guard.check_human_takeover((1050, 520), now=5.1))

    def test_ordinal_video_requests_are_not_hijacked_by_play_media(self):
        """'กดเล่นคลิปวิดีโอแรก' must NOT be treated as a YouTube search query for 'วิดีโอแรก'."""
        for phrase in (
            "กดเล่นคลิปวิดีโอแรก",
            "เล่นคลิปแรก",
            "เปิดคลิปที่ 2",
            "เล่นวิดีโอที่ 3",
            "กดเล่นวิดีโอสุดท้าย",
            "play the first video",
            "open video 2nd",
        ):
            self.assertEqual(play_media.wanted(phrase), "", phrase)
        # Real song/video names must still work!
        self.assertEqual(play_media.wanted("เปิดเพลง lo-fi hip hop"), "lo-fi hip hop")
        # And ordinal video phrases must route cleanly to desktop_session follow-up!
        self.assertTrue(desktop_session.is_desktop_followup("กดเล่นคลิปวิดีโอแรก"))

    async def test_non_mutating_turns_reuse_cached_snapshot_without_extra_mcp_calls(self):
        """look / invalid JSON / stuck-pushback turns must reuse the cached snapshot (0 extra Snapshot calls)."""
        rows = ['    │   ├── (500,200) button "Go"']
        snaps = [
            _snapshot("App - Initial", [], rows),
            _snapshot("App - Done", [], ['    │   ├── (500,200) text "Completed"']),
        ]
        mcp = _FakeMCP(snaps)

        @asynccontextmanager
        async def connect():
            yield mcp

        class _MixedRepliesProvider(_ScriptedProvider):
            def __init__(self):
                self.seen_messages = []
                self.replies = [
                    "not valid json at all",  # Non-mutating -> reuse snapshot
                    '{"do":"look"}',  # Non-mutating -> reuse snapshot
                    '{"do":"click","id":1}',  # Mutating -> MUST take fresh snapshot next!
                    '{"do":"done","evidence":"Completed","say":"เรียบร้อย"}',
                ]

        provider = _MixedRepliesProvider()
        ag = agent.Agent(
            "กด Go",
            provider,
            lambda _s: None,
            connect=connect,
            internal=None,
            pace=lambda: 0.2,
        )
        key, _ = await ag.run()
        self.assertEqual(key, "desktop_agent_done")
        snap_calls = [c for c in mcp.calls if c[0] == "Snapshot"]
        # Exactly 2 snapshots total: 1 initial + 1 after real click (NOT 4!)
        self.assertEqual(len(snap_calls), 2)

    async def test_universal_type_rejects_non_editable_button_with_hint(self):
        """Typing into a button (like Open history flyout) must be rejected with a text-box hint."""
        ag = agent.Agent("พิมพ์สรุปลงช่องข้อความ", _ScriptedProvider([]), lambda _s: None, internal=None)
        elements = [
            agent.Element(100, 100, "button", "Open history flyout"),
            agent.Element(300, 300, "document", "Text editor"),
        ]
        mcp = _FakeMCP([])
        outcome = await ag._step_type(mcp, {"do": "type", "id": 1, "text": "hello"}, elements[0], elements, "Notepad")
        self.assertIn("not a text box", outcome)
        self.assertIn("Text editor", outcome)
        self.assertEqual(mcp.calls, [])

    def test_universal_risky_allows_harmless_tab_titles_but_blocks_risky_buttons(self):
        """A tab named 'รายการซื้อของ' must NOT abort, while a button named 'ซื้อเลย' MUST abort."""
        ag = agent.Agent("สลับแท็บ", _ScriptedProvider([]), lambda _s: None, internal=None)
        tab = agent.Element(120, 40, "tab item", "รายการซื้อของ นม ไข่. Modified.")
        btn = agent.Element(200, 200, "button", "ซื้อเลย")
        secret = agent.Element(200, 260, "tab item", "Password reset")
        ag.check_target([120, 40], [tab], tab)  # Should NOT raise
        with self.assertRaises(agent.DesktopError):
            ag.check_target([200, 200], [btn], btn)
        with self.assertRaises(agent.DesktopError):
            ag.check_target([200, 260], [secret], secret)

    def test_universal_multistep_app_commands_route_to_agent(self):
        """Multi-step 'เปิด <app> <action>...' must route to Agent, never Command('missing', ...)."""
        from fairy import desktop_control
        from fairy.apps import App

        apps = [App("Paint", "p"), App("Calculator", "c")]
        for q in (
            "เปิดโปรแกรม Paint เลือกสีน้ำเงินแล้ววาดรูปสี่เหลี่ยมตรงกลางหน้ากระดาษ",
            "เปิดโปรแกรม Paint เลือกสีแดง",
            "เปิดโปรแกรม วาดภาพ เลือกสีน้ำเงินแล้ววาดรูป",
        ):
            plan = desktop_control.command(q, apps=apps)
            self.assertIsNotNone(plan, q)
            self.assertEqual(plan.action, "agent", q)

    def test_thai_ui_map_highlights_english_controls(self):
        """Thai commands like สีน้ำเงิน/สี่เหลี่ยม/บวก must highlight English UIA buttons with ★."""
        tokens = agent.goal_tokens("เปิด Paint เลือกสีน้ำเงินแล้ววาดสี่เหลี่ยม")
        self.assertIn("blue", tokens)
        self.assertIn("rectangle", tokens)
        elements = [
            agent.Element(100, 100, "button", "Blue"),
            agent.Element(200, 100, "button", "Rectangle"),
            agent.Element(300, 100, "button", "Help"),
        ]
        text = agent.describe("Paint", [], elements, goal="เปิด Paint เลือกสีน้ำเงินแล้ววาดสี่เหลี่ยม")
        self.assertIn('1. button "Blue" @100,100 ★', text)
        self.assertIn('2. button "Rectangle" @200,100 ★', text)
        self.assertNotIn('3. button "Help" @300,100 ★', text)

    def test_compact_describe_and_screen_diff_note(self):
        """Long labels are compacted to save tokens and screen_diff_note reports real UI diffs."""
        long_name = "A" * 120
        elements = [agent.Element(50, 50, "button", long_name, note="B" * 100)]
        desc = agent.describe("Chrome", [], elements)
        self.assertNotIn(long_name, desc)
        self.assertIn("…", desc)

        prev = (("button", "50", ""),)
        self.assertIn("active window changed", agent.screen_diff_note("Calculator", prev, "Notepad", elements))
        self.assertIn("unchanged", agent.screen_diff_note("Calculator", prev, "Calculator", [agent.Element(1, 1, "button", "50")]))
        self.assertIn("now visible", agent.screen_diff_note("Calculator", prev, "Calculator", [agent.Element(1, 1, "text", "75")]))

    def test_set_of_mark_draws_numbered_badges_on_screenshot(self):
        """vision.screenshot_jpeg draws Set-of-Mark red badges when marks and bounds are provided."""
        import base64
        from PySide6.QtCore import QBuffer, QIODevice
        from PySide6.QtGui import QColor, QGuiApplication, QImage
        from fairy import vision

        app = QGuiApplication.instance() or QGuiApplication([])
        self.assertIsNotNone(app)
        img = QImage(640, 360, QImage.Format.Format_RGB32)
        img.fill(QColor(240, 240, 240))
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        payload = {"content": [{"type": "image", "mimeType": "image/png", "data": base64.b64encode(bytes(buf.data())).decode()}]}

        plain = vision.screenshot_jpeg(payload, grid=False)
        marked = vision.screenshot_jpeg(payload, grid=True, marks=[(1, 320, 180), (2, 100, 80)], bounds=(0, 0, 640, 360))
        self.assertIsNotNone(plain)
        self.assertIsNotNone(marked)
        self.assertNotEqual(plain[0], marked[0])
        # Verify red badge pixel exists near (320, 180)
        out_img = QImage.fromData(marked[0])
        has_red = any(
            out_img.pixelColor(x, y).red() > 160 and out_img.pixelColor(x, y).blue() < 100
            for x in range(310, 330)
            for y in range(170, 190)
        )
        self.assertTrue(has_red)

    def test_last_click_ring_drawn_on_screenshot(self):
        """vision.screenshot_jpeg draws a bright green target ring at last_point."""
        import base64
        from PySide6.QtCore import QBuffer, QIODevice
        from PySide6.QtGui import QColor, QGuiApplication, QImage
        from fairy import vision

        app = QGuiApplication.instance() or QGuiApplication([])
        self.assertIsNotNone(app)
        img = QImage(640, 360, QImage.Format.Format_RGB32)
        img.fill(QColor(30, 30, 30))
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        payload = {"content": [{"type": "image", "mimeType": "image/png", "data": base64.b64encode(bytes(buf.data())).decode()}]}

        marked = vision.screenshot_jpeg(payload, grid=False, bounds=(0, 0, 640, 360), last_point=(320, 180))
        self.assertIsNotNone(marked)
        out_img = QImage.fromData(marked[0])
        has_green = any(
            out_img.pixelColor(x, y).green() > 180 and out_img.pixelColor(x, y).red() < 80
            for x in range(305, 336)
            for y in range(165, 196)
        )
        self.assertTrue(has_green)

    def test_screen_state_pins_calculator_display_readout(self):
        """Windows Calculator 'Display is ...' readout must survive MAX_ELEMENTS trimming."""
        buttons = [
            f'    │   ├── ({40 + (i % 5) * 60},{180 + (i // 5) * 50}) button "Key{i}"'
            for i in range(45)
        ]
        display = ['    │   ├── (200,80) text "Display is 100"']
        snap = _snapshot("Calculator", [], buttons + display)
        _, _, elements = agent.screen_state(snap, goal="คำนวณ 25 * 4")
        names = [e.name for e in elements]
        self.assertIn("Display is 100", names)

    async def test_observe_auto_skips_slow_snapshot_app_into_vision_mode(self):
        """When Windows-MCP Snapshot exceeds SLOW_SNAPSHOT_SECONDS, subsequent turns skip Snapshot and set look=True."""
        from types import SimpleNamespace

        self.addCleanup(agent._SLOW_SNAPSHOT_APPS.clear)
        agent._SLOW_SNAPSHOT_APPS.clear()

        class _SlowMCP:
            def __init__(self):
                self.calls = 0

            async def call(self, name, **_kwargs):
                self.calls += 1
                return {
                    "content": [
                        {
                            "type": "text",
                            "text": _snapshot(
                                "HeavyIDE - Antigravity",
                                [],
                                ['    │   ├── (100,100) button "Run"'],
                            ),
                        }
                    ]
                }

        mcp = _SlowMCP()
        provider = SimpleNamespace(can_see=True)
        ag = agent.Agent(
            "คลิก Run",
            provider,
            lambda _s: None,
            internal=None,
            pace=lambda: 0.2,
        )
        ag.bounds = (0, 0, 1920, 1080)

        # Simulate a slow 3.2s Snapshot on turn 1
        ticks = iter([100.0, 103.2, 103.2, 105.0, 105.0])
        with (
            patch.object(agent.time, "monotonic", side_effect=lambda: next(ticks)),
            patch.object(agent.uia, "enabled", return_value=True),
            patch.object(agent.uia, "_foreground_title", return_value="HeavyIDE - Antigravity"),
        ):
            first = await ag.observe(mcp)
            self.assertIn("HeavyIDE - Antigravity", first)
            self.assertEqual(mcp.calls, 1)
            self.assertIn(agent.uia._app_key("HeavyIDE - Antigravity"), agent._SLOW_SNAPSHOT_APPS)

            # Turn 2 on the same heavy app must skip Windows-MCP Snapshot and request Vision (look=True)
            ag.look = False
            second = await ag.observe(mcp)
            self.assertEqual(mcp.calls, 1)
            self.assertTrue(ag.look)
            self.assertIn("HeavyIDE - Antigravity", second)


if __name__ == "__main__":
    unittest.main()
