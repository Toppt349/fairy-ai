"""Fairy's own end of the Fabric mod link: the app hosts the bridge, so the user types on the Island, not in the game."""

from __future__ import annotations

import asyncio
import logging
from threading import Lock
from time import monotonic

from PySide6.QtCore import QThread, Signal

from . import errorlog
from .minecraft_mod import DEFAULT_PORT, Bridge, BridgeError, handle_chat

LOG = logging.getLogger(__name__)


class ModLink(QThread):
    """The bridge on its own asyncio loop. Replies (and the mod's connect/disconnect) come back as signals."""

    answered = Signal(str)  # what Fairy did, in words: for the Island and the chat
    changed = Signal(bool, str)  # the mod is connected, and a line for the Minecraft page

    def __init__(self, provider_for, parent=None, port=DEFAULT_PORT, pairing=None):
        super().__init__(parent)
        self.port, self.pairing = port, pairing
        self.provider_for = provider_for  # called on the GUI thread's behalf for each order: the local model or None
        self.guard = Lock()
        self.loop = self.bridge = self.stop_event = None
        self.code = ""

    @property
    def connected(self) -> bool:
        bridge = self.bridge
        return bridge is not None and bridge.connected

    def ask(self, text: str) -> None:
        """An order typed on the Island: the answer arrives through `answered` after the mod's real result."""
        with self.guard:
            if self.loop is not None:
                self.loop.call_soon_threadsafe(lambda: asyncio.ensure_future(self.order(text)))

    def follow_up(self) -> bool:
        """Fairy has just asked the player something: the next words are the answer, whatever they are."""
        bridge = self.bridge
        return bridge is not None and bridge.state.get("follow_up_until", 0) > monotonic()

    def listen(self, on: bool) -> None:
        """Show in the game that Fairy is hearing the user."""
        with self.guard:
            if self.loop is not None and self.connected:
                self.loop.call_soon_threadsafe(
                    lambda: asyncio.ensure_future(self._tell("listen", on=on))
                )

    async def _tell(self, command: str, **fields) -> None:
        try:
            await self.bridge.call(command, timeout=3, **fields)
        except BridgeError:
            pass  # only a look: nothing depends on it

    def stop(self) -> None:
        with self.guard:
            if self.loop is not None and self.stop_event is not None:
                self.loop.call_soon_threadsafe(self.stop_event.set)

    async def order(self, text: str) -> None:
        try:
            if not self.bridge.connected:
                self.answered.emit("ม็อดยังไม่ได้เชื่อม เปิดเกมที่ลงม็อด Fairy Bridge ไว้ก่อนนะ")
                return
            await self._think(True)
            try:
                answer = await handle_chat(self.bridge, text, self.provider_for())
            finally:
                await self._think(False)
            self.answered.emit(answer)  # kept in the chat history; the Island stays quiet
            await self.bridge.say(answer)  # read it in the game, beside the eye
        except BridgeError as error:
            self.answered.emit(f"คุยกับม็อดไม่ได้ ({error.code})")
        except Exception as error:  # an order must never stop the link
            errorlog.note(error)
            self.answered.emit("คำสั่งนี้ทำไม่สำเร็จ เกิดข้อผิดพลาดใน Fairy ลองสั่งใหม่อีกครั้งนะ")

    async def _think(self, on: bool) -> None:
        try:
            await self.bridge.call("think", timeout=3, on=on)
        except BridgeError:
            pass  # the eye's thinking look is a nicety

    async def chat_from_game(self, text: str) -> None:
        await self.order(text)

    def run(self) -> None:
        try:
            # Windows' default loop can hang for seconds while closing, and Fairy then crashed on exit
            asyncio.run(self.serve(), loop_factory=asyncio.SelectorEventLoop)
        except Exception as error:  # port taken, etc.
            LOG.warning("minecraft link stopped: %s", error)
            self.changed.emit(False, f"เปิดตัวเชื่อมม็อดไม่ได้ ({error})")

    async def serve(self) -> None:
        self.bridge = Bridge(self.pairing, on_chat=self.chat_from_game)
        self.stop_event = asyncio.Event()
        with self.guard:
            self.loop = asyncio.get_running_loop()
        shown = None
        try:
            await self.bridge.start(self.port)
            while not self.stop_event.is_set():
                pairing = self.bridge.pairing
                if (
                    not self.bridge.connected
                    and not pairing.token()
                    and pairing.clock() >= pairing.until
                ):
                    self.code = pairing.new_code()
                connected = self.bridge.connected
                line = (
                    "ม็อดเชื่อมแล้ว"
                    if connected
                    else "รอม็อด"
                    + (
                        ""
                        if pairing.token()
                        else f" · รหัสจับคู่ {pairing.code} (ในเกมพิมพ์ /fairy pair {pairing.code})"
                    )
                )
                if (connected, line) != shown:
                    shown = connected, line
                    self.changed.emit(connected, line)
                try:
                    await asyncio.wait_for(self.stop_event.wait(), 1)
                except TimeoutError:
                    pass
        finally:
            with self.guard:
                self.loop = None
            await self.bridge.stop()
