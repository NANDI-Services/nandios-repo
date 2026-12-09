#!/usr/bin/env python3
"""What happens when someone opens a Windows program (.exe / .msi) on NandiOS.

People coming from Windows download "setup.exe" by reflex. Instead of nothing
(or a cryptic Wine error), this window says what it is and offers the right
path: the app is already in NandiOS, here is its Linux version (one click), a
good alternative, or "try to open it anyway" with Wine. See docs/21-programas-windows.md.
"""
import os
import re
import shutil
import sys
import threading

sys.path.insert(0, "/usr/lib/nandios")
from nandiui import STEEL, button, card, header, label, launch, make_app, run, scrollable  # noqa: E402
from PySide6.QtCore import QObject, QProcess, Signal  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QHBoxLayout, QMessageBox, QPlainTextEdit, QVBoxLayout, QWidget,
)

APP_ID = "nandios-exe"

# Windows program -> what to do on NandiOS. Matched against the product name
# and the file name (lowercase, without spaces). Kinds:
#   open:CMD     already in NandiOS          flatpak:ID   one click from Flathub
#   pacman:PKG   one click from the repos    info         explanation only
KNOWN = [
    (("chrome",), "Google Chrome ya está instalado en NandiOS.", "open:flatpak run com.google.Chrome"),
    (("firefox",), "Firefox para Linux, desde Flathub.", "flatpak:org.mozilla.firefox"),
    (("brave",), "Brave para Linux, desde Flathub.", "flatpak:com.brave.Browser"),
    (("operagx", "opera"), "Opera para Linux, desde Flathub.", "flatpak:com.opera.Opera"),
    (("vlc",), "VLC ya está instalado en NandiOS.", "open:vlc"),
    (("spotify",), "Spotify para Linux, desde Flathub.", "flatpak:com.spotify.Client"),
    (("discord",), "Discord para Linux.", "pacman:discord"),
    (("whatsapp",), "WhatsApp ya está en NandiOS (aplicación web).", "open:nandios-webapp whatsapp https://web.whatsapp.com"),
    (("telegram",), "Telegram para Linux.", "pacman:telegram-desktop"),
    (("zoom",), "Zoom para Linux, desde Flathub.", "flatpak:us.zoom.Zoom"),
    (("teams",), "Microsoft Teams funciona en el navegador: teams.microsoft.com.", "info"),
    (("skype",), "Skype ya no existe: Microsoft lo reemplazó por Teams (teams.microsoft.com).", "info"),
    (("steam",), "Steam para Linux. Para dejar la PC lista para jugar, usá «Preparar la PC para juegos».", "pacman:steam"),
    (("epicgames", "epic"), "Los juegos de Epic se juegan con Heroic (viene con el Modo juegos).", "flatpak:com.heroicgameslauncher.hgl"),
    (("battle.net", "battlenet", "eaapp", "origin", "ubisoft", "gog"), "Estas tiendas de juegos funcionan con Lutris o Heroic (Modo juegos).", "open:lutris"),
    (("minecraft",), "Minecraft con Prism Launcher, desde Flathub.", "flatpak:org.prismlauncher.PrismLauncher"),
    (("obsidian",), "Obsidian para Linux, desde Flathub.", "flatpak:md.obsidian.Obsidian"),
    (("obs",), "OBS Studio para Linux.", "pacman:obs-studio"),
    (("anydesk", "teamviewer"), "Para asistencia remota NandiOS trae RustDesk (y el soporte técnico NANDI).", "open:rustdesk"),
    (("rustdesk",), "RustDesk ya está en NandiOS.", "open:rustdesk"),
    (("winrar", "7-zip", "7zip", "winzip"), "No hace falta: NandiOS abre ZIP, RAR y 7z con doble clic (Ark).", "info"),
    (("acrobat", "adobereader", "foxit"), "Para PDF NandiOS trae su visor de documentos (leer, completar y "
     "firmar).", "office:pdf"),
    (("excel",), "Excel no funciona en Linux. Tus planillas de Excel se abren con el paquete de oficina de "
     "NandiOS. También podés usar office.com en el navegador.", "office:calc"),
    (("powerpoint",), "PowerPoint no funciona en Linux. Tus presentaciones se abren con el paquete de oficina de "
     "NandiOS. También podés usar office.com en el navegador.", "office:impress"),
    (("office", "word", "microsoft365"),
     "Microsoft Office no funciona en Linux. Tus archivos de Word, Excel y PowerPoint se abren con el paquete de "
     "oficina de NandiOS. También podés usar office.com en el navegador.", "office:writer"),
    (("outlook",), "Para correo y calendario podés usar el navegador (outlook.com) o un programa de correo del "
     "Centro de Programas.", "office:mail"),
    (("photoshop",), "Photoshop no funciona en Linux. Alternativas libres: GIMP o Krita.", "flatpak:org.gimp.GIMP"),
    (("illustrator", "coreldraw", "corel"), "Alternativa: Inkscape (dibujo vectorial).", "flatpak:org.inkscape.Inkscape"),
    (("premiere", "vegas", "filmora", "capcut"), "Alternativa: Kdenlive (edición de video).", "pacman:kdenlive"),
    (("audacity",), "Audacity para Linux, desde Flathub.", "flatpak:org.audacityteam.Audacity"),
    (("notepad++", "notepadplusplus"), "Alternativa: Kate, el editor de texto de NandiOS.", "pacman:kate"),
    (("vscode", "visualstudiocode"), "Visual Studio Code para Linux, desde Flathub.", "flatpak:com.visualstudio.code"),
    (("gimp",), "GIMP para Linux, desde Flathub.", "flatpak:org.gimp.GIMP"),
    (("libreoffice",), "LibreOffice para Linux, desde Flathub.", "flatpak:org.libreoffice.LibreOffice"),
    (("qbittorrent", "utorrent", "bittorrent"), "qBittorrent para Linux.", "pacman:qbittorrent"),
    (("ccleaner", "cleaner", "optimizer", "booster", "driverbooster", "drivereasy"),
     "No hace falta en NandiOS: la limpieza y los drivers los maneja el sistema. Si la PC anda lenta, usá «Mi PC anda mal».",
     "open:nandios-ayuda"),
    (("avast", "avg", "norton", "mcafee", "kaspersky", "eset", "malwarebytes", "antivirus"),
     "No hace falta un antivirus: los programas de Windows no se ejecutan solos en NandiOS y el sistema se "
     "actualiza automáticamente.", "info"),
    (("nvidia", "geforce", "amdsoftware", "radeon", "intelgraphics", "driver", "realtek"),
     "Los drivers de Windows no sirven en NandiOS: el sistema ya trae los suyos (y el de NVIDIA se instala solo).", "info"),
    (("python",), "Python ya está instalado en NandiOS.", "info"),
    (("java", "jre", "jdk"), "Java para Linux.", "pacman:jre-openjdk"),
]


