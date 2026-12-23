#!/usr/bin/env python3
"""Mi PC anda mal: one-click check-up and repair for NandiOS.

Checks the usual suspects (disk, internet, updates, a stuck installer, failed
services, sound, printers, clock, memory, battery), fixes what it can with one
button (root repairs through nandios-fix, one password) and, if that is not
enough, writes a report for NANDI's (paid) remote support and opens RustDesk.
See docs/22-mi-pc-anda-mal.md.
"""
import os
import re
import shutil
import sys
import threading
import time
from dataclasses import dataclass, field

sys.path.insert(0, "/usr/lib/nandios")
from nandiui import (  # noqa: E402
    BAD_RED, GOLD, OK_GREEN, STEEL, WARN_AMBER, button, card, dot, header, label, launch, make_app, run,
    scrollable,
)
from PySide6.QtCore import QObject, QProcess, QStandardPaths, QUrl, Signal  # noqa: E402
from PySide6.QtGui import QDesktopServices, QIcon  # noqa: E402
from PySide6.QtWidgets import QHBoxLayout, QMessageBox, QVBoxLayout, QWidget  # noqa: E402

APP_ID = "nandios-ayuda"
FIX = "/usr/lib/nandios/nandios-fix"
SUPPORT_URL = "https://nandi.com.ar"


@dataclass
class Check:
    title: str
    state: str                     # ok | warn | bad | info
    detail: str
    root_fix: list[str] = field(default_factory=list)   # nandios-fix actions
    user_fix: str = ""             # name of a method of Ayuda
    open_cmd: list[str] = field(default_factory=list)   # "Abrir ..." instead of a fix
    open_text: str = ""


# ------------------------------------------------------------------ checks
def check_disk() -> Check:
    worst = None
    for mount in ("/", os.path.expanduser("~")):
        try:
            st = os.statvfs(mount)
        except OSError:
            continue
        total, free = st.f_blocks * st.f_frsize, st.f_bavail * st.f_frsize
        used = 1 - free / total if total else 0
        if worst is None or used > worst[0]:
            worst = (used, free)
    used, free = worst or (0, 0)
    gb = free / 1e9
    if used > 0.92:
        return Check("Espacio en disco", "bad", f"Quedan {gb:.1f} GB libres: el disco está casi lleno.",
                     root_fix=["cleanup"], user_fix="clean_user_cache")
    if used > 0.80:
        return Check("Espacio en disco", "warn", f"Quedan {gb:.1f} GB libres.",
                     root_fix=["cleanup"], user_fix="clean_user_cache")
    return Check("Espacio en disco", "ok", f"{gb:.0f} GB libres.")


def check_internet() -> Check:
    # the state NetworkManager already knows ("check" may need privileges)
    code, out = run(["nmcli", "networking", "connectivity"], timeout=20)
    state = out.strip() if code == 0 else "unknown"
    if state not in ("full", "limited", "portal", "none"):
        # no connectivity check configured: try for real, against a file that exists
        code, _ = run(["curl", "-fsS", "-o", "/dev/null", "--max-time", "10",
                       "https://repo.rettercorp.com/policy/updates.txt"])
        state = "full" if code == 0 else "none"
    if state == "full":
        code, _ = run(["getent", "hosts", "repo.rettercorp.com"], timeout=10)
        if code == 0:
            return Check("Internet", "ok", "Conectado.")
        return Check("Internet", "bad", "Hay conexión pero no se resuelven nombres (DNS).", root_fix=["network"])
    if state in ("limited", "portal"):
        return Check("Internet", "warn", "Conexión limitada: puede que la red pida iniciar sesión en el navegador.",
                     root_fix=["network"])
    return Check("Internet", "bad", "Sin conexión a internet. Revisá el Wi-Fi o el cable.", root_fix=["network"])


