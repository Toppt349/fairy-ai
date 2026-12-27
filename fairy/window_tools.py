"""Quick Tools menu, Command Palette, Live Canvas, Drop Magic, Daily Briefing, and MCP wiring.

Kept separate from window.py so new tool shortcuts and dialogs do not bloat MainWindow.
"""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QPoint, QSize
from PySide6.QtWidgets import QFileDialog, QMenu

from . import (
    audio_summary,
    backup,
    briefing,
    canvas,
    copilot_guide,
    copilot_overlay,
    drop_magic,
    features,
    nav_order,
)
from .ai_cursor import physical_to_logical
from .icons import icon
from .mcp_ui import McpDialog
from .palette import CommandPalette, PaletteItem
from .widgets import button


def export_backup_dialog(window) -> bool:
    """Export a safe credential-free .zip backup of chats, memories, and routines."""
    en = window.t.language == "en"
    dest, _ = QFileDialog.getSaveFileName(
        window,
        window.t("tool_backup"),
        str(Path.home() / "Desktop" / backup.default_backup_name()),
        "Backup Zip (*.zip)" if en else "ไฟล์สำรองข้อมูล (*.zip)",
    )
    if not dest:
        return False
    try:
        manifest = backup.export_backup(Path(window.store.path), Path(dest))
    except Exception as exc:  # noqa: BLE001
        msg = window.t("backup_failed", value=str(exc)[:120])
        window.status.setText(msg)
        if hasattr(window, "island"):
            window.island.say_notice(msg)
        return False
    count = int(manifest.get("conversations", 0))
    msg = window.t("backup_saved", count=count)
    window.status.setText(msg)
    if hasattr(window, "island"):
        window.island.say_notice(msg)
    return True


def briefing_text(window) -> str:
    """Build Fairy's local daily briefing (no model call, no network)."""
    return briefing.build(
        window.store,
        inner=getattr(window, "inner", None),
        language=window.t.language,
    )


def show_briefing(window) -> None:
    """Display the local daily briefing directly in the active chat."""
    label_text = "Daily Briefing" if window.t.language == "en" else "สรุปประจำวัน"
    window.send(quick_prompt=label_text, looked=True, local_text=briefing_text(window))


def show_features(window) -> None:
    """Display Fairy's live feature guide directly in the active chat (no model call)."""
    label_text = "What can Fairy do?" if window.t.language == "en" else "Fairy มีฟีเจอร์อะไรบ้าง"
    guide = features.guide_markdown(window.store, window.t.language)
    window.send(quick_prompt=label_text, looked=True, local_text=guide)


def copilot_enabled(window) -> bool:
    return window.store.preference("copilot_mode", "0") == "1"


def duplex_enabled(window) -> bool:
    return window.store.preference("voice_duplex", "0") == "1"


def toggle_duplex(window) -> bool:
    """Toggle Full-Duplex voice mode (instant barge-in + streaming TTS + live Co-Pilot voice steering)."""
    new_state = not duplex_enabled(window)
    window.store.set_preference("voice_duplex", "1" if new_state else "0")
    if new_state:
        if window.store.preference("voice_follow", "1") != "1":
            window.store.set_preference("voice_follow", "1")
    voice = getattr(window, "voice", None)
    if voice is not None and voice.process and voice.armed:
        voice.start(True)
    msg = window.t("duplex_on" if new_state else "duplex_off")
    window.status.setText(msg)
    if hasattr(window, "island"):
        window.island.say_notice(msg)
    return new_state


def run_copilot_guide(window, target: str) -> str:
    """Scan the visible window (read-only), frame what was found on the screen, and return a short reply."""
    win_title, elements = copilot_guide.scan_visible_elements()
    matches = copilot_guide.match_elements(target, elements, limit=3)
    if matches:
        if getattr(window, "copilot_overlay", None) is None:
            window.copilot_overlay = copilot_overlay.CopilotOverlay()
        window.copilot_overlay.motion = window.motion_enabled
        callouts = copilot_guide.build_callouts(matches, physical_to_logical=physical_to_logical)
        window.copilot_overlay.show_callouts(callouts, duration_ms=6000)
    return copilot_guide.format_guide_reply(target, matches, win_title, window.t.language)


