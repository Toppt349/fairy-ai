"""Five sound bands (bass to treble) of the music player's own sound, for the Island's bars.

Windows' process loopback (Windows 10 2004 and later) hands over only what the player and its child processes
play, so calls and notifications from other programs are not heard. A browser counts as one program, all its
tabs together. The sound stays in memory for a twentieth of a second, only five numbers leave this module, and
nothing is saved or sent.
"""

import threading
from ctypes import (
    POINTER,
    Structure,
    byref,
    c_float,
    c_int,
    c_ubyte,
    c_uint32,
    c_uint64,
    c_ulong,
    c_ushort,
    c_void_p,
    cast,
    sizeof,
    windll,
)
from ctypes.wintypes import DWORD, LPCWSTR

import numpy as np

EDGES = (40, 150, 400, 1200, 4000, 14000)  # Hz: bass, low mids, mids, high mids, treble
SIZE = 2048  # Samples looked at each time (about 43 ms at 48 kHz)
RANGE = 18.0  # dB from an empty bar to a full one: a narrow range, so the bars jump
QUIET = -60.0  # dB: below this a band is silence
BELOW = 30.0  # dB: a band this far under the loudest one is not stretched up to a full bar


class Bands:
    """Turns samples into five levels (0..1), each measured against that band's own recent loudest moment,
    so quiet treble moves as much as bass, but what only leaks from a loud band stays low."""

    def __init__(self):
        self.ring = np.zeros(SIZE, np.float32)
        self.top = [QUIET + RANGE] * 5
        self.levels = [0.0] * 5

    def feed(self, samples, rate: int) -> list[float]:
        """Add the newest mono samples (none when nothing plays) and give the five levels."""
        fresh = np.asarray(samples, np.float32)[-SIZE:]
        if not len(fresh):
            fresh = np.zeros(SIZE // 2, np.float32)
        self.ring = np.concatenate((self.ring[len(fresh) :], fresh))
        power = np.abs(np.fft.rfft(self.ring * np.hanning(SIZE))) / (SIZE / 4)
        hertz = np.fft.rfftfreq(SIZE, 1 / rate)
        loud = []
        for low, high in zip(EDGES, EDGES[1:]):
            band = power[(hertz >= low) & (hertz < high)]
            loud.append(float(20 * np.log10(np.sqrt(np.sum(band**2)) + 1e-9)))
        for index, db in enumerate(loud):
            self.top[index] = max(db, self.top[index] - 0.15, QUIET + RANGE)
        floor = max(self.top) - BELOW
        for index, db in enumerate(loud):
            top = max(self.top[index], floor)
            level = 0.0 if db < QUIET else max(0.0, min(1.0, 1 + (db - top) / RANGE)) ** 1.5  # Above 1 makes the jumps taller
            # Up at once, down quickly but not in one step, so a hit is seen as a jump.
            self.levels[index] = max(level, self.levels[index] - 0.16)
        return list(self.levels)


def player_pid(app: str, sessions) -> int | None:
    """The process to listen to for the player called `app` ("Chrome", "Spotify"): the top one of that name."""
    wanted = "".join(c for c in app.casefold().removesuffix(".exe") if c.isalnum())
    for session in sessions or ():
        process = session.Process
        name = process.name() if process else ""
        if wanted and wanted in "".join(c for c in name.casefold() if c.isalnum()):
            while (parent := process.parent()) is not None and parent.name() == name:
                process = parent  # A browser plays from a child process
            return process.pid
    return None


class ProcessParams(Structure):
    _fields_ = [("activation", c_int), ("pid", DWORD), ("mode", c_int)]


class Blob(Structure):
    _fields_ = [("size", c_ulong), ("data", c_void_p)]


class PropVariant(Structure):
    _fields_ = [("vt", c_ushort), ("unused", c_ushort * 3), ("blob", Blob)]


def activate(pid: int):
    """An IAudioClient that hears only process `pid` and its children."""
    import comtypes
    from comtypes import COMMETHOD, GUID, HRESULT, COMObject, IUnknown
    from pycaw.api.audioclient import IAudioClient

    class IOperation(IUnknown):
        _iid_ = GUID("{72A22D78-CDE4-431D-B8CC-843A71199B6D}")
        _methods_ = (
            COMMETHOD(
                [],
                HRESULT,
                "GetActivateResult",
                (["out"], POINTER(HRESULT), "result"),
                (["out"], POINTER(POINTER(IUnknown)), "interface"),
            ),
        )

    class IHandler(IUnknown):
        _iid_ = GUID("{41D949AB-9862-444A-80F6-C261334DA5EB}")
        _methods_ = (COMMETHOD([], HRESULT, "ActivateCompleted", (["in"], POINTER(IOperation), "operation")),)

    class IAgileObject(IUnknown):  # Windows insists: the answer comes on another thread
        _iid_ = GUID("{94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90}")
        _methods_ = ()

    class Handler(COMObject):
        _com_interfaces_ = [IHandler, IAgileObject]

        def ActivateCompleted(self, operation):
            done.set()
            return 0

    done, handler, operation = threading.Event(), Handler(), POINTER(IOperation)()
    params = ProcessParams(1, pid, 0)  # Process loopback, including the children
    variant = PropVariant(65, (c_ushort * 3)(), Blob(sizeof(params), cast(byref(params), c_void_p)))  # VT_BLOB
    windll.mmdevapi.ActivateAudioInterfaceAsync.argtypes = [
        LPCWSTR, POINTER(GUID), POINTER(PropVariant), c_void_p, c_void_p,
    ]
    windll.mmdevapi.ActivateAudioInterfaceAsync.restype = HRESULT
    windll.mmdevapi.ActivateAudioInterfaceAsync(
        "VAD\\Process_Loopback",
        byref(IAudioClient._iid_),
        byref(variant),
        handler.QueryInterface(IHandler),
        byref(operation),
    )
    if not done.wait(2.0):
        raise OSError("no answer from Windows audio")
    result, interface = operation.GetActivateResult()
    if result:
        raise comtypes.COMError(result, "process loopback", None)
    return interface.QueryInterface(IAudioClient)


class Loopback:
    """What process `pid` is playing. Make and use it on one thread."""

    rate, channels = 48000, 2  # Asked for; Windows converts

    def __init__(self, pid: int):
        import comtypes
        from comtypes import COMMETHOD, GUID, HRESULT, IUnknown
        from pycaw.api.audioclient.depend import WAVEFORMATEX

        class IAudioCaptureClient(IUnknown):
            _iid_ = GUID("{C8ADBD64-E71E-48A0-A4DE-185C395CD317}")
            _methods_ = (
                COMMETHOD(
                    [],
                    HRESULT,
                    "GetBuffer",
                    (["out"], POINTER(POINTER(c_ubyte)), "data"),
                    (["out"], POINTER(c_uint32), "frames"),
                    (["out"], POINTER(c_uint32), "flags"),
                    (["out"], POINTER(c_uint64), "device_position"),
                    (["out"], POINTER(c_uint64), "counter_position"),
                ),
                COMMETHOD([], HRESULT, "ReleaseBuffer", (["in"], c_uint32, "frames")),
                COMMETHOD([], HRESULT, "GetNextPacketSize", (["out"], POINTER(c_uint32), "frames")),
            )

        comtypes.CoInitialize()
        self.pid = pid
        self.client = activate(pid)
        form = WAVEFORMATEX(
            wFormatTag=3,  # 32-bit float
            nChannels=self.channels,
            nSamplesPerSec=self.rate,
            nAvgBytesPerSec=self.rate * self.channels * 4,
            nBlockAlign=self.channels * 4,
            wBitsPerSample=32,
            cbSize=0,
        )
        # Shared; loopback and convert to this format; 200 ms buffer
        self.client.Initialize(0, 0x20000 | 0x80000000, 2_000_000, 0, byref(form), None)
        service = self.client.GetService(IAudioCaptureClient._iid_)
        self.capture = service.QueryInterface(IAudioCaptureClient)
        self.client.Start()

    def read(self) -> np.ndarray:
        """The samples that arrived since last time, as mono."""
        chunks = []
        while self.capture.GetNextPacketSize():
            data, frames, flags, _, _ = self.capture.GetBuffer()
            if flags & 2:  # AUDCLNT_BUFFERFLAGS_SILENT
                chunks.append(np.zeros(frames, np.float32))
            else:
                block = np.ctypeslib.as_array(cast(data, POINTER(c_float)), (frames * self.channels,))
                chunks.append(block.reshape(-1, self.channels).mean(axis=1))  # A copy, made before release
            self.capture.ReleaseBuffer(frames)
        return np.concatenate(chunks) if chunks else np.zeros(0, np.float32)
