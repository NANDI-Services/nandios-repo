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

from PySide6.QtCore import QObject, QProcess, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox,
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


def qr_pixmap(data: str, size: int = 240) -> QPixmap:
    """QR code drawn with Qt (python-qrcode only computes the matrix: no Pillow)."""
    import qrcode
    qr = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(data)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    n = len(matrix)
    pix = QPixmap(size, size)
    pix.fill(QColor(WHITE))
    p = QPainter(pix)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(DEEP_NAVY))
    cell = size / n
    for y, row in enumerate(matrix):
        for x, on in enumerate(row):
            if on:
                p.drawRect(QRectF(x * cell, y * cell, cell + 0.5, cell + 0.5))
    p.end()
    return pix


# -------------------------------------------------------------------- adb
@dataclass
class Device:
    serial: str
    state: str          # device | unauthorized | offline
    name: str = ""
    battery: str = ""

    @property
    def wireless(self) -> bool:
        return "._adb-tls-connect." in self.serial or ":" in self.serial


def adb(*args: str, timeout: int = 10) -> tuple[int, str]:
    try:
        r = subprocess.run(["adb", *args], capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.SubprocessError) as e:
        return 1, str(e)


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


def new_pairing_code() -> tuple[str, str]:
    alphabet = string.ascii_lowercase + string.digits
    name = "nandios-" + "".join(secrets.choice(alphabet) for _ in range(8))
    password = "".join(secrets.choice(alphabet) for _ in range(12))
    return name, password


class AdbWorker(QObject):
    """Polls adb every 2 s in a thread: pairs when our QR is scanned, keeps
    paired phones connected, and reports devices to the window."""
    changed = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.pair_name, self.pair_password = new_pairing_code()
        self.status = ""
        self._stop = threading.Event()
        self._tried: dict[str, float] = {}
        self._names: dict[str, str] = {}
        self._battery: dict[str, tuple[float, str]] = {}

    def start(self) -> None:
        threading.Thread(target=self.run, daemon=True).start()

    def stop(self) -> None:
        self._stop.set()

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
                    if typ.startswith("_adb-tls-connect") and now - self._tried.get(addr, 0) > 30:
                        self._tried[addr] = now
                        adb("connect", addr, timeout=8)
                devices = list_devices()
            for d in devices:
                if d.state == "device":
                    d.name = self._device_name(d.serial)
                    d.battery = self._device_battery(d.serial)
                    self.status = ""
            self.changed.emit({"devices": devices, "status": self.status})
            self._stop.wait(2)

    def _device_name(self, serial: str) -> str:
        if serial not in self._names:
            _, market = adb("-s", serial, "shell", "getprop", "ro.product.marketname")
            _, brand = adb("-s", serial, "shell", "getprop", "ro.product.manufacturer")
            _, model = adb("-s", serial, "shell", "getprop", "ro.product.model")
            name = market.strip() or f"{brand.strip().capitalize()} {model.strip()}".strip()
            self._names[serial] = name or "Tu celular"
        return self._names[serial]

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
    ("Escaneá el código",
     "Dentro de Depuración inalámbrica tocá <b>Vincular dispositivo con código QR</b> y "
     "apuntá la cámara a este código. Necesita Android 11 o posterior."),
]


class AndroidPage(QWidget):
    def __init__(self, worker: AdbWorker) -> None:
        super().__init__()
        self.worker = worker
        self.forced_pairing = False
        self.devices: list[Device] = []
        self.processes: list[QProcess] = []
        self.shown_code = ""

        self.stack = QStackedWidget()
        self.stack.addWidget(self._pair_page())
        self.stack.addWidget(self._connected_page())
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 20, 4, 4)
        lay.addWidget(self.stack)
        worker.changed.connect(self.update_state)
        self.refresh_qr()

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
        self.status = label("Esperando que escanees el código…", "status")
        self.status.setAlignment(Qt.AlignCenter)
        q.addWidget(self.status)
        self.back = button("Volver a mi celular", self.leave_pairing)
        self.back.hide()
        q.addWidget(self.back, alignment=Qt.AlignHCenter)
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
        actions.setSpacing(10)
        actions.addWidget(button("Ver y manejar mi celular", self.open_screen, "big"))
        actions.addWidget(button("Notificaciones, mensajes y archivos", self.open_kdeconnect))
        actions.addStretch(1)
        c.addLayout(actions)
        lay.addWidget(frame)

        tips, t = card()
        t.addWidget(label("Para tener en cuenta", "cardTitle"))
        t.addWidget(label(
            "• Manejalo con el mouse y el teclado como si lo tuvieras en la mano. El sonido del "
            "celular sale por la computadora.<br>"
            "• <b>Ctrl+C</b> y <b>Ctrl+V</b> copian y pegan texto entre la computadora y el celular.<br>"
            "• Arrastrá un archivo a la ventana del celular para copiarlo a <i>Descargas</i>.<br>"
            "• Si ves la pantalla pero no responde a los clics (pasa en Xiaomi), activá "
            "<i>Depuración USB (ajustes de seguridad)</i> en Opciones de desarrollador.",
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
        if online and not self.forced_pairing:
            d = online[0]
            self.device_name.setText(d.name)
            via = "Conectado por Wi-Fi" if d.wireless else "Conectado por cable"
            self.device_info.setText(via + (f" · Batería {d.battery}" if d.battery else ""))
            self.stack.setCurrentIndex(1)
            return
        self.stack.setCurrentIndex(0)
        self.back.setVisible(bool(online))
        if any(d.state == "unauthorized" for d in self.devices):
            text = "Aceptá «Permitir depuración USB» en la pantalla del celular."
        else:
            text = state.get("status") or "Esperando que escanees el código…"
        self.status.setText(text)

    def enter_pairing(self) -> None:
        self.forced_pairing = True
        self.worker.new_code()
        self.refresh_qr()
        self.update_state({"devices": self.devices})

    def leave_pairing(self) -> None:
        self.forced_pairing = False
        self.update_state({"devices": self.devices})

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

    def open_kdeconnect(self) -> None:
        if shutil.which("kdeconnect-app"):
            QProcess.startDetached("kdeconnect-app", [])
        else:
            QMessageBox.information(self, "No disponible", "Falta KDE Connect.")

    def shutdown(self) -> None:
        for p in self.processes:
            p.finished.disconnect()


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
        self.resize(980, 660)
        self.setMinimumSize(820, 580)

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


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_ID)
    app.setDesktopFileName(APP_ID)
    families = set(QFontDatabase.families())
    app.setFont(QFont(BODY_FONT if BODY_FONT in families else app.font().family(), 10))
    app.setStyleSheet(STYLE)
    w = MiCelular()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
