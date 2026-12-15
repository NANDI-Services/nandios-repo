#!/usr/bin/env python3
"""Copias de seguridad: Windows "File History" for NandiOS.

Choose an external disk once; every day it is connected, the user's
documents, pictures, desktop, music, videos and downloads are copied to it as
plain dated folders (nandios-backup-run, rsync). Restoring = opening a copy in
Dolphin and copying back. See docs/23-copias.md.
"""
import getpass
import glob
import os
import socket
import sys
import time

sys.path.insert(0, "/usr/lib/nandios")
from nandiui import (  # noqa: E402
    GOLD, OK_GREEN, STEEL, WARN_AMBER, button, card, dot, header, label, make_app, run, scrollable,
)
from PySide6.QtCore import QProcess, QStandardPaths, QUrl  # noqa: E402
from PySide6.QtGui import QDesktopServices, QIcon  # noqa: E402
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QMessageBox, QVBoxLayout, QWidget  # noqa: E402

APP_ID = "nandios-backup"
RUN = "/usr/lib/nandios/nandios-backup-run"
CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "nandios-backup.conf")
FOLDERS = [QStandardPaths.DocumentsLocation, QStandardPaths.PicturesLocation, QStandardPaths.DesktopLocation,
           QStandardPaths.MusicLocation, QStandardPaths.MoviesLocation, QStandardPaths.DownloadLocation]


def read_conf() -> dict:
    try:
        with open(CONF, encoding="utf-8") as f:
            return dict(line.rstrip("\n").split("=", 1) for line in f if "=" in line)
    except OSError:
        return {}


def write_conf(**values: str) -> None:
    conf = read_conf()
    conf.update(values)
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF, "w", encoding="utf-8") as f:
        f.writelines(f"{k}={v}\n" for k, v in conf.items())


def disks() -> list[dict]:
    code, out = run([RUN, "disks"], timeout=20)
    found = []
    for line in out.splitlines() if code == 0 else []:
        parts = line.split("|")
        if len(parts) == 5:
            found.append(dict(zip(("uuid", "label", "fstype", "size", "mountpoint"), parts)))
    return found


