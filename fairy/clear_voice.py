"""A voice close to a person's, on the processor and without PyTorch: Young clear of Wayu Paxa TTS Edge.

Its weights are the author's own files (CC BY-NC 4.0, https://huggingface.co/wayu-ai/wayu-paxa-tts-edge), fetched
only after a yes. The graphs in assets/voice hold the calculation and say where in model.pth each weight lies, so
nothing is converted on the user's PC and the file is never unpickled.
"""

import os
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .thai_sounds import TABLES, Reader

RATE = 24000
GAIN = 1.5  # As loud as the older voice
TUNES = {"fairy": (1.03, 0.75)}  # Style: how high, and how much of the rise and fall is kept
MOST = 510  # Sounds the model takes at once


def folder() -> Path | None:
    """Where the voice is, once all of it is on this PC."""
    from .model_files import Library, load_catalog

    return Library().speech(load_catalog().reading)


class ClearVoice:
    def __init__(self):
        import numpy as np
        import onnxruntime as ort

        here = folder()
        if here is None:
            raise FileNotFoundError("the clear voice is not on this PC")
        options = ort.SessionOptions()
        options.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 4) // 2))
        options.inter_op_num_threads = 1
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        options.add_session_config_entry(
            "session.model_external_initializers_file_folder_path", str(here)
        )

        def graph(name):
            data = TABLES.with_name(name).read_bytes()
            return ort.InferenceSession(data, options, providers=["CPUExecutionProvider"])

        with ThreadPoolExecutor(3) as loading:  # Side by side: she begins to speak 0.6 s sooner
            parts = [loading.submit(graph, name) for name in ("plan.onnx", "speak.onnx")]
            parts.append(loading.submit(Reader))
        self.plan, self.speak, self.reader = (part.result() for part in parts)

        with zipfile.ZipFile(here / "voices" / "f_young_clear.pt") as saved:
            self.styles = np.frombuffer(saved.read("f_young_clear/data/0"), "<f4").reshape(-1, 256)

    def render(self, text, speed=1.0, tune=(1.0, 1.0)):
        """The samples for a phrase of Thai and English words, at RATE. `tune`: how high, how much rise and fall."""
        import numpy as np

        ids = [self.reader.vocab[c] for c in self.reader(text) if c in self.reader.vocab][:MOST]
        if not ids:
            return np.zeros(1, np.float32)
        style = self.styles[min(len(ids), len(self.styles)) - 1][None]
        lasts, prosody, sounds = self.plan.run(
            None, {"ids": np.array([[0, *ids, 0]], np.int64), "style": style}
        )
        frames = np.maximum(np.round(lasts[0] / (speed * self.reader.pace)), 1).astype(int)
        said = {"prosody": prosody.repeat(frames, 1), "text": sounds.repeat(frames, 1)}
        said |= {"style": style, "tune": np.array(tune, np.float32)}
        sound = (self.speak.run(None, said)[0] * GAIN).clip(-0.95, 0.95)
        # The pause after a phrase is Fairy's own, by its mark. The quiet before it stays: without it Fairy's own ear
        # took the first word for another one
        loud = np.flatnonzero(np.abs(sound) > 0.01)
        return sound[: loud[-1] + RATE // 10] if len(loud) else sound
