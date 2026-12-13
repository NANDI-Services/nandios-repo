#!/usr/bin/env python3
"""Este equipo: the drives with their letters, like Windows, inside Dolphin.

Linux has no drive letters; these are names only, paths do not change. C: is
the disk with NandiOS; every other disk gets the next free letter and keeps it
(by filesystem UUID).

  nandios-equipo          open Files on equipo:/ (nandios-equipo-kio)
  nandios-equipo --panel  icons, "Este equipo" and letters on the side panel
  --listar / --montar ID  used by equipo:/
  --lugar ID URL NAME / --quitar-lugar ID  network drives on the side panel

equipo:/ also shows the network drives, the computers found by nandios-red and
a few everyday tools, in groups.

The side panel and Files' home are changed once, so what the user changes
afterwards stays. See docs/31-este-equipo.md.
"""
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

GIB = 1024 ** 3
STATE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "nandios"
DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "nandios"
APPS = Path("/usr/share/applications")
# Dolphin sorts the groups by name: disks on top, the network below, tools last
DISKS, NETWORK, TOOLS = "Discos y unidades", "Ubicaciones de red", "Utilidades"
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
    network = {d["letter"] for d in read_json(STATE / "unidades-red.json")}
    present = {v["uuid"] for v in vols}
    alphabet = "DEFGHIJKLMNOPQRSTUVWXYZ"
    vols = sorted(vols, key=lambda v: (not v["root"], v["removable"], v["path"]))
    for v in vols:
        if v["root"]:
            v["letter"] = "C"
            continue
        letter = saved.get(v["uuid"])
        if not letter:
            free = [c for c in alphabet if c not in saved.values() and c not in network]
            if not free:  # all taken by disks seen before: reuse one that is not here
                for uuid in [u for u in saved if u not in present]:
                    free.append(saved.pop(uuid))
            letter = saved[v["uuid"]] = sorted(free)[0] if free else "?"
        v["letter"] = letter
    if saved != before:
        STATE.mkdir(parents=True, exist_ok=True)
        store.write_text(json.dumps(saved))
    return sorted(vols, key=lambda v: v["letter"])


def read_json(path: Path) -> list:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return []


def title(v: dict) -> str:
    return f"{v['name']} ({v['letter']}:)"


# system entry (href, or XDG folder) -> own icon, only on the side panel
XDG_ICONS = {"DESKTOP": "escritorio", "DOCUMENTS": "documentos", "DOWNLOAD": "descargas",
             "PICTURES": "imagenes", "MUSIC": "musica", "VIDEOS": "videos"}


def place_icons() -> dict[str, str]:
    icons = {Path.home().as_uri(): "inicio", "remote:/": "red", "trash:/": "papelera"}
    for key, name in XDG_ICONS.items():
        path = subprocess.run(["xdg-user-dir", key], capture_output=True, text=True, check=True).stdout.strip()
        if path and Path(path) != Path.home():
            icons[Path(path).as_uri()] = name
    return icons


def bookmark(href: str, text: str, image: str, ident: str, ns: str) -> ET.Element:
    mark = ET.Element("bookmark", href=href)
    ET.SubElement(mark, "title").text = text
    info = ET.SubElement(mark, "info")
    icon = ET.SubElement(info, "metadata", owner="http://freedesktop.org")
    ET.SubElement(icon, f"{{{ns}}}icon", name=image)
    kde = ET.SubElement(info, "metadata", owner="http://www.kde.org")
    ET.SubElement(kde, "ID").text = ident
    return mark


def restyle(root: ET.Element, ns: str) -> None:
    """Own icons for the usual places and "Este equipo" on top."""
    icons = place_icons()
    for b in root.findall("bookmark"):
        href = b.get("href", "").rstrip("/")
        icon = b.find(f"info/metadata/{{{ns}}}icon")
        name = icons.get(href) or icons.get(href + "/")
        if icon is not None and name:
            icon.set("name", f"nandios-lugar-{name}")
        elif icon is not None and (b.findtext("info/metadata/ID") or "").startswith("nandios/"):
            icon.set("name", "nandios-lugar-sistema" if href == "file:" else "nandios-lugar-disco")
    if not any(b.get("href") == "equipo:/" for b in root.findall("bookmark")):
        first = next((i for i, k in enumerate(root) if k.tag == "bookmark"), len(root))
        root.insert(first, bookmark("equipo:/", "Este equipo", "nandios-lugar-equipo", "nandios/equipo", ns))


