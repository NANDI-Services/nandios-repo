#!/usr/bin/env python3
"""nandi-celular ("Mi celular"): see and control the phone from the PC.

Android: wireless pairing with a QR code (Android 11+, "Depuración
inalámbrica" → "Vincular dispositivo con código QR"), the same protocol
Android Studio uses, then scrcpy shows the screen and takes mouse and
keyboard. USB debugging with a cable works too. Notifications, SMS and files
stay with KDE Connect.

iPhone: Apple only lets a Mac control an iPhone, so here the iPhone screen is
shown with AirPlay (UxPlay) and photos/files open in Dolphin (afc:/) by cable.

NANDI brand, same look as nandi-welcome. See docs/17-mi-celular.md.
"""
import os
import re
import secrets
import shutil
import socket
import string
import subprocess
import sys
import threading
import time
from dataclasses import dataclass

from PySide6.QtCore import QObject, QProcess, QRegularExpression, QSize, QStandardPaths, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontDatabase, QIcon, QPainter, QPixmap,
                           QRegularExpressionValidator)
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QScrollArea,
    QLabel, QLineEdit, QListView, QListWidget, QListWidgetItem, QMessageBox,
    QPushButton, QStackedWidget, QTabWidget, QVBoxLayout, QWidget,
)

APP_ID = "nandi-celular"

DEEP_NAVY, NAVY_LIFTED, NAVY_MEDIUM, NAVY_BORDER = "#152331", "#1A2B3C", "#1E3347", "#2B3B4B"
GOLD, DEEP_GOLD, WHITE, STEEL = "#C18E3A", "#9E732E", "#FFFFFF", "#A0AEC0"
TITLE_FONT, BODY_FONT = "JetBrains Mono", "IBM Plex Sans"

STYLE = f"""
QWidget {{ background: {DEEP_NAVY}; color: {WHITE}; font-family: "{BODY_FONT}"; font-size: 14px; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-family: "{TITLE_FONT}"; font-size: 26px; font-weight: 600; letter-spacing: -0.5px; }}
QLabel#subtitle, QLabel[class="muted"] {{ color: {STEEL}; }}
QLabel#cardTitle {{ font-family: "{TITLE_FONT}"; font-size: 16px; font-weight: 600; }}
QLabel#deviceName {{ font-family: "{TITLE_FONT}"; font-size: 22px; font-weight: 600; }}
QLabel#stepNumber {{ font-family: "{TITLE_FONT}"; font-size: 18px; font-weight: 600; color: {GOLD}; }}
QLabel#status {{ color: {GOLD}; font-weight: 500; }}
QWidget#codeBox {{ background: transparent; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {NAVY_BORDER}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QListWidget {{ background: {NAVY_LIFTED}; border: 1px solid {NAVY_BORDER}; border-radius: 10px; padding: 8px;
               outline: none; }}
QListWidget::item {{ color: {STEEL}; border: 2px solid transparent; border-radius: 8px; padding: 4px; }}
QListWidget::item:hover {{ border-color: rgba(193, 142, 58, 0.30); }}
QListWidget::item:selected {{ background: rgba(193, 142, 58, 0.22); border-color: {GOLD}; color: {WHITE}; }}
QComboBox {{ background: {NAVY_MEDIUM}; border: 1px solid {NAVY_BORDER}; border-radius: 6px; padding: 8px 12px;
             min-width: 200px; }}
QComboBox:hover {{ border-color: {GOLD}; }}
QComboBox QAbstractItemView {{ background: {NAVY_LIFTED}; selection-background-color: {NAVY_MEDIUM}; }}
QLineEdit#code {{ background: {DEEP_NAVY}; color: {WHITE}; border: 1px solid {NAVY_BORDER}; border-radius: 6px;
                  padding: 8px 12px; font-family: "{TITLE_FONT}"; font-size: 22px; letter-spacing: 6px; }}
QLineEdit#code:focus {{ border-color: {GOLD}; }}
QPushButton#link {{ background: transparent; border: none; color: {STEEL}; text-decoration: underline; padding: 4px; }}
QPushButton#link:hover {{ color: {WHITE}; }}
QFrame#card {{ background: {NAVY_LIFTED}; border: 1px solid {NAVY_BORDER}; border-radius: 10px; }}
QFrame#card:hover {{ border-color: rgba(193, 142, 58, 0.30); }}
QFrame#qrCard {{ background: {NAVY_LIFTED}; border: 1px solid rgba(193, 142, 58, 0.30); border-radius: 12px; }}
QPushButton {{ background: {NAVY_MEDIUM}; color: {WHITE}; border: 1px solid {NAVY_BORDER};
               border-radius: 6px; padding: 9px 16px; font-weight: 500; }}
QPushButton:hover {{ border-color: {GOLD}; }}
QPushButton:focus {{ border-color: {GOLD}; outline: none; }}
QPushButton#primary {{ background: {GOLD}; color: {DEEP_NAVY}; border: 1px solid {GOLD}; font-weight: 600; }}
QPushButton#primary:hover {{ background: {DEEP_GOLD}; border-color: {DEEP_GOLD}; }}
QPushButton#big {{ background: {GOLD}; color: {DEEP_NAVY}; border: 1px solid {GOLD}; font-weight: 600;
                   font-size: 16px; padding: 14px 26px; }}
QPushButton#big:hover {{ background: {DEEP_GOLD}; border-color: {DEEP_GOLD}; }}
QTabWidget::pane {{ border: none; border-top: 1px solid {NAVY_BORDER}; }}
QTabBar::tab {{ background: transparent; color: {STEEL}; padding: 10px 18px; margin-right: 4px;
                font-family: "{TITLE_FONT}"; font-size: 13px; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {WHITE}; border-bottom: 2px solid {GOLD}; }}
QTabBar::tab:hover {{ color: {WHITE}; }}
"""


# ---------------------------------------------------------------- widgets
def label(text: str, name: str = "", css_class: str = "", wrap: bool = True) -> QLabel:
    w = QLabel(text)
    w.setWordWrap(wrap)
    w.setTextFormat(Qt.RichText)
    if name:
        w.setObjectName(name)
    if css_class:
        w.setProperty("class", css_class)
    return w


def button(text: str, on_click, kind: str = "") -> QPushButton:
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    if kind:
        b.setObjectName(kind)
    b.clicked.connect(on_click)
    return b


def card(name: str = "card") -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName(name)
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(20, 18, 20, 18)
    lay.setSpacing(8)
    return frame, lay


