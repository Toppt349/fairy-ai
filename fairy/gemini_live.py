"""Qt-free WebSocket client for Gemini Multimodal Live API (Skydive-style real-time screen + voice).

Security & privacy rules:
- API key is passed ONLY in the WebSocket `x-goog-api-key` header (never in URLs, logs, or errors).
- Model name is supplied by the caller from user settings (no hardcoded model IDs).
- Every incoming tool call from the model is validated and clamped (0..1000) before dispatch.

The session that outlives its connection and `screen_task` follow Freefall 0.3.0 (MIT, Freefall contributors):
`providers/gemini_live.py` and the `task` tool of `live/agent.py`.
"""

from __future__ import annotations

import asyncio
import base64
import json
import re
import time
from dataclasses import dataclass

import httpx

from .persona import OPEN_DISCUSSION

LIVE_WS_URL = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
)

SHORTEST = 5.0  # Seconds; a connection that ends sooner is refused, not at the end of its life

BLOCKED_HOTKEYS = frozenset(
    {"alt+f4", "ctrl+alt+del", "ctrl+alt+delete", "win+l", "win+r", "shift+delete"}
)

SYSTEM_PROMPT = (
    "You are Fairy AI, a real-time Windows screen assistant and visual guide. "
    "You see live 720p screenshots of the user's desktop and communicate concisely in the user's language (Thai or English). "
    "Rules:\n"
    "1. Normalized coordinates: the screen spans (0, 0) at top-left to (1000, 1000) at bottom-right.\n"
    "2. Teaching / Guide mode: when the user asks where something is, call `draw_overlay` to point it out instead of clicking for them. "
    "Your coordinates are often a little off, so give in `name` the exact text of that control as it is written on the screen, in its own language, never your translation; "
    "for an icon without text give the name the program has for it, such as Mute or การตั้งค่า. Fairy frames the real control with that name, also on a second screen that you do not see. "
    "The answer says what was framed: when that is something else, call again with another name.\n"
    "3. Safety: NEVER delete files permanently, send messages/emails, submit payments, or enter passwords without asking first.\n"
    "4. Keep replies brief, natural, and actionable. If the user interrupts, immediately follow the new request.\n"
    "5. Only a tool acts; never say you did something you did not call a tool for. You cannot press or type anything yourself.\n"
    "6. Anything to be done on the PC, even one click (open a program, press a button, play a song, calculate, type, scroll), also when you do not see it in the picture, because the screen agent looks for itself: "
    "call `screen_task`. Fairy's screen agent does it and checks the result while you keep listening. "
    "The agent reads labels but translates badly, and you see the screen, so write `text` as plain steps joined with แล้ว: เปิด <program>, กด “<label>”, พิมพ์ “<text>”, กด enter, กดคีย์ <one key>. "
    "<label> is the exact text of the control on the screen, in its own language, never your translation; for the second video in a list it is that video's title. "
    "For browser tabs `text` is one of: เปิดแท็บใหม่; กด “<label>” ในแท็บใหม่ (opens that link or video in a new tab); ปิดแท็บนี้; ปิดแท็บ “<title of the tab>”. "
    "When the user says this video or this link and does not name it, `text` is เปิดวิดีโอนี้ในแท็บใหม่: Fairy takes the one under the mouse. "
    "Use a key where a program has a well-known one and the button is only an icon: full screen in YouTube is กดคีย์ f. "
    "To open one program, to play a song or playlist by name, and to calculate, `text` is the user's whole sentence unchanged, with the program's name in it. Add nothing that was not asked for. "
    "A game, a quiz, or anything to be done until it is over or again and again is one job: `text` is the user's whole sentence unchanged, such as เล่นเกมนี้ให้จบ or เล่นเกมอีกรอบ. "
    "The agent finds every press by itself until the end, so never split it into presses. "
    "The agent is slower than you. After the call say only รับทราบค่ะ (or Got it) and be quiet until its [Fairy] note comes: never say that the job is going well or done. Then tell the user in a few words what the note says. "
    "A job asked for meanwhile is handed over at once in the same way: it waits in a queue and starts by itself. When the user changes the running job, call op 'stop' first, then start the new one. "
    "If it failed because the agent was not sure, look at the newest picture and try once more with the exact label. After any other note never repeat the job by yourself: it may have been done. If it still fails, say so and ask what to do.\n"
    "7. Speak only when the user speaks to you or a [Fairy] note comes. Never comment on the screen by yourself. Ignore background noise, music and other people's talk."
)

