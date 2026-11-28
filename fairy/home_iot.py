"""Read a configured temperature sensor or light through Home Assistant."""

import asyncio
import ipaddress
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import httpx

from .core import Failure, FairyError, Profile, Provider
from .research import client_options, get_json

LOCAL_STATUS = "local_home"
ENTITIES = {"temperature": "sensor", "light": "light"}
PRIVATE_V4 = tuple(
    ipaddress.ip_network(block) for block in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)
TEMPERATURE = re.compile(
    r"(?:ตอนนี้\s*)?(?:(?:ห้องทำงาน|ห้องนี้)\s*(?:อุณหภูมิ)?\s*(?:กี่องศา(?:แล้ว)?|อุณหภูมิเท่าไหร่)|"
    r"(?:เช็ก|เช็ค|ดู)\s*อุณหภูมิ\s*ห้องทำงาน|office temperature|how warm is (?:the|my) office)[.?!]?",
    re.I,
)
LIGHT = re.compile(
    r"(?:ตอนนี้\s*)?(?:(?:ไฟโต๊ะ|ไฟโต๊ะทำงาน)\s*(?:ยัง)?\s*(?:เปิดอยู่|ปิดอยู่)\s*(?:ไหม|มั้ย|หรือเปล่า)|"
    r"(?:เช็ก|เช็ค|ดู)\s*สถานะ\s*ไฟโต๊ะ|(?:is )?(?:the |my )?desk light (?:on|off)|desk light status)[.?!]?",
    re.I,
)
NUMBER = re.compile(r"[+-]?[0-9]{1,4}(?:\.[0-9]{1,6})?")


def request(text: str) -> str | None:
    text = re.sub(r"^(?:fairy\b|แฟรี่|แฟร์รี่)[,\s]*", "", text.strip(), flags=re.I)
    if TEMPERATURE.fullmatch(text):
        return "temperature"
    if LIGHT.fullmatch(text):
        return "light"
    return None


def is_local(host: str) -> bool:
    if host in {"localhost", "homeassistant.local"} or host.endswith(".local"):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    if address.is_loopback:
        return True
    if address.version == 4:
        return any(address in network for network in PRIVATE_V4)
    return address in ipaddress.IPv6Network("fc00::/7")


def endpoint(raw: str) -> str:
    """Accept only an origin. Unencrypted HTTP is limited to home-network addresses."""
    raw = raw.strip()
    if not raw:
        return ""
    if len(raw) > 500 or any(ord(ch) < 33 or ch in "\\?#%" for ch in raw):
        raise FairyError(Failure.ENDPOINT)
    try:
        parts = urlsplit(raw)
        host, port = parts.hostname, parts.port
    except ValueError:
        raise FairyError(Failure.ENDPOINT) from None
    if (
        not host
        or parts.scheme not in {"http", "https"}
        or parts.username is not None
        or parts.password is not None
        or parts.path not in {"", "/"}
        or port == 0
        or (parts.scheme == "http" and not is_local(host))
    ):
        raise FairyError(Failure.ENDPOINT)
    try:
        return str(httpx.URL(raw)).rstrip("/")
    except httpx.InvalidURL:
        raise FairyError(Failure.ENDPOINT) from None


def token_slot(origin: str) -> Profile:
    # A separate Credential Manager target that cannot collide with a chat endpoint.
    return Profile(Provider.COMPATIBLE, f"home-assistant:{origin}")


def entity(kind: str, raw: str) -> str:
    value = raw.strip().lower()
    if value and not re.fullmatch(rf"{ENTITIES[kind]}\.[a-z0-9_]{{1,140}}", value):
        raise ValueError(kind)
    return value


@dataclass(frozen=True)
class Query:
    kind: str
    origin: str
    entity_id: str
    token: str = field(repr=False)
    offline: bool = False

    async def reply(self, strings) -> str:
        if not (self.origin and self.entity_id and self.token):
            return strings("home_setup")
        if self.offline and not is_local(urlsplit(self.origin).hostname or ""):
            return strings("home_offline")
        try:
            async with asyncio.timeout(6), httpx.AsyncClient(**client_options()) as client:
                data = await get_json(
                    client,
                    "GET",
                    f"{self.origin}/api/states/{self.entity_id}",
                    limit=32_768,
                    headers={"Authorization": f"Bearer {self.token}"},
                )
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            return strings(
                "home_auth"
                if status in (401, 403)
                else "home_missing"
                if status == 404
                else "home_error"
            )
        except (httpx.HTTPError, TimeoutError, ValueError):
            return strings("home_error")
        if not isinstance(data, dict) or data.get("entity_id") != self.entity_id:
            return strings("home_error")
        state = data.get("state")
        if not isinstance(state, str) or state in {"unknown", "unavailable"}:
            return strings("home_unavailable")
        if self.kind == "light" and state in {"on", "off"}:
            return strings(f"home_light_{state}")
        attributes = data.get("attributes")
        unit = attributes.get("unit_of_measurement") if isinstance(attributes, dict) else None
        if self.kind == "temperature" and NUMBER.fullmatch(state) and unit in ("°C", "°F", "K"):
            return strings("home_temperature", value=state, unit=unit)
        return strings("home_unavailable")