def qr_pixmap(data: str, target: int = 270) -> QPixmap:
    """QR code drawn with Qt (python-qrcode only computes the matrix: no Pillow).

    Made to be read off a monitor by the phone's camera: pure black on white,
    the standard 4-module quiet zone, low error correction (fewer, bigger
    modules) and every module a whole number of pixels (no blurry edges)."""
    import qrcode
    qr = qrcode.QRCode(border=4, error_correction=qrcode.constants.ERROR_CORRECT_L)
    qr.add_data(data)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    n = len(matrix)
    cell = max(4, target // n)
    pix = QPixmap(cell * n, cell * n)
    pix.fill(QColor("#FFFFFF"))
    p = QPainter(pix)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#000000"))
    for y, row in enumerate(matrix):
        for x, on in enumerate(row):
            if on:
                p.drawRect(x * cell, y * cell, cell, cell)
    p.end()
    return pix


# -------------------------------------------------------------------- adb
@dataclass
class Device:
    serial: str
    state: str          # device | unauthorized | offline
    name: str = ""
    battery: str = ""
    model: str = ""
    notifications: bool = False     # paired and reachable in KDE Connect

    @property
    def wireless(self) -> bool:
        return "._adb-tls-connect." in self.serial or ":" in self.serial


def adb(*args: str, timeout: int = 10) -> tuple[int, str]:
    try:
        r = subprocess.run(["adb", *args], capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.SubprocessError) as e:
        return 1, str(e)


NAMES_FILE = os.path.join(os.environ.get("XDG_STATE_HOME", os.path.expanduser("~/.local/state")),
                          "nandi-celular", "names")


def remember_name(model: str, name: str) -> None:
    """model<TAB>name, read by the panel widget: KDE Connect only knows the
    model ("SM-F946B"), the owner knows the phone as "Z Fold5 de Ana"."""
    if not model or not name or name == "Tu celular":
        return
    try:
        lines = {}
        if os.path.exists(NAMES_FILE):
            for line in open(NAMES_FILE, encoding="utf-8"):
                if "\t" in line:
                    k, v = line.rstrip("\n").split("\t", 1)
                    lines[k] = v
        if lines.get(model) == name:
            return
        lines[model] = name
        os.makedirs(os.path.dirname(NAMES_FILE), exist_ok=True)
        with open(NAMES_FILE, "w", encoding="utf-8") as f:
            f.writelines(f"{k}\t{v}\n" for k, v in lines.items())
    except OSError:
        pass


def list_devices() -> list[Device]:
    _, out = adb("devices")
    devices = []
    for line in out.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2 and parts[1] in ("device", "unauthorized", "offline"):
            devices.append(Device(parts[0], parts[1]))
    return devices


def list_services() -> list[tuple[str, str, str]]:
    """(instance, type, host:port) announced over mDNS."""
    _, out = adb("mdns", "services")
    found = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[1].startswith("_adb-tls-"):
            found.append((parts[0], parts[1], parts[2]))
    return found


# ----------------------------------------------------------- KDE Connect
KDECONNECT_PKG = "org.kde.kdeconnect_tp"
# Runtime permissions KDE Connect asks for on the phone: SMS (read and answer
# messages from the PC), contacts (names instead of numbers), phone state and
# call log (call notifications). Granted through adb so the user does not hunt
# for them in the settings; the app explains it before the button is pressed.
KDECONNECT_PERMISSIONS = ["READ_SMS", "SEND_SMS", "RECEIVE_SMS", "READ_CONTACTS",
                          "READ_PHONE_STATE", "READ_CALL_LOG", "POST_NOTIFICATIONS"]


def kdeconnect(*args: str, timeout: int = 10) -> str:
    try:
        return subprocess.run(["kdeconnect-cli", *args], capture_output=True, text=True,
                              timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def kde_devices(available: bool) -> list[tuple[str, str]]:
    """(id, name). available=True: paired and reachable; False: every known one."""
    out = kdeconnect("-a" if available else "-l", "--id-name-only")
    return [tuple(line.split(" ", 1)) for line in out.splitlines() if " " in line]


PLAY_URL = f"https://play.google.com/store/apps/details?id={KDECONNECT_PKG}"


def kde_list() -> list[dict]:
    """Every phone KDE Connect knows or sees: id, name, paired, reachable.
    `kdeconnect-cli -l` prints "- Name: id (paired and reachable)"."""
    kdeconnect("--refresh", timeout=6)
    out = kdeconnect("-l")
    found = []
    for line in out.splitlines():
        m = re.match(r"^- (.*): ([0-9a-fA-F_]+) \((.*)\)\s*$", line.strip())
        if m:
            state = m.group(3)
            found.append({"id": m.group(2), "name": m.group(1),
                          "paired": "paired" in state and "not paired" not in state,
                          "reachable": "reachable" in state and "not reachable" not in state})
    return found


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def kde_match(devices: list[tuple[str, str]], model: str, name: str) -> str:
    """KDE Connect names the phone after its model ("SM-F946B") unless the
    user renamed it: match by model or by the name adb gave us."""
    keys = [k for k in (_norm(model), _norm(name)) if k]
    for dev_id, dev_name in devices:
        n = _norm(dev_name)
        if n and any(k in n or n in k for k in keys):
            return dev_id
    return ""


def new_pairing_code() -> tuple[str, str]:
    alphabet = string.ascii_lowercase + string.digits
    name = "studio-" + "".join(secrets.choice(alphabet) for _ in range(10))  # as Android Studio
    password = "".join(secrets.choice(alphabet) for _ in range(12))
    return name, password


class AdbWorker(QObject):
    """Polls adb every 2 s in a thread: pairs when our QR is scanned, keeps
    paired phones connected, and reports devices to the window."""
    changed = Signal(object)
    job_progress = Signal(str)
    job_done = Signal(str, str)     # kind, message

    def __init__(self) -> None:
        super().__init__()
        self._models: dict[str, str] = {}
        self._kde: tuple[float, list[tuple[str, str]]] = (0.0, [])
        self._listener: dict[str, tuple[float, bool]] = {}
        self.job_running = False
        self.pair_name, self.pair_password = new_pairing_code()
        self.status = ""
        self._stop = threading.Event()
        self._poke = threading.Event()
        self.pending_code = ""
        self.pending_address = ""     # "IP:port" typed by hand (mDNS blocked)
        self._code_deadline = 0.0
        self.ask_address = False      # mDNS did not find the phone: offer the IP field
        self._tried: dict[str, float] = {}
        self._first_seen: dict[str, float] = {}
        self._names: dict[str, str] = {}
        self._battery: dict[str, tuple[float, str]] = {}

    def start(self) -> None:
        threading.Thread(target=self.run, daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
        self._poke.set()

    def pair_with_code(self, code: str, address: str = "") -> None:
        """6-digit code shown by the phone ("Vincular dispositivo con código de
        vinculación"). The phone announces that dialog over mDNS, so the user
        never types an IP address or port. Some networks block that
        announcement (guest Wi-Fi, "client isolation", some routers): then the
        IP address and port the same dialog shows can be typed by hand."""
        self.pending_code = code
        self.pending_address = address
        # adb's mDNS browser needs a few seconds after it starts (and the phone
        # repeats its announcement only every few seconds): keep looking.
        self._code_deadline = time.monotonic() + 20
        self.status = "Buscando el celular…"
        self._poke.set()

    def connect_address(self, address: str) -> None:
        """Already paired, but mDNS cannot see the phone: connect to the
        address shown in Depuración inalámbrica."""
        self.pending_address = address
        self.pending_code = ""
        self.status = "Conectando…"
        self._poke.set()

    def new_code(self) -> None:
        self.pair_name, self.pair_password = new_pairing_code()
        self.status = ""

    def run(self) -> None:
        if not shutil.which("adb"):
            self.changed.emit({"devices": [], "status": "Falta el paquete android-tools."})
            return
        adb("start-server", timeout=30)
        while not self._stop.is_set():
            services = list_services()
            if self.pending_address and not self.pending_code:
                addr, self.pending_address = self.pending_address, ""
                rc, out = adb("connect", addr, timeout=10)
                if "connected to" not in out:
                    self.status = ("No pude conectarme a " + addr + ". Revisá la dirección en "
                                   "Depuración inalámbrica (cambia cada vez que se activa).")
            if self.pending_code:
                if self.pending_address:
                    dialogs = [("manual", self.pending_address)]
                else:
                    dialogs = [(i, a) for i, t, a in services
                               if t.startswith("_adb-tls-pairing") and i != self.pair_name]
                if dialogs or time.monotonic() > self._code_deadline:
                    code, self.pending_code, self.pending_address = self.pending_code, "", ""
                else:
                    dialogs = None   # not seen yet: look again on the next round
                    self.status = "Buscando el celular…"
                if dialogs == []:
                    self.ask_address = True
                    self.status = ("No encuentro el celular. Fijate que esté conectado al mismo "
                                   "Wi-Fi que la computadora y que siga abierta la ventana con el "
                                   "código. Si igual no aparece, escribí abajo la dirección IP y "
                                   "el puerto que muestra esa ventana.")
                for _inst, addr in dialogs or []:
                    self.status = "Vinculando con el celular…"
                    self.changed.emit({"devices": list_devices(), "status": self.status})
                    rc, out = adb("pair", addr, code, timeout=20)
                    if rc == 0 and "Successfully paired" in out:
                        self._tried.clear()
                        if _inst == "manual":
                            # mDNS is blocked here, so adb will not find the
                            # phone by itself: it needs the connection address
                            # too (the pairing one only works for pairing).
                            self.status = ("Vinculado. Ahora cerrá la ventana del código y escribí "
                                           "la dirección IP y el puerto que muestra "
                                           "<b>Depuración inalámbrica</b>, sin código.")
                        else:
                            self.status = "Vinculado. Conectando…"
                        break
                    # wrong code: "Failed: Wrong password or connection was
                    # dropped."; anything else (protocol fault, timeout,
                    # refused) means the phone was not reached
                    if "password" in out.lower():
                        self.status = "El código no coincide. Revisalo en el teléfono y probá de nuevo."
                    else:
                        self.status = ("No pude llegar al celular en " + addr + ". Revisá la "
                                       "dirección y que los dos estén en el mismo Wi-Fi.")
            for inst, typ, addr in services:
                if typ.startswith("_adb-tls-pairing") and inst == self.pair_name:
                    self.status = "Vinculando con el celular…"
                    self.changed.emit({"devices": list_devices(), "status": self.status})
                    code, out = adb("pair", addr, self.pair_password, timeout=20)
                    if code == 0 and "Successfully paired" in out:
                        self.status = "Vinculado. Conectando…"
                        self.pair_name, self.pair_password = new_pairing_code()
                        self._tried.clear()
                    else:
                        self.status = "No se pudo vincular. Volvé a escanear el código."
            devices = list_devices()
            if not any(d.state == "device" for d in devices):
                # Phones paired before announce themselves; adb usually connects
                # on its own, this covers the cases where it does not.
                now = time.monotonic()
                for inst, typ, addr in services:
                    if not typ.startswith("_adb-tls-connect"):
                        continue
                    # adb connects paired phones by itself within a few
                    # seconds; connecting at the same time leaves the phone
                    # listed twice. Only step in after a grace period.
                    if now - self._first_seen.setdefault(addr, now) < 8:
                        continue
                    if now - self._tried.get(addr, 0) > 30:
                        self._tried[addr] = now
                        adb("connect", addr, timeout=8)
                devices = list_devices()
            for d in devices:
                if d.state == "device":
                    d.name = self._device_name(d.serial)
                    d.model = self._models.get(d.serial, "")
                    d.battery = self._device_battery(d.serial)
                    d.notifications = (bool(kde_match(self._kde_available(), d.model, d.name))
                                       and self._listener_allowed(d.serial))
                    self.status = ""
                    self.ask_address = False
            self.changed.emit({"devices": devices, "status": self.status,
                               "ask_address": self.ask_address})
            self._poke.wait(2)
            self._poke.clear()

    def _device_name(self, serial: str) -> str:
        if serial not in self._names:
            # The name the owner sees in the phone's settings ("Galaxy Z Fold5 de
            # Ana"); Samsung has no marketname property.
            _, own = adb("-s", serial, "shell", "settings", "get", "global", "device_name")
            _, market = adb("-s", serial, "shell", "getprop", "ro.product.marketname")
            market = own if own.strip() and own.strip() != "null" else market
            _, brand = adb("-s", serial, "shell", "getprop", "ro.product.manufacturer")
            _, model = adb("-s", serial, "shell", "getprop", "ro.product.model")
            self._models[serial] = model.strip()
            name = market.strip() or f"{brand.strip().capitalize()} {model.strip()}".strip()
            self._names[serial] = name or "Tu celular"
            remember_name(model.strip(), self._names[serial])
        return self._names[serial]

    def _listener_allowed(self, serial: str) -> bool:
        """KDE Connect may be paired and still not allowed to read notifications."""
        when, value = self._listener.get(serial, (0.0, False))
        if time.monotonic() - when > 30:
            _, out = adb("-s", serial, "shell", "settings", "get", "secure", "enabled_notification_listeners")
            value = KDECONNECT_PKG in out
            self._listener[serial] = (time.monotonic(), value)
        return value

    def _kde_available(self) -> list[tuple[str, str]]:
        when, value = self._kde
        if shutil.which("kdeconnect-cli") and time.monotonic() - when > 6:
            value = kde_devices(available=True)
            self._kde = (time.monotonic(), value)
        return value

    # --------------------------------------------------------- jobs
    def run_job(self, kind: str, target, *args) -> None:
        """Long tasks (copying photos, setting up KDE Connect) in their own
        thread, so the device list keeps refreshing meanwhile."""
        if self.job_running:
            return
        self.job_running = True

        def body() -> None:
            try:
                message = target(*args)
            except Exception as e:  # noqa: BLE001 - shown to the user, never a crash
                message = f"No se pudo completar: {e}"
            self.job_running = False
            self._kde = (0.0, [])
            self._listener.clear()
            self.job_done.emit(kind, message)
            self._poke.set()
        threading.Thread(target=body, daemon=True).start()

    def setup_notifications(self, device: Device) -> str:
        """Install (via Play Store), configure and pair KDE Connect on the phone."""
        if not shutil.which("kdeconnect-cli"):
            return "Falta KDE Connect en la computadora."
        s = device.serial

        def installed() -> bool:
            _, out = adb("-s", s, "shell", "pm", "list", "packages", "--user", "0", KDECONNECT_PKG)
            return f"package:{KDECONNECT_PKG}" in out

        if not installed():
            adb("-s", s, "shell", "am", "start", "-a", "android.intent.action.VIEW",
                "-d", f"market://details?id={KDECONNECT_PKG}")
            self.job_progress.emit("Se abrió Play Store en el celular: tocá «Instalar». "
                                   "Sigo solo cuando termine.")
            deadline = time.monotonic() + 600
            while not installed():
                if time.monotonic() > deadline or self._stop.is_set():
                    return "No se instaló KDE Connect en el celular. Probá de nuevo cuando quieras."
                time.sleep(3)

        self.job_progress.emit("Configurando KDE Connect en el celular…")
        for perm in KDECONNECT_PERMISSIONS:
            adb("-s", s, "shell", "pm", "grant", "--user", "0", KDECONNECT_PKG, f"android.permission.{perm}")
        _, out = adb("-s", s, "shell", "cmd", "package", "query-services", "--user", "0", "--components",
                     "-a", "android.service.notification.NotificationListenerService")
        for component in out.split():
            if component.startswith(f"{KDECONNECT_PKG}/"):
                adb("-s", s, "shell", "cmd", "notification", "allow_listener", component, "0")
        adb("-s", s, "shell", "monkey", "-p", KDECONNECT_PKG, "-c", "android.intent.category.LAUNCHER", "1")

        self.job_progress.emit("Buscando el celular en KDE Connect…")
        asked = ""
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline and not self._stop.is_set():
            kdeconnect("--refresh")
            time.sleep(3)
            if kde_match(kde_devices(available=True), device.model, device.name):
                return "Listo: las notificaciones del celular aparecen en la computadora."
            known = kde_devices(available=False)
            dev_id = kde_match(known, device.model, device.name) or (known[0][0] if len(known) == 1 else "")
            if dev_id and dev_id != asked:
                kdeconnect("--pair", "-d", dev_id)
                asked = dev_id
                self.job_progress.emit("Tocá «Aceptar» en el celular para terminar.")
        return ("No se pudo vincular KDE Connect. Abrí KDE Connect en el celular, revisá que esté en "
                "la misma red Wi-Fi y probá de nuevo.")

    def send_files(self, device: Device, paths: list[str]) -> str:
        for i, path in enumerate(paths, 1):
            self.job_progress.emit(f"Enviando {i} de {len(paths)}…")
            code, msg = adb("-s", device.serial, "push", path, "/sdcard/Download/", timeout=1800)
            if code != 0:
                return f"No se pudo enviar «{os.path.basename(path)}»: {msg[-200:]}"
        return (f"Listo: {len(paths)} archivo{'s' if len(paths) != 1 else ''} en la carpeta "
                "Descargas del celular.")

    def _device_battery(self, serial: str) -> str:
        when, value = self._battery.get(serial, (0.0, ""))
        if time.monotonic() - when > 60:
            _, out = adb("-s", serial, "shell", "dumpsys", "battery")
            m = re.search(r"level:\s*(\d+)", out)
            value = f"{m.group(1)} %" if m else ""
            self._battery[serial] = (time.monotonic(), value)
        return value


# ---------------------------------------------------------------- Android
STEPS = [
    ("Activá las opciones de desarrollador",
     "Una sola vez. En el celular: <b>Ajustes → Acerca del teléfono</b> y tocá 7 veces "
     "<b>Número de compilación</b>. En Samsung está dentro de <i>Información de software</i>; "
     "en Xiaomi, tocá 7 veces <i>Versión de HyperOS</i> (o MIUI)."),
    ("Activá la depuración inalámbrica",
     "<b>Ajustes → Sistema → Opciones de desarrollador → Depuración inalámbrica</b>. "
     "El celular y la computadora tienen que estar en la misma red Wi-Fi."),
    ("Escribí el código de 6 dígitos",
     "Dentro de Depuración inalámbrica tocá <b>Vincular dispositivo con código de vinculación</b> "
     "y escribí acá los 6 números que aparecen. También podés usar el código QR. "
     "Necesita Android 11 o posterior."),
]


class AndroidPage(QWidget):
    kde_ready = Signal(list)
    PAIR, CONTROL, HUB, KDE = 0, 1, 2, 3     # pages of the stack

    def __init__(self, worker: AdbWorker) -> None:
        super().__init__()
        self.worker = worker
        self.view = self.HUB                 # the two ways to connect come first
        self.kde_phones: list[dict] = []
        self.kde_busy = False
        self.forced_pairing = False
        self.devices: list[Device] = []
        self.processes: list[QProcess] = []
        self.shown_code = ""
        # The 6-digit code comes first: Samsung phones (the most common in
        # Argentina) did not read the QR in tests; the code works everywhere.
        self.code_mode = True

        self.stack = QStackedWidget()
        self.stack.addWidget(self._pair_page())
        self.stack.addWidget(self._connected_page())
        self.stack.addWidget(self._hub_page())
        self.stack.addWidget(self._kde_page())
        self.stack.setCurrentIndex(self.HUB)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 20, 4, 4)
        # scrolls on small screens (1366x768) instead of clipping the steps
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setWidget(self.stack)
        lay.addWidget(area)
        worker.changed.connect(self.update_state)
        self.kde_ready.connect(self.on_kde)
        self.kde_timer = QTimer(self)
        self.kde_timer.timeout.connect(self.refresh_kde)
        self.kde_timer.start(4000)
        self.refresh_qr()
        self.refresh_kde()

    # ---- home: the two ways to connect an Android, side by side
    def _hub_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        lay.addWidget(label(
            "Tu Android se puede conectar de <b>dos maneras</b>. Elegí la que necesites, o usá las dos: "
            "se complementan.", css_class="muted"))
        row = QHBoxLayout()
        row.setSpacing(16)

        a, ac = card("qrCard")
        ac.addWidget(label("1 · Ver y manejar el celular", "cardTitle"))
        ac.addWidget(label("Depuración inalámbrica", css_class="muted"))
        ac.addWidget(label(
            "Ves la pantalla del celular en la computadora y la manejás con el mouse y el teclado. También "
            "pasás fotos y archivos. Por Wi-Fi o con cable.<br><br>"
            "<i>Necesita Android 11 o más. No hay que instalar nada en el celular.</i>", css_class="muted"))
        ac.addStretch(1)
        self.hub_control_status = label("", "status")
        ac.addWidget(self.hub_control_status)
        self.hub_control_button = button("Conectar mi celular", self.go_control, "primary")
        ac.addWidget(self.hub_control_button, alignment=Qt.AlignLeft)
        row.addWidget(a, 1)

        b, bc = card("qrCard")
        bc.addWidget(label("2 · Notificaciones, mensajes y archivos", "cardTitle"))
        bc.addWidget(label("KDE Connect", css_class="muted"))
        bc.addWidget(label(
            "Las notificaciones del celular aparecen en la computadora, respondés mensajes y mandás archivos "
            "por Wi-Fi, sin cables.<br><br>"
            "<i>Hay que instalar la app gratuita «KDE Connect» en el celular. Acá te explicamos cómo.</i>",
            css_class="muted"))
        bc.addStretch(1)
        self.hub_kde_status = label("", "status")
        bc.addWidget(self.hub_kde_status)
        self.hub_kde_button = button("Configurar KDE Connect", self.go_kde, "primary")
        bc.addWidget(self.hub_kde_button, alignment=Qt.AlignLeft)
        row.addWidget(b, 1)
        lay.addLayout(row)
        lay.addWidget(label(
            "<b>¿Cuál me conviene?</b> Si querés <i>ver y manejar</i> el celular o pasar fotos, la 1. Si solo "
            "querés <i>ver las notificaciones y los mensajes</i> en la computadora, la 2. Con las dos tenés todo.",
            css_class="muted"))
        lay.addStretch(1)
        return page

    # ---- KDE Connect: how to set it up, step by step
    def _kde_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(button("← Elegir otra forma", self.go_hub))
        top.addStretch(1)
        lay.addLayout(top)

        f1, c1 = card()
        h = QHBoxLayout()
        h.addWidget(label("1", "stepNumber", wrap=False))
        h.addWidget(label("Instalá KDE Connect en el celular", "cardTitle"), 1)
        c1.addLayout(h)
        body = QHBoxLayout()
        text = QVBoxLayout()
        text.addWidget(label(
            "Es gratis. Buscá <b>KDE Connect</b> en <b>Play Store</b> (o en <b>F-Droid</b>) y tocá Instalar. "
            "O escaneá este código con la cámara del celular y te lleva directo.", css_class="muted"))
        self.kde_auto = QWidget()
        ka = QVBoxLayout(self.kde_auto)
        ka.setContentsMargins(0, 6, 0, 0)
        ka.addWidget(label("<b>Atajo:</b> como tu celular ya está conectado con la depuración, puedo instalarlo, "
                           "darle los permisos y vincularlo solo.", css_class="muted"))
        ka.addWidget(button("Hacerlo por mí", self.setup_notifications, "primary"), alignment=Qt.AlignLeft)
        self.kde_auto.hide()
        text.addWidget(self.kde_auto)
        text.addStretch(1)
        body.addLayout(text, 1)
        qr = QLabel()
        qr.setPixmap(qr_pixmap(PLAY_URL, 170))
        body.addWidget(qr, alignment=Qt.AlignTop)
        c1.addLayout(body)
        lay.addWidget(f1)

        f2, c2 = card()
        h = QHBoxLayout()
        h.addWidget(label("2", "stepNumber", wrap=False))
        h.addWidget(label("Abrila y revisá la Wi-Fi", "cardTitle"), 1)
        c2.addLayout(h)
        c2.addWidget(label(
            "Abrí <b>KDE Connect</b> en el celular. El celular y la computadora tienen que estar en la "
            "<b>misma red Wi-Fi</b>, y la red tiene que ser de <b>confianza</b> en Seguridad de NandiOS "
            "(las redes públicas bloquean este tipo de conexión).", css_class="muted"))
        lay.addWidget(f2)

        f3, c3 = card("qrCard")
        h = QHBoxLayout()
        h.addWidget(label("3", "stepNumber", wrap=False))
        h.addWidget(label("Vinculalos", "cardTitle"), 1)
        h.addWidget(button("Buscar de nuevo", self.refresh_kde))
        c3.addLayout(h)
        self.kde_list_box = QVBoxLayout()
        self.kde_list_box.setSpacing(8)
        c3.addLayout(self.kde_list_box)
        self.kde_status = label("", "status")
        self.kde_status.hide()
        c3.addWidget(self.kde_status)
        c3.addWidget(label(
            "Cuando te lo pida el celular, tocá <b>Aceptar</b> y aceptá también los permisos (notificaciones y "
            "mensajes): solo se usan para mostrarlos en esta computadora.", css_class="muted"))
        lay.addWidget(f3)
        lay.addStretch(1)
        return page

    # navigation
    def go(self, view: int) -> None:
        self.view = view
        self.stack.setCurrentIndex(view)
        self.update_hub()
        if view == self.KDE:
            self.refresh_kde()

    def go_hub(self) -> None:
        self.forced_pairing = False
        self.go(self.HUB)

    def go_control(self) -> None:
        if self.online():
            self.go(self.CONTROL)
        else:
            self.worker.new_code()
            self.refresh_qr()
            self.go(self.PAIR)

    def go_kde(self) -> None:
        self.go(self.KDE)

    # KDE Connect state
    def refresh_kde(self) -> None:
        if self.kde_busy or self.view not in (self.HUB, self.KDE) or not shutil.which("kdeconnect-cli"):
            return
        self.kde_busy = True

        def body() -> None:
            try:
                self.kde_ready.emit(kde_list())
            finally:
                self.kde_busy = False
        threading.Thread(target=body, daemon=True).start()

    def on_kde(self, phones: list) -> None:
        changed = phones != self.kde_phones
        self.kde_phones = phones
        self.update_hub()
        if changed:
            self.render_kde()

    def render_kde(self) -> None:
        box = self.kde_list_box
        while box.count():
            item = box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                while item.layout().count():
                    w = item.layout().takeAt(0).widget()
                    if w:
                        w.deleteLater()
                item.layout().deleteLater()
        if not shutil.which("kdeconnect-cli"):
            box.addWidget(label("Falta KDE Connect en la computadora. Actualizá NandiOS y probá de nuevo.", css_class="muted"))
            return
        if not self.kde_phones:
            box.addWidget(label("Todavía no encontré ningún celular. Abrí KDE Connect en el celular, revisá la "
                                "Wi-Fi y tocá «Buscar de nuevo».", css_class="muted"))
            return
        for ph in self.kde_phones:
            row = QHBoxLayout()
            state = ("<span style='color:#5FB37A'>●</span> Vinculado" if ph["paired"] and ph["reachable"]
                     else "Vinculado, pero el celular no responde ahora" if ph["paired"]
                     else "Encontrado, falta vincular")
            names = QVBoxLayout()
            names.setSpacing(0)
            names.addWidget(label(ph["name"], "cardTitle", wrap=False))
            names.addWidget(label(state, css_class="muted", wrap=False))
            row.addLayout(names, 1)
            if not ph["paired"]:
                row.addWidget(button("Vincular", lambda _=False, i=ph["id"]: self.kde_pair(i), "primary"))
            elif ph["reachable"]:
                row.addWidget(button("Mensajes", lambda _=False, i=ph["id"]: self.kde_messages(i)))
                row.addWidget(button("Enviar archivo", lambda _=False, i=ph["id"]: self.kde_send(i)))
                row.addWidget(button("Hacer sonar", lambda _=False, i=ph["id"]: self.kde_ring(i)))
            box.addLayout(row)

    def kde_say(self, text: str) -> None:
        self.kde_status.setText(text)
        self.kde_status.show()

    def kde_pair(self, dev_id: str) -> None:
        QProcess.startDetached("kdeconnect-cli", ["--pair", "-d", dev_id])
        self.kde_say("Mirá el celular y tocá <b>Aceptar</b> para terminar de vincular.")

    def kde_messages(self, dev_id: str) -> None:
        if shutil.which("kdeconnect-sms"):
            QProcess.startDetached("kdeconnect-sms", ["--device", dev_id])
        else:
            self.open_messages()

    def kde_send(self, dev_id: str) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Elegí los archivos para mandar al celular",
                                                os.path.expanduser("~"))
        for path in paths:
            QProcess.startDetached("kdeconnect-cli", ["--share", path, "-d", dev_id])
        if paths:
            self.kde_say("Enviando… el celular te avisa cuando llega.")

    def kde_ring(self, dev_id: str) -> None:
        QProcess.startDetached("kdeconnect-cli", ["--ring", "-d", dev_id])
        self.kde_say("El celular está sonando.")

    def update_hub(self) -> None:
        online = self.online()
        if online:
            self.hub_control_status.setText(f"<span style='color:#5FB37A'>●</span> Conectado: {online[0].name}")
            self.hub_control_button.setText("Abrir")
        else:
            self.hub_control_status.setText("No conectado")
            self.hub_control_button.setText("Conectar mi celular")
        ready = [p for p in self.kde_phones if p["paired"] and p["reachable"]]
        if not shutil.which("kdeconnect-cli"):
            self.hub_kde_status.setText("Falta KDE Connect en la computadora")
        elif ready:
            self.hub_kde_status.setText(f"<span style='color:#5FB37A'>●</span> Vinculado: {ready[0]['name']}")
        elif self.kde_phones:
            self.hub_kde_status.setText("Celular encontrado: falta vincular")
        else:
            self.hub_kde_status.setText("No vinculado")
        self.hub_kde_button.setText("Abrir" if ready else "Configurar KDE Connect")
        self.kde_auto.setVisible(bool(online) and not ready)

    # pairing: steps on the left, QR on the right
    def _pair_page(self) -> QWidget:
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(18)

        steps = QVBoxLayout()
        steps.setSpacing(12)
        for i, (title, body) in enumerate(STEPS, 1):
            frame, c = card()
            head = QHBoxLayout()
            head.addWidget(label(str(i), "stepNumber", wrap=False))
            head.addWidget(label(title, "cardTitle"), 1)
            c.addLayout(head)
            c.addWidget(label(body, css_class="muted"))
            steps.addWidget(frame)
        steps.addWidget(label(
            "<b>Con cable:</b> activá <i>Depuración USB</i> en Opciones de desarrollador, conectá el "
            "celular y aceptá el permiso que aparece en la pantalla.", css_class="muted"))
        steps.addStretch(1)
        row.addLayout(steps, 3)

        frame, q = card("qrCard")
        q.setContentsMargins(24, 24, 24, 20)
        q.setSpacing(12)
        q.addWidget(label("Vinculá tu Android", "cardTitle", wrap=False), alignment=Qt.AlignHCenter)
        self.qr = QLabel()
        self.qr.setAlignment(Qt.AlignCenter)
        q.addWidget(self.qr, alignment=Qt.AlignHCenter)

        # alternative: the 6-digit code the phone shows
        self.code_box = QWidget()
        self.code_box.setObjectName("codeBox")
        cb = QVBoxLayout(self.code_box)
        cb.setContentsMargins(0, 0, 0, 0)
        cb.setSpacing(10)
        cb.addWidget(label(
            "Escribí los 6 números que muestra el teléfono en <b>Vincular dispositivo con código de "
            "vinculación</b>. Dejá esa ventana abierta hasta que termine.", css_class="muted"))
        self.code_edit = QLineEdit()
        self.code_edit.setObjectName("code")
        self.code_edit.setMaxLength(6)
        self.code_edit.setPlaceholderText("······")
        self.code_edit.setAlignment(Qt.AlignCenter)
        self.code_edit.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{0,6}")))
        self.code_edit.returnPressed.connect(self.submit_code)
        cb.addWidget(self.code_edit)
        # Plan B, shown only when the phone cannot be found by itself
        self.address_edit = QLineEdit()
        self.address_edit.setObjectName("address")
        self.address_edit.setPlaceholderText("Dirección IP y puerto, ej. 192.168.0.23:37145")
        self.address_edit.setAlignment(Qt.AlignCenter)
        self.address_edit.setValidator(QRegularExpressionValidator(
            QRegularExpression(r"[0-9.]{0,15}:?\d{0,5}")))
        self.address_edit.returnPressed.connect(self.submit_code)
        self.address_edit.hide()
        cb.addWidget(self.address_edit)
        cb.addWidget(button("Vincular", self.submit_code, "primary"))
        q.addWidget(self.code_box)
        self.qr.hide()

        self.status = label(self.waiting_text(), "status")
        self.status.setAlignment(Qt.AlignCenter)
        q.addWidget(self.status)
        self.mode_link = button("Usar código QR", self.toggle_code_mode, "link")
        q.addWidget(self.mode_link, alignment=Qt.AlignHCenter)
        self.back = button("Volver a mi celular", self.leave_pairing)
        self.back.hide()
        q.addWidget(self.back, alignment=Qt.AlignHCenter)
        q.addWidget(button("← Elegir otra forma de conectar", self.go_hub, "link"), alignment=Qt.AlignHCenter)
        q.addStretch(1)
        row.addWidget(frame, 2, alignment=Qt.AlignTop)
        return page

    def _connected_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        frame, c = card("qrCard")
        c.setContentsMargins(28, 24, 28, 24)
        c.setSpacing(6)
        c.addWidget(button("← Inicio", self.go_hub, "link"), alignment=Qt.AlignLeft)
        top = QHBoxLayout()
        icon = QLabel()
        icon.setPixmap(QIcon.fromTheme("smartphone", QIcon.fromTheme("phone")).pixmap(64, 64))
        top.addWidget(icon, alignment=Qt.AlignTop)
        names = QVBoxLayout()
        self.device_name = label("", "deviceName", wrap=False)
        self.device_info = label("", css_class="muted", wrap=False)
        names.addWidget(self.device_name)
        names.addWidget(self.device_info)
        top.addLayout(names, 1)
        c.addLayout(top)
        c.addSpacing(12)
        actions = QHBoxLayout()
        actions.addWidget(button("Ver y manejar mi celular", self.open_screen, "big"))
        actions.addStretch(1)
        c.addLayout(actions)
        c.addSpacing(6)
        more = QHBoxLayout()
        more.setSpacing(10)
        self.photos_button = button("Ver y pasar fotos", self.open_photos)
        self.send_button = button("Enviar archivos al celular", self.send_files)
        self.notify_button = button("Notificaciones y mensajes (KDE Connect)", self.go_kde)
        self.messages_button = button("Mensajes", self.open_messages)
        for b in (self.photos_button, self.send_button, self.notify_button, self.messages_button):
            more.addWidget(b)
        more.addStretch(1)
        c.addLayout(more)
        self.job_status = label("", "status")
        self.job_status.hide()
        c.addWidget(self.job_status)
        lay.addWidget(frame)
        self.worker.job_progress.connect(self.job_progress)
        self.worker.job_done.connect(self.job_done)

        tips, t = card()
        t.addWidget(label("Para tener en cuenta", "cardTitle"))
        t.addWidget(label(
            "• Manejalo con el mouse y el teclado como si lo tuvieras en la mano. El sonido del "
            "celular sale por la computadora.<br>"
            "• <b>Ctrl+C</b> y <b>Ctrl+V</b> copian y pegan texto entre la computadora y el celular.<br>"
            "• Arrastrá un archivo a la ventana del celular para copiarlo a <i>Descargas</i>.<br>"
            "• Si ves la pantalla pero no responde a los clics (pasa en Xiaomi), activá "
            "<i>Depuración USB (ajustes de seguridad)</i> en Opciones de desarrollador.<br>"
            "• <b>Notificaciones y mensajes</b> usa KDE Connect: te explica cómo instalarlo en el celular y, "
            "como ya estás conectado, puede hacerlo por vos.",
            css_class="muted"))
        lay.addWidget(tips)

        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(button("Vincular otro celular", self.enter_pairing))
        lay.addLayout(row)
        lay.addStretch(1)
        return page

    # state
    def refresh_qr(self) -> None:
        code = f"WIFI:T:ADB;S:{self.worker.pair_name};P:{self.worker.pair_password};;"
        if code != self.shown_code:
            self.qr.setPixmap(qr_pixmap(code))
            self.shown_code = code

    def online(self) -> list[Device]:
        return [d for d in self.devices if d.state == "device"]

    def update_state(self, state: dict) -> None:
        self.devices = state.get("devices", [])
        self.refresh_qr()
        online = self.online()
        if online:
            d = online[0]
            self.device_name.setText(d.name)
            info = ["Conectado por Wi-Fi" if d.wireless else "Conectado por cable"]
            if d.battery:
                info.append(f"Batería {d.battery}")
            if d.notifications:
                info.append("Notificaciones activas")
            self.device_info.setText(" · ".join(info))
            self.notify_button.setVisible(not d.notifications)
            self.messages_button.setVisible(d.notifications)
            busy = self.worker.job_running
            for b in (self.photos_button, self.send_button, self.notify_button):
                b.setEnabled(not busy)
        # moves by themselves: connected while pairing -> control; lost while controlling -> home
        if self.view == self.PAIR and online and not self.forced_pairing:
            self.view = self.CONTROL
        elif self.view == self.CONTROL and not online:
            self.view = self.HUB
        self.stack.setCurrentIndex(self.view)
        self.back.setVisible(bool(online))
        if state.get("ask_address") and self.code_mode:
            self.address_edit.show()
        if any(d.state == "unauthorized" for d in self.devices):
            text = "Aceptá «Permitir depuración USB» en la pantalla del celular."
        else:
            text = state.get("status") or self.waiting_text()
        self.status.setText(text)
        self.update_hub()

    def waiting_text(self) -> str:
        return "Esperando el código…" if self.code_mode else "Esperando que escanees el código…"

    def toggle_code_mode(self) -> None:
        self.code_mode = not self.code_mode
        self.qr.setVisible(not self.code_mode)
        self.code_box.setVisible(self.code_mode)
        self.mode_link.setText("Usar código QR" if self.code_mode
                               else "Usar código de 6 dígitos")
        self.worker.status = ""
        self.status.setText(self.waiting_text())
        if self.code_mode:
            self.code_edit.setFocus()

    def submit_code(self) -> None:
        code = self.code_edit.text().strip()
        address = self.address_edit.text().strip() if self.address_edit.isVisible() else ""
        if address and not re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}:\d{2,5}", address):
            self.status.setText("La dirección va con el puerto al final, así: 192.168.0.23:37145")
            return
        if address and not code:
            # already paired: only connect (address from Depuración inalámbrica)
            self.status.setText("Conectando…")
            self.worker.connect_address(address)
            return
        if len(code) != 6:
            self.status.setText("El código tiene 6 números.")
            return
        self.code_edit.clear()
        self.address_edit.clear()
        self.status.setText("Vinculando con el celular…" if address else "Buscando el celular…")
        self.worker.pair_with_code(code, address)

    def enter_pairing(self) -> None:
        self.forced_pairing = True
        self.worker.new_code()
        self.refresh_qr()
        self.go(self.PAIR)

    def leave_pairing(self) -> None:
        self.forced_pairing = False
        self.go(self.CONTROL if self.online() else self.HUB)

    # actions
    def open_screen(self) -> None:
        online = self.online()
        if not online:
            return
        if not shutil.which("scrcpy"):
            QMessageBox.information(self, "No disponible", "Falta el paquete scrcpy.")
            return
        d = online[0]
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        proc.finished.connect(lambda code, _status, p=proc: self.screen_closed(p, code))
        proc.start("scrcpy", ["-s", d.serial, "--window-title", f"Mi celular · {d.name}"])
        self.processes.append(proc)

    def screen_closed(self, proc: QProcess, code: int) -> None:
        output = bytes(proc.readAll()).decode(errors="replace")
        self.processes.remove(proc)
        proc.deleteLater()
        if code != 0:
            last = "\n".join(line for line in output.splitlines() if "ERROR" in line)[-600:]
            QMessageBox.warning(
                self, "No se pudo mostrar el celular",
                "Revisá que el celular esté desbloqueado y con la depuración activada, y probá de nuevo."
                + (f"\n\nDetalle:\n{last}" if last else ""))

    def open_messages(self) -> None:
        for program in ("kdeconnect-sms", "kdeconnect-app"):
            if shutil.which(program):
                QProcess.startDetached(program, [])
                return
        QMessageBox.information(self, "No disponible", "Falta KDE Connect.")

    # long tasks, run by the worker in their own thread
    def start_job(self, kind: str, target, *args) -> None:
        online = self.online()
        if not online or self.worker.job_running:
            return
        for b in (self.photos_button, self.send_button, self.notify_button):
            b.setEnabled(False)
        self.job_status.setText("Empezando…")
        self.job_status.show()
        self.worker.run_job(kind, target, online[0], *args)

    def open_photos(self) -> None:
        online = self.online()
        if online:
            PhotosDialog(self, online[0]).exec()

    def send_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Elegí los archivos para enviar al celular",
                                                os.path.expanduser("~"))
        if paths:
            self.start_job("send", self.worker.send_files, paths)

    def setup_notifications(self) -> None:
        self.start_job("notifications", self.worker.setup_notifications)

    def job_progress(self, text: str) -> None:
        self.job_status.setText(text)
        self.job_status.show()
        self.kde_say(text)

    def job_done(self, kind: str, message: str) -> None:
        self.job_status.setText(message)
        self.kde_say(message)
        self.refresh_kde()
        for b in (self.photos_button, self.send_button, self.notify_button):
            b.setEnabled(True)


    def shutdown(self) -> None:
        for p in self.processes:
            p.finished.disconnect()


