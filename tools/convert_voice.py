"""Make fairy/assets/voice: the clear voice (Young clear of Wayu Paxa TTS Edge) for ONNX Runtime, without PyTorch.

    python tools/convert_voice.py <folder with model.pth and config.json>

For the developer only, in an environment of its own: pip install torch kokoro onnx onnxscript tltk==1.16 misaki==0.9.4.
`plan.onnx` and `speak.onnx` hold no weights: they point into the author's own model.pth, which each PC downloads
from the author. `reading.npz` holds the tables of fairy/thai_sounds.py.
"""

import hashlib
import importlib.resources
import json
import re
import struct
import sys
import zipfile
from pathlib import Path

import numpy as np
import onnx
import torch
import torch.nn.functional as F
from kokoro import KModel
from kokoro.custom_stft import CustomSTFT
from kokoro.istftnet import SineGen

FOLDER = Path(sys.argv[1])
MODEL = FOLDER / "model.pth"
OUT = Path(__file__).resolve().parent.parent / "fairy" / "assets" / "voice"
VOICE = "f_young_clear"

def transform(self, waveform):
    pad = self.n_fft // 2
    x = F.pad(waveform, (pad, pad), mode="replicate").unsqueeze(1)
    real = F.conv1d(x, self.weight_forward_real, stride=self.hop_length)
    imag = F.conv1d(x, self.weight_forward_imag, stride=self.hop_length)
    phase = torch.atan2(imag, real)
    return torch.sqrt(real**2 + imag**2 + 1e-14), torch.where((imag == 0) & (real < 0), torch.pi, phase)


def sine(self, f0_values):
    rad = (f0_values / self.sampling_rate) % 1
    start = torch.rand_like(rad[:, :1, :]) * torch.tensor([0.0] + [1.0] * (self.dim - 1))
    rad = torch.cat([rad[:, :1, :] + start, rad[:, 1:, :]], dim=1)
    rad = F.interpolate(rad.transpose(1, 2), scale_factor=1 / self.upsample_scale, mode="linear").transpose(1, 2)
    phase = torch.cumsum(rad, dim=1) * 2 * torch.pi
    phase = F.interpolate(phase.transpose(1, 2) * self.upsample_scale, scale_factor=float(self.upsample_scale), mode="linear").transpose(1, 2)
    return torch.sin(phase)


CustomSTFT.transform, SineGen._f02sine = transform, sine


class Plan(torch.nn.Module):
    """One sentence at a time, so nothing has to be masked or packed."""

    def __init__(self, k):
        super().__init__()
        self.k = k

    def forward(self, ids, style):
        k, s = self.k, style[:, 128:]
        d_en = k.bert_encoder(k.bert(ids, attention_mask=torch.ones_like(ids)))
        wide = s.unsqueeze(1).expand(-1, ids.shape[1], -1)
        x = torch.cat([d_en, wide], -1)
        lstms = k.predictor.text_encoder.lstms
        for lstm, norm in zip(lstms[::2], lstms[1::2]):
            x = torch.cat([norm(lstm(x)[0], s), wide], -1)
        lasts = torch.sigmoid(k.predictor.duration_proj(k.predictor.lstm(x)[0])).sum(-1)
        t = k.text_encoder.embedding(ids).transpose(1, 2)
        for c in k.text_encoder.cnn:
            t = c(t)
        return lasts, x, k.text_encoder.lstm(t.transpose(1, 2))[0]


class Speak(torch.nn.Module):
    def __init__(self, k):
        super().__init__()
        self.k = k

    def forward(self, prosody, text, style, tune):
        """`tune`: how much higher the voice is, and how much of its rise and fall is kept (1, 1: as it learnt it)."""
        f0, loud = self.k.predictor.F0Ntrain(prosody.transpose(1, 2), style[:, 128:])
        voiced, notes = (f0 > 50).float(), torch.log(f0.clamp(min=50))
        middle = (notes * voiced).sum() / voiced.sum().clamp(min=1)
        tuned = torch.exp(middle + (notes - middle) * tune[1]) * tune[0]
        f0 = torch.where(f0 > 50, tuned, f0)
        return self.k.decoder(text.transpose(1, 2), f0, loud, style[:, :128]).reshape(-1)


def places():
    """sha256 of every weight in model.pth -> (offset, length) in the file. An LSTM's weights share one block."""
    raw, blocks = MODEL.read_bytes(), {}
    for item in zipfile.ZipFile(MODEL).infolist():
        name, extra = struct.unpack("<HH", raw[item.header_offset + 26 : item.header_offset + 30])
        at = item.header_offset + 30 + name + extra
        blocks[hashlib.sha256(raw[at : at + item.file_size]).digest()] = at
    found = {}
    for part in torch.load(MODEL, map_location="cpu", weights_only=True).values():
        for w in part.values():
            block = blocks[hashlib.sha256(torch.empty(0, dtype=torch.uint8).set_(w.untyped_storage()).numpy()).digest()]
            if w.is_contiguous():
                at = block + w.storage_offset() * w.element_size()
                found[hashlib.sha256(w.numpy().tobytes()).digest()] = (at, w.numel() * w.element_size())
    return found