def product_name(path: str) -> str:
    """ProductName (or FileDescription) from the .exe version resource: the name
    Windows shows in Properties. Falls back to the file name."""
    try:
        with open(path, "rb") as f:
            data = f.read(64 * 1024 * 1024)
    except OSError:
        data = b""
    for key in ("ProductName", "FileDescription"):
        k = key.encode("utf-16-le")
        i = data.find(k)
        if i < 0:
            continue
        j = i + len(k)
        while j < len(data) - 1 and data[j:j + 2] == b"\0\0":   # padding before the value
            j += 2
        end = data.find(b"\0\0\0", j)
        if end < 0:
            continue
        value = data[j:end + 1].decode("utf-16-le", errors="ignore").strip()
        if 2 <= len(value) <= 80 and value.isprintable():
            return value
    name = os.path.splitext(os.path.basename(path))[0]
    name = re.sub(r"(?i)[_\-. ]*(setup|installer|install|win(dows)?(32|64)?|x64|x86|amd64|full|latest|v?\d[\d.]*)\b", " ", name)
    return re.sub(r"[_\-.]+", " ", name).strip() or os.path.basename(path)


def match(name: str, filename: str) -> tuple[str, str] | None:
    """First entry whose key appears in the product or file name. Long keys
    match anywhere; short ones (5 letters or less) only at the start of a word,
    so "avg" is not "Ravg..." (more specific entries, like Obsidian, go first)."""
    text = f"{name} {filename}".lower()
    squashed = re.sub(r"\s+", "", text)
    for keys, answer, action in KNOWN:
        for k in keys:
            k = k.replace(" ", "")
            if len(k) > 5:
                hit = k in squashed
            else:
                hit = re.search(r"(^|[^a-z0-9])" + re.escape(k), text) is not None
            if hit:
                return answer, action
    return None


