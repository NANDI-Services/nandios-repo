#!/usr/bin/env python3
"""nandi-welcome: NandiOS welcome app.

First steps, a quick guide for people coming from Windows, how to get
(paid) remote support from NANDI Services, and who NANDI is. NANDI brand: Deep Navy #152331,
Navy Lifted #1A2B3C cards, Warm Gold #C18E3A as the only accent, JetBrains
Mono for titles, IBM Plex Sans for text. Voice: sober, technical, direct.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QColor, QDesktopServices, QFont, QFontDatabase, QIcon, QImage, QImageReader, QPainter, QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QMenu, QSystemTrayIcon, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QProgressBar, QPushButton, QScrollArea, QTabWidget, QVBoxLayout,
    QWidget,
)

sys.path.insert(0, "/usr/lib/nandi-welcome")
try:
    from nandi_ajustes import BasicSettings  # noqa: E402
except ImportError:
    BasicSettings = None

APP_ID = "nandi-welcome"
SUPPORT_URL = "https://nandi.com.ar"
AUTOSTART_FILE = Path.home() / ".config" / "autostart" / f"{APP_ID}.desktop"
LIVE_SESSION = Path("/run/archiso").exists()
STATE_FILE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "nandios" / "welcome.json"

DEEP_NAVY, NAVY_LIFTED, NAVY_MEDIUM, NAVY_BORDER = "#152331", "#1A2B3C", "#1E3347", "#2B3B4B"
GOLD, DEEP_GOLD, WHITE, STEEL, SLATE = "#C18E3A", "#9E732E", "#FFFFFF", "#A0AEC0", "#64748B"
TITLE_FONT, BODY_FONT = "JetBrains Mono", "IBM Plex Sans"

STYLE = f"""
QWidget {{ background: {DEEP_NAVY}; color: {WHITE}; font-family: "{BODY_FONT}"; font-size: 14px; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-family: "{TITLE_FONT}"; font-size: 26px; font-weight: 600; letter-spacing: -0.5px; }}
QLabel#subtitle, QLabel[class="muted"] {{ color: {STEEL}; }}
QLabel#cardTitle {{ font-family: "{TITLE_FONT}"; font-size: 16px; font-weight: 600; }}
QLabel#sectionTitle {{ font-family: "{TITLE_FONT}"; font-size: 18px; font-weight: 600; color: {WHITE}; }}
QLabel#banner {{ background: {NAVY_MEDIUM}; border: 1px solid {GOLD}; border-radius: 8px; padding: 12px 16px; }}
QFrame#card {{ background: {NAVY_LIFTED}; border: 1px solid {NAVY_BORDER}; border-radius: 10px; }}
QFrame#card:hover {{ border-color: rgba(193, 142, 58, 0.30); }}
QFrame#supportCard {{ background: {NAVY_LIFTED}; border: 1px solid rgba(193, 142, 58, 0.30); border-radius: 12px; }}
QPushButton {{ background: {NAVY_MEDIUM}; color: {WHITE}; border: 1px solid {NAVY_BORDER};
               border-radius: 6px; padding: 9px 16px; font-weight: 500; }}
QPushButton:hover {{ border-color: {GOLD}; }}
QPushButton:focus {{ border-color: {GOLD}; outline: none; }}
QPushButton#primary {{ background: {GOLD}; color: {DEEP_NAVY}; border: 1px solid {GOLD}; font-weight: 600; }}
QPushButton#primary:hover {{ background: {DEEP_GOLD}; border-color: {DEEP_GOLD}; }}
QTabWidget::pane {{ border: none; border-top: 1px solid {NAVY_BORDER}; }}
QTabBar::tab {{ background: transparent; color: {STEEL}; padding: 10px 18px; margin-right: 4px;
                font-family: "{TITLE_FONT}"; font-size: 13px; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {WHITE}; border-bottom: 2px solid {GOLD}; }}