# ----------------------------------------------------------------- Photos
PHOTO_FOLDERS = [  # (label, MediaStore filter on relative_path)
    ("Cámara", "relative_path='DCIM/Camera/'"),
    ("Capturas de pantalla", "relative_path LIKE 'DCIM/Screenshots/%' OR relative_path LIKE 'Pictures/Screenshots/%'"),
    ("WhatsApp", "relative_path LIKE 'Android/media/com.whatsapp/WhatsApp/Media/%' "
                 "OR relative_path LIKE 'DCIM/WhatsApp/%' OR relative_path LIKE 'Pictures/WhatsApp/%'"),
    ("Todas las fotos y videos", ""),
]
MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
ROW = re.compile(r"_id=(\d+), _display_name=(.*), datetaken=(\S*), date_modified=(\S*), "
                 r"_size=(\S*), relative_path=(.*)$")


@dataclass
class Media:
    media_id: str
    name: str
    taken: float        # seconds since epoch
    size: int
    folder: str         # relative to /sdcard, ends with "/"
    video: bool

    @property
    def phone_path(self) -> str:
        return f"/sdcard/{self.folder}{self.name}"

    @property
    def thumb_uri(self) -> str:
        kind = "video" if self.video else "images"
        return f"content://media/external/{kind}/media/{self.media_id}/thumbnail"

    def date_text(self) -> str:
        t = time.localtime(self.taken) if self.taken else None
        return f"{t.tm_mday} {MONTHS[t.tm_mon - 1]} {t.tm_year}" if t else ""


