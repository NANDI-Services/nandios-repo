#!/usr/bin/env python3
"""nandi-welcome: NandiOS welcome app.

First steps, a quick guide for people coming from Windows, how to get
(paid) remote support from NANDI Services, and who NANDI is. NANDI brand: Deep Navy #152331,
Navy Lifted #1A2B3C cards, Warm Gold #C18E3A as the only accent, JetBrains
Mono for titles, IBM Plex Sans for text. Voice: sober, technical, direct.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QProcess, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QMessageBox, QPushButton, QScrollArea, QTabWidget, QVBoxLayout, QWidget,
)

APP_ID = "nandi-welcome"
SUPPORT_URL = "https://nandi.com.ar"
AUTOSTART_FILE = Path.home() / ".config" / "autostart" / f"{APP_ID}.desktop"
LIVE_SESSION = Path("/run/archiso").exists()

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
"""


# --------------------------------------------------------------- helpers
def launch(parent: QWidget, *commands: list[str]) -> None:
    """Start the first command whose program is installed."""
    for cmd in commands:
        if shutil.which(cmd[0]):
            QProcess.startDetached(cmd[0], cmd[1:])
            return
    QMessageBox.information(parent, "No disponible",
                            f"No se encontró «{commands[0][0]}». Podés instalarlo desde la Tienda de apps.")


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
            card("Tienda de apps",
                 "Como en el celular: buscá por nombre o mirá las categorías y tocá Instalar. Sin contraseñas.",
                 [button("Abrir la tienda", lambda: launch(self, ["plasma-discover"], ["unigetui"]), primary=True)]),
            card("Impresoras y escáner",
                 "Agregá una impresora o escaneá documentos. La mayoría se detectan solas por USB o red.",
                 [button("Impresoras", lambda: launch(self, ["systemsettings", "kcm_printer_manager"])),
                  button("Escáner", lambda: launch(self, ["skanpage"]))]),
            card("Mi celular",
                 "Mirá y manejá tu Android desde la computadora, o mostrá la pantalla de tu iPhone.",
                 [button("Abrir Mi celular", lambda: launch(self, ["nandi-celular"], ["kdeconnect-app"]))]),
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
         "<li>Abrí la <b>Tienda de apps</b>: como Play Store, con categorías (Juegos, Internet, Oficina, "
         "Multimedia…), capturas y reseñas. Buscá por nombre y tocá <b>Instalar</b>.</li>"
         "<li>En <b>Instalado</b> ves lo que tenés y lo podés quitar. Las actualizaciones las hace solo "
         "NandiOS Update.</li>"
         "<li>¿Te llegó un archivo <b>.exe</b>? Hacele doble clic: NandiOS te dice si ya tenés algo "
         "parecido, si existe para NandiOS o si se puede abrir igual.</li></ul>",
         "Abrir la Tienda", ["plasma-discover"]),
    ]),
    ("Tu día a día", "Trabajo, celular, impresora y juegos.", [
        ("x-office-document", "Word, Excel y PowerPoint",
         "Tus documentos de Office se abren con doble clic, como siempre.",
         "<ul>"
         "<li>Se abren con el <b>paquete de oficina que elegiste al instalar</b>: LibreOffice (Writer, "
         "Calc, Impress) o las apps Craft (WordCraft, GridCraft, DeckCraft).</li>"
         "<li>Abren y guardan archivos de Word (.docx), Excel (.xlsx) y PowerPoint (.pptx).</li>"
         "<li>¿No elegiste ninguno? Instalalo cuando quieras desde la <b>Tienda de apps</b>.</li></ul>",
         "Abrir mi procesador de textos", [["libreoffice", "--writer"], ["wordcraft"], ["plasma-discover"]]),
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
            "<b>NandiOS</b> es nuestro sistema: gratuito, pensado para quien viene de Windows, y "
            "con la seguridad que aplicamos a diario en nuestro trabajo, encendida desde el primer "
            "día.", css_class="muted"))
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
        titles.addWidget(label("Tu sistema está listo. Estos son los primeros pasos.", "subtitle", wrap=False))
        header.addLayout(titles)
        header.addStretch(1)
        self.dark = current_scheme() != "NandiLight"
        self.mode_button = button("", self.toggle_mode)
        self.update_mode_button()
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
        tabs.addTab(FirstSteps(), "Primeros pasos")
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
        self.dark = not self.dark
        apply_mode(self.dark)
        self.update_mode_button()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_ID)
    app.setDesktopFileName(APP_ID)
    families = set(QFontDatabase.families())
    app.setFont(QFont(BODY_FONT if BODY_FONT in families else app.font().family(), 10))
    app.setStyleSheet(STYLE)
    w = Welcome()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