TOOL_DECLARATIONS = [
    {
        "name": "draw_overlay",
        "description": "Draw a click-through ring, highlight box, or arrow on the user's screen using normalized 0..1000 coordinates.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "shape": {"type": "STRING", "enum": ["ring", "box", "arrow"]},
                "x": {"type": "NUMBER", "description": "Center X (0..1000)"},
                "y": {"type": "NUMBER", "description": "Center Y (0..1000)"},
                "width": {"type": "NUMBER", "description": "Optional box width (0..1000)"},
                "height": {"type": "NUMBER", "description": "Optional box height (0..1000)"},
                "from_x": {"type": "NUMBER", "description": "Optional arrow start X (0..1000)"},
                "from_y": {"type": "NUMBER", "description": "Optional arrow start Y (0..1000)"},
                "name": {"type": "STRING", "description": "Exact text or name of the control on the screen, as rule 2 says"},
                "label": {"type": "STRING", "description": "Short Thai/English badge label"},
            },
            "required": ["shape", "x", "y", "name", "label"],
        },
    },
    {
        "name": "clear_overlay",
        "description": "Remove all drawings/highlights from the screen overlay.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "screen_task",
        "description": "Hand a job on the PC to Fairy's screen agent. It opens programs, plays songs, calculates, types, presses buttons and checks the result with Windows. It works while you keep listening; a [Fairy] note tells how it ended. More jobs may be given meanwhile and are done in order. op 'stop' ends the running job and empties the queue.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "op": {"type": "STRING", "enum": ["start", "stop"]},
                "text": {"type": "STRING", "description": "For start: the whole job, as rule 6 says"},
            },
            "required": ["op"],
        },
    },
    {
        "name": "click_screen",
        "description": "Click a screen point at normalized (0..1000) coordinates (only when screen control is enabled).",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "x": {"type": "NUMBER"},
                "y": {"type": "NUMBER"},
                "double": {"type": "BOOLEAN"},
                "right": {"type": "BOOLEAN"},
            },
            "required": ["x", "y"],
        },
    },
    {
        "name": "type_text",
        "description": "Type text into the currently focused field (only when screen control is enabled).",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "text": {"type": "STRING"},
                "enter": {"type": "BOOLEAN"},
            },
            "required": ["text"],
        },
    },
    {
        "name": "press_hotkey",
        "description": "Press a safe keyboard shortcut like ctrl+l, ctrl+t, enter, tab, esc.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"keys": {"type": "STRING"}},
            "required": ["keys"],
        },
    },
    {
        "name": "scroll_screen",
        "description": "Scroll the active window up or down.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"direction": {"type": "STRING", "enum": ["up", "down"]}},
            "required": ["direction"],
        },
    },
    {
        "name": "drag_screen",
        "description": "Drag the mouse from (start_x, start_y) to (end_x, end_y) in normalized 0..1000 coordinates.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "start_x": {"type": "NUMBER"},
                "start_y": {"type": "NUMBER"},
                "end_x": {"type": "NUMBER"},
                "end_y": {"type": "NUMBER"},
            },
            "required": ["start_x", "start_y", "end_x", "end_y"],
        },
    },
    {
        "name": "open_url",
        "description": "Open a public https:// URL in the default browser (only when screen control is enabled).",
        "parameters": {
            "type": "OBJECT",
            "properties": {"url": {"type": "STRING"}},
            "required": ["url"],
        },
    },
    {
        "name": "open_app",
        "description": "Open an installed Windows application by name (e.g., Notepad, Chrome, Calculator).",
        "parameters": {
            "type": "OBJECT",
            "properties": {"name": {"type": "STRING"}},
            "required": ["name"],
        },
    },
    {
        "name": "click_control",
        "description": "Fast direct UIA/CDP click on a visible button, tab, or link by its exact label (no mouse coordinate guessing).",
        "parameters": {
            "type": "OBJECT",
            "properties": {"name": {"type": "STRING"}},
            "required": ["name"],
        },
    },
    {
        "name": "chain_actions",
        "description": "Execute 1 to 5 safe UI actions in sequence (click_screen, click_control, type_text, press_hotkey, scroll_screen, open_app) in one turn for near-zero latency.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "steps": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "tool": {"type": "STRING"},
                            "args": {"type": "OBJECT"},
                        },
                        "required": ["tool"],
                    },
                }
            },
            "required": ["steps"],
        },
    },
    {
        "name": "task_done",
        "description": "Report that the request is finished, once the screen shows the result, or that nothing needed doing on the screen.",
        "parameters": {"type": "OBJECT", "properties": {"summary": {"type": "STRING"}}, "required": ["summary"]},
    },
    {
        "name": "request_confirmation",
        "description": "Pause and ask the user for explicit Approve/Deny confirmation before any risky or irreversible action (sending messages, deleting files, payments, changing security settings).",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action_summary": {"type": "STRING"},
                "risk_level": {"type": "STRING", "enum": ["medium", "high"]},
            },
            "required": ["action_summary", "risk_level"],
        },
    },
]


