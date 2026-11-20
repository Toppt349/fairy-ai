import ctypes
from ctypes import wintypes
from hashlib import sha256

from .core import Failure, FairyError, Profile

GENERIC = 1
PERSIST_LOCAL_MACHINE = 2
NOT_FOUND = 1168


class Credential(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


class Credentials:
    def __init__(self, namespace: str = "FairyAI") -> None:
        self.namespace = namespace
        self.api = api = ctypes.WinDLL("Advapi32", use_last_error=True)
        pointer = ctypes.POINTER(Credential)
        api.CredReadW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.POINTER(pointer),
        ]
        api.CredWriteW.argtypes = [pointer, wintypes.DWORD]
        api.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        api.CredFree.argtypes = [ctypes.c_void_p]
        api.CredFree.restype = None

    def target(self, profile: Profile) -> str:
        digest = sha256(f"{profile.provider}\n{profile.endpoint}".encode()).hexdigest()
        return f"{self.namespace}/{digest}"

    def read(self, profile: Profile) -> str:
        result = ctypes.POINTER(Credential)()
        if not self.api.CredReadW(self.target(profile), GENERIC, 0, ctypes.byref(result)):
            if ctypes.get_last_error() == NOT_FOUND:
                return ""
            raise FairyError(Failure.KEY)
        try:
            record = result.contents
            return ctypes.string_at(record.CredentialBlob, record.CredentialBlobSize).decode()
        finally:
            self.api.CredFree(result)

    def write(self, profile: Profile, secret: str) -> None:
        if (
            not secret
            or len(secret.encode()) > 2560
            or not secret.isascii()
            or not secret.isprintable()
        ):
            raise FairyError(Failure.KEY)
        blob = (ctypes.c_ubyte * len(secret)).from_buffer_copy(secret.encode())
        record = Credential(
            Type=GENERIC,
            TargetName=self.target(profile),
            CredentialBlob=blob,
            CredentialBlobSize=len(blob),
            Persist=PERSIST_LOCAL_MACHINE,
            UserName="Fairy AI",
        )
        try:
            if not self.api.CredWriteW(ctypes.byref(record), 0):
                raise FairyError(Failure.KEY)
        finally:
            ctypes.memset(blob, 0, len(blob))

    def delete(self, profile: Profile) -> None:
        if not self.api.CredDeleteW(self.target(profile), GENERIC, 0):
            if ctypes.get_last_error() != NOT_FOUND:
                raise FairyError(Failure.KEY)
