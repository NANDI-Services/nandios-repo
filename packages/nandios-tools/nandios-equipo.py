#!/usr/bin/env python3
"""Este equipo: the Windows-like view of folders and drives, with drive letters.

Linux has no drive letters; these are names only, paths do not change. C: is
the disk with NandiOS; every other disk gets the next free letter and keeps it
(by filesystem UUID). Folders open in Dolphin, which does all the file work.

`nandios-equipo --panel` puts the same letters on Dolphin's side panel: for
each mounted internal disk, a bookmark "Name (X:)" replaces the device entry.
Once per disk, so what the user changes afterwards stays. See
docs/31-este-equipo.md.
"""
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

GIB = 1024 ** 3
STATE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "nandios"
DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
HIDDEN_TYPES = {
    "c12a7328-f81f-11d2-ba4b-00a0c93ec93b", "0xef",   # EFI
    "de94bba4-06d1-4d40-a16a-bfd50179d6ac", "0x27",   # Windows recovery
    "e3c9e316-0b5c-4db8-817d-f92df00215ae",           # Microsoft reserved
    "21686148-6449-6e6f-744e-656564454649",           # BIOS boot
}
HIDDEN_LABELS = {"reservado para el sistema", "system reserved", "recovery"}
SKIP_FS = {None, "", "swap", "squashfs", "crypto_LUKS", "LVM2_member", "linux_raid_member"}


def lsblk() -> list[dict]:
    out = subprocess.run(
        ["lsblk", "-J", "-b", "-o",
         "NAME,PATH,FSTYPE,LABEL,UUID,SIZE,FSUSED,MOUNTPOINTS,RM,TRAN,TYPE,PARTTYPE"],
        capture_output=True, text=True, timeout=20, check=True).stdout
    return json.loads(out)["blockdevices"]


def volumes(devices: list[dict], parent: dict | None = None) -> list[dict]:
    """The volumes a person cares about, from lsblk's tree."""
    found = []
    for d in devices:
        removable = bool(d.get("rm")) or d.get("tran") == "usb" or bool(parent and parent["removable"])
        disk = parent["disk"] if parent else d["path"]
        mounts = [m for m in d.get("mountpoints") or [] if m]
        root = "/" in mounts
        label = (d.get("label") or "").strip()
        size = int(d.get("size") or 0)
        hidden = (d.get("fstype") in SKIP_FS or d.get("type") in ("loop", "rom") or d["name"].startswith("zram")
                  or (d.get("parttype") or "").lower() in HIDDEN_TYPES or label.lower() in HIDDEN_LABELS
                  or any(m.startswith("/boot") for m in mounts) or (not removable and size < GIB))
        if d.get("uuid") and (root or not hidden):
            mount = "/" if root else (mounts[0] if mounts else "")
            if root:
                name = "NandiOS"
            elif label:
                name = label
            elif mount.startswith("/mnt/"):
                name = Path(mount).name.capitalize()
            else:
                name = "Unidad USB" if removable else "Disco local"
            found.append({"path": d["path"], "disk": disk, "uuid": d["uuid"], "name": name, "root": root,
                          "mount": mount, "removable": removable, "size": size,
                          "used": int(d["fsused"]) if d.get("fsused") is not None else None})
        found += volumes(d.get("children") or [], {"removable": removable, "disk": disk})
    return found


def with_letters(vols: list[dict]) -> list[dict]:
    """C: is NandiOS; the others keep the letter they got the first time."""
    store = STATE / "letras.json"
    try:
        saved = {str(k): str(v) for k, v in json.loads(store.read_text()).items()}
    except (OSError, ValueError, AttributeError):
        saved = {}
    before = dict(saved)
    present = {v["uuid"] for v in vols}
    alphabet = "DEFGHIJKLMNOPQRSTUVWXYZ"
    vols = sorted(vols, key=lambda v: (not v["root"], v["removable"], v["path"]))
    for v in vols:
        if v["root"]:
            v["letter"] = "C"
            continue
        letter = saved.get(v["uuid"])
        if not letter:
            free = [c for c in alphabet if c not in saved.values()]
            if not free:  # all taken by disks seen before: reuse one that is not here
                for uuid in [u for u in saved if u not in present]:
                    free.append(saved.pop(uuid))
            letter = saved[v["uuid"]] = sorted(free)[0] if free else "?"
        v["letter"] = letter
    if saved != before:
        STATE.mkdir(parents=True, exist_ok=True)
        store.write_text(json.dumps(saved))
    return sorted(vols, key=lambda v: v["letter"])


def title(v: dict) -> str:
    return f"{v['name']} ({v['letter']}:)"