def list_media(serial: str, where: str) -> list[Media]:
    """Photos and videos the phone's gallery knows about (MediaStore), newest first."""
    found: list[Media] = []
    for kind in ("images", "video"):
        args = ["-s", serial, "shell", "content", "query", "--uri", f"content://media/external/{kind}/media",
                "--projection", "_id:_display_name:datetaken:date_modified:_size:relative_path"]
        if where:
            args += ["--where", f'"{where}"']
        _, out = adb(*args, timeout=60)
        for line in out.splitlines():
            m = ROW.search(line)
            if not m or m.group(6) == "NULL":
                continue
            taken = m.group(3)
            seconds = int(taken) / 1000 if taken.isdigit() else (
                int(m.group(4)) if m.group(4).isdigit() else 0)
            found.append(Media(m.group(1), m.group(2), seconds,
                               int(m.group(5)) if m.group(5).isdigit() else 0, m.group(6), kind == "video"))
    found.sort(key=lambda x: x.taken, reverse=True)
    return found


class PhotoWorker(QObject):
    listed = Signal(int, object)        # generation, list[Media]
    thumb = Signal(int, int, str)       # generation, row, thumbnail file
    progress = Signal(str)
    copied = Signal(object, str)        # names copied, message
    open_file = Signal(str)             # opened by the GUI thread

    def __init__(self, serial: str) -> None:
        super().__init__()
        self.serial = serial
        self.generation = 0
        self.cache = os.path.join(QStandardPaths.writableLocation(QStandardPaths.CacheLocation),
                                  "thumbs", re.sub(r"[^A-Za-z0-9]", "_", serial))
        os.makedirs(self.cache, exist_ok=True)
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()
        self.generation += 1

    def load(self, where: str) -> None:
        """List a folder, then fetch thumbnails newest first (cached on disk)."""
        self.generation += 1
        gen = self.generation

        def body() -> None:
            items = list_media(self.serial, where)
            if gen != self.generation:
                return
            self.listed.emit(gen, items)
            for row, item in enumerate(items):
                if gen != self.generation or self._stop.is_set():
                    return
                path = os.path.join(self.cache, f"{'v' if item.video else 'i'}{item.media_id}.jpg")
                if not os.path.exists(path):
                    try:
                        data = subprocess.run(
                            ["adb", "-s", self.serial, "exec-out", "content", "read", "--uri", item.thumb_uri],
                            capture_output=True, timeout=20).stdout
                    except (OSError, subprocess.SubprocessError):
                        continue
                    if not data.startswith(b"\xff\xd8"):      # not a JPEG: no thumbnail
                        continue
                    with open(path, "wb") as f:
                        f.write(data)
                self.thumb.emit(gen, row, path)
        threading.Thread(target=body, daemon=True).start()

    def copy(self, items: list[Media], dest: str) -> None:
        def body() -> None:
            os.makedirs(dest, exist_ok=True)
            done: list[str] = []
            for i, item in enumerate(items, 1):
                if self._stop.is_set():
                    break
                self.progress.emit(f"Copiando {i} de {len(items)}…")
                code, msg = adb("-s", self.serial, "pull", "-a", item.phone_path, dest, timeout=1800)
                if code != 0:
                    self.copied.emit(done, f"Se copiaron {len(done)} de {len(items)}. "
                                           f"Falló «{item.name}»: {msg[-160:]}")
                    return
                done.append(item.name)
            self.copied.emit(done, f"Listo: {len(done)} copiada{'s' if len(done) != 1 else ''} a Imágenes/Celular.")
        threading.Thread(target=body, daemon=True).start()

    def preview(self, item: Media) -> None:
        """Bring one photo or video to the cache and open it with the default viewer."""
        def body() -> None:
            self.progress.emit(f"Abriendo «{item.name}»…")
            target = os.path.join(self.cache, "preview")
            os.makedirs(target, exist_ok=True)
            code, _ = adb("-s", self.serial, "pull", item.phone_path, target, timeout=600)
            if code == 0:
                self.open_file.emit(os.path.join(target, item.name))
                self.progress.emit("")
            else:
                self.progress.emit("No se pudo abrir ese archivo.")
        threading.Thread(target=body, daemon=True).start()