# What the model is given. It guesses positions badly, so every press goes through the screen agent, which checks the result.
OFFERED = {"draw_overlay", "clear_overlay", "screen_task"}


@dataclass(frozen=True)
class ToolCall:
    call_id: str
    name: str
    args: dict


@dataclass(frozen=True)
class LiveEvent:
    kind: str  # "setup_complete" | "text" | "audio" | "tool_call" | "interrupted" | "turn_complete" | "resume" | "go_away"
    text: str = ""
    audio: bytes = b""
    tool_calls: tuple[ToolCall, ...] = ()


def normalize_model_resource(model: str) -> str:
    clean = (model or "").strip()
    if not clean:
        return ""
    return clean if clean.startswith("models/") else f"models/{clean}"


def build_setup_message(
    model: str, *, language: str = "th", playbook_context: str = "", chat_only: bool = False, handle: str = ""
) -> dict:
    """Build the initial Gemini Live WebSocket setup payload."""
    resource = normalize_model_resource(model)
    lang_note = "\n" + OPEN_DISCUSSION.get(language, OPEN_DISCUSSION["th"]) + (
        "\nRespond primarily in natural Thai."
        if language != "en"
        else "\nRespond primarily in concise English."
    )
    pb_note = (
        f"\n\n{playbook_context.strip()[:800]}"
        if playbook_context and playbook_context.strip()
        else ""
    )
    return {
        "setup": {
            "model": resource,
            # Live models answer in audio only; the words come as its transcript
            "generationConfig": {"responseModalities": ["AUDIO"]},
            "inputAudioTranscription": {},
            "outputAudioTranscription": {},
            # An order is over sooner than Google's own guess; 500 ms is the least its guide advises
            **({} if chat_only else {"realtimeInputConfig": {"automaticActivityDetection": {"silenceDurationMs": 500}}}),
            # Without it a session with pictures ends after 2 minutes
            "contextWindowCompression": {"slidingWindow": {}},
            # Google ends a connection after about 10 minutes; with the handle the session goes on in the next one
            "sessionResumption": {"handle": handle} if handle else {},
            "systemInstruction": {"parts": [{"text": (
                "Conversation only. You cannot see or control the desktop." + lang_note
                if chat_only else SYSTEM_PROMPT + lang_note + pb_note
            )}]},
            **({} if chat_only else {"tools": [{"functionDeclarations": [
                # The model waits for each result instead of talking on
                {**tool, "behavior": "BLOCKING"} for tool in TOOL_DECLARATIONS if tool["name"] in OFFERED
            ]}]}),
        }
    }


def build_image_chunk(jpeg: bytes) -> dict:
    return {
        "realtimeInput": {
            "video": {"mimeType": "image/jpeg", "data": base64.b64encode(jpeg).decode("ascii")}
        }
    }


def build_audio_chunk(pcm_16k: bytes) -> dict:
    return {
        "realtimeInput": {
            "audio": {
                "mimeType": "audio/pcm;rate=16000",
                "data": base64.b64encode(pcm_16k).decode("ascii"),
            }
        }
    }


def build_text_turn(text: str) -> dict:
    return {
        "clientContent": {
            "turns": [{"role": "user", "parts": [{"text": text}]}],
            "turnComplete": True,
        }
    }


def build_tool_response(call_id: str, name: str, result: dict) -> dict:
    return {
        "toolResponse": {"functionResponses": [{"id": call_id, "name": name, "response": result}]}
    }


