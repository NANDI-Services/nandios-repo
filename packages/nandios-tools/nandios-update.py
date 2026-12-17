#!/usr/bin/env python3
"""NandiOS Update: Windows Update for NandiOS.

Updates install by themselves (nandios-update.timer, when the PC is plugged
in), with a snapshot before each one (snap-pac). This window shows the state,
lets the user update now, restart, or go back to before an update with one
click (snapper undochange). Root work goes through nandios-update-helper
(polkit: no password for the active user). See docs/20-nandios-update.md.

No console: the helper's "@@" lines drive a progress bar, the current step
and one row per update with a name people recognise ("Núcleo del sistema",
"Escritorio KDE Plasma (23 componentes)", "Dolphin"), each with its own
state, like Windows Update. pacman's raw output stays behind "Ver detalles".
"""
import configparser
import fnmatch
import os
import sys
import threading
import time
from dataclasses import dataclass, field

sys.path.insert(0, "/usr/lib/nandios")
from nandiui import (  # noqa: E402
    BAD_RED, GOLD, NAVY_BORDER, OK_GREEN, STEEL, WARN_AMBER, button, card, dot, header, label,
    make_app, run, scrollable,
)
from PySide6.QtCore import QObject, QProcess, Qt, Signal  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QCheckBox, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QProgressBar, QVBoxLayout, QWidget,
)

APP_ID = "nandios-update"
HELPER = "/usr/lib/nandios/nandios-update-helper"
STATE = "/var/lib/nandios-update/state"
MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

BAR_STYLE = f"""
QProgressBar {{ background: #0F1A25; border: 1px solid {NAVY_BORDER}; border-radius: 6px; height: 14px; }}
QProgressBar::chunk {{ background: {GOLD}; border-radius: 5px; }}
"""

# --------------------------------------------------------------- names
# Packages people do not know by name, grouped as Windows would show them.
# First match wins; then pacman groups; then the app's own name (its
# .desktop file); anything left is "Componentes del sistema".
RULES = [
    (["linux", "linux-lts", "linux-zen", "linux-hardened", "linux-headers", "linux-*-headers"],
     "Núcleo del sistema (Linux)", "preferences-system"),
    (["linux-firmware*", "amd-ucode", "intel-ucode", "sof-firmware", "alsa-firmware"],
     "Controladores de hardware", "cpu"),
    (["nvidia*", "lib32-nvidia*", "egl-*"], "Driver de video NVIDIA", "video-display"),
    (["mesa", "lib32-mesa", "vulkan-*", "lib32-vulkan-*", "libva*", "intel-media-driver"],
     "Controladores de video", "video-display"),
    (["pipewire*", "lib32-pipewire*", "wireplumber", "alsa-*"], "Sonido", "audio-card"),
    (["networkmanager*", "wpa_supplicant", "iwd", "bluez*"], "Redes, Wi-Fi y Bluetooth",
     "network-wireless"),
    (["cups*", "hplip", "gutenprint", "foomatic-*", "sane*", "ipp-usb"], "Impresoras y escáneres",
     "printer"),
    (["systemd*", "glibc", "lib32-glibc", "gcc-libs", "lib32-gcc-libs", "util-linux*", "coreutils",
      "pacman*", "archlinux-keyring", "filesystem", "dbus*", "polkit*", "openssl*", "bash"],
     "Base del sistema", "preferences-system"),
    (["grub*", "efibootmgr", "mkinitcpio*", "plymouth*", "snapper", "snap-pac", "btrfs-progs"],
     "Arranque y protección del sistema", "drive-harddisk"),
    (["ttf-*", "noto-fonts*", "otf-*"], "Tipografías", "preferences-desktop-font"),
]
GROUPS = [  # pacman group -> shown as one row
    ("plasma", "Escritorio KDE Plasma", "plasma"),
    ("kf6", "Bibliotecas del escritorio (KDE)", "kde"),
    ("qt6", "Bibliotecas de ventanas (Qt)", "applications-development"),
    ("xorg", "Sistema gráfico", "video-display"),
]
OTHER = ("Componentes del sistema", "package-x-generic")

