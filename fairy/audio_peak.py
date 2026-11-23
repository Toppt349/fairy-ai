"""How loud the PC's sound output is right now (0 to 1), from Windows' own meter for the default speakers.

This is the same number a volume mixer's level bar shows. It is only a level: no audio is recorded, captured or stored,
and nothing here can hear what is playing. It lets Fairy Island sway with music that is playing.
"""

import ctypes
from ctypes import POINTER, byref, c_float, c_long, c_ulong, c_void_p, c_wchar_p, wintypes

CLSID_ENUMERATOR = "{BCDE0395-E52F-467C-8E3D-C4579291692E}"
IID_ENUMERATOR = "{A95664D2-9614-4F35-A746-DE8DB63617E6}"
IID_METER = "{C02216F6-8C67-4B5B-9D00-D008E73E0064}"
CLSCTX_ALL = 23
E_RENDER, E_MULTIMEDIA = 0, 1


class GUID(ctypes.Structure):
    _fields_ = [
        ("a", c_ulong),
        ("b", ctypes.c_ushort),
        ("c", ctypes.c_ushort),
        ("d", ctypes.c_ubyte * 8),
    ]


def guid(text: str) -> GUID:
    result = GUID()
    ctypes.windll.ole32.CLSIDFromString(c_wchar_p(text), byref(result))
    return result


def method(pointer, index, restype, *argtypes):
    """The COM method at this position in an interface's table, as a Python callable."""
    table = ctypes.cast(pointer, POINTER(POINTER(c_void_p))).contents
    prototype = ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)
    return lambda *args: prototype(table[index])(pointer, *args)


def release(pointer) -> None:
    if pointer:
        method(pointer, 2, c_ulong)()


class OutputMeter:
    """Opens the default speakers' level meter once; `peak()` then reads it cheaply. None when Windows has none."""

    def __init__(self):
        self.meter = None
        self.device = None
        try:
            ctypes.windll.ole32.CoInitialize(
                None
            )  # Already started on Qt's thread: both answers are fine
            enumerator = c_void_p()
            clsid, iid = guid(CLSID_ENUMERATOR), guid(IID_ENUMERATOR)
            code = ctypes.windll.ole32.CoCreateInstance(
                byref(clsid), None, CLSCTX_ALL, byref(iid), byref(enumerator)
            )
            if code != 0 or not enumerator:
                return
            try:
                device = c_void_p()
                found = method(enumerator, 4, c_long, c_long, c_long, POINTER(c_void_p))(
                    E_RENDER, E_MULTIMEDIA, byref(device)
                )
                if found != 0 or not device:
                    return
                self.device = device
                meter = c_void_p()
                activated = method(
                    device, 3, c_long, POINTER(GUID), wintypes.DWORD, c_void_p, POINTER(c_void_p)
                )(byref(guid(IID_METER)), CLSCTX_ALL, None, byref(meter))
                if activated == 0 and meter:
                    self.meter = meter
            finally:
                release(enumerator)
        except (OSError, AttributeError, ValueError):
            self.meter = None

    @property
    def available(self) -> bool:
        return self.meter is not None

    def peak(self):
        """The loudest the output has been since the last look, 0..1, or None when there is no meter."""
        if self.meter is None:
            return None
        value = c_float()
        try:
            if method(self.meter, 3, c_long, POINTER(c_float))(byref(value)) != 0:
                return None
        except OSError:
            return None
        return max(0.0, min(1.0, float(value.value)))

    def close(self) -> None:
        release(self.meter)
        release(self.device)
        self.meter = self.device = None