LIVE_SESSION_PREFS = (
    ("copilot_mode", "0"),
    ("voice_duplex", "0"),
    ("voice_follow", "1"),
    ("voice_auto", "0"),
    ("voice_tts", "0"),
)
LIVE_KEPT = "live_session_kept"  # The user's own values of these while a live session has them on


def restore_live_settings(store) -> None:
    """Put back what a live session switched on. Also at the start: Fairy may have been closed, or have ended, during one."""
    kept = store.preference(LIVE_KEPT, "never")
    if kept == "never":  # Before 2026-12-24 nothing put them back: all five still on is such a leftover
        left_on = all(store.preference(key) == "1" for key, _ in LIVE_SESSION_PREFS)
        kept = json.dumps(dict(LIVE_SESSION_PREFS)) if left_on else "{}"
    if kept:
        for key, value in json.loads(kept).items():
            store.set_preference(key, value)
        store.set_preference(LIVE_KEPT, "")


def live_session_active(window) -> bool:
    return bool(getattr(window, "_live_session_active", False))


def live_control(window) -> bool:
    """The live assistant takes orders for the screen: the Island stays out of the way."""
    return live_session_active(window) and getattr(window, "control_only", False)


def live_muted(window) -> bool:
    """The live assistant answers in words on the screen only."""
    return live_session_active(window) and window.store.preference("live_mute") == "1"


def toggle_live_mute(window) -> None:
    """Stop the live assistant's voice at once, or let it speak again; the microphone goes on listening."""
    if not live_session_active(window):
        return
    muted = not live_muted(window)
    window.store.set_preference("live_mute", "1" if muted else "0")
    if muted:
        window.voice.stop_speaking()
    if window.gemini_live_worker is not None:
        window.gemini_live_worker.set_silent(muted)
        if muted:
            from . import window_live

            window_live.show_live_words(window)
    sync_live_button(window)
    window.island.sync()
    window.status.setText(window.t("live_muted" if muted else "live_unmuted"))


def speaks(window) -> bool:
    """Fairy says her answers aloud."""
    if live_session_active(window):
        return not live_muted(window)
    return "1" in (window.store.preference("voice_tts"), window.store.preference("voice_read_all"))


def speaks_typed(window) -> bool:
    """Answers to typed questions are spoken too; while the voice is off, that wish waits as "later"."""
    return window.store.preference("voice_read_all") in ("1", "later")


def set_speech(window, on: bool, typed: bool) -> None:
    """The one switch for Fairy's voice: off stops her at once, and the microphone goes on listening.

    A live session has a switch of its own; what was chosen for other times stays as it is."""
    if live_session_active(window):
        if on != speaks(window):
            toggle_live_mute(window)
        return
    window.store.set_preference("voice_tts", str(int(on)))
    window.store.set_preference("voice_read_all", "0" if not typed else "1" if on else "later")
    if not on:
        window.voice.stop_speaking()
    window.island.sync()
    window.status.setText(window.t("live_unmuted" if on else "speech_off"))


def toggle_speech(window) -> None:
    set_speech(window, not speaks(window), speaks_typed(window))


def sync_live_button(window) -> None:
    btn = getattr(window, "live_button", None)
    if btn is None:
        return
    active = live_session_active(window)
    btn.blockSignals(True)
    btn.setChecked(active)
    btn.setText(window.t("live_session_btn_on" if active else "live_session_btn"))
    btn.setToolTip(window.t("live_session_tip"))
    btn.setAccessibleName(window.t("tool_live_session"))
    if active:
        btn.setStyleSheet(
            f"color: {window.colors.accent}; font-weight: 600; "
            f"border: 1px solid {window.colors.accent}; border-radius: 9px; padding: 2px 9px;"
        )
    else:
        btn.setStyleSheet("")
    btn.blockSignals(False)
    muted = live_muted(window)
    window.live_sound.setVisible(active)
    window.live_sound.setText(window.t("live_sound_on" if muted else "live_sound_off"))
    window.live_sound.setToolTip(window.t("live_sound_on_tip" if muted else "live_sound_off_tip"))
    window.live_sound.setIcon(
        icon("mute" if muted else "volume", window.colors.accent if muted else window.colors.muted, 18, window.devicePixelRatioF())
    )
    window.fit_strip()