def sync_panel(vols: list[dict]) -> None:
    """Dolphin's side panel: letters for the internal disks, once per disk."""
    places = DATA / "user-places.xbel"
    if not places.is_file():
        return  # Dolphin/Plasma creates it; next time
    done_file = STATE / "panel-discos"
    done = set(done_file.read_text().split()) if done_file.is_file() else set()
    todo = [v for v in vols if not v["removable"] and v["mount"] and v["uuid"] not in done]
    if not todo:
        return
    ns = "http://www.freedesktop.org/standards/desktop-bookmarks"
    ET.register_namespace("bookmark", ns)
    ET.register_namespace("kdepriv", "http://www.kde.org/kdepriv")
    ET.register_namespace("mime", "http://www.freedesktop.org/standards/shared-mime-info")
    tree = ET.parse(places)
    root = tree.getroot()
    for v in todo:
        href = Path(v["mount"]).as_uri()
        if not any(b.get("href") == href for b in root.findall("bookmark")):
            mark = ET.Element("bookmark", href=href)
            ET.SubElement(mark, "title").text = title(v)
            info = ET.SubElement(mark, "info")
            icon = ET.SubElement(info, "metadata", owner="http://freedesktop.org")
            ET.SubElement(icon, f"{{{ns}}}icon", name="drive-harddisk")
            kde = ET.SubElement(info, "metadata", owner="http://www.kde.org")
            ET.SubElement(kde, "ID").text = f"nandios/{v['uuid']}"
            # before the first device entry, so disks stay with the places
            kids = list(root)
            at = next((i for i, k in enumerate(kids) if k.tag == "separator"), len(kids))
            root.insert(at, mark)
        for sep in root.findall("separator"):
            meta = sep.find("info/metadata")
            if meta is None or (meta.findtext("uuid") or "").lower() != v["uuid"].lower():
                continue
            hidden = meta.find("IsHidden")
            if hidden is None:
                hidden = ET.SubElement(meta, "IsHidden")
            hidden.text = "true"
        done.add(v["uuid"])
    body = ET.tostring(root, encoding="unicode")
    tmp = places.with_suffix(".xbel.nandios")
    tmp.write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xbel>\n{body}\n', encoding="utf-8")
    tmp.replace(places)
    STATE.mkdir(parents=True, exist_ok=True)
    done_file.write_text("\n".join(sorted(done)) + "\n")


def human(size: int) -> str:
    for unit, step in (("TB", 1024 ** 4), ("GB", GIB), ("MB", 1024 ** 2)):
        if size >= step:
            return f"{size / step:.1f}".replace(".0", "").replace(".", ",") + f" {unit}"
    return f"{size} B"