# Where an update comes from, shown as three sections with a short
# explanation so people understand the difference (docs/20).
SECTIONS = [
    ("nandios", "Del repositorio de NandiOS",
     "Las herramientas propias de NandiOS (menú de inicio, Mi celular, estas ventanas) y programas "
     "de otros autores que distribuimos desde ahí, como las apps Craft (proyecto ArtCraft), LocalSend "
     "o RustDesk. Cada programa pertenece a sus autores."),
    ("flathub", "Apps de la Tienda (Flathub)",
     "Apps que instalaste desde la Tienda de apps. Se actualizan aparte y no tocan el sistema."),
    ("arch", "Del sistema (Arch Linux)",
     "NandiOS está construido sobre Arch Linux, que publica el núcleo, el escritorio, los drivers y "
     "los programas de base. Traen arreglos de seguridad y novedades. Si alguna necesita revisión, "
     "NANDI puede pausarlas en todas las PCs."),
]
SHORT = {"nandios": "del repositorio de NandiOS", "flathub": "de la Tienda", "arch": "del sistema"}
# [nandios] packages people should recognise by name (the rest: their .desktop name)
NANDIOS_NAMES = {
    "nandi-celular": ("Mi celular", "smartphone"),
    "nandi-welcome": ("Bienvenida a NandiOS", "nandios-logo"),
    "nandios-tools": ("NandiOS Update, Copias de seguridad y Ayuda", "system-software-update"),
    "nandios-menu": ("Menú de inicio", "start-here-kde"),
    "nandios-branding": ("Apariencia de NandiOS", "preferences-desktop-theme"),
    "nandios-defaults": ("Ajustes de fábrica de NandiOS", "preferences-system"),
    "nandios-gaming": ("Modo juegos", "input-gaming"),
    "nandios-keyring": ("Firmas de seguridad de NandiOS", "security-high"),
    "nandios-release": ("Versión de NandiOS", "nandios-logo"),
    "nandios-calamares": ("Instalador de NandiOS", "system-software-install"),
    "calamares": ("Calamares (motor del instalador)", "system-software-install"),
    "plymouth-theme-nandi-os": ("Pantalla de arranque", "preferences-desktop-theme"),
    "uxplay": ("Pantalla del iPhone (AirPlay)", "smartphone"),
    "artcraft-launcher-bin": ("ArtCraft Launcher", "applications-office"),
}


@dataclass
class Item:
    title: str
    icon: str
    pkgs: dict = field(default_factory=dict)   # name -> new version
    done: set = field(default_factory=set)
    flatpak: bool = False
    source: str = "arch"      # nandios | flathub | arch (SECTIONS)
    row: object = None

    def subtitle(self) -> str:
        if self.flatpak:
            return "App de Flathub"
        if len(self.pkgs) == 1:
            pkg, new = next(iter(self.pkgs.items()))
            version = new.split("-")[0].split(":")[-1]
            if self.title == OTHER[0]:
                return f"{pkg} {version}"   # a lone component: say which one
            return f"Versión {version}" if version else ""
        return f"{len(self.pkgs)} componentes"


def _desktop_names(pkgs: list[str]) -> dict[str, tuple[str, str]]:
    """package -> (app name, icon) from its first visible .desktop file."""
    if not pkgs:
        return {}
    code, out = run(["pacman", "-Ql", *pkgs], timeout=30)
    names: dict[str, tuple[str, str]] = {}
    for line in out.splitlines():
        pkg, _, path = line.partition(" ")
        if pkg in names or not (path.startswith("/usr/share/applications/") and path.endswith(".desktop")):
            continue
        cp = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            cp.read(path, encoding="utf-8")
            entry = cp["Desktop Entry"]
        except (configparser.Error, KeyError, OSError, UnicodeDecodeError):
            continue
        if entry.get("NoDisplay", "false").lower() == "true":
            continue
        name = entry.get("Name[es_AR]") or entry.get("Name[es]") or entry.get("Name")
        if name:
            names[pkg] = (name, entry.get("Icon", "application-x-executable"))
    return names