QTabBar::tab:hover {{ color: {WHITE}; }}
QCheckBox {{ color: {STEEL}; spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {NAVY_BORDER}; border-radius: 3px; background: {NAVY_LIFTED}; }}
QCheckBox::indicator:checked {{ background: {GOLD}; border-color: {GOLD}; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {NAVY_BORDER}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QProgressBar {{ background: {NAVY_MEDIUM}; border: none; border-radius: 4px; min-height: 8px; max-height: 8px; }}
QProgressBar::chunk {{ background: {GOLD}; border-radius: 4px; }}
QProgressBar#bigBar {{ min-height: 12px; max-height: 12px; border-radius: 6px; }}
QProgressBar#bigBar::chunk {{ border-radius: 6px; }}
QPushButton[choice="true"] {{ padding: 10px 14px; }}
QPushButton[choice="true"]:checked {{ border: 2px solid {GOLD}; background: {NAVY_LIFTED}; }}
QLineEdit {{ background: {NAVY_LIFTED}; border: 1px solid {NAVY_BORDER}; border-radius: 6px; padding: 9px 12px; }}
QLineEdit:focus {{ border-color: {GOLD}; }}
QPushButton#ghost {{ background: transparent; border: none; color: {STEEL}; padding: 6px 10px; font-weight: 400; }}
QPushButton#ghost:hover {{ color: {GOLD}; }}
QWidget#plain {{ background: transparent; }}
QFrame#row {{ background: transparent; border: none; border-bottom: 1px solid {NAVY_BORDER}; }}
QFrame#tile {{ background: {NAVY_LIFTED}; border: 2px solid transparent; border-radius: 10px; }}
QFrame#tile:hover {{ border-color: rgba(193, 142, 58, 0.45); }}
QFrame#tile[current="true"] {{ border-color: {GOLD}; }}
"""
OK_GREEN, WARN_AMBER = "#5FB37A", "#E0A23A"


# --------------------------------------------------------------- helpers
def launch(parent: QWidget, *commands: list[str]) -> None:
    """Start the first command whose program is installed."""
    for cmd in commands:
        if shutil.which(cmd[0]):
            QProcess.startDetached(cmd[0], cmd[1:])
            return
    QMessageBox.information(parent, "No disponible",
                            f"No se encontró «{commands[0][0]}». Podés instalarlo desde el Centro de Programas.")


def current_scheme() -> str:
    try:
        out = subprocess.run(["kreadconfig6", "--file", "kdeglobals", "--group", "General", "--key", "ColorScheme"],
                             capture_output=True, text=True, timeout=5).stdout.strip()
        return out or "NandiDark"
    except (OSError, subprocess.SubprocessError):
        return "NandiDark"


def apply_mode(dark: bool) -> None:
    scheme, icons = ("NandiDark", "Papirus-Nandi-Dark") if dark else ("NandiLight", "Papirus-Nandi")
    subprocess.run(["plasma-apply-colorscheme", scheme], capture_output=True)
    changeicons = "/usr/lib/plasma-changeicons"
    if os.access(changeicons, os.X_OK):
        subprocess.run([changeicons, icons], capture_output=True)


def load_state() -> dict:
    """What the person chose in the checklist (skipped steps) and one-time flags."""
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(data: dict) -> None:
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass


def set_skipped(key: str, skipped: bool) -> None:
    st = load_state()
    keys = set(st.get("skipped", []))
    keys.add(key) if skipped else keys.discard(key)
    st["skipped"] = sorted(keys)
    save_state(st)


def autostart_enabled() -> bool:
    """On by default (/etc/xdg/autostart); a user file with Hidden=true turns it off."""
    if not AUTOSTART_FILE.exists():
        return True
    return "Hidden=true" not in AUTOSTART_FILE.read_text(encoding="utf-8", errors="ignore")


def set_autostart(enabled: bool) -> None:
    AUTOSTART_FILE.parent.mkdir(parents=True, exist_ok=True)
    AUTOSTART_FILE.write_text(
        "[Desktop Entry]\nType=Application\nName=Bienvenida a NandiOS\n"
        f"Exec={APP_ID} --autostart\nIcon=nandios-logo\n"
        f"Hidden={'false' if enabled else 'true'}\n", encoding="utf-8")


def label(text: str, name: str = "", css_class: str = "", wrap: bool = True) -> QLabel:
    w = QLabel(text)
    w.setWordWrap(wrap)
    w.setTextFormat(Qt.RichText)
    w.setOpenExternalLinks(True)
    if name:
        w.setObjectName(name)
    if css_class:
        w.setProperty("class", css_class)
    return w


def card(title: str, body: str, buttons: list[QPushButton]) -> QFrame:
    frame = QFrame()
    frame.setObjectName("card")
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(20, 18, 20, 18)
    lay.setSpacing(8)
    lay.addWidget(label(title, "cardTitle"))
    lay.addWidget(label(body, css_class="muted"))
    lay.addStretch(1)
    row = QHBoxLayout()
    row.setSpacing(8)
    for b in buttons:
        row.addWidget(b)
    row.addStretch(1)
    lay.addLayout(row)
    return frame


def button(text: str, on_click, primary: bool = False) -> QPushButton:
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    if primary:
        b.setObjectName("primary")
    b.clicked.connect(on_click)
    return b


def scrollable(inner: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(inner)
    return area


# ---------------------------------------------------------------- pages
class FirstSteps(QWidget):
    def __init__(self) -> None:
        super().__init__()
        inner = QWidget()
        grid = QGridLayout(inner)
        grid.setContentsMargins(4, 20, 16, 4)
        grid.setSpacing(16)
        cards = [
            card("Centro de Programas",
                 "Como en el celular: buscá por nombre o mirá las categorías de la izquierda y tocá Instalar.",
                 [button("Abrir el Centro de Programas", lambda: launch(self, ["nandios-programas"], ["plasma-discover"]), primary=True)]),
            card("Impresoras y escáner",
                 "Agregá una impresora o escaneá documentos. La mayoría se detectan solas por USB o red.",
                 [button("Impresoras", lambda: launch(self, ["systemsettings", "kcm_printer_manager"])),
                  button("Escáner", lambda: launch(self, ["skanpage"]))]),
            card("Mi celular",
                 "Mirá y manejá tu Android desde la computadora, o mostrá la pantalla de tu iPhone.",
                 [button("Abrir Mi celular", lambda: launch(self, ["nandi-celular"], ["kdeconnect-app"]), primary=True)]),
            card("Mis VPN",
                 "Mirá y prendé tus VPN (WireGuard, OpenVPN, Cloudflare WARP). También están junto al reloj.",
                 [button("Abrir Mis VPN", lambda: launch(self, ["nandios-vpn"]))]),
            self.games_card(),
            card("Cámara y micrófono",
                 "Antes de una videollamada (Meet, Zoom, Teams, WhatsApp): fijate que te vean y te escuchen.",
                 [button("Probar cámara y micrófono", lambda: launch(self, ["nandios-camara"]))]),
            card("Seguridad",
                 "Antivirus, firewall y navegación protegida de NANDI, encendidos de fábrica. Mirá cómo está tu PC.",
                 [button("Abrir Seguridad", lambda: launch(self, ["nandios-seguridad"]), primary=True)]),
            card("Actualizaciones",
                 "Se instalan solas, como en Windows. Antes de cada una se guarda una instantánea para volver atrás.",
                 [button("Abrir NandiOS Update", lambda: launch(self, ["nandios-update"]))]),
            card("Copias de seguridad",
                 "Copiá tus documentos y fotos a un disco externo, solo, todos los días.",
                 [button("Configurar copias", lambda: launch(self, ["nandios-backup"]))]),
            card("¿Algo no anda?",
                 "Revisá la computadora y arreglá lo más común con un clic: disco lleno, internet, sonido, impresoras.",
                 [button("Mi PC anda mal", lambda: launch(self, ["nandios-ayuda"]))]),
        ]
        for i, c in enumerate(cards):
            c.setMinimumHeight(150)   # never squeezed: the page scrolls instead
            grid.addWidget(c, i // 2, i % 2)
        grid.setRowStretch(5, 1)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scrollable(inner))


    # Juegos: its buttons follow the PC's state (installed or not) while the
    # window stays open, so installing or uninstalling shows up without
    # reopening the welcome.
    def games_card(self) -> QFrame:
        frame = card("Juegos",
                     "Steam, Heroic, Lutris, drivers y herramientas de juego, instalados y configurados de una vez.",
                     [])
        self.games_row = frame.layout().itemAt(frame.layout().count() - 1).layout()
        self.games_state = None
        self.refresh_games()
        self.games_timer = QTimer(self)
        self.games_timer.timeout.connect(self.refresh_games)
        self.games_timer.start(3000)
        return frame

    def refresh_games(self) -> None:
        state = (shutil.which("steam") is not None, gaming_installed())
        if state == self.games_state:
            return
        self.games_state = state
        while self.games_row.count():
            w = self.games_row.takeAt(0).widget()
            if w:
                w.deleteLater()
        has_steam, has_mode = state
        if has_steam:
            self.games_row.addWidget(button("Abrir Steam", lambda: launch(self, ["steam"]), primary=True))
        else:
            self.games_row.addWidget(button("Preparar la PC para juegos",
                                            lambda: launch(self, ["nandios-juegos"]), primary=True))
        if has_mode:
            self.games_row.addWidget(button("Desinstalar Modo juegos",
                                            lambda: launch(self, ["nandios-juegos", "--remove"])))
        self.games_row.addStretch(1)


def gaming_installed() -> bool:
    """nandios-gaming in pacman's local database (cheap: no pacman call)."""
    try:
        return any(d.startswith("nandios-gaming-") for d in os.listdir("/var/lib/pacman/local"))
    except OSError:
        return False


# ---------------------------------------------------------- quick guide
# Chapters from the simplest to the most technical, grouped in three parts.
# Each one: (icon, title, one-line lead, steps in HTML, button text, command).
# Voice: short sentences, "vos", what to do and what happens; no jargon.
GUIDE = [
    ("Lo básico", "Lo mismo que hacías en Windows, en NandiOS.", [
        ("start-here-kde", "El menú de inicio",
         "Todo empieza en el botón de abajo a la izquierda, o con la tecla <b>Windows</b>.",
         "<ul>"
         "<li>Arriba tenés <b>Fijadas</b>: tus programas de siempre, a un clic.</li>"
         "<li>Escribí para buscar: programas, archivos y ajustes.</li>"
         "<li>A la derecha está <b>tu celular</b>: batería, notificaciones y fotos.</li>"
         "<li>Abajo, <b>Apagar</b> y <b>Reiniciar</b>.</li></ul>",
         "", None),
        ("folder", "Tus archivos",
         "Documentos, Descargas, Imágenes: las mismas carpetas de siempre.",
         "<ul>"
         "<li>Abrí <b>Archivos</b> desde la barra de tareas o con <b>Windows + E</b>.</li>"
         "<li>Un pendrive o un disco aparece solo al enchufarlo, a la izquierda.</li>"
         "<li>Lo que borrás va a la <b>Papelera</b>, en el escritorio: se puede recuperar.</li></ul>",
         "Abrir mis archivos", ["dolphin"]),
        ("input-keyboard", "Atajos de teclado",
         "Los atajos de Windows funcionan igual.",
         "<table cellspacing='6'>"
         + "".join(f"<tr><td><span style='font-family:\"{TITLE_FONT}\"; color:{GOLD}'>{k}</span></td>"
                   f"<td>&nbsp;&nbsp;{w}</td></tr>" for k, w in [
                       ("Windows", "Menú de inicio"),
                       ("Windows + E", "Archivos"),
                       ("Windows + Shift + S", "Recortar una parte de la pantalla"),
                       ("Impr Pant", "Captura de pantalla"),
                       ("Alt + Tab", "Cambiar de ventana"),
                       ("Ctrl + Shift + Esc", "Administrador de tareas"),
                       ("Windows + L", "Bloquear la computadora"),
                   ])
         + "</table>",
         "", None),
        ("system-software-install", "Instalar programas",
         "Como el celular: se instalan desde una tienda, sin bajar instaladores de páginas web.",
         "<ul>"
         "<li>Abrí el <b>Centro de Programas</b>: como Play Store, con categorías a la izquierda (Juegos, Internet, Oficina, "
         "Música y video…) y capturas. Buscá por nombre y tocá <b>Instalar</b>.</li>"
         "<li>En <b>Instalado</b> ves lo que tenés y lo podés quitar. Las actualizaciones las hace solo "
         "NandiOS Update.</li>"
         "<li>¿Te llegó un archivo <b>.exe</b>? Hacele doble clic: NandiOS te dice si ya tenés algo "
         "parecido, si existe para NandiOS o si se puede abrir igual.</li></ul>",
         "Abrir el Centro de Programas", ["nandios-programas"]),
    ]),
    ("Tu día a día", "Trabajo, celular, impresora y juegos.", [
        ("x-office-document", "Word, Excel y PowerPoint",
         "Tus documentos de Office se abren con doble clic, como siempre.",
         "<ul>"
         "<li>Se abren con el <b>paquete de oficina que elegiste al instalar</b>: LibreOffice (Writer, "
         "Calc, Impress) o las apps Craft (WordCraft, GridCraft, DeckCraft).</li>"
         "<li>Abren y guardan archivos de Word (.docx), Excel (.xlsx) y PowerPoint (.pptx).</li>"
         "<li>¿No elegiste ninguno? Instalalo cuando quieras desde el <b>Centro de Programas</b>.</li></ul>",
         "Abrir mi procesador de textos", [["libreoffice", "--writer"], ["wordcraft"], ["nandios-programas"]]),
        ("smartphone", "Mi celular",
         "Mirá y manejá tu Android desde la computadora, como en una Mac con un iPhone.",
         "<ol>"
         "<li>Abrí <b>Mi celular</b> y seguí los pasos: se activa una sola vez.</li>"
         "<li>En el celular, elegí <b>Vincular con código</b> y escribí los 6 números en la PC.</li>"
         "<li>Listo: ves la pantalla del celular, pasás fotos con un clic y te llegan sus "
         "notificaciones.</li></ol>"
         "El celular y la computadora tienen que estar en el <b>mismo Wi-Fi</b>. Si la red no lo "
         "permite (algunas oficinas), funciona también con el cable USB.",
         "Abrir Mi celular", ["nandi-celular"]),
        ("camera-web", "Videollamadas",
         "Meet, Zoom, Teams o WhatsApp: probá la cámara y el micrófono antes de entrar.",
         "<ul>"
         "<li>Abrí <b>Probar cámara y micrófono</b>: ves tu imagen, una barra que se mueve con tu voz y "
         "podés grabarte 5 segundos para escucharte.</li>"
         "<li>Si algo no anda, la misma ventana te dice qué revisar (la tapita de la cámara, el "
         "micrófono silenciado, la salida de sonido).</li>"
         "<li>Las videollamadas en el navegador (Meet, Teams, WhatsApp Web) piden permiso la primera vez: "
         "tocá <b>Permitir</b>.</li></ul>",
         "Probar cámara y micrófono", ["nandios-camara"]),
        ("printer", "Imprimir y escanear",
         "La mayoría de las impresoras se reconocen solas, por USB o por Wi-Fi.",
         "<ul>"
         "<li>Enchufala o conectala a la misma red y probá imprimir.</li>"
         "<li>Si no aparece, tocá <b>Agregar impresora</b>: NandiOS busca el driver por vos.</li>"
         "<li>Para escanear, abrí <b>Escáner</b>.</li></ul>",
         "Impresoras", ["systemsettings", "kcm_printer_manager"]),
        ("input-gaming", "Juegos",
         "Steam, Epic, GOG y juegos de Windows, preparados con un botón.",
         "<ul>"
         "<li>En la Bienvenida, tarjeta <b>Juegos</b> → <b>Preparar la PC para juegos</b>.</li>"
         "<li>Se instala todo y se elige el driver de video justo para tu PC.</li>"
         "<li>Si no lo usás, se desinstala desde el mismo lugar.</li></ul>",
         "Modo juegos", ["nandios-juegos"]),
    ]),
    ("Para cuidar la PC", "Tu computadora se cuida sola. Acá ves cómo, y qué hacer si algo falla.", [
        ("system-software-update", "Actualizaciones",
         "Se instalan solas, como en Windows Update, sin interrumpirte.",
         "<ul>"
         "<li>Dos veces por día, si la computadora está enchufada.</li>"
         "<li>Llegan de dos lados: las <b>de NandiOS</b> (nuestras mejoras) y las <b>del sistema</b> "
         "(Arch Linux, la base de NandiOS: seguridad, drivers, escritorio).</li>"
         "<li>Antes de cada una se guarda una <b>instantánea</b>. Si después algo no anda, en "
         "<b>NandiOS Update</b> tocás <b>Deshacer</b> y vuelve todo como estaba.</li></ul>",
         "Abrir NandiOS Update", ["nandios-update"]),
        ("security-high", "Seguridad",
         "Antivirus, firewall y navegación protegida, encendidos desde el primer día.",
         "<ul>"
         "<li>El <b>antivirus</b> revisa lo que bajás y los pendrives que enchufás. Si encuentra algo, lo pasa "
         "a la cuarentena y te avisa: ya no puede hacer daño.</li>"
         "<li>El <b>firewall</b> te hace invisible en redes públicas (bares, aeropuertos) y en casa deja pasar "
         "solo a tu impresora y tu celular.</li>"
         "<li>La <b>navegación protegida</b> no deja abrir páginas de estafas ni de virus, en ningún navegador.</li>"
         "<li>En <b>Seguridad de NandiOS</b> ves todo con tildes verdes, como en Windows.</li></ul>",
         "Abrir Seguridad", ["nandios-seguridad"]),
        ("document-save", "Copias de seguridad",
         "Tus fotos y documentos, copiados solos a un disco externo.",
         "<ol>"
         "<li>Enchufá un pendrive o disco externo.</li>"
         "<li>Cuando pregunte, tocá <b>Usar para copias</b>.</li>"
         "<li>Desde ahí se copia todos los días lo que cambió. Cada copia queda en una carpeta con "
         "su fecha, fácil de abrir.</li></ol>",
         "Configurar copias", ["nandios-backup"]),
        ("help-browser", "¿Algo no anda?",
         "Sin internet, sin sonido, disco lleno, la impresora no imprime: empezá por acá.",
         "<ul>"
         "<li><b>Mi PC anda mal</b> revisa la computadora en segundos y te muestra qué está bien y "
         "qué no.</li>"
         "<li><b>Arreglar todo</b> soluciona lo más común con un clic.</li>"
         "<li>Si sigue sin andar, genera un <b>informe para el soporte técnico NANDI</b> y te "
         "conecta con un técnico.</li></ul>",
         "Mi PC anda mal", ["nandios-ayuda"]),
        ("edit-undo", "Si la computadora no arranca bien",
         "El último recurso, para cuando ni siquiera llega al escritorio.",
         "<ol>"
         "<li>Reiniciá la computadora.</li>"
         "<li>En el menú negro del principio elegí <b>NandiOS snapshots</b>.</li>"
         "<li>Elegí la fecha anterior al problema: arranca como estaba ese día.</li></ol>"
         "Tus archivos personales no se tocan. Para dejarlo así de forma permanente, pedí "
         "asistencia técnica.",
         "", None),
    ]),
]

CHAPTER_STYLE = f"""
QFrame#chapter {{ background: {NAVY_LIFTED}; border: 1px solid {NAVY_BORDER}; border-radius: 12px; }}
QFrame#chapter:hover {{ border-color: rgba(193, 142, 58, 0.35); }}
QFrame#chapter[open="true"] {{ border-color: rgba(193, 142, 58, 0.55); }}
QLabel#chapterNumber {{ background: {GOLD}; color: {DEEP_NAVY}; border-radius: 15px;
                       font-family: "{TITLE_FONT}"; font-weight: 700; font-size: 14px; }}
QWidget#chapterBody {{ background: transparent; }}
QLabel#partTitle {{ font-family: "{TITLE_FONT}"; font-size: 20px; font-weight: 600; color: {WHITE}; }}
QLabel#guideHero {{ background: {NAVY_MEDIUM}; border: 1px solid rgba(193, 142, 58, 0.30);
                    border-radius: 12px; padding: 18px 22px; }}
"""


class Chapter(QFrame):
    """A guide chapter: the header is always visible, a click opens the rest."""

    def __init__(self, number: int, icon: str, title: str, lead: str, body: str,
                 action: str, command: list[str] | None, parent_page: QWidget) -> None:
        super().__init__()
        self.setObjectName("chapter")
        self.setCursor(Qt.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(8)

        head = QHBoxLayout()
        head.setSpacing(14)
        num = QLabel(str(number))
        num.setObjectName("chapterNumber")
        num.setAlignment(Qt.AlignCenter)
        num.setFixedSize(30, 30)
        head.addWidget(num, alignment=Qt.AlignTop)
        ico = QLabel()
        ico.setPixmap(QIcon.fromTheme(icon, QIcon.fromTheme("help-about")).pixmap(32, 32))
        head.addWidget(ico, alignment=Qt.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addWidget(label(title, "cardTitle"))
        texts.addWidget(label(lead, css_class="muted"))
        head.addLayout(texts, 1)
        self.arrow = QLabel()
        head.addWidget(self.arrow, alignment=Qt.AlignTop)
        lay.addLayout(head)

        self.body = QWidget()
        self.body.setObjectName("chapterBody")   # transparent via CHAPTER_STYLE, not its children
        b = QVBoxLayout(self.body)
        b.setContentsMargins(44 + 32, 2, 0, 2)
        b.setSpacing(10)
        b.addWidget(label(body))
        if command:
            row = QHBoxLayout()
            # a command, or several (the first one installed is opened)
            cmds = command if isinstance(command[0], list) else [command]
            row.addWidget(button(action, lambda: launch(parent_page, *cmds), primary=True))
            row.addStretch(1)
            b.addLayout(row)
        lay.addWidget(self.body)
        self.set_open(False)

    def set_open(self, opened: bool) -> None:
        self.body.setVisible(opened)
        self.arrow.setText(f"<span style='color:{GOLD}; font-size:18px'>{'▾' if opened else '▸'}</span>")
        self.setProperty("open", "true" if opened else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.set_open(not self.body.isVisible())
        super().mousePressEvent(event)


class QuickGuide(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setStyleSheet(CHAPTER_STYLE)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(4, 20, 16, 16)
        lay.setSpacing(10)

        hero = label(
            f"<span style='font-family:\"{TITLE_FONT}\"; font-size:18px; font-weight:600'>"
            "Diez minutos para sentirte en casa</span><br>"
            f"<span style='color:{STEEL}'>Empezamos por lo que ya conocés de Windows y terminamos "
            "en cómo se cuida sola la computadora. Tocá cada tema para abrirlo; no hace falta leer "
            "todo de una.</span>", "guideHero")
        lay.addWidget(hero)

        number = 0
        self.chapters: list[Chapter] = []
        for part, subtitle, chapters in GUIDE:
            lay.addSpacing(12)
            lay.addWidget(label(part, "partTitle"))
            lay.addWidget(label(subtitle, css_class="muted"))
            for icon, title, lead, body, action, command in chapters:
                number += 1
                ch = Chapter(number, icon, title, lead, body, action, command, self)
                self.chapters.append(ch)
                lay.addWidget(ch)
        self.chapters[0].set_open(True)   # the first one, open: shows how it works
        lay.addSpacing(8)
        lay.addWidget(label(
            "¿Te quedó alguna duda? En la pestaña <b>Soporte técnico</b> te atiende una persona de "
            "NANDI.", css_class="muted"))
        lay.addStretch(1)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scrollable(inner))


class Support(QWidget):
    def __init__(self) -> None:
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 20, 4, 4)

        frame = QFrame()
        frame.setObjectName("supportCard")
        c = QVBoxLayout(frame)
        c.setContentsMargins(28, 24, 28, 24)
        c.setSpacing(12)
        c.addWidget(label("Soporte técnico NANDI", "sectionTitle"))
        c.addWidget(label(
            "NandiOS es gratuito. La <b>asistencia técnica remota es un servicio arancelado</b> de "
            "NANDI Services y no está incluida con el sistema."))
        c.addWidget(label(
            "Cómo funciona:<br>"
            "1. Solicitá la asistencia en nandi.com.ar y coordiná día y horario.<br>"
            "2. A la hora acordada, tocá <b>Abrir RustDesk</b> y pasale al técnico el <b>ID</b> y la "
            "<b>contraseña de un solo uso</b> que aparecen.<br>"
            "3. Cuando se conecte, aparece una ventana: <b>Se ha solicitado compartir la pantalla</b>. "
            "Tildá la <b>primera opción</b>, la que muestra tu escritorio en miniatura, y tocá "
            "<b>Compartir</b>. No elijas <i>pantalla virtual</i>: el técnico vería solo el fondo.<br>"
            "4. Al terminar, cerrá RustDesk: desde ese momento nadie puede volver a conectarse.<br><br>"
            "Si RustDesk muestra un aviso sobre <i>Wayland</i>, ignoralo: es técnico y no cambia nada "
            "para vos.",
            css_class="muted"))
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(button("Solicitar asistencia en nandi.com.ar",
                             lambda: QDesktopServices.openUrl(QUrl(SUPPORT_URL)), primary=True))
        row.addWidget(button("Abrir RustDesk", lambda: launch(self, ["nandios-soporte"], ["rustdesk"])))
        row.addStretch(1)
        c.addSpacing(6)
        c.addLayout(row)
        c.addWidget(label("Abrí RustDesk solo cuando ya coordinaste con un técnico de NANDI.", css_class="muted"))

        lay.addWidget(frame)
        lay.addStretch(1)


# ----------------------------------------------------------- about NANDI
# From nandi.com.ar (home, /sobre-nosotros, /corporativo/servicios), read
# 2026-12-04. Only what the site says: no founding year or address is given.
ABOUT_URL = "https://nandi.com.ar/sobre-nosotros"
# Straight to the chat in WhatsApp Web: wa.me shows a landing page that offers
# "Abrir app" / "WhatsApp Web" and loses the chat on the way (seen 2026-12-04).
WHATSAPP_URL = ("https://web.whatsapp.com/send?phone=5491128289444"
                "&text=Hola%20NANDI%2C%20les%20escribo%20desde%20NandiOS.")
WHATSAPP_WEBAPP = Path("/usr/share/applications/nandios-webapp-whatsapp.desktop")
LINKEDIN_URL = "https://www.linkedin.com/company/nandi-services/"


def open_whatsapp() -> None:
    """Open NANDI's chat in the WhatsApp web app if it was installed (its own
    profile: already signed in, the chat opens at once), else in the browser."""
    if WHATSAPP_WEBAPP.exists() and shutil.which("nandios-webapp"):
        QProcess.startDetached("nandios-webapp", ["whatsapp", WHATSAPP_URL])
    else:
        QDesktopServices.openUrl(QUrl(WHATSAPP_URL))


ABOUT_SERVICES = [
    ("Para tu casa",
     "Reparación de PC e impresoras (con presupuesto sin cargo), redes Wi-Fi, cámaras y alarmas, "
     "copias de seguridad, migración y recuperación de datos."),
    ("Para empresas",
     "Ciberseguridad (pentesting, hardening y monitoreo 24/7), soporte técnico e infraestructura, "
     "desarrollo de software, sitios web y automatizaciones."),
]

ABOUT_PILLARS = [
    ("Enfoque en producción", "Tecnología que funciona en el uso real, no solo en una presentación."),
    ("Seguridad integrada", "La seguridad viene incluida desde el principio, no se agrega después."),
    ("Soporte con criterio técnico", "Te atienden los mismos técnicos que arman las soluciones."),
    ("Soluciones a medida", "Adaptadas a cada cliente, sin plantillas."),
]


class About(QWidget):
    def __init__(self) -> None:
        super().__init__()
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(4, 20, 16, 16)
        lay.setSpacing(14)

        intro = QFrame()
        intro.setObjectName("supportCard")
        c = QVBoxLayout(intro)
        c.setContentsMargins(28, 24, 28, 24)
        c.setSpacing(10)
        c.addWidget(label("Quiénes somos", "sectionTitle"))
        c.addWidget(label(
            "<b>NANDI Services</b> es una empresa argentina de ciberseguridad, infraestructura y "
            "soluciones IT, para empresas y hogares. Los mismos técnicos trabajan para tu empresa o "
            "tu casa, con presupuesto por escrito y respuesta en menos de 24 horas."))
        c.addWidget(label(
            "NANDI fue fundada por tres padres de familia que estamos dando nuestro mejor esfuerzo "
            "para dejarles a nuestros hijos un poco más de lo que nuestros padres nos dejaron, porque "
            "es la única forma que conocemos de progresar."))
        c.addWidget(label(
            "<b>NandiOS</b> es nuestra distribución de Linux, basada en Arch Linux y KDE Plasma: "
            "gratuita, pensada para quien viene de Windows, y con la seguridad que aplicamos a diario "
            "en nuestro trabajo, encendida desde el primer día.", css_class="muted"))
        c.addWidget(label(
            "NandiOS reúne programas de miles de personas y proyectos, cada uno con su licencia "
            "(Linux, KDE, Calamares, ClamAV y muchos más). Es una beta y se entrega sin garantías: "
            "tené siempre una copia de tus archivos.", css_class="muted"))
        c.addWidget(button("Privacidad, licencias y garantía", lambda: QDesktopServices.openUrl(QUrl(
            "https://github.com/NANDI-Services/nandios-repo/blob/main/PRIVACIDAD.md"))))
        c.addWidget(label(
            f"<span style='color:{GOLD}'>Nuestra misión:</span> proteger y potenciar los activos "
            "digitales de nuestros clientes con soluciones confiables en ciberseguridad y tecnología.",
            css_class="muted"))
        lay.addWidget(intro)

        grid = QGridLayout()
        grid.setSpacing(16)
        for i, (title, body) in enumerate(ABOUT_SERVICES):
            grid.addWidget(card(title, body, []), 0, i)
        lay.addLayout(grid)

        lay.addWidget(label("Cómo trabajamos", "sectionTitle"))
        pillars = QGridLayout()
        pillars.setSpacing(16)
        for i, (title, body) in enumerate(ABOUT_PILLARS):
            pillars.addWidget(card(title, body, []), i // 2, i % 2)
        lay.addLayout(pillars)

        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(button("Conocenos en nandi.com.ar",
                             lambda: QDesktopServices.openUrl(QUrl(ABOUT_URL)), primary=True))
        row.addWidget(button("Escribinos por WhatsApp",
                             open_whatsapp))
        row.addWidget(button("LinkedIn", lambda: QDesktopServices.openUrl(QUrl(LINKEDIN_URL))))
        row.addStretch(1)
        lay.addSpacing(4)
        lay.addLayout(row)
        lay.addStretch(1)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scrollable(inner))


# ----------------------------------------------------- personalizá tu PC
# Everything a new PC needs in one place: the apps chosen in the installer
# arriving (with a bar each), a checklist that ticks itself, Wi-Fi, size,
# light/dark and wallpapers. See docs/16-bienvenida.md.
FIRSTBOOT_STATUS = Path("/run/nandios/firstboot-apps.json")
FIRSTBOOT_LISTS = [Path("/var/lib/nandios/firstboot-packages"), Path("/var/lib/nandios/firstboot-flatpaks")]
FIRSTBOOT_NAMES = Path("/var/lib/nandios/firstboot-apps.json")
UPDATE_STATE = Path("/var/lib/nandios-update/state")
BACKUP_CONF = Path.home() / ".config" / "nandios-backup.conf"
KDECONNECT_TRUSTED = Path.home() / ".config" / "kdeconnect" / "trusted_devices"
THUMBS = Path.home() / ".cache" / APP_ID / "thumbs"
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}


def run_quiet(cmd: list[str], timeout: int = 10) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout
    except (OSError, subprocess.SubprocessError):
        return 1, ""


def in_background(fn, done: Signal) -> None:
    """Run fn() in a thread; done.emit(result) back on the window's thread."""
    threading.Thread(target=lambda: done.emit(fn()), daemon=True).start()


class Relay(QObject):
    """Signals from worker threads (only the window's thread touches widgets)."""
    result = Signal(object)


def section(title: str, subtitle: str = "") -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 14, 0, 2)
    lay.setSpacing(2)
    lay.addWidget(label(title, "partTitle"))
    if subtitle:
        lay.addWidget(label(subtitle, css_class="muted"))
    return w


def panel() -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("card")
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(20, 16, 20, 16)
    lay.setSpacing(10)
    return frame, lay


def bar(big: bool = False) -> QProgressBar:
    b = QProgressBar()
    b.setRange(0, 1000)
    b.setTextVisible(False)
    if big:
        b.setObjectName("bigBar")
    return b


# --- the apps chosen in the installer -----------------------------------
def apps_pending() -> bool:
    return any(p.exists() and p.stat().st_size > 0 for p in FIRSTBOOT_LISTS)


def apps_status() -> dict | None:
    """What nandios-firstboot-apps reports; before it starts, the chosen
    apps as "waiting" (it may be waiting for the network to come up)."""
    try:
        return json.loads(FIRSTBOOT_STATUS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    if not apps_pending():
        return None
    try:
        names = [a["name"] for a in json.loads(FIRSTBOOT_NAMES.read_text(encoding="utf-8"))]
    except (OSError, ValueError, KeyError, TypeError):
        names = []
    return {"state": "starting", "message": "Preparando la descarga de tus apps…",
            "rows": [{"name": n, "state": "pending", "progress": 0, "detail": "En espera"} for n in names]}


class AppsProgress(QFrame):
    """One bar per app chosen in the installer, plus the total."""

    def __init__(self, on_wifi=None) -> None:
        super().__init__()
        self.setObjectName("supportCard")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(10)
        self.title = label("", "sectionTitle")
        lay.addWidget(self.title)
        self.message = label("", css_class="muted")
        lay.addWidget(self.message)
        self.total = bar(big=True)
        lay.addWidget(self.total)
        self.rows_box = QVBoxLayout()
        self.rows_box.setSpacing(2)
        lay.addLayout(self.rows_box)
        self.wifi_button = button("Conectar a Wi-Fi", on_wifi or (lambda: None), primary=True)
        row = QHBoxLayout()
        row.addWidget(self.wifi_button)
        row.addStretch(1)
        lay.addLayout(row)
        self.rows: list[tuple[QLabel, QLabel, QProgressBar]] = []
        self.names: list[str] = []
        self.state = None
        self.refresh()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(700)

    def working(self) -> bool:
        return self.state not in (None, "done")

    def refresh(self) -> None:
        st = apps_status()
        self.setVisible(st is not None)
        if st is None:
            self.state = None
            return
        self.state = st.get("state")
        rows = st.get("rows", [])
        names = [r.get("name", "") for r in rows]
        if names != self.names:
            self.rebuild(names)
        done = sum(1 for r in rows if r.get("state") == "done")
        overall = sum(float(r.get("progress", 0)) for r in rows) / max(len(rows), 1)
        if self.state == "done":
            self.title.setText(f"<span style='color:{OK_GREEN}'>✔</span> Tus apps están listas")
        else:
            self.title.setText(f"Instalando tus apps: {done} de {len(rows)}")
        self.message.setText(st.get("message", ""))
        self.total.setValue(int(1000 * (1.0 if self.state == "done" else overall)))
        self.wifi_button.setVisible(self.state == "waiting")
        for (name_l, detail_l, b), r in zip(self.rows, rows):
            s = r.get("state")
            b.setValue(int(1000 * float(r.get("progress", 0))))
            color = OK_GREEN if s == "done" else WARN_AMBER if s == "failed" else GOLD if s == "working" else STEEL
            mark = "✔ " if s == "done" else ""
            detail_l.setText(f"<span style='color:{color}'>{mark}{r.get('detail', '')}</span>")

    def rebuild(self, names: list[str]) -> None:
        while self.rows_box.count():
            w = self.rows_box.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.rows = []
        for n in names:
            w = QWidget()
            w.setObjectName("plain")
            g = QGridLayout(w)
            g.setContentsMargins(0, 6, 0, 6)
            g.setHorizontalSpacing(12)
            g.setVerticalSpacing(4)
            name_l = label(f"<b>{n}</b>", wrap=False)
            detail_l = label("", wrap=False)
            detail_l.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            b = bar()
            g.addWidget(name_l, 0, 0)
            g.addWidget(detail_l, 0, 1)
            g.addWidget(b, 1, 0, 1, 2)
            self.rows_box.addWidget(w)
            self.rows.append((name_l, detail_l, b))
        self.names = names


# --- "Tu PC está lista" --------------------------------------------------
def pc_checks() -> dict[str, bool]:
    code, out = run_quiet(["nmcli", "-t", "-g", "CONNECTIVITY", "general"])
    internet = code == 0 and out.strip() == "full"
    try:
        phone = KDECONNECT_TRUSTED.exists() and "[" in KDECONNECT_TRUSTED.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        phone = False
    try:
        backup = bool(re.search(r"^uuid=\S", BACKUP_CONF.read_text(encoding="utf-8"), re.M))
    except OSError:
        backup = False
    code, out = run_quiet(["lpstat", "-v"])
    printer = code == 0 and bool(out.strip())
    try:
        updates = bool(re.search(r"^result=(ok|uptodate)$", UPDATE_STATE.read_text(encoding="utf-8"), re.M))
    except OSError:
        updates = False
    return {"internet": internet, "apps": not apps_pending(), "phone": phone,
            "backup": backup, "printer": printer, "updates": updates}


class Checklist(QFrame):
    """Ticks itself as each thing gets done; a button next to what is missing.
    Every step can be skipped (it counts as done, with «Deshacer»). When all are
    done or skipped it folds into one line and the Bienvenida stops opening by
    itself: the everyday things live in the Centro de control."""

    def __init__(self, page: QWidget, on_wifi) -> None:
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(8)
        head = QHBoxLayout()
        self.title = label("Tu PC está lista", "cardTitle")
        head.addWidget(self.title)
        head.addStretch(1)
        self.count = label("", css_class="muted", wrap=False)
        head.addWidget(self.count)
        self.fold = button("Ver pasos", self.toggle_fold)
        self.fold.setObjectName("ghost")
        self.fold.hide()
        head.addWidget(self.fold)
        lay.addLayout(head)
        self.note = label("", css_class="muted")
        self.note.hide()
        lay.addWidget(self.note)
        self.body = QWidget()
        self.body.setObjectName("plain")
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(8)
        lay.addWidget(self.body)
        self.total = bar()
        body.addWidget(self.total)
        body.addSpacing(4)
        items = [
            ("internet", "Conectada a internet", "Para descargar tus apps y las actualizaciones.",
             "Conectar a Wi-Fi", on_wifi),
            ("apps", "Tus apps instaladas", "Las que elegiste al instalar se están descargando.", "", None),
            ("updates", "Actualizaciones al día", "Se instalan solas; podés buscarlas ahora.",
             "Abrir NandiOS Update", lambda: launch(page, ["nandios-update"])),
            ("phone", "Celular vinculado", "Mirá tus fotos y notificaciones en la PC.",
             "Vincular mi celular", lambda: launch(page, ["nandi-celular"], ["kdeconnect-app"])),
            ("backup", "Copias de seguridad", "Tus documentos y fotos, copiados solos a un disco externo.",
             "Configurar copias", lambda: launch(page, ["nandios-backup"])),
            ("printer", "Impresora (si tenés una)", "La mayoría se reconoce sola por USB o Wi-Fi.",
             "Agregar impresora", lambda: launch(page, ["systemsettings", "kcm_printer_manager"])),
        ]
        self.items = {}
        self.unfolded = False
        self.last: dict = {}
        for key, title, todo, action, fn in items:
            row = QHBoxLayout()
            row.setSpacing(12)
            mark = QLabel()
            mark.setFixedWidth(26)
            texts = QVBoxLayout()
            texts.setSpacing(0)
            texts.addWidget(label(f"<b>{title}</b>", wrap=False))
            hint = label(todo, css_class="muted")
            texts.addWidget(hint)
            row.addWidget(mark, alignment=Qt.AlignTop)
            row.addLayout(texts, 1)
            b = button(action, fn) if action else None
            if b:
                row.addWidget(b, alignment=Qt.AlignVCenter)
            skip = undo = None
            if key != "apps":                       # the apps arrive by themselves: nothing to skip
                skip = button("Saltear", lambda _=False, k=key: self.skip(k, True))
                skip.setObjectName("ghost")
                undo = button("Salteado · Deshacer", lambda _=False, k=key: self.skip(k, False))
                undo.setObjectName("ghost")
                undo.hide()
                row.addWidget(skip, alignment=Qt.AlignVCenter)
                row.addWidget(undo, alignment=Qt.AlignVCenter)
            body.addLayout(row)
            self.items[key] = (mark, hint, b, skip, undo)
        self.relay = Relay()
        self.relay.result.connect(self.show_checks)
        self.check()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.timer.start(5000)

    def check(self) -> None:
        in_background(pc_checks, self.relay.result)

    def skip(self, key: str, skipped: bool) -> None:
        set_skipped(key, skipped)
        self.show_checks(self.last)

    def toggle_fold(self) -> None:
        self.unfolded = not self.unfolded
        self.show_checks(self.last)

    def show_checks(self, res: dict) -> None:
        self.last = res
        skipped = set(load_state().get("skipped", []))
        done = 0
        for key, (mark, hint, b, skip, undo) in self.items.items():
            ok = res.get(key, False)
            sk = key in skipped and not ok
            done += ok or sk
            mark.setText(f"<span style='color:{OK_GREEN}; font-size:18px'>✔</span>" if ok
                         else f"<span style='color:{STEEL}; font-size:18px'>–</span>" if sk
                         else f"<span style='color:{STEEL}; font-size:18px'>○</span>")
            hint.setVisible(not ok and not sk)
            if b:
                b.setVisible(not ok and not sk)
            if skip:
                skip.setVisible(not ok and not sk)
                undo.setVisible(sk)
        total = len(self.items)
        complete = bool(res) and done == total
        self.count.setText("" if complete else f"{done} de {total} listos")
        self.total.setValue(int(1000 * done / total))
        self.title.setText("✔ Tu PC está lista" if complete else "Tu PC está lista")
        self.fold.setVisible(complete)
        self.fold.setText("Ocultar pasos" if self.unfolded else "Ver pasos")
        self.body.setVisible(not complete or self.unfolded)
        self.total.setVisible(not complete)
        if complete and not LIVE_SESSION:
            st = load_state()
            if not st.get("autostart_off"):          # one time: the Bienvenida stops opening by itself
                set_autostart(False)
                st["autostart_off"] = True
                save_state(st)
            self.note.setText("Listo. Esta ventana ya no se abre sola al encender. Lo de todos los días "
                              "(celular, seguridad, impresoras, copias) está en el <b>Centro de control</b>.")
            self.note.show()
        else:
            self.note.hide()


def checklist_complete() -> bool:
    """Everything ticked or skipped (used to not open the Bienvenida at login anymore)."""
    res = pc_checks()
    skipped = set(load_state().get("skipped", []))
    return all(ok or k in skipped for k, ok in res.items())


# --- Wi-Fi --------------------------------------------------------------
def split_nmcli(line: str) -> list[str]:
    """nmcli -t fields: ':' separated, '\\:' inside a value."""
    return [p.replace("\\:", ":") for p in re.split(r"(?<!\\):", line)]


def wifi_scan(rescan: bool) -> dict:
    code, out = run_quiet(["nmcli", "-t", "-f", "TYPE,STATE,CONNECTION", "device"])
    devs = [split_nmcli(l) for l in out.splitlines() if l]
    wired = any(d[0] == "ethernet" and d[1] == "connected" for d in devs if len(d) >= 2)
    has_wifi = any(d[0] == "wifi" for d in devs)
    _, radio = run_quiet(["nmcli", "radio", "wifi"])
    nets: dict[str, dict] = {}
    if has_wifi and radio.strip() == "enabled":
        _, out = run_quiet(["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list",
                            "--rescan", "yes" if rescan else "auto"], timeout=25)
        for line in out.splitlines():
            f = split_nmcli(line)
            if len(f) < 4 or not f[1]:
                continue
            n = {"ssid": f[1], "inuse": f[0] == "*", "signal": int(f[2] or 0), "secure": f[3] not in ("", "--")}
            old = nets.get(n["ssid"])
            if not old or n["inuse"] or (n["signal"] > old["signal"] and not old["inuse"]):
                nets[n["ssid"]] = n
    _, saved = run_quiet(["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show"])
    known = {split_nmcli(l)[0] for l in saved.splitlines() if "wireless" in l}
    ordered = sorted(nets.values(), key=lambda n: (not n["inuse"], -n["signal"]))
    return {"wired": wired, "has_wifi": has_wifi, "radio": radio.strip() == "enabled",
            "nets": ordered[:12], "known": known}


class PasswordDialog(QDialog):
    def __init__(self, parent: QWidget, ssid: str) -> None:
        super().__init__(parent)
        self.setWindowTitle("Conectar a Wi-Fi")
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(10)
        lay.addWidget(label(f"Contraseña de «{ssid}»", "cardTitle"))
        lay.addWidget(label("Suele estar en una etiqueta abajo o atrás del módem.", css_class="muted"))
        self.edit = QLineEdit()
        self.edit.setEchoMode(QLineEdit.Password)
        lay.addWidget(self.edit)
        show = QCheckBox("Mostrar la contraseña")
        show.toggled.connect(lambda on: self.edit.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password))
        lay.addWidget(show)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(button("Cancelar", self.reject))
        ok = button("Conectar", self.accept, primary=True)
        row.addWidget(ok)
        lay.addLayout(row)
        self.edit.returnPressed.connect(self.accept)

    def password(self) -> str:
        return self.edit.text()


def signal_bars(signal: int) -> str:
    n = 1 + (signal >= 30) + (signal >= 55) + (signal >= 75)
    return "".join(f"<span style='color:{GOLD if i < n else NAVY_BORDER}'>{c}</span>"
                   for i, c in enumerate("▂▄▆█"))


class WifiPanel(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(8)
        head = QHBoxLayout()
        head.addWidget(label("Internet y Wi-Fi", "cardTitle"))
        head.addStretch(1)
        self.rescan_button = button("Buscar redes", lambda: self.scan(True))
        head.addWidget(self.rescan_button)
        head.addWidget(button("Más opciones", lambda: launch(self, ["systemsettings", "kcm_networkmanagement"])))
        lay.addLayout(head)
        self.status = label("Buscando redes…", css_class="muted")
        lay.addWidget(self.status)
        self.radio_button = button("Encender el Wi-Fi", self.radio_on, primary=True)
        self.radio_button.hide()
        lay.addWidget(self.radio_button, alignment=Qt.AlignLeft)
        self.list_box = QVBoxLayout()
        self.list_box.setSpacing(0)
        lay.addLayout(self.list_box)
        self.relay = Relay()
        self.relay.result.connect(self.show_scan)
        self.busy = False
        self.connecting = ""
        self.proc: QProcess | None = None
        self.scan(False)
        self.timer = QTimer(self)
        self.timer.timeout.connect(lambda: self.scan(False))
        self.timer.start(15000)

    def scan(self, rescan: bool) -> None:
        if self.busy:
            return
        self.busy = True
        if rescan:
            self.status.setText("Buscando redes…")
        in_background(lambda: wifi_scan(rescan), self.relay.result)

    def radio_on(self) -> None:
        QProcess.execute("nmcli", ["radio", "wifi", "on"])
        QTimer.singleShot(3000, lambda: self.scan(True))

    def show_scan(self, res: dict) -> None:
        self.busy = False
        current = next((n["ssid"] for n in res["nets"] if n["inuse"]), "")
        if self.connecting:
            pass
        elif current:
            self.status.setText(f"<span style='color:{OK_GREEN}'>✔</span> Conectada a <b>{current}</b>.")
        elif res["wired"]:
            self.status.setText(f"<span style='color:{OK_GREEN}'>✔</span> Conectada por cable de red.")
        elif not res["has_wifi"]:
            self.status.setText("Esta PC no tiene Wi-Fi. Conectá el cable de red del módem a la PC.")
        elif not res["radio"]:
            self.status.setText("El Wi-Fi está apagado.")
        else:
            self.status.setText("Elegí tu red y tocá Conectar.")
        self.radio_button.setVisible(res["has_wifi"] and not res["radio"])
        while self.list_box.count():
            w = self.list_box.takeAt(0).widget()
            if w:
                w.deleteLater()
        for n in res["nets"]:
            row = QFrame()
            row.setObjectName("row")
            r = QHBoxLayout(row)
            r.setContentsMargins(4, 8, 4, 8)
            r.setSpacing(12)
            r.addWidget(label(f"<span style='font-size:16px'>{signal_bars(n['signal'])}</span>", wrap=False))
            r.addWidget(label(f"<b>{n['ssid']}</b>", wrap=False), 1)
            r.addWidget(label("Con contraseña" if n["secure"] else "Abierta", css_class="muted", wrap=False))
            if n["inuse"]:
                r.addWidget(label(f"<span style='color:{OK_GREEN}'>✔ Conectada</span>", wrap=False))
            elif self.connecting == n["ssid"]:
                r.addWidget(label(f"<span style='color:{GOLD}'>Conectando…</span>", wrap=False))
            else:
                r.addWidget(button("Conectar", lambda _=False, n=n, k=res["known"]: self.connect_to(n, k)))
            self.list_box.addWidget(row)

    def connect_to(self, net: dict, known: set) -> None:
        ssid = net["ssid"]
        if ssid in known:
            args = ["connection", "up", "id", ssid]
        elif net["secure"]:
            dlg = PasswordDialog(self, ssid)
            if dlg.exec() != QDialog.Accepted or not dlg.password():
                return
            args = ["device", "wifi", "connect", ssid, "password", dlg.password()]
        else:
            args = ["device", "wifi", "connect", ssid]
        self.connecting = ssid
        self.status.setText(f"Conectando a <b>{ssid}</b>…")
        self.proc = QProcess(self)
        self.proc.finished.connect(lambda code, _s: self.connected(ssid, code, ssid not in known))
        self.proc.start("nmcli", ["--wait", "30"] + args)
        self.scan(False)

    def connected(self, ssid: str, code: int, new: bool) -> None:
        self.connecting = ""
        if code == 0:
            self.status.setText(f"<span style='color:{OK_GREEN}'>✔</span> Conectada a <b>{ssid}</b>.")
        else:
            if new:   # do not keep a profile with a wrong password
                QProcess.execute("nmcli", ["connection", "delete", "id", ssid])
            self.status.setText(f"<span style='color:{WARN_AMBER}'>No se pudo conectar a <b>{ssid}</b>.</span> "
                                "Revisá la contraseña y probá de nuevo.")
        QTimer.singleShot(1500, lambda: self.scan(False))


# --- size ---------------------------------------------------------------
SCALES = [("Más chico", 0.9, 12), ("Normal", 1.0, 15), ("Grande", 1.25, 19),
          ("Más grande", 1.5, 23), ("Enorme", 1.75, 27)]


def screen_outputs() -> list[dict]:
    code, out = run_quiet(["kscreen-doctor", "-j"])
    try:
        data = json.loads(out[out.index("{"):]) if code == 0 else {}
    except ValueError:
        data = {}
    return [o for o in data.get("outputs", []) if o.get("enabled")]


class ScaleChooser(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(10)
        lay.addWidget(label("Ver todo más grande o más chico", "cardTitle"))
        lay.addWidget(label("Cambia el tamaño de letras, íconos y ventanas en toda la PC. Se aplica al "
                            "instante; si no te gusta, volvé a Normal.", css_class="muted"))
        row = QHBoxLayout()
        row.setSpacing(10)
        self.buttons = []
        for name, value, px in SCALES:
            b = QPushButton()
            b.setProperty("choice", "true")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumSize(104, 84)
            inside = QVBoxLayout(b)
            inside.setContentsMargins(6, 6, 6, 6)
            inside.setSpacing(2)
            for text, size in (("A", px + 6), (name, 13)):
                t = QLabel(text)
                t.setAlignment(Qt.AlignCenter)
                t.setAttribute(Qt.WA_TransparentForMouseEvents)
                t.setStyleSheet(f"font-size: {size}px; font-weight: {600 if text == 'A' else 400};")
                inside.addWidget(t)
            b.clicked.connect(lambda _=False, v=value: self.apply(v))
            row.addWidget(b)
            self.buttons.append((b, value))
        row.addStretch(1)
        lay.addLayout(row)
        self.note = label("", css_class="muted")
        self.note.hide()
        lay.addWidget(self.note)
        self.relay = Relay()
        self.relay.result.connect(self.show_current)
        in_background(screen_outputs, self.relay.result)

    def show_current(self, outputs: list[dict]) -> None:
        self.outputs = outputs
        cur = float(outputs[0].get("scale", 1.0)) if outputs else 1.0
        for b, v in self.buttons:
            b.setChecked(abs(v - cur) < 0.01)
        if not outputs:
            self.note.setText("No se pudo leer la pantalla: probá desde Configuración → Pantalla.")
            self.note.show()

    def apply(self, value: float) -> None:
        for b, v in self.buttons:
            b.setChecked(v == value)
        args = [f"output.{o['name']}.scale.{value:g}" for o in getattr(self, "outputs", []) if o.get("name")]
        if args:
            QProcess.startDetached("kscreen-doctor", args)
            self.note.setText("Listo. Algunas apps que ya estaban abiertas se ajustan al volver a abrirlas.")
            self.note.show()


# --- light / dark -------------------------------------------------------
class ModePreview(QFrame):
    """A tiny desktop drawn in the scheme's colours; a click applies it."""

    def __init__(self, dark: bool, on_pick) -> None:
        super().__init__()
        self.dark, self.on_pick, self.current = dark, on_pick, False
        self.setObjectName("plain")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(260, 170)

    def set_current(self, on: bool) -> None:
        self.current = on
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.on_pick(self.dark)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        bg, win, text, panel_c = (("#0F1A24", DEEP_NAVY, "#E6EAF0", "#101B26") if self.dark
                                  else ("#E9E4DA", "#FFFFFF", "#1A2B3C", "#F4F1EA"))
        r = QRectF(2, 2, self.width() - 4, 124)
        p.setPen(QPen(QColor(GOLD if self.current else NAVY_BORDER), 3 if self.current else 1))
        p.setBrush(QColor(bg))
        p.drawRoundedRect(r, 10, 10)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(win))
        p.drawRoundedRect(QRectF(26, 20, 160, 78), 6, 6)
        p.setBrush(QColor(GOLD))
        p.drawRoundedRect(QRectF(38, 32, 50, 8), 3, 3)
        p.setBrush(QColor(text))
        for i, w in enumerate((120, 96, 110)):
            p.drawRoundedRect(QRectF(38, 50 + i * 13, w, 5), 2, 2)
        p.setBrush(QColor(panel_c))
        p.drawRoundedRect(QRectF(10, 104, self.width() - 20, 16), 4, 4)
        p.setBrush(QColor(GOLD))
        p.drawEllipse(QRectF(16, 107, 10, 10))
        p.setPen(QColor(WHITE))
        f = QFont(BODY_FONT)
        f.setPixelSize(15)
        f.setBold(self.current)
        p.setFont(f)
        mark = "✔  " if self.current else ""
        p.drawText(QRectF(0, 132, self.width(), 30), Qt.AlignCenter,
                   mark + ("Modo oscuro" if self.dark else "Modo claro"))
        p.end()


class ModeChooser(QFrame):
    def __init__(self, on_pick) -> None:
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(10)
        lay.addWidget(label("Estilo", "cardTitle"))
        lay.addWidget(label("Oscuro descansa la vista de noche; claro se lee mejor con mucha luz.",
                            css_class="muted"))
        row = QHBoxLayout()
        row.setSpacing(16)
        self.dark_p = ModePreview(True, on_pick)
        self.light_p = ModePreview(False, on_pick)
        row.addWidget(self.dark_p)
        row.addWidget(self.light_p)
        row.addStretch(1)
        lay.addLayout(row)

    def set_current(self, dark: bool) -> None:
        self.dark_p.set_current(dark)
        self.light_p.set_current(not dark)


# --- wallpapers ---------------------------------------------------------
def wallpaper_name(d: Path) -> str:
    try:
        meta = json.loads((d / "metadata.json").read_text(encoding="utf-8"))
        return meta["KPlugin"].get("Name[es]") or meta["KPlugin"]["Name"]
    except (OSError, ValueError, KeyError, TypeError):
        return d.name


def find_wallpapers() -> tuple[list[dict], list[dict]]:
    """(NANDI's, the rest): Plasma packages in /usr/share/wallpapers and the
    Arch Linux ones (archlinux-wallpaper) in /usr/share/backgrounds."""
    nandi, others = [], []
    root = Path("/usr/share/wallpapers")
    for d in sorted(root.iterdir()) if root.is_dir() else []:
        if d.is_dir():
            images = sorted(p for p in (d / "contents" / "images").glob("*") if p.suffix.lower() in IMAGE_EXT)
            if not images:
                continue
            shots = [d / "contents" / f"screenshot.{e}" for e in ("jpg", "png")]
            thumb = next((s for s in shots if s.exists()), images[-1])
            item = {"name": wallpaper_name(d), "thumb": str(thumb), "path": str(d)}
            (nandi if d.name.startswith("NandiOS") else others).append(item)
        elif d.suffix.lower() in IMAGE_EXT:
            others.append({"name": d.stem, "thumb": str(d), "path": str(d)})
    arch = Path("/usr/share/backgrounds/archlinux")
    for f in sorted(arch.glob("*")) if arch.is_dir() else []:
        if f.suffix.lower() in IMAGE_EXT:
            name = re.sub(r"[-_]+", " ", f.stem).strip().capitalize()
            others.append({"name": f"Arch: {name}", "thumb": str(f), "path": str(f)})
    nandi.sort(key=lambda i: (i["path"] != str(root / "NandiOS"), i["name"]))
    return nandi, others


def current_wallpaper() -> str:
    rc = Path.home() / ".config" / "plasma-org.kde.plasma.desktop-appletsrc"
    try:
        text = rc.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return "/usr/share/wallpapers/NandiOS"
    m = re.search(r"\[Wallpaper\]\[org\.kde\.image\]\[General\]\n(?:[^\[\n][^\n]*\n)*?Image=([^\n]+)", text)
    return norm_path(m.group(1)) if m else "/usr/share/wallpapers/NandiOS"


def norm_path(p: str) -> str:
    return p.strip().removeprefix("file://").rstrip("/")


def thumbnail(path: str) -> QImage:
    """A 224x126 crop, cached in ~/.cache/nandi-welcome/thumbs."""
    THUMBS.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(f"{path}:{os.path.getmtime(path)}".encode()).hexdigest()
    cached = THUMBS / f"{key}.jpg"
    if cached.exists():
        img = QImage(str(cached))
        if not img.isNull():
            return img
    reader = QImageReader(path)
    size = reader.size()
    if size.isValid() and size.width() > 0:
        k = max(448 / size.width(), 252 / size.height())
        reader.setScaledSize(QSize(max(1, int(size.width() * k)), max(1, int(size.height() * k))))
    img = reader.read()
    if img.isNull():
        return img
    img = img.scaled(448, 252, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    img = img.copy((img.width() - 448) // 2, (img.height() - 252) // 2, 448, 252)
    img.save(str(cached), "JPG", 88)
    return img


class Tile(QFrame):
    def __init__(self, item: dict, on_pick) -> None:
        super().__init__()
        self.setObjectName("tile")
        self.item, self.on_pick = item, on_pick
        self.setCursor(Qt.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 8)
        lay.setSpacing(6)
        self.pic = QLabel()
        self.pic.setFixedSize(224, 126)
        self.pic.setStyleSheet(f"background: {NAVY_MEDIUM}; border-radius: 6px;")
        lay.addWidget(self.pic)
        lay.addWidget(label(item["name"], css_class="muted", wrap=False))
        self.setToolTip(item["name"])

    def set_image(self, img: QImage) -> None:
        if not img.isNull():
            pm = QPixmap.fromImage(img)
            pm.setDevicePixelRatio(2.0)
            self.pic.setPixmap(pm)

    def set_current(self, on: bool) -> None:
        self.setProperty("current", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.on_pick(self.item["path"])


class Wallpapers(QWidget):
    COLUMNS = 3

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("plain")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        nandi, others = find_wallpapers()
        self.tiles: list[Tile] = []
        for title, items in (("Fondos NANDI", nandi), ("Arch Linux y KDE", others)):
            if not items:
                continue
            lay.addWidget(label(title, "cardTitle"))
            grid = QGridLayout()
            grid.setSpacing(12)
            for i, item in enumerate(items):
                t = Tile(item, self.apply)
                grid.addWidget(t, i // self.COLUMNS, i % self.COLUMNS)
                self.tiles.append(t)
            grid.setColumnStretch(self.COLUMNS, 1)
            lay.addLayout(grid)
        row = QHBoxLayout()
        row.addWidget(button("Usar una foto mía…", self.pick_own))
        row.addStretch(1)
        lay.addLayout(row)
        self.mark_current(current_wallpaper())
        self.relay = Relay()
        self.relay.result.connect(lambda r: self.tiles[r[0]].set_image(r[1]))
        paths = [t.item["thumb"] for t in self.tiles]

        def load() -> None:
            for i, p in enumerate(paths):
                try:
                    self.relay.result.emit((i, thumbnail(p)))
                except OSError:
                    pass
        threading.Thread(target=load, daemon=True).start()

    def mark_current(self, path: str) -> None:
        for t in self.tiles:
            t.set_current(norm_path(t.item["path"]) == norm_path(path))

    def apply(self, path: str) -> None:
        """Desktop and lock screen; the login screen keeps NandiOS's."""
        QProcess.startDetached("plasma-apply-wallpaperimage", [path])
        QProcess.startDetached("kwriteconfig6", [
            "--file", "kscreenlockerrc", "--group", "Greeter", "--group", "Wallpaper",
            "--group", "org.kde.image", "--group", "General", "--key", "Image", "file://" + path])
        self.mark_current(path)

    def pick_own(self) -> None:
        start = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True, text=True).stdout.strip() \
            if shutil.which("xdg-user-dir") else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(self, "Elegí una foto", start or str(Path.home()),
                                              "Imágenes (*.jpg *.jpeg *.png *.webp)")
        if path:
            self.apply(path)


class Personalize(QWidget):
    def __init__(self, on_mode) -> None:
        super().__init__()
        self.setStyleSheet(CHAPTER_STYLE)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(4, 20, 16, 16)
        lay.setSpacing(12)
        self.scroll = scrollable(inner)

        self.apps = AppsProgress(on_wifi=self.go_wifi)
        lay.addWidget(self.apps)
        if not LIVE_SESSION:   # nothing to tick before NandiOS is installed
            lay.addWidget(Checklist(self, self.go_wifi))
        self.wifi = WifiPanel()
        lay.addWidget(self.wifi)
        lay.addWidget(section("A tu gusto", "Tamaño, colores y fondo de pantalla."))
        lay.addWidget(ScaleChooser())
        self.mode = ModeChooser(on_mode)
        lay.addWidget(self.mode)
        wp, wp_lay = panel()
        wp_lay.addWidget(label("Fondo de pantalla", "cardTitle"))
        wp_lay.addWidget(label("Tocá uno para usarlo en el escritorio y en la pantalla de bloqueo.",
                               css_class="muted"))
        wp_lay.addWidget(Wallpapers())
        lay.addWidget(wp)
        lay.addStretch(1)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.scroll)

    def go_wifi(self) -> None:
        self.scroll.ensureWidgetVisible(self.wifi, 0, 40)
        self.wifi.scan(True)


class AppsWindow(QWidget):
    """Small window with the apps' progress (and Wi-Fi while there is no
    internet): opened when the Bienvenida is closed, or at login when the
    Bienvenida does not start by itself, while the apps are still coming."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Instalando tus apps")
        self.setWindowIcon(QIcon.fromTheme("nandios-logo"))
        self.resize(700, 600)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 18)
        root.setSpacing(12)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(0, 0, 8, 0)
        lay.setSpacing(12)
        self.apps = AppsProgress(on_wifi=lambda: self.wifi.setVisible(True))
        lay.addWidget(self.apps)
        self.wifi = WifiPanel()
        lay.addWidget(self.wifi)
        lay.addStretch(1)
        root.addWidget(scrollable(inner), 1)
        foot = QHBoxLayout()
        foot.addWidget(label("Podés seguir usando la PC mientras tanto.", css_class="muted"))
        foot.addStretch(1)
        foot.addWidget(button("Cerrar", self.close))
        root.addLayout(foot)
        self.timer = QTimer(self)
        self.timer.timeout.connect(lambda: self.wifi.setVisible(self.apps.state == "waiting"))
        self.timer.start(1000)
        self.wifi.setVisible(self.apps.state == "waiting")


# ---------------------------------------------------------------- Centro de control
class Centro(QWidget):
    """Everyday things in one place (phone, security, printers, backups, updates,
    VPN, programs, "algo no anda"), apart from the first-boot Bienvenida."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Centro de control")
        self.setWindowIcon(QIcon.fromTheme("preferences-system", QIcon.fromTheme("nandios-logo")))
        self.resize(900, 680)
        self.setMinimumSize(700, 520)
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 20)
        root.setSpacing(10)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label("Centro de control", "title", wrap=False))
        titles.addWidget(label("Lo que usás todos los días, en un solo lugar.", "subtitle", wrap=False))
        root.addLayout(titles)
        tabs = QTabWidget()
        tabs.addTab(FirstSteps(), "Día a día")
        if BasicSettings:
            tabs.addTab(BasicSettings(ScaleChooser), "Configuración básica")
            if "--ajustes" in sys.argv:
                tabs.setCurrentIndex(1)
        root.addWidget(tabs, 1)
        foot = QHBoxLayout()
        foot.addWidget(button("Abrir la Bienvenida", lambda: launch(self, [APP_ID])))
        foot.addStretch(1)
        foot.addWidget(button("Cerrar", self.close))
        root.addLayout(foot)


class CentroTray(QObject):
    """The NANDI icon next to the clock (like Windows Security): click opens the
    Centro de control, right click has the everyday shortcuts. Runs from the
    login autostart (`nandi-welcome --tray`); the window is built on demand and
    destroyed on close, so nothing keeps working in the background."""

    def __init__(self) -> None:
        super().__init__()
        self.win: Centro | None = None
        self.code = os.path.getmtime(__file__)
        self.tray = QSystemTrayIcon(QIcon.fromTheme("nandios-logo", QIcon.fromTheme("preferences-system")))
        self.tray.setToolTip("NandiOS · Centro de control")
        menu = QMenu()
        menu.addAction("Abrir el Centro de control", self.open)
        if shutil.which("nandi-nomolestar"):
            menu.addAction("Modo película (no molestar): sí / no",
                           lambda: launch(None, ["nandi-nomolestar", "--alternar"]))
        menu.addSeparator()
        for text, cmd in (("Mi celular", ["nandi-celular"]), ("Seguridad", ["nandios-seguridad"]),
                          ("Actualizaciones", ["nandios-update"]), ("Programas", ["nandios-programas"]),
                          ("¿Algo no anda?", ["nandios-ayuda"])):
            menu.addAction(text, lambda c=cmd: launch(None, c))
        self.menu = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda r: self.open() if r in (QSystemTrayIcon.Trigger,
                                                                     QSystemTrayIcon.DoubleClick) else None)
        self.tray.show()

    def open(self) -> None:
        # updated since login: start over, so the window is the new one
        if self.win is None and os.path.getmtime(__file__) != self.code:
            QProcess.startDetached(sys.executable, [__file__, "--tray", "--abrir"])
            QApplication.quit()
            return
        if self.win is None:
            self.win = Centro()
            self.win.setAttribute(Qt.WA_DeleteOnClose)
            self.win.destroyed.connect(lambda: setattr(self, "win", None))
        self.win.show()
        self.win.raise_()
        self.win.activateWindow()


# ---------------------------------------------------------------- window
class Welcome(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Bienvenida a NandiOS")
        self.setWindowIcon(QIcon.fromTheme("nandios-logo"))
        self.resize(960, 680)   # fits 1366x768 laptops (panel + title bar)
        self.setMinimumSize(760, 540)

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 20)
        root.setSpacing(14)

        # Header: isotipo, title, light/dark switch
        header = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QIcon.fromTheme("nandios-logo").pixmap(56, 56))
        header.addWidget(logo)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label("Bienvenido a NandiOS", "title", wrap=False))
        titles.addWidget(label("Tu sistema está listo. Personalizalo a tu gusto.", "subtitle", wrap=False))
        header.addLayout(titles)
        header.addStretch(1)
        self.dark = current_scheme() != "NandiLight"
        self.mode_button = button("", self.toggle_mode)
        self.update_mode_button()
        header.addWidget(button("Centro de control", lambda: launch(self, [APP_ID, "--centro"]), primary=True),
                         alignment=Qt.AlignTop)
        header.addWidget(self.mode_button, alignment=Qt.AlignTop)
        root.addLayout(header)

        if LIVE_SESSION:
            banner = QHBoxLayout()
            banner.addWidget(label("Estás usando NandiOS sin instalar. Los cambios se pierden al apagar.",
                                   "banner"), 1)
            banner.addWidget(button("Instalar NandiOS", lambda: launch(self, ["pkexec", "calamares"]),
                                    primary=True))
            root.addLayout(banner)

        tabs = QTabWidget()
        self.personalize = Personalize(self.set_mode)
        self.personalize.mode.set_current(self.dark)
        tabs.addTab(self.personalize, "Personalizá tu PC")
        tabs.addTab(QuickGuide(), "Guía rápida")
        tabs.addTab(Support(), "Soporte técnico NANDI")
        tabs.addTab(About(), "Quiénes somos")
        root.addWidget(tabs, 1)

        footer = QHBoxLayout()
        self.autostart = QCheckBox("Iniciar automáticamente al encender")
        self.autostart.setChecked(autostart_enabled())
        self.autostart.toggled.connect(set_autostart)
        footer.addWidget(self.autostart)
        footer.addStretch(1)
        footer.addWidget(button("Cerrar", self.close))
        root.addLayout(footer)

    def update_mode_button(self) -> None:
        self.mode_button.setText("Modo claro" if self.dark else "Modo oscuro")

    def toggle_mode(self) -> None:
        self.set_mode(not self.dark)

    def set_mode(self, dark: bool) -> None:
        self.dark = dark
        apply_mode(dark)
        self.update_mode_button()
        self.personalize.mode.set_current(dark)

    def closeEvent(self, event) -> None:
        # The apps chosen in the installer are still coming: keep them in
        # sight in a small window instead of disappearing with the Bienvenida.
        if self.personalize.apps.working() and not LIVE_SESSION:
            QProcess.startDetached(APP_ID, ["--apps"])
        super().closeEvent(event)


