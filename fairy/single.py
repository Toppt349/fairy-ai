"""Starting Fairy while it is already running brings the running one's chat back."""

import ctypes
import sys
from hashlib import sha256

from PySide6.QtNetwork import QLocalServer, QLocalSocket


def server_name(data) -> str:
    """One name for each data folder, so separate installations do not answer for each other."""
    return "fairy-ai-" + sha256(str(data).casefold().encode("utf-8")).hexdigest()[:16]


def listen(name: str, show) -> QLocalServer:
    """Call show() whenever another launch knocks. Only this Windows user can."""
    QLocalServer.removeServer(name)
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)

    def knocked():
        while connection := server.nextPendingConnection():
            connection.close()
            connection.deleteLater()
            show()

    server.newConnection.connect(knocked)
    server.listen(name)
    return server


def ask_to_show(name: str, milliseconds: int = 1000) -> bool:
    """True when a running Fairy heard the knock."""
    if sys.platform == "win32":  # Let that process bring its window to the front
        ctypes.windll.user32.AllowSetForegroundWindow(-1)
    connection = QLocalSocket()
    connection.connectToServer(name)
    heard = connection.waitForConnected(milliseconds)
    connection.disconnectFromServer()
    return heard