def _groups(pkgs: list[str]) -> dict[str, str]:
    code, out = run(["pacman", "-Qg", *[g for g, _, _ in GROUPS]], timeout=20)
    member = {}
    for line in out.splitlines():
        group, _, pkg = line.partition(" ")
        member.setdefault(pkg, group)
    return member


def nandios_packages() -> set[str]:
    """Package names in the [nandios] repo (pacman's sync database: readable
    as a normal user). Name patterns as a fallback if it cannot be read."""
    code, out = run(["pacman", "-Sl", "nandios"], timeout=20)
    names = {line.split()[1] for line in out.splitlines() if len(line.split()) >= 2} if code == 0 else set()
    return names


def build_items(updates: list[tuple[str, str]], flatpaks: list[str]) -> list[Item]:
    """updates: (package, new version). Returns the rows: NandiOS first, then
    Flathub, then Arch (apps by name, then grouped system parts)."""
    ours = nandios_packages()
    mine = [(p, v) for p, v in updates
            if p in ours or p.startswith(("nandios-", "nandi-")) or p in NANDIOS_NAMES]
    updates = [u for u in updates if u not in mine]
    names_of = _desktop_names([p for p, _ in mine if p not in NANDIOS_NAMES])
    nandios_items: dict[str, Item] = {}
    for pkg, new in mine:
        title, icon = NANDIOS_NAMES.get(pkg) or names_of.get(pkg) or (pkg, "nandios-logo")
        nandios_items.setdefault(title, Item(title, icon, source="nandios")).pkgs[pkg] = new
    items: dict[str, Item] = {}
    names = [p for p, _ in updates]
    group_of = _groups(names)
    left = []
    for pkg, new in updates:
        for patterns, title, icon in RULES:
            if any(fnmatch.fnmatch(pkg, pat) for pat in patterns):
                items.setdefault(title, Item(title, icon)).pkgs[pkg] = new
                break
        else:
            if pkg in group_of:
                _, title, icon = next(g for g in GROUPS if g[0] == group_of[pkg])
                items.setdefault(title, Item(title, icon)).pkgs[pkg] = new
            else:
                left.append((pkg, new))
    apps = _desktop_names([p for p, _ in left])
    app_items = []
    for pkg, new in left:
        if pkg in apps:
            name, icon = apps[pkg]
            if name in items:
                items[name].pkgs[pkg] = new
            else:
                items[name] = Item(name, icon, {pkg: new})
                app_items.append(items[name])
        else:
            items.setdefault(OTHER[0], Item(*OTHER)).pkgs[pkg] = new
    system = [i for i in items.values() if i not in app_items]
    order = [r[1] for r in RULES] + [g[1] for g in GROUPS] + [OTHER[0]]
    system.sort(key=lambda i: order.index(i.title) if i.title in order else len(order))
    flat = [Item(name, "flatpak-discover", flatpak=True, source="flathub") for name in flatpaks]
    return (sorted(nandios_items.values(), key=lambda i: i.title.lower()) + flat
            + sorted(app_items, key=lambda i: i.title.lower()) + system)


# --------------------------------------------------------------- state
def read_state() -> dict:
    try:
        with open(STATE, encoding="utf-8") as f:
            return dict(line.rstrip("\n").split("=", 1) for line in f if "=" in line)
    except OSError:
        return {}


