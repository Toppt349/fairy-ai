"""A small local log of what went wrong, so a silent failure leaves a trace.

Only the kind of error and the code lines it passed through are written. Error messages are left out:
they can carry what the user typed, file contents or keys.
"""

import logging
import sys
import threading
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG = logging.getLogger("fairy.errors")
LOG.addHandler(logging.NullHandler())
LOG.propagate = False


def note(error: BaseException) -> None:
    where = " <- ".join(
        f"{Path(frame.filename).name}:{frame.lineno} {frame.name}"
        for frame in reversed(traceback.extract_tb(error.__traceback__))
    )
    LOG.error("%s %s", type(error).__name__, where)


def install(folder: Path) -> None:
    """Record uncaught errors (Qt slots included) in folder/errors.log, 200 kB at most in two files."""
    try:
        handler = RotatingFileHandler(
            Path(folder) / "errors.log", maxBytes=100_000, backupCount=1, encoding="utf-8"
        )
    except OSError:
        return
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    LOG.addHandler(handler)
    main_hook, thread_hook = sys.excepthook, threading.excepthook

    def uncaught(kind, error, trace):
        note(error.with_traceback(trace))
        main_hook(kind, error, trace)

    def in_thread(details):
        if details.exc_value is not None:
            note(details.exc_value)
        thread_hook(details)

    sys.excepthook, threading.excepthook = uncaught, in_thread


def close() -> None:
    for handler in LOG.handlers[:]:
        if isinstance(handler, RotatingFileHandler):
            LOG.removeHandler(handler)
            handler.close()