def check_updates() -> Check:
    st = {}
    try:
        with open("/var/lib/nandios-update/state", encoding="utf-8") as f:
            st = dict(line.rstrip("\n").split("=", 1) for line in f if "=" in line)
    except OSError:
        pass
    upd = ["nandios-update"]
    if st.get("reboot_needed") == "1" or os.path.exists("/run/nandios-update-reboot"):
        return Check("Actualizaciones", "warn", "Hay actualizaciones instaladas que necesitan reiniciar.",
                     open_cmd=upd, open_text="Abrir NandiOS Update")
    if st.get("result") == "error":
        return Check("Actualizaciones", "bad", st.get("message", "La última actualización falló."),
                     open_cmd=upd, open_text="Abrir NandiOS Update")
    if st.get("result") == "paused":
        return Check("Actualizaciones", "info", st.get("message", "NANDI pausó las actualizaciones."))
    last = int(st.get("last_run", "0") or 0)
    if last and time.time() - last > 14 * 86400:
        return Check("Actualizaciones", "warn", "Hace más de dos semanas que la PC no se actualiza.",
                     open_cmd=upd, open_text="Abrir NandiOS Update")
    return Check("Actualizaciones", "ok", "El sistema está al día.")


def check_pacman_lock() -> Check | None:
    if os.path.exists("/var/lib/pacman/db.lck"):
        code, _ = run(["pgrep", "-x", "pacman"])
        if code != 0:
            return Check("Instalación de programas", "bad",
                         "Quedó trabada (por ejemplo, por un corte de luz durante una actualización).",
                         root_fix=["unlock"])
    return None


def failed_units() -> list[str]:
    code, out = run(["systemctl", "--failed", "--no-legend", "--plain"])
    return [line.split()[0] for line in out.splitlines() if line.strip()] if code == 0 else []


def disk_of(unit: str) -> str:
    """Device behind a failed .mount unit, or "" (not a mount, network share, unplugged)."""
    if not unit.endswith(".mount"):
        return ""
    code, out = run(["systemctl", "show", "-p", "What", "--value", "--", unit])
    dev = out.strip()
    return os.path.realpath(dev) if code == 0 and dev.startswith("/dev/") and os.path.exists(dev) else ""


def check_mounts() -> Check | None:
    # restarting the unit cannot fix a dirty volume: send the person to the disk tool
    disks = [(u, d) for u in failed_units() if (d := disk_of(u))]
    if not disks:
        return None
    unit, dev = disks[0]
    where = run(["systemctl", "show", "-p", "Where", "--value", "--", unit])[1].strip()
    more = f" Hay {len(disks) - 1} más sin abrir." if len(disks) > 1 else ""
    return Check("Un disco no abre", "bad", f"No se pudo abrir {where or dev}.{more}",
                 open_cmd=["nandios-discos", "--dispositivo", dev], open_text="Revisar el disco")


def check_services() -> Check:
    units = [u for u in failed_units() if not disk_of(u)]
    if units:
        return Check("Servicios del sistema", "warn", "Con fallas: " + ", ".join(units[:5]),
                     root_fix=["restart-failed"])
    return Check("Servicios del sistema", "ok", "Todos funcionando.")


def check_sound() -> Check:
    if not shutil.which("wpctl"):
        return Check("Sonido", "info", "No se pudo revisar.")
    code, out = run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
    if code != 0:
        return Check("Sonido", "bad", "No se detecta ninguna salida de sonido.", user_fix="fix_sound")
    m = re.search(r"Volume:\s*([\d.]+)", out)
    vol = float(m.group(1)) if m else 1.0
    if "MUTED" in out:
        return Check("Sonido", "warn", "El sonido está silenciado.", user_fix="fix_sound")
    if vol < 0.05:
        return Check("Sonido", "warn", "El volumen está en cero.", user_fix="fix_sound")
    return Check("Sonido", "ok", f"Volumen al {vol * 100:.0f} %.")


def check_printers() -> Check | None:
    if not shutil.which("lpstat"):
        return None
    code, out = run(["lpstat", "-p"])
    if code != 0 or not out.strip():
        return None   # no printers configured: nothing to say
    paused = [line.split()[1] for line in out.splitlines()
              if line.startswith(("printer", "impresora")) and re.search(r"disabled|deshabilitad", line)]
    if paused:
        return Check("Impresoras", "warn", "En pausa: " + ", ".join(paused), root_fix=["printers"])
    return Check("Impresoras", "ok", "Listas para imprimir.")


def check_time() -> Check:
    code, out = run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"])
    if code == 0 and out.strip() == "no":
        return Check("Fecha y hora", "warn", "La hora no se está sincronizando por internet.", root_fix=["time"])
    return Check("Fecha y hora", "ok", "Sincronizada.")


