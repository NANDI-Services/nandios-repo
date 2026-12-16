#!/usr/bin/env python3
"""Mis VPN: an icon next to the clock to see and switch the VPNs.

  · every VPN known to NetworkManager (WireGuard, OpenVPN...): the ones the
    person imports here or in Plasma's network settings
  · Cloudflare WARP (the free VPN of "Seguridad de NandiOS", or the one the
    person installed themselves), when its `warp-cli` is on the PC

The icon is a shield: grey with no VPN, gold with a green dot while one is on.
Click = the window; right click = the same switches as a menu.
`nandios-vpn --tray` (the user service) starts hidden in the bar; plain
`nandios-vpn` (the menu entry) also opens the window.
See docs/29-vpn.md.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, "/usr/lib/nandios")
from nandiui import (  # noqa: E402
    BAD_RED, DEEP_NAVY, GOLD, NAVY_BORDER, OK_GREEN, STEEL, button, card, dot, header, label, make_app, scrollable,
)
from PySide6.QtCore import QObject, QPointF, QProcess, QRectF, Qt, QTimer, Signal  # noqa: E402
from PySide6.QtGui import QAction, QColor, QCursor, QIcon, QPainter, QPainterPath, QPen, QPixmap  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QFileDialog, QMenu, QMessageBox, QSystemTrayIcon, QVBoxLayout, QWidget, QHBoxLayout,
)

APP_ID = "nandios-vpn"
WARP_UUID = "warp"            # fake id: WARP is not a NetworkManager connection
HELPER = "/usr/lib/nandios/nandios-vpn-helper"
STATE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "nandios" / "vpn.json"
KINDS = {"wireguard": "WireGuard", "vpn": "VPN", "tun": "VPN"}
SERVICES = {"openvpn": "OpenVPN", "wireguard": "WireGuard", "openconnect": "OpenConnect",
            "strongswan": "IPsec", "l2tp": "L2TP", "pptp": "PPTP", "vpnc": "Cisco"}


# ------------------------------------------------------------- model
@dataclass
class Vpn:
    uuid: str
    name: str
    kind: str          # "WireGuard", "OpenVPN", "Cloudflare WARP"...
    active: bool = False
    busy: bool = False


def split_nmcli(line: str) -> list[str]:
    """nmcli -t separates with ':' and escapes ':' and '\\' inside values."""
    parts = re.split(r"(?<!\\):", line)
    return [p.replace("\\:", ":").replace("\\\\", "\\") for p in parts]


def run(cmd: list[str], timeout: int = 20) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.SubprocessError) as e:
        return 1, str(e)


_service_cache: dict[str, str] = {}


def nm_vpns() -> list[Vpn]:
    """VPN and WireGuard connections saved in NetworkManager, with their state."""
    rc, out = run(["nmcli", "-t", "-f", "NAME,UUID,TYPE", "connection", "show"])
    if rc != 0:
        return []
    saved = []
    for line in out.splitlines():
        p = split_nmcli(line)
        if len(p) >= 3 and p[2] in KINDS:
            saved.append((p[0], p[1], p[2]))
    rc, out = run(["nmcli", "-t", "-f", "UUID,STATE", "connection", "show", "--active"])
    active = {split_nmcli(l)[0] for l in out.splitlines()
              if len(split_nmcli(l)) > 1 and split_nmcli(l)[1] in ("activated", "activating")} if rc == 0 else set()
    vpns = []
    for name, uuid, typ in saved:
        kind = KINDS[typ]
        if typ == "vpn":
            if uuid not in _service_cache:
                rc, svc = run(["nmcli", "-g", "vpn.service-type", "connection", "show", uuid])
                _service_cache[uuid] = svc if rc == 0 else ""
            if _service_cache[uuid]:
                kind = SERVICES.get(_service_cache[uuid].rsplit(".", 1)[-1], "VPN")
        vpns.append(Vpn(uuid, name, kind, uuid in active))
    return sorted(vpns, key=lambda v: v.name.lower())


def warp_cli(*args: str, timeout: int = 20) -> tuple[int, str]:
    return run(["warp-cli", "--accept-tos", *args], timeout)


def warp_vpn() -> Vpn | None:
    if not shutil.which("warp-cli"):
        return None
    rc, out = warp_cli("status", timeout=8)
    return Vpn(WARP_UUID, "Cloudflare WARP", "VPN gratis de Cloudflare", rc == 0 and "Connected" in out
               and "Disconnected" not in out)


def all_vpns() -> list[Vpn]:
    vpns = nm_vpns()
    w = warp_vpn()
    return ([w] if w else []) + vpns


def internet_ok() -> bool:
    return run(["curl", "-s", "-m", "8", "-o", "/dev/null", "https://www.cloudflare.com/cdn-cgi/trace"], 12)[0] == 0


def friendly(text: str) -> str:
    """nmcli / warp-cli errors in plain words (the original goes below)."""
    t = text.lower()
    if "secrets were required" in t or "no secrets" in t or "password" in t:
        return "Esta VPN necesita una contraseña o clave que todavía no está guardada. Abrí «Ajustes de red» y completala."
    if "not authorized" in t or "insufficient privileges" in t:
        return "El sistema no te dejó cambiar esta VPN. Probá de nuevo o pedí asistencia técnica."
    if "timeout" in t or "timed out" in t:
        return "La VPN no respondió a tiempo. Revisá que tengas internet y que los datos del servidor sean correctos."
    if "registration missing" in t:
        return "WARP todavía no está activada. Activala en «Seguridad de NandiOS» → VPN en Wi-Fi públicas."
    if "no such device" in t or "kernel" in t and "wireguard" in t:
        return "Este kernel no tiene WireGuard. Actualizá el sistema y reiniciá."
    if "plugin" in t and ("not available" in t or "missing" in t):
        return "Falta el complemento de este tipo de VPN. Pedí asistencia técnica."
    return "No se pudo cambiar el estado de la VPN."


def state() -> dict:
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}


def save_state(**kw) -> None:
    st = state()
    st.update(kw)
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(st))
    except OSError:
        pass


def old_wireguard_maybe() -> bool:
    """WireGuard set up by hand (wg-quick). Its configs in /etc/wireguard are
    readable only by root, and the folder exists on every PC (the package
    creates it), so look for what is visible: a wg-quick service that is
    enabled or running. A clean install has neither."""
    if state().get("wg_done"):
        return False
    if glob.glob("/etc/systemd/system/*.wants/wg-quick@*.service"):
        return True
    try:
        out = subprocess.run(["systemctl", "list-units", "--plain", "--no-legend", "--state=active",
                              "wg-quick@*.service"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False
    return "wg-quick@" in out


# ------------------------------------------------------------- icon
def shield(connected: bool, size: int = 64) -> QIcon:
    """Drawn, not shipped: grey shield; gold with a green dot when connected."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    s = size / 64
    path = QPainterPath()
    path.moveTo(32 * s, 5 * s)
    path.lineTo(54 * s, 13 * s)
    path.lineTo(54 * s, 31 * s)
    path.cubicTo(54 * s, 45 * s, 45 * s, 54 * s, 32 * s, 60 * s)
    path.cubicTo(19 * s, 54 * s, 10 * s, 45 * s, 10 * s, 31 * s)
    path.lineTo(10 * s, 13 * s)
    path.closeSubpath()
    fill = QColor(GOLD) if connected else QColor("#8A97A6")
    p.setPen(QPen(QColor(DEEP_NAVY), 3 * s))
    p.setBrush(fill)
    p.drawPath(path)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(DEEP_NAVY))
    if connected:                      # a tick
        pen = QPen(QColor(DEEP_NAVY), 6 * s, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPolyline([QPointF(x * s, y * s) for x, y in ((22, 32), (29, 40), (43, 24))])
    else:                              # a lock
        p.drawRoundedRect(QRectF(23 * s, 31 * s, 18 * s, 14 * s), 3 * s, 3 * s)
        p.setPen(QPen(QColor(DEEP_NAVY), 3.5 * s))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(26 * s, 21 * s, 12 * s, 14 * s), 0, 180 * 16)
    p.end()
    return QIcon(pm)