def move_live_session(window, control: bool) -> None:
    """The Chat or Control button during a live session: go on listening in that mode."""
    prev = window._live_session_prev or {}
    home, mic = prev.get("_control", False), prev.get("_start_mic", False)
    window._live_session_prev = {**prev, "_control": control}
    toggle_live_session(window)  # Ends in the wanted mode
    toggle_live_session(window, start_mic=mic, control=control)
    window._live_session_prev["_control"] = home
    window._live_session_prev["_mic_was_armed"] = prev.get("_mic_was_armed", False)


def toggle_live_session(window, *, start_mic: bool = True, control: bool | None = None) -> bool:
    """1-click Live Co-Pilot session: controls the screen by voice, and restores everything on off.

    `control` None: control the screen when Windows control is allowed, else stay in the mode in use.
    """
    store = window.store
    voice = getattr(window, "voice", None)
    if not live_session_active(window):
        was_control = bool(getattr(window, "control_only", False))
        if control is None:
            control = was_control or store.preference("desktop_control") == "1"
        if control != was_control:
            window.select_input_mode(control)
        prev = {key: store.preference(key, default) for key, default in LIVE_SESSION_PREFS}
        store.set_preference(LIVE_KEPT, json.dumps(prev))
        prev["_mic_was_armed"] = bool(voice is not None and voice.process and voice.armed)
        prev["_control"], prev["_start_mic"] = was_control, start_mic
        window._live_session_prev = prev
        for key, _ in LIVE_SESSION_PREFS:
            store.set_preference(key, "1")
        window._live_session_active = True
        if start_mic and voice is not None:
            from . import window_live
            from .core import Provider

            if (
                store.preference(window_live.ENGINE, "") == "gemini"
                if getattr(window, "control_only", False)
                else getattr(getattr(window, "profile", None), "provider", None) is Provider.GEMINI
            ) and store.preference("web_mode", "auto") != "offline":
                if getattr(window, "gemini_live_worker", None) is not None:
                    voice.stop()
                    window._live_session_cloud = True
                    sync_live_button(window)
                    return True
                if window_live.toggle_gemini_live(window, realtime=True):
                    sync_live_button(window)
                    return True
            window_live.listen_here(window)
        sync_live_button(window)
        msg = window.t("mode_chat_hint")
        if window.control_only:
            msg = window.t("live_control_on", model=window.profile.model or window.t("unconfigured"))
        window.status.setText(msg)
        if hasattr(window, "island"):
            window.island.say_notice(msg)
        return True

    prev = getattr(window, "_live_session_prev", None) or {}
    restore_live_settings(store)
    window._live_session_active = False
    cloud = getattr(window, "_live_session_cloud", False)
    window._live_session_cloud = False
    if cloud:
        from . import window_live

        window_live.stop_gemini_live(window)
    window.pending_steer = None
    worker = getattr(window, "worker", None)
    if worker and worker.desktop:
        worker.cancel()
    window._live_session_prev = None
    if getattr(window, "copilot_overlay", None) is not None:
        window.copilot_overlay.clear()
    if getattr(window, "takeover_timer", None) is not None:
        window.takeover_timer.stop()
    if voice is not None:
        voice.stop_speaking()
        if not prev.get("_mic_was_armed") and voice.process:
            voice.stop()
        elif (voice.process and voice.armed) or (cloud and prev.get("_mic_was_armed")):
            voice.start(True)
    home = prev.get("_control")
    if home is not None and home != window.control_only:
        window.select_input_mode(home)
    sync_live_button(window)
    msg = window.t("live_session_off")
    window.status.setText(msg)
    if hasattr(window, "island"):
        window.island.say_notice(msg)
    return False


def copilot_speed(window) -> str:
    return window.store.preference("copilot_speed", "normal")


def copilot_speed_label(mode: str, en: bool) -> str:
    labels = {
        "fast": ("Fastest" if en else "เร็วสุด"),
        "slow": ("Slow" if en else "ช้า"),
        "normal": ("Normal" if en else "ปกติ"),
    }
    return labels.get(mode, labels["normal"])


