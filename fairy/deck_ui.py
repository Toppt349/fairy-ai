"""The thread that makes a presentation in the background and reports its steps to the window."""

from PySide6.QtCore import Signal

from .worker import RequestWorker


class DeckWorker(RequestWorker):
    """Runs `factory(announce)` (a coroutine) off the Qt thread; `step(name, detail)` says how far it is."""

    step = Signal(str, str)

    def __init__(self, factory, parent=None):
        super().__init__(factory(self.announce), parent)

    def announce(self, name, detail=""):
        self.step.emit(name, detail)