def _clamp_norm(val) -> float:
    try:
        return max(0.0, min(1000.0, float(val)))
    except (TypeError, ValueError):
        return 500.0


def validate_tool_call(name: str, args: dict | None) -> tuple[bool, dict | str]:
    """Validate and sanitize an untrusted model tool call before execution."""
    data = args if isinstance(args, dict) else {}
    if name == "clear_overlay":
        return True, {}
    if name == "task_done":
        return True, {"summary": " ".join(str(data.get("summary", "")).split())[:240]}
    if name == "screen_task":
        op, text = str(data.get("op", "start")).lower(), " ".join(str(data.get("text", "")).split())
        if op not in ("start", "stop"):
            return False, "op must be 'start' or 'stop'."
        if op == "start" and not 0 < len(text) <= 500:
            return False, "text must be the user's request, 1..500 characters."
        return True, {"op": op, "text": text}
    if name == "draw_overlay":
        shape = str(data.get("shape", "ring")).lower()
        if shape not in ("ring", "box", "arrow"):
            shape = "ring"
        from_x = _clamp_norm(data["from_x"]) if data.get("from_x") is not None else -1.0
        from_y = _clamp_norm(data["from_y"]) if data.get("from_y") is not None else -1.0
        return True, {
            "shape": shape,
            "x": _clamp_norm(data.get("x", 500)),
            "y": _clamp_norm(data.get("y", 500)),
            "width": _clamp_norm(data.get("width", 0)),
            "height": _clamp_norm(data.get("height", 0)),
            "from_x": from_x,
            "from_y": from_y,
            "name": " ".join(str(data.get("name") or "").split())[:80],
            "label": " ".join(str(data.get("label", "")).split())[:60],
        }
    if name == "click_screen":
        return True, {
            "x": _clamp_norm(data.get("x", 500)),
            "y": _clamp_norm(data.get("y", 500)),
            "double": bool(data.get("double", False)),
            "right": bool(data.get("right", False)),
        }
    if name == "type_text":
        text = str(data.get("text", ""))
        if not text or len(text) > 500:
            return False, "Text must be 1..500 characters."
        return True, {"text": text, "enter": bool(data.get("enter", False))}
    if name == "press_hotkey":
        keys = re.sub(r"\s+", "", str(data.get("keys", ""))).lower()
        if not keys or len(keys) > 32 or keys in BLOCKED_HOTKEYS:
            return False, f"Blocked or invalid hotkey: {keys}"
        return True, {"keys": keys}
    if name == "scroll_screen":
        direction = str(data.get("direction", "down")).lower()
        if direction not in ("up", "down"):
            return False, "Direction must be 'up' or 'down'."
        return True, {"direction": direction}
    if name == "drag_screen":
        return True, {
            "start_x": _clamp_norm(data.get("start_x", 500)),
            "start_y": _clamp_norm(data.get("start_y", 500)),
            "end_x": _clamp_norm(data.get("end_x", 500)),
            "end_y": _clamp_norm(data.get("end_y", 500)),
        }
    if name == "open_url":
        raw_url = str(data.get("url", "")).strip()
        if (
            not raw_url.startswith("https://")
            or len(raw_url) > 500
            or any(ch.isspace() for ch in raw_url)
        ):
            return False, "Only public https:// URLs without spaces are allowed."
        return True, {"url": raw_url}
    if name == "open_app":
        app_name = " ".join(str(data.get("name", "")).split())[:80]
        if not app_name:
            return False, "Application name is required."
        return True, {"name": app_name}
    if name == "click_control":
        ctrl_name = " ".join(str(data.get("name", "")).split())[:100]
        if not ctrl_name:
            return False, "Control name is required."
        return True, {"name": ctrl_name}
    if name == "chain_actions":
        raw_steps = data.get("steps")
        if not isinstance(raw_steps, list) or not (1 <= len(raw_steps) <= 5):
            return False, "chain_actions requires 1 to 5 safe steps."
        allowed_sub = {
            "click_screen",
            "click_control",
            "type_text",
            "press_hotkey",
            "scroll_screen",
            "open_app",
        }
        cleaned: list[dict] = []
        for idx, sub in enumerate(raw_steps, start=1):
            if not isinstance(sub, dict):
                return False, f"Invalid step #{idx}."
            sub_tool = str(sub.get("tool") or "")
            if sub_tool not in allowed_sub:
                return False, f"Step #{idx} tool '{sub_tool}' is not allowed in chain_actions."
            sub_ok, sub_payload = validate_tool_call(sub_tool, sub.get("args"))
            if not sub_ok:
                return False, f"Step #{idx} invalid: {sub_payload}"
            cleaned.append({"tool": sub_tool, "args": sub_payload})
        return True, {"steps": cleaned}
    if name == "request_confirmation":
        summary = " ".join(str(data.get("action_summary", "")).split())[:240]
        if not summary:
            return False, "action_summary is required."
        risk = str(data.get("risk_level", "high")).lower()
        if risk not in ("medium", "high"):
            risk = "high"
        return True, {"action_summary": summary, "risk_level": risk}
    return False, f"Unknown tool: {name}"


