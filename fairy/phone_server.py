"""The small web server a phone on the same home network talks to, encrypted when a certificate is given.

`app` does the work and is called from the server's threads:
status(device) -> dict, ask(text, device) -> iterator of pieces (may raise Busy or Refused), stop_answer(), new_chat(),
screen(device) -> JPEG bytes, attach(device, name, data) -> list of names, drop_files(device),
button(device, action), clip(device, text), hear(device, pcm) -> the words said.
"""

import ipaddress
import json
import secrets
import socket
import threading
from datetime import datetime
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from . import errorlog

ASSETS = Path(__file__).parent / "assets"
PAGE = ASSETS / "phone.html"
FILES = {
    "/manifest.webmanifest": ("phone.webmanifest", "application/manifest+json"),
    "/icon-192.png": ("phone-192.png", "image/png"),
    "/icon-512.png": ("phone-512.png", "image/png"),
}
PORT = 8765
MAX_TEXT = 8000
MAX_BODY = 40_000
MAX_FILE = 20_000_000  # One file or picture from the phone
MAX_VOICE = 2_000_000  # A minute of 16 kHz 16-bit speech
COOKIE = "fairy_phone"
COOKIE_SECONDS = 90 * 86400


class Busy(Exception):
    """Fairy is answering something else."""


class Refused(Exception):
    """The request cannot be served; the message is shown on the phone."""