def set_copilot_speed(window, mode: str) -> str:
    """Update Co-Pilot execution speed live (takes effect on the next step without cancelling)."""
    clean = mode if mode in copilot_guide.SPEED_FACTORS else "normal"
    window.copilot_speed = clean
    window.store.set_preference("copilot_speed", clean)
    msg = window.t(f"copilot_speed_{clean}")
    window.status.setText(msg)
    if hasattr(window, "island"):
        window.island.say_notice(msg)
    return clean


def cycle_copilot_speed(window) -> str:
    cur = copilot_speed(window)
    order = copilot_guide.SPEED_ORDER
    nxt = order[(order.index(cur) + 1) % len(order)] if cur in order else "fast"
    return set_copilot_speed(window, nxt)


def toggle_copilot(window) -> bool:
    """Toggle Live Co-Pilot mode (on-screen callout overlays + mid-task steering)."""
    new_state = not copilot_enabled(window)
    window.store.set_preference("copilot_mode", "1" if new_state else "0")
    if not new_state and getattr(window, "copilot_overlay", None) is not None:
        window.copilot_overlay.clear()
    if not new_state and getattr(window, "ai_cursor", None) is not None:
        window.ai_cursor.say("")
    notice = window.t("copilot_on" if new_state else "copilot_off")
    window.status.setText(notice)
    window.island.say_notice(notice, 5000)
    return new_state


def pick_audio_to_summarize(window) -> None:
    """Open a file picker for audio recordings, attach the file, and prefill a simple-summary prompt."""
    en = window.t.language == "en"
    patterns = " ".join("*" + s for s in sorted(audio_summary.AUDIO_SUFFIXES))
    title = window.t("tool_audio_summary")
    files, _ = QFileDialog.getOpenFileNames(window, title, "", f"Audio ({patterns})")
    if not files:
        return
    window.take_files(files)
    prompt = (
        "Summarize this audio file clearly and simply: "
        "1) 2-3 line TL;DR, 2) key points with timestamps, "
        "3) decisions & action items, 4) plain explanation of any technical terms."
        if en
        else (
            "ช่วยสรุปไฟล์เสียงที่แนบมานี้ให้อ่านเข้าใจง่ายที่สุด แบ่งเป็น "
            "1) สรุปสั้น ๆ 2-3 บรรทัด 2) ประเด็นสำคัญเป็นข้อ ๆ พร้อมช่วงเวลา "
            "3) ข้อสรุป/สิ่งที่ต้องทำต่อ 4) อธิบายศัพท์ยากให้เข้าใจง่าย"
        )
    )
    window.prefill_prompt(prompt)


def open_mcp_dialog(window) -> None:
    """Open the external MCP server management dialog."""
    dialog = McpDialog(window)
    dialog.exec()


def _open_conversation(window, conversation_id: int) -> None:
    """Switch the active chat to `conversation_id` when idle."""
    if getattr(window, "worker", None) is not None:
        return
    if window.conversation != conversation_id:
        window.clear_chat_followups()
        window.conversation = conversation_id
    window.status.clear()
    window.refresh_history()
    window.render_chat()
    window.refresh_controls()


