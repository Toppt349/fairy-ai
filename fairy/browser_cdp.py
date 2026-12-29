"""Qt-free Chrome/Edge DevTools Protocol (CDP) loopback browser automation.

Security & trust boundaries:
- Strictly loopback-only (`127.0.0.1`): never connects to remote hosts, `localhost`
  aliases, IPv6, or non-`ws://` debugger endpoints.
- `navigate(url)` validates destinations through `fairy.research.public_url()` so
  only public `https://` URLs are allowed (rejects `file://`, `http://`, private IPs,
  and loopback targets).
- Never interacts with secret fields (`is_secret=True`: passwords, OTPs, payment cards).
- Treats all page DOM text, titles, and attributes as untrusted input.
"""

from __future__ import annotations

import asyncio
import ctypes
import json
import math
import re
from ctypes import wintypes
from typing import Any
from urllib.parse import urlsplit

import httpx

from .research import public_url
from .tls import trusted

DEFAULT_PORT = 9222
LOOPBACK_HOST = "127.0.0.1"
MAX_TEXT_LENGTH = 1000
MAX_ELEMENTS_LIMIT = 200
MAX_NAME_LENGTH = 160
MAX_SCROLL_AMOUNT = 5000
DEFAULT_RPC_TIMEOUT = 5.0
SECRET_HIT_RADIUS_PX = 8

_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]+")
_SECRET_AUTOCOMPLETE = frozenset(
    {
        "current-password",
        "new-password",
        "one-time-code",
        "cc-number",
        "cc-csc",
        "cc-exp",
        "cc-exp-month",
        "cc-exp-year",
        "cc-name",
        "cc-type",
    }
)
_SECRET_TEXT_RE = re.compile(
    r"\b(?:password|passwd|passcode|otp|one[- ]?time|2fa|mfa|totp|"
    r"cvv|cvc|csc|card\s*num(?:ber)?|credit\s*card|debit\s*card|"
    r"security\s*code|pin\s*code|pin|secret|api[- ]?key|private[- ]?key)\b|"
    r"รหัสผ่าน|รหัสยืนยัน|รหัส\s*otp|เลขบัตร|บัตรเครดิต|บัตรเดบิต|รหัสหลังบัตร|รหัส\s*pin",
    re.I,
)