def ago(epoch: str) -> str:
    try:
        secs = time.time() - int(epoch)
    except (TypeError, ValueError):
        return ""
    if secs < 3600:
        return "hace menos de una hora"
    if secs < 86400:
        return f"hace {int(secs // 3600)} h"
    days = int(secs // 86400)
    return f"hace {days} día{'s' if days != 1 else ''}"


class Backup(QWidget):
    def __init__(self, use_uuid: str = "") -> None:
        super().__init__()
        self.setWindowTitle("Copias de seguridad")
        self.setWindowIcon(QIcon.fromTheme("drive-harddisk"))
        self.resize(860, 680)
        self.proc: QProcess | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 20)
        root.setSpacing(14)
        root.addLayout(header("Copias de seguridad",
                              "Tus documentos y fotos, copiados a un disco externo todos los días.",
                              "drive-harddisk"))
        inner = QWidget()
        self.lay = QVBoxLayout(inner)
        self.lay.setContentsMargins(0, 8, 12, 8)
        self.lay.setSpacing(16)
        root.addWidget(scrollable(inner), 1)

        footer = QHBoxLayout()
        self.auto = QCheckBox("Copiar automáticamente todos los días")
        self.auto.setChecked(read_conf().get("enabled", "1") != "0")
        self.auto.toggled.connect(lambda on: write_conf(enabled="1" if on else "0"))
        footer.addWidget(self.auto)
        footer.addStretch(1)
        self.change = button("Cambiar de disco", self.forget_disk)
        footer.addWidget(self.change)
        footer.addWidget(button("Cerrar", self.close))
        root.addLayout(footer)

        if use_uuid:
            self.use_disk(use_uuid)
        else:
            self.build()

    # ------------------------------------------------------------ views
    def clear(self) -> None:
        def wipe(layout):
            while layout.count():
                item = layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
                elif item.layout():
                    wipe(item.layout())
        wipe(self.lay)

    def build(self) -> None:
        self.clear()
        conf = read_conf()
        uuid = conf.get("uuid", "")
        self.change.setVisible(bool(uuid))
        self.auto.setVisible(bool(uuid))
        if not uuid:
            self.choose_view()
        else:
            self.status_view(conf)
        what, w = card()
        w.addWidget(label("Qué se copia", "cardTitle"))
        names = [os.path.basename(QStandardPaths.writableLocation(f)) for f in FOLDERS]
        w.addWidget(label(", ".join(n for n in names if n) + ". Los programas y el sistema no hacen falta: "
                          "se reinstalan y además tienen sus instantáneas.", css_class="muted"))
        self.lay.addWidget(what)
        self.lay.addStretch(1)

    def choose_view(self) -> None:
        hero, h = card("hero")
        h.setContentsMargins(26, 22, 26, 22)
        found = disks()
        if not found:
            h.addWidget(label(f"{dot(STEEL)} Conectá un disco externo", "big"))
            h.addWidget(label("Enchufá un disco o pendrive USB. NandiOS te va a preguntar si querés usarlo "
                              "para tus copias.", css_class="muted"))
            h.addWidget(button("Buscar de nuevo", self.build))
        else:
            h.addWidget(label(f"{dot(GOLD)} Elegí el disco para tus copias", "big"))
            for d in found:
                row = QHBoxLayout()
                row.addWidget(label(f"<b>{d['label']}</b> · {d['size']} · {d['fstype']}"), 1)
                row.addWidget(button("Usar este disco", lambda _=False, u=d["uuid"]: self.use_disk(u), "primary"))
                h.addLayout(row)
            h.addWidget(label("Lo que ya hay en el disco no se toca: las copias van en la carpeta "
                              "<b>NandiOS-Copias</b>.", css_class="muted"))
        self.lay.addWidget(hero)

    def status_view(self, conf: dict) -> None:
        hero, h = card("hero")
        h.setContentsMargins(26, 22, 26, 22)
        uuid, disk_label = conf.get("uuid", ""), conf.get("label", "el disco de copias")
        connected = os.path.exists(f"/dev/disk/by-uuid/{uuid}")
        last = ago(conf.get("last", ""))
        busy = self.proc is not None
        if busy:
            h.addWidget(label(f"{dot(GOLD)} Haciendo la copia…", "big"))
        elif not last:
            h.addWidget(label(f"{dot(WARN_AMBER)} Todavía no hay copias", "big"))
        else:
            old = time.time() - int(conf.get("last", "0")) > 7 * 86400
            h.addWidget(label(f"{dot(WARN_AMBER if old else OK_GREEN)} Última copia {last}", "big"))
        h.addWidget(label(f"Disco: <b>{disk_label}</b> · " + ("conectado" if connected else
                          "no está conectado: enchufalo para hacer la copia"), css_class="muted"))
        self.progress = label("", "status")
        h.addWidget(self.progress)
        row = QHBoxLayout()
        now = button("Hacer una copia ahora", self.backup_now, "primary")
        now.setEnabled(connected and not busy)
        row.addWidget(now)
        row.addStretch(1)
        h.addLayout(row)
        self.lay.addWidget(hero)

        copies = self.copies()
        lst, c = card()
        c.addWidget(label("Copias guardadas", "cardTitle"))
        if not connected:
            c.addWidget(label("Conectá el disco para verlas.", css_class="muted"))
        elif not copies:
            c.addWidget(label("Ninguna todavía.", css_class="muted"))
        else:
            c.addWidget(label("Abrí una copia para recuperar archivos: copialos de vuelta a tu carpeta.",
                              css_class="muted"))
            for path in copies[:12]:
                stamp = os.path.basename(path)          # 2026-12-03_1015
                nice = f"{stamp[8:10]}/{stamp[5:7]}/{stamp[0:4]} {stamp[11:13]}:{stamp[13:15]}"
                if stamp.endswith("-incompleta"):
                    nice += " (incompleta)"
                row = QHBoxLayout()
                row.addWidget(label(f"<b>{nice}</b>"), 1)
                row.addWidget(button("Abrir", lambda _=False, p=path: QDesktopServices.openUrl(QUrl.fromLocalFile(p))))
                c.addLayout(row)
        self.lay.addWidget(lst)

    def copies(self) -> list[str]:
        uuid = read_conf().get("uuid", "")
        code, mp = run(["findmnt", "-rn", "-S", f"UUID={uuid}", "-o", "TARGET"])
        if code != 0 or not mp.strip():
            return []
        base = os.path.join(mp.splitlines()[0], "NandiOS-Copias", f"{socket.gethostname()}-{getpass.getuser()}")
        return sorted((p for p in glob.glob(os.path.join(base, "20??-??-??_????*"))
                       if os.path.isdir(p) and not p.endswith(".partial")), reverse=True)

    # ---------------------------------------------------------- actions
    def use_disk(self, uuid: str) -> None:
        d = next((d for d in disks() if d["uuid"] == uuid), {"label": "Disco externo"})
        write_conf(uuid=uuid, label=d["label"], enabled="1")
        self.auto.setChecked(True)
        self.build()
        self.backup_now()

    def forget_disk(self) -> None:
        if QMessageBox.question(self, "Cambiar de disco",
                                "Las copias que ya están en el disco actual no se borran. ¿Elegir otro disco?"
                                ) == QMessageBox.Yes:
            write_conf(uuid="", label="", last="")
            self.build()

    def backup_now(self) -> None:
        if self.proc:
            return
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyRead.connect(lambda: self.progress.setText(
            bytes(self.proc.readAll()).decode(errors="replace").strip().splitlines()[-1]))
        self.proc.finished.connect(self.done)
        self.proc.start(RUN, ["now"])
        self.build()
        self.progress.setText("Copiando…")

    def done(self, code: int, _status) -> None:
        out = bytes(self.proc.readAll()).decode(errors="replace").strip()
        self.proc.deleteLater()
        self.proc = None
        self.build()
        self.progress.setText(out.splitlines()[-1] if out else ("Copia terminada." if code == 0 else
                                                                 "No se pudo hacer la copia."))


def main() -> int:
    app = make_app(APP_ID, sys.argv)
    use = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "--use" else ""
    w = Backup(use)
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
