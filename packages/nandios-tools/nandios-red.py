#!/usr/bin/env python3
"""Unidades de red: find the computers that share folders and add one with a
letter, like "Conectar a unidad de red" on Windows.

  nandios-red            the window
  nandios-red --buscar   search quietly, save the result for equipo:/

No root and no passwords stored here: a network drive is a smb:// address that
Files opens (it asks for the password and can remember it in the KDE wallet).
See docs/31-este-equipo.md.
"""
import hashlib
import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, unquote

STATE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "nandios"
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "nandios" / "red.json"
DRIVES = STATE / "unidades-red.json"
HOST_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")


def out(cmd: list[str], timeout: int = 15, env: dict | None = None) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout,
                           env=env, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout + r.stderr
    except (OSError, subprocess.SubprocessError) as error:
        return 1, str(error)


def public_devices() -> set[str]:
    """Network cards on a network NandiOS classified as public (a café): quiet there."""
    _, text = out(["nmcli", "-t", "-f", "UUID,DEVICE", "connection", "show", "--active"])
    found = set()
    for line in text.splitlines():
        uuid, _, device = line.partition(":")
        if out(["nmcli", "-g", "connection.zone", "connection", "show", uuid])[1].strip() == "nandios-publica":
            found.add(device)
    return found


# ---- search ----

def unescape(text: str) -> str:
    return re.sub(r"\\(\d{3})", lambda m: chr(int(m.group(1))), text).replace("\\.", ".")


def announced(skip: set[str]) -> dict[str, tuple[str, str]]:
    """Computers that announce shared folders (NAS, Linux, Mac): ip -> (name, host)."""
    found = {}
    _, text = out(["avahi-browse", "-ptr", "_smb._tcp"], timeout=8)
    for line in text.splitlines():
        f = line.split(";")
        if len(f) > 8 and f[0] == "=" and f[2] == "IPv4" and f[1] not in skip and not f[7].startswith("127."):
            found[f[7]] = (unescape(f[3]), f[6])
    return found


def local_addresses(skip: set[str] = frozenset()) -> list[ipaddress.IPv4Interface]:
    _, text = out(["ip", "-j", "-4", "addr", "show", "scope", "global"])
    try:
        links = json.loads(text)
    except ValueError:
        return []
    return [ipaddress.ip_interface(f"{a['local']}/{a['prefixlen']}")
            for link in links if link.get("ifname", "").startswith(("en", "eth", "wl")) and link["ifname"] not in skip
            for a in link.get("addr_info", [])]


def listens(ip: str) -> bool:
    try:
        with socket.create_connection((ip, 445), timeout=0.5):
            return True
    except OSError:
        return False


def neighbours(skip: set[str]) -> list[str]:
    """Windows PCs do not announce themselves: try the sharing port (445) on the
    home network (at most 254 addresses around ours)."""
    mine = local_addresses(skip)
    own = {str(a.ip) for a in local_addresses()}
    hosts = set()
    for address in mine:
        if address.ip.is_private:
            net = ipaddress.ip_network(f"{address.ip}/{max(address.network.prefixlen, 24)}", strict=False)
            hosts |= {str(h) for h in net.hosts()} - own
    hosts = sorted(hosts, key=ipaddress.ip_address)
    with ThreadPoolExecutor(64) as pool:
        return [h for h, yes in zip(hosts, pool.map(listens, hosts)) if yes]


def netbios_name(ip: str) -> str:
    _, text = out(["nmblookup", "-s", "/dev/null", "-A", ip], timeout=4)
    for line in text.splitlines():
        m = re.match(r"\s+(\S+)\s+<00>\s+-\s+(?!<GROUP>)", line)
        if m:
            return m.group(1)
    return ""


def computer(ip: str, known: dict) -> dict:
    name, host = known.get(ip, ("", ""))
    if not name:
        name = netbios_name(ip)
    if not name:
        try:
            name = socket.gethostbyaddr(ip)[0].split(".")[0]
        except OSError:
            name = ip
    if host:
        try:  # a .local name survives a change of address, if it resolves here
            socket.getaddrinfo(host, 445)
        except OSError:
            host = ""
    return {"name": name, "host": host or ip, "ip": ip}


def search(everywhere: bool = False) -> list[dict]:
    skip = set() if everywhere else public_devices()
    known = announced(skip)
    own = {str(a.ip) for a in local_addresses()}
    ips = sorted((set(known) | set(neighbours(skip))) - own, key=ipaddress.ip_address)
    with ThreadPoolExecutor(16) as pool:
        computers = list(pool.map(lambda ip: computer(ip, known), ips))
    unique = {c["name"].lower(): c for c in computers}  # one computer, cable and Wi-Fi
    return sorted(unique.values(), key=lambda c: c["name"].lower())


def cached() -> list[dict]:
    try:
        return json.loads(CACHE.read_text())
    except (OSError, ValueError):
        return []


