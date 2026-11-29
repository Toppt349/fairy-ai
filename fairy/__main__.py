import sys
from pathlib import Path

from PySide6.QtCore import QLockFile, QStandardPaths
from PySide6.QtWidgets import QApplication, QMessageBox

from . import errorlog
from .core import Failure, FairyError
from .credentials import Credentials
from .storage import Storage
from .strings import Strings
from .window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Fairy AI")
    app.setStyle("Fusion")
    t = Strings()
    data = Path(
        QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    )
    try:
        data.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(data / "application.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            QMessageBox.information(None, "Fairy AI", t("already_running"))
            return 1
        errorlog.install(data)
        try:
            store = Storage(data / "fairy.sqlite3")
            try:
                store.backup()
                window = MainWindow(store, Credentials())
                window.show()
                return app.exec()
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
