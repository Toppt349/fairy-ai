"""Gemini Multimodal Live WebSocket controller and Chat MCP bridge wiring helpers.

Extracted from window.py to keep MainWindow lean and make Live confirmation,
credential-safe error handling, and Chat MCP approval gating independently testable.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from PySide6.QtWidgets import QApplication

from . import copilot_overlay, desktop_trainer, displays, live_bridge
from .agent import STEPS
from .core import FairyError, Provider
from .window_tools import live_control, live_muted

ENGINE = "live_engine"  # What the live button uses in Control mode: "" is this PC, "gemini" is Gemini Live
QUOTA_OUT = re.compile(r"quota|exhausted|depleted|\b429\b", re.I)  # Google's reasons; "1011" alone also means a fault of theirs

_SECRET_PATTERNS = (
    # Query-string / key-value credentials (e.g. ?key=AIza..., token=..., api_key=...)
    re.compile(
        r"(?i)\b(api[_-]?key|access[_-]?token|auth[_-]?token|secret|token|key|password|passwd)"
        r"(\s*[=:]\s*)([^\s&;,\"'<>]+)"
    ),
    # Bearer / Basic Authorization headers
    re.compile(r"(?i)\b(Bearer|Basic)(\s+)([A-Za-z0-9._\-~+/]+=*)"),
    # Well-known provider key prefixes (Google AIza, OpenAI/Anthropic sk-, GitHub ghp_/github_pat_, Slack xox*)
    re.compile(r"\bAIza[0-9A-Za-z\-_]{16,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{12,}\b"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b"),
)


def sanitize_error(text: str, *, secrets: Iterable[str] = (), max_len: int = 220) -> str:
    """Remove known secrets and credential-like tokens from error or prompt text."""
    clean = " ".join(str(text or "").split())
    for secret in secrets:
        if secret and len(secret) >= 4:
            clean = clean.replace(secret, "***")
    for pattern in _SECRET_PATTERNS:
        if pattern.groups >= 3:
            clean = pattern.sub(r"\1\2***", clean)
        else:
            clean = pattern.sub("***", clean)
    return clean[:max_len]


def _worker_secrets(worker) -> tuple[str, ...]:
    if worker is None:
        return ()
    api_key = getattr(worker, "_api_key", "")
    return (api_key,) if isinstance(api_key, str) and api_key else ()


def _clear_island_confirmation(window) -> None:
    island = getattr(window, "island", None)
    clear_fn = getattr(island, "clear_confirmation", None) if island is not None else None
    if callable(clear_fn):
        clear_fn()


def build_live_playbook_context(store, *, max_chars: int = 750) -> str:
    """Build a compact, secret-free summary of top verified playbooks for Gemini Live setup."""
    if store is None or not hasattr(store, "desktop_playbooks"):
        return ""
    try:
        rows = store.desktop_playbooks(limit=12)
    except Exception:  # noqa: BLE001
        return ""
    lines = ["Proven Windows playbooks (prefer click_control & chain_actions when matching):"]
    total = len(lines[0])
    for row in rows:
        rec = desktop_trainer.as_record(row)
        if rec is None or not rec.verified or desktop_trainer.contains_secret(rec.goal):
            continue
        steps_preview = " -> ".join(
            f"{s.get('do')}({s.get('name') or s.get('keys') or s.get('text') or ''})"
            for s in rec.steps[:4]
        )
        line = f"- {rec.goal[:70]}: {steps_preview[:95]}"
        if total + len(line) + 1 > max_chars:
            break
        lines.append(line)
        total += len(line) + 1
    return "\n".join(lines) if len(lines) > 1 else ""


def toggle_gemini_live(window, *, realtime=False) -> bool:
    """Start or stop a Gemini Multimodal Live WebSocket session (requires explicit cloud consent)."""
    if getattr(window, "gemini_live_worker", None) is not None:
        stop_gemini_live(window)
        return False
    gem_profile = window.store.profile(Provider.GEMINI)
    try:
        api_key = window.credentials.read(gem_profile)
    except FairyError:
        api_key = ""
    if not api_key:
        msg = window.t("gemini_live_need_key")
        window.status.setText(msg)
        island = getattr(window, "island", None)
        if island is not None:
            island.say_notice(msg)
        return False
    if not window.confirm(
        window.t("gemini_live_consent_title"),
        window.t("gemini_live_consent_body" if getattr(window, "control_only", False) else "live_chat_consent"),
        window.t("allow"),
    ):
        return False
    fps_fn = getattr(window, "_gemini_live_fps", None)
    chat_only = not getattr(window, "control_only", False)
    pb_ctx = "" if chat_only else build_live_playbook_context(getattr(window, "store", None))
    worker = live_bridge.GeminiLiveWorker(
        api_key,
        (
            gem_profile.model
            if "live" in gem_profile.model.lower() and "translate" not in gem_profile.model.lower()
            else ""
        ),
        language=window.t.language,
        chat_only=chat_only,
        allow_control=not chat_only and window.store.preference("desktop_control") == "1",
        require_audio=realtime,
        full_access=not chat_only and window.store.preference("desktop_control") == "1"
        and window.store.preference("desktop_prompt", "0") == "0",
        allowed_displays=displays.choice(window.store.preference("desktop_displays", "all")),
        mic_device=window.store.preference("voice_device", ""),
        fps_fn=fps_fn,
        playbook_context=pb_ctx,
        check_music=window.store.preference("music_island", "1") == "1",
        parent=window,
    )
    worker.user_transcript.connect(window.update_live_transcript)
    worker.ready.connect(
        getattr(window, "_on_gemini_live_ready", None) or (lambda: on_gemini_live_ready(window))
    )
    worker.text_delta.connect(
        getattr(window, "_on_gemini_live_delta", None)
        or (lambda chunk: on_gemini_live_delta(window, chunk))
    )
    worker.turn_done.connect(
        getattr(window, "_on_gemini_live_turn_done", None)
        or (lambda: on_gemini_live_turn_done(window))
    )
    worker.overlay_draw.connect(
        getattr(window, "_on_gemini_live_draw", None)
        or (
            lambda s, x, y, w, h, fx, fy, lbl: on_gemini_live_overlay(
                window, s, x, y, w, h, fx, fy, lbl
            )
        )
    )
    worker.overlay_found.connect(
        getattr(window, "_on_gemini_live_found", None) or (lambda target: on_gemini_live_found(window, target))
    )
    worker.overlay_clear.connect(
        getattr(window, "_on_gemini_live_clear", None) or (lambda: on_gemini_live_clear(window))
    )
    worker.confirm_requested.connect(
        getattr(window, "_on_gemini_live_confirm", None)
        or (lambda summary, risk: on_gemini_live_confirm(window, summary, risk))
    )
    worker.task_requested.connect(
        getattr(window, "_on_gemini_live_task", None) or (lambda goal: on_gemini_live_task(window, goal))
    )
    worker.task_stop.connect(
        getattr(window, "_on_gemini_live_task_stop", None) or (lambda: on_gemini_live_task_stop(window))
    )
    worker.failed.connect(
        getattr(window, "_on_gemini_live_failed", None)
        or (lambda err: on_gemini_live_failed(window, err))
    )
    worker.finished.connect(
        getattr(window, "_on_gemini_live_finished", None)
        or (lambda: on_gemini_live_finished(window))
    )
    if realtime:
        window._live_session_cloud = True
        if getattr(window, "voice", None) is not None:
            window.voice.stop()
    worker.silent = live_muted(window)
    window.gemini_live_worker = worker
    hands = getattr(getattr(window, "camera", None), "hands", None)
    if hands is not None and worker._allow_control:
        hands.mcp_begin()
        worker.finished.connect(hands.mcp_end)
    buf = getattr(window, "_gemini_live_buf", None)
    if buf is not None:
        buf.clear()
    worker.start()
    return True


def stop_gemini_live(window) -> None:
    """Stop any running Gemini Live worker and clear overlay/confirmation state."""
    worker, window.gemini_live_worker = getattr(window, "gemini_live_worker", None), None
    if worker is not None:
        stop_fn = getattr(worker, "stop", None)
        if callable(stop_fn):
            stop_fn()
        wait_fn = getattr(worker, "wait", None)
        if callable(wait_fn):
            wait_fn(1500)
    _clear_island_confirmation(window)
    end_live_words(window)
    buf = getattr(window, "_gemini_live_buf", None)
    if buf is not None:
        buf.clear()
    overlay = getattr(window, "copilot_overlay", None)
    if overlay is not None:
        overlay.clear()
    msg = window.t("gemini_live_off")
    window.status.setText(msg)
    island = getattr(window, "island", None)
    if island is not None:
        island.say_notice(msg)


def on_gemini_live_ready(window) -> None:
    """Announce that the Gemini Live WebSocket session is connected and ready."""
    msg = window.t("gemini_live_on" if getattr(window, "control_only", False) else "mode_chat_hint")
    window.status.setText(msg)
    island = getattr(window, "island", None)
    if island is not None:
        island.say_notice(msg)


def on_gemini_live_delta(window, chunk: str) -> None:
    """Buffer incoming Gemini Live text deltas and forward them to streaming TTS."""
    window._gemini_live_buf.append(chunk)
    voice = getattr(window, "voice", None)
    if voice is not None:
        voice.stream_delta(chunk)
    show_live_words(window, chunk)


def show_live_words(window, chunk="") -> None:
    """While its voice is off, what Gemini Live says is written on the Island: the chat does not hold it."""
    if not live_muted(window) or not window._gemini_live_buf:
        return
    island = window.island
    if window.worker is not None or not island.isVisible():  # A job on the screen shows its own steps there
        window._live_words = False
    elif window._live_words:
        island.append_reply(chunk)
    else:
        window._live_words = True
        island.typed_here = True  # Opens although the chat is in view
        island.begin_reply()
        island.append_reply("".join(window._gemini_live_buf))


def end_live_words(window) -> bool:
    """Leave the finished words on the Island long enough to read them. False when none are there."""
    shown, window._live_words = getattr(window, "_live_words", False), False
    if not shown or window.worker is not None:
        return False
    window.island.finish_reply("complete", tail="", stay=min(15_000, 70 * len("".join(window._gemini_live_buf))))
    return True


def on_gemini_live_turn_done(window) -> None:
    """Flush the completed Gemini Live turn reply to the status bar and Island."""
    reply = "".join(window._gemini_live_buf).strip()
    written = end_live_words(window)
    window._gemini_live_buf.clear()
    if reply:
        island = getattr(window, "island", None)
        spoken = live_control(window) and not live_muted(window)  # Heard: no need to read it over the screen
        if island is not None and not written and not spoken:
            island.say_notice(reply[:180])
        window.status.setText(reply[:140])


def on_gemini_live_overlay(
    window,
    shape: str,
    x: float,
    y: float,
    w: float,
    h: float,
    fx: float,
    fy: float,
    label: str,
) -> None:
    """Render a normalized 0..1000 screen callout on the click-through Copilot overlay."""
    if getattr(window, "closing", False):
        return
    if getattr(window, "copilot_overlay", None) is None:
        window.copilot_overlay = copilot_overlay.CopilotOverlay()
    window.copilot_overlay.motion = window.motion_enabled
    screen = QApplication.primaryScreen()
    geo = screen.geometry() if screen is not None else None
    sw, sh = (geo.width(), geo.height()) if geo is not None else (1920, 1080)
    ox, oy = (geo.left(), geo.top()) if geo is not None else (0, 0)
    callout = copilot_overlay.norm_callout(
        shape,
        x,
        y,
        label,
        screen_w=sw,
        screen_h=sh,
        nw=w,
        nh=h,
        from_nx=fx if fx >= 0 else None,
        from_ny=fy if fy >= 0 else None,
        origin_x=ox,
        origin_y=oy,
    )
    window.copilot_overlay.show_callouts([callout], duration_ms=6000)


def on_gemini_live_found(window, target) -> None:
    """A ring around the real control that Gemini means, on whichever screen it is."""
    if getattr(window, "closing", False):
        return
    on_gemini_live_clear(window)
    window.draw_ar([target], target.name)


def on_gemini_live_clear(window) -> None:
    """Take away what Gemini drew."""
    window.clear_ar()
    overlay = getattr(window, "copilot_overlay", None)
    if overlay is not None:
        overlay.clear()


def on_gemini_live_confirm(window, summary: str, risk_level: str) -> None:
    """Request explicit user confirmation for a risky Gemini Live action.

    Prefers the non-blocking Dynamic Island inline confirmation bar when available
    and visible; falls back to the modal `window.confirm(...)` dialog otherwise.
    """
    worker = getattr(window, "gemini_live_worker", None)
    if worker is None or getattr(window, "closing", False):
        return
    en = getattr(getattr(window, "t", None), "language", "th") == "en"
    island = getattr(window, "island", None)
    ask_fn = getattr(island, "ask_confirmation", None) if island is not None else None
    is_visible_fn = getattr(island, "isVisible", None) if island is not None else None
    island_visible = bool(callable(is_visible_fn) and is_visible_fn())
    if callable(ask_fn) and island_visible:
        ask_fn(
            summary,
            risk_level=risk_level or "medium",
            callback=worker.resolve_confirmation,
        )
        return
    title = f"Confirm risky action ({risk_level})" if en else f"ยืนยันคำสั่งเสี่ยง ({risk_level})"
    approved = bool(window.confirm(title, summary, window.t("allow")))
    worker.resolve_confirmation(approved)


def on_gemini_live_task(window, goal: str) -> None:
    """Run a job from Gemini Live in the Freefall loop, like a request typed in Control mode."""
    live = window.gemini_live_worker
    if live is None or window.closing:
        return
    busy = window.worker is not None
    window.live_handover = True
    try:
        started = not busy and window.send(quick_prompt=goal)
    finally:
        window.live_handover = False
    if started and window.worker is not None:
        window.worker.live_task = True
    else:
        why = "Fairy is busy with another job." if busy else window.status.text()
        live.task_ended(f"The screen task did not start: {why}")


def warm_models(name, store) -> None:
    """Load what the local live mode needs while the user begins to speak; the first order once waited 55 s for it."""
    from .control_model import guide
    from .freefall import picker
    from .local_llm import shared

    pointing = picker.warm(name, shared())
    if chooser := guide(store):
        picker.warm(chooser, after=pointing)  # Both at once fight for the disk and the memory


def listen_here(window) -> None:
    """The local way of a live session: this PC's microphone and the model that is set."""
    if getattr(window, "control_only", False) and window.profile.provider is Provider.FAIRY:
        warm_models(window.profile.model, window.store)
    window.voice.start(True)


