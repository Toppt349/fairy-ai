"""Every way of running the tests loads this first: Fairy's data goes to a folder of its own, not among the user's."""

import atexit
import logging
import os
import shutil
import tempfile
from pathlib import Path

OWN_DATA = Path(os.environ.get("LOCALAPPDATA", "")) / "Fairy AI"  # For the tests of real models on this PC: reading only
_folder = tempfile.mkdtemp(prefix="fairy-test-data-")
os.environ["LOCALAPPDATA"] = _folder


@atexit.register
def _clean():
    logging.shutdown()  # The control log is open
    shutil.rmtree(_folder, ignore_errors=True)