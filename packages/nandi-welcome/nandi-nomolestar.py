#!/usr/bin/env python3
"""Modo película o presentación: while it runs the PC does not sleep, turn the
screen off, lock or show notifications. Ends from its icon next to the clock,
from the same switch, or by closing the session.

  nandi-nomolestar              turn on
  nandi-nomolestar --alternar   turn on, or off if it was on
  nandi-nomolestar --apagar     turn off
  nandi-nomolestar --estado     exit 0 if it is on
"""
import fcntl
import os
import signal
import sys
from pathlib import Path

LOCK = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "nandi-nomolestar.lock"
NAME, WHY = "NandiOS", "Modo película o presentación"


def running() -> int:
    """The pid of the one that is on, or 0."""
    try:
        with open(LOCK, "r+") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return int(f.read().strip() or 0)
    except (OSError, ValueError):
        pass
    return 0


def on() -> int:
    from PySide6.QtCore import QTimer
    from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

    handle = open(LOCK, "a+")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return 0
    handle.truncate(0)
    handle.write(str(os.getpid()))
    handle.flush()

    app = QApplication(sys.argv[:1])
    app.setApplicationName("nandi-nomolestar")
    app.setQuitOnLastWindowClosed(False)
    bus = QDBusConnection.sessionBus()
    held = []  # the desktop drops them all when this process ends
    for service, path, interface, args in (
            ("org.freedesktop.PowerManagement", "/org/freedesktop/PowerManagement/Inhibit",
             "org.freedesktop.PowerManagement.Inhibit", (NAME, WHY)),
            ("org.freedesktop.ScreenSaver", "/ScreenSaver", "org.freedesktop.ScreenSaver", (NAME, WHY)),
            ("org.freedesktop.Notifications", "/org/freedesktop/Notifications",
             "org.freedesktop.Notifications", (NAME, WHY, {}))):
        proxy = QDBusInterface(service, path, interface, bus)
        reply = proxy.call("Inhibit", *args)
        if reply.type() == QDBusMessage.ErrorMessage:
            print(f"{service}: {reply.errorMessage()}", file=sys.stderr)
        held.append(proxy)

    tray = QSystemTrayIcon(QIcon.fromTheme("media-playback-start", QIcon.fromTheme("nandios-logo")))
    tray.setToolTip(f"{WHY}: activado. Clic para terminar.")
    menu = QMenu()
    menu.addAction("Terminar el modo película", app.quit)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda reason: app.quit() if reason == QSystemTrayIcon.Trigger else None)
    tray.show()
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    wake = QTimer()                # lets Python see the signal
    wake.timeout.connect(lambda: None)
    wake.start(500)
    return app.exec()


def main(args: list[str]) -> int:
    pid = running()
    if args == ["--estado"]:
        return 0 if pid else 1
    if args == ["--apagar"] or (args == ["--alternar"] and pid):
        if pid:
            os.kill(pid, signal.SIGTERM)
        return 0
    return on()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
