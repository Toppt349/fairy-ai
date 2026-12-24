"""Drawing pictures through whatever image AI the user connects (local ComfyUI or Automatic1111/Forge, or an OpenAI-style API).

A backend is one class with `async generate(request) -> Picture`; add one by writing the class and a line in `BACKENDS`.
Everything that comes back is checked before it is kept or shown: it must be a real picture and not too big.
"""

import asyncio
import base64
import json
import re
import secrets
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import httpx

from . import paths
from .core import LOOPBACK

MAX_PROMPT = 2000
MAX_BYTES = 20_000_000
SECONDS = 180
SIZES = (512, 768, 1024)
POLL = 1.0
MAGIC = ((b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpg"), (b"RIFF", "webp"))


class ImageError(Exception):
    """Why a picture could not be made; `code` is a strings.py key suffix (image_<code>)."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(code)
        self.code, self.detail = code, detail


@dataclass(frozen=True)
class ImageRequest:
    prompt: str
    negative: str = ""
    width: int = 1024
    height: int = 1024
    seed: int | None = None
    steps: int | None = None

    def checked(self) -> "ImageRequest":
        prompt = self.prompt.strip()
        if not prompt:
            raise ImageError("empty")
        if len(prompt) > MAX_PROMPT:
            raise ImageError("long")
        size = lambda value: min(2048, max(256, round(int(value) / 64) * 64))  # noqa: E731
        return ImageRequest(prompt, self.negative.strip()[:MAX_PROMPT], size(self.width), size(self.height), self.seed, self.steps)


@dataclass(frozen=True)
class Picture:
    data: bytes
    kind: str  # png, jpg or webp
    seed: int | None = None


def check_picture(data: bytes, seed: int | None = None) -> Picture:
    """A backend's answer must be a real picture of a sensible size."""
    if not isinstance(data, bytes | bytearray) or not data or len(data) > MAX_BYTES:
        raise ImageError("bad")
    data = bytes(data)
    kind = next((name for magic, name in MAGIC if data.startswith(magic)), None)
    if kind is None or (kind == "webp" and data[8:12] != b"WEBP"):
        raise ImageError("bad")
    return Picture(data, kind, seed)


def is_local(endpoint: str) -> bool:
    return urlsplit(endpoint).hostname in LOOPBACK


def base(endpoint: str) -> str:
    parts = urlsplit(endpoint.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username:
        raise ImageError("endpoint")
    if parts.scheme != "https" and parts.hostname not in LOOPBACK:
        raise ImageError("endpoint")
    return endpoint.strip().rstrip("/")


class Backend:
    name = ""
    needs_key = False
    needs_model = False

    def __init__(self, endpoint: str, model: str = "", key: str = "", transport=None):
        self.endpoint, self.model, self.key, self.transport = base(endpoint), model.strip(), key, transport

    @property
    def local(self) -> bool:
        return is_local(self.endpoint)

    def client(self) -> httpx.AsyncClient:
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        return httpx.AsyncClient(
            timeout=SECONDS,
            headers=headers,
            transport=self.transport,
            follow_redirects=False,
            trust_env=False,
        )

    async def generate(self, request: ImageRequest) -> Picture:
        try:
            async with asyncio.timeout(SECONDS):
                return await self.make(request.checked())
        except ImageError:
            raise
        except TimeoutError:
            raise ImageError("slow") from None
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, json.JSONDecodeError):
            raise ImageError("failed") from None

    async def make(self, request: ImageRequest) -> Picture:
        raise NotImplementedError

    @staticmethod
    def ok(reply: httpx.Response) -> httpx.Response:
        if reply.status_code in (401, 403):
            raise ImageError("key")
        if reply.status_code == 429:
            raise ImageError("busy")
        if reply.status_code >= 400:
            raise ImageError("failed", str(reply.status_code))
        return reply


class OpenAIImages(Backend):
    """POST /images/generations (OpenAI, and servers that copy it)."""

    name = "openai"
    needs_key = True
    needs_model = True

    async def make(self, request):
        body = {"model": self.model or "gpt-image-1", "prompt": request.prompt, "n": 1, "size": f"{request.width}x{request.height}"}
        if self.model.startswith("dall-e"):
            body["response_format"] = "b64_json"
        async with self.client() as client:
            reply = self.ok(await client.post(f"{self.endpoint}/images/generations", json=body))
            item = reply.json()["data"][0]
            if item.get("b64_json"):
                return check_picture(base64.b64decode(item["b64_json"], validate=True))
            raise ImageError("bad")


class A1111(Backend):
    """Automatic1111 / Forge: POST /sdapi/v1/txt2img."""

    name = "a1111"

    async def make(self, request):
        body = {"prompt": request.prompt, "negative_prompt": request.negative, "width": request.width, "height": request.height,
                "steps": request.steps or 25, "seed": -1 if request.seed is None else request.seed, "batch_size": 1}  # fmt: skip
        if self.model:
            body["override_settings"] = {"sd_model_checkpoint": self.model}
        async with self.client() as client:
            reply = self.ok(await client.post(f"{self.endpoint}/sdapi/v1/txt2img", json=body))
            data = reply.json()
            seed = None
            with_info = data.get("info")
            if isinstance(with_info, str):
                try:
                    seed = json.loads(with_info).get("seed")
                except ValueError:
                    seed = None
            return check_picture(base64.b64decode(data["images"][0], validate=True), seed if isinstance(seed, int) else None)


class ComfyUI(Backend):
    """ComfyUI: queue a plain text-to-image graph, wait for its history, fetch the file."""

    name = "comfyui"
    needs_model = True  # The checkpoint file name

    def graph(self, request, seed):
        return {
            "3": {"class_type": "KSampler", "inputs": {"seed": seed, "steps": request.steps or 25, "cfg": 7, "sampler_name": "euler",
                  "scheduler": "normal", "denoise": 1, "model": ["4", 0], "positive": ["6", 0], "negative": ["7", 0], "latent_image": ["5", 0]}},  # fmt: skip
            "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": self.model}},
            "5": {"class_type": "EmptyLatentImage", "inputs": {"width": request.width, "height": request.height, "batch_size": 1}},
            "6": {"class_type": "CLIPTextEncode", "inputs": {"text": request.prompt, "clip": ["4", 1]}},
            "7": {"class_type": "CLIPTextEncode", "inputs": {"text": request.negative, "clip": ["4", 1]}},
            "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
            "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "fairy", "images": ["8", 0]}},
        }  # fmt: skip

    async def make(self, request):
        if not self.model:
            raise ImageError("model")
        seed = request.seed if request.seed is not None else secrets.randbelow(2**32)
        async with self.client() as client:
            queued = self.ok(await client.post(f"{self.endpoint}/prompt", json={"prompt": self.graph(request, seed), "client_id": str(uuid.uuid4())}))
            prompt_id = queued.json()["prompt_id"]
            try:
                while True:
                    history = self.ok(await client.get(f"{self.endpoint}/history/{prompt_id}")).json()
                    if prompt_id in history:
                        break
                    await asyncio.sleep(POLL)
                files = history[prompt_id]["outputs"]["9"]["images"][0]
            except asyncio.CancelledError:
                try:
                    await client.post(f"{self.endpoint}/interrupt", timeout=3.0)  # Stop the job on the server too
                except (httpx.HTTPError, OSError):
                    pass
                raise
            query = urlencode({"filename": files["filename"], "subfolder": files.get("subfolder", ""), "type": files.get("type", "output")})
            return check_picture(self.ok(await client.get(f"{self.endpoint}/view?{query}")).content, seed)


