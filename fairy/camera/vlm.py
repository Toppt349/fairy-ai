"""A small vision-language model that runs on this PC: SmolVLM2-256M (Hugging Face, Apache-2.0) through onnxruntime.

It looks at one camera picture and answers a question about it in English. Its answer is only a clue, and a small model
can be wrong, so Fairy hands it to the chat model as text ("the local vision model says ..."), which answers in Thai;
no picture has to leave the PC, even when the chat model is online, and a chat model that cannot see pictures still gets
eyes. Nothing is saved. The three ONNX files (int8, about 260 MB with the tokenizer) are downloaded only after the user
says yes; the model is loaded for a question and given back when the camera closes or the switch is turned off.

How it runs: the picture is scaled to fit 512x512 (padded, with a mask), the vision encoder turns it into 64 vectors,
those replace the 64 `<image>` tokens of the prompt, and a merged decoder with a key/value cache writes the answer one
token at a time (greedy, short).
"""

import json
import time
from pathlib import Path

from PySide6.QtCore import QEventLoop, QThread, QTimer, Signal

from .models import ModelStore
from .trackers import ModelMissing

SIZE = 512
IMAGE_TOKENS = 64
IMAGE_TOKEN = 49190
FAKE_AROUND = 49189
GLOBAL_IMAGE = 49152
END = 49279  # <end_of_utterance>
LAYERS = 30
KV_HEADS = 3
HEAD_DIM = 64
KEYS = ("vlm_vision", "vlm_decoder", "vlm_embed", "vlm_tokenizer")
DEFAULT_QUESTION = (
    "Describe the picture in one or two short sentences. Only say what is clearly visible."
)
HOLDING_QUESTION = "What object is the person holding in their hand? Answer in one short sentence. If no hand holds anything, say so."


def prompt_text(question: str) -> str:
    """The chat format SmolVLM2 was trained with, with the picture's tokens in place."""
    picture = (
        "<fake_token_around_image><global-img>"
        + "<image>" * IMAGE_TOKENS
        + "<fake_token_around_image>"
    )
    return f"<|im_start|>User:{picture}{question.strip()}<end_of_utterance>\nAssistant:"


def prepare(rgb):
    """(pixel_values, mask) for the vision encoder: the picture fitted into 512x512 with the rest padded."""
    import numpy as np
    from PIL import Image

    image = Image.fromarray(np.ascontiguousarray(rgb)).convert("RGB")
    width, height = image.size
    scale = SIZE / max(width, height)
    image = image.resize(
        (max(1, round(width * scale)), max(1, round(height * scale))), Image.Resampling.LANCZOS
    )
    pixels = np.asarray(image, np.float32) / 255.0
    pixels = (pixels - 0.5) / 0.5
    canvas = np.zeros((SIZE, SIZE, 3), np.float32)
    canvas[: pixels.shape[0], : pixels.shape[1]] = pixels
    mask = np.zeros((SIZE, SIZE), bool)
    mask[: pixels.shape[0], : pixels.shape[1]] = True
    return canvas.transpose(2, 0, 1)[None, None], mask[None, None]


