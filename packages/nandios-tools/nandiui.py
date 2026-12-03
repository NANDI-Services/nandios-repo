"""NANDI look shared by the NandiOS tools (Update, .exe helper, Ayuda).

Installed as /usr/lib/nandios/nandiui.py; each tool adds /usr/lib/nandios to
sys.path. Same palette and voice as nandi-welcome: Deep Navy background,
Navy Lifted cards, Warm Gold as the only accent, JetBrains Mono titles,
IBM Plex Sans text.
"""
import shutil
import subprocess

from PySide6.QtCore import QProcess, Qt
from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

DEEP_NAVY, NAVY_LIFTED, NAVY_MEDIUM, NAVY_BORDER = "#152331", "#1A2B3C", "#1E3347", "#2B3B4B"
GOLD, DEEP_GOLD, WHITE, STEEL = "#C18E3A", "#9E732E", "#FFFFFF", "#A0AEC0"
OK_GREEN, WARN_AMBER, BAD_RED = "#5FB37A", "#E0A23A", "#E06C5A"
TITLE_FONT, BODY_FONT = "JetBrains Mono", "IBM Plex Sans"

STYLE = f"""
QWidget {{ background: {DEEP_NAVY}; color: {WHITE}; font-family: "{BODY_FONT}"; font-size: 14px; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-family: "{TITLE_FONT}"; font-size: 26px; font-weight: 600; letter-spacing: -0.5px; }}
QLabel#subtitle, QLabel[class="muted"] {{ color: {STEEL}; }}
QLabel#cardTitle {{ font-family: "{TITLE_FONT}"; font-size: 16px; font-weight: 600; }}
QLabel#big {{ font-family: "{TITLE_FONT}"; font-size: 20px; font-weight: 600; }}
QLabel#status {{ color: {GOLD}; font-weight: 500; }}
QFrame#card {{ background: {NAVY_LIFTED}; border: 1px solid {NAVY_BORDER}; border-radius: 10px; }}
QFrame#card:hover {{ border-color: rgba(193, 142, 58, 0.30); }}
QFrame#hero {{ background: {NAVY_LIFTED}; border: 1px solid rgba(193, 142, 58, 0.30); border-radius: 12px; }}
QPushButton {{ background: {NAVY_MEDIUM}; color: {WHITE}; border: 1px solid {NAVY_BORDER};
               border-radius: 6px; padding: 9px 16px; font-weight: 500; }}
QPushButton:hover {{ border-color: {GOLD}; }}
QPushButton:focus {{ border-color: {GOLD}; outline: none; }}
QPushButton:disabled {{ color: {STEEL}; border-color: {NAVY_BORDER}; }}
QPushButton#primary {{ background: {GOLD}; color: {DEEP_NAVY}; border: 1px solid {GOLD}; font-weight: 600; }}
QPushButton#primary:hover {{ background: {DEEP_GOLD}; border-color: {DEEP_GOLD}; }}
QPushButton#primary:disabled {{ background: {NAVY_MEDIUM}; color: {STEEL}; border-color: {NAVY_BORDER}; }}
QPlainTextEdit {{ background: #0F1A25; color: {STEEL}; border: 1px solid {NAVY_BORDER}; border-radius: 8px;
                  font-family: "{TITLE_FONT}"; font-size: 12px; padding: 6px; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {NAVY_BORDER}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
"""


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


def scrollable(inner: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(inner)
    return area


def header(title: str, subtitle: str, icon: str = "nandios-logo") -> QHBoxLayout:
    row = QHBoxLayout()
    logo = QLabel()
    logo.setPixmap(QIcon.fromTheme(icon, QIcon.fromTheme("nandios-logo")).pixmap(56, 56))
    row.addWidget(logo)
    titles = QVBoxLayout()
    titles.setSpacing(2)
    titles.addWidget(label(title, "title", wrap=False))
    titles.addWidget(label(subtitle, "subtitle"))
    row.addLayout(titles, 1)
    return row


def dot(color: str) -> str:
    """A coloured status dot for rich-text labels."""
    return f"<span style='color:{color}; font-size:18px'>●</span>"


def launch(parent: QWidget, *commands: list[str]) -> bool:
    """Start the first command whose program is installed."""
    for cmd in commands:
        if shutil.which(cmd[0]):
            QProcess.startDetached(cmd[0], cmd[1:])
            return True
    QMessageBox.information(parent, "No disponible",
                            f"No se encontró «{commands[0][0]}». Podés instalarlo desde la Tienda de apps.")
    return False


def run(cmd: list[str], timeout: int = 30) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.SubprocessError) as e:
        return 1, str(e)


def make_app(app_id: str, argv: list[str]) -> QApplication:
    app = QApplication(argv)
    app.setApplicationName(app_id)
    app.setDesktopFileName(app_id)
    families = set(QFontDatabase.families())
    app.setFont(QFont(BODY_FONT if BODY_FONT in families else app.font().family(), 10))
    app.setStyleSheet(STYLE)
    return app