class PhotosDialog(QDialog):
    """See the phone's photos, pick some (or all the new ones) and copy them."""

    def __init__(self, parent: QWidget, device: Device) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Fotos · {device.name}")
        self.resize(1040, 680)
        self.items: list[Media] = []
        self.dest = os.path.join(QStandardPaths.writableLocation(QStandardPaths.PicturesLocation), "Celular")
        self.worker = PhotoWorker(device.serial)
        self.worker.listed.connect(self.on_listed)
        self.worker.thumb.connect(self.on_thumb)
        self.worker.progress.connect(self.on_progress)
        self.worker.copied.connect(self.on_copied)
        self.worker.open_file.connect(lambda path: QDesktopServices.openUrl(QUrl.fromLocalFile(path)))

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(12)

        top = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label(f"Fotos de {device.name}", "cardTitle", wrap=False))
        self.summary = label("Buscando fotos…", css_class="muted", wrap=False)
        titles.addWidget(self.summary)
        top.addLayout(titles, 1)
        self.folder = QComboBox()
        for name, _where in PHOTO_FOLDERS:
            self.folder.addItem(name)
        self.folder.currentIndexChanged.connect(self.reload)
        top.addWidget(self.folder, alignment=Qt.AlignTop)
        root.addLayout(top)

        self.grid = QListWidget()
        self.grid.setViewMode(QListView.IconMode)
        self.grid.setIconSize(QSize(150, 150))
        self.grid.setGridSize(QSize(172, 196))
        self.grid.setResizeMode(QListView.Adjust)
        self.grid.setMovement(QListView.Static)
        self.grid.setUniformItemSizes(True)
        self.grid.setSelectionMode(QAbstractItemView.MultiSelection)   # a click ticks/unticks
        self.grid.itemSelectionChanged.connect(self.update_buttons)
        self.grid.itemDoubleClicked.connect(self.open_item)
        root.addWidget(self.grid, 1)

        root.addWidget(label("Tocá las fotos para elegirlas. Doble clic para verla en grande. "
                             "Se guardan en <b>Imágenes/Celular</b>; las que ya están en la computadora "
                             "aparecen con ✓.", css_class="muted"))
        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        self.copy_selected = button("Pasar las elegidas", self.copy_chosen, "primary")
        self.copy_new = button("Pasar todas las nuevas", self.copy_all_new)
        self.select_all = button("Elegir todas", self.toggle_all)
        bottom.addWidget(self.copy_selected)
        bottom.addWidget(self.copy_new)
        bottom.addWidget(self.select_all)
        self.status = label("", "status", wrap=False)
        bottom.addWidget(self.status, 1)
        bottom.addWidget(button("Abrir la carpeta", self.open_folder))
        bottom.addWidget(button("Cerrar", self.close))
        root.addLayout(bottom)

        self.placeholder = QPixmap(150, 150)
        self.placeholder.fill(QColor(NAVY_MEDIUM))
        self.busy = False
        self.reload()

    # data
    def reload(self) -> None:
        self.grid.clear()
        self.items = []
        self.summary.setText("Buscando fotos…")
        self.update_buttons()
        self.worker.load(PHOTO_FOLDERS[self.folder.currentIndex()][1])

    def on_listed(self, gen: int, items: list) -> None:
        if gen != self.worker.generation:
            return
        self.items = items
        icon = QIcon(self.placeholder)
        for item in items:
            text = ("▶ " if item.video else "") + item.date_text()
            if self.in_pc(item):
                text = "✓ " + text
            self.grid.addItem(QListWidgetItem(icon, text))
        self.update_buttons()

    def on_thumb(self, gen: int, row: int, path: str) -> None:
        if gen == self.worker.generation and row < self.grid.count():
            pix = QPixmap(path)
            if not pix.isNull():
                self.grid.item(row).setIcon(QIcon(pix.scaled(150, 150, Qt.KeepAspectRatioByExpanding,
                                                             Qt.SmoothTransformation).copy(0, 0, 150, 150)))

    def in_pc(self, item: Media) -> bool:
        return os.path.exists(os.path.join(self.dest, item.name))

    def new_items(self) -> list[Media]:
        return [i for i in self.items if not self.in_pc(i)]

    def chosen(self) -> list[Media]:
        rows = sorted(self.grid.row(i) for i in self.grid.selectedItems())
        return [self.items[r] for r in rows if r < len(self.items)]

    # buttons
    def update_buttons(self) -> None:
        total, new, picked = len(self.items), len(self.new_items()), len(self.grid.selectedItems())
        if self.items or self.summary.text() != "Buscando fotos…":
            self.summary.setText(f"{total} en el celular · {new} todavía no están en la computadora")
        self.copy_selected.setText(f"Pasar las elegidas ({picked})" if picked else "Pasar las elegidas")
        self.copy_new.setText(f"Pasar todas las nuevas ({new})")
        self.select_all.setText("Elegir ninguna" if picked and picked == total else "Elegir todas")
        self.copy_selected.setEnabled(bool(picked) and not self.busy)
        self.copy_new.setEnabled(bool(new) and not self.busy)

    def toggle_all(self) -> None:
        if self.grid.selectedItems() and len(self.grid.selectedItems()) == self.grid.count():
            self.grid.clearSelection()
        else:
            self.grid.selectAll()

    def start_copy(self, items: list[Media]) -> None:
        if not items or self.busy:
            return
        self.busy = True
        self.update_buttons()
        self.worker.copy(items, self.dest)

    def copy_chosen(self) -> None:
        self.start_copy(self.chosen())

    def copy_all_new(self) -> None:
        new = self.new_items()
        size = sum(i.size for i in new) / 1_000_000_000
        if QMessageBox.question(self, "Pasar todas las nuevas",
                                f"Se van a copiar {len(new)} fotos y videos ({size:.1f} GB) a "
                                "Imágenes/Celular. ¿Seguimos?") == QMessageBox.Yes:
            self.start_copy(new)

    def on_progress(self, text: str) -> None:
        self.status.setText(text)

    def on_copied(self, names: list, message: str) -> None:
        self.busy = False
        self.status.setText(message)
        done = set(names)
        for row, item in enumerate(self.items):
            if item.name in done and row < self.grid.count():
                w = self.grid.item(row)
                if not w.text().startswith("✓"):
                    w.setText("✓ " + w.text())
        self.grid.clearSelection()
        self.update_buttons()

    def open_item(self, widget: QListWidgetItem) -> None:
        row = self.grid.row(widget)
        widget.setSelected(not widget.isSelected())   # the double click also toggled it
        if row < len(self.items):
            self.worker.preview(self.items[row])

    def open_folder(self) -> None:
        os.makedirs(self.dest, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.dest))

    def closeEvent(self, event) -> None:
        self.worker.stop()
        super().closeEvent(event)