# ------------------------------------------------------------- window
class VpnWindow(QWidget):
    def __init__(self, ctl: "Controller") -> None:
        super().__init__()
        self.ctl = ctl
        self.setWindowTitle("Mis VPN")
        self.setWindowIcon(shield(True))
        self.resize(560, 640)
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 20)
        root.setSpacing(12)
        root.addLayout(header("Mis VPN", "Prendé y apagá tus VPN desde acá, o desde el ícono junto al reloj.",
                              "network-vpn"))
        self.summary = label("", "big")
        root.addWidget(self.summary)
        self.body = QWidget()
        self.list = QVBoxLayout(self.body)
        self.list.setContentsMargins(0, 0, 0, 0)
        self.list.setSpacing(10)
        root.addWidget(scrollable(self.body), 1)
        self.ip = label("", css_class="muted")
        root.addWidget(self.ip)
        row = QHBoxLayout()
        row.addWidget(button("Agregar VPN desde un archivo…", self.ctl.import_file, "primary"))
        row.addWidget(button("Ver mi IP pública", self.show_ip))
        row.addWidget(button("Ajustes de red", self.ctl.open_settings))
        root.addLayout(row)

    def closeEvent(self, e) -> None:       # the icon stays in the bar
        e.ignore()
        self.hide()

    def show_ip(self) -> None:
        self.ip.setText("Consultando…")
        QApplication.processEvents()
        rc, out = run(["curl", "-s", "-m", "8", "https://www.cloudflare.com/cdn-cgi/trace"], 12)
        info = dict(l.split("=", 1) for l in out.splitlines() if "=" in l) if rc == 0 else {}
        if info.get("ip"):
            warp = " · pasa por WARP" if info.get("warp") in ("on", "plus") else ""
            self.ip.setText(f"Tu IP pública ahora: <b>{info['ip']}</b>{warp}")
        else:
            self.ip.setText("No se pudo consultar: ¿hay internet?")

    def refresh(self, vpns: list[Vpn], note: str = "") -> None:
        while self.list.count():
            item = self.list.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        on = [v for v in vpns if v.active]
        if self.ctl.offer_old:
            fr, lay = card("hero")
            lay.addWidget(label("Encontré WireGuard de antes en esta PC", "cardTitle"))
            lay.addWidget(label(
                "Si ya usabas WireGuard con <code>wg-quick</code>, lo puedo traer acá para que lo prendas y apagues "
                "desde el escudo. <b>No se borra ni se cambia nada</b> de lo que tenías. Te pide tu contraseña una vez.",
                css_class="muted"))
            row = QHBoxLayout()
            row.addWidget(button("Traer mis VPN de antes", self.ctl.import_old, "primary"))
            row.addWidget(button("Ahora no", self.ctl.dismiss_old))
            lay.addLayout(row)
            self.list.addWidget(fr)
        self.summary.setText(
            f"{dot(OK_GREEN)} Conectado: {', '.join(v.name for v in on)}" if on
            else f"{dot(STEEL)} Sin VPN conectada")
        for v in vpns:
            self.list.addWidget(self.row(v))
        if not any(v.uuid == WARP_UUID for v in vpns):
            fr, lay = card()
            lay.addWidget(label("Cloudflare WARP", "cardTitle"))
            lay.addWidget(label("VPN gratis para Wi-Fi públicas. Se activa en «Seguridad de NandiOS».", css_class="muted"))
            lay.addWidget(button("Abrir Seguridad de NandiOS", self.ctl.open_security))
            self.list.addWidget(fr)
        if not any(v.uuid != WARP_UUID for v in vpns):
            fr, lay = card()
            lay.addWidget(label("Todavía no agregaste ninguna VPN propia", "cardTitle"))
            lay.addWidget(label(
                "Si tu proveedor o tu router te dio un archivo <b>.conf</b> (WireGuard) o <b>.ovpn</b> (OpenVPN), "
                "tocá «Agregar VPN desde un archivo» y listo: queda guardada y la prendés desde acá.",
                css_class="muted"))
            self.list.addWidget(fr)
        if note:
            self.list.addWidget(label(note, css_class="muted"))
        self.list.addStretch(1)

    def row(self, v: Vpn) -> QWidget:
        fr, lay = card()
        top = QHBoxLayout()
        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(label(v.name, "cardTitle"))
        state = ("Conectando…" if v.busy else "Conectada" if v.active else "Apagada")
        color = STEEL if v.busy else OK_GREEN if v.active else STEEL
        text.addWidget(label(f"{dot(color)} {state} · {v.kind}", css_class="muted"))
        top.addLayout(text, 1)
        b = button("Desconectar" if v.active else "Conectar", lambda _=False, v=v: self.ctl.toggle(v),
                   "" if v.active else "primary")
        b.setEnabled(not v.busy)
        top.addWidget(b)
        lay.addLayout(top)
        if v.uuid != WARP_UUID:
            lay.addWidget(button("Quitar", lambda _=False, v=v: self.ctl.remove(v)))
        else:
            lay.addWidget(label("En Wi-Fi públicas se prende sola (se cambia en «Seguridad de NandiOS»).",
                                css_class="muted"))
        return fr


