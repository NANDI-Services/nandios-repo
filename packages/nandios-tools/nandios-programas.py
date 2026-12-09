#!/usr/bin/env python3
"""Centro de Programas: instalar programas sin saber de Linux.

Un buscador, categorías en criollo y un solo botón por programa (Instalar /
Abrir / Quitar). Nadie ve las palabras "Flatpak" ni "repositorio".

V1: los programas salen de Flathub. Los datos (nombre, resumen, ícono,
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
    GOLD, NAVY_BORDER, NAVY_MEDIUM, STEEL, WARN_AMBER, button, card, header, label, make_app, scrollable,
)
from PySide6.QtCore import QObject, QProcess, Qt, QThread, QTimer, QUrl, Signal  # noqa: E402
from PySide6.QtGui import QIcon, QPixmap  # noqa: E402
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QStackedWidget, QVBoxLayout,
    QWidget,
)

APP_ID = "nandios-programas"
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "nandios" / "programas-index-v1.json"
REMOTE_URL = "https://dl.flathub.org/repo/flathub.flatpakrepo"
PAGE = 40                                   # programs shown at a time

STYLE = f"""
QLineEdit {{ background: #0F1A25; border: 1px solid {NAVY_BORDER}; border-radius: 10px; padding: 12px 16px; font-size: 16px; }}
QLineEdit:focus {{ border-color: {GOLD}; }}
QPushButton#chip {{ background: transparent; border: 1px solid {NAVY_BORDER}; border-radius: 16px; padding: 6px 14px; color: {STEEL}; }}
QPushButton#chip:checked {{ background: {GOLD}; color: #152331; border-color: {GOLD}; font-weight: 600; }}
QPushButton#chip:hover {{ border-color: {GOLD}; }}
QPushButton#remove {{ color: {STEEL}; }}
QLabel#tag {{ background: {NAVY_MEDIUM}; border: 1px solid {NAVY_BORDER}; border-radius: 8px; padding: 2px 8px; color: {STEEL}; font-size: 12px; }}
QLabel#tagwarn {{ background: {NAVY_MEDIUM}; border: 1px solid {WARN_AMBER}; border-radius: 8px; padding: 2px 8px; color: {WARN_AMBER}; font-size: 12px; }}
"""

# (nombre en criollo, categorías freedesktop que entran)
CATEGORIES = [
    ("Internet", {"Network"}),
    ("Música y video", {"AudioVideo", "Audio", "Video"}),
    ("Fotos y diseño", {"Graphics"}),
    ("Oficina", {"Office"}),
    ("Juegos", {"Game"}),
    ("Estudio", {"Education", "Science"}),
    ("Programación", {"Development"}),
    ("Herramientas", {"Utility", "System"}),
]

# Recomendados por NANDI (solo salen los que existen en el catálogo)
RECOMMENDED = [
    "org.mozilla.firefox", "com.google.Chrome", "org.videolan.VLC", "org.libreoffice.LibreOffice",
    "com.spotify.Client", "com.discordapp.Discord", "org.telegram.desktop", "com.valvesoftware.Steam",
    "org.gimp.GIMP", "com.obsproject.Studio", "org.kde.kdenlive", "org.audacityteam.Audacity",
    "org.inkscape.Inkscape", "org.kde.krita", "org.mozilla.thunderbird", "org.qbittorrent.qBittorrent",
    "com.bitwarden.desktop", "org.blender.Blender", "us.zoom.Zoom", "com.heroicgameslauncher.hgl",
]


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


def parse_component(comp) -> dict | None:
    if comp.get("type") not in ("desktop-application", "desktop"):
        return None
    cid = (comp.findtext("id") or "").strip()
    for b in comp.findall("bundle"):                   # the real Flatpak id: "app/ID/x86_64/stable"
        parts = (b.text or "").strip().split("/")
        if b.get("type") == "flatpak" and len(parts) == 4 and parts[0] == "app":
            cid = parts[1]
            break
    name = pick(comp.findall("name"))
    if not cid or not name:
        return None
    icon = ""
    for ic in comp.findall("icon"):
        if ic.get("type") == "cached" and (ic.text or "").strip():
            icon = ic.text.strip()
            break
    dev = pick(comp.findall("developer_name") or comp.findall("developer/name"))
    shots = [(int(i.get("width") or 0), (i.text or "").strip())
             for i in comp.findall("screenshots/screenshot/image") if i.get("type") == "thumbnail" and i.text]
    shot = ""
    if shots:
        shots.sort(key=lambda s: abs(s[0] - 752))
        shot = shots[0][1]
    kws = [(k.text or "").strip() for k in comp.findall("keywords/keyword") if k.get(XML_LANG) in (None, *ES)]
    return {
        "id": cid, "name": name, "summary": pick(comp.findall("summary")), "dev": dev,
        "license": (comp.findtext("project_license") or "").strip(),
        "cats": [(c.text or "").strip() for c in comp.findall("categories/category")],
        "kw": kws[:12], "icon": icon, "desc": description(comp), "shot": shot,
    }


def build_index(path: Path) -> list[dict]:
    apps, seen = [], set()
    with gzip.open(path, "rb") as fh:
        for _ev, el in ET.iterparse(fh, events=("end",)):
            if el.tag != "component":
                continue
            app = parse_component(el)
            el.clear()
            if app and app["id"] not in seen:
                seen.add(app["id"])
                apps.append(app)
    apps.sort(key=lambda a: plain(a["name"]))
    return apps


def load_index() -> list[dict]:
    path = appstream_file()
    if path is None:
        return []
    st = path.stat()
    key = f"{path}:{int(st.st_mtime)}:{st.st_size}"
    try:
        data = json.loads(CACHE.read_text(encoding="utf-8"))
        if data.get("key") == key:
            return data["apps"]
    except (OSError, ValueError, KeyError):
        pass
    apps = build_index(path)
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps({"key": key, "apps": apps}, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return apps


def icon_path(app: dict) -> str:
    path = appstream_file()
    if path and app["icon"]:
        for size in ("128x128", "64x64"):
            p = path.parent / "icons" / size / app["icon"]
            if p.is_file():
                return str(p)
    return ""


def is_proprietary(app: dict) -> bool:
    lic = app["license"].lower()
    return "proprietary" in lic or "commercial" in lic or lic == ""


def search(apps: list[dict], query: str, cat: int) -> list[dict]:
    q = plain(query.strip())
    wanted = CATEGORIES[cat][1] if cat >= 0 else None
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


# ------------------------------------------------------------- Flatpak
def friendly(out: str) -> str:
    t = out.lower()
    if any(s in t for s in ("could not resolve", "unable to load summary", "network", "timeout", "timed out",
                            "no se pudo conectar", "temporary failure")):
        return "No hay conexión con internet (o Flathub no responde). Revisá tu conexión y probá de nuevo."
    if "no space left" in t:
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
    """One Flatpak job at a time: installed list, install, remove, catalog refresh."""
    installed_changed = Signal(set)
    job_done = Signal(str, str, bool, str)    # app id, "install"|"remove"|"refresh", ok, output
    busy_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.queue: list[tuple[str, str]] = []
        self.current: tuple[str, str] | None = None
        self.proc: QProcess | None = None

    def state(self) -> dict[str, str]:
        return {i: k for i, k in ([self.current] if self.current else []) + self.queue}

    def installed(self) -> None:
        if not shutil.which("flatpak"):
            self.installed_changed.emit(set())
            return
        p = QProcess(self)
        p.finished.connect(lambda *_a, p=p: self._installed_done(p))
        p.start("flatpak", ["list", "--app", "--columns=application"])

    def _installed_done(self, p: QProcess) -> None:
        out = bytes(p.readAllStandardOutput()).decode(errors="replace")
        p.deleteLater()
        self.installed_changed.emit({l.strip() for l in out.splitlines() if l.strip() and l.strip() != "Application ID"})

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
        if kind == "install":
            args = ["install", "--system", "-y", "--noninteractive", "flathub", app_id]
        elif kind == "remove":
            args = ["uninstall", "--system", "-y", "--noninteractive", app_id]
        else:                                          # refresh: catalog + make sure Flathub is configured
            args = ["remote-add", "--system", "--if-not-exists", "flathub", REMOTE_URL]
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.finished.connect(self._finished)
        self.proc.errorOccurred.connect(lambda _e: self._finished(127, QProcess.NormalExit))
        self.proc.start("flatpak", args)

    def _finished(self, code: int, _status) -> None:
        if not self.current or not self.proc:
            return
        app_id, kind = self.current
        out = bytes(self.proc.readAllStandardOutput()).decode(errors="replace")
        self.proc.deleteLater()
        self.proc = None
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


# ------------------------------------------------------------- pantalla
class Window(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setStyleSheet(STYLE)
        self.setWindowTitle("Centro de Programas")
        self.setWindowIcon(QIcon.fromTheme("system-software-install", QIcon.fromTheme("nandios-logo")))
        self.resize(1040, 720)
        self.apps: list[dict] = []
        self.by_id: dict[str, dict] = {}
        self.installed: set[str] = set()
        self.cat = -1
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

        chips = QHBoxLayout()
        chips.setSpacing(8)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for i, name in enumerate(["Todos"] + [c[0] for c in CATEGORIES]):
            b = QPushButton(name)
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(i == 0)
            self.group.addButton(b, i - 1)
            chips.addWidget(b)
        chips.addStretch(1)
        self.group.idClicked.connect(self.on_cat)
        root.addLayout(chips)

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
        root.addWidget(self.pages, 1)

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
        self.apps = apps
        self.by_id = {a["id"]: a for a in apps}
        if not apps and shutil.which("flatpak") and not getattr(self, "tried_refresh", False):
            self.tried_refresh = True           # first run: the catalog is not on this PC yet
            self.message = "Preparando el catálogo por primera vez… puede tardar un minuto."
            self.worker.add("catalogo", "refresh")
        self.render()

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

    def render(self) -> None:
        if self.detail_id and self.detail_id in self.by_id:
            self.pages.setCurrentIndex(1)
            self.render_detail(self.by_id[self.detail_id])
        else:
            self.pages.setCurrentIndex(0)
            self.render_list()
        self.foot.setText(self.message or (f"{len(self.apps)} programas disponibles." if self.apps else ""))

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
        q = self.search.text()
        if not q.strip() and self.cat < 0:
            rec = [self.by_id[i] for i in RECOMMENDED if i in self.by_id]
            lay.addWidget(label("Recomendados por NANDI", "big"))
            self.add_grid(lay, rec)
            lay.addWidget(label("Todos los programas", "big"))
            self.add_grid(lay, [a for a in self.apps if a not in rec][: self.limit], more_of=len(self.apps) - len(rec))
        else:
            found = search(self.apps, q, self.cat)
            title = "Resultados" if q.strip() else CATEGORIES[self.cat][0]
            lay.addWidget(label(f"{title} · {len(found)}", "big"))
            if not found:
                lay.addWidget(label("No encontré nada con eso. Probá con otra palabra, por ejemplo «fotos» o «música».",
                                    css_class="muted"))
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
        pm = QPixmap(p) if p else QPixmap()
        if pm.isNull():
            pm = QIcon.fromTheme("application-x-executable").pixmap(size, size)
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
            row.addWidget(button("Abrir", lambda _=False, i=app["id"]: self.run(i), "primary"))
            row.addWidget(button("Quitar", lambda _=False, i=app["id"]: self.worker.add(i, "remove"), "remove"))
        else:
            row.addWidget(button("Instalar", lambda _=False, i=app["id"]: self.worker.add(i, "install"), "primary"))
        return row

    def run(self, app_id: str) -> None:
        QProcess.startDetached("flatpak", ["run", app_id])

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
        s.setText(s.fontMetrics().elidedText(app["summary"], Qt.ElideRight, 280))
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
        acts = self.actions(app, True)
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


def main() -> int:
    app = make_app(APP_ID, sys.argv)
    w = Window()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