# ----------------------------------------------------------------- iPhone
class IPhonePage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.airplay_name = f"NandiOS ({socket.gethostname()})"
        self.uxplay: QProcess | None = None
        self.ux_output = ""

        grid = QGridLayout(self)
        grid.setContentsMargins(4, 20, 4, 4)
        grid.setSpacing(16)

        screen, s = card()
        s.addWidget(label("Ver la pantalla del iPhone", "cardTitle"))
        s.addWidget(label(
            "La computadora recibe la pantalla del iPhone o iPad por AirPlay, en la misma red Wi-Fi. "
            "Sirve para mostrar fotos, videos o una presentación en grande.", css_class="muted"))
        self.ux_status = label("", "status")
        s.addWidget(self.ux_status)
        s.addStretch(1)
        self.ux_button = button("Empezar a recibir", self.toggle_airplay, "primary")
        s.addWidget(self.ux_button, alignment=Qt.AlignLeft)
        grid.addWidget(screen, 0, 0)

        files, f = card()
        f.addWidget(label("Fotos y archivos", "cardTitle"))
        f.addWidget(label(
            "Conectá el iPhone con el cable, desbloquealo y tocá <b>Confiar</b>. Las fotos están en "
            "la carpeta <i>DCIM</i>: copialas arrastrándolas a tu carpeta Imágenes.", css_class="muted"))
        f.addStretch(1)
        f.addWidget(button("Abrir el iPhone", self.open_files), alignment=Qt.AlignLeft)
        grid.addWidget(files, 0, 1)

        grid.addWidget(label(
            "Apple solo permite manejar el iPhone desde una Mac. Desde NandiOS podés ver su pantalla y "
            "pasar fotos y archivos, pero no tocarlo con el mouse. Las notificaciones y los archivos "
            "por Wi-Fi están en KDE Connect.", css_class="muted"), 1, 0, 1, 2)
        grid.setRowStretch(2, 1)

    def toggle_airplay(self) -> None:
        if self.uxplay:
            self.uxplay.terminate()
            return
        if not shutil.which("uxplay"):
            QMessageBox.information(self, "No disponible", "Falta el paquete uxplay.")
            return
        self.ux_output = ""
        self.uxplay = QProcess(self)
        self.uxplay.setProcessChannelMode(QProcess.MergedChannels)
        self.uxplay.readyRead.connect(self._ux_read)
        self.uxplay.finished.connect(self._ux_finished)
        self.uxplay.start("uxplay", ["-n", self.airplay_name, "-nh"])
        self.ux_button.setText("Dejar de recibir")
        self.ux_status.setText(
            f"Listo. En el iPhone abrí el <b>Centro de control → Duplicar pantalla</b> y elegí "
            f"<b>{self.airplay_name}</b>.")

    def _ux_read(self) -> None:
        self.ux_output = (self.ux_output + bytes(self.uxplay.readAll()).decode(errors="replace"))[-4000:]

    def _ux_finished(self, code: int, status) -> None:
        stopped_by_user = status == QProcess.CrashExit or code in (0, 15, 143)
        self.uxplay.deleteLater()
        self.uxplay = None
        self.ux_button.setText("Empezar a recibir")
        self.ux_status.setText("")
        if not stopped_by_user:
            hint = ("Avahi no está funcionando: reiniciá la computadora y probá de nuevo."
                    if "avahi" in self.ux_output.lower() else self.ux_output.strip()[-500:])
            QMessageBox.warning(self, "No se pudo recibir la pantalla", hint)

    def open_files(self) -> None:
        if shutil.which("dolphin"):
            QProcess.startDetached("dolphin", ["afc:/"])
        else:
            QMessageBox.information(self, "No disponible", "Falta el explorador de archivos Dolphin.")

    def shutdown(self) -> None:
        if self.uxplay:
            self.uxplay.finished.disconnect()
            self.uxplay.terminate()
            self.uxplay.waitForFinished(3000)