# Strictly read-only DOM inspection script run via CDP Runtime.evaluate.
# Never mutates DOM, never reads .value of secret/password inputs, never triggers network calls.
LIST_ELEMENTS_JS = r"""(() => {
  const vw = window.innerWidth || document.documentElement.clientWidth || 1280;
  const vh = window.innerHeight || document.documentElement.clientHeight || 720;
  const selector = [
    'a#video-title',
    'a#video-title-link',
    'a[href]',
    'button',
    'input:not([type="hidden"])',
    'textarea',
    'select',
    '[role="button"]',
    '[role="link"]',
    '[role="textbox"]',
    '[role="searchbox"]',
    '[role="tab"]',
    '[role="menuitem"]',
    '[contenteditable="true"]'
  ].join(', ');

  const secretAuto = new Set([
    'current-password', 'new-password', 'one-time-code',
    'cc-number', 'cc-csc', 'cc-exp', 'cc-exp-month',
    'cc-exp-year', 'cc-name', 'cc-type'
  ]);
  const secretRe = /\b(password|passwd|passcode|otp|one[- ]?time|2fa|mfa|totp|cvv|cvc|csc|card\s*num|credit\s*card|debit\s*card|security\s*code|pin\s*code|pin|secret|api[- ]?key|private[- ]?key)\b|รหัสผ่าน|รหัสยืนยัน|เลขบัตร|บัตรเครดิต|บัตรเดบิต|รหัสหลังบัตร/i;

  const seen = new Set();
  const out = [];
  const nodes = document.querySelectorAll(selector);

  for (const el of nodes) {
    if (seen.has(el)) continue;
    seen.add(el);

    if (el.disabled || el.getAttribute('aria-hidden') === 'true') continue;
    const style = window.getComputedStyle(el);
    if (!style || style.display === 'none' || style.visibility === 'hidden') continue;
    if (parseFloat(style.opacity || '1') <= 0.05) continue;

    const rect = el.getBoundingClientRect();
    if (!rect || rect.width < 4 || rect.height < 4) continue;
    if (rect.bottom <= 0 || rect.right <= 0 || rect.top >= vh || rect.left >= vw) continue;

    const x = Math.round(rect.left + rect.width / 2);
    const y = Math.round(rect.top + rect.height / 2);
    if (x < 0 || y < 0 || x >= vw || y >= vh) continue;
    // Opensky browser/control.js: test the actual hit, including child labels.
    const hit = document.elementFromPoint(x, y);
    if (!hit || !el.contains(hit) || el.matches(':disabled') ||
        el.closest('[aria-disabled=true i], [aria-busy=true i]')) continue;

    const tag = (el.tagName || '').toLowerCase();
    const inputType = tag === 'input' ? (el.getAttribute('type') || 'text').toLowerCase() : '';
    const auto = (el.getAttribute('autocomplete') || '').toLowerCase();
    const fieldName = el.getAttribute('name') || '';
    const fieldId = el.id || '';
    const placeholder = el.getAttribute('placeholder') || '';
    const ariaLabel = el.getAttribute('aria-label') || '';
    const title = el.getAttribute('title') || '';

    const autoTokens = auto.split(/\s+/).filter(Boolean);
    const secretMeta = [ariaLabel, placeholder, fieldName, fieldId, title].join(' ');
    const isSecret = (
      inputType === 'password' ||
      autoTokens.some(t => secretAuto.has(t)) ||
      ((tag === 'input' || tag === 'textarea') && secretRe.test(secretMeta))
    );

    let name = ariaLabel || title || placeholder;
    if (!name && !isSecret) {
      name = (el.innerText || el.textContent || '').trim();
    }
    if (!name && !isSecret && tag === 'input' && (inputType === 'submit' || inputType === 'button')) {
      name = el.value || '';
    }
    if (!name) {
      const img = el.querySelector && el.querySelector('img[alt]');
      if (img) name = img.getAttribute('alt') || '';
    }
    name = String(name || '').replace(/\s+/g, ' ').trim().slice(0, 160);
    if (!name && !isSecret && tag !== 'input' && tag !== 'textarea' && tag !== 'select') {
      continue;
    }

    const role = (
      el.getAttribute('role') ||
      (tag === 'a' ? 'link' :
       tag === 'button' ? 'button' :
       tag === 'textarea' ? 'textbox' :
       tag === 'select' ? 'combobox' :
       tag === 'input' ? (inputType === 'search' ? 'searchbox' : (inputType === 'button' || inputType === 'submit' ? 'button' : 'textbox')) :
       tag)
    ).toLowerCase();

    const isVideoTitle = el.matches('a#video-title, a#video-title-link');
    const inChrome = Boolean(el.closest(
      'nav, aside, header, footer, [role="navigation"], [role="banner"], [role="contentinfo"], #guide, ytd-mini-guide-renderer, #masthead'
    ));
    const inMainContainer = Boolean(el.closest(
      'main, [role="main"], #primary, ytd-browse #contents, ytd-search #contents, article'
    ));
    const inMain = isVideoTitle || (inMainContainer && !inChrome) || (!inChrome && x >= 200 && y >= 100);

    out.push({
      tag,
      role,
      name,
      x,
      y,
      is_secret: isSecret,
      in_main: inMain,
      input_type: inputType,
      autocomplete: auto,
      field_name: fieldName,
      field_id: fieldId
    });
  }
  return out;
})()"""


class CDPError(RuntimeError):
    """Raised when a Chrome DevTools Protocol call fails."""


class CDPSecurityError(CDPError, ValueError):
    """Raised when an operation violates CDP security rules (e.g. secret field interaction)."""


def _validate_port(port: int) -> int:
    if isinstance(port, bool) or not isinstance(port, int) or not (1 <= port <= 65535):
        raise ValueError(f"Invalid loopback CDP port: {port!r}")
    return port


