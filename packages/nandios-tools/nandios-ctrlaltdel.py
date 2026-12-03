#!/usr/bin/env python3
"""Ctrl+Alt+Supr, like Windows: the screen with Bloquear, Cambiar de usuario,
Cerrar sesión, Cambiar la contraseña and Administrador de tareas, plus the
power buttons. Plasma's own Ctrl+Alt+Del screen only offers shutting down.

The shortcut: nandios-ctrlaltdel.desktop (X-KDE-Shortcuts) in
/usr/share/kglobalaccel; nandios-desktop-setup takes Ctrl+Alt+Del away from
Plasma's logout screen once per user. See docs/12-ajustes-de-fabrica.md.
"""
import shutil
import sys

sys.path.insert(0, "/usr/lib/nandios")
from nandiui import DEEP_NAVY, GOLD, STEEL, WHITE, make_app  # noqa: E402
from PySide6.QtCore import QProcess, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QIcon, QKeySequence, QShortcut  # noqa: E402
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget  # noqa: E402

APP_ID = "nandios-ctrlaltdel"
STYLE = f"""
QWidget#screen {{ background: {DEEP_NAVY}; }}
QLabel {{ background: transparent; color: {WHITE}; }}
QPushButton#option {{ background: transparent; color: {WHITE}; border: none; text-align: left;
                      font-size: 20px; padding: 10px 18px; border-radius: 6px; }}
QPushButton#option:hover, QPushButton#option:focus {{ background: rgba(193, 142, 58, 0.18);
                      outline: none; }}
QPushButton#power {{ background: transparent; color: {STEEL}; border: 1px solid transparent;
                     font-size: 14px; padding: 8px 14px; border-radius: 6px; }}
QPushButton#power:hover, QPushButton#power:focus {{ color: {WHITE}; border-color: {GOLD}; outline: none; }}
QPushButton#cancel {{ background: {GOLD}; color: {DEEP_NAVY}; border: none; font-size: 15px;
                      font-weight: 600; padding: 10px 28px; border-radius: 6px; }}
"""


def run_detached(*cmd: str) -> None:
    QProcess.startDetached(cmd[0], list(cmd[1:]))


def plasma(path: str, method: str) -> None:
    """org.kde.Shutdown: Plasma ends the session cleanly (asks apps to save)."""
    run_detached("qdbus6", "org.kde.Shutdown", "/Shutdown", method)


class CtrlAltDel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("screen")
        self.setWindowTitle("Opciones de seguridad")
        self.setStyleSheet(STYLE)
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.setWindowFlag(Qt.WindowStaysOnTopHint)

        root = QVBoxLayout(self)
        root.setContentsMargins(60, 40, 60, 40)
        root.addStretch(2)

        column = QVBoxLayout()
        column.setSpacing(4)
        options = [
            ("system-lock-screen", "Bloquear", self.lock),
            ("system-switch-user", "Cambiar de usuario", self.switch_user),
            ("system-log-out", "Cerrar sesión", lambda: self.then(lambda: plasma("/Shutdown", "logout"))),
            ("dialog-password", "Cambiar la contraseña",
             lambda: self.then(lambda: run_detached("systemsettings", "kcm_users"))),
            ("utilities-system-monitor", "Administrador de tareas", self.task_manager),
        ]
        self.buttons = []
        for icon, text, action in options:
            b = QPushButton(QIcon.fromTheme(icon), "  " + text)
            b.setObjectName("option")
            b.setIconSize(b.iconSize() * 1.5)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(action)
            column.addWidget(b)
            self.buttons.append(b)
        middle = QHBoxLayout()
        middle.addStretch(1)
        middle.addLayout(column)
        middle.addStretch(1)
        root.addLayout(middle)
        root.addStretch(1)
        cancel_row = QHBoxLayout()
        cancel_row.addStretch(1)
        cancel = QPushButton("Cancelar")
        cancel.setObjectName("cancel")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.close)
        cancel_row.addWidget(cancel)
        cancel_row.addStretch(1)
        root.addLayout(cancel_row)
        root.addStretch(2)

        bottom = QHBoxLayout()
        bottom.addWidget(QLabel(f"<span style='color:{STEEL}'>NandiOS</span>"))
        bottom.addStretch(1)
        for icon, text, method in (("system-suspend", "Suspender", "suspend"),
                                   ("system-reboot", "Reiniciar", "logoutAndReboot"),
                                   ("system-shutdown", "Apagar", "logoutAndShutdown")):
            b = QPushButton(QIcon.fromTheme(icon), " " + text)
            b.setObjectName("power")
            b.setCursor(Qt.PointingHandCursor)
            if method == "suspend":
                b.clicked.connect(lambda: self.then(lambda: run_detached("systemctl", "suspend")))
            else:
                b.clicked.connect(lambda _=False, m=method: self.then(lambda: plasma("/Shutdown", m)))
            bottom.addWidget(b)
        root.addLayout(bottom)

        QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self.close)
        self.buttons[0].setFocus()

    def keyPressEvent(self, event) -> None:
        """Arrows move between the options and Enter picks one, like Windows."""
        focused = self.focusWidget()
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and isinstance(focused, QPushButton):
            focused.click()
            return
        if event.key() in (Qt.Key_Down, Qt.Key_Up) and focused in self.buttons:
            i = self.buttons.index(focused) + (1 if event.key() == Qt.Key_Down else -1)
            self.buttons[i % len(self.buttons)].setFocus()
            return
        super().keyPressEvent(event)

    def then(self, action) -> None:
        """Close this screen first, then act (lock/switch need it gone)."""
        self.hide()
        QTimer.singleShot(150, lambda: (action(), self.close()))

    def lock(self) -> None:
        self.then(lambda: run_detached("loginctl", "lock-session"))

    def switch_user(self) -> None:
        # SDDM's greeter for another person, keeping this session open
        self.then(lambda: run_detached(
            "qdbus6", "--system", "org.freedesktop.DisplayManager", "/org/freedesktop/DisplayManager/Seat0",
            "org.freedesktop.DisplayManager.Seat.SwitchToGreeter"))

    def task_manager(self) -> None:
        if shutil.which("missioncenter"):
            self.then(lambda: run_detached("missioncenter"))
        else:
            self.then(lambda: run_detached("plasma-systemmonitor"))


def main() -> int:
    app = make_app(APP_ID, sys.argv)
    w = CtrlAltDel()
    w.showFullScreen()
    w.activateWindow()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
