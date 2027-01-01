"""Optional local Thai reference voice. Audio and weights stay in the user data folder."""

import json
import logging
import sys
import threading
import wave
from collections import OrderedDict

from .paths import data_dir

RATE = 24000

# Median pitch, relative phrase duration at synthesis, pause multiplier,
# high-frequency emphasis and a gentle pitch contour across the phrase.
TONES = {
    "reference_jp_digital": (278, 1.02, 0.83, 0.08, (1.00, 1.012, 1.0, 1.006, 0.98)),
    "reference_jp": (250, 1.06, 1.15, -0.30, (0.99, 1.025, 1.01, 1.00, 0.96)),
    "reference_en": (218, 0.96, 1.22, 0.46, (1.02, 1.00, 1.015, 0.99, 0.94)),
    "reference_cn": (264, 1.00, 0.78, 0.19, (1.00, 1.02, 0.985, 1.02, 0.98)),
}
STYLES = ("reference", *TONES)


def soften_vowels(audio):
    """Reduce prominent upper vowel resonances in voiced frames at 24 kHz."""
    import numpy as np

    # Symmetric filters keep the extracted band aligned with the original.
    taps = np.arange(-48, 49)
    window = np.hanning(len(taps))

    def lowpass(hz):
        cutoff = 2 * hz / RATE
        kernel = cutoff * np.sinc(cutoff * taps) * window
        return kernel / kernel.sum()

    def power(signal):
        # Centered 24 ms RMS window with smooth transitions between syllables.
        energy = np.cumsum(np.pad(signal * signal, (288, 288)))
        return np.maximum(0, energy[576:] - energy[:-576]) / 576

    body = power(np.convolve(audio, lowpass(1150), mode="same"))
    band = np.convolve(audio, lowpass(4550) - lowpass(1850), mode="same")
    upper = power(band)
    voiced = body / (body + 0.001)
    prominence = upper / (upper + 0.018 * body + 0.000015)
    reduction = 0.75 * voiced * prominence
    return audio - band * np.convolve(reduction, np.hanning(241) / 120, mode="same")


def _japanese_positions(samples, frames, target):
    """Limit sustained pitch peaks smoothly, leaving short Thai tone movements intact."""
    import numpy as np

    centers = np.arange(len(frames)) * 480 + 600
    active = frames.std(axis=1) > 0.012
    voiced = frames[active]
    if len(voiced) < 4:
        return np.arange(len(samples))
    spectrum = np.fft.rfft((voiced - voiced.mean(axis=1, keepdims=True)) * np.hanning(1200), 2048)
    corr = np.fft.irfft(abs(spectrum) ** 2)[:, :173]
    corr /= corr[:, :1]
    # The old lower lag bound missed voices above 369 Hz and could pick a subharmonic.
    band = corr[:, 48:172]
    peaks = (band > corr[:, 47:171]) & (band >= corr[:, 49:173])
    peaks &= band >= np.maximum(0.56, 0.91 * band.max(axis=1, keepdims=True))
    good = peaks.any(axis=1)
    if good.sum() < 4:
        return np.arange(len(samples))
    pitch = RATE / (48 + peaks[good].argmax(axis=1))
    base = np.clip(target / np.median(pitch), 0.88, 1.09)
    # Roll off the upper register gradually. Interpolate through unvoiced gaps
    # with no additional shift so that sibilants keep their original timing.
    correction = np.zeros(len(frames))
    correction[np.flatnonzero(active)[good]] = np.clip((pitch * base - 284) / 175, 0, 1)
    correction = np.convolve(np.pad(correction, 2, mode="edge"), [0.1, 0.2, 0.4, 0.2, 0.1], mode="valid")
    ratios = base * (1 - 0.21 * correction)
    # Integrate the inverse rate on the source timeline to preserve the last syllable.
    source = np.arange(len(samples))
    timeline = np.cumsum(1 / np.interp(source, centers, ratios))
    timeline -= timeline[0]
    return np.interp(np.arange(timeline[-1] + 1), timeline, source)


def tune(samples, style):
    """Match voiced pitch while retaining Thai syllable tones and avoiding hard clipping."""
    import numpy as np

    if style not in TONES or len(samples) < 1200:
        return samples
    target, _, _, presence, contour = TONES[style]
    frames = np.lib.stride_tricks.sliding_window_view(samples, 1200)[::480]
    if style == "reference_jp":
        positions = _japanese_positions(samples, frames, target)
    else:
        frames = frames[frames.std(axis=1) > 0.012]
        if not len(frames):
            return samples
        spectrum = np.fft.rfft((frames - frames.mean(axis=1, keepdims=True)) * np.hanning(1200), 2048)
        corr = np.fft.irfft(abs(spectrum) ** 2)[:, :171]
        lag = corr[:, 65:].argmax(axis=1) + 65
        voiced = corr[:, 65:].max(axis=1) > 0.52 * corr[:, 0]
        median = np.median(RATE / lag[voiced]) if voiced.sum() >= 4 else 240
        ratio = np.clip(target / median, 0.86, 1.16)
        step = np.interp(np.linspace(0, 4, int(len(samples) / ratio * 1.1)), np.arange(5), contour)
        positions = np.cumsum(step) * ratio
        positions -= positions[0]
    audio = np.interp(positions[positions < len(samples)], np.arange(len(samples)), samples)
    # Negative presence softens sharp consonants, positive values add brightness.
    smooth = np.convolve(audio, [0.25, 0.5, 0.25], mode="same")
    audio += presence * (audio - smooth)
    if style == "reference_jp":
        audio = soften_vowels(audio)
    elif style == "reference_jp_digital":
        from .voice_fx import shine

        # Give the voice a steady electronic texture without erasing Thai tones.
        bright = shine(audio.astype(np.float32), RATE)
        time = np.arange(len(bright)) / RATE
        carrier = np.cos(2 * np.pi * 64 * time)
        audio = np.tanh(1.45 * bright * (1 + 0.28 * carrier)) / 1.32
    audio *= min(1.0, 0.96 / max(1e-6, np.max(abs(audio))))
    return audio.astype(np.float32)