NS = "http://www.freedesktop.org/standards/desktop-bookmarks"


def read_places(places: Path) -> ET.ElementTree:
    ET.register_namespace("bookmark", NS)
    ET.register_namespace("kdepriv", "http://www.kde.org/kdepriv")
    ET.register_namespace("mime", "http://www.freedesktop.org/standards/shared-mime-info")
    return ET.parse(places)


def write_places(places: Path, root: ET.Element) -> None:
    body = ET.tostring(root, encoding="unicode")
    tmp = places.with_suffix(".xbel.nandios")
    tmp.write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xbel>\n{body}\n', encoding="utf-8")
    tmp.replace(places)


def network_place(ident: str, url: str = "", name: str = "") -> None:
    """Add (or, without url, remove) a network drive on the side panel."""
    places = DATA / "user-places.xbel"
    if not places.is_file():
        return
    root = read_places(places).getroot()
    for b in root.findall("bookmark"):
        if b.findtext("info/metadata/ID") == f"nandios/{ident}":
            root.remove(b)
    if url:
        at = next((i for i, k in enumerate(root) if k.tag == "separator"), len(root))
        root.insert(at, bookmark(url, name, "nandios-lugar-red", f"nandios/{ident}", NS))
    write_places(places, root)


def sync_panel(vols: list[dict]) -> None:
    """Dolphin's side panel: letters for the internal disks, once per disk, and
    (once) our icons and the "Este equipo" entry."""
    places = DATA / "user-places.xbel"
    if not places.is_file():
        return  # Dolphin/Plasma creates it; next time
    done_file = STATE / "panel-discos"
    done = set(done_file.read_text().split()) if done_file.is_file() else set()
    todo = [v for v in vols if not v["removable"] and v["mount"] and v["uuid"] not in done]
    styled = STATE / "panel-iconos"
    if not todo and styled.is_file():
        return
    tree = read_places(places)
    root = tree.getroot()
    for v in todo:
        href = Path(v["mount"]).as_uri()
        if not any(b.get("href") == href for b in root.findall("bookmark")):
            image = "nandios-lugar-sistema" if v["root"] else "nandios-lugar-disco"
            mark = bookmark(href, title(v), image, f"nandios/{v['uuid']}", NS)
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
    if not styled.is_file():
        restyle(root, NS)
    write_places(places, root)
    STATE.mkdir(parents=True, exist_ok=True)
    done_file.write_text("\n".join(sorted(done)) + "\n")
    styled.touch()


def human(size: int, decimals: int = 1) -> str:
    for unit, step in (("TB", 1024 ** 4), ("GB", GIB), ("MB", 1024 ** 2)):
        if size >= step:
            return f"{size / step:.{decimals if size >= 10 * step else 1}f}".removesuffix(".0").replace(".", ",") + f" {unit}"
    return f"{size} B"


def entry(ident: str, name: str, icon: str, group: str, url: str = "", kind: str = "folder") -> dict:
    return {"id": ident, "title": name, "icon": icon, "group": group, "url": url, "kind": kind}


def drives() -> list[dict]:
    """What equipo:/ (nandios-equipo-kio) shows: disks, tools and the network."""
    out = []
    for v in with_letters(volumes(lsblk())):
        # two lines under the icon (U+2028 is a line break): name, then space
        if v["mount"] and v["used"] is not None:
            free = f"{human(max(0, v['size'] - v['used']), 0)} libres de {human(v['size'], 0)}"
        else:
            free = human(v["size"])
        name = f"{title(v)}\u2028{free}"
        icon = ("drive-removable-media-usb" if v["removable"]
                else "drive-harddisk-system" if v["root"] else "drive-harddisk")
        url = Path(v["mount"]).as_uri() if v["mount"] else ""
        out.append(entry(v["uuid"], name, icon, DISKS, url))
    for d in read_json(STATE / "unidades-red.json"):
        out.append(entry(d["id"], f"{d['name']} ({d['letter']}:)", "folder-network", NETWORK, d["url"]))
    for c in read_json(CACHE / "red.json"):
        out.append(entry("pc-" + c["ip"], c["name"], "network-server", NETWORK, f"smb://{c['host']}/"))
    for desktop, name, icon in (("nandios-red", "Agregar unidad de red", "folder-network"),
                                ("nandios-compartir", "Compartir una carpeta", "folder-publicshare"),
                                ("nandios-tienda", "Programas", "plasmadiscover"),
                                ("kcm_printer_manager", "Impresoras", "printer"),
                                ("systemsettings", "Configuración", "preferences-system")):
        path = APPS / f"{desktop}.desktop"
        if path.is_file():
            out.append(entry(desktop, name, icon, TOOLS, path.as_uri(), "tool"))
    return out


