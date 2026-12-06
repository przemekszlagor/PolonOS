#!/usr/bin/env python3
"""
PolonOS Opiekun - Główny punkt wejścia interfejsu graficznego (GUI).
"""
import os
import sys

# Disable xdg-desktop-portal to prevent QDBus connection registration issues across DEs
os.environ["QT_NO_PORTAL"] = "1"
os.environ["QT_USE_PORTAL"] = "0"

# Ensure src directory is in PYTHONPATH
SRC_DIR = os.path.abspath(os.path.dirname(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import qt_compat  # noqa: F401
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from ui.styles import POLONOS_OPIEKUN_DARK_STYLE
from ui.widgets import get_logo_icon
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("PolonOS Opiekun")
    app.setApplicationDisplayName("PolonOS Opiekun 1.4")
    app.setApplicationVersion("1.4.0")
    app.setDesktopFileName("polonos-opiekun")

    # Use Fusion base style so Qt6 widgets render identically on GNOME, XFCE, Cinnamon, KDE
    app.setStyle("Fusion")
    app.setStyleSheet(POLONOS_OPIEKUN_DARK_STYLE)

    # Single-instance check via QLocalServer/QLocalSocket
    socket_name = "polonos-opiekun-single-instance-socket"
    socket = QLocalSocket()
    socket.connectToServer(socket_name)
    if socket.waitForConnected(300):
        socket.write(b"show")
        socket.waitForBytesWritten(300)
        socket.disconnectFromServer()
        sys.exit(0)

    local_server = QLocalServer()
    QLocalServer.removeServer(socket_name)
    local_server.listen(socket_name)

    # Enforce standard Roboto font (with fallback to DejaVu Sans)
    font = QFont("Roboto", 10)
    if not font.exactMatch():
        font.setFamilies(["Roboto", "DejaVu Sans", "Sans Serif"])
    app.setFont(font)

    # Set brand window icon
    app.setWindowIcon(get_logo_icon())

    window = MainWindow()
    window.show()

    def handle_new_connection():
        client_socket = local_server.nextPendingConnection()
        if client_socket:
            if client_socket.waitForReadyRead(300):
                msg = bytes(client_socket.readAll()).decode("utf-8", errors="ignore")
                if msg == "show":
                    window.restore_window()
            client_socket.disconnectFromServer()
            client_socket.deleteLater()

    local_server.newConnection.connect(handle_new_connection)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