def check_memory() -> Check:
    info = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":", 1)
            info[k] = int(v.split()[0])
    avail = info.get("MemAvailable", 0) / max(info.get("MemTotal", 1), 1)
    if avail < 0.10:
        code, out = run(["ps", "-eo", "rss=,comm=", "--sort=-rss"])
        top = ", ".join(line.split(None, 1)[1] for line in out.splitlines()[:3] if line.strip())
        return Check("Memoria", "warn", f"Queda poca memoria libre. Lo que más usa: {top}. Cerrá lo que no uses.")
    return Check("Memoria", "ok", f"{avail * 100:.0f} % disponible.")


def check_backup() -> Check:
    conf = {}
    try:
        with open(os.path.expanduser("~/.config/nandios-backup.conf"), encoding="utf-8") as f:
            conf = dict(line.rstrip("\n").split("=", 1) for line in f if "=" in line)
    except OSError:
        pass
    open_backup = dict(open_cmd=["nandios-backup"], open_text="Copias de seguridad")
    if not conf.get("uuid"):
        return Check("Copias de seguridad", "info", "No hay copias de tus archivos. Conviene configurarlas con "
                     "un disco externo.", **open_backup)
    last = int(conf.get("last", "0") or 0)
    days = (time.time() - last) / 86400 if last else None
    if days is None or days > 14:
        return Check("Copias de seguridad", "warn", "Hace más de dos semanas que no se hace una copia: "
                     "conectá el disco de copias.", **open_backup)
    return Check("Copias de seguridad", "ok", f"Última copia hace {int(days)} día{'s' if int(days) != 1 else ''}."
                 if days >= 1 else "Última copia hoy.")


def check_battery() -> Check | None:
    for bat in sorted(p for p in os.listdir("/sys/class/power_supply") if p.startswith("BAT")):
        base = f"/sys/class/power_supply/{bat}"
        full = design = 0
        for a, b in (("energy_full", "energy_full_design"), ("charge_full", "charge_full_design")):
            try:
                full, design = int(open(f"{base}/{a}").read()), int(open(f"{base}/{b}").read())
                break
            except (OSError, ValueError):
                continue
        if design:
            health = full / design
            state = "warn" if health < 0.6 else "ok"
            return Check("Batería", state, f"Conserva el {health * 100:.0f} % de su capacidad original."
                         + (" Conviene reemplazarla." if health < 0.6 else ""))
    return None


CHECKS = [check_disk, check_internet, check_updates, check_pacman_lock, check_mounts, check_services, check_sound,
          check_printers, check_time, check_backup, check_memory, check_battery]


def run_checks() -> list[Check]:
    found = []
    for f in CHECKS:
        try:
            c = f()
        except Exception as e:  # noqa: BLE001 - a check that breaks must not hide the others
            c = Check(f.__name__.replace("check_", "").capitalize(), "info", f"No se pudo revisar ({e}).")
        if c:
            found.append(c)
    return found


def report_text(checks: list[Check]) -> str:
    """Plain-text report for NANDI's technician. System facts only: no personal files."""
    def cmd(c, timeout=20):
        return run(c, timeout=timeout)[1]
    lines = ["Informe de NandiOS para soporte técnico NANDI", time.strftime("Fecha: %Y-%m-%d %H:%M"), ""]
    lines += ["== Revisión"] + [f"[{c.state}] {c.title}: {c.detail}" for c in checks] + [""]
    lines += ["== Sistema", cmd(["sh", "-c", "grep -E '^(PRETTY_NAME|VERSION_ID|BUILD_ID)=' /etc/os-release"]),
              "Kernel: " + cmd(["uname", "-r"]), "Encendida: " + cmd(["uptime", "-p"]),
              cmd(["sh", "-c", "grep -m1 'model name' /proc/cpuinfo"]),
              cmd(["sh", "-c", "lspci -nn | grep -iE 'vga|3d|display'"]), cmd(["free", "-h"]),
              cmd(["df", "-h", "-x", "tmpfs", "-x", "devtmpfs", "-x", "efivarfs"]), ""]
    lines += ["== Servicios con fallas", cmd(["systemctl", "--failed", "--no-legend"]) or "ninguno", ""]
    lines += ["== Actualizaciones", cmd(["cat", "/var/lib/nandios-update/state"]),
              cmd(["tail", "-n", "15", "/var/log/nandios-update.log"]),
              cmd(["sh", "-c", "grep -E '\\[ALPM\\] (upgraded|installed|removed)' /var/log/pacman.log | tail -n 20"]), ""]
    lines += ["== Errores desde el último arranque", cmd(["journalctl", "-b", "-p", "3", "--no-pager", "-n", "40",
                                                         "-o", "short-monotonic"], timeout=30)]
    return "\n".join(lines) + "\n"