def flathub_search(term: str) -> list[tuple[str, str, str]]:
    """(name, app id, description) from Flathub."""
    code, out = run(["flatpak", "search", "--columns=name,application,description", term], timeout=60)
    if code != 0:
        return []
    found = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and "." in parts[1]:
            app_id = parts[1].strip()
            # applications only: no plugins, extensions, runtimes or SDKs
            if re.search(r"\.(Plugin|Extension|Platform|Sdk|Locale|Debug|Codecs|BaseApp|GL|Addon)s?(\.|$)",
                         app_id, re.I):
                continue
            found.append((parts[0].strip(), app_id, parts[2].strip()))
    # the one called exactly like what we looked for goes first
    found.sort(key=lambda f: (f[0].lower() != term.lower(), term.lower() not in f[0].lower()))
    return found[:4]


def installed_pkg(pkg: str) -> bool:
    return run(["pacman", "-Q", pkg], timeout=10)[0] == 0


def repo_search(term: str) -> list[tuple[str, str, str]]:
    """(name, package, summary): apps in the Arch repos (AppStream data: real
    applications, never loose libraries) and in the [nandios] repo."""
    found = []
    code, out = run(["env", "LC_ALL=C", "appstreamcli", "search", "--no-color", term], timeout=60)
    if code == 0:
        block = {}
        for line in out.splitlines() + ["---"]:
            if line.startswith("---"):
                if block.get("Package") and "desktop-application" in block.get("Identifier", ""):
                    found.append((block.get("Name", block["Package"]), block["Package"], block.get("Summary", "")))
                block = {}
            elif ": " in line:
                k, _, v = line.partition(": ")
                block.setdefault(k.strip(), v.strip())
    code, out = run(["pacman", "-Ss", re.escape(term.lower())], timeout=30)
    lines = out.splitlines() if code == 0 else []
    for i, line in enumerate(lines):
        if line.startswith("nandios/") and i + 1 < len(lines):
            pkg = line.split()[0].split("/", 1)[1]
            if term.lower() in line.lower() or term.lower() in lines[i + 1].lower():
                found.append((pkg, pkg, lines[i + 1].strip()))
    seen, unique = set(), []
    for name, pkg, summary in found:
        if pkg not in seen:
            seen.add(pkg)
            unique.append((name, pkg, summary))
    return unique[:4]


def search_everywhere(name: str, filename: str) -> tuple[str, list, list]:
    """Flathub (the store) first, then the Arch and NandiOS repos; with the
    full product name, then its first word. Returns (term used, flathub, repos)."""
    terms = []
    for t in (name, name.split()[0] if name else "", os.path.splitext(filename)[0]):
        t = t.strip()
        if len(t) >= 3 and t.lower() not in [x.lower() for x in terms]:
            terms.append(t)
    used, flat, repo = (terms[0] if terms else name), [], []
    # each source tries every term on its own: "VLC media player" finds
    # nothing on Flathub as a phrase, "VLC" does
    for term in terms:
        if not flat:
            flat = flathub_search(term)
            if flat:
                used = term
        if not repo:
            repo = repo_search(term)
        if flat and repo:
            break
    return used, flat, repo


class Searcher(QObject):
    done = Signal(object)

    def start(self, name: str, filename: str) -> None:
        threading.Thread(target=lambda: self.done.emit(search_everywhere(name, filename)), daemon=True).start()


