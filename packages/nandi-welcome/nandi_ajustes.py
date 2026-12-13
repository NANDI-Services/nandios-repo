"""Configuración básica (a tab of the Centro de control): screen lock, password
after sleep, power, buttons and night light, in plain words.

Every control writes the normal Plasma setting of this user, only when the user
changes it, so Preferencias del sistema shows the same thing. No root.
See docs/32-configuracion-basica.md.
"""
import shutil
import subprocess
from pathlib import Path

from PySide6.QtCore import QProcess, Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

PROFILES = ("AC", "Battery", "LowBattery")   # plugged in, on battery, battery low
STYLE = """
QComboBox { background: #1E3347; border: 1px solid #2B3B4B; border-radius: 6px; padding: 7px 12px; }
QComboBox:hover, QComboBox:focus { border-color: #C18E3A; }
QComboBox QAbstractItemView { background: #1E3347; selection-background-color: #2B3B4B; }
"""


def read(file: str, groups: tuple, key: str, default: str) -> str:
    cmd = ["kreadconfig6", "--file", file]
    for g in groups:
        cmd += ["--group", g]
    try:
        r = subprocess.run(cmd + ["--key", key, "--default", default], capture_output=True, text=True, timeout=10)
        return r.stdout.strip() or default
    except (OSError, subprocess.SubprocessError):
        return default


def write(file: str, groups: tuple, key: str, value: str) -> None:
    cmd = ["kwriteconfig6", "--file", file]
    for g in groups:
        cmd += ["--group", g]
    subprocess.run(cmd + ["--key", key, value], timeout=10)


def tell(service: str, path: str, method: str) -> None:
    """Ask the running desktop to read its settings again."""
    QProcess.startDetached("qdbus6", [service, path, method])


def number(text: str, default: int) -> int:
    try:
        return int(float(text))
    except ValueError:
        return default


# ---- what each control changes ----

def set_lock(minutes: int) -> None:
    write("kscreenlockerrc", ("Daemon",), "Autolock", "true" if minutes else "false")
    if minutes:
        write("kscreenlockerrc", ("Daemon",), "Timeout", str(minutes))
    tell("org.freedesktop.ScreenSaver", "/ScreenSaver", "org.kde.screensaver.configure")


def set_lock_on_resume(on: bool) -> None:
    write("kscreenlockerrc", ("Daemon",), "LockOnResume", "true" if on else "false")
    tell("org.freedesktop.ScreenSaver", "/ScreenSaver", "org.kde.screensaver.configure")


def power_write(group: str, values: dict) -> None:
    for profile in PROFILES:
        for key, value in values.items():
            write("powerdevilrc", (profile, group), key, value)
    tell("org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement",
         "org.kde.Solid.PowerManagement.reparseConfiguration")


def power_read(group: str, key: str, default: str) -> str:
    return read("powerdevilrc", ("AC", group), key, default)


def set_screen_off(minutes: int) -> None:
    values = {"TurnOffDisplayWhenIdle": "true" if minutes else "false",
              "DimDisplayWhenIdle": "true" if minutes else "false"}
    if minutes:
        values["TurnOffDisplayIdleTimeoutSec"] = str(minutes * 60)
        values["DimDisplayIdleTimeoutSec"] = str(max(30, minutes * 60 - 60))  # dims a minute before
    power_write("Display", values)


def set_sleep(minutes: int) -> None:
    values = {"AutoSuspendAction": "1" if minutes else "0"}
    if minutes:
        values["AutoSuspendIdleTimeoutSec"] = str(minutes * 60)
    power_write("SuspendAndShutdown", values)


def set_night(on: bool) -> None:
    write("kwinrc", ("NightColor",), "Active", "true" if on else "false")
    tell("org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure")