BACKENDS = {cls.name: cls for cls in (OpenAIImages, A1111, ComfyUI)}


def gallery() -> Path:
    folder = paths.data_dir() / "images"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def save(picture: Picture, folder: Path | None = None, now=time.time) -> Path:
    """Keep the picture in the gallery folder; the name is the time and a few random letters."""
    folder = folder or gallery()
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(now()))
    path = folder / f"{stamp}-{secrets.token_hex(3)}.{picture.kind}"
    path.write_bytes(picture.data)
    return path


DRAW = re.compile(
    r"^(?:ช่วย|ขอ|ให้)?\s*(?:วาด|เจน|สร้าง|ทำ|gen(?:erate)?|draw|create|make|paint)\s*(?:ให้|me\b)?\s*(?:an?\s+)?"
    r"(?:รูป(?:ภาพ)?|ภาพ|image|picture|pic|photo|illustration)\s*(?:of|ของ|เป็น|ว่า)?\s*(.+)$",
    re.I | re.S,
)


def image_goal(text: str) -> str | None:
    """The thing to draw when the user asks for a picture, else None."""
    found = DRAW.match(text.strip())
    return found[1].strip() if found and len(found[1].strip()) >= 2 else None


REFINE = (
    "Turn the user's request into ONE detailed English prompt for an image generator: subject, setting, style, light, "
    "composition, in one or two sentences, under 80 words. No quotes, no explanation, no names of living artists."
)


async def refine(provider, request: str) -> str:
    """The chat model's better prompt, or the user's own words when it fails or says nothing useful."""
    from .core import Message

    try:
        async with asyncio.timeout(60):
            parts = []
            async for chunk in provider.stream([Message("user", request)], system=REFINE):
                parts.append(chunk)
                if sum(map(len, parts)) > 1500:
                    break
        text = " ".join("".join(parts).split()).strip(" \"'")
    except Exception:  # noqa: BLE001 - any failure means: use the user's words
        return request
    return text if 8 <= len(text) <= MAX_PROMPT else request
