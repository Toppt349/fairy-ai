"""What Fairy.exe runs: Fairy, or a message with the reason when she cannot start.

Standard library only: a library that is missing or blocked on this PC must not silence this file too.
"""

import ctypes

from . import errorlog, paths

TOLD = 3  # packaging/launcher.cs knows it: the user has already seen a message


def show(text: str) -> None:
    ctypes.windll.user32.MessageBoxW(None, text, "Fairy AI", 0x10 | 0x10000)  # Error sign, in front


def tell(error: Exception) -> None:
    data = paths.data_dir()
    try:
        data.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass  # The message below still comes
    errorlog.close()  # Fairy may have opened it before she failed
    errorlog.install(data)
    errorlog.note(error)
    errorlog.close()
    show(
        "เปิด Fairy ไม่ได้\n\n"
        f"{type(error).__name__}: {str(error)[:600]}\n\n"
        "ลองรีสตาร์ตเครื่อง แล้วติดตั้งใหม่ทับของเดิม ถ้ายังไม่ได้ ให้ดูว่าแอนตี้ไวรัสหรือ Windows บล็อกไฟล์ของ Fairy ไว้หรือไม่ "
        "และถ่ายรูปข้อความนี้ไว้ถามคนช่วยแก้"
    )


def main() -> int:
    try:
        from .__main__ import main as run

        return TOLD if run() else 0  # It ends with 1 only after a message of its own
    except Exception as error:
        tell(error)
        return TOLD


if __name__ == "__main__":
    raise SystemExit(main())
