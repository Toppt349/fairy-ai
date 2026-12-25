"""Fairy AI desktop application."""

import os

__version__ = "0.5.1"
# Before NumPy loads: it reserves about 30 MB for each processor thread, 480 MB on a PC with 16, and Fairy multiplies no matrices
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