class ExeWindow(QWidget):
    def __init__(self, path: str) -> None:
        super().__init__()
        self.path = path
        self.name = product_name(path)
        self.setWindowTitle(f"Programa de Windows · {os.path.basename(path)}")
        self.setWindowIcon(QIcon.fromTheme("application-x-ms-dos-executable", QIcon.fromTheme("nandios-logo")))
        self.resize(820, 640)
        self.proc: QProcess | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 20)
        root.setSpacing(14)
        root.addLayout(header("Esto es un programa de Windows",
                              f"<b>{self.name}</b> · {os.path.basename(path)}"))

        inner = QWidget()
        self.lay = QVBoxLayout(inner)
        self.lay.setContentsMargins(0, 8, 12, 8)
        self.lay.setSpacing(16)
        root.addWidget(scrollable(inner), 1)

        known = match(self.name, os.path.basename(path))
        if known:
            self.answer(*known)
        else:
            self.search_card()
        self.wine_card()
        self.lay.addStretch(1)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(140)
        self.log.hide()
        root.addWidget(self.log)
        footer = QHBoxLayout()
        footer.addWidget(label("En NandiOS los programas se instalan desde el <b>Centro de Programas</b>, sin "
                               "archivos .exe.", css_class="muted"), 1)
        footer.addWidget(button("Abrir el Centro de Programas", lambda: self.store_search(self.name)))
        footer.addWidget(button("Cerrar", self.close))
        root.addLayout(footer)

    # ----------------------------------------------------------- cards
    def answer(self, text: str, action: str) -> None:
        frame, c = card("hero")
        c.setContentsMargins(26, 22, 26, 22)
        c.addWidget(label("La versión para NandiOS", "cardTitle"))
        c.addWidget(label(text))
        kind, _, target = action.partition(":")
        row = QHBoxLayout()
        if kind == "office":
            # the office suite chosen at install time (LibreOffice or the Craft apps), whichever is there
            options = {"writer": [["libreoffice", "--writer"], ["wordcraft"]],
                       "calc": [["libreoffice", "--calc"], ["gridcraft"]],
                       "impress": [["libreoffice", "--impress"], ["deckcraft"]],
                       "pdf": [["okular"], ["pdfcraft"], ["libreoffice", "--draw"]],
                       "mail": [["mailcraft"], ["thunderbird"]]}.get(target, [])
            found = next((cmd for cmd in options if shutil.which(cmd[0])), None)
            if found:
                row.addWidget(button("Abrir", lambda _=False, c=found: (launch(self, c), self.close()), "primary"))
            elif target != "mail":
                row.addWidget(button("Instalar LibreOffice", lambda: self.install(
                    ["pkexec", "pacman", "-S", "--needed", "--noconfirm", "libreoffice-fresh",
                     "libreoffice-fresh-es"]), "primary"))
        elif kind == "open":
            row.addWidget(button("Abrir", lambda: self.open_cmd(target), "primary"))
        elif kind == "flatpak":
            row.addWidget(button("Instalar", lambda: self.install(["flatpak", "install", "-y", "--noninteractive",
                                                                  "flathub", target]), "primary"))
            row.addWidget(button("Ver en el Centro", lambda: self.store_page(target)))
        elif kind == "pacman":
            row.addWidget(button("Instalar", lambda: self.install(["pkexec", "pacman", "-S", "--needed",
                                                                  "--noconfirm", target]), "primary"))
        row.addStretch(1)
        if kind != "info":
            c.addLayout(row)
        self.lay.addWidget(frame)

    def search_card(self) -> None:
        frame, c = card("hero")
        c.setContentsMargins(26, 22, 26, 22)
        c.addWidget(label("Buscando la versión para NandiOS en el Centro de Programas y en los programas de NandiOS…",
                          "cardTitle"))
        self.results = QVBoxLayout()
        c.addLayout(self.results)
        self.lay.addWidget(frame)
        self.search_title = c.itemAt(0).widget()
        self.searcher = Searcher()
        self.searcher.done.connect(self.found)
        self.searcher.start(self.name, os.path.basename(self.path))

    def found(self, result) -> None:
        term, flat, repo = result
        self.search_term = term
        if not flat and not repo:
            self.search_title.setText("No encontramos una versión para NandiOS")
            self.results.addWidget(label(
                f"Buscamos «{term}» en el Centro de Programas y en los programas de Arch y NandiOS. Probá "
                "buscarlo con otro nombre en el Centro de Programas, o abrirlo con la opción de abajo.", css_class="muted"))
            row = QHBoxLayout()
            row.addWidget(button("Buscar en el Centro", lambda: self.store_search(term), "primary"))
            row.addStretch(1)
            self.results.addLayout(row)
            return
        self.search_title.setText("Encontramos esto para NandiOS")
        if flat:
            self.results.addWidget(label("En el Centro de Programas", css_class="muted"))
            for name, app_id, desc in flat:
                row = QHBoxLayout()
                row.addWidget(label(f"<b>{name}</b><br><span style='color:{STEEL}'>{desc}</span>"), 1)
                row.addWidget(button("Ver en el Centro", lambda _=False, a=app_id: self.store_page(a)))
                row.addWidget(button("Instalar", lambda _=False, a=app_id: self.install(
                    ["flatpak", "install", "-y", "--noninteractive", "flathub", a]), "primary"))
                self.results.addLayout(row)
        if repo:
            self.results.addWidget(label("En los programas de Arch y NandiOS", css_class="muted"))
            for name, pkg, desc in repo:
                row = QHBoxLayout()
                row.addWidget(label(f"<b>{name}</b><br><span style='color:{STEEL}'>{desc}</span>"), 1)
                if installed_pkg(pkg):
                    row.addWidget(label(f"<span style='color:{STEEL}'>Ya lo tenés: buscalo en el menú</span>"))
                else:
                    row.addWidget(button("Instalar", lambda _=False, p=pkg: self.install(
                        ["pkexec", "pacman", "-S", "--needed", "--noconfirm", p]), "primary"))
                self.results.addLayout(row)

    def wine_card(self) -> None:
        frame, c = card()
        c.addWidget(label("Probar abrirlo igual", "cardTitle"))
        has_wine = bool(shutil.which("wine"))
        c.addWidget(label(
            "Muchos programas de Windows funcionan en NandiOS con Wine, pero no todos. Si es un juego, "
            "conviene instalarlo desde Steam, Heroic o Lutris (Modo juegos)." if has_wine else
            "Para abrir programas de Windows hace falta Wine (unos 500 MB). Se instala una sola vez.",
            css_class="muted"))
        row = QHBoxLayout()
        if has_wine:
            row.addWidget(button("Abrir con Wine", self.open_wine))
        else:
            row.addWidget(button("Instalar Wine", lambda: self.install(
                ["pkexec", "pacman", "-S", "--needed", "--noconfirm", "wine-staging", "winetricks"])))
        row.addStretch(1)
        c.addLayout(row)
        self.lay.addWidget(frame)

    # ---------------------------------------------------------- actions
    def store_page(self, app_id: str) -> None:
        """The app's page in the Centro de Programas."""
        launch(self, ["nandios-programas", "--open", app_id], ["plasma-discover", f"appstream://{app_id}"])

    def store_search(self, term: str) -> None:
        launch(self, ["nandios-programas", "--search", term], ["plasma-discover", "--search", term])

    def open_cmd(self, cmd: str) -> None:
        parts = cmd.split()
        if launch(self, parts):
            self.close()

    def open_wine(self) -> None:
        if self.path.lower().endswith(".msi"):
            QProcess.startDetached("wine", ["msiexec", "/i", self.path])
        else:
            QProcess.startDetached("wine", [self.path])
        self.close()

    def install(self, cmd: list[str]) -> None:
        if self.proc:
            return
        self.log.clear()
        self.log.show()
        self.log.appendPlainText("Instalando…")
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyRead.connect(lambda: self.log.appendPlainText(
            bytes(self.proc.readAll()).decode(errors="replace").rstrip()))
        self.proc.finished.connect(self.installed)
        self.proc.start(cmd[0], cmd[1:])

    def installed(self, code: int, _status) -> None:
        self.proc.deleteLater()
        self.proc = None
        if code == 0:
            QMessageBox.information(self, "Listo", "Se instaló. Lo encontrás en el menú de inicio.")
            self.close()
        else:
            self.log.appendPlainText("No se pudo instalar.")


def main() -> int:
    app = make_app(APP_ID, sys.argv)
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        print("uso: nandios-exe ARCHIVO.exe")
        return 2
    w = ExeWindow(os.path.abspath(sys.argv[1]))
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