def home_address() -> str | None:
    """This PC's address on the home network, or None. No packet is sent to find it."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("10.255.255.255", 1))
            found = ipaddress.ip_address(probe.getsockname()[0])
        except OSError:
            return None
    return str(found) if found.is_private and not found.is_loopback else None


def local_client(address: str) -> bool:
    try:
        found = ipaddress.ip_address(address)
    except ValueError:
        return False
    return found.is_private or found.is_loopback


class Handler(BaseHTTPRequestHandler):
    server_version = "Fairy"
    sys_version = ""
    timeout = 30  # A silent connection is dropped

    def log_message(self, *_):
        pass  # Requests could carry what was typed

    def reply(self, status: int, body: bytes = b"", kind="application/json", headers=()):
        self.send_response(status)
        text = "" if kind.startswith("image/") else "; charset=utf-8"
        self.send_header("Content-Type", kind + text)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def say(self, status: int, data: dict, headers=()):
        self.reply(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), headers=headers)

    def trusted(self) -> bool:
        """From the home network, asking for this server by its own name."""
        return (
            local_client(self.client_address[0]) and self.headers.get("Host") in self.server.hosts
        )

    def device(self) -> str | None:
        try:
            jar = SimpleCookie(self.headers.get("Cookie", ""))
        except CookieError:
            return None
        return self.server.pairing.check(jar[COOKIE].value) if COOKIE in jar else None

    def do_GET(self):
        if not self.trusted():
            return self.say(HTTPStatus.FORBIDDEN, {})
        if self.path == "/":
            nonce = secrets.token_urlsafe(16)
            page = PAGE.read_text(encoding="utf-8").replace("__NONCE__", nonce)
            policy = (
                f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; "
                "connect-src 'self'; img-src 'self' data:; manifest-src 'self'; base-uri 'none'; "
                "form-action 'none'; "
                "frame-ancestors 'none'"
            )
            return self.reply(
                HTTPStatus.OK,
                page.encode("utf-8"),
                "text/html",
                [("Content-Security-Policy", policy)],
            )
        if self.path in FILES:  # What adding the page to a home screen needs
            name, kind = FILES[self.path]
            return self.reply(HTTPStatus.OK, (ASSETS / name).read_bytes(), kind)
        if self.path.split("?")[0] == "/api/screen":
            return self.screen()
        if self.path != "/api/state":
            return self.say(HTTPStatus.NOT_FOUND, {})
        if not (device := self.device()):
            return self.say(HTTPStatus.UNAUTHORIZED, {})
        try:
            return self.say(HTTPStatus.OK, self.server.app.status(device))
        except Exception as error:  # noqa: BLE001 - the phone must get an answer
            errorlog.note(error)
            return self.say(HTTPStatus.INTERNAL_SERVER_ERROR, {})

    def screen(self):
        if not (device := self.device()):
            return self.say(HTTPStatus.UNAUTHORIZED, {})
        try:
            picture = self.server.app.screen(device)
        except Refused as refused:
            return self.say(HTTPStatus.FORBIDDEN, {"error": str(refused)})
        except Exception as error:  # noqa: BLE001
            errorlog.note(error)
            return self.say(HTTPStatus.INTERNAL_SERVER_ERROR, {})
        return self.reply(HTTPStatus.OK, picture, "image/jpeg")

    def do_POST(self):
        origin = self.headers.get("Origin")
        if not self.trusted() or origin != f"{self.server.scheme}://{self.headers.get('Host')}":
            return self.say(HTTPStatus.FORBIDDEN, {})
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.say(HTTPStatus.BAD_REQUEST, {})
        if self.path == "/api/file":
            return self.file(length)
        if self.path == "/api/voice":
            return self.voice(length)
        if not 0 <= length <= MAX_BODY:
            self.close_connection = True
            self.drain(length)
            return self.say(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {})
        raw = self.rfile.read(length)
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self.say(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {})
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            return self.say(HTTPStatus.BAD_REQUEST, {})
        if not isinstance(data, dict):
            return self.say(HTTPStatus.BAD_REQUEST, {})
        if self.path == "/api/pair":
            return self.pair(data)
        known = ("/api/ask", "/api/stop", "/api/new", "/api/unfile", "/api/remote", "/api/clip")
        if self.path not in known:
            return self.say(HTTPStatus.NOT_FOUND, {})
        if not (device := self.device()):
            return self.say(HTTPStatus.UNAUTHORIZED, {})
        try:
            if self.path == "/api/ask":
                return self.ask(data.get("text"), device)
            if self.path == "/api/stop":
                self.server.app.stop_answer()
            elif self.path == "/api/remote":
                self.server.app.button(device, str(data.get("action", "")))
            elif self.path == "/api/clip":
                text = data.get("text")
                if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
                    return self.say(HTTPStatus.BAD_REQUEST, {"error": "text"})
                self.server.app.clip(device, text)
            elif self.path == "/api/unfile":
                self.server.app.drop_files(device)
            else:
                self.server.app.new_chat()
            return self.say(HTTPStatus.OK, {})
        except Busy:
            return self.say(HTTPStatus.CONFLICT, {"error": "busy"})
        except Refused as refused:
            return self.say(HTTPStatus.FORBIDDEN, {"error": str(refused)})
        except Exception as error:  # noqa: BLE001
            errorlog.note(error)
            return self.say(HTTPStatus.INTERNAL_SERVER_ERROR, {})

    def drain(self, length: int):
        """Read and drop a refused body, within reason, so the sender gets to hear the answer."""
        left = max(0, min(length, 2 * MAX_FILE))
        while left > 0 and (chunk := self.rfile.read(min(left, 1 << 16))):
            left -= len(chunk)

    def file(self, length: int):
        """One file, sent as its bytes; the name travels URL-encoded in a header."""
        device = self.device()
        if not device:
            self.close_connection = True
            return self.say(HTTPStatus.UNAUTHORIZED, {})
        if length <= 0:
            return self.say(HTTPStatus.BAD_REQUEST, {})
        if length > MAX_FILE:
            self.close_connection = True
            self.drain(length)
            return self.say(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {})
        data = self.rfile.read(length)
        if self.headers.get("Content-Type", "") != "application/octet-stream":
            return self.say(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {})
        try:
            names = self.server.app.attach(device, unquote(self.headers.get("X-Name", "")), data)
        except Refused as refused:
            return self.say(HTTPStatus.FORBIDDEN, {"error": str(refused)})
        except Exception as error:  # noqa: BLE001
            errorlog.note(error)
            return self.say(HTTPStatus.INTERNAL_SERVER_ERROR, {})
        return self.say(HTTPStatus.OK, {"files": names})

    def voice(self, length: int):
        """A spoken message as raw 16 kHz mono 16-bit sound; answered with the words."""
        device = self.device()
        if not device:
            self.close_connection = True
            return self.say(HTTPStatus.UNAUTHORIZED, {})
        if length <= 0 or length % 2:
            self.close_connection = True
            if length > 0:
                self.drain(length)
            return self.say(HTTPStatus.BAD_REQUEST, {})
        if length > MAX_VOICE:
            self.close_connection = True
            self.drain(length)
            return self.say(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {})
        sound = self.rfile.read(length)
        if self.headers.get("Content-Type", "") != "application/octet-stream":
            return self.say(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {})
        try:
            words = self.server.app.hear(device, sound)
        except Busy:
            return self.say(HTTPStatus.CONFLICT, {"error": "busy"})
        except Refused as refused:
            return self.say(HTTPStatus.FORBIDDEN, {"error": str(refused)})
        except Exception as error:  # noqa: BLE001
            errorlog.note(error)
            return self.say(HTTPStatus.INTERNAL_SERVER_ERROR, {})
        return self.say(HTTPStatus.OK, {"text": words})

    def pair(self, data: dict):
        token = self.server.pairing.redeem(
            str(data.get("code", "")), str(data.get("name", "")), datetime.now()
        )
        if token is None:
            return self.say(HTTPStatus.FORBIDDEN, {"error": "code"})
        cookie = f"{COOKIE}={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={COOKIE_SECONDS}"
        if self.server.scheme == "https":
            cookie += "; Secure"
        return self.say(HTTPStatus.OK, {}, [("Set-Cookie", cookie)])

    def ask(self, text, device: str):
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
            return self.say(HTTPStatus.BAD_REQUEST, {"error": "text"})
        pieces = iter(self.server.app.ask(text.strip(), device))
        first = next(pieces, None)  # Busy and refusals surface before any header is sent
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.close_connection = True
        try:
            if first is not None:
                self.event(first)
                for piece in pieces:
                    self.event(piece)
            self.event({"done": True})
        except OSError:
            self.server.app.stop_answer()  # The phone went away
        except Exception as error:  # noqa: BLE001
            if not isinstance(error, Refused):
                errorlog.note(error)
            message = str(error) if isinstance(error, Refused) else "error"
            self.event({"error": message})

    def event(self, data):
        """Words are added to the answer; {"text": ...} replaces it; {} only keeps the line open."""
        if isinstance(data, str):
            data = {"delta": data}
        line = f"data: {json.dumps(data, ensure_ascii=False)}" if data else ": waiting"
        self.wfile.write(f"{line}\n\n".encode())
        self.wfile.flush()


class Listener(ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False  # Closing Fairy never waits for a phone
    allow_reuse_address = False  # Two servers must not share a port
    context = None  # An ssl.SSLContext when the connection is encrypted

    def get_request(self):
        connection, address = super().get_request()
        if self.context is not None:
            connection.settimeout(Handler.timeout)
            # The handshake then happens in the connection's own thread, not in the accepting one.
            connection = self.context.wrap_socket(
                connection, server_side=True, do_handshake_on_connect=False
            )
        return connection, address

    def handle_error(self, request, client_address):
        pass  # A phone refusing the certificate or dropping the line is not Fairy's fault


class PhoneServer:
    def __init__(self, pairing, app, host: str, port: int = PORT, context=None) -> None:
        try:
            self.http = Listener((host, port), Handler)
        except OSError:
            if port == 0:
                raise
            self.http = Listener((host, 0), Handler)  # The usual port is taken
        self.host, self.port = host, self.http.server_address[1]
        self.http.pairing, self.http.app = pairing, app
        self.http.context = context
        self.secure = context is not None
        self.http.scheme = "https" if self.secure else "http"
        self.http.hosts = {f"{host}:{self.port}"}
        self.thread = threading.Thread(
            target=self.http.serve_forever, name="fairy-phone", daemon=True
        )

    @property
    def address(self) -> str:
        return f"{self.http.scheme}://{self.host}:{self.port}"

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        if self.thread.is_alive():
            self.http.shutdown()
        self.http.server_close()