def build_palette_items(window) -> list[PaletteItem]:
    """Collect Command Palette entries from sidebar routes, quick tools, and recent chats."""
    en = window.t.language == "en"
    items: list[PaletteItem] = []

    cat_page = "Pages" if en else "หน้า"
    for route, btn in window.nav.items():
        title = (getattr(btn, "full_text", "") or btn.text()).strip() or route
        glyph = getattr(btn, "icon_name", None) or nav_order.ICONS.get(route, "spark")
        items.append(
            PaletteItem(
                category=cat_page,
                title=title,
                subtitle=route,
                glyph=glyph,
                handler=lambda r=route: window.navigate(r),
                keywords=f"{route} {title}",
            )
        )

    cat_tool = "Quick Tools" if en else "เครื่องมือด่วน"
    quick_tools = (
        (
            window.t("tool_live_session")
            + (
                (" (ON)" if live_session_active(window) else "")
                if en
                else (" (เปิดอยู่)" if live_session_active(window) else "")
            ),
            "Co-Pilot + Full-Duplex + Mic in 1 click"
            if en
            else "เปิด Co-Pilot + คุยสด + ไมค์ ครบชุดในคลิกเดียว",
            "spark",
            lambda: toggle_live_session(window),
            "live session skydive copilot duplex voice ผู้ช่วยสด คุยสด คลิกเดียว",
        ),
        (
            window.t("tool_gemini_live")
            + (
                (" (ON)" if getattr(window, "gemini_live_worker", None) is not None else "")
                if en
                else (" (เปิดอยู่)" if getattr(window, "gemini_live_worker", None) is not None else "")
            ),
            "WebSocket 720p screen + tools" if en else "สตรีมจอ 720p ผ่าน WebSocket + วาดชี้เป้า",
            "spark",
            lambda: window.toggle_gemini_live(),
            "gemini live skydive websocket realtime สด วิดีโอ",
        ),
        (
            "New Chat" if en else "แชตใหม่",
            "Ctrl+N",
            "plus",
            window.new_chat,
            "new chat แชตใหม่",
        ),
        (
            window.t("settings_short"),
            "Ctrl+,",
            "settings",
            window.open_settings,
            "settings ตั้งค่า preferences",
        ),
        (
            window.t("tool_briefing"),
            "Daily briefing" if en else "สรุปประจำวัน",
            "activity",
            lambda: show_briefing(window),
            "briefing daily สรุปประจำวัน",
        ),
        (
            window.t("tool_audio_summary"),
            "Transcribe & summarize MP3/WAV/M4A locally"
            if en
            else "ถอดเสียงในเครื่องและสรุปให้เข้าใจง่าย",
            "voice",
            lambda: pick_audio_to_summarize(window),
            "audio summary mp3 wav m4a transcribe สรุปไฟล์เสียง ถอดเสียง ประชุม",
        ),
        (
            window.t("tool_flowchart"),
            "Visual flowchart + plan table in chat"
            if en
            else "วาดผังงาน Flowchart พร้อมตารางแผนในแชต",
            "spark",
            lambda: window.prefill_prompt(
                "Create a flowchart and plan table for "
                if en
                else "ช่วยวาดผังงาน (Flowchart) พร้อมตารางแผนงานเรื่อง "
            ),
            "flowchart diagram roadmap timeline plan table ผังงาน แผนตาราง โรดแมป แผนผัง",
        ),
        (
            window.t("tool_features"),
            "Capabilities" if en else "ความสามารถทั้งหมด",
            "spark",
            lambda: show_features(window),
            "features capabilities help ฟีเจอร์ ความสามารถ ทำอะไรได้บ้าง",
        ),
        (
            window.t("tool_copilot")
            + (
                (" (ON)" if copilot_enabled(window) else " (OFF)")
                if en
                else (" (เปิด)" if copilot_enabled(window) else " (ปิด)")
            ),
            "Live overlay + steer" if en else "ชี้เป้าสด + เปลี่ยนคำสั่งกลางทาง",
            "desktop",
            lambda: toggle_copilot(window),
            "copilot skydive live overlay steer ผู้ช่วยสด ชี้เป้า",
        ),
        (
            f"{window.t('tool_copilot_speed')} ({copilot_speed_label(copilot_speed(window), en)})",
            "Normal / Fastest / Slow" if en else "ปกติ / เร็วสุด / ช้า (สั่งเร่งกลางงานได้)",
            "desktop",
            lambda: cycle_copilot_speed(window),
            "copilot speed fast slow normal เร่ง ความเร็ว เร็วสุด ช้าลง",
        ),
        (
            window.t("tool_duplex")
            + (
                (" (ON)" if duplex_enabled(window) else " (OFF)")
                if en
                else (" (เปิด)" if duplex_enabled(window) else " (ปิด)")
            ),
            "Barge-in + streaming TTS" if en else "พูดสวนทับเสียง + พูดไปพร้อมคิด",
            "voice",
            lambda: toggle_duplex(window),
            "duplex barge-in live voice streaming พูดแทรก คุยสด เสียง",
        ),
        (
            window.t("tool_mcp"),
            "MCP",
            "wrench",
            lambda: open_mcp_dialog(window),
            "mcp server tools",
        ),
        (
            window.t("tool_backup"),
            "Backup .zip (no API keys)" if en else "สำรองข้อมูล .zip (ไม่รวมคีย์ API)",
            "file",
            lambda: export_backup_dialog(window),
            "backup export zip สำรองข้อมูล ส่งออก",
        ),
        (
            window.t("tool_canvas"),
            "HTML / SVG",
            "spark",
            lambda: open_last_canvas(window),
            "canvas html svg preview พรีวิว",
        ),
        (
            window.t("attach"),
            "Files" if en else "แนบไฟล์",
            "attach",
            window.attach_text,
            "attach file แนบไฟล์",
        ),
        (
            window.t("tool_screen"),
            "Screen" if en else "หน้าจอ",
            "desktop",
            window.ask_screen,
            "screen screenshot หน้าจอ",
        ),
    )
    for title, subtitle, glyph, handler, keywords in quick_tools:
        items.append(
            PaletteItem(
                category=cat_tool,
                title=title,
                subtitle=subtitle,
                glyph=glyph,
                handler=handler,
                keywords=keywords,
            )
        )

    cat_chat = "Recent Chats" if en else "แชตล่าสุด"
    try:
        recent = list(window.store.conversations())[:15]
    except Exception:
        recent = []
    for conv in recent:
        items.append(
            PaletteItem(
                category=cat_chat,
                title=conv.title,
                subtitle="Open chat" if en else "เปิดแชตนี้",
                glyph="chat",
                handler=lambda cid=conv.id: _open_conversation(window, cid),
                keywords=f"chat {conv.title}",
            )
        )
    return items