def current_minutes(on: str, key: str, group: str, default_sec: int) -> int:
    if on in ("false", "0"):
        return 0
    return max(1, number(power_read(group, key, str(default_sec)), default_sec) // 60)


def is_laptop() -> bool:
    return any(Path("/sys/class/power_supply").glob("BAT*"))


def power_profiles() -> tuple[list[str], str]:
    if not shutil.which("powerprofilesctl"):
        return [], ""
    try:
        listing = subprocess.run(["powerprofilesctl", "list"], capture_output=True, text=True, timeout=10).stdout
        now = subprocess.run(["powerprofilesctl", "get"], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return [], ""
    return [p for p in ("power-saver", "balanced", "performance") if f"{p}:" in listing], now


# ---- the page ----

def text(content: str, name: str = "", muted: bool = False) -> QLabel:
    w = QLabel(content)
    w.setWordWrap(True)
    if name:
        w.setObjectName(name)
    if muted:
        w.setProperty("class", "muted")
    return w


def minutes_name(m: int) -> str:
    if not m:
        return "Nunca"
    if m % 60 == 0:
        return "1 hora" if m == 60 else f"{m // 60} horas"
    return "1 minuto" if m == 1 else f"{m} minutos"


def choice(options: list[tuple[str, object]], current: object, on_pick) -> QComboBox:
    box = QComboBox()
    box.setMinimumWidth(230)
    box.setCursor(Qt.PointingHandCursor)
    box.wheelEvent = lambda event: event.ignore()   # scrolling the page must not change settings
    for name, value in options:
        box.addItem(name, value)
    box.setCurrentIndex(max(0, box.findData(current)))
    box.currentIndexChanged.connect(lambda i: on_pick(box.itemData(i)))
    return box


def times(presets: list[int], current: int, on_pick) -> QComboBox:
    values = sorted(set(presets) | {current}, key=lambda m: (m == 0, m))  # "Nunca" last
    return choice([(minutes_name(m), m) for m in values], current, on_pick)


class BasicSettings(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setStyleSheet(STYLE)
        inner = QWidget()
        self.page = QVBoxLayout(inner)
        self.page.setContentsMargins(4, 20, 16, 12)
        self.page.setSpacing(14)

        box = self.card("Contraseña y bloqueo",
                        "Si la PC es solo tuya y no sale de casa, podés pedirla menos. En una notebook que "
                        "llevás afuera o una PC compartida, conviene dejarla.")
        locks = read("kscreenlockerrc", ("Daemon",), "Autolock", "true") != "false"
        lock = number(read("kscreenlockerrc", ("Daemon",), "Timeout", "5"), 5) if locks else 0
        self.row(box, "Bloquear la pantalla si no la uso", times([5, 10, 15, 30, 60, 0], lock, set_lock))
        resume = QCheckBox("Pedir la contraseña")
        resume.setChecked(read("kscreenlockerrc", ("Daemon",), "LockOnResume", "true") != "false")
        resume.toggled.connect(set_lock_on_resume)
        self.row(box, "Al volver de la suspensión", resume)

        box = self.card("Energía", "Para que no se apague o se duerma cuando no querés.")
        off = current_minutes(power_read("Display", "TurnOffDisplayWhenIdle", "true"),
                              "TurnOffDisplayIdleTimeoutSec", "Display", 600)
        self.row(box, "Apagar la pantalla", times([5, 10, 15, 30, 60, 0], off, set_screen_off))
        sleep = current_minutes(power_read("SuspendAndShutdown", "AutoSuspendAction", "1"),
                                "AutoSuspendIdleTimeoutSec", "SuspendAndShutdown", 900)
        self.row(box, "Suspender la PC sola", times([15, 30, 60, 120, 0], sleep, set_sleep))
        self.row(box, "Al apretar el botón de encendido", choice(
            [("Preguntar qué hacer", 16), ("Suspender", 1), ("Apagar", 8), ("No hacer nada", 0)],
            number(power_read("SuspendAndShutdown", "PowerButtonAction", "16"), 16),
            lambda v: power_write("SuspendAndShutdown", {"PowerButtonAction": str(v)})))
        if is_laptop():
            self.row(box, "Al cerrar la tapa", choice(
                [("Suspender", 1), ("Apagar la pantalla", 64), ("Bloquear", 32), ("No hacer nada", 0)],
                number(power_read("SuspendAndShutdown", "LidAction", "1"), 1),
                lambda v: power_write("SuspendAndShutdown", {"LidAction": str(v)})))
        available, now = power_profiles()
        if len(available) > 1:
            names = {"power-saver": "Ahorrar energía", "balanced": "Equilibrado", "performance": "Máximo rendimiento"}
            self.row(box, "Modo de energía", choice(
                [(names[p], p) for p in available], now,
                lambda p: QProcess.startDetached("powerprofilesctl", ["set", p])))

        box = self.card("Pantalla", "")
        night = QCheckBox("Activada")
        night.setChecked(read("kwinrc", ("NightColor",), "Active", "false") == "true")
        night.toggled.connect(set_night)
        self.row(box, "Luz nocturna (colores cálidos para descansar la vista)", night)

        box = self.card("Más ajustes", "Se abren en Preferencias del sistema.")
        links = QHBoxLayout()
        for name, module in (("Sonido", "kcm_pulseaudio"), ("Mouse", "kcm_mouse"), ("Teclado", "kcm_keyboard"),
                             ("Programas predeterminados", "kcm_componentchooser"),
                             ("Programas al encender", "kcm_autostart"), ("Fecha y hora", "kcm_clock")):
            b = QPushButton(name)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, m=module: QProcess.startDetached("systemsettings", [m]))
            links.addWidget(b)
            if links.count() == 3:
                links.addStretch(1)
                box.addLayout(links)
                links = QHBoxLayout()

        self.page.addStretch(1)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(inner)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(area)

    def card(self, title: str, note: str) -> QVBoxLayout:
        frame = QFrame()
        frame.setObjectName("card")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(10)
        lay.addWidget(text(title, "cardTitle"))
        if note:
            lay.addWidget(text(note, muted=True))
        self.page.addWidget(frame)
        return lay

    def row(self, box: QVBoxLayout, name: str, control: QWidget) -> None:
        line = QHBoxLayout()
        line.addWidget(text(name), 1)
        line.addWidget(control)
        box.addLayout(line)
