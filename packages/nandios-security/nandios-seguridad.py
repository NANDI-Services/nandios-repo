#!/usr/bin/env python3
"""Seguridad de NandiOS: the NANDI security center, like Windows Security.

One overall status ("Tu PC está protegida"), one card per area with what it
protects in plain words and what to do, and the protection history. Root
changes go through nandios-security-helper (polkit org.nandios.security).
See docs/24-seguridad.md.
"""
import json
import os
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, "/usr/lib/nandios")
from nandiui import (  # noqa: E402
    BAD_RED, GOLD, NAVY_BORDER, OK_GREEN, STEEL, WARN_AMBER, button, card, dot, header, label,
    make_app, run, scrollable,
)
from PySide6.QtCore import QObject, QProcess, Qt, QTimer, Signal  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QDialog, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMessageBox, QProgressBar, QVBoxLayout, QWidget,
)

APP_ID = "nandios-seguridad"
HELPER = "/usr/lib/nandios/nandios-security-helper"
STATE_DIR = Path("/var/lib/nandios-security")
SYS_EVENTS = STATE_DIR / "events.log"
USER_EVENTS = Path.home() / ".local/state/nandios-security/events.log"
USER_QUAR = Path.home() / ".local/share/nandios-security/cuarentena"
SYS_QUAR = STATE_DIR / "cuarentena"
CLAMD_CONF = "/usr/share/nandios-security/clamd.conf"
SOCK = "/run/nandios-security/clamd.sock"
MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

OK, WARN, BAD, INFO = "ok", "warn", "bad", "info"
COLORS = {OK: OK_GREEN, WARN: WARN_AMBER, BAD: BAD_RED, INFO: STEEL}

BAR_STYLE = f"""
QProgressBar {{ background: #0F1A25; border: 1px solid {NAVY_BORDER}; border-radius: 6px; height: 12px; }}
QProgressBar::chunk {{ background: {GOLD}; border-radius: 5px; }}
"""
EXTRA_STYLE = """
QLabel#shield { font-size: 54px; }
QFrame#tile { background: #1A2B3C; border: 1px solid #2B3B4B; border-radius: 12px; }
QFrame#tile:hover { border-color: rgba(193, 142, 58, 0.35); }
"""


# --------------------------------------------------------------- facts
def read_kv(path: Path) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            return dict(line.rstrip("\n").split("=", 1) for line in f if "=" in line)
    except OSError:
        return {}