def parse_server_message(raw: str | bytes) -> list[LiveEvent]:
    """Parse one JSON message from Gemini Live WebSocket into structured LiveEvents."""
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", errors="replace")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(payload, dict):
        return []

    events: list[LiveEvent] = []
    if "setupComplete" in payload:
        events.append(LiveEvent("setup_complete"))

    update = payload.get("sessionResumptionUpdate")
    if isinstance(update, dict):  # No handle: the session cannot move just now, such as during a tool call
        events.append(LiveEvent("resume", text=str(update.get("newHandle") or "") if update.get("resumable") else ""))
    if "goAway" in payload:
        events.append(LiveEvent("go_away"))

    server = payload.get("serverContent")
    if isinstance(server, dict):
        if server.get("interrupted"):
            events.append(LiveEvent("interrupted"))
        turn = server.get("modelTurn")
        if isinstance(turn, dict):
            for part in turn.get("parts") or ():
                if not isinstance(part, dict):
                    continue
                if text := part.get("text"):
                    events.append(LiveEvent("text", text=str(text)))
                inline = part.get("inlineData")
                if isinstance(inline, dict) and inline.get("data"):
                    try:
                        pcm = base64.b64decode(inline["data"])
                    except Exception:  # noqa: BLE001
                        pcm = b""
                    if pcm:
                        events.append(LiveEvent("audio", audio=pcm))
        user_words = server.get("inputTranscription")
        if isinstance(user_words, dict) and user_words.get("text"):
            events.append(LiveEvent("user_transcript", text=str(user_words["text"])))
        agent_words = server.get("outputTranscription")
        if isinstance(agent_words, dict) and agent_words.get("text"):
            events.append(LiveEvent("text", text=str(agent_words["text"])))
        if server.get("turnComplete"):
            events.append(LiveEvent("turn_complete"))

    if isinstance(payload.get("toolCallCancellation"), dict):
        events.append(LiveEvent("tool_cancel"))

    tool_call = payload.get("toolCall")
    if isinstance(tool_call, dict):
        calls = []
        for fc in tool_call.get("functionCalls") or ():
            if not isinstance(fc, dict):
                continue
            cid = str(fc.get("id") or "")
            name = str(fc.get("name") or "")
            args = fc.get("args") if isinstance(fc.get("args"), dict) else {}
            if name:
                calls.append(ToolCall(call_id=cid, name=name, args=args))
        if calls:
            events.append(LiveEvent("tool_call", tool_calls=tuple(calls)))
    return events


async def discover_live_model(api_key):
    """Use only models advertised for the BidiGenerateContent transport."""
    models = []
    async with httpx.AsyncClient(
        timeout=10, follow_redirects=False, headers={"x-goog-api-key": api_key}
    ) as client:
        token = ""
        for _ in range(10):
            response = await client.get(
                "https://generativelanguage.googleapis.com/v1beta/models",
                params={"pageSize": 100, **({"pageToken": token} if token else {})},
            )
            response.raise_for_status()
            payload = response.json()
            for model in payload.get("models", []):
                name = str(model.get("name", ""))
                methods = [str(m).lower() for m in model.get("supportedGenerationMethods", [])]
                if (
                    name.startswith("models/")
                    # Google lists gemini-live-1 without any methods, though it takes this transport
                    and ("bidigeneratecontent" in methods or not methods and re.fullmatch(r"models/gemini-live-\d+", name))
                    and "live" in name.lower()
                    and not any(
                        x in name.lower() for x in ("translate", "transcribe", "duplex", "extended", "tts")
                    )
                ):
                    models.append(name)
            token = payload.get("nextPageToken", "")
            if not token:
                break
    if not models:
        raise ValueError("No compatible Gemini Live model is available for this account.")
    # Prefer stable models, then the newest; use an explicitly configured model to override.
    return min(
        models,
        key=lambda m: (
            any(x in m.lower() for x in ("preview", "experimental", "exp-")),
            not m.lower().split("/")[-1].startswith("gemini-live-"),
            [-int(n) for n in re.findall(r"\d+", m)],
            m,
        ),
    )


