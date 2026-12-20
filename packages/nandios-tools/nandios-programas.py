#!/usr/bin/env python3
"""Centro de Programas: instalar programas sin saber de Linux.

Un buscador, categorías en criollo y un solo botón por programa (Instalar /
Abrir / Quitar). Nadie ve las palabras "Flatpak" ni "repositorio".

V1: los programas salen de Flathub. V2: también salen los programas de los
repositorios de NandiOS/Arch (catálogo AppStream de archlinux-appstream-data) y
los que distribuimos en el repo [nandios] (de otros autores); se instalan con un ayudante de polkit que solo hace
`pacman -S --needed` y `pacman -Rns` (nunca `-Sy`). Si un programa está en los
dos lados, se muestra una sola vez. Los datos (nombre, resumen, ícono,
categoría, licencia, capturas) se leen del AppStream que Flatpak ya bajó a esta
PC: no se consulta ninguna API en cada búsqueda, y las capturas se cargan desde
el servidor de Flathub solo al abrir la ficha (nunca se copian). El programa en
sí lo baja Flatpak directo de Flathub: este centro no distribuye nada.
Instalar no pide contraseña a los administradores (regla de polkit de Flatpak).
Ver docs/30-centro-de-programas.md.
"""
import gzip
import json
import os
import re
import shutil
import sys
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, "/usr/lib/nandios")
from nandiui import (  # noqa: E402
    GOLD, NAVY_BORDER, NAVY_MEDIUM, STEEL, WARN_AMBER, WHITE, button, card, header, label, make_app, scrollable,
)
from PySide6.QtCore import QObject, QProcess, QSize, Qt, QThread, QTimer, QUrl, Signal  # noqa: E402
from PySide6.QtGui import QIcon, QPixmap  # noqa: E402
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QStackedWidget,
    QVBoxLayout, QWidget,
)

APP_ID = "nandios-programas"
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "nandios" / "programas-index-v3.json"
HELPER = "/usr/lib/nandios/nandios-programas-helper"
REMOTE_URL = "https://dl.flathub.org/repo/flathub.flatpakrepo"
PAGE = 40                                   # programs shown at a time

STYLE = f"""
QLineEdit {{ background: #0F1A25; border: 1px solid {NAVY_BORDER}; border-radius: 10px; padding: 12px 16px; font-size: 16px; }}
QLineEdit:focus {{ border-color: {GOLD}; }}
QPushButton#side {{ background: transparent; border: none; border-radius: 8px; padding: 10px 12px; text-align: left; color: {WHITE}; font-weight: 500; }}
QPushButton#side:hover {{ background: {NAVY_MEDIUM}; }}
QPushButton#side:checked {{ background: {NAVY_MEDIUM}; color: {GOLD}; font-weight: 600; }}
QFrame#sidebar {{ background: transparent; border: none; border-right: 1px solid {NAVY_BORDER}; }}
QPushButton#remove {{ color: {STEEL}; }}
QLabel#tag {{ background: {NAVY_MEDIUM}; border: 1px solid {NAVY_BORDER}; border-radius: 8px; padding: 2px 8px; color: {STEEL}; font-size: 12px; }}
QLabel#tagwarn {{ background: {NAVY_MEDIUM}; border: 1px solid {WARN_AMBER}; border-radius: 8px; padding: 2px 8px; color: {WARN_AMBER}; font-size: 12px; }}
"""

# (nombre en criollo, categorías freedesktop que entran, nombres de ícono del tema)
CATEGORIES = [
    ("Internet", {"Network"}, ("applications-internet", "internet-web-browser", "network-workgroup")),
    ("Música y video", {"AudioVideo", "Audio", "Video"}, ("applications-multimedia", "applications-music", "video-x-generic")),
    ("Fotos y diseño", {"Graphics"}, ("applications-graphics", "applications-other", "image-x-generic")),
    ("Oficina", {"Office"}, ("applications-office", "x-office-document")),
    ("Juegos", {"Game"}, ("applications-games", "input-gaming")),
    ("Estudio", {"Education", "Science"}, ("applications-education", "applications-science", "accessories-dictionary")),
    ("Programación", {"Development"}, ("applications-development", "utilities-terminal")),
    ("Herramientas", {"Utility", "System"}, ("applications-utilities", "preferences-system", "configure")),
]
HOME, MINE = 100, 101                         # vistas especiales de la barra lateral (QButtonGroup no admite ids negativos)

# Recomendados por NANDI (solo salen los que existen en el catálogo)
RECOMMENDED = [
    "org.mozilla.firefox", "com.google.Chrome", "org.videolan.VLC", "org.libreoffice.LibreOffice",
    "com.spotify.Client", "com.discordapp.Discord", "org.telegram.desktop", "com.valvesoftware.Steam",
    "org.gimp.GIMP", "com.obsproject.Studio", "org.kde.kdenlive", "org.audacityteam.Audacity",
    "org.inkscape.Inkscape", "org.kde.krita", "org.mozilla.thunderbird", "org.qbittorrent.qBittorrent",
    "com.bitwarden.desktop", "org.blender.Blender", "us.zoom.Zoom", "com.heroicgameslauncher.hgl",
    "pkg:doublecmd-qt6",
]

