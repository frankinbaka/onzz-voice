"""ONZZ Voice: assistente de voz para Windows."""
import os
import sys

from PySide6.QtCore import QLockFile
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication, QMessageBox

from app import config
from app.ui import MainWindow


def main():
    try:  # ícone próprio na barra de tarefas
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ONZZLabs.ONZZVoice")
    except Exception:
        pass
    app = QApplication(sys.argv)
    app.setApplicationName(config.APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    fonts = config.resource_path("assets", "fonts")
    for f in os.listdir(fonts) if os.path.isdir(fonts) else []:
        QFontDatabase.addApplicationFont(os.path.join(fonts, f))

    os.makedirs(config.DATA_DIR, exist_ok=True)
    lock = QLockFile(os.path.join(config.DATA_DIR, "app.lock"))
    if not lock.tryLock(100):
        QMessageBox.information(None, config.APP_NAME, "O ONZZ Voice já está aberto (veja perto do relógio).")
        return 0

    win = MainWindow(start_hidden="--tray" in sys.argv)
    code = app.exec()
    lock.unlock()
    return code


if __name__ == "__main__":
    sys.exit(main())