def open_palette(window) -> CommandPalette:
    """Open the Ctrl+K Command Palette with routes, quick tools, and recent conversations."""
    dialog = CommandPalette(window, build_palette_items(window))
    dialog.exec()
    return dialog


def latest_canvas_artifact(window) -> canvas.Artifact | None:
    """Extract an HTML/SVG artifact from the latest assistant reply in the active chat."""
    conv_id = getattr(window, "conversation", None)
    if conv_id is None:
        return None
    try:
        messages = window.store.messages(conv_id)
    except Exception:
        return None
    for msg in reversed(messages):
        if getattr(msg, "role", None) == "assistant":
            return canvas.extract_artifact(getattr(msg, "content", ""))
    return None


def open_last_canvas(window) -> canvas.CanvasDialog | None:
    """Open Live Canvas for the latest assistant HTML/SVG block, or show a status notice."""
    artifact = latest_canvas_artifact(window)
    if artifact is None:
        notice = window.t("canvas_none")
        if hasattr(window, "status") and window.status is not None:
            window.status.setText(notice)
        return None
    dialog = canvas.CanvasDialog(window, artifact)
    dialog.exec()
    return dialog


def refresh_drop_suggestions(window) -> list[drop_magic.DropAction]:
    """Populate `window.drop_magic_bar` with 1-click prefill chips for attached files."""
    bar = getattr(window, "drop_magic_bar", None)
    if bar is None:
        return []
    layout = bar.layout()
    while layout.count():
        item = layout.takeAt(0)
        if item.widget() is not None:
            item.widget().deleteLater()

    paths = [a.path or a.name for a in getattr(window, "attachments", ())]
    actions = drop_magic.suggest_actions(paths, window.t.language)
    if not actions:
        bar.setVisible(False)
        return []

    dpr = window.devicePixelRatioF()
    accent = window.colors.accent
    for action in actions:
        chip = button(action.label, quick=True)
        chip.setIcon(icon(action.glyph, accent, 15, dpr))
        chip.setIconSize(QSize(15, 15))
        chip.setToolTip(action.prompt)
        chip.setAccessibleName(action.label)
        chip.clicked.connect(lambda _=False, prompt=action.prompt: window.prefill_prompt(prompt))
        layout.addWidget(chip)
    layout.addStretch()
    bar.setVisible(True)
    return actions