def go_on_here(window) -> None:
    """Gemini Live's quota is used up: the session goes on in the local way instead of ending."""
    window._live_session_cloud = False
    listen_here(window)
    if window.worker is not None and window.worker.live_task:
        window.worker.live_task = False  # Gemini can no longer say how it ended
        window.voice.voice_turn = True
    msg = window.t("live_quota_out", model=window.profile.model or window.t("unconfigured"))
    window.status.setText(msg)
    window.island.say_notice(msg)


def on_gemini_live_task_stop(window) -> None:
    if window.worker is not None and window.worker.live_task:
        window.stop_response()


def without_steps(text: str) -> str:
    """A report as it is said aloud: the list of steps stays in the chat."""
    return "\n\n".join(part for part in text.split("\n\n") if not part.startswith(STEPS))


def task_note(worker, status: str) -> str:
    """How a job from Gemini Live ended, in the words that the chat shows; the list of steps stays there."""
    said = worker.answer().strip()
    how = "was stopped" if worker.cancelled else "failed" if worker.desktop_failed or not said else "ended"
    result = without_steps(said)
    return f"The screen task {how}: {(result or said or status)[:600]}"


def on_gemini_live_failed(window, err: str) -> None:
    """Handle Gemini Live failure: redact credentials, stop worker cleanly, and notify UI."""
    worker, window.gemini_live_worker = getattr(window, "gemini_live_worker", None), None
    secrets = _worker_secrets(worker)
    if worker is not None:
        stop_fn = getattr(worker, "stop", None)
        if callable(stop_fn):
            stop_fn()
        wait_fn = getattr(worker, "wait", None)
        if callable(wait_fn):
            wait_fn(1500)
    _clear_island_confirmation(window)
    end_live_words(window)
    buf = getattr(window, "_gemini_live_buf", None)
    if buf is not None:
        buf.clear()
    overlay = getattr(window, "copilot_overlay", None)
    if overlay is not None:
        overlay.clear()
    if getattr(window, "_live_session_cloud", False):
        if QUOTA_OUT.search(err) and not window.closing:
            return go_on_here(window)
        on_gemini_live_finished(window)  # Ends the session now: its "off" message must not cover the reason
    clean = sanitize_error(err, secrets=secrets)
    notice = f"Gemini Live: {clean}" if clean else "Gemini Live: error"
    window.status.setText(notice)
    island = getattr(window, "island", None)
    if island is not None:
        island.say_notice(notice)