# ----------------------------------------------------------------- window
class MiCelular(QWidget):
    def __init__(self, start_worker: bool = True) -> None:
        super().__init__()
        self.setWindowTitle("Mi celular")
        self.setWindowIcon(QIcon.fromTheme("smartphone", QIcon.fromTheme("phone")))
        self.resize(1000, 680)   # fits 1366x768 laptops
        self.setMinimumSize(860, 560)

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 20)
        root.setSpacing(14)

        header = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QIcon.fromTheme("nandios-logo").pixmap(56, 56))
        header.addWidget(logo)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label("Mi celular", "title", wrap=False))
        titles.addWidget(label("Mirá y manejá tu celular desde la computadora.", "subtitle", wrap=False))
        header.addLayout(titles)
        header.addStretch(1)
        root.addLayout(header)

        self.worker = AdbWorker()
        self.android = AndroidPage(self.worker)
        self.iphone = IPhonePage()
        tabs = QTabWidget()
        tabs.addTab(self.android, "Android")
        tabs.addTab(self.iphone, "iPhone")
        root.addWidget(tabs, 1)

        footer = QHBoxLayout()
        footer.addStretch(1)
        footer.addWidget(button("Cerrar", self.close))
        root.addLayout(footer)

        if start_worker:
            self.worker.start()

    def closeEvent(self, event) -> None:
        self.worker.stop()
        self.android.shutdown()
        self.iphone.shutdown()
        super().closeEvent(event)


