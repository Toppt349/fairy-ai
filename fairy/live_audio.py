"""Qt-free bidirectional PCM audio I/O for Gemini Multimodal Live API.

- Captures 16 kHz mono int16 PCM in 30 ms blocks for live streaming to the model.
- Plays 24 kHz mono int16 PCM returned by the model on a dedicated daemon thread, with instant
  `flush_output()` on user barge-in (`interrupted`) and clean shutdown.
"""

from __future__ import annotations

import asyncio
import queue
import threading
from time import monotonic

OUTPUT_RATE = 24000
ECHO = 0.4  # Seconds the speakers and the room still sound after the last word


def available() -> bool:
    try:
        import sounddevice  # noqa: F401
    except ImportError:
        return False
    return True


class LiveAudioIO:
    """Manages 16 kHz mic input and 24 kHz speaker output safely across threads."""

    def __init__(self, device: str | int | None = None) -> None:
        self.device = device or None
        self._in_stream = None
        self._audio_loop = None
        self._send_task = None
        self._out_queue: queue.Queue[bytes | None] = queue.Queue()  # A long answer comes faster than it plays
        self._out_stop = threading.Event()
        self._out_thread: threading.Thread | None = None
        self._muted = False
        self._speaking_until = 0.0
        self._late = 0.0  # Seconds the sound card holds a sound before it is heard

    def set_muted(self, muted: bool) -> None:
        self._muted = bool(muted)

    def start_input(self, loop: asyncio.AbstractEventLoop, on_pcm) -> bool:
        """Start streaming 16 kHz mono int16 PCM blocks to async callback `on_pcm(bytes)`."""
        if not available():
            return False
        from .voice_audio import (
            open_input,  # Finds the chosen microphone among the entries that share its name
        )

        pending = asyncio.Queue(maxsize=16)
        self._audio_loop = loop

        def enqueue(chunk):
            if pending.full():
                pending.get_nowait()
            pending.put_nowait(chunk)

        async def send():
            while True:
                chunk = await pending.get()
                await on_pcm(chunk)

        self._send_task = loop.create_task(send())

        def callback(chunk):
            if chunk and not self._muted and loop.is_running():
                if monotonic() < self._speaking_until + self._late + ECHO:
                    chunk = bytes(len(chunk))  # Else the model hears itself in the speakers and answers itself
                loop.call_soon_threadsafe(enqueue, chunk)

        try:
            self._in_stream = open_input(self.device, callback)
            self._in_stream.start()
            return True
        except Exception:  # noqa: BLE001
            self.close()
            return False

    def start_output(self) -> bool:
        """Start the 24 kHz mono int16 PCM playback worker thread."""
        if not available():
            return False
        if self._out_thread is not None and self._out_thread.is_alive():
            return True
        self._out_stop.clear()
        self._out_thread = threading.Thread(target=self._play_loop, daemon=True)
        self._out_thread.start()
        return True

    def play_output(self, pcm_24k: bytes) -> None:
        if not pcm_24k or self._out_stop.is_set():
            return
        self._speaking_until = max(self._speaking_until, monotonic()) + len(pcm_24k) / 2 / OUTPUT_RATE
        self._out_queue.put_nowait(pcm_24k)

    def flush_output(self) -> None:
        """Immediately discard any queued AI speech (e.g. on user barge-in)."""
        self._speaking_until = min(self._speaking_until, monotonic())
        while True:
            try:
                self._out_queue.get_nowait()
            except queue.Empty:
                break

    def _play_loop(self) -> None:
        try:
            import sounddevice as sd
        except ImportError:
            return
        stream = None
        try:
            stream = sd.RawOutputStream(samplerate=OUTPUT_RATE, channels=1, dtype="int16")
            stream.start()
            self._late = float(stream.latency)
            while not self._out_stop.is_set():
                try:
                    chunk = self._out_queue.get(timeout=0.15)
                except queue.Empty:
                    continue
                if chunk is None or self._out_stop.is_set():
                    break
                stream.write(chunk)
        except Exception:  # noqa: BLE001
            pass
        finally:
            if stream is not None:
                try:
                    stream.stop()
                    stream.close()
                except Exception:  # noqa: BLE001
                    pass

    def close(self) -> None:
        self._out_stop.set()
        task, self._send_task = self._send_task, None
        if task is not None and self._audio_loop is not None and not self._audio_loop.is_closed():
            self._audio_loop.call_soon_threadsafe(task.cancel)
        self.flush_output()
        if self._in_stream is not None:
            try:
                self._in_stream.stop()
                self._in_stream.close()
            except Exception:  # noqa: BLE001
                pass
            self._in_stream = None
        self._out_queue.put_nowait(None)
        if self._out_thread is not None and self._out_thread.is_alive():
            self._out_thread.join(timeout=1.0)
        self._out_thread = None