def open_tools_menu(window) -> None:
    """Compact 6-row Quick Tools menu with grouped submenus so the popup stays clean."""
    menu = QMenu(window)
    dpr = window.devicePixelRatioF()
    muted = window.colors.muted
    en = window.t.language == "en"

    def add_action(target_menu: QMenu, glyph: str, text: str, handler) -> None:
        act = target_menu.addAction(icon(glyph, muted, 16, dpr), text)
        act.triggered.connect(lambda _=False, fn=handler: fn())

    # 3 most-used direct actions
    add_action(menu, "attach", window.t("attach"), window.attach_text)
    add_action(menu, "desktop", window.t("tool_screen"), window.ask_screen)
    add_action(menu, "activity", window.t("tool_briefing"), lambda: show_briefing(window))
    menu.addSeparator()

    # Submenu 1: Create & Assist
    create_menu = menu.addMenu(icon("spark", muted, 16, dpr), window.t("tool_group_create").replace("&", "&&"))
    add_action(
        create_menu,
        "voice",
        window.t("tool_audio_summary"),
        lambda: pick_audio_to_summarize(window),
    )
    add_action(
        create_menu,
        "web",
        window.t("tool_translate"),
        lambda: window.prefill_prompt(
            "Translate this screen to English" if en else "ช่วยแปลหน้าจอนี้เป็นไทย"
        ),
    )
    add_action(
        create_menu,
        "spark",
        window.t("tool_flowchart"),
        lambda: window.prefill_prompt(
            "Create a flowchart and plan table for "
            if en
            else "ช่วยวาดผังงาน (Flowchart) พร้อมตารางแผนงานเรื่อง "
        ),
    )
    add_action(
        create_menu,
        "edit",
        window.t("tool_deck"),
        lambda: window.prefill_prompt("Make a presentation about " if en else "ทำสไลด์เรื่อง "),
    )
    add_action(
        create_menu,
        "spark",
        window.t("tool_image"),
        lambda: window.prefill_prompt("Generate an image of " if en else "วาดรูป "),
    )
    add_action(
        create_menu,
        "search",
        window.t("tool_search"),
        lambda: window.prefill_prompt("Search the web for " if en else "ช่วยหาข้อมูลเรื่อง "),
    )
    add_action(
        create_menu,
        "memory",
        window.t("tool_memory"),
        lambda: window.prefill_prompt("Remember that " if en else "จำไว้ว่า "),
    )
    create_menu.addSeparator()
    add_action(create_menu, "spark", window.t("tool_canvas"), lambda: open_last_canvas(window))

    # Submenu 2: Quick Controls & Advanced
    adv_menu = menu.addMenu(icon("wrench", muted, 16, dpr), window.t("tool_group_advanced").replace("&", "&&"))
    add_action(
        adv_menu,
        "desktop",
        f"{window.t('tool_copilot_speed')} · {copilot_speed_label(copilot_speed(window), en)}",
        lambda: cycle_copilot_speed(window),
    )
    add_action(
        adv_menu,
        "desktop",
        window.t("tool_copilot")
        + (
            " · เปิดอยู่"
            if copilot_enabled(window) and not en
            else (" · ON" if copilot_enabled(window) else "")
        ),
        lambda: toggle_copilot(window),
    )
    add_action(
        adv_menu,
        "voice",
        window.t("tool_duplex")
        + (
            " · เปิดอยู่"
            if duplex_enabled(window) and not en
            else (" · ON" if duplex_enabled(window) else "")
        ),
        lambda: toggle_duplex(window),
    )
    adv_menu.addSeparator()
    add_action(adv_menu, "web", window.t("tool_browser"), window.open_browser)
    add_action(
        adv_menu,
        "spark",
        window.t("tool_gemini_live")
        + (
            " · เปิดอยู่"
            if getattr(window, "gemini_live_worker", None) is not None and not en
            else (" · ON" if getattr(window, "gemini_live_worker", None) is not None else "")
        ),
        lambda: window.toggle_gemini_live(),
    )
    add_action(adv_menu, "wrench", window.t("tool_mcp"), lambda: open_mcp_dialog(window))
    add_action(adv_menu, "file", window.t("tool_backup"), lambda: export_backup_dialog(window))
    add_action(adv_menu, "spark", window.t("tool_features"), lambda: show_features(window))

    menu.addSeparator()
    add_action(menu, "search", window.t("tool_palette"), lambda: open_palette(window))
    menu.exec(window.tools_btn.mapToGlobal(QPoint(0, -menu.sizeHint().height() - 6)))