def search_network() -> None:
    """Look for computers in the background; equipo:/ refreshes when done."""
    stamp = CACHE / "red.buscando"
    if stamp.is_file() and time.time() - stamp.stat().st_mtime < 120:
        return
    CACHE.mkdir(parents=True, exist_ok=True)
    stamp.touch()
    subprocess.Popen(["nandios-red", "--buscar"], start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def mount(uuid: str) -> str:
    """Where the drive is, mounting it first if needed."""
    def find() -> dict:
        return next(v for v in volumes(lsblk()) if v["uuid"] == uuid)

    v = find()
    if not v["mount"]:
        subprocess.run(["udisksctl", "mount", "-b", v["path"]], check=True, stdout=sys.stderr)
        v = find()
    return v["mount"]


def set_home() -> None:
    """Files opens on Este equipo, like Windows. Once; a home already chosen stays."""
    done = STATE / "inicio-equipo"
    if done.is_file():
        return
    conf = ["--file", "dolphinrc", "--group", "General", "--key"]
    current = subprocess.run(["kreadconfig6", *conf, "HomeUrl"], capture_output=True, text=True, check=True).stdout
    if not current.strip():
        subprocess.run(["kwriteconfig6", *conf, "HomeUrl", "equipo:/"], check=True)
        # otherwise Dolphin reopens the last folders instead of the home
        subprocess.run(["kwriteconfig6", *conf, "RememberOpenedTabs", "--type", "bool", "false"], check=True)
    STATE.mkdir(parents=True, exist_ok=True)
    done.touch()


def set_view() -> None:
    """equipo:/ with big icons in groups, like Windows; folders stay in details.
    Needs Files to remember the view of each folder. Once."""
    done = STATE / "vista-equipo"
    if done.is_file():
        return
    conf = ["--file", "dolphinrc", "--group", "General", "--key", "GlobalViewProps"]
    subprocess.run(["kwriteconfig6", *conf, "--type", "bool", "false"], check=True)
    size = ["--file", "dolphinrc", "--group", "IconsMode", "--key", "IconSize"]
    if not subprocess.run(["kreadconfig6", *size], capture_output=True, text=True, check=True).stdout.strip():
        subprocess.run(["kwriteconfig6", *size, "64"], check=True)  # big, like Windows
    # where Dolphin looks for the view of a folder that is not on disk
    key = base64.b64encode(hashlib.sha1(b"equipo:/").digest()).decode().replace("/", "-")
    folder = DATA / "dolphin/view_properties/remote" / key
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ".directory").write_text(
        "[Dolphin]\n"
        f"Timestamp={time.strftime('%Y,%m,%d,%H,%M,%S')}\n"
        "Version=4\nViewMode=0\nPreviewsShown=false\n"
        "GroupedSorting=true\nSortRole=type\nSortFoldersFirst=false\n"
        "VisibleRoles=Icons_text\n")
    STATE.mkdir(parents=True, exist_ok=True)
    done.touch()


def main(args: list[str]) -> int:
    if args[:1] == ["--listar"]:
        try:  # right after an update nobody has logged in again yet
            set_view()
        except (OSError, subprocess.SubprocessError) as error:
            print(error, file=sys.stderr)
        print(json.dumps(drives()))
        search_network()
        return 0
    if len(args) == 4 and args[0] == "--lugar":
        network_place(*args[1:])
        return 0
    if len(args) == 2 and args[0] == "--quitar-lugar":
        network_place(args[1])
        return 0
    if len(args) == 2 and args[0] == "--montar":
        print(mount(args[1]))
        return 0
    for step in (set_home, set_view, lambda: sync_panel(with_letters(volumes(lsblk())))):
        try:
            step()
        except (OSError, ValueError, ET.ParseError, subprocess.SubprocessError) as error:
            print(error, file=sys.stderr)
    if args[:1] == ["--panel"]:
        return 0
    os.execvp("dolphin", ["dolphin", "--new-window", "equipo:/"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