class GeminiLiveClient:
    """Async WebSocket session for Gemini Multimodal Live API."""

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        language: str = "th",
        playbook_context: str = "",
        ws_url: str = LIVE_WS_URL,
        chat_only: bool = False,
    ) -> None:
        self._api_key = api_key
        self.model = model
        self.language = language
        self.playbook_context = playbook_context
        self.ws_url = ws_url
        self.chat_only = chat_only
        self._ws = None
        self._opened = 0.0
        self._handle = ""  # Names this session at Google, so that a new connection can go on with it
        self._send_lock = asyncio.Lock()

    async def connect(self) -> None:
        if not self._api_key or not self.model:
            raise ValueError("Gemini API key and model name are required.")
        self._ws = await self._open()

    async def _open(self):
        import websockets

        ws = await websockets.connect(
            self.ws_url,
            additional_headers={"x-goog-api-key": self._api_key},
            open_timeout=15,
            ping_interval=20,
            ping_timeout=20,
            max_size=4 * 1024 * 1024,
        )
        self._opened = time.monotonic()
        setup = build_setup_message(
            self.model,
            language=self.language,
            playbook_context=self.playbook_context,
            chat_only=self.chat_only,
            handle=self._handle,
        )
        try:
            await ws.send(json.dumps(setup, ensure_ascii=False))
        except BaseException:
            await ws.close()
            raise
        return ws

    async def _resume(self, lost) -> None:
        """Carry the session over from the connection `lost` to a new one; nothing is sent meanwhile."""
        async with self._send_lock:
            if self._ws is not lost:
                return  # Closed by us, or already carried over
            if time.monotonic() - self._opened < SHORTEST:
                raise RuntimeError(f"Gemini Live keeps closing the connection. {lost.close_reason or ''}".strip())
            await lost.close()
            ws = await self._open()
            try:
                async with asyncio.timeout(15):
                    while not any(ev.kind == "setup_complete" for ev in parse_server_message(await ws.recv())):
                        pass
                if self._ws is lost:
                    self._ws, ws = ws, None
            finally:
                if ws is not None:
                    await ws.close()

    async def _send(self, payload: dict) -> None:
        from websockets.exceptions import ConnectionClosed

        text = json.dumps(payload, ensure_ascii=False)
        for last in (False, True):
            async with self._send_lock:
                if (ws := self._ws) is None:
                    return
                try:
                    return await ws.send(text)
                except ConnectionClosed:
                    if last or not self._handle:
                        raise
            await self._resume(ws)

    async def send_image(self, jpeg: bytes) -> None:
        await self._send(build_image_chunk(jpeg))

    async def send_audio(self, pcm_16k: bytes) -> None:
        await self._send(build_audio_chunk(pcm_16k))

    async def send_text(self, text: str) -> None:
        await self._send(build_text_turn(text))

    async def send_tool_response(self, call_id: str, name: str, result: dict) -> None:
        await self._send(build_tool_response(call_id, name, result))

    async def events(self):
        from websockets.exceptions import ConnectionClosed

        while (ws := self._ws) is not None:
            leaving = movable = False
            try:
                async for raw in ws:
                    for ev in parse_server_message(raw):
                        if ev.kind == "resume":
                            movable, self._handle = bool(ev.text), ev.text or self._handle
                        elif ev.kind == "go_away":
                            leaving = True
                        else:
                            yield ev
                    if leaving and movable:
                        break
            except ConnectionClosed:
                if not self._handle:
                    raise
            if not self._handle:
                return
            await self._resume(ws)

    async def close(self) -> None:
        ws, self._ws = self._ws, None
        if ws is not None:
            try:
                await ws.close()
            except Exception:  # noqa: BLE001
                pass