# ------------------------------------------------------------- controller
class Controller(QObject):
    loaded = Signal(list)          # a refresh finished (computed off the GUI thread)
    warp_finished = Signal(str)    # WARP toggle finished: error text or ""
    retry = Signal(str)            # try a VPN again after freeing its interface
    old_finished = Signal(int, str)  # import of the old WireGuard configs: code, output

    def __init__(self, show_window: bool) -> None:
        super().__init__()
        self.vpns: list[Vpn] = []
        self.busy: set[str] = set()
        self.loading = False
        self.released: set[str] = set()
        self.note = ""
        self.offer_old = old_wireguard_maybe()
        self.window = VpnWindow(self)
        self.tray = QSystemTrayIcon(shield(False))
        self.menu = QMenu()
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.on_tray)
        self.tray.setToolTip("Mis VPN")
        self.tray.show()
        self.loaded.connect(self.on_loaded)
        self.warp_finished.connect(self.warp_done)
        self.old_finished.connect(self.old_done)
        self.retry.connect(self.on_retry)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(5000)
        self.refresh()
        if self.offer_old and not state().get("wg_offered"):
            save_state(wg_offered=True)           # say it once, on its own
            show_window = True
        if show_window:
            self.show_window()

    # --- state
    def refresh(self) -> None:
        if self.loading:
            return
        self.loading = True

        def work() -> None:
            self.loaded.emit(all_vpns())
        threading.Thread(target=work, daemon=True).start()

    def on_loaded(self, vpns: list) -> None:
        self.loading = False
        self.vpns = vpns
        for v in self.vpns:
            v.busy = v.uuid in self.busy
        self.paint()

    def paint(self) -> None:
        on = [v for v in self.vpns if v.active]
        self.tray.setIcon(shield(bool(on)))
        self.tray.setToolTip(f"VPN conectada: {', '.join(v.name for v in on)}" if on else "Sin VPN conectada")
        self.menu.clear()
        title = QAction(f"Conectada: {', '.join(v.name for v in on)}" if on else "Sin VPN conectada", self.menu)
        title.setEnabled(False)
        self.menu.addAction(title)
        self.menu.addSeparator()
        for v in self.vpns:
            act = QAction(("Desconectar " if v.active else "Conectar ") + v.name, self.menu)
            act.setIcon(QIcon.fromTheme("network-vpn"))
            act.setEnabled(not v.busy)
            act.triggered.connect(lambda _=False, v=v: self.toggle(v))
            self.menu.addAction(act)
        if self.vpns:
            self.menu.addSeparator()
        for text, fn in (("Abrir Mis VPN", self.show_window), ("Agregar VPN desde un archivo…", self.import_file),
                         ("Ajustes de red", self.open_settings)):
            a = QAction(text, self.menu)
            a.triggered.connect(lambda _=False, fn=fn: fn())
            self.menu.addAction(a)
        self.window.refresh(self.vpns, self.note)

    def on_tray(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.show_window()

    def show_window(self) -> None:
        self.refresh()
        self.window.refresh(self.vpns, self.note)
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def say(self, title: str, text: str, error: bool = False) -> None:
        self.tray.showMessage(title, text, QSystemTrayIcon.Warning if error else QSystemTrayIcon.Information, 8000)

    # --- actions
    def toggle(self, v: Vpn) -> None:
        if v.busy:
            return
        self.busy.add(v.uuid)
        v.busy = True
        self.paint()
        if v.uuid == WARP_UUID:
            threading.Thread(target=self.warp_work, args=(v.active,), daemon=True).start()
            return
        p = QProcess(self)
        p.setProgram("nmcli")
        p.setArguments(["connection", "down" if v.active else "up", "uuid", v.uuid])
        p.finished.connect(lambda code, _s, p=p, v=v: self.done(p, v, code))
        p.start()

    def done(self, p: QProcess, v: Vpn, code: int) -> None:
        out = bytes(p.readAllStandardOutput()).decode(errors="replace") + bytes(p.readAllStandardError()).decode(errors="replace")
        p.deleteLater()
        if code != 0 and not v.active and "unmanaged" in out.lower() and v.uuid not in self.released:
            # a WireGuard interface made by wg-quick holds the name: free it, try again
            self.released.add(v.uuid)
            threading.Thread(target=self.release_and_retry, args=(v,), daemon=True).start()
            return
        self.busy.discard(v.uuid)
        if code != 0:
            self.note = f"<b>{v.name}</b>: {friendly(out)}<br><span style='color:{STEEL}'>{out.strip()[-200:]}</span>"
            self.say(v.name, friendly(out), True)
        else:
            self.note = ""
            if not v.active:
                self.say(v.name, "Conectada. Tu tráfico viaja por la VPN.")
        self.refresh()

    def release_and_retry(self, v: Vpn) -> None:
        rc, name = run(["nmcli", "-g", "connection.interface-name", "connection", "show", v.uuid])
        if rc == 0 and name:
            run(["pkexec", HELPER, "release", name.splitlines()[0]], 60)
        self.retry.emit(v.uuid)

    def warp_work(self, was_on: bool) -> None:
        """Off the GUI thread. WARP runs as a root service; warp-cli only talks
        to it. Connecting is verified: a VPN must never leave the PC offline."""
        err = ""
        try:
            if was_on:
                warp_cli("disconnect")
                time.sleep(2)
            else:
                rc, out = warp_cli("connect")
                if rc != 0:
                    err = out or "error"
                else:
                    for _ in range(15):
                        w = warp_vpn()
                        if w and w.active:
                            break
                        time.sleep(1)
                    time.sleep(2)
                    if not internet_ok():
                        warp_cli("disconnect")
                        time.sleep(3)
                        err = "timeout: sin internet por la VPN"
        except Exception as e:                       # never leave the row "busy"
            err = str(e)
        self.warp_finished.emit(err)

    def warp_done(self, err: str) -> None:
        self.busy.discard(WARP_UUID)
        if err:
            msg = ("La VPN no anduvo en esta red: seguís conectado a internet sin VPN." if err.startswith("timeout")
                   else friendly(err))
            self.note = f"<b>Cloudflare WARP</b>: {msg}"
            self.say("Cloudflare WARP", msg, True)
        else:
            self.note = ""
        self.refresh()

    def on_retry(self, uuid: str) -> None:
        self.busy.discard(uuid)
        v = next((x for x in self.vpns if x.uuid == uuid), None)
        if v:
            v.active = v.busy = False
            self.toggle(v)

    def import_old(self) -> None:
        """Bring /etc/wireguard/*.conf into NetworkManager (root helper, polkit)."""
        self.note = "Buscando tus VPN de antes…"
        self.window.refresh(self.vpns, self.note)

        def work() -> None:
            rc, out = run(["pkexec", HELPER, "import"], 120)
            self.old_finished.emit(rc, out)
        threading.Thread(target=work, daemon=True).start()

    def old_done(self, rc: int, out: str) -> None:
        if rc in (126, 127):                      # password cancelled
            self.note = "No se trajo nada: hizo falta tu contraseña."
        else:
            ok = [l[3:] for l in out.splitlines() if l.startswith("ok ")]
            bad = [l[5:] for l in out.splitlines() if l.startswith("fail ")]
            if ok:
                self.note = "Listo, traje: <b>" + ", ".join(ok) + "</b>."
                self.say("Mis VPN", "Traje tus VPN de antes: " + ", ".join(ok))
            elif bad:
                self.note = "No se pudo traer: " + ", ".join(bad) + ". Probá con «Agregar VPN desde un archivo»."
            else:
                self.note = "No encontré ninguna VPN de antes (o ya estaban todas acá)."
            if rc == 0 and not bad:
                save_state(wg_done=True)
                self.offer_old = False
        self.refresh()

    def dismiss_old(self) -> None:
        save_state(wg_done=True)
        self.offer_old = False
        self.note = "Cuando quieras, «Agregar VPN desde un archivo…» sirve para traerlas a mano."
        self.paint()

    def remove(self, v: Vpn) -> None:
        if QMessageBox.question(self.window, "Quitar VPN",
                                f"¿Quitar «{v.name}»? Se borran sus datos de esta PC (no se borra nada en el servidor).") \
                != QMessageBox.Yes:
            return
        rc, out = run(["nmcli", "connection", "delete", "uuid", v.uuid])
        if rc != 0:
            self.say(v.name, friendly(out), True)
        self.refresh()

    def import_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self.window, "Elegí el archivo de la VPN", str(Path.home()),
            "Archivos de VPN (*.conf *.ovpn);;Todos los archivos (*)")
        if not path:
            return
        kind = "openvpn" if path.lower().endswith(".ovpn") else "wireguard"
        rc, out = run(["nmcli", "connection", "import", "type", kind, "file", path], 60)
        if rc == 0:
            self.note = ""
            self.say("Mis VPN", "VPN agregada. Ya la podés conectar desde el ícono.")
        else:
            hint = ("Falta el complemento de OpenVPN. " if kind == "openvpn" and "plugin" in out.lower() else "")
            QMessageBox.warning(self.window, "No se pudo agregar",
                                f"{hint}El archivo no parece una VPN válida de {'OpenVPN' if kind == 'openvpn' else 'WireGuard'}."
                                f"\n\n{out[-300:]}")
        self.refresh()

    def open_settings(self) -> None:
        for cmd in (["kcmshell6", "kcm_networkmanagement"], ["nm-connection-editor"]):
            if shutil.which(cmd[0]):
                QProcess.startDetached(cmd[0], cmd[1:])
                return

    def open_security(self) -> None:
        if shutil.which("nandios-seguridad"):
            QProcess.startDetached("nandios-seguridad", [])


def main() -> int:
    tray_only = "--tray" in sys.argv
    app = make_app(APP_ID, [a for a in sys.argv if a != "--tray"])
    app.setQuitOnLastWindowClosed(False)
    ctl = Controller(show_window=not tray_only)
    app._ctl = ctl                              # keep alive
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