# Programas de los repos de Arch cuyo texto viene solo en inglés: se muestran en español.
# paquete -> (resumen, descripción)
TEXTOS_ES = {
    "doublecmd-qt6": (
        "Explorador de archivos con dos paneles, para copiar y mover entre carpetas",
        "Muestra dos carpetas lado a lado: arrastrás o copiás de una a la otra sin abrir ventanas nuevas.\n\n"
        "• Pestañas, renombrar muchos archivos juntos y comparar o sincronizar carpetas.\n"
        "• Se conecta a servidores FTP y SFTP, y trae su propio editor de texto.\n"
        "• Se maneja con teclado, mouse o los dos, y funciona igual en Windows y en NandiOS.",
    ),
}

# Programas que distribuimos en el repo [nandios] (que no trae AppStream). NO son
# de NANDI: cada uno muestra a sus verdaderos autores (docs/10, "Autoría").
# (paquete, nombre, resumen, categoría freedesktop, id del .desktop, autor, licencia, ícono del tema)
ARTCRAFT = "ArtCraft (proyecto independiente)"
REPO_APPS = [
    ("wordcraft-bin", "WordCraft", "Procesador de textos, abre y guarda archivos de Word", "Office",
     "ai.storyteller.wordcraft", ARTCRAFT, "MIT o Apache-2.0", "x-office-document"),
    ("gridcraft-bin", "GridCraft", "Planillas de cálculo, compatibles con Excel", "Office",
     "ai.storyteller.gridcraft", ARTCRAFT, "MIT o Apache-2.0", "x-office-spreadsheet"),
    ("deckcraft-bin", "DeckCraft", "Presentaciones, compatibles con PowerPoint", "Office",
     "ai.storyteller.deckcraft", ARTCRAFT, "MIT o Apache-2.0", "x-office-presentation"),
    ("pdfcraft-bin", "PdfCraft", "Leer, firmar, completar y ordenar PDFs", "Office",
     "ai.storyteller.pdfcraft", ARTCRAFT, "MIT o Apache-2.0", "application-pdf"),
    ("mailcraft-bin", "MailCraft", "Correo, calendario y contactos", "Office",
     "io.github.billsecond.mailcraft", "UCSLabs", "MIT o Apache-2.0", "mail-message"),
    ("localsend-bin", "LocalSend", "Pasá archivos entre tu PC y tu celular, sin cables ni internet", "Network",
     "localsend", "Proyecto LocalSend", "Apache-2.0", "network-wireless"),
    ("rustdesk-bin", "RustDesk", "Control remoto: dejá que soporte técnico vea tu pantalla", "Network",
     "rustdesk", "Proyecto RustDesk", "AGPL-3.0", "preferences-desktop-remote-desktop"),
]
REPO_ORDER = [f"pkg:{p[0]}" for p in REPO_APPS]


def repo_entries() -> list[dict]:
    return [{
        "id": f"pkg:{pkg}", "src": "pacman", "pkg": pkg, "name": name, "summary": summ, "dev": dev,
        "license": lic, "cats": [cat], "kw": [], "icon": "", "icon_dir": "", "stock": theme, "desktop": desk,
        "desc": "", "shot": "", "twin": "", "cid": pkg, "nandi": True,
    } for pkg, name, summ, cat, desk, dev, lic, theme in REPO_APPS]


# ------------------------------------------------------------- catálogo (AppStream local)
def appstream_dirs() -> list[Path]:
    env = os.environ.get("NANDIOS_APPSTREAM_DIR")
    if env:
        return [Path(env)]
    return [Path("/var/lib/flatpak/appstream/flathub/x86_64/active"),
            Path.home() / ".local/share/flatpak/appstream/flathub/x86_64/active"]


def appstream_file() -> Path | None:
    for d in appstream_dirs():
        if (d / "appstream.xml.gz").is_file():
            return d / "appstream.xml.gz"
    return None


def arch_files() -> list[Path]:
    """Catálogo AppStream de los repos de Arch (paquete archlinux-appstream-data)."""
    env = os.environ.get("NANDIOS_ARCH_DIR")
    bases = [Path(env)] if env else [Path("/usr/share/swcatalog"), Path("/usr/share/app-info")]
    files: list[Path] = []
    for b in bases:
        for sub in ("xml", "xmls"):
            files += sorted((b / sub).glob("*.xml.gz"))
    return files


