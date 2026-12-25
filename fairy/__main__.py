import sys
from pathlib import Path

from PySide6.QtCore import QLockFile, QStandardPaths, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from . import effects, errorlog, intro, paths, single
from .core import Failure, FairyError
from .credentials import Credentials
from .storage import Storage
from .strings import Strings
from .widgets import translate_boxes
from .window import MainWindow


def main() -> int:
    from .freefall._win32 import ensure_dpi_aware

    ensure_dpi_aware()
    app = QApplication(sys.argv)
    app.setApplicationName("Fairy AI")
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)  # The cross only hides the chat; MainWindow ends the app
    t = Strings()
    translate_boxes(t.language)  # The start errors below come before the settings are read
    data = paths.data_dir() if paths.portable_root() else Path(
        QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    )
    if paths.portable_root():
        paths.follow_move(data)
    try:
        data.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(data / "application.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            if single.ask_to_show(single.server_name(data)):
                return 0
            QMessageBox.information(None, "Fairy AI", t("already_running"))
            return 1
        errorlog.install(data)
        try:
            store = Storage(data / "fairy.sqlite3")
            try:
                store.backup()
                window = MainWindow(store, Credentials())
                window.island.eye.hide()  # Not seen in the Island before the opening brings it there
                window.dismiss()  # Only the Island shows; the big window waits in the tray until called
                effects.start(window)
                QTimer.singleShot(400, lambda: intro.play(window))  # Once the first frames are up
                QTimer.singleShot(3000, window.downloads.setup)
                QTimer.singleShot(5000, window.check_updates)
                window.celebrations.start()
                server = single.listen(single.server_name(data), window.island.open_chat)
                try:
                    return app.exec()
                finally:
                    server.close()
            finally:
                store.close()
        finally:
            lock.unlock()
    except FairyError as error:
        QMessageBox.critical(None, "Fairy AI", t.error(error.code))
    except OSError:
        QMessageBox.critical(None, "Fairy AI", t.error(Failure.STORAGE))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