def notify() -> None:
    """Tell Files that equipo:/ changed."""
    out(["dbus-send", "--session", "--type=signal", "/", "org.kde.KDirNotify.FilesAdded", "string:equipo:/"])


def search_and_save(everywhere: bool = False) -> list[dict]:
    before = cached()
    found = search(everywhere)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(found))
    if found != before:
        notify()
    return found


# ---- shared folders and network drives ----

def shares(host: str, user: str = "", password: str = "") -> tuple[list[str] | None, str]:
    """The shared folders of a computer. None and why, if it did not let us see them."""
    cmd = ["smbclient", "-s", "/dev/null", "-g", "-L", f"//{host}"]
    env = dict(os.environ, LC_ALL="C.UTF-8")
    if user:
        cmd += ["-U", user]
        env["PASSWD"] = password  # not on the command line
    else:
        cmd += ["-N"]
    code, text = out(cmd, timeout=20, env=env)
    names = [line.split("|")[1] for line in text.splitlines() if line.startswith("Disk|")]
    names = [n for n in names if not n.endswith("$")]
    if code == 0 and (names or user):
        return names, ""
    if "LOGON_FAILURE" in text or "ACCESS_DENIED" in text or code == 0:
        return None, "clave"
    return None, "conexion"


def parse_address(text: str) -> tuple[str, str]:
    """\\\\server\\folder, smb://server/folder or server -> (server, folder)."""
    text = text.strip().replace("\\", "/")
    text = re.sub(r"^smb:", "", text, flags=re.I).strip("/")
    host, _, folder = text.partition("/")
    host = host.rpartition("@")[2]
    return (host if HOST_RE.fullmatch(host) else ""), unquote(folder.strip("/"))


def drives() -> list[dict]:
    try:
        return json.loads(DRIVES.read_text())
    except (OSError, ValueError):
        return []


def save(items: list[dict]) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    DRIVES.write_text(json.dumps(items))


def free_letter() -> str:
    """Network drives count down from Z:, like Windows."""
    used = {d["letter"] for d in drives()}
    try:
        used |= set(json.loads((STATE / "letras.json").read_text()).values())
    except (OSError, ValueError, AttributeError):
        pass
    return next((c for c in "ZYXWVUTSRQPONMLKJIHGFED" if c not in used), "?")


def add(host: str, folder: str, user: str, computer_name: str) -> dict:
    login = f"{quote(user, safe='')}@" if user else ""
    url = f"smb://{login}{host}/{quote(folder)}"
    ident = "red-" + hashlib.sha1(f"{host}/{folder}".lower().encode()).hexdigest()[:10]
    items = drives()
    old = next((d for d in items if d["id"] == ident), None)
    drive = {"id": ident, "url": url, "name": f"{folder.split('/')[-1]} en {computer_name}",
             "letter": old["letter"] if old else free_letter()}
    save([d for d in items if d["id"] != ident] + [drive])
    out(["nandios-equipo", "--lugar", ident, url, f"{drive['name']} ({drive['letter']}:)"])
    notify()
    return drive


def remove(ident: str) -> None:
    save([d for d in drives() if d["id"] != ident])
    out(["nandios-equipo", "--quitar-lugar", ident])
    notify()


# ---- window ----