def plain(text: str) -> str:
    """Sin tildes y en minúsculas, para buscar «camara» y encontrar «Cámara»."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
ES = ("es-AR", "es_AR", "es", "es-419", "es_419", "es-ES", "es_ES", "es-MX", "es_MX")


def pick(elems) -> str:
    """El texto en español si lo hay, si no el original."""
    best, rank = "", 99
    for e in elems:
        lang = e.get(XML_LANG)
        r = 50 if lang is None else ES.index(lang) if lang in ES else 99
        if r < rank and (e.text or "").strip():
            best, rank = (e.text or "").strip(), r
    return best


def description(comp) -> str:
    best, rank = None, 99
    for d in comp.findall("description"):
        lang = d.get(XML_LANG)
        r = 50 if lang is None else ES.index(lang) if lang in ES else 99
        if r < rank:
            best, rank = d, r
    if best is None:
        return ""
    parts = []
    for child in best:
        text = " ".join("".join(child.itertext()).split())
        if child.tag == "p" and text:
            parts.append(text)
        elif child.tag in ("ul", "ol"):
            parts.extend("• " + " ".join("".join(li.itertext()).split()) for li in child.findall("li"))
    return "\n\n".join(parts)[:1800]


def parse_component(comp, origin: str = "", base: Path | None = None) -> dict | None:
    """Un programa del catálogo. `origin`/`base` solo vienen del catálogo de Arch."""
    if comp.get("type") not in ("desktop-application", "desktop"):
        return None
    raw_id = (comp.findtext("id") or "").strip()
    cid = raw_id
    pkg = ""
    if origin:                                         # repos de Arch: se instala con pacman
        pkg = (comp.findtext("pkgname") or "").strip()
        if not pkg or pkg.startswith(("nandios-", "nandi-")):
            return None
    else:
        for b in comp.findall("bundle"):               # the real Flatpak id: "app/ID/x86_64/stable"
            parts = (b.text or "").strip().split("/")
            if b.get("type") == "flatpak" and len(parts) == 4 and parts[0] == "app":
                cid = parts[1]
                break
    name = pick(comp.findall("name"))
    if not cid or not name:
        return None
    icon, stock = "", ""
    for ic in comp.findall("icon"):
        if ic.get("type") == "cached" and (ic.text or "").strip() and not icon:
            icon = ic.text.strip()
        elif ic.get("type") == "stock" and (ic.text or "").strip():
            stock = ic.text.strip()
    dev = pick(comp.findall("developer_name") or comp.findall("developer/name"))
    shots = [(int(i.get("width") or 0), (i.text or "").strip())
             for i in comp.findall("screenshots/screenshot/image") if i.get("type") == "thumbnail" and i.text]
    if not shots:
        shots = [(752, (i.text or "").strip())
                 for i in comp.findall("screenshots/screenshot/image") if i.get("type") == "source" and i.text]
    shot = ""
    if shots:
        shots.sort(key=lambda s: abs(s[0] - 752))
        shot = shots[0][1]
    kws = [(k.text or "").strip() for k in comp.findall("keywords/keyword") if k.get(XML_LANG) in (None, *ES)]
    desktop = ""
    for l in comp.findall("launchable"):
        if l.get("type") == "desktop-id" and (l.text or "").strip():
            desktop = l.text.strip().removesuffix(".desktop")
            break
    return {
        "id": f"pkg:{pkg}" if pkg else cid, "src": "pacman" if pkg else "flatpak", "pkg": pkg,
        "name": name, "summary": pick(comp.findall("summary")), "dev": dev,
        "license": (comp.findtext("project_license") or "").strip(),
        "cats": [(c.text or "").strip() for c in comp.findall("categories/category")],
        "kw": kws[:12], "icon": icon, "stock": stock, "desktop": desktop,
        "icon_dir": str(base / "icons" / origin) if origin and base else "",
        "desc": description(comp), "shot": shot, "twin": "",
        "cid": (raw_id or cid).removesuffix(".desktop").lower(),
    }


def read_components(path: Path, arch: bool) -> list[dict]:
    apps: list[dict] = []
    origin = ""
    base = path.parent.parent
    with gzip.open(path, "rb") as fh:
        for ev, el in ET.iterparse(fh, events=("start", "end")):
            if ev == "start":
                if el.tag == "components":
                    origin = el.get("origin") or ""
                continue
            if el.tag != "component":
                continue
            app = parse_component(el, origin, base) if arch else parse_component(el)
            el.clear()
            if app:
                apps.append(app)
    return apps


def build_index(flathub: Path | None, arch: list[Path]) -> list[dict]:
    flat: list[dict] = []
    seen: set[str] = set()
    for a in (read_components(flathub, False) if flathub else []):
        if a["id"] not in seen:
            seen.add(a["id"])
            flat.append(a)
    by_cid = {a["id"].lower(): a for a in flat}
    by_name = {plain(a["name"]): a for a in flat if len(a["name"]) >= 4}
    pac: list[dict] = []
    seen_pkg: set[str] = set()
    for f in arch:
        for a in read_components(f, True):
            if a["pkg"] in seen_pkg:
                continue
            seen_pkg.add(a["pkg"])
            twin = by_cid.get(a["cid"]) or by_name.get(plain(a["name"]))
            if twin and not twin["twin"]:              # the same program on both sides
                twin["twin"], a["twin"] = a["id"], twin["id"]
            if a["pkg"] in TEXTOS_ES:
                a["summary"], a["desc"] = TEXTOS_ES[a["pkg"]]
            pac.append(a)
    apps = flat + pac
    apps.sort(key=lambda a: plain(a["name"]))
    return apps


def source_key() -> str:
    flathub = appstream_file()
    parts = []
    for p in ([flathub] if flathub else []) + arch_files():
        st = p.stat()
        parts.append(f"{p}:{int(st.st_mtime)}:{st.st_size}")
    return "|".join(parts)


def load_index() -> list[dict]:
    flathub, arch = appstream_file(), arch_files()
    if flathub is None and not arch:
        return []
    key = source_key()
    try:
        data = json.loads(CACHE.read_text(encoding="utf-8"))
        if data.get("key") == key:
            return data["apps"]
    except (OSError, ValueError, KeyError):
        pass
    apps = build_index(flathub, arch)
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps({"key": key, "apps": apps}, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return apps


def icon_path(app: dict) -> str:
    if not app["icon"]:
        return ""
    if app.get("icon_dir"):
        base, sizes = Path(app["icon_dir"]), ("128x128", "64x64", "48x48")
    else:
        path = appstream_file()
        if not path:
            return ""
        base, sizes = path.parent / "icons", ("128x128", "64x64")
    for size in sizes:
        p = base / size / app["icon"]
        if p.is_file():
            return str(p)
    return ""


def is_proprietary(app: dict) -> bool:
    lic = app["license"].lower()
    return "proprietary" in lic or "commercial" in lic or (lic == "" and app["src"] == "flatpak")


def hidden_twins(apps: list[dict], installed: set[str]) -> set[str]:
    """Un programa que está en Flathub y en Arch se muestra una sola vez: el de Flathub,
    salvo que ya tengas instalado el de Arch (así nunca dice «Instalar» sobre algo instalado)."""
    by_id = {a["id"]: a for a in apps}
    hide: set[str] = set()
    for a in apps:
        t = a["twin"]
        if not t or t not in by_id:
            continue
        if a["src"] == "pacman":
            if not (a["id"] in installed and t not in installed):
                hide.add(a["id"])
        elif t in installed and a["id"] not in installed:
            hide.add(a["id"])
    return hide


def search(apps: list[dict], query: str, cat: int) -> list[dict]:
    q = plain(query.strip())
    wanted = CATEGORIES[cat][1] if 0 <= cat < len(CATEGORIES) else None
    scored = []
    for a in apps:
        if wanted and not wanted & set(a["cats"]):
            continue
        if not q:
            scored.append((0, a))
            continue
        name = plain(a["name"])
        if name.startswith(q):
            scored.append((0, a))
        elif q in name:
            scored.append((1, a))
        elif any(q in plain(k) for k in a["kw"]) or q in plain(a["summary"]) or q in plain(a["id"].lower()):
            scored.append((2, a))
    scored.sort(key=lambda s: s[0])
    return [a for _s, a in scored]


def find_app(apps: list[dict], ref: str) -> dict | None:
    """`appstream://ID`, `ID`, `ID.desktop` o nombre del paquete."""
    r = ref.strip().removeprefix("appstream://").removeprefix("appstream:").strip("/").removesuffix(".desktop").lower()
    if not r:
        return None
    for a in apps:
        if r in (a["id"].lower(), a["cid"], a["pkg"].lower()):
            return a
    return None


# ------------------------------------------------------------- instalar y quitar
def friendly(out: str) -> str:
    t = out.lower()
    if "err:lock" in t:
        return "NandiOS se está actualizando o instalando otra cosa. Esperá un momento y probá de nuevo."
    if "err:update" in t:
        return "Este programa necesita que actualices NandiOS primero. Abrí «NandiOS Update», actualizá y probá de nuevo."
    if "err:deps" in t or "err:system" in t:
        return "Este programa es parte de NandiOS y otros programas lo necesitan, así que no se puede quitar."
    if "err:conflict" in t:
        return "Este programa choca con otro que ya tenés instalado."
    if "err:notfound" in t or "err:bad" in t:
        return "Este programa ya no está disponible. Actualizá NandiOS e intentá de nuevo."
    if "dismissed" in t:
        return "No se pudo autorizar. Para instalar o quitar este programa hay que poner tu contraseña."
    if any(s in t for s in ("could not resolve", "unable to load summary", "network", "timeout", "timed out",
                            "no se pudo conectar", "temporary failure")):
        return "No hay conexión con internet (o el servidor no responde). Revisá tu conexión y probá de nuevo."
    if "no space left" in t or "err:space" in t:
        return "No queda espacio en el disco. Liberá espacio y probá de nuevo."
    if "not authorized" in t or "permission denied" in t:
        return "El sistema no te dejó instalar esto. Pedí asistencia técnica."
    if "no remote refs found" in t or "nothing matches" in t:
        return "Este programa ya no está disponible. Actualizá el catálogo e intentá de nuevo."
    return "No se pudo completar. Probá de nuevo; si sigue igual, pedí asistencia técnica."


class Index(QThread):
    done = Signal(list)

    def run(self) -> None:
        try:
            self.done.emit(load_index())
        except Exception:                              # corrupted file: show "no catalog"
            self.done.emit([])


class Worker(QObject):
    """One job at a time: installed list, install, remove (Flatpak or pacman), catalog refresh."""
    installed_changed = Signal(set)
    job_done = Signal(str, str, bool, str)    # app id, "install"|"remove"|"refresh", ok, output
    busy_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.queue: list[tuple[str, str]] = []
        self.current: tuple[str, str] | None = None
        self.proc: QProcess | None = None
        self.flat_ids: set[str] = set()

    def state(self) -> dict[str, str]:
        return {i: k for i, k in ([self.current] if self.current else []) + self.queue}

    def installed(self) -> None:
        """Flatpak first, then pacman; emits the union (pacman ids are «pkg:NAME»)."""
        if not shutil.which("flatpak"):
            self._flat_done(None)
            return
        p = QProcess(self)
        p.finished.connect(lambda *_a, p=p: self._flat_done(p))
        p.start("flatpak", ["list", "--app", "--columns=application"])

    def _flat_done(self, p: QProcess | None) -> None:
        ids: set[str] = set()
        if p is not None:
            out = bytes(p.readAllStandardOutput()).decode(errors="replace")
            p.deleteLater()
            ids = {l.strip() for l in out.splitlines() if l.strip() and l.strip() != "Application ID"}
        self.flat_ids = ids
        if not shutil.which("pacman"):
            self.installed_changed.emit(set(ids))
            return
        q = QProcess(self)
        q.finished.connect(lambda *_a, q=q: self._pac_done(q))
        q.start("pacman", ["-Qq"])

    def _pac_done(self, q: QProcess) -> None:
        out = bytes(q.readAllStandardOutput()).decode(errors="replace")
        q.deleteLater()
        self.installed_changed.emit(self.flat_ids | {f"pkg:{l.strip()}" for l in out.splitlines() if l.strip()})

    def add(self, app_id: str, kind: str) -> None:
        if any(i == app_id for i, _k in ([self.current] if self.current else []) + self.queue):
            return
        self.queue.append((app_id, kind))
        self.busy_changed.emit()
        self._next()

    def _next(self) -> None:
        if self.current or not self.queue:
            return
        self.current = self.queue.pop(0)
        app_id, kind = self.current
        prog = "flatpak"
        if app_id.startswith("pkg:"):                  # programa de los repos: ayudante con contraseña (polkit)
            prog, args = "pkexec", [HELPER, kind, app_id[4:]]
        elif kind == "install":
            args = ["install", "--system", "-y", "--noninteractive", "flathub", app_id]
        elif kind == "remove":
            args = ["uninstall", "--system", "-y", "--noninteractive", app_id]
        else:                                          # refresh: catalog + make sure Flathub is configured
            args = ["remote-add", "--system", "--if-not-exists", "flathub", REMOTE_URL]
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.finished.connect(self._finished)
        self.proc.errorOccurred.connect(lambda _e: self._finished(127, QProcess.NormalExit))
        self.proc.start(prog, args)

    def _finished(self, code: int, _status) -> None:
        if not self.current or not self.proc:
            return
        app_id, kind = self.current
        out = bytes(self.proc.readAllStandardOutput()).decode(errors="replace")
        self.proc.deleteLater()
        self.proc = None
        if app_id.startswith("pkg:") and code in (126, 127):   # cancelled the password / no pkexec
            out += "\ndismissed"
        if kind == "refresh" and code == 0:            # second step: pull the catalog itself
            q = QProcess(self)
            q.setProcessChannelMode(QProcess.MergedChannels)
            q.finished.connect(lambda c, _s, q=q: self._refresh_done(q, c, app_id))
            q.start("flatpak", ["update", "--system", "--appstream", "-y", "--noninteractive"])
            self.proc = q
            return
        self._complete(app_id, kind, code == 0, out)

    def _refresh_done(self, q: QProcess, code: int, app_id: str) -> None:
        out = bytes(q.readAllStandardOutput()).decode(errors="replace")
        q.deleteLater()
        self.proc = None
        self._complete(app_id, "refresh", code == 0, out)

    def _complete(self, app_id: str, kind: str, ok: bool, out: str) -> None:
        self.current = None
        self.job_done.emit(app_id, kind, ok, out)
        self.busy_changed.emit()
        self.installed()
        self._next()


def theme_icon(*names: str) -> QIcon:
    for n in names:
        if n and QIcon.hasThemeIcon(n):
            return QIcon.fromTheme(n)
    return QIcon()


# ------------------------------------------------------------- pantalla
class Window(QWidget):
    def __init__(self, start: dict | None = None) -> None:
        super().__init__()
        self.setStyleSheet(STYLE)
        self.setWindowTitle("Centro de Programas")
        self.setWindowIcon(QIcon.fromTheme("system-software-install", QIcon.fromTheme("nandios-logo")))
        self.resize(1180, 740)
        self.start = start or {}
        self.apps: list[dict] = []
        self.by_id: dict[str, dict] = {}
        self.installed: set[str] = set()
        self.cat = HOME
        self.limit = PAGE
        self.detail_id = ""
        self.message = ""
        self.loading = True
        self.net = QNetworkAccessManager(self)
        self.worker = Worker()
        self.worker.installed_changed.connect(self.on_installed)
        self.worker.job_done.connect(self.on_job)
        self.worker.busy_changed.connect(self.render)

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 16)
        root.setSpacing(12)
        root.addLayout(header("Centro de Programas", "Programas gratis para tu PC: buscá, tocá Instalar y listo.",
                              "system-software-install"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscá un programa… por ejemplo «fotos», «música», «Zoom»")
        self.search.setClearButtonEnabled(True)
        self.timer = QTimer(self, singleShot=True, interval=220)
        self.timer.timeout.connect(self.new_query)
        self.search.textChanged.connect(lambda _t: self.timer.start())
        root.addWidget(self.search)

        body = QHBoxLayout()
        body.setSpacing(16)
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(210)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 12, 0)
        sl.setSpacing(2)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        entries = [("Inicio", HOME, ("go-home", "user-home")),
                   ("Mis programas", MINE, ("applications-all", "view-list-icons", "folder-download"))]
        entries += [(c[0], i, c[2]) for i, c in enumerate(CATEGORIES)]
        for n, (name, ident, icons) in enumerate(entries):
            b = QPushButton(name)
            b.setObjectName("side")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setIcon(theme_icon(*icons))
            b.setIconSize(QSize(22, 22))
            b.setChecked(ident == HOME)
            self.group.addButton(b, ident)
            sl.addWidget(b)
            if n == 1:                                 # a thin gap between the shortcuts and the categories
                sl.addSpacing(10)
        sl.addStretch(1)
        self.group.idClicked.connect(self.on_cat)
        body.addWidget(side)

        self.pages = QStackedWidget()
        self.list_body = QWidget()
        self.list_lay = QVBoxLayout(self.list_body)
        self.list_lay.setContentsMargins(0, 0, 8, 0)
        self.list_lay.setSpacing(10)
        self.pages.addWidget(scrollable(self.list_body))
        self.detail_body = QWidget()
        self.detail_lay = QVBoxLayout(self.detail_body)
        self.detail_lay.setContentsMargins(0, 0, 8, 0)
        self.detail_lay.setSpacing(10)
        self.pages.addWidget(scrollable(self.detail_body))
        body.addWidget(self.pages, 1)
        root.addLayout(body, 1)

        foot = QHBoxLayout()
        self.foot = label("", css_class="muted")
        foot.addWidget(self.foot, 1)
        foot.addWidget(button("Buscar programas nuevos", self.refresh_catalog))
        root.addLayout(foot)

        self.load()

    # --- datos
    def load(self) -> None:
        self.loading = True
        self.render()
        self.index = Index()
        self.index.done.connect(self.on_index)
        self.index.start()
        self.worker.installed()

    def on_index(self, apps: list) -> None:
        self.loading = False
        have = {a["id"] for a in apps}
        self.apps = sorted(apps + [n for n in repo_entries() if n["id"] not in have], key=lambda a: plain(a["name"]))
        self.by_id = {a["id"]: a for a in self.apps}
        if not any(a["src"] == "flatpak" for a in apps) and shutil.which("flatpak") \
                and not getattr(self, "tried_refresh", False):
            self.tried_refresh = True           # first run: the Flathub catalog is not on this PC yet
            self.message = "Preparando el catálogo por primera vez… puede tardar un minuto."
            self.worker.add("catalogo", "refresh")
        self.apply_start()
        self.render()

    def apply_start(self) -> None:
        """Lo que pidió quien nos abrió: `--search texto` o `--open ID` (ayudante de .exe, bienvenida)."""
        st, self.start = self.start, {}
        if st.get("search"):
            self.search.setText(st["search"])
        elif st.get("open"):
            app = find_app(self.apps, st["open"])
            if app:
                self.detail_id = app["id"]
            else:
                self.search.setText(st["open"].removeprefix("appstream://").removesuffix(".desktop"))

    def on_installed(self, ids: set) -> None:
        self.installed = ids
        self.render()

    def refresh_catalog(self) -> None:
        self.message = "Buscando programas nuevos…"
        self.worker.add("catalogo", "refresh")
        self.render()

    def on_job(self, app_id: str, kind: str, ok: bool, out: str) -> None:
        if kind == "refresh":
            if ok:
                self.message = "Catálogo al día."
                self.load()
            else:
                self.message = friendly(out)
            self.render()
            return
        name = self.by_id.get(app_id, {}).get("name", app_id)
        if ok:
            self.message = f"{name}: " + ("ya está instalado." if kind == "install" else "se quitó.")
        else:
            self.message = f"{name}: {friendly(out)}"
        self.render()

    # --- navegación
    def on_cat(self, cat: int) -> None:
        self.cat = cat
        self.search.blockSignals(True)                 # choosing a section leaves the search
        self.search.clear()
        self.search.blockSignals(False)
        self.new_query()

    def new_query(self) -> None:
        self.limit = PAGE
        self.detail_id = ""
        self.render()

    def open_detail(self, app_id: str) -> None:
        self.detail_id = app_id
        self.render()

    def back(self) -> None:
        self.detail_id = ""
        self.render()

    # --- dibujo
    @staticmethod
    def clear(lay: QVBoxLayout) -> None:
        while lay.count():
            item = lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                Window.clear(item.layout())

    def visible_apps(self) -> list[dict]:
        hide = hidden_twins(self.apps, self.installed)
        return [a for a in self.apps if a["id"] not in hide]

    def render(self) -> None:
        if self.detail_id and self.detail_id in self.by_id:
            self.pages.setCurrentIndex(1)
            self.render_detail(self.by_id[self.detail_id])
        else:
            self.pages.setCurrentIndex(0)
            self.render_list()
        self.foot.setText(self.message or (f"{len(self.visible_apps())} programas disponibles." if self.apps else ""))

    def render_list(self) -> None:
        self.clear(self.list_lay)
        lay = self.list_lay
        if self.loading:
            lay.addWidget(label("Cargando programas…", "big"))
            lay.addStretch(1)
            return
        if not self.apps:
            fr, inner = card()
            inner.addWidget(label("Todavía no hay catálogo en esta PC", "cardTitle"))
            inner.addWidget(label("Conectate a internet y tocá «Buscar programas nuevos». La primera vez tarda un poco.",
                                  css_class="muted"))
            lay.addWidget(fr)
            lay.addStretch(1)
            return
        apps = self.visible_apps()
        q = self.search.text()
        if q.strip():
            found = search(apps, q, -1)
            lay.addWidget(label(f"Resultados · {len(found)}", "big"))
            if not found:
                lay.addWidget(label("No encontré nada con eso. Probá con otra palabra, por ejemplo «fotos» o «música».",
                                    css_class="muted"))
            self.add_grid(lay, found[: self.limit], more_of=len(found))
        elif self.cat == MINE:
            mine = [a for a in apps if a["id"] in self.installed]
            lay.addWidget(label(f"Mis programas · {len(mine)}", "big"))
            if not mine:
                lay.addWidget(label("Todavía no instalaste nada desde acá. Los que instales aparecen en esta lista.",
                                    css_class="muted"))
            self.add_grid(lay, mine[: self.limit], more_of=len(mine))
        elif self.cat == HOME:
            by = {a["id"]: a for a in apps}
            rec = [by[i] for i in RECOMMENDED if i in by]
            extra = [by[i] for i in REPO_ORDER if i in by]
            lay.addWidget(label("Recomendados por NANDI", "big"))
            self.add_grid(lay, rec)
            if extra:
                lay.addWidget(label("Oficina y conexión, de otros autores", "big"))
                self.add_grid(lay, extra)
            shown = {a["id"] for a in rec + extra}
            rest = [a for a in apps if a["id"] not in shown]
            lay.addWidget(label("Todos los programas", "big"))
            self.add_grid(lay, rest[: self.limit], more_of=len(rest))
        else:
            found = search(apps, "", self.cat)
            lay.addWidget(label(f"{CATEGORIES[self.cat][0]} · {len(found)}", "big"))
            self.add_grid(lay, found[: self.limit], more_of=len(found))
        lay.addStretch(1)

    def add_grid(self, lay: QVBoxLayout, apps: list[dict], more_of: int = 0) -> None:
        grid = QGridLayout()
        grid.setSpacing(10)
        for n, a in enumerate(apps):
            grid.addWidget(self.card(a), n // 2, n % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        lay.addLayout(grid)
        if more_of > self.limit and len(apps) >= self.limit:
            lay.addWidget(button("Mostrar más programas", self.more))

    def more(self) -> None:
        self.limit += PAGE
        self.render()

    def pixmap(self, app: dict, size: int) -> QPixmap:
        p = icon_path(app)
        pm = QPixmap(p) if p else QPixmap()               # JPEG XL needs qt6-imageformats; else the theme icon
        if pm.isNull():
            ic = theme_icon(app.get("stock", ""), "application-x-executable")
            pm = ic.pixmap(size, size)
        return pm.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)

    def actions(self, app: dict) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(6)
        job = self.worker.state().get(app["id"])
        if job:
            b = button("Instalando…" if job == "install" else "Quitando…", lambda: None)
            b.setEnabled(False)
            row.addWidget(b)
        elif app["id"] in self.installed:
            row.addWidget(button("Abrir", lambda _=False, a=app: self.run(a), "primary"))
            row.addWidget(button("Quitar", lambda _=False, i=app["id"]: self.worker.add(i, "remove"), "remove"))
        else:
            row.addWidget(button("Instalar", lambda _=False, i=app["id"]: self.worker.add(i, "install"), "primary"))
        return row

    def run(self, app: dict) -> None:
        if app["src"] == "flatpak":
            QProcess.startDetached("flatpak", ["run", app["id"]])
            return
        desk = app.get("desktop") or app["pkg"]
        if shutil.which("gtk-launch"):
            QProcess.startDetached("gtk-launch", [desk])
        elif shutil.which("kioclient"):
            QProcess.startDetached("kioclient", ["exec", f"{desk}.desktop"])
        else:
            QProcess.startDetached(app["pkg"], [])

    def card(self, app: dict) -> QFrame:
        fr = QFrame()
        fr.setObjectName("card")
        fr.setCursor(Qt.PointingHandCursor)
        fr.mousePressEvent = lambda _e, i=app["id"]: self.open_detail(i)
        lay = QHBoxLayout(fr)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(12)
        ic = QLabel()
        ic.setPixmap(self.pixmap(app, 56))
        ic.setFixedSize(56, 56)
        lay.addWidget(ic)
        text = QVBoxLayout()
        text.setSpacing(2)
        t = label(app["name"], "cardTitle", wrap=False)
        s = label(app["summary"], css_class="muted", wrap=False)
        s.setText(s.fontMetrics().elidedText(app["summary"], Qt.ElideRight, 190))
        text.addWidget(t)
        text.addWidget(s)
        lay.addLayout(text, 1)
        lay.addLayout(self.actions(app))
        return fr

    def render_detail(self, app: dict) -> None:
        self.clear(self.detail_lay)
        lay = self.detail_lay
        back = QHBoxLayout()
        back.addWidget(button("← Volver", self.back))
        back.addStretch(1)
        lay.addLayout(back)
        top = QHBoxLayout()
        top.setSpacing(18)
        ic = QLabel()
        ic.setPixmap(self.pixmap(app, 96))
        ic.setFixedSize(96, 96)
        top.addWidget(ic)
        text = QVBoxLayout()
        text.addWidget(label(app["name"], "title", wrap=False))
        if app["dev"]:
            text.addWidget(label(f"de {app['dev']}", css_class="muted"))
        text.addWidget(label(app["summary"], css_class="muted"))
        tags = QHBoxLayout()
        if is_proprietary(app):
            tags.addWidget(label("No es software libre", "tagwarn", wrap=False))
        elif app["license"]:
            tags.addWidget(label(f"Licencia libre: {app['license']}", "tag", wrap=False))
        tags.addStretch(1)
        text.addLayout(tags)
        top.addLayout(text, 1)
        lay.addLayout(top)
        acts = self.actions(app)
        acts.addStretch(1)
        lay.addLayout(acts)
        if app["shot"]:
            shot = QLabel("Cargando captura…")
            shot.setAlignment(Qt.AlignCenter)
            shot.setMinimumHeight(120)
            lay.addWidget(shot)
            self.load_shot(app, shot)
        if app["desc"]:
            lay.addWidget(label(app["desc"].replace("\n", "<br>")))
        if app["src"] == "pacman":
            lay.addWidget(label("Viene de los repositorios de NandiOS, sin costo. Al instalar o quitar te pide tu "
                                "contraseña. Se actualiza junto con el sistema (NandiOS Update).", css_class="muted"))
        else:
            lay.addWidget(label("Se instala desde Flathub, sin costo. Las capturas se cargan desde internet.",
                                css_class="muted"))
        lay.addStretch(1)

    def load_shot(self, app: dict, target: QLabel) -> None:
        reply = self.net.get(QNetworkRequest(QUrl(app["shot"])))

        def done() -> None:
            data = reply.readAll()
            reply.deleteLater()
            try:
                if reply.error() == reply.NetworkError.NoError:
                    pm = QPixmap()
                    pm.loadFromData(bytes(data))
                    if not pm.isNull():
                        target.setPixmap(pm.scaledToWidth(min(640, pm.width()), Qt.SmoothTransformation))
                        return
                target.setText("")
            except RuntimeError:                       # the page was rebuilt meanwhile
                pass
        reply.finished.connect(done)


def parse_args(argv: list[str]) -> dict:
    """`--search TEXTO`, `--open ID`, o lo que mande el escritorio (`appstream://ID`)."""
    out: dict = {}
    it = iter(argv)
    for a in it:
        if a == "--search":
            out["search"] = next(it, "")
        elif a == "--open":
            out["open"] = next(it, "")
        elif a.startswith("appstream:") or ("." in a and not a.startswith("-")):
            out["open"] = a
    return out


def main() -> int:
    app = make_app(APP_ID, sys.argv)
    app.setDesktopFileName("nandios-tienda")            # same name as the launcher pinned in the taskbar
    w = Window(parse_args(sys.argv[1:]))
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