def os_version() -> str:
    """NandiOS version from /etc/os-release (VERSION_ID), '' if it is not there."""
    try:
        with open("/etc/os-release", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VERSION_ID="):
                    return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return ""


def when(epoch: str) -> str:
    try:
        t = time.localtime(int(epoch))
    except (TypeError, ValueError):
        return ""
    return f"{t.tm_mday} {MONTHS[t.tm_mon - 1]} {t.tm_hour:02d}:{t.tm_min:02d}"


class CheckFailed(Exception):
    """The search itself failed (no internet, a mirror down): never "al día"."""


def pending_updates() -> list[Item]:
    """Pacman (checkupdates: a temporary database, safe as a normal user) and Flathub.

    checkupdates exits 0 with updates, 2 with none, anything else on error.
    Treating an error as "none" once showed "Tu PC está al día" on every PC
    (fakeroot was missing, so checkupdates always failed)."""
    updates = []
    code, out = run(["checkupdates"], timeout=120)
    if code == 0:
        for line in out.splitlines():
            parts = line.split()
            if len(parts) == 4 and parts[2] == "->":
                updates.append((parts[0], parts[3]))
    elif code != 2:
        raise CheckFailed(out.strip().splitlines()[-1] if out.strip() else "")
    flatpaks = []
    code, out = run(["flatpak", "remote-ls", "--updates", "--columns=name"], timeout=120)
    if code == 0:
        flatpaks = [line.strip() for line in out.splitlines() if line.strip()]
    return build_items(updates, flatpaks)


def describe(command: str) -> str:
    """snap-pac stores the pacman command line: say it in words."""
    words = command.split()
    if any(w.startswith("-S") and "u" in w for w in words) or "-Su" in words:
        return "Actualización del sistema"
    if "-U" in words or any(w.startswith("-S") for w in words):
        return "Instalación de programas"
    if any(w.startswith("-R") for w in words):
        return "Desinstalación de programas"
    return "Cambio en los programas"


def update_pairs() -> list[tuple[str, str, str, str]]:
    """(pre, post, date, description) of the pacman snapshots, newest first."""
    code, out = run(["snapper", "-c", "root", "--csvout", "list", "--columns",
                     "number,type,pre-number,date,description"], timeout=20)
    if code != 0:
        return []
    rows = [line.split(",", 4) for line in out.splitlines()[1:]]
    desc = {r[0]: describe(r[4]) for r in rows if len(r) == 5 and r[1] == "pre"}
    pairs = [(r[2], r[0], r[3], desc.get(r[2], "")) for r in rows if len(r) == 5 and r[1] == "post"]
    return list(reversed(pairs))[:5]


def auto_enabled() -> bool:
    code, _ = run(["systemctl", "is-enabled", "--quiet", "nandios-update.timer"])
    return code == 0 and not os.path.exists("/var/lib/nandios-update/disabled")


class Worker(QObject):
    """Runs slow look-ups off the window's thread."""
    checked = Signal(object)    # list[Item] or CheckFailed
    built = Signal(object)      # list[Item] from the helper's @@list lines

    def check(self) -> None:
        def body() -> None:
            try:
                self.checked.emit(pending_updates())
            except CheckFailed as e:
                self.checked.emit(e)
        threading.Thread(target=body, daemon=True).start()

    def build(self, updates: list[tuple[str, str]], flatpaks: list[str]) -> None:
        threading.Thread(target=lambda: self.built.emit(build_items(updates, flatpaks)),
                         daemon=True).start()


# ---------------------------------------------------------------- rows
class UpdateRow(QWidget):
    STATES = {
        "pending": ("Pendiente", STEEL),
        "download": ("Descargando…", GOLD),
        "install": ("Instalando…", GOLD),
        "done": ("Instalado", OK_GREEN),
        "error": ("No se instaló", BAD_RED),
    }

    def __init__(self, item: Item) -> None:
        super().__init__()
        self.item = item
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 4)
        lay.setSpacing(12)
        icon = QLabel()
        icon.setPixmap(QIcon.fromTheme(item.icon, QIcon.fromTheme("package-x-generic")).pixmap(32, 32))
        lay.addWidget(icon)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        texts.addWidget(label(f"<b>{item.title}</b>", wrap=False))
        self.sub = label(item.subtitle(), css_class="muted", wrap=False)
        texts.addWidget(self.sub)
        lay.addLayout(texts, 1)
        self.state = label("", wrap=False)
        lay.addWidget(self.state)
        self.set_state("pending")

    def set_state(self, key: str) -> None:
        text, color = self.STATES[key]
        if key == "install" and len(self.item.pkgs) > 1:
            text = f"Instalando… {len(self.item.done)} de {len(self.item.pkgs)}"
        mark = "✔ " if key == "done" else ""
        self.state.setText(f"<span style='color:{color}'>{mark}{text}</span>")