def validate_loopback_ws_url(ws_url: str) -> str:
    """Ensure a CDP WebSocket URL strictly targets `ws://127.0.0.1:<port>/...`."""
    if not isinstance(ws_url, str) or not ws_url or len(ws_url) > 2048:
        raise ValueError("CDP WebSocket URL must be a non-empty string.")
    if re.search(r"[\s\\\x00-\x1f]", ws_url):
        raise ValueError("CDP WebSocket URL contains illegal whitespace or control characters.")
    parsed = urlsplit(ws_url)
    if parsed.scheme != "ws":
        raise ValueError(f"CDP WebSocket URL must use 'ws://' scheme, got {parsed.scheme!r}.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("CDP WebSocket URL must not contain credentials.")
    if parsed.hostname != LOOPBACK_HOST:
        raise ValueError(
            f"CDP WebSocket URL must strictly target {LOOPBACK_HOST}, got {parsed.hostname!r}."
        )
    if parsed.port is None or not (1 <= parsed.port <= 65535):
        raise ValueError("CDP WebSocket URL must specify a valid port.")
    if not parsed.path.startswith("/") or ".." in parsed.path.split("/"):
        raise ValueError("CDP WebSocket URL path is invalid.")
    return ws_url


def is_loopback_ws_url(ws_url: str) -> bool:
    """Return True iff `ws_url` is a valid loopback `ws://127.0.0.1:<port>/...` URL."""
    try:
        validate_loopback_ws_url(ws_url)
        return True
    except ValueError:
        return False


def _clean_text(value: Any, max_len: int = MAX_NAME_LENGTH) -> str:
    """Sanitize untrusted DOM/page text into a bounded single-line string."""
    if value is None:
        return ""
    text = _CONTROL_RE.sub(" ", str(value))
    text = " ".join(text.split())
    if len(text) > max_len:
        text = text[:max_len].rstrip()
    return text


def is_secret_field(
    *,
    tag: str = "",
    role: str = "",
    name: str = "",
    input_type: str = "",
    autocomplete: str = "",
    field_name: str = "",
    field_id: str = "",
    flagged: bool = False,
) -> bool:
    """Detect password, OTP, payment card, or other sensitive fields."""
    if flagged:
        return True
    if input_type.strip().lower() == "password":
        return True
    auto_tokens = {tok.strip().lower() for tok in autocomplete.split() if tok.strip()}
    if auto_tokens & _SECRET_AUTOCOMPLETE:
        return True
    tag_l = tag.strip().lower()
    role_l = role.strip().lower()
    is_editable = tag_l in {"input", "textarea"} or role_l in {"textbox", "searchbox"}
    combined = " ".join(part for part in (name, field_name, field_id) if part)
    if is_editable and combined and _SECRET_TEXT_RE.search(combined):
        return True
    return False


def parse_elements(raw_items: Any, *, limit: int = 40) -> list[dict[str, Any]]:
    """Sanitize, classify, prioritize main content, and index raw CDP DOM elements."""
    if not isinstance(raw_items, list):
        return []
    cap = max(1, min(int(limit), MAX_ELEMENTS_LIMIT))

    cleaned: list[tuple[bool, int, int, int, dict[str, Any]]] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        raw_x = item.get("x")
        raw_y = item.get("y")
        if isinstance(raw_x, bool) or isinstance(raw_y, bool):
            continue
        try:
            x = int(round(float(raw_x)))
            y = int(round(float(raw_y)))
        except (TypeError, ValueError):
            continue
        if x < 0 or y < 0:
            continue

        tag = _clean_text(item.get("tag", ""), 32).lower() or "element"
        role = _clean_text(item.get("role", ""), 32).lower() or tag
        name = _clean_text(item.get("name", ""), MAX_NAME_LENGTH)
        secret = is_secret_field(
            tag=tag,
            role=role,
            name=name,
            input_type=_clean_text(item.get("input_type", ""), 32),
            autocomplete=_clean_text(item.get("autocomplete", ""), 64),
            field_name=_clean_text(item.get("field_name", ""), 64),
            field_id=_clean_text(item.get("field_id", ""), 64),
            flagged=bool(item.get("is_secret", False)),
        )
        in_main = bool(item.get("in_main", False))
        cleaned.append(
            (
                not in_main,
                y // 24,
                x,
                y,
                {
                    "tag": tag,
                    "role": role,
                    "name": name,
                    "x": x,
                    "y": y,
                    "is_secret": secret,
                },
            )
        )

    cleaned.sort(key=lambda row: (row[0], row[1], row[2], row[3]))

    result: list[dict[str, Any]] = []
    for idx, row in enumerate(cleaned[:cap], start=1):
        entry = dict(row[4])
        entry["index"] = idx
        result.append(
            {
                "index": entry["index"],
                "tag": entry["tag"],
                "role": entry["role"],
                "name": entry["name"],
                "x": entry["x"],
                "y": entry["y"],
                "is_secret": entry["is_secret"],
            }
        )
    return result


async def discover_tabs(port: int = DEFAULT_PORT, timeout: float = 0.6) -> list[dict[str, str]]:
    """Query local Chrome/Edge CDP `/json/list` on `127.0.0.1` and return page tabs.

    Returns `[]` gracefully when Chrome/Edge is not running with remote debugging,
    refuses the connection, or times out.
    """
    valid_port = _validate_port(port)
    req_timeout = max(0.05, float(timeout))
    url = f"http://{LOOPBACK_HOST}:{valid_port}/json/list"

    try:
        async with httpx.AsyncClient(
            timeout=req_timeout,
            trust_env=False,
            verify=trusted(),
            follow_redirects=False,
        ) as client:
            response = await client.get(url)
    except (httpx.HTTPError, OSError, TimeoutError, asyncio.TimeoutError):
        return []

    if response.status_code != 200:
        return []

    try:
        payload = response.json()
    except ValueError:
        return []
    if not isinstance(payload, list):
        return []

    tabs: list[dict[str, str]] = []
    for item in payload:
        if not isinstance(item, dict) or item.get("type") != "page":
            continue
        ws_url = str(item.get("webSocketDebuggerUrl") or "")
        if not is_loopback_ws_url(ws_url):
            continue
        tabs.append(
            {
                "id": _clean_text(item.get("id", ""), 128),
                "title": _clean_text(item.get("title", ""), 240),
                "url": _clean_text(item.get("url", ""), 2048),
                "ws_url": ws_url,
            }
        )
    return tabs


class CDPClient:
    """Async loopback-only Chrome DevTools Protocol client for a single browser tab."""

    def __init__(self, ws_url: str, *, timeout: float = DEFAULT_RPC_TIMEOUT) -> None:
        self.ws_url = validate_loopback_ws_url(ws_url)
        self.timeout = max(0.1, float(timeout))
        self._ws: Any = None
        self._next_id = 0
        self._lock = asyncio.Lock()
        self._last_elements: list[dict[str, Any]] = []

    async def __aenter__(self) -> CDPClient:
        await self.connect()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.close()

    async def connect(self) -> None:
        if self._ws is not None:
            return
        import websockets

        # Re-verify loopback invariant immediately prior to opening socket.
        validate_loopback_ws_url(self.ws_url)
        self._ws = await websockets.connect(
            self.ws_url,
            open_timeout=self.timeout,
            close_timeout=min(self.timeout, 2.0),
            max_size=4 * 1024 * 1024,
        )

    async def close(self) -> None:
        ws, self._ws = self._ws, None
        if ws is not None:
            try:
                await ws.close()
            except Exception:  # noqa: BLE001
                pass

    async def _send(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if self._ws is None:
            await self.connect()
        assert self._ws is not None

        async with self._lock:
            self._next_id += 1
            msg_id = self._next_id
            payload: dict[str, Any] = {"id": msg_id, "method": method}
            if params is not None:
                payload["params"] = params
            await self._ws.send(json.dumps(payload, ensure_ascii=False))

            loop = asyncio.get_running_loop()
            deadline = loop.time() + self.timeout
            while True:
                remaining = deadline - loop.time()
                if remaining <= 0:
                    raise CDPError(f"CDP call '{method}' timed out after {self.timeout:.1f}s.")
                raw = await asyncio.wait_for(self._ws.recv(), timeout=remaining)
                if isinstance(raw, bytes):
                    raw = raw.decode("utf-8", errors="replace")
                try:
                    message = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if not isinstance(message, dict) or message.get("id") != msg_id:
                    continue
                if "error" in message and isinstance(message["error"], dict):
                    err = message["error"]
                    code = err.get("code", "")
                    text = _clean_text(err.get("message", "Unknown CDP error"), 200)
                    raise CDPError(f"CDP {method} failed ({code}): {text}")
                result = message.get("result")
                return result if isinstance(result, dict) else {}

    def _check_not_secret_point(self, x: int, y: int) -> None:
        for el in self._last_elements:
            if not el.get("is_secret"):
                continue
            ex = int(el.get("x", -9999))
            ey = int(el.get("y", -9999))
            if abs(ex - x) <= SECRET_HIT_RADIUS_PX and abs(ey - y) <= SECRET_HIT_RADIUS_PX:
                raise CDPSecurityError(
                    "Refusing to interact with a secret field (password/card/OTP)."
                )

    async def list_elements(self, limit: int = 40) -> list[dict[str, Any]]:
        """Extract visible interactive DOM elements in viewport reading order."""
        res = await self._send(
            "Runtime.evaluate",
            {
                "expression": LIST_ELEMENTS_JS,
                "returnByValue": True,
                "awaitPromise": False,
            },
        )
        remote = res.get("result")
        raw_items = remote.get("value") if isinstance(remote, dict) else []
        elements = parse_elements(raw_items, limit=limit)
        self._last_elements = elements
        return elements

    async def click(self, x: int, y: int) -> dict[str, Any]:
        """Dispatch left-button `mousePressed` and `mouseReleased` at `(x, y)`."""
        if isinstance(x, bool) or isinstance(y, bool):
            raise ValueError("Click coordinates must be integers.")
        try:
            fx, fy = float(x), float(y)
        except (TypeError, ValueError) as exc:
            raise ValueError("Click coordinates must be numbers.") from exc
        if not (math.isfinite(fx) and math.isfinite(fy)) or fx < 0 or fy < 0:
            raise ValueError(f"Click coordinates must be non-negative finite numbers, got ({x}, {y}).")
        ix, iy = int(round(fx)), int(round(fy))
        self._check_not_secret_point(ix, iy)

        point = {"x": ix, "y": iy, "button": "left", "clickCount": 1}
        try:
            await self._send("Input.dispatchMouseEvent", dict(point, type="mousePressed"))
        finally:
            await self._send("Input.dispatchMouseEvent", dict(point, type="mouseReleased"))
        return {"ok": True, "action": "click", "x": ix, "y": iy}

    async def click_element(self, element: dict[str, Any]) -> dict[str, Any]:
        """Click an element dict returned by `list_elements()`, refusing secret fields."""
        if not isinstance(element, dict):
            raise ValueError("Element must be a dict.")
        if element.get("is_secret") or is_secret_field(
            tag=str(element.get("tag", "")),
            role=str(element.get("role", "")),
            name=str(element.get("name", "")),
        ):
            raise CDPSecurityError(
                "Refusing to interact with a secret field (password/card/OTP)."
            )
        return await self.click(int(element["x"]), int(element["y"]))

    async def type_text(
        self,
        text: str,
        *,
        enter: bool = False,
        target: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Insert text into the focused element via `Input.insertText` (optional Enter)."""
        if not isinstance(text, str) or not text:
            raise ValueError("Text to type must be a non-empty string.")
        if len(text) > MAX_TEXT_LENGTH:
            raise ValueError(f"Text exceeds maximum length of {MAX_TEXT_LENGTH} characters.")
        if "\x00" in text:
            raise ValueError("Text must not contain NUL bytes.")
        if target is not None:
            if not isinstance(target, dict):
                raise ValueError("Target element must be a dict.")
            if target.get("is_secret") or is_secret_field(
                tag=str(target.get("tag", "")),
                role=str(target.get("role", "")),
                name=str(target.get("name", "")),
            ):
                raise CDPSecurityError(
                    "Refusing to type into a secret field (password/card/OTP)."
                )

        await self._send("Input.insertText", {"text": text})
        if enter:
            await self._send(
                "Input.dispatchKeyEvent",
                {
                    "type": "keyDown",
                    "key": "Enter",
                    "code": "Enter",
                    "windowsVirtualKeyCode": 13,
                    "nativeVirtualKeyCode": 13,
                    "text": "\r",
                },
            )
            await self._send(
                "Input.dispatchKeyEvent",
                {
                    "type": "keyUp",
                    "key": "Enter",
                    "code": "Enter",
                    "windowsVirtualKeyCode": 13,
                    "nativeVirtualKeyCode": 13,
                },
            )
        return {"ok": True, "action": "type_text", "length": len(text), "enter": bool(enter)}

    async def navigate(self, url: str) -> dict[str, Any]:
        """Validate `url` via `fairy.research.public_url()` and navigate via `Page.navigate`."""
        validated = public_url(url)
        if validated is None:
            raise ValueError(f"URL rejected by public_url policy: {url!r}")
        target_url = str(validated)
        result = await self._send("Page.navigate", {"url": target_url})
        self._last_elements = []
        return {
            "ok": True,
            "action": "navigate",
            "url": target_url,
            "frameId": str(result.get("frameId") or ""),
        }

    async def scroll(self, direction: str = "down", amount: int = 500) -> dict[str, Any]:
        """Scroll the viewport via `Input.dispatchMouseEvent` (`mouseWheel`)."""
        if not isinstance(direction, str):
            raise ValueError("Scroll direction must be a string.")
        dir_l = direction.strip().lower()
        if dir_l not in {"up", "down", "left", "right"}:
            raise ValueError(f"Invalid scroll direction: {direction!r}")
        if isinstance(amount, bool) or not isinstance(amount, int) or not (1 <= amount <= MAX_SCROLL_AMOUNT):
            raise ValueError(f"Scroll amount must be an integer between 1 and {MAX_SCROLL_AMOUNT}.")

        dx, dy = 0, 0
        if dir_l == "down":
            dy = amount
        elif dir_l == "up":
            dy = -amount
        elif dir_l == "right":
            dx = amount
        else:
            dx = -amount

        await self._send(
            "Input.dispatchMouseEvent",
            {
                "type": "mouseWheel",
                "x": 100,
                "y": 100,
                "deltaX": dx,
                "deltaY": dy,
            },
        )
        return {
            "ok": True,
            "action": "scroll",
            "direction": dir_l,
            "amount": amount,
            "deltaX": dx,
            "deltaY": dy,
        }


_BROWSER_TITLES = ("google chrome", "microsoft edge", "chromium", "brave")
_CDP_MISS_UNTIL: float = 0.0


def _viewport_rect(hwnd):
    """Only a single visible Chromium rendering surface has a usable pixel origin."""
    api = ctypes.WinDLL("user32")
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(child, _):
        name = ctypes.create_unicode_buffer(128)
        handle = wintypes.HWND(child)
        api.GetClassNameW(handle, name, len(name))
        if name.value == "Chrome_RenderWidgetHostHWND" and api.IsWindowVisible(handle):
            rect = wintypes.RECT()
            if api.GetWindowRect(handle, ctypes.byref(rect)):
                found.append((rect.left, rect.top, rect.right, rect.bottom))
        return True

    api.EnumChildWindows(wintypes.HWND(hwnd), visit, 0)
    return found[0] if len(found) == 1 else None


def _desktop_elements(raw, rect, title):
    if not isinstance(raw, dict) or raw.get("title") != title or not rect:
        return []
    width, height, scale = (raw.get(k) for k in ("width", "height", "scale"))
    if not all(type(n) in (float, int) and math.isfinite(n) and 0 < n <= 65536 for n in (width, height, scale)):
        return []
    left, top, right, bottom = rect
    if abs(width * scale - (right - left)) > 2 or abs(height * scale - (bottom - top)) > 2:
        return []
    result = []
    for element in parse_elements(raw.get("items"), limit=40):
        x = left + round(element["x"] * scale)
        y = top + round(element["y"] * scale)
        if left <= x < right and top <= y < bottom:
            result.append(dict(element, x=x, y=y, viewport=(element["x"], element["y"])))
    return result


async def _focused_page(client):
    expression = (
        'document.visibilityState === "visible" && document.hasFocus() && window === top'
        ' ? ({title: document.title, width: innerWidth, height: innerHeight,'
        ' href: location.href, epoch: performance.timeOrigin,'
        ' scale: devicePixelRatio, items: ' + LIST_ELEMENTS_JS + '}) : null'
    )
    reply = await client._send("Runtime.evaluate", {"expression": expression, "returnByValue": True})
    return reply["result"]["value"]


async def click_verified(binding, hit, check):
    """Recheck the visible document and the exact DOM target before one CDP click."""
    from . import apps

    hwnd, rect, ws, title, url, epoch = binding
    role = {"button": "button", "hyperlink": "link", "tab item": "tab"}[hit.role]
    async with CDPClient(ws, timeout=1.0) as client:
        raw = await _focused_page(client)
        if not raw or (raw.get("href"), raw.get("epoch")) != (url, epoch):
            return False
        elements = _desktop_elements(raw, rect, title)
        targets = [e for e in elements if (e["x"], e["y"]) == (hit.x, hit.y)]
        if len(targets) != 1:
            return False
        target = targets[0]
        if target["is_secret"] or (target["role"], target["name"]) != (role, hit.name):
            return False
        if hwnd != apps.foreground() or _viewport_rect(hwnd) != rect:
            return False
        client._last_elements = parse_elements(raw["items"], limit=MAX_ELEMENTS_LIMIT)
        check()
        x, y = target["viewport"]
        await client.click_element(dict(target, x=x, y=y))
        return True


async def cdp_snapshot(
    front_title: str,
    *,
    port: int = DEFAULT_PORT,
    timeout: float = 0.15,
    screen_bounds: tuple[int, int, int, int] = (0, 0, 1920, 1080),
    bind=None,
) -> str | None:
    """Build a Freefall-compatible snapshot directly from Chrome/Edge CDP (~0.04s).

    Returns None immediately when `front_title` is not a Chromium browser or port 9222 is not open.
    """
    global _CDP_MISS_UNTIL
    low = (front_title or "").casefold()
    if not low or not any(b in low for b in _BROWSER_TITLES):
        return None
    import time as _time

    now = _time.monotonic()
    if now < _CDP_MISS_UNTIL:
        return None
    tabs = await discover_tabs(port=port, timeout=timeout)
    if not tabs:
        _CDP_MISS_UNTIL = now + 30.0
        return None
    matches = [t for t in tabs if t.get("title") and low.startswith(t["title"].casefold() + " - ")]
    if len(matches) != 1:
        return None
    chosen = matches[0]
    ws_url = chosen.get("ws_url") or ""
    if not ws_url:
        return None
    try:
        from . import apps

        hwnd = apps.foreground()
        if not hwnd:
            return None
        rect = _viewport_rect(hwnd)
        if not rect:
            return None
        async with CDPClient(ws_url, timeout=max(0.8, timeout * 3)) as client:
            raw = await _focused_page(client)
            if hwnd != apps.foreground() or rect != _viewport_rect(hwnd):
                return None
            elements = _desktop_elements(raw, rect, chosen["title"])
    except Exception:  # noqa: BLE001 - fall back seamlessly to Freefall Snapshot
        return None
    if not elements:
        return None
    left, top, right, bottom = screen_bounds
    w, h = right - left, bottom - top
    safe_front = front_title.strip()[:60]
    rows = []
    for el in elements:
        if el.get("is_secret"):
            continue
        name = " ".join(str(el.get("name", "")).replace('"', "'").split())[:60]
        role = {"link": "hyperlink", "textbox": "edit", "searchbox": "edit",
                "tab": "tab item", "menuitem": "menu item", "combobox": "combo box",
                "checkbox": "check box", "radio": "radio button", "button": "button"}.get(el["role"])
        if not role:
            continue
        x, y = int(el.get("x", 0)), int(el.get("y", 0))
        if name:
            rows.append(f'    │   ├── ({x},{y}) {role} "{name}"')
    if not rows:
        return None
    if bind is not None:
        if not raw.get("epoch") or raw.get("href") != chosen.get("url"):
            return None
        bind((hwnd, rect, ws_url, chosen["title"], raw["href"], raw["epoch"]))
    return "\n".join(
        [
            f"Visible Displays: 0:DISPLAY1 ({left},{top},{right},{bottom}) primary",
            "",
            "Focused Window:",
            "Name  Depth  Status  Width  Height  Handle",
            f"{safe_front}  0  Normal  {w}  {h}  0",
            "",
            "Opened Windows:",
            "Name  Depth  Status  Width  Height  Handle",
            f"{safe_front}  0  Normal  {w}  {h}  0",
            "",
            "UI Tree:",
            "    desktop",
            f'    ├── window "{safe_front}"',
            *rows,
            "",
        ]
    )