class VisionLanguageModel:
    def __init__(self, store: ModelStore, threads: int = 4):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        missing = [key for key in KEYS if not store.has(key)]
        if missing:
            raise ModelMissing(missing[0])
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.log_severity_level = 3

        def session(key):
            return ort.InferenceSession(
                str(store.path(key)), options, providers=["CPUExecutionProvider"]
            )

        self.vision, self.decoder, self.embed = (
            session("vlm_vision"),
            session("vlm_decoder"),
            session("vlm_embed"),
        )
        self.tokenizer = Tokenizer.from_file(str(store.path("vlm_tokenizer")))
        self.cache_names = [
            (f"past_key_values.{i}.key", f"past_key_values.{i}.value") for i in range(LAYERS)
        ]

    def look(self, rgb):
        pixels, mask = prepare(rgb)
        features = self.vision.run(None, {"pixel_values": pixels, "pixel_attention_mask": mask})[0]
        return features.reshape(-1, features.shape[-1])[:IMAGE_TOKENS]

    def ask(self, rgb, question: str = DEFAULT_QUESTION, max_tokens: int = 60) -> str:
        """The model's English answer about this picture (RGB, any size)."""
        import numpy as np

        features = self.look(rgb)
        ids = np.asarray(
            self.tokenizer.encode(prompt_text(question), add_special_tokens=False).ids, np.int64
        )[None]
        embedded = self.embed.run(None, {"input_ids": ids})[0]
        spots = np.nonzero(ids[0] == IMAGE_TOKEN)[0]
        if len(spots) != len(features):
            raise ValueError("the picture's tokens do not match the prompt")
        embedded[0, spots] = features
        past = {
            name: np.zeros((1, KV_HEADS, 0, HEAD_DIM), np.float32)
            for pair in self.cache_names
            for name in pair
        }
        length = embedded.shape[1]
        out: list[int] = []
        step_embeds, step_positions = embedded, np.arange(length, dtype=np.int64)[None]
        for _ in range(max_tokens):
            feed = {
                "inputs_embeds": step_embeds,
                "attention_mask": np.ones((1, length), np.int64),
                "position_ids": step_positions,
                **past,
            }
            result = self.decoder.run(None, feed)
            token = int(result[0][0, -1].argmax())
            if token in (END, 2):
                break
            out.append(token)
            for index, (key, value) in enumerate(self.cache_names):
                past[key], past[value] = result[1 + 2 * index], result[2 + 2 * index]
            length += 1
            step_embeds = self.embed.run(None, {"input_ids": np.asarray([[token]], np.int64)})[0]
            step_positions = np.asarray([[length - 1]], np.int64)
        return self.tokenizer.decode(out, skip_special_tokens=True).strip()

    def close(self) -> None:
        self.vision = self.decoder = self.embed = self.tokenizer = None


def describe(store: ModelStore, rgb, question: str = DEFAULT_QUESTION) -> str:
    """Load, ask once, give back. For a one-off question the models are not kept in memory."""
    model = VisionLanguageModel(store)
    try:
        return model.ask(rgb, question)
    finally:
        model.close()


def config_ok(folder) -> bool:
    """True when a SmolVLM2 config.json sits next to the files and has the sizes this code expects."""
    try:
        data = json.loads((Path(folder) / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    text = data.get("text_config", {})
    return (
        text.get("num_hidden_layers") == LAYERS
        and text.get("num_key_value_heads") == KV_HEADS
        and data.get("image_token_id") == IMAGE_TOKEN
    )


class AskWorker(QThread):
    """Runs one question off the window's thread, so the app stays alive while the model thinks."""

    done = Signal(str, str)  # answer, error text

    def __init__(self, store: ModelStore, rgb, question: str, parent=None):
        super().__init__(parent)
        self.store, self.rgb, self.question = store, rgb, question

    def run(self) -> None:
        try:
            self.done.emit(describe(self.store, self.rgb, self.question), "")
        except Exception as error:  # A model that will not load or run must not break the chat
            self.done.emit("", f"{type(error).__name__}")


def ask_in_background(
    store: ModelStore, rgb, question: str = DEFAULT_QUESTION, timeout: float = 45.0
):
    """(answer, error) for one picture, waiting with the app's event loop running. ("", "timeout") when too slow."""
    result: list = []
    loop = QEventLoop()
    worker = AskWorker(store, rgb.copy(), question)

    def take(answer, error):
        result.append((answer, error))
        loop.quit()

    worker.done.connect(take)
    QTimer.singleShot(int(timeout * 1000), loop.quit)
    started = time.monotonic()
    worker.start()
    loop.exec()
    worker.done.disconnect(take)
    if not result:
        worker.wait(
            2000
        )  # It may still be running: let it finish on its own, the answer is not wanted
        return "", "timeout" if time.monotonic() - started >= timeout - 0.5 else "interrupted"
    worker.wait(2000)
    worker.deleteLater()
    return result[0]