class Runner(QObject):
    done = Signal(object)

    def start(self) -> None:
        threading.Thread(target=lambda: self.done.emit(run_checks()), daemon=True).start()


# ------------------------------------------------------------------ window
class Ayuda(QWidget):
    COLORS = {"ok": OK_GREEN, "warn": WARN_AMBER, "bad": BAD_RED, "info": STEEL}

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Mi PC anda mal")
        self.setWindowIcon(QIcon.fromTheme("tools-wizard", QIcon.fromTheme("nandios-logo")))
        self.resize(900, 680)
        self.checks: list[Check] = []
        self.proc: QProcess | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 20)
        root.setSpacing(14)
        root.addLayout(header("Mi PC anda mal",
                              "Revisamos tu computadora y arreglamos lo que se pueda, con un clic.",
                              "tools-wizard"))

        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(0, 8, 12, 8)
        lay.setSpacing(16)

        hero, h = card("hero")
        h.setContentsMargins(26, 22, 26, 22)
        self.summary = label("", "big")
        self.summary_detail = label("", css_class="muted")
        h.addWidget(self.summary)
        h.addWidget(self.summary_detail)
        row = QHBoxLayout()
        self.fix_all = button("Arreglar todo", self.fix_everything, "primary")
        self.recheck = button("Volver a revisar", self.start_checks)
        row.addWidget(self.fix_all)
        row.addWidget(self.recheck)
        row.addStretch(1)
        h.addLayout(row)
        self.progress = label("", "status")
        h.addWidget(self.progress)
        lay.addWidget(hero)

        results, r = card()
        r.addWidget(label("Qué revisamos", "cardTitle"))
        self.rows = QVBoxLayout()
        self.rows.setSpacing(10)
        r.addLayout(self.rows)
        lay.addWidget(results)

        help_card, s = card()
        s.addWidget(label("¿Sigue sin andar bien?", "cardTitle"))
        s.addWidget(label(
            "Generá un informe y pedí asistencia técnica remota a NANDI (servicio arancelado). El informe "
            "tiene datos del sistema, no tus archivos personales, y le ahorra tiempo al técnico.",
            css_class="muted"))
        srow = QHBoxLayout()
        srow.addWidget(button("Generar informe", self.make_report))
        srow.addWidget(button("Pedir asistencia en nandi.com.ar",
                              lambda: QDesktopServices.openUrl(QUrl(SUPPORT_URL)), "primary"))
        srow.addWidget(button("Abrir RustDesk", lambda: launch(self, ["nandios-soporte"], ["rustdesk"])))
        srow.addStretch(1)
        s.addLayout(srow)
        lay.addWidget(help_card)

        reset_card, rc = card()
        rc.addWidget(label("Último recurso: restablecer esta PC", "cardTitle"))
        rc.addWidget(label(
            "Si nada de lo anterior lo arregló, NandiOS puede quedar como recién instalado, conservando tus "
            "archivos o quitando todo (como en Windows).", css_class="muted"))
        rrow = QHBoxLayout()
        rrow.addWidget(button("Restablecer esta PC", lambda: launch(self, ["nandios-restablecer"])))
        rrow.addStretch(1)
        rc.addLayout(rrow)
        lay.addWidget(reset_card)
        lay.addStretch(1)
        root.addWidget(scrollable(inner), 1)

        footer = QHBoxLayout()
        footer.addStretch(1)
        footer.addWidget(button("Cerrar", self.close))
        root.addLayout(footer)

        self.runner = Runner()
        self.runner.done.connect(self.show_checks)
        self.start_checks()

    # ---------------------------------------------------------- checks
    def start_checks(self) -> None:
        self.summary.setText(f"{dot(STEEL)} Revisando tu computadora…")
        self.summary_detail.setText("")
        self.fix_all.setEnabled(False)
        self.recheck.setEnabled(False)
        self.runner.start()

    def show_checks(self, checks: list) -> None:
        self.checks = checks
        while self.rows.count():
            item = self.rows.takeAt(0)
            if item.layout():
                while item.layout().count():
                    w = item.layout().takeAt(0).widget()
                    if w:
                        w.deleteLater()
        for c in checks:
            row = QHBoxLayout()
            row.addWidget(label(f"{dot(self.COLORS[c.state])} <b>{c.title}</b><br>"
                                f"<span style='color:{STEEL}'>{c.detail}</span>"), 1)
            if c.state == "info" and c.open_cmd:
                row.addWidget(button(c.open_text, lambda _=False, cmd=c.open_cmd: launch(self, cmd)))
            if c.state in ("warn", "bad"):
                if c.open_cmd:
                    row.addWidget(button(c.open_text, lambda _=False, cmd=c.open_cmd: launch(self, cmd)))
                elif c.root_fix or c.user_fix:
                    row.addWidget(button("Arreglar", lambda _=False, ch=c: self.fix([ch])))
            self.rows.addLayout(row)
        problems = [c for c in checks if c.state in ("warn", "bad")]
        fixable = [c for c in problems if c.root_fix or c.user_fix]
        if not problems:
            self.summary.setText(f"{dot(OK_GREEN)} Todo en orden")
            self.summary_detail.setText("No encontramos problemas. Si algo puntual sigue fallando, pedí asistencia.")
        else:
            n = len(problems)
            self.summary.setText(f"{dot(BAD_RED if any(c.state == 'bad' for c in problems) else WARN_AMBER)} "
                                 f"Encontramos {n} problema{'s' if n != 1 else ''}")
            self.summary_detail.setText(
                f"{len(fixable)} se puede{'n' if len(fixable) != 1 else ''} arreglar con un clic." if fixable
                else "Seguí las indicaciones de cada uno.")
        self.fix_all.setEnabled(bool(fixable))
        self.recheck.setEnabled(True)

    # ---------------------------------------------------------- fixes
    def fix_everything(self) -> None:
        self.fix([c for c in self.checks if c.state in ("warn", "bad")])

    def fix(self, checks: list[Check]) -> None:
        for c in checks:
            if c.user_fix:
                getattr(self, c.user_fix)()
        actions = sorted({a for c in checks for a in c.root_fix})
        if not actions:
            self.progress.setText("Listo.")
            self.start_checks()
            return
        self.progress.setText("Arreglando… (puede pedir tu contraseña)")
        self.fix_all.setEnabled(False)
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.finished.connect(self.fixed)
        self.proc.start("pkexec", [FIX, *actions])

    def fixed(self, code: int, _status) -> None:
        out = bytes(self.proc.readAll()).decode(errors="replace").strip()
        self.proc.deleteLater()
        self.proc = None
        if code in (126, 127):
            self.progress.setText("Cancelado.")
        else:
            done = [line.split(": ", 1)[-1] for line in out.splitlines() if ": " in line]
            self.progress.setText(("Listo: " + "; ".join(done) + ".") if done else "Listo.")
        self.start_checks()

    def clean_user_cache(self) -> None:
        cache = QStandardPaths.writableLocation(QStandardPaths.GenericCacheLocation)
        for sub in ("thumbnails", "nandi-celular"):
            shutil.rmtree(os.path.join(cache, sub), ignore_errors=True)

    def fix_sound(self) -> None:
        run(["systemctl", "--user", "restart", "pipewire", "pipewire-pulse", "wireplumber"], timeout=30)
        time.sleep(2)
        run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"])
        code, out = run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
        m = re.search(r"Volume:\s*([\d.]+)", out)
        if m and float(m.group(1)) < 0.05:
            run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "0.5"])

    # ---------------------------------------------------------- report
    def make_report(self) -> None:
        desktop = QStandardPaths.writableLocation(QStandardPaths.DesktopLocation) or os.path.expanduser("~")
        path = os.path.join(desktop, time.strftime("informe-nandios-%Y%m%d-%H%M.txt"))
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(report_text(self.checks))
        except OSError as e:
            QMessageBox.warning(self, "No se pudo guardar", str(e))
            return
        QMessageBox.information(self, "Informe listo",
                                f"Se guardó en el escritorio: {os.path.basename(path)}\n\n"
                                "Mandáselo al técnico de NANDI cuando coordines la asistencia.")


def main() -> int:
    app = make_app(APP_ID, sys.argv)
    w = Ayuda()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