def window(argv: list[str]) -> int:
    sys.path.insert(0, "/usr/lib/nandios")
    import nandiui as ui
    from PySide6.QtCore import QObject, QProcess, Qt, Signal
    from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QMessageBox, QVBoxLayout, QWidget

    app = ui.make_app("nandios-red", argv)

    class Jobs(QObject):
        done = Signal(object, object)

    jobs = Jobs()
    jobs.done.connect(lambda then, result: then(result))

    def background(work, then) -> None:
        threading.Thread(target=lambda: jobs.done.emit(then, work()), daemon=True).start()

    def empty(layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    root = QWidget()
    root.setWindowTitle("Unidades de red")
    root.resize(680, 720)
    outer = QVBoxLayout(root)
    outer.setContentsMargins(24, 22, 24, 22)
    outer.setSpacing(14)
    outer.addLayout(ui.header("Unidades de red", "Carpetas compartidas en otras computadoras", "folder-network"))

    body = QWidget()
    lay = QVBoxLayout(body)
    lay.setContentsMargins(0, 0, 8, 0)
    lay.setSpacing(12)
    outer.addWidget(ui.scrollable(body), 1)

    def section(title: str):
        frame, box = ui.card()
        box.addWidget(ui.label(title, "cardTitle"))
        inner = QVBoxLayout()
        inner.setSpacing(6)
        box.addLayout(inner)
        lay.addWidget(frame)
        return frame, box, inner

    _, found_box, found = section("1 · Elegí la computadora")
    manual_row = QHBoxLayout()
    manual = QLineEdit()
    manual.setPlaceholderText(r"…o escribí la dirección: \\servidor\carpeta")
    manual_row.addWidget(manual, 1)
    again = ui.button("Buscar de nuevo", lambda: look(True))
    found_box.addLayout(manual_row)
    found_box.addWidget(again, 0, Qt.AlignLeft)

    folders_card, folders_box, _unused = section("2 · Elegí la carpeta")
    who = ui.label("", css_class="muted")
    folders_box.addWidget(who)
    login_row = QHBoxLayout()
    user = QLineEdit()
    user.setPlaceholderText("Usuario de esa computadora")
    password = QLineEdit()
    password.setPlaceholderText("Contraseña")
    password.setEchoMode(QLineEdit.Password)
    login_row.addWidget(user)
    login_row.addWidget(password)
    see = ui.button("Ver carpetas", lambda: list_folders(), "primary")
    login_row.addWidget(see)
    folders_box.addLayout(login_row)
    folders = QVBoxLayout()
    folders_box.addLayout(folders)
    folders_card.hide()

    _, _box, mine = section("Tus unidades de red")
    current = {"host": "", "name": ""}

    def show_mine() -> None:
        empty(mine)
        items = sorted(drives(), key=lambda d: d["letter"], reverse=True)
        if not items:
            mine.addWidget(ui.label("Todavía no agregaste ninguna.", css_class="muted"))
        for d in items:
            row = QWidget()
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 0, 0, 0)
            line.addWidget(ui.label(f"<b>{d['letter']}:</b> &nbsp;{escape(d['name'])}"), 1)
            line.addWidget(ui.button("Abrir", lambda _=False, u=d["url"]: open_url(u)))
            line.addWidget(ui.button("Quitar", lambda _=False, i=d["id"]: (remove(i), show_mine())))
            mine.addWidget(row)

    def escape(text: str) -> str:
        return text.replace("&", "&amp;").replace("<", "&lt;")

    def open_url(url: str) -> None:
        QProcess.startDetached("dolphin", ["--new-window", url])

    def choose(host: str, name: str, folder: str = "") -> None:
        current.update(host=host, name=name)
        folders_card.show()
        empty(folders)
        if folder:
            finish(folder)
            return
        list_folders()

    def list_folders() -> None:
        host, name, login, secret = current["host"], current["name"], user.text().strip(), password.text()
        empty(folders)
        who.setText(f"Mirando las carpetas de <b>{escape(name)}</b>…")
        see.setEnabled(False)

        def show(result) -> None:
            if host != current["host"]:
                return
            see.setEnabled(True)
            names, why = result
            if names is None:
                who.setText(f"<b>{escape(name)}</b> pide usuario y contraseña. Escribilos y tocá «Ver carpetas»."
                            if why == "clave" and not login else
                            "El usuario o la contraseña no coinciden." if why == "clave" else
                            f"No se pudo conectar con <b>{escape(name)}</b>. ¿Está prendida y en la misma red?")
                return
            who.setText(f"Carpetas de <b>{escape(name)}</b>:" if names else
                        f"<b>{escape(name)}</b> no tiene carpetas compartidas para este usuario.")
            for folder in names:
                folders.addWidget(ui.button(f"Agregar  {folder}", lambda _=False, f=folder: finish(f)))

        background(lambda: shares(host, login, secret), show)

    def finish(folder: str) -> None:
        drive = add(current["host"], folder, user.text().strip(), current["name"])
        password.clear()
        show_mine()
        folders_card.hide()
        answer = QMessageBox.question(
            root, "Unidad agregada",
            f"«{drive['name']}» quedó como unidad {drive['letter']}: en Este equipo.\n\n"
            "Si al abrirla te pide la contraseña, marcá «Recordar».\n\n¿Abrirla ahora?")
        if answer == QMessageBox.Yes:
            open_url(drive["url"])

    def typed() -> None:
        host, folder = parse_address(manual.text())
        if not host:
            QMessageBox.information(root, "Dirección", r"Escribila así: \\servidor\carpeta")
            return
        choose(host, host, folder)

    manual.returnPressed.connect(typed)
    manual_row.addWidget(ui.button("Conectar", typed))

    def show_computers(computers: list[dict]) -> None:
        empty(found)
        if not computers:
            found.addWidget(ui.label("No encontré computadoras compartiendo en esta red.", css_class="muted"))
        for c in computers:
            found.addWidget(ui.button(f"{c['name']}   ({c['ip']})",
                                      lambda _=False, c=c: choose(c["host"], c["name"])))

    def look(everywhere: bool = False) -> None:
        again.setEnabled(False)
        empty(found)
        found.addWidget(ui.label("Buscando en tu red…", "status"))

        def show(computers) -> None:
            again.setEnabled(True)
            show_computers(computers)

        background(lambda: search_and_save(everywhere), show)

    show_mine()
    look()  # not on public networks, unless asked with "Buscar de nuevo"
    root.show()
    return app.exec()


def main(argv: list[str]) -> int:
    if argv[1:] == ["--buscar"]:
        search_and_save()
        return 0
    return window(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
