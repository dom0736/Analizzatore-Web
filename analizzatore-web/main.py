import os
import socket
import sys


def porta_libera() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    porta = s.getsockname()[1]
    s.close()
    return porta


def main() -> int:
    # Il Chromium integrato espone il protocollo DevTools solo su localhost, su una porta casuale.
    porta = porta_libera()
    os.environ["QTWEBENGINE_REMOTE_DEBUGGING"] = str(porta)

    from analizzatore_web.finestra import Finestra  # va importato prima di creare QApplication
    from PySide6.QtWidgets import QApplication

    from analizzatore_web import NOME

    app = QApplication(sys.argv)
    app.setApplicationName(NOME)
    app.setStyle("Fusion")
    finestra = Finestra(porta)
    finestra.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