def main() -> int:
    # Login, second autostart entry: while the chosen apps are still coming,
    # make sure they are visible. The Bienvenida shows them itself when it
    # starts on its own; if the person turned that off, the small window.
    if "--apps-at-login" in sys.argv:
        if LIVE_SESSION or not apps_pending() or autostart_enabled():
            return 0
        sys.argv.append("--apps")
    # Login: once every step is done or skipped the Bienvenida stays closed.
    if "--autostart" in sys.argv and not LIVE_SESSION and checklist_complete():
        return 0
    app = QApplication(sys.argv)
    app.setApplicationName(APP_ID)
    app.setDesktopFileName("nandios-centro" if "--centro" in sys.argv or "--tray" in sys.argv else APP_ID)
    families = set(QFontDatabase.families())
    app.setFont(QFont(BODY_FONT if BODY_FONT in families else app.font().family(), 10))
    app.setStyleSheet(STYLE)
    if "--tray" in sys.argv:
        if not QSystemTrayIcon.isSystemTrayAvailable() and not os.environ.get("QT_QPA_PLATFORM") == "offscreen":
            return 0
        app.setQuitOnLastWindowClosed(False)
        tray = CentroTray()                              # noqa: F841 (kept alive by the event loop)
        if "--abrir" in sys.argv:
            tray.open()
        return app.exec()
    w = Centro() if "--centro" in sys.argv else AppsWindow() if "--apps" in sys.argv else Welcome()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
