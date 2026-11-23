"""The video sources DirectShow knows, in the order OpenCV numbers them.

Windows' device list (PnP) does not name virtual cameras of other apps and lists the real ones in another order, so a
name picked from it could open the wrong camera. DirectShow is what OpenCV's camera numbers come from, so asking it
gives each number its true name. Nothing is opened: only the names are read. Plain ctypes, no extra package.
"""

import ctypes
import sys
from ctypes import POINTER, byref, c_void_p, wintypes


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def guid(text: str) -> GUID:
    result = GUID()
    ctypes.oledll.ole32.CLSIDFromString(text, byref(result))
    return result


CLSID_SYSTEM_DEVICE_ENUM = "{62BE5D10-60EB-11D0-BD3B-00A0C911CE86}"
IID_ICREATEDEVENUM = "{29840822-5B84-11D0-BD3B-00A0C911CE86}"
CLSID_VIDEO_INPUT = "{860BB310-5D01-11D0-BD3B-00A0C911CE86}"
IID_IPROPERTYBAG = "{55272A00-42CB-11CE-8135-00AA004BB851}"
VT_BSTR = 8


def method(obj, index: int, *argtypes):
    """The COM method at this place in the object's table of functions."""
    table = ctypes.cast(obj, POINTER(POINTER(c_void_p)))[0]
    prototype = ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, *argtypes)
    return lambda *args: prototype(table[index])(obj, *args)


def release(obj) -> None:
    if obj:
        method(obj, 2)()


def friendly_name(moniker) -> str:
    bag = c_void_p()
    method(moniker, 9, c_void_p, c_void_p, POINTER(GUID), POINTER(c_void_p))(
        None, None, byref(guid(IID_IPROPERTYBAG)), byref(bag)
    )
    try:
        variant = (ctypes.c_byte * 24)()  # A VARIANT: its type at 0, a text pointer at 8
        method(bag, 3, wintypes.LPCWSTR, c_void_p, c_void_p)("FriendlyName", variant, None)
        if ctypes.c_ushort.from_buffer(variant, 0).value != VT_BSTR:
            return ""
        text = ctypes.c_wchar_p(ctypes.c_void_p.from_buffer(variant, 8).value).value or ""
        ctypes.windll.oleaut32.VariantClear(variant)
        return text
    finally:
        release(bag)


def video_sources() -> list[str]:
    """The names of the video input devices in DirectShow's order. An empty list when it cannot be asked."""
    if sys.platform != "win32":
        return []
    ole32 = ctypes.windll.ole32
    ole32.CoInitializeEx(
        None, 0
    )  # Already started by Qt on this thread: the "changed mode" answer is fine
    names: list[str] = []
    devices, enum = c_void_p(), c_void_p()
    try:
        ctypes.oledll.ole32.CoCreateInstance(
            byref(guid(CLSID_SYSTEM_DEVICE_ENUM)),
            None,
            1,
            byref(guid(IID_ICREATEDEVENUM)),
            byref(devices),
        )
        hresult = method(devices, 3, POINTER(GUID), POINTER(c_void_p), wintypes.DWORD)(
            byref(guid(CLSID_VIDEO_INPUT)), byref(enum), 0
        )
        if hresult != 0 or not enum:
            return []  # S_FALSE: there are none
        while True:
            moniker, fetched = c_void_p(), wintypes.ULONG(0)
            if (
                method(enum, 3, wintypes.ULONG, POINTER(c_void_p), POINTER(wintypes.ULONG))(
                    1, byref(moniker), byref(fetched)
                )
                != 0
                or not fetched.value
            ):
                break
            try:
                names.append(friendly_name(moniker) or f"Camera {len(names)}")
            except OSError:
                names.append(f"Camera {len(names)}")
            finally:
                release(moniker)
    except OSError:
        return names
    finally:
        release(enum)
        release(devices)
    return names