def find_phone(wait: float = 10) -> Device | None:
    """The connected Android phone, waiting a little for adb to reconnect it
    (used by the panel widget's shortcuts, which skip the main window)."""
    if not shutil.which("adb"):
        return None
    adb("start-server", timeout=30)
    start = time.monotonic()
    tried: set[str] = set()
    while time.monotonic() - start < wait:
        online = [d for d in list_devices() if d.state == "device"]
        if online:
            d = online[0]
            d.name = AdbWorker()._device_name(d.serial)
            return d
        if time.monotonic() - start > 3:      # adb did not reconnect by itself
            for _inst, typ, addr in list_services():
                if typ.startswith("_adb-tls-connect") and addr not in tried:
                    tried.add(addr)
                    adb("connect", addr, timeout=8)
        time.sleep(1)
    return None


def main() -> int:
    """nandi-celular            main window
    nandi-celular --screen   straight to the phone's screen (scrcpy)
    nandi-celular --photos   straight to the photo viewer
    Both shortcuts fall back to the main window when no phone is connected,
    which explains how to connect it."""
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    phone = find_phone() if mode in ("--screen", "--photos") else None
    if mode == "--screen" and phone and shutil.which("scrcpy"):
        os.execvp("scrcpy", ["scrcpy", "-s", phone.serial, "--window-title", f"Mi celular · {phone.name}"])

    app = QApplication(sys.argv)
    app.setApplicationName(APP_ID)
    app.setDesktopFileName(APP_ID)
    families = set(QFontDatabase.families())
    app.setFont(QFont(BODY_FONT if BODY_FONT in families else app.font().family(), 10))
    app.setStyleSheet(STYLE)
    if mode == "--photos" and phone:
        photos = PhotosDialog(None, phone)
        photos.show()
        return app.exec()
    w = MiCelular()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