# -------------------------------------------------------------- window
class UpdateWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("NandiOS Update")
        self.setWindowIcon(QIcon.fromTheme("system-software-update"))
        self.resize(900, 680)
        self.pending: list[Item] | None = None
        self.check_failed = False
        self.proc: QProcess | None = None
        self.buffer = ""
        self.phase = ""
        self.listed: list[tuple[str, str]] = []
        self.items: list[Item] = []
        self.by_pkg: dict[str, Item] = {}
        self.outcome = ""
        self.quit_when_done = False

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 20)
        root.setSpacing(14)
        root.addLayout(header("NandiOS Update",
                              "Tu sistema se mantiene al día solo, como Windows Update.",
                              "system-software-update"))

        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(0, 8, 12, 8)
        lay.setSpacing(16)

        # ---- status
        hero, h = card("hero")
        h.setContentsMargins(26, 22, 26, 22)
        self.status = label("", "big")
        self.detail = label("", css_class="muted")
        h.addWidget(self.status)
        h.addWidget(self.detail)
        self.bar = QProgressBar()
        self.bar.setStyleSheet(BAR_STYLE)
        self.bar.setTextVisible(False)
        self.bar.hide()
        h.addWidget(self.bar)
        h.addSpacing(6)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.update_now = button("Actualizar ahora", self.apply, "primary")
        self.check_now = button("Buscar actualizaciones", self.check)
        self.reboot_now = button("Reiniciar ahora", self.reboot, "primary")
        for b in (self.reboot_now, self.update_now, self.check_now):
            row.addWidget(b)
        row.addStretch(1)
        self.details_button = button("Ver detalles", self.toggle_details)
        self.details_button.hide()
        row.addWidget(self.details_button)
        h.addLayout(row)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(180)
        self.log.hide()
        h.addWidget(self.log)
        lay.addWidget(hero)

        # ---- the updates, one row each
        pend, p = card()
        self.list_title = label("Actualizaciones disponibles", "cardTitle")
        p.addWidget(self.list_title)
        self.pending_label = label("Buscando…", css_class="muted")
        p.addWidget(self.pending_label)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(2)
        p.addLayout(self.rows)
        lay.addWidget(pend)

        # ---- go back
        back, b = card()
        b.addWidget(label("Volver atrás", "cardTitle"))
        b.addWidget(label(
            "Antes de cada actualización se guarda una instantánea del sistema. Si después de "
            "actualizar algo dejó de funcionar, deshacé esa actualización acá. Tus archivos "
            "personales no se tocan.", css_class="muted"))
        self.back_rows = QVBoxLayout()
        self.back_rows.setSpacing(6)
        b.addLayout(self.back_rows)
        lay.addWidget(back)
        lay.addStretch(1)
        root.addWidget(scrollable(inner), 1)

        footer = QHBoxLayout()
        self.auto = QCheckBox("Instalar las actualizaciones automáticamente (recomendado)")
        self.auto.setChecked(auto_enabled())
        self.auto.toggled.connect(self.toggle_auto)
        footer.addWidget(self.auto)
        footer.addStretch(1)
        footer.addWidget(button("Cerrar", self.close))
        root.addLayout(footer)

        self.worker = Worker()
        self.worker.checked.connect(self.checked)
        self.worker.built.connect(self.show_items)
        self.refresh()
        self.fill_back()
        self.check()

    # ---------------------------------------------------------- state
    def refresh(self) -> None:
        st = read_state()
        busy = self.proc is not None
        reboot = st.get("reboot_needed") == "1" or os.path.exists("/run/nandios-update-reboot")
        result = st.get("result", "")
        last = when(st.get("last_run", ""))
        if busy:
            self.update_now.setEnabled(False)
            self.check_now.setEnabled(False)
            self.reboot_now.hide()
            return   # the progress handlers own the texts while updating
        if reboot:
            text, color = "Reiniciá para terminar de actualizar", WARN_AMBER
        elif result == "error":
            text, color = "La última actualización no se pudo completar", BAD_RED
        elif result == "paused":
            text, color = "Actualizaciones en pausa", WARN_AMBER
        elif self.check_failed:
            text, color = "No se pudo buscar actualizaciones", WARN_AMBER
        elif self.pending:
            n = sum(max(1, len(i.pkgs)) for i in self.pending)
            text, color = ("Hay 1 actualización disponible" if n == 1
                           else f"Hay {n} actualizaciones disponibles"), GOLD
            parts = []
            for key, title, _ in SECTIONS:
                k = sum(max(1, len(i.pkgs)) for i in self.pending if i.source == key)
                if k:
                    parts.append(f"{k} {SHORT[key]}")
            if len(parts) > 1:
                text += f" ({', '.join(parts)})"
        elif self.pending is None:
            text, color = "Buscando actualizaciones…", STEEL
        else:
            text, color = "Tu PC está al día", OK_GREEN
        self.status.setText(f"{dot(color)} {text}")
        details = []
        if st.get("message") and (result in ("error", "paused", "reverted") or reboot):
            details.append(st["message"])
        if last:
            details.append(f"Última actualización: {last}.")
        ver = os_version()
        if ver:
            details.append(f"NandiOS {ver}.")
        details.append("Se instalan solas cuando la computadora está enchufada; antes se guarda "
                       "una instantánea para poder volver atrás.")
        self.detail.setText(" ".join(details))
        self.reboot_now.setVisible(reboot)
        self.update_now.setEnabled(True)
        self.check_now.setEnabled(True)

    def show_items(self, items: list[Item]) -> None:
        while self.rows.count():
            w = self.rows.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.items = items
        self.by_pkg = {pkg: i for i in items for pkg in i.pkgs}
        for key, title, explanation in SECTIONS:
            group = [i for i in items if i.source == key]
            if not group:
                continue
            n = sum(max(1, len(i.pkgs)) for i in group)
            head = QWidget()
            hl = QVBoxLayout(head)
            hl.setContentsMargins(0, 12 if self.rows.count() else 2, 0, 4)
            hl.setSpacing(2)
            hl.addWidget(label(f"<span style='color:{GOLD}'><b>{title}</b></span>"
                               f"<span style='color:{STEEL}'> · {n}</span>", wrap=False))
            hl.addWidget(label(explanation, css_class="muted"))
            self.rows.addWidget(head)
            for item in group:
                item.row = UpdateRow(item)
                self.rows.addWidget(item.row)
        self.pending_label.setVisible(not items)

    def fill_back(self) -> None:
        while self.back_rows.count():
            item = self.back_rows.takeAt(0)
            if item.layout():
                while item.layout().count():
                    w = item.layout().takeAt(0).widget()
                    if w:
                        w.deleteLater()
        pairs = update_pairs()
        if not pairs:
            self.back_rows.addLayout(self._row(label("Todavía no hay actualizaciones para deshacer.",
                                                     css_class="muted"), None))
            return
        for i, (pre, post, date, desc) in enumerate(pairs):
            text = f"<b>{date[:16]}</b>" + (f" · <span style='color:{STEEL}'>{desc[:70]}</span>" if desc else "")
            undo = button("Deshacer", lambda _=False, a=pre, z=post, d=date: self.undo(a, z, d),
                          "primary" if i == 0 else "")
            undo.setEnabled(self.proc is None)
            self.back_rows.addLayout(self._row(label(text), undo))

    @staticmethod
    def _row(text_widget, action) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addWidget(text_widget, 1)
        if action:
            row.addWidget(action)
        return row

    # ---------------------------------------------------------- check
    def check(self) -> None:
        self.pending = None
        self.check_failed = False
        self.list_title.setText("Actualizaciones disponibles")
        self.pending_label.setText("Buscando…")
        self.show_items([])
        self.refresh()
        self.worker.check()

    def checked(self, found) -> None:
        if self.proc is not None:
            return   # an update started meanwhile: its own list wins
        if isinstance(found, CheckFailed):
            self.check_failed = True
            self.pending = []
            self.show_items([])
            self.pending_label.setText(
                "No me pude conectar con los servidores de actualización. Revisá que haya internet "
                "y tocá «Buscar actualizaciones». «Actualizar ahora» también busca e instala.")
            self.refresh()
            return
        self.pending = found
        self.show_items(found)
        if not found:
            self.pending_label.setText("No hay actualizaciones pendientes.")
        self.refresh()

    # ------------------------------------------------------- progress
    def set_progress(self, status: str, detail: str = "", value: int | None = None) -> None:
        self.status.setText(f"{dot(GOLD)} {status}")
        self.detail.setText(detail)
        if value is None:
            self.bar.setRange(0, 0)      # busy, no percentage
        else:
            self.bar.setRange(0, 100)
            self.bar.setValue(value)

    def run_helper(self, *args: str) -> None:
        self.log.clear()
        self.buffer = ""
        self.phase = ""
        self.outcome = ""
        self.listed = []
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyRead.connect(self._read)
        self.proc.finished.connect(self._finished)
        self.bar.show()
        self.details_button.show()
        self.refresh()
        self.fill_back()
        self.proc.start("pkexec", [HELPER, *args])

    def _read(self) -> None:
        self.buffer += bytes(self.proc.readAll()).decode(errors="replace")
        *lines, self.buffer = self.buffer.split("\n")
        for line in lines:
            line = line.rstrip("\r")
            if line.startswith("@@"):
                self.on_marker(line[2:].split())
            elif line.strip():
                self.log.appendPlainText(line)

    def on_marker(self, w: list[str]) -> None:
        kind = w[0]
        if kind == "list" and len(w) >= 4:
            self.listed.append((w[1], w[3]))
        elif kind == "phase":
            self.phase = w[1] if len(w) > 1 else ""
            self.on_phase()
        elif kind == "pkg" and len(w) >= 4:
            n, total, pkg = int(w[1]), int(w[2]), w[3]
            # installing: 40 % -> 95 % of the bar
            self.set_progress(f"Instalando… {n * 100 // max(total, 1)} %",
                              "Podés seguir usando la computadora.", 40 + 55 * n // max(total, 1))
            item = self.by_pkg.get(pkg)
            if item and item.row:
                item.done.add(pkg)
                item.row.set_state("done" if item.done >= set(item.pkgs) else "install")
        elif kind == "done":
            self.outcome = w[1] if len(w) > 1 else ""

    def on_phase(self) -> None:
        if self.phase == "sync":
            self.set_progress("Buscando actualizaciones…", "Conectando con los servidores de NandiOS y Arch.", 3)
        elif self.phase == "download":
            # the helper listed what it will install: rows for exactly that
            flat = [i.title for i in self.items if i.flatpak]
            self.worker.build(self.listed, flat)
            n = len(self.listed)
            self.list_title.setText("Instalando ahora")
            self.set_progress("Descargando 1 actualización…" if n == 1 else f"Descargando {n} actualizaciones…",
                              "Puede tardar varios minutos según tu internet. Podés seguir usando la "
                              "computadora.")
        elif self.phase == "install":
            for item in self.items:
                if item.row and not item.flatpak:
                    item.row.set_state("install")
            self.set_progress("Instalando…", "Podés seguir usando la computadora.", 40)
        elif self.phase == "hooks":
            self.set_progress("Terminando…", "Preparando el sistema con lo nuevo.", 95)
            for item in self.items:
                if item.row and not item.flatpak:
                    item.row.set_state("done")
        elif self.phase == "apps":
            self.set_progress("Actualizando apps de Flathub…", "", 97)
            for item in self.items:
                if item.row and item.flatpak:
                    item.row.set_state("install")
        elif self.phase == "clean":
            self.set_progress("Limpiando…", "", 99)
            for item in self.items:
                if item.row:
                    item.row.set_state("done")
        elif self.phase == "undo":
            self.set_progress("Volviendo atrás…", "Restaurando los programas como estaban. Tus archivos "
                              "no se tocan.")

    def _finished(self, code: int, _status) -> None:
        self.proc.deleteLater()
        self.proc = None
        self.bar.hide()
        if self.quit_when_done:
            QApplication.quit()
            return
        if code in (126, 127) and not self.phase:
            self.details_button.hide()
            self.refresh()   # the password was cancelled: nothing happened
            return
        if self.outcome == "error" or (code != 0 and self.outcome != "busy"):
            for item in self.items:
                if item.row and not item.done >= set(item.pkgs):
                    item.row.set_state("error")
            self.refresh()
            self.fill_back()
            return
        if self.outcome == "busy":
            self.refresh()
            self.detail.setText("Otra instalación está en curso. Probá de nuevo en unos minutos.")
            return
        # ok / uptodate: what was installed stays listed, and the PC is up to date
        if self.items:
            self.list_title.setText("Instalado recién")
            for item in self.items:
                if item.row:
                    item.row.set_state("done")
        self.pending = []
        self.check_failed = False
        if not self.items:
            self.pending_label.setText("No hay actualizaciones pendientes.")
        self.refresh()
        self.fill_back()

    # ---------------------------------------------------------- actions
    def toggle_details(self) -> None:
        self.log.setVisible(not self.log.isVisible())
        self.details_button.setText("Ocultar detalles" if self.log.isVisible() else "Ver detalles")

    def apply(self) -> None:
        self.run_helper("apply")

    def undo(self, pre: str, post: str, date: str) -> None:
        if QMessageBox.question(
                self, "Volver atrás",
                f"Se va a deshacer la actualización del {date[:16]}: los programas vuelven a la "
                "versión anterior. Tus archivos no se tocan. Después hay que reiniciar.\n\n¿Seguimos?"
        ) == QMessageBox.Yes:
            self.run_helper("undo", pre, post)

    def toggle_auto(self, on: bool) -> None:
        QProcess.startDetached("pkexec", [HELPER, "autoupdates", "on" if on else "off"])

    def reboot(self) -> None:
        # Plasma's own restart dialog (asks to save open work); systemd as a fallback
        if not QProcess.startDetached("qdbus6", ["org.kde.LogoutPrompt", "/LogoutPrompt", "promptReboot"]):
            QProcess.startDetached("systemctl", ["reboot"])

    def closeEvent(self, event) -> None:
        # Closing must never kill pacman halfway (Qt kills a running QProcess
        # when the app quits): the window hides and the app quits when the
        # update ends.
        if self.proc is not None:
            event.ignore()
            self.hide()
            self.quit_when_done = True
            return
        super().closeEvent(event)
        QApplication.quit()


def main() -> int:
    app = make_app(APP_ID, sys.argv)
    app.setQuitOnLastWindowClosed(False)   # UpdateWindow.closeEvent decides
    w = UpdateWindow()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