def on_gemini_live_finished(window) -> None:
    """Release the worker reference once the QThread finishes."""
    window.gemini_live_worker = None
    if getattr(window, "_live_session_cloud", False) and not getattr(window, "closing", False):
        from . import window_tools

        if window_tools.live_session_active(window):
            window_tools.toggle_live_session(window)


def wire_chat_mcp(window, worker) -> bool:
    """Wire an active McpRegistry and explicit approval gate onto a ChatWorker.

    Returns True when at least one enabled MCP server is wired; otherwise performs
    a safe no-op and returns False.
    """
    if window is None or worker is None or getattr(worker, "offline", False):
        return False
    registry = getattr(window, "mcp_registry", None)
    if registry is None:
        return False
    load_fn = getattr(registry, "load", None)
    if not callable(load_fn):
        return False
    try:
        servers = load_fn()
    except (OSError, ValueError):
        return False
    if not any(getattr(srv, "enabled", False) for srv in servers):
        return False

    async def _approve_mcp(kind: str, title: str, detail: str, warn: bool) -> bool:
        ask_user = getattr(worker, "ask_user", None)
        if not callable(ask_user):
            return False
        safe_title = sanitize_error(title, max_len=160)
        safe_detail = sanitize_error(detail, max_len=1200)
        return bool(await ask_user(kind or "mcp", safe_title, safe_detail, True))

    worker.mcp_registry = registry
    worker.mcp_approve = _approve_mcp
    return True
