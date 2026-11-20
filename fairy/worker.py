import asyncio
from collections.abc import Coroutine
from contextlib import aclosing
from threading import Lock
from typing import Any

from PySide6.QtCore import QThread, Signal

from .core import Failure, FairyError, Message
from .providers import ChatProvider


class RequestWorker(QThread):
    outcome = Signal(str, object)

    def __init__(self, operation: Coroutine[Any, Any, Any], parent=None) -> None:
        super().__init__(parent)
        self.operation = operation
        self.guard = Lock()
        self.loop: asyncio.AbstractEventLoop | None = None
        self.task: asyncio.Task | None = None
        self.cancelled = False
        self.state = "interrupted"

    def cancel(self) -> None:
        with self.guard:
            self.cancelled = True
            if self.loop is not None and self.task is not None:
                self.loop.call_soon_threadsafe(self.task.cancel)

    async def execute(self) -> Any:
        with self.guard:
            if self.cancelled:
                self.operation.close()
                raise asyncio.CancelledError
            self.loop = asyncio.get_running_loop()
            self.task = asyncio.current_task()
        try:
            return await self.operation
        finally:
            with self.guard:
                self.loop = None
                self.task = None

    def run(self) -> None:
        try:
            result = asyncio.run(self.execute())
        except asyncio.CancelledError:
            self.state, result = "cancelled", None
        except FairyError as exc:
            self.state, result = "error", exc.code
        except Exception:
            self.state, result = "error", Failure.PROTOCOL
        else:
            self.state = "complete"
        self.outcome.emit(self.state, result)


class ChatWorker(RequestWorker):
    delta = Signal(str)

    def __init__(self, provider: ChatProvider, context: list[Message], parent=None) -> None:
        self.parts: list[str] = []
        super().__init__(self.collect(provider, context), parent)

    async def collect(self, provider: ChatProvider, context: list[Message]) -> None:
        size = 0
        async with aclosing(provider.stream(context)) as stream:
            async for text in stream:
                if not isinstance(text, str):
                    raise FairyError(Failure.PROTOCOL)
                size += len(text)
                if size > 100_000:
                    raise FairyError(Failure.INCOMPLETE)
                self.parts.append(text)
                self.delta.emit(text)

    def answer(self) -> str:
        return "".join(self.parts)