def available():
    root = data_dir() / "voice-reference"
    return all((root / name).is_file() for name in (
        "reference.wav", "reference.txt", "vocab.json", "Preprocess.onnx", "Transformer.onnx",
        "Vocoder.onnx", "deps/vachana_g2p/__init__.py",
    ))


class ReferenceVoice:
    cuda = None

    def __init__(self):
        import numpy as np

        root = data_dir() / "voice-reference"
        # Only the speech process loads the optional DirectML build.
        runtime = str(root / "dml")
        sys.path.insert(0, runtime)
        try:
            import onnxruntime as ort
        finally:
            sys.path.remove(runtime)
        deps = str(root / "deps")
        if deps not in sys.path:
            sys.path.append(deps)
        from vachana_g2p import th2ipa

        self.lock = threading.Lock()
        self.recent = OrderedDict()
        self.phonemes = th2ipa
        self.prefix = th2ipa((root / "reference.txt").read_text("utf8").strip()) + ". "
        self.vocab = json.loads((root / "vocab.json").read_text("utf8"))["vocab"]
        with wave.open(str(root / "reference.wav")) as wav:
            if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (RATE, 1, 2):
                raise ValueError("Invalid reference audio")
            self.audio = np.frombuffer(wav.readframes(RATE * 10), "<i2").reshape(1, 1, -1)
        options = ort.SessionOptions()
        options.enable_mem_pattern = False
        options.intra_op_num_threads = 4
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        if (root / "cuda124" / "enabled").is_file():
            from .voice_cuda import CudaVoice

            try:
                self.cuda = CudaVoice(root)
            except OSError as error:
                logging.getLogger(__name__).warning("CUDA voice start failed (%s)", type(error).__name__)
                self.cuda = None
        self._runtime = root, ort, options
        self.graphs = []
        for name in ("Preprocess", "Transformer", "Vocoder"):
            lazy = name == "Transformer" and self.cuda is not None
            self.graphs.append(None if lazy else self._session(name))

    def _session(self, name):
        root, ort, options = self._runtime
        providers = ["CPUExecutionProvider"]
        if name == "Transformer" and "DmlExecutionProvider" in ort.get_available_providers():
            index = int((root / "adapter.txt").read_text("ascii")) if (root / "adapter.txt").exists() else 0
            providers.insert(0, ("DmlExecutionProvider", {"device_id": index}))
        return ort.InferenceSession(str(root / (name + ".onnx")), options, providers=providers)

    def run(self, index, *values):
        if index == 1 and self.graphs[1] is None:
            self.graphs[1] = self._session("Transformer")
        graph = self.graphs[index]
        return graph.run(None, {key.name: value for key, value in zip(graph.get_inputs(), values, strict=True)})

    def _denoise(self, features, interrupted):
        import numpy as np

        if interrupted.is_set():
            return None
        if self.cuda is not None:
            try:
                return self.cuda.render(features, interrupted)
            except Exception as error:
                # Keep the identical noise and reference when replaying on DirectML.
                logging.getLogger(__name__).warning("CUDA voice fallback (%s)", type(error).__name__)
                worker, self.cuda = self.cuda, None
                worker.close()
        latent, step = features[0], np.zeros(1, np.int32)
        for _ in range(20):
            if interrupted.is_set():
                return None
            latent, step = self.run(1, latent, *features[1:7], step)[:2]
        return latent

    def render(self, text, speed, interrupted, *, steady=False):
        import numpy as np

        with self.lock:
            if interrupted.is_set():
                return None
            key = (text, speed, steady)
            if key in self.recent:
                self.recent.move_to_end(key)
                return self.recent[key]
            phrase = self.phonemes(text, eng_spell=True)
            if not phrase.strip():
                return None
            ids = np.array([[int(self.vocab.get(c, 0)) for c in self.prefix + phrase]], np.int32)
            frames = int((5 * len(phrase) - 2.5 * phrase.count(" ")) / speed)
            duration = np.array([self.audio.size // 256 + 1 + max(20, frames)], np.int64)
            features = self.run(0, self.audio, ids, duration)
            if steady:
                # F5 Preprocess emits standard normal initial noise. Keep the same
                # sequence across phrases, cache evictions and process restarts.
                noise = np.random.default_rng(42).standard_normal(features[0].shape, dtype=np.float32)
                features = [noise, *features[1:]]
            latent = self._denoise(features, interrupted)
            if latent is None or interrupted.is_set():
                return None
            signal = self.run(2, latent, features[7])[0]
            if interrupted.is_set():
                return None
            samples = signal.flatten().astype(np.float32) / 32768
            if len(samples) <= RATE * 10:
                self.recent[key] = samples
                if len(self.recent) > 12:
                    self.recent.popitem(last=False)
            return samples