def ago(epoch: float) -> str:
    if not epoch:
        return "nunca"
    days = int((time.time() - epoch) // 86400)
    if days <= 0:
        return "hoy"
    if days == 1:
        return "ayer"
    return f"hace {days} días"


def when(epoch: float) -> str:
    t = time.localtime(epoch)
    return f"{t.tm_mday} {MONTHS[t.tm_mon - 1]} {t.tm_hour:02d}:{t.tm_min:02d}"


@dataclass
class Area:
    key: str
    title: str
    icon: str
    level: str = OK
    status: str = ""
    lines: list = field(default_factory=list)   # extra HTML lines
    reasons: list = field(default_factory=list)  # one id per problem: what "Omitir" remembers

    def flag(self, level: str, reason: str, status: str | None = None) -> None:
        """Raise the card to `level` (never lower it) and record why."""
        order = [OK, INFO, WARN, BAD]
        if order.index(level) > order.index(self.level):
            self.level = level
            if status:
                self.status = status
        elif status and self.level == level and not self.reasons:
            self.status = status
        self.reasons.append(reason)

    def signature(self) -> str:
        return self.key + ":" + ",".join(sorted(self.reasons))


def area_antivirus() -> Area:
    a = Area("av", "Antivirus", "security-high")
    mode = Path("/run/nandios-security-mode").read_text().strip() if Path("/run/nandios-security-mode").exists() else ""
    sigs = [p for p in Path("/var/lib/clamav").glob("daily.c[lv]d")] if Path("/var/lib/clamav").exists() else []
    sig_age = (time.time() - max(p.stat().st_mtime for p in sigs)) / 86400 if sigs else None
    ram = int(open("/proc/meminfo").read().split()[1]) // (1024 * 1024) + 1
    engine_on = os.path.exists(SOCK)
    if sig_age is None:
        a.flag(WARN, "sigs-first", "Descargando las firmas de virus por primera vez…")
        a.lines.append("Con internet tarda unos minutos. Mientras tanto, el resto de la protección ya funciona.")
    elif mode == "realtime" and not engine_on:
        a.flag(WARN, "engine-starting", "Iniciando la protección en tiempo real…")
    elif mode == "realtime":
        a.status = "Protección en tiempo real activa"
        a.lines.append("Cada archivo que bajás, abrís desde un pendrive o guardás en el Escritorio se analiza al instante.")
    else:
        a.status = "Protección liviana activa"
        a.lines.append(f"Esta PC tiene {ram} GB de memoria: en vez de quedar residente, el antivirus analiza "
                       "lo que llega a Descargas y al Escritorio apenas termina de bajarse.")
    if sig_age is not None:
        a.lines.append(f"Firmas de virus actualizadas {ago(time.time() - sig_age * 86400)}.")
        if sig_age > 7:
            a.flag(BAD, "sigs-old", "Las firmas de virus están viejas")
    a.lines.append("Los pendrives se analizan solos al enchufarlos.")
    st = read_kv(STATE_DIR / "state")
    last = float(st.get("scan_last") or 0)
    a.lines.append(f"Último análisis completo: {ago(last)}.")
    n = quarantine_count()
    if n:
        a.lines.append(f"<b>{n}</b> archivo{'s' if n != 1 else ''} en cuarentena (ya no pueden hacer daño).")
    return a


def quarantine_items() -> list[tuple[str, Path, bool]]:
    """(name, path, is_system)"""
    items = []
    for base, system in ((USER_QUAR, False), (SYS_QUAR, True)):
        try:
            for p in sorted(base.iterdir()):
                if not p.name.startswith("."):   # ClamAV's own lock files
                    items.append((p.name, p, system))
        except OSError:
            pass   # the system one is root-only: listed by count from the history
    return items


def system_quarantine() -> list[tuple[float, str, str]]:
    """What the real-time engine and the weekly scan put in the root-only
    quarantine: (time, threat, original path), minus what was deleted or
    restored since. Read from the history: the folder itself is root's."""
    items = []
    for t, kind, text, extra in sorted(events((SYS_EVENTS,))):
        if kind == "virus":
            items.append((t, text, extra))
        elif kind == "quarantine":
            items = [i for i in items if f"«{os.path.basename(i[2])}»" not in text]
    return items


def quarantine_count() -> int:
    user = sum(1 for _n, _p, system in quarantine_items() if not system)
    return user + len(system_quarantine())


def active_networks() -> list[tuple[str, str, str, str]]:
    """(uuid, name, type, zone)"""
    code, out = run(["nmcli", "-t", "-f", "UUID,NAME,TYPE,DEVICE", "connection", "show", "--active"])
    nets = []
    for line in out.splitlines() if code == 0 else []:
        parts = line.replace("\\:", "\x00").split(":")
        if len(parts) < 4:
            continue
        uuid, name, ctype, dev = (p.replace("\x00", ":") for p in parts[:4])
        if dev in ("lo", "") or ctype in ("loopback", "bridge", "tun"):
            continue
        _, zone = run(["nmcli", "-g", "connection.zone", "connection", "show", uuid])
        nets.append((uuid, name, ctype, zone.strip()))
    return nets


def area_firewall() -> Area:
    a = Area("fw", "Firewall y redes", "network-firewall")
    code, _ = run(["systemctl", "is-active", "--quiet", "firewalld"])
    if code != 0:
        a.flag(BAD, "fw-off", "El firewall está apagado")
        a.lines.append("Cualquiera en tu red podría intentar conectarse a tu PC.")
        return a
    a.status = "Firewall activo"
    nets = active_networks()
    for _uuid, name, ctype, zone in nets:
        kind = "Wi-Fi" if "wireless" in ctype else "Cable"
        if zone == "nandios-privada":
            a.lines.append(f"{kind} «{name}»: <b>red privada</b>. Tu PC es visible para tu impresora, tu "
                           "celular y AirPlay; nada más puede entrar.")
        else:
            a.lines.append(f"{kind} «{name}»: <b>red pública</b>. Tu PC es invisible para los demás en esta red.")
    if not nets:
        a.lines.append("Sin conexión de red en este momento.")
    code, out = run(["journalctl", "-k", "--since", "-24h", "-g", "_(REJECT|DROP): ", "-q", "-o", "cat"], timeout=15)
    blocked = len(out.splitlines()) if code == 0 and out else 0
    a.lines.append(f"Intentos de conexión bloqueados en las últimas 24 horas: <b>{blocked}</b>.")
    return a


def area_dns() -> Area:
    a = Area("dns", "Navegación protegida", "preferences-web-browser-shortcuts")
    on = Path("/etc/systemd/resolved.conf.d/50-nandios-quad9.conf").exists()
    code, _ = run(["systemctl", "is-active", "--quiet", "systemd-resolved"])
    if on and code == 0 and Path("/run/systemd/resolved.conf.d/99-nandios-dns-fallback.conf").exists():
        a.status = "En pausa en esta red"
        a.lines.append("Esta red no deja usar Quad9 (pasa en oficinas, escuelas o redes con proxy), así que "
                       "por ahora usás el DNS de la red para no quedarte sin internet. Vuelve sola cuando "
                       "te conectes a otra red.")
    elif on and code == 0:
        a.status = "Activa"
        a.lines.append("Las páginas conocidas por phishing, estafas y virus no se abren, en ningún navegador "
                       "ni programa. Usa Quad9 (Suiza, sin fines de lucro, no guarda tu IP) con conexión cifrada.")
    else:
        a.flag(WARN, "dns-off", "Desactivada")
        a.lines.append("Las páginas de estafas y virus no se bloquean antes de abrirse. Activala salvo que tu "
                       "empresa use su propio DNS.")
    return a


VPN_TEXT = ("Una VPN gratuita (Cloudflare WARP) que te protege cuando el Wi-Fi es público: en bares, "
            "aeropuertos u hoteles, todo lo que hacés en internet viaja cifrado y nadie en esa red puede "
            "espiarlo. En tu casa o en el trabajo no hace falta: se apaga sola.")


def vpn_status() -> dict:
    code, out = run(["/usr/lib/nandios/nandios-warp", "status"], timeout=15)
    return dict(line.split("=", 1) for line in out.splitlines() if "=" in line) if code == 0 else {}


def area_vpn() -> Area:
    a = Area("vpn", "VPN en Wi-Fi públicas", "network-vpn")
    st = vpn_status()
    if st.get("installed") != "yes":
        a.level, a.status = INFO, "Sin activar"
        a.lines.append(VPN_TEXT)
        a.lines.append("Es gratis y no hace falta crear una cuenta.")
    elif st.get("wanted") != "yes":
        a.level, a.status = INFO, "Apagada"
        a.lines.append(VPN_TEXT)
    elif st.get("connected") == "yes":
        a.status = "Conectada: estás en un Wi-Fi público"
        a.lines.append("Tu conexión viaja cifrada por Cloudflare WARP. La navegación protegida sigue activa.")
    else:
        a.status = "Lista"
        a.lines.append("Se prende sola cuando te conectás a un Wi-Fi público y se apaga en tu casa o trabajo.")
        a.lines.append(f"<span style='color:{STEEL}'>Cloudflare WARP {st.get('version', '').split('-')[0]}, "
                       "bajada de Cloudflare en esta PC.</span>")
    return a


def area_system() -> Area:
    a = Area("sys", "Protección del sistema", "preferences-system")
    lsm = Path("/sys/kernel/security/lsm").read_text() if Path("/sys/kernel/security/lsm").exists() else ""
    if "apparmor" in lsm:
        a.status = "AppArmor activo"
        a.lines.append("Los programas trabajan encerrados: si uno es atacado, no puede tocar el resto del sistema.")
    else:
        a.flag(WARN, "apparmor-reboot", "Reiniciá para activar AppArmor")
        a.lines.append("La protección que encierra a los programas se activa en el próximo reinicio.")
    try:
        kptr = Path("/proc/sys/kernel/kptr_restrict").read_text().strip()
    except OSError:
        kptr = ""
    a.lines.append("Ajustes del sistema contra ataques comunes: " + ("<b>aplicados</b>." if kptr == "2" else "pendientes."))
    st = read_kv(STATE_DIR / "state")
    if st.get("integrity_last"):
        changed = int(st.get("integrity_changed") or 0)
        if changed:
            a.flag(BAD, f"integrity-{changed}", "Cambiaron archivos del sistema")
            a.lines.append(f"<b>{changed}</b> programas del sistema son distintos a los originales y no fue por "
                           "una actualización. Pedí asistencia técnica a NANDI.")
        else:
            a.lines.append(f"Integridad: ningún programa del sistema fue modificado (revisado {ago(float(st['integrity_last']))}).")
    if st.get("vuln_last"):
        n, fixable = int(st.get("vuln_count") or 0), int(st.get("vuln_fixable") or 0)
        if not n:
            a.lines.append("Ningún programa instalado tiene fallas de seguridad públicas conocidas.")
        elif fixable:
            a.lines.append(f"<b>{n}</b> programa{'s' if n != 1 else ''} con fallas de seguridad conocidas; "
                           f"{fixable} ya tiene{'n' if fixable != 1 else ''} arreglo y se instala{'n' if fixable != 1 else ''} "
                           "con la próxima actualización.")
            a.flag(WARN, "vuln-fixable", "Hay arreglos de seguridad para instalar")
        else:
            a.lines.append(f"<b>{n}</b> programa{'s' if n != 1 else ''} con fallas conocidas todavía sin arreglo "
                           "publicado. NandiOS lo instala apenas exista.")
    score = st.get("lynis_score")
    if score:
        a.lines.append(f"Puntaje de seguridad (Lynis): <b>{score}</b> de 100.")
    return a


def area_account() -> Area:
    a = Area("acc", "Cuenta y acceso", "system-users")
    a.status = "Tu cuenta está protegida"
    code, out = run(["kreadconfig6", "--file", "kscreenlockerrc", "--group", "Daemon", "--key", "Autolock",
                     "--default", "true"])
    if out.strip() == "false":
        a.flag(WARN, "autolock-off", "La pantalla no se bloquea sola")
        a.lines.append("Si te alejás de la PC, cualquiera puede usarla. Conviene que se bloquee sola.")
    else:
        a.lines.append("La pantalla se bloquea sola cuando no usás la PC.")
    autologin = any("User=" in line and not line.strip().endswith("User=")
                    for f in Path("/etc/sddm.conf.d").glob("*.conf") for line in f.read_text().splitlines()
                    if line.strip().startswith("User=")) if Path("/etc/sddm.conf.d").exists() else False
    if autologin:
        a.flag(WARN, "autologin", "La PC entra sin contraseña")
        a.lines.append("La PC entra sin contraseña al encenderla.")
    a.lines.append("Después de 3 contraseñas incorrectas la cuenta se bloquea 10 minutos (contra quien intenta adivinarla).")
    code, _ = run(["systemctl", "is-active", "--quiet", "rustdesk"])
    code2, _ = run(["systemctl", "is-active", "--quiet", "sshd"])
    if code == 0:
        a.lines.append("Soporte remoto <b>abierto</b> ahora: se cierra al cerrar RustDesk.")
    elif code2 == 0:
        a.flag(WARN, "ssh-on", "El acceso remoto por SSH está activo")
        a.lines.append("El acceso remoto por SSH está activo.")
    else:
        a.lines.append("Nadie puede conectarse a tu PC de forma remota.")
    _, src = run(["findmnt", "-no", "SOURCE", "/"])
    _, types = run(["lsblk", "-sno", "TYPE", src.split("[")[0].strip()]) if src else (1, "")
    if "crypt" in types:
        a.lines.append("Disco <b>cifrado</b>: si te roban la PC, no pueden leer tus archivos.")
    else:
        a.lines.append(f"<span style='color:{STEEL}'>El disco no está cifrado (se elige al instalar). En notebooks "
                       "conviene cifrarlo.</span>")
    return a


def area_care() -> Area:
    a = Area("care", "Actualizaciones y copias", "system-software-update")
    up = read_kv(Path("/var/lib/nandios-update/state"))
    result = up.get("result", "")
    if result == "error":
        a.flag(WARN, "update-error", "La última actualización falló")
    else:
        a.status = "Al día"
    last = float(up.get("last_run") or 0)
    a.lines.append(f"Actualizaciones de seguridad: automáticas, última {ago(last)}.")
    conf = read_kv(Path.home() / ".config/nandios-backup.conf")
    if not conf.get("uuid"):
        a.flag(WARN, "backup-none", "Falta configurar las copias de seguridad")
        a.lines.append("Copias de seguridad: <b>sin configurar</b>. Si un virus o un disco roto se lleva tus "
                       "archivos, no hay de dónde recuperarlos.")
    else:
        a.lines.append(f"Copias de seguridad: última {ago(float(conf.get('last') or 0))}.")
    code, out = run(["snapper", "-c", "root", "--csvout", "list", "--columns", "number"], timeout=10)
    n = max(len(out.splitlines()) - 2, 0) if code == 0 else 0
    a.lines.append(f"Instantáneas del sistema para volver atrás: <b>{n}</b>.")
    return a


def events(paths: tuple = (SYS_EVENTS, USER_EVENTS)) -> list[tuple[float, str, str, str]]:
    """(time, kind, text, extra) newest first; by default the system's and this user's."""
    out = []
    for path in paths:
        try:
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                p = line.split(chr(9))
                if len(p) >= 3:
                    out.append((float(p[0]), p[1], p[2], p[3] if len(p) > 3 else ""))
        except (OSError, ValueError):
            pass
    return sorted(out, reverse=True)


def describe(kind: str, text: str, extra: str) -> tuple[str, str]:
    """(icon, sentence) in plain words."""
    if kind == "virus":
        return "security-low", f"Amenaza bloqueada: «{os.path.basename(extra)}» tenía {text}. Está en cuarentena."
    if kind == "usb":
        n = int(extra or 0)
        return "drive-removable-media", (f"Pendrive «{text}» analizado: limpio." if not n
                                         else f"Pendrive «{text}»: {n} amenaza{'s' if n != 1 else ''} bloqueada{'s' if n != 1 else ''}.")
    if kind == "integrity":
        return "security-medium", text + "."
    if kind == "audit":
        return "security-high", "Revisión de seguridad completa."
    if kind == "network":
        return "network-wireless", text + "."
    if kind == "vpn":
        return "network-vpn", text + "."
    if kind == "dns":
        return "preferences-web-browser-shortcuts", text + "."
    if kind == "quarantine":
        return "edit-delete", text + "."
    return "dialog-information", text


# ---------------------------------------------------------- "Omitir"
# Alerts the person chose to skip, by signature (card + its problem ids): a
# different problem in the same card has another signature and shows again.
DISMISSED = Path.home() / ".config" / "nandios-seguridad-omitidas.json"


def load_dismissed() -> set:
    try:
        return set(json.loads(DISMISSED.read_text()))
    except (OSError, ValueError):
        return set()


def save_dismissed(sigs: set) -> None:
    DISMISSED.parent.mkdir(parents=True, exist_ok=True)
    DISMISSED.write_text(json.dumps(sorted(sigs)))


# --------------------------------------------------------------- window
class Loader(QObject):
    done = Signal(object)

    def load(self) -> None:
        def body() -> None:
            areas = []
            for f in (area_antivirus, area_firewall, area_dns, area_vpn, area_system, area_account, area_care):
                try:
                    areas.append(f())
                except Exception as e:   # one broken check never hides the rest
                    areas.append(Area("x", f.__name__, "dialog-warning", WARN, "No se pudo revisar", [str(e)]))
            self.done.emit(areas)
        threading.Thread(target=body, daemon=True).start()


class Tile(QWidget):
    def __init__(self, area: Area, actions: list, dismissed: bool = False, on_dismiss=None,
                 on_restore=None) -> None:
        super().__init__()
        from PySide6.QtWidgets import QFrame
        frame = QFrame()
        frame.setObjectName("tile")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(frame)
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(6)
        head = QHBoxLayout()
        ico = QLabel()
        ico.setPixmap(QIcon.fromTheme(area.icon, QIcon.fromTheme("security-high")).pixmap(32, 32))
        head.addWidget(ico)
        head.addWidget(label(area.title, "cardTitle"), 1)
        lay.addLayout(head)
        alert = area.level in (WARN, BAD)
        if alert and dismissed:
            lay.addWidget(label(f"{dot(STEEL)} <b>{area.status}</b> "
                                f"<span style='color:{STEEL}'>· alerta omitida</span>"))
            actions = list(actions) + [button("Volver a avisarme", on_restore)]
        else:
            lay.addWidget(label(f"{dot(COLORS[area.level])} <b>{area.status}</b>"))
            if alert:
                actions = list(actions) + [button("Omitir esta alerta", on_dismiss)]
        for line in area.lines:
            lay.addWidget(label(line, css_class="muted"))
        lay.addStretch(1)
        if actions:
            row = QHBoxLayout()
            row.setSpacing(8)
            for b in actions:
                row.addWidget(b)
            row.addStretch(1)
            lay.addLayout(row)


class SecurityWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Seguridad de NandiOS")
        self.setWindowIcon(QIcon.fromTheme("security-high"))
        self.setStyleSheet(EXTRA_STYLE)
        self.resize(1000, 720)
        self.areas: list[Area] = []
        self.scan_proc: QProcess | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 20)
        root.setSpacing(14)
        root.addLayout(header("Seguridad de NandiOS",
                              "Protección de NANDI, especialistas en ciberseguridad.", "security-high"))
        inner = QWidget()
        self.lay = QVBoxLayout(inner)
        self.lay.setContentsMargins(0, 8, 12, 8)
        self.lay.setSpacing(16)

        hero, h = card("hero")
        h.setContentsMargins(26, 20, 26, 20)
        top = QHBoxLayout()
        top.setSpacing(18)
        self.shield = QLabel()
        top.addWidget(self.shield, alignment=Qt.AlignTop)
        texts = QVBoxLayout()
        self.status = label("Revisando tu PC…", "big")
        self.detail = label("", css_class="muted")
        texts.addWidget(self.status)
        texts.addWidget(self.detail)
        top.addLayout(texts, 1)
        h.addLayout(top)
        self.bar = QProgressBar()
        self.bar.setStyleSheet(BAR_STYLE)
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 0)
        self.bar.hide()
        h.addWidget(self.bar)
        row = QHBoxLayout()
        self.check_button = button("Revisar ahora", self.audit_now, "primary")
        self.scan_button = button("Analizar Descargas y Escritorio", self.scan_now)
        row.addWidget(self.check_button)
        row.addWidget(self.scan_button)
        row.addStretch(1)
        h.addLayout(row)
        self.lay.addWidget(hero)

        self.grid = QGridLayout()
        self.grid.setSpacing(14)
        self.lay.addLayout(self.grid)

        hist, hl = card()
        hl.addWidget(label("Historial de protección", "cardTitle"))
        hl.addWidget(label("Lo que hizo la protección de tu PC, lo más nuevo arriba.", css_class="muted"))
        self.history = QVBoxLayout()
        self.history.setSpacing(4)
        hl.addLayout(self.history)
        self.lay.addWidget(hist)
        self.lay.addStretch(1)
        root.addWidget(scrollable(inner), 1)

        footer = QHBoxLayout()
        footer.addWidget(label("¿Algo te parece raro? Pedí asistencia en la Bienvenida → Soporte técnico NANDI.",
                               css_class="muted"), 1)
        footer.addWidget(button("Cerrar", self.close))
        root.addLayout(footer)

        self.loader = Loader()
        self.loader.done.connect(self.show_areas)
        self.refresh()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll_running)
        self.timer.start(4000)

    # ------------------------------------------------------- state
    def refresh(self) -> None:
        self.loader.load()

    def show_areas(self, areas: list[Area]) -> None:
        self.areas = areas
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                w.hide()          # gone now, not at the next event loop (no overlap)
                w.deleteLater()
        # forget skipped alerts that are gone: if the problem comes back, it alerts again
        current = {a.signature() for a in areas if a.level in (WARN, BAD)}
        dismissed = load_dismissed() & current
        save_dismissed(dismissed)
        for i, a in enumerate(areas):
            sig = a.signature()
            self.grid.addWidget(Tile(a, self.actions_for(a), sig in dismissed,
                                     lambda _=False, a=a: self.dismiss(a),
                                     lambda _=False, sg=sig: self.restore(sg)), i // 2, i % 2)
        active = [a for a in areas if a.level in (WARN, BAD) and a.signature() not in dismissed]
        worst = BAD if any(a.level == BAD for a in active) else WARN if active else OK
        attention = [a.title for a in active]
        if worst == OK and dismissed:
            n = len(dismissed)
            self.set_hero("security-high", OK_GREEN, "Todo en orden",
                          f"Tu PC está protegida. Omitiste {n} aviso{'s' if n != 1 else ''}: "
                          "lo ves en gris en su tarjeta y podés volver a activarlo cuando quieras.")
        elif worst == OK:
            self.set_hero("security-high", OK_GREEN, "Tu PC está protegida",
                          "Antivirus, firewall, navegación protegida y protección del sistema funcionando. "
                          "No tenés que hacer nada.")
        elif worst == WARN:
            self.set_hero("security-medium", WARN_AMBER, "Hay algo para revisar",
                          "Tu PC está protegida, pero conviene mirar: " + ", ".join(attention) + ".")
        else:
            self.set_hero("security-low", BAD_RED, "Tu PC necesita atención",
                          "Revisá: " + ", ".join(attention) + ". Si no sabés qué hacer, pedí asistencia a NANDI.")
        self.fill_history()
        self.poll_running()

    def set_hero(self, icon: str, color: str, title: str, text: str) -> None:
        self.shield.setPixmap(QIcon.fromTheme(icon, QIcon.fromTheme("security-high")).pixmap(64, 64))
        self.status.setText(f"<span style='color:{color}'>{title}</span>")
        self.detail.setText(text)

    def fill_history(self) -> None:
        while self.history.count():
            item = self.history.takeAt(0)
            if item.layout():
                while item.layout().count():
                    w = item.layout().takeAt(0).widget()
                    if w:
                        w.deleteLater()
            elif item.widget():
                item.widget().deleteLater()
        evs = events()[:15]
        if not evs:
            self.history.addWidget(label("Todavía no hay nada para contar: todo tranquilo.", css_class="muted"))
            return
        for t, kind, text, extra in evs:
            icon, sentence = describe(kind, text, extra)
            row = QHBoxLayout()
            ico = QLabel()
            ico.setPixmap(QIcon.fromTheme(icon, QIcon.fromTheme("dialog-information")).pixmap(20, 20))
            row.addWidget(ico)
            row.addWidget(label(f"<span style='color:{STEEL}'>{when(t)}</span>&nbsp;&nbsp;{sentence}"), 1)
            self.history.addLayout(row)

    def actions_for(self, a: Area) -> list:
        if a.key == "av":
            acts = []
            n = quarantine_count()
            if n:
                acts.append(button(f"Cuarentena ({n})", self.open_quarantine))
            return acts
        if a.key == "fw":
            acts = []
            for uuid, name, _ctype, zone in active_networks():
                if zone == "nandios-privada":
                    acts.append(button(f"«{name}» es pública", lambda _=False, u=uuid: self.helper("zone", u, "publica")))
                else:
                    acts.append(button(f"«{name}» es de confianza", lambda _=False, u=uuid: self.helper("zone", u, "privada")))
            return acts
        if a.key == "dns":
            on = a.level == OK
            return [button("Desactivar" if on else "Activar", lambda _=False: self.toggle_dns(on),
                           "" if on else "primary")]
        if a.key == "vpn":
            st = vpn_status()
            if st.get("installed") != "yes":
                return [button("Activar la VPN", self.vpn_install, "primary")]
            if st.get("wanted") != "yes":
                return [button("Activar", lambda: self.helper("vpn", "on"), "primary"),
                        button("Quitar", lambda: self.helper("vpn", "remove"))]
            return [button("Desactivar", lambda: self.helper("vpn", "off"))]
        if a.key == "sys" and a.level == WARN and "AppArmor" in a.status:
            return [button("Reiniciar ahora", self.reboot, "primary")]
        if a.key == "sys" and "arreglos de seguridad" in a.status:
            return [button("Actualizar ahora", lambda: QProcess.startDetached("nandios-update", []), "primary")]
        if a.key == "acc" and "no se bloquea" in a.status:
            return [button("Activar el bloqueo", self.enable_lock, "primary")]
        if a.key == "care":
            return [button("NandiOS Update", lambda: QProcess.startDetached("nandios-update", [])),
                    button("Copias de seguridad", lambda: QProcess.startDetached("nandios-backup", []))]
        return []

    def poll_running(self) -> None:
        running = read_kv(STATE_DIR / "running").get("running")
        busy = bool(running) or self.scan_proc is not None
        self.bar.setVisible(busy)
        self.check_button.setEnabled(not running)
        self.scan_button.setEnabled(self.scan_proc is None)
        if running:
            what = {"antivirus": "analizando toda tu carpeta personal con el antivirus",
                    "integrity": "verificando que ningún programa del sistema haya sido modificado",
                    "vulnerabilities": "buscando programas con fallas de seguridad conocidas",
                    "score": "calculando el puntaje de seguridad"}.get(running, "revisando")
            self.detail.setText(f"Revisión en curso: {what}. Podés seguir usando la PC.")
            self.was_running = True
        elif getattr(self, "was_running", False):
            self.was_running = False
            self.refresh()

    # ------------------------------------------------------- actions
    def dismiss(self, area: Area) -> None:
        if area.level == BAD and QMessageBox.question(
                self, "Omitir esta alerta",
                f"«{area.status}» es importante para la seguridad de tu PC.\n\n¿Omitirla igual? Si cambia "
                "algo, te vamos a volver a avisar.") != QMessageBox.Yes:
            return
        save_dismissed(load_dismissed() | {area.signature()})
        self.show_areas(self.areas)

    def restore(self, sig: str) -> None:
        save_dismissed(load_dismissed() - {sig})
        self.show_areas(self.areas)

    def helper(self, *args: str) -> None:
        proc = QProcess(self)
        proc.finished.connect(lambda *_: (proc.deleteLater(), self.refresh()))
        proc.start("pkexec", [HELPER, *args])

    def vpn_install(self) -> None:
        if VpnDialog(self).exec() != QDialog.Accepted:
            return
        self.detail.setText("Activando la VPN: bajando Cloudflare WARP directo de Cloudflare y verificando su "
                            "firma. Tarda un minuto…")
        self.bar.show()
        self.helper("vpn", "install")

    def audit_now(self) -> None:
        self.helper("audit-now")
        self.detail.setText("Revisión en curso…")
        self.bar.show()

    def toggle_dns(self, on: bool) -> None:
        if on and QMessageBox.question(
                self, "Navegación protegida",
                "Sin la navegación protegida, las páginas de estafas y virus se abren normalmente.\n\n"
                "Desactivala solo si tu empresa usa su propio DNS. ¿Desactivar?") != QMessageBox.Yes:
            return
        self.helper("dns", "off" if on else "on")

    def enable_lock(self) -> None:
        run(["kwriteconfig6", "--file", "kscreenlockerrc", "--group", "Daemon", "--key", "Autolock", "true"])
        self.refresh()

    def reboot(self) -> None:
        if not QProcess.startDetached("qdbus6", ["org.kde.LogoutPrompt", "/LogoutPrompt", "promptReboot"]):
            QProcess.startDetached("systemctl", ["reboot"])

    def scan_now(self) -> None:
        paths = [str(Path.home() / d) for d in ("Descargas", "Downloads", "Escritorio", "Desktop")
                 if (Path.home() / d).is_dir()]
        if not any(Path("/var/lib/clamav", n).exists() for n in ("main.cvd", "main.cld")):
            QMessageBox.information(self, "Antivirus", "Las firmas de virus todavía se están descargando. "
                                    "Probá en unos minutos.")
            return
        USER_QUAR.mkdir(parents=True, exist_ok=True)
        os.chmod(USER_QUAR, 0o700)
        if os.path.exists(SOCK):
            prog, args = "clamdscan", [f"--config-file={CLAMD_CONF}", "--fdpass", "--multiscan"]
        else:
            prog, args = "clamscan", ["-r", "--max-filesize=100M"]
        self.scan_proc = QProcess(self)
        self.scan_proc.setProcessChannelMode(QProcess.MergedChannels)
        self.scan_proc.finished.connect(self.scan_done)
        self.scan_proc.start(prog, args + ["--infected", "--no-summary", f"--move={USER_QUAR}"] + paths)
        self.detail.setText("Analizando Descargas y Escritorio… Podés seguir usando la PC.")
        self.poll_running()

    def scan_done(self, *_):
        out = bytes(self.scan_proc.readAll()).decode(errors="replace")
        self.scan_proc.deleteLater()
        self.scan_proc = None
        found = [line[:-6].rsplit(": ", 1) for line in out.splitlines() if line.endswith(" FOUND") and ": " in line]
        USER_EVENTS.parent.mkdir(parents=True, exist_ok=True)
        with open(USER_EVENTS, "a", encoding="utf-8") as f:
            for file, name in found:
                f.write(f"{int(time.time())}\tvirus\t{name}\t{file}\n")
        if found:
            QMessageBox.warning(self, "Amenazas bloqueadas",
                                f"Encontramos {len(found)} archivo{'s' if len(found) != 1 else ''} con virus y "
                                "los pasamos a la cuarentena. Ya no pueden hacer daño.")
        else:
            QMessageBox.information(self, "Análisis terminado", "Descargas y Escritorio están limpios.")
        self.refresh()

    def open_quarantine(self) -> None:
        QuarantineDialog(self).exec()
        self.refresh()


class VpnDialog(QDialog):
    """Explains the VPN and asks to accept Cloudflare's terms before it is downloaded."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        from PySide6.QtWidgets import QCheckBox
        self.setWindowTitle("VPN en Wi-Fi públicas")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 20)
        lay.setSpacing(12)
        lay.addWidget(label("VPN gratuita para Wi-Fi públicas", "big"))
        lay.addWidget(label(VPN_TEXT))
        lay.addWidget(label(
            "• Es <b>Cloudflare WARP</b>: gratis, sin cuenta y sin límite de datos.<br>"
            "• NandiOS la baja <b>directo de Cloudflare</b> y verifica su firma digital antes de instalarla.<br>"
            "• Se prende y se apaga sola según la red. La podés desactivar cuando quieras desde acá.",
            css_class="muted"))
        self.accept_box = QCheckBox("Acepto los términos de uso de Cloudflare")
        lay.addWidget(self.accept_box)
        link = f"style='color:{GOLD}'"
        lay.addWidget(label(f"<a {link} href='https://www.cloudflare.com/application/terms/'>Términos de uso</a>"
                            f" · <a {link} href='https://www.cloudflare.com/application/privacypolicy/'>"
                            "Privacidad</a> (en inglés)", css_class="muted"))
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(button("Cancelar", self.reject))
        self.ok = button("Activar la VPN", self.accept, "primary")
        self.ok.setEnabled(False)
        self.accept_box.toggled.connect(self.ok.setEnabled)
        row.addWidget(self.ok)
        lay.addLayout(row)
        # wrapped labels need a width before Qt can know their height
        self.setMinimumWidth(640)
        self.setMinimumHeight(self.sizeHint().height() + 40)


class QuarantineDialog(QDialog):
    def __init__(self, parent: SecurityWindow) -> None:
        super().__init__(parent)
        self.parent_window = parent
        self.setWindowTitle("Cuarentena")
        self.resize(640, 420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 18)
        lay.addWidget(label("Cuarentena", "big"))
        lay.addWidget(label("Archivos con virus, guardados donde no pueden hacer daño. Lo más seguro es "
                            "eliminarlos. Restaurá uno solo si un técnico te confirma que es una falsa alarma.",
                            css_class="muted"))
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(button("Restaurar", self.restore))
        row.addWidget(button("Eliminar", self.delete, "primary"))
        row.addWidget(button("Cerrar", self.accept))
        lay.addLayout(row)
        self.fill()

    def fill(self) -> None:
        self.list.clear()
        for name, path, system in quarantine_items():
            item = QListWidgetItem(QIcon.fromTheme("security-low"), name)
            item.setData(Qt.UserRole, (str(path), system))
            self.list.addItem(item)
        for t, threat, path in system_quarantine():
            item = QListWidgetItem(QIcon.fromTheme("security-low"),
                                   f"{os.path.basename(path)}  ({threat}, {when(t)})")
            item.setData(Qt.UserRole, (os.path.basename(path), True))
            self.list.addItem(item)

    def selected(self):
        item = self.list.currentItem()
        return item.data(Qt.UserRole) if item else None

    def delete(self) -> None:
        sel = self.selected()
        if not sel:
            return
        path, system = sel
        if system:
            subprocess.run(["pkexec", HELPER, "quarantine-delete", os.path.basename(path)])
        else:
            Path(path).unlink(missing_ok=True)
        self.fill()

    def restore(self) -> None:
        sel = self.selected()
        if not sel or QMessageBox.question(
                self, "Restaurar", "Este archivo tenía un virus. Restauralo solo si un técnico te confirmó "
                "que es una falsa alarma. ¿Restaurar en Descargas?") != QMessageBox.Yes:
            return
        path, system = sel
        if system:
            subprocess.run(["pkexec", HELPER, "quarantine-restore", os.path.basename(path)])
        else:
            dest = Path.home() / "Descargas"
            dest = dest if dest.is_dir() else Path.home()
            Path(path).rename(dest / Path(path).name)
        self.fill()


def main() -> int:
    app = make_app(APP_ID, sys.argv)
    w = SecurityWindow()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