def window() -> int:
    sys.path.insert(0, "/usr/lib/nandios")
    from nandiui import BAD_RED, GOLD, NAVY_BORDER, button, card, header, label, make_app, scrollable
    from PySide6.QtCore import QProcess, QStandardPaths, Qt, QTimer
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QVBoxLayout, QWidget

    app = make_app("nandios-equipo", sys.argv)

    def icon(name: str, size: int) -> QLabel:
        w = QLabel()
        w.setPixmap(QIcon.fromTheme(name).pixmap(size, size))
        w.setStyleSheet("background: transparent;")
        return w

    def open_path(path: str) -> None:
        QProcess.startDetached("dolphin", ["--new-window", path])

    class Window(QWidget):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowTitle("Este equipo")
            self.setWindowIcon(QIcon.fromTheme("computer"))
            self.resize(900, 620)
            self.shown: list | None = None
            self.busy: list[QProcess] = []
            root = QVBoxLayout(self)
            root.setContentsMargins(28, 24, 28, 20)
            root.setSpacing(14)
            root.addLayout(header("Este equipo", "Tus carpetas y tus discos.", "computer"))
            inner = QWidget()
            body = QVBoxLayout(inner)
            body.setSpacing(12)
            body.addWidget(label("Carpetas", "cardTitle"))
            folders = QGridLayout()
            folders.setSpacing(10)
            places = QStandardPaths.StandardLocation
            for i, (text, where, image) in enumerate((
                    ("Escritorio", places.DesktopLocation, "user-desktop"),
                    ("Descargas", places.DownloadLocation, "folder-download"),
                    ("Documentos", places.DocumentsLocation, "folder-documents"),
                    ("Imágenes", places.PicturesLocation, "folder-pictures"),
                    ("Música", places.MusicLocation, "folder-music"),
                    ("Videos", places.MoviesLocation, "folder-videos"))):
                path = QStandardPaths.writableLocation(where)
                b = button(f"  {text}", lambda _=False, p=path: open_path(p))
                b.setIcon(QIcon.fromTheme(image))
                b.setStyleSheet("text-align: left; padding: 12px 14px;")
                folders.addWidget(b, i // 3, i % 3)
            body.addLayout(folders)
            body.addSpacing(8)
            body.addWidget(label("Discos y unidades", "cardTitle"))
            self.drives = QVBoxLayout()
            self.drives.setSpacing(10)
            body.addLayout(self.drives)
            body.addStretch(1)
            root.addWidget(scrollable(inner), 1)
            timer = QTimer(self)
            timer.timeout.connect(self.refresh)
            timer.start(3000)
            self.refresh()

        def refresh(self) -> None:
            try:
                vols = with_letters(volumes(lsblk()))
            except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                return
            if vols == self.shown:
                return
            self.shown = vols
            while self.drives.count():
                old = self.drives.takeAt(0).widget()
                old.hide()
                old.deleteLater()
            for v in vols:
                self.drives.addWidget(self.drive(v))
            try:
                sync_panel(vols)
            except (OSError, ET.ParseError):
                pass

        def drive(self, v: dict) -> QWidget:
            frame, lay = card()
            row = QHBoxLayout()
            row.setSpacing(14)
            row.addWidget(icon("drive-removable-media-usb" if v["removable"] else "drive-harddisk", 48))
            middle = QVBoxLayout()
            middle.addWidget(label(title(v).replace("&", "&amp;").replace("<", "&lt;"), "cardTitle"))
            if v["mount"] and v["used"] is not None and v["size"]:
                percent = min(100, round(v["used"] * 100 / v["size"]))
                bar = QProgressBar()
                bar.setRange(0, 100)
                bar.setValue(percent)
                bar.setTextVisible(False)
                bar.setFixedHeight(12)
                color = BAD_RED if percent >= 90 else GOLD
                bar.setStyleSheet(
                    f"QProgressBar {{ background: #0F1A25; border: 1px solid {NAVY_BORDER}; border-radius: 6px; }}"
                    f"QProgressBar::chunk {{ background: {color}; border-radius: 5px; }}")
                middle.addWidget(bar)
                middle.addWidget(label(f"{human(max(0, v['size'] - v['used']))} libres de {human(v['size'])}",
                                       css_class="muted"))
            else:
                middle.addWidget(label(f"{human(v['size'])} · se abre con «Abrir»", css_class="muted"))
            row.addLayout(middle, 1)
            row.addWidget(button("Abrir", lambda _=False, v=v: self.open_drive(v), "primary"))
            if v["removable"] and v["mount"]:
                row.addWidget(button("Expulsar", lambda _=False, v=v: self.eject(v)))
            lay.addLayout(row)
            return frame

        def udisks(self, args: list[str], then) -> None:
            proc = QProcess(self)
            self.busy.append(proc)

            def finished(code: int, _status) -> None:
                self.busy.remove(proc)
                error = bytes(proc.readAllStandardError()).decode(errors="replace").strip()
                then(code == 0, error)
                self.shown = None
                self.refresh()

            proc.finished.connect(finished)
            proc.start("udisksctl", args)

        def open_drive(self, v: dict) -> None:
            if v["mount"]:
                open_path(v["mount"])
                return

            def mounted(ok: bool, error: str) -> None:
                if not ok:
                    QMessageBox.warning(self, "Este equipo", f"No se pudo abrir {title(v)}.\n\n{error}")
                    return
                now = next((x for x in volumes(lsblk()) if x["uuid"] == v["uuid"]), None)
                if now and now["mount"]:
                    open_path(now["mount"])

            self.udisks(["mount", "-b", v["path"]], mounted)

        def eject(self, v: dict) -> None:
            def unmounted(ok: bool, error: str) -> None:
                if not ok:
                    QMessageBox.warning(self, "Este equipo",
                                        f"No se pudo expulsar {title(v)}. Cerrá lo que tengas abierto de esa "
                                        f"unidad y probá de nuevo.\n\n{error}")
                    return
                others = [x for x in volumes(lsblk()) if x["disk"] == v["disk"] and x["mount"]]
                if not others:
                    self.udisks(["power-off", "-b", v["disk"]], lambda *_: None)
                QMessageBox.information(self, "Este equipo", f"Ya podés desenchufar {title(v)}.")

            self.udisks(["unmount", "-b", v["path"]], unmounted)

    w = Window()
    w.setAttribute(Qt.WA_DeleteOnClose, False)
    w.show()
    return app.exec()


if __name__ == "__main__":
    if "--panel" in sys.argv:
        sync_panel(with_letters(volumes(lsblk())))
    else:
        sys.exit(window())
