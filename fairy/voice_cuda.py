"""Optional isolated CUDA transformer. The voice process keeps its DirectML runtime."""

import io
import subprocess
import sys
import threading
import weakref
from contextlib import suppress
from pathlib import Path


def _send(pipe, payload):
    pipe.write(len(payload).to_bytes(4, "little"))
    pipe.write(payload)
    pipe.flush()


def _receive(pipe):
    header = pipe.read(4)
    size = int.from_bytes(header, "little")
    if len(header) != 4 or not 0 < size <= 128 * 1024 * 1024:
        raise ValueError("Invalid speech buffer")
    data = pipe.read(size)
    if len(data) != size:
        raise EOFError("Incomplete speech buffer")
    return io.BytesIO(data)


def _close(process, marker=None):
    if marker:
        from .resource_policy import release_voice

        release_voice(marker)
    with suppress(OSError, subprocess.TimeoutExpired):
        if process.poll() is None:
            process.kill()
        process.wait(timeout=5)
    # Closing a buffered writer can attempt a final flush into a dead pipe.
    for pipe in (process.stdin, process.stdout):
        with suppress(OSError):
            pipe.close()


class CudaVoice:
    """One private pair of pipes per speaker. ReferenceVoice serializes requests."""

    def __init__(self, root):
        self.process = subprocess.Popen(
            [sys.executable, "-I", str(Path(__file__).resolve()), str(root)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        from .resource_policy import voice_handle

        self.close = weakref.finalize(self, _close, self.process, voice_handle(True))

    def render(self, features, interrupted):
        import numpy as np

        request = io.BytesIO()
        np.savez(request, *features[:7])
        writer, reader = self.process.stdin, self.process.stdout
        watchdog = threading.Timer(25, self.process.kill)
        watchdog.daemon = True
        watchdog.start()
        try:
            _send(writer, request.getbuffer())
            for _ in range(20):
                if reader.read(1) != b"?":
                    raise EOFError("CUDA speech unavailable")
                stop = interrupted.is_set()
                writer.write(b"x" if stop else b"+")
                writer.flush()
                if stop:
                    return None
            latent = np.load(_receive(reader), allow_pickle=False)
            if (
                latent.shape != features[0].shape
                or latent.dtype != features[0].dtype
                or not np.isfinite(latent).all()
            ):
                raise ValueError("Invalid CUDA speech result")
            return latent
        finally:
            watchdog.cancel()


def denoise(ort, graph, features, interrupted):
    """Keep conditioning and denoising state on CUDA for all 20 model steps."""
    import numpy as np

    inputs = graph.get_inputs()
    outputs = graph.get_outputs()
    binding = graph.io_binding()
    values = [ort.OrtValue.ortvalue_from_numpy(x, "cuda", 0) for x in features[:7]]
    for spec, value in zip(inputs[:7], values, strict=True):
        binding.bind_ortvalue_input(spec.name, value)
    step = ort.OrtValue.ortvalue_from_numpy(np.zeros(1, np.int32), "cuda", 0)
    binding.bind_ortvalue_input(inputs[7].name, step)
    for _ in range(20):
        if interrupted():
            return None
        binding.clear_binding_outputs()
        for spec in outputs[:2]:
            binding.bind_output(spec.name, "cuda", 0)
        graph.run_with_iobinding(binding)
        latent, step = binding.get_outputs()
        binding.bind_ortvalue_input(inputs[0].name, latent)
        binding.bind_ortvalue_input(inputs[7].name, step)
    return latent.numpy()


def serve(root, reader, writer):
    sys.path.insert(0, str(root / "cuda124"))
    import numpy as np
    import onnxruntime as ort

    ort.preload_dlls(directory="")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    cuda = {
        "arena_extend_strategy": "kSameAsRequested",
        "cudnn_conv_algo_search": "HEURISTIC",
        "cudnn_conv1d_pad_to_nc1d": 1,
        "use_tf32": 1,
    }
    graph = ort.InferenceSession(
        str(root / "Transformer.onnx"), options, providers=[("CUDAExecutionProvider", cuda)]
    )
    if graph.get_providers()[0] != "CUDAExecutionProvider":
        return

    def stopped():
        writer.write(b"?")
        writer.flush()
        return reader.read(1) != b"+"

    while reader.peek(1):
        with np.load(_receive(reader), allow_pickle=False) as packet:
            features = list(packet.values())
        result = denoise(ort, graph, features, stopped)
        if result is not None:
            buffer = io.BytesIO()
            np.save(buffer, result, allow_pickle=False)
            _send(writer, buffer.getbuffer())


if __name__ == "__main__":
    output = sys.stdout.buffer
    original = sys.stdout
    sys.stdout = sys.stderr
    serve(Path(sys.argv[1]), sys.stdin.buffer, output)