def thin(path, found):
    """Point the big weights at model.pth and keep the rest in the graph."""
    model = onnx.load(path)
    kept = moved = 0
    turns = []
    for w in model.graph.initializer:
        array = onnx.numpy_helper.to_array(w)
        spot = found.get(hashlib.sha256(array.tobytes()).digest()) if array.nbytes >= 256 else None
        if spot is None and array.ndim == 2 and array.nbytes >= 256:  # A linear layer the exporter turned on its side
            spot = found.get(hashlib.sha256(array.T.tobytes()).digest())
            if spot:
                turns.append(onnx.helper.make_node("Transpose", [w.name + "_stored"], [w.name], perm=[1, 0]))
                w.name, w.dims[:] = w.name + "_stored", array.T.shape
        if spot is None:
            kept += array.nbytes
            continue
        moved += array.nbytes
        w.ClearField("raw_data")
        w.ClearField("float_data")
        w.data_location = onnx.TensorProto.EXTERNAL
        del w.external_data[:]
        for key, value in (("location", "model.pth"), ("offset", spot[0]), ("length", spot[1])):
            w.external_data.add(key=key, value=str(value))
    for node in reversed(turns):
        model.graph.node.insert(0, node)
    for node in model.graph.node:
        del node.metadata_props[:]
        node.doc_string = ""
    del model.graph.value_info[:], model.graph.metadata_props[:], model.metadata_props[:]
    onnx.save(model, path)
    print(f"{path.name}: {path.stat().st_size / 1e6:.2f} MB, {len(model.graph.node)} steps, weights in model.pth {moved / 1e6:.1f} MB, in the graph {kept / 1e6:.2f} MB")

def graphs():
    k = KModel(config=str(FOLDER / "config.json"), model=str(MODEL), repo_id="x", disable_complex=True).eval()
    # kokoro's simple way back to a wave leaves out two factors: every band but the first and last counts
    # twice, and the overlapping windows add up to 1.5. Without them the lowest band is twice too loud.
    stft = k.decoder.generator.stft
    bands = torch.full((stft.freq_bins, 1, 1), 2 / 1.5)
    bands[0] = bands[-1] = 1 / 1.5
    stft.weight_backward_real *= bands
    stft.weight_backward_imag *= bands
    ids, style, dim = torch.randint(1, 100, (1, 37)), torch.randn(1, 256), torch.export.Dim
    plan, speak = Plan(k).eval(), Speak(k).eval()
    with torch.no_grad():
        _, prosody, text = plan(ids, style)
        frames = [x[:, :1].expand(-1, 83, -1).clone() for x in (prosody, text)]
        sounds, length = dim("sounds", min=3, max=510), dim("frames", min=8, max=6000)
        made = {
            "plan.onnx": torch.onnx.export(
                plan, (ids, style), dynamo=True, optimize=False, opset_version=20,
                input_names=["ids", "style"], output_names=["lasts", "prosody", "text"],
                dynamic_shapes=({1: sounds}, None),
            ),
            "speak.onnx": torch.onnx.export(
                speak, (*frames, style, torch.ones(2)), dynamo=True, optimize=False, opset_version=20,
                input_names=["prosody", "text", "style", "tune"], output_names=["sound"],
                dynamic_shapes=({1: length}, {1: length}, None, None),
            ),
        }  # fmt: skip
    from onnxscript import optimizer

    found = places()
    for name, program in made.items():  # Fold small things only: a folded weight is a copy
        optimizer.optimize(program.model, input_size_limit=2048, output_size_limit=2048)
        program.save(OUT / name, external_data=False)
        thin(OUT / name, found)


def tables():
    import tltk.nlp as nlp

    numbers = {name: i for i, name in enumerate(sorted({x for key in nlp.TriCount for x in key}))}
    triples = sorted((*(numbers[x] for x in key), n) for key, n in nlp.TriCount.items())
    first, second, third, counts = np.array(triples).T.astype(np.uint16)
    config = json.loads((FOLDER / "config.json").read_text("utf-8"))
    rules = {
        "patterns": [(pattern, list(dict.fromkeys(said))) for pattern, said in nlp.PRON.items()],
        "starts": nlp.stable["X"], "ends": nlp.stable["Y"], "pairs": nlp.AK,
        "vocab": config["vocab"], "pace": config["thai"]["voice_speeds"][VOICE],
    }  # fmt: skip
    readings = {}
    for line in (Path(nlp.__file__).parent / "PhSTrigram.sts").read_text("cp874").splitlines():
        syllables, times = line.rstrip().replace("<w>", "|").split("\t")
        around, sound = syllables.split("/")
        before, this, after = around.split("-")
        readings.setdefault(this, []).append(f"{before}\t{after}\t{sound}\t{int(float(times))}")
    texts = {
        "syllables": "\n".join(numbers),
        "patterns": json.dumps(rules, ensure_ascii=False),
        "readings": "\n\n".join("\n".join((this, *lines)) for this, lines in readings.items()),
        "english": english(),
    }
    packed = {name: np.frombuffer(text.encode(), np.uint8) for name, text in texts.items()}
    path = OUT / "reading.npz"
    np.savez_compressed(path, first=first, second=second, third=third, counts=counts, **packed)
    print(f"{path.name}: {path.stat().st_size / 1e6:.2f} MB, {len(triples)} triples, {len(readings)} syllables read")


def english():
    words = {}
    for name in ("us_silver.json", "us_gold.json"):  # The hand-checked list last, so it wins
        listed = json.loads((importlib.resources.files("misaki.data") / name).read_text("utf-8"))
        for word, sound in sorted(listed.items(), key=lambda item: item[0].islower()):  # may over May
            sound = sound["DEFAULT"] if isinstance(sound, dict) else sound
            if sound and re.fullmatch("[a-z']+", word.lower()):
                words[word.lower()] = sound.replace("ɾ", "T").replace("ʔ", "t")
    lines = sorted(f"{word}\t{sound}\n".encode() for word, sound in words.items())
    return b"".join(lines).decode()


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    tables()
    graphs()
