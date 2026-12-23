#!/usr/bin/env python3
"""«Un disco no abre» (nandios-discos): arregla discos que quedaron mal cerrados.

Pasa después de un corte de luz o de apagar a la fuerza: el disco queda
marcado como «sucio» y el sistema se niega a abrirlo; el administrador de
archivos suele mostrarlo como si la contraseña fuera incorrecta. Esta ventana
lista los discos que no están abiertos, los revisa SIN modificar nada, explica
qué pasó en palabras simples y, si es seguro, los repara con un clic.
Ver docs/36-discos.md.

    nandios-discos                       lista los discos que no están abiertos
    nandios-discos --dispositivo /dev/X  revisa ese disco directamente
"""
import os
import subprocess
import sys
import threading

for _p in ("/usr/lib/nandios", os.path.dirname(os.path.abspath(__file__))):
    sys.path.insert(0, _p)
from nandiui import BAD_RED, OK_GREEN, WARN_AMBER, button, card, dot, header, label, make_app, scrollable  # noqa: E402
from PySide6.QtCore import QObject, Signal  # noqa: E402
from PySide6.QtWidgets import QHBoxLayout, QProgressBar, QVBoxLayout, QWidget  # noqa: E402

APP_ID = "nandios-discos"
HELPER = os.environ.get("NANDIOS_DISK_HELPER", "/usr/lib/nandios/nandios-disk-helper")
if not os.path.exists(HELPER):
    HELPER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nandios-disk-helper")
# Solo para pruebas sin root (el helper además exige NANDIOS_ALLOW_FILES=1 y no ser root).
NO_PKEXEC = os.environ.get("NANDIOS_NOPKEXEC") == "1" and os.geteuid() != 0

# Estado que devuelve el helper -> (color, título, explicación, ¿se puede reparar?)
MENSAJES = {
    "ok": (OK_GREEN, "Este disco está bien",
           "Se puede abrir sin problemas. Si igual no lo ves, desconectalo y volvé a conectarlo.", False),
    "dirty": (WARN_AMBER, "El disco no se cerró bien",
              "Pasa después de un corte de luz o de apagar la PC a la fuerza. Tus archivos no se borraron: "
              "el disco quedó marcado como «sucio» y por seguridad el sistema no lo abre. Se puede arreglar.", True),
    "hibernated": (WARN_AMBER, "Windows lo dejó hibernado",
                   "Windows guardó su sesión en este disco (inicio rápido). Para no perder datos, iniciá Windows, "
                   "apagalo del todo con «Apagar» (no «Hibernar») y volvé a intentar.", False),
    "damaged": (BAD_RED, "El disco tiene daños",
                "NandiOS no se anima a arreglarlo solo para no empeorar las cosas. No lo formatees. "
                "Copiá lo que puedas y pedí ayuda técnica.", False),
    "smart": (BAD_RED, "El disco se está por romper",
              "El propio disco avisa que está fallando. No lo repares ahora: lo primero es copiar tus datos "
              "importantes a otro lugar.", False),
    "encrypted": (WARN_AMBER, "Este disco tiene contraseña propia",
                  "Está cifrado. Abrilo desde el explorador de archivos con su contraseña; si después de eso no "
                  "abre, volvé a esta herramienta.", False),
    "busy": (OK_GREEN, "Este disco ya está abierto", "No hace falta repararlo.", False),
    "unsupported": (WARN_AMBER, "No reconozco este formato",
                    "Por seguridad no lo toco.", False),
    "error": (BAD_RED, "No pude revisar el disco", "", False),
}


def barra() -> QProgressBar:
    """Barra en movimiento, sin porcentaje: muestra que la ventana no se colgó."""
    b = QProgressBar()
    b.setRange(0, 0)
    b.setTextVisible(False)
    return b


def parse(salida: str) -> dict:
    d = {}
    for line in salida.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            d[k.strip()] = v.strip()
    return d


RESERVADAS = ("reservado", "reserved", "recovery", "recuperaci", "efi")


def tam_humano(n: int) -> str:
    for unidad in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or unidad == "TB":
            return f"{n:.0f} {unidad}" if unidad in ("B", "KB", "MB") else f"{n:.1f} {unidad}".replace(".0 ", " ")
        n /= 1000
    return ""


def listar_discos() -> list[tuple[str, str, str, str]]:
    """Particiones con datos que NO están abiertas (como usuario: no hace falta root).

    Se ocultan las del sistema y las reservadas de Windows (recuperación, EFI,
    «Reservado para el sistema»), que no son «discos de la persona».
    """
    import json
    try:
        r = subprocess.run(["lsblk", "-J", "-b", "-p", "-o", "NAME,TYPE,FSTYPE,SIZE,LABEL,MOUNTPOINTS,HOTPLUG"],
                           capture_output=True, text=True, timeout=20)
        arbol = json.loads(r.stdout).get("blockdevices", [])
    except (OSError, subprocess.SubprocessError, ValueError):
        return []
    salida = []

    def recorrer(nodos):
        for n in nodos:
            recorrer(n.get("children") or [])
            fs, tipo = n.get("fstype"), n.get("type")
            if not fs or tipo not in ("part", "crypt", "loop") or fs in ("swap", "LVM2_member", "linux_raid_member"):
                continue
            if any(m for m in (n.get("mountpoints") or [])):
                continue
            etiqueta = n.get("label") or ""
            tam = int(n.get("size") or 0)
            if any(t in etiqueta.lower() for t in RESERVADAS):
                continue
            if tam < 1 << 30 and not n.get("hotplug"):
                continue
            salida.append((n["name"], fs, tam_humano(tam), etiqueta or "Disco sin nombre"))
    recorrer(arbol)
    return salida


def helper(*args: str) -> tuple[int, str]:
    cmd = [HELPER, *args] if NO_PKEXEC else ["pkexec", HELPER, *args]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
        return r.returncode, r.stdout.strip()
    except (OSError, subprocess.SubprocessError) as e:
        return 1, f"STATUS=error\nDETAIL={e}"


class Worker(QObject):
    done = Signal(str, str, int, str)  # acción, dispositivo, código, salida

    def run(self, accion: str, dev: str) -> None:
        def tarea():
            rc, out = helper(accion, dev)
            self.done.emit(accion, dev, rc, out)
        threading.Thread(target=tarea, daemon=True).start()


class Ventana(QWidget):
    def __init__(self, dispositivo: str = ""):
        super().__init__()
        self.setWindowTitle("Un disco no abre")
        self.resize(640, 560)
        self.worker = Worker()
        self.worker.done.connect(self.al_terminar)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(28, 24, 28, 24)
        self.lay.setSpacing(14)
        self.lay.addLayout(header("Un disco no abre",
                                  "Después de un corte de luz, a veces un disco deja de abrir. Acá se arregla.",
                                  "drive-harddisk"))
        self.cuerpo = QVBoxLayout()
        self.cuerpo.setSpacing(10)
        inner = QWidget()
        inner.setLayout(self.cuerpo)
        self.lay.addWidget(scrollable(inner), 1)
        if dispositivo:
            self.revisar(dispositivo)
        else:
            self.mostrar_lista()

    # ---- pantallas ----
    def limpiar(self) -> None:
        while self.cuerpo.count():
            w = self.cuerpo.takeAt(0).widget()
            if w:
                w.deleteLater()

    def mostrar_lista(self) -> None:
        self.limpiar()
        filas = listar_discos()
        if not filas:
            c, l = card()
            l.addWidget(label("No encontré discos sin abrir.", "cardTitle"))
            l.addWidget(label("Si tu disco es externo, conectalo y tocá «Buscar de nuevo».", css_class="muted"))
            self.cuerpo.addWidget(c)
        for dev, fs, tam, nombre in filas:
            c, l = card()
            l.addWidget(label(f"{nombre}", "cardTitle"))
            l.addWidget(label(f"{tam} · formato {fs} · {dev}", css_class="muted"))
            fila = QHBoxLayout()
            fila.addStretch(1)
            fila.addWidget(button("Revisar", lambda _=False, d=dev: self.revisar(d), "primary"))
            l.addLayout(fila)
            self.cuerpo.addWidget(c)
        again = button("Buscar de nuevo", self.mostrar_lista)
        self.cuerpo.addWidget(again)
        self.cuerpo.addStretch(1)

    def revisar(self, dev: str) -> None:
        self.limpiar()
        c, l = card()
        l.addWidget(label("Revisando el disco…", "cardTitle"))
        l.addWidget(label("Solo se mira, no se cambia nada. Puede demorar unos minutos: tené paciencia, "
                          "no se colgó.", css_class="muted"))
        l.addWidget(barra())
        self.cuerpo.addWidget(c)
        self.cuerpo.addStretch(1)
        self.worker.run("check", dev)

    def resultado(self, dev: str, d: dict, despues_de_reparar: bool = False) -> None:
        self.limpiar()
        estado = d.get("STATUS", "error")
        color, titulo, texto, reparable = MENSAJES.get(estado, MENSAJES["error"])
        if estado == "error" and d.get("DETAIL"):
            texto = d["DETAIL"]
        c, l = card("hero")
        l.addWidget(label(f"{dot(color)}  {titulo}", "big"))
        l.addWidget(label(texto))
        fila = QHBoxLayout()
        fila.addStretch(1)
        if reparable:
            fila.addWidget(button("Reparar ahora", lambda: self.reparar(dev), "primary"))
        fila.addWidget(button("Volver", self.mostrar_lista))
        l.addLayout(fila)
        self.cuerpo.addWidget(c)
        self.cuerpo.addStretch(1)

    def reparar(self, dev: str) -> None:
        self.limpiar()
        c, l = card()
        l.addWidget(label("Reparando…", "cardTitle"))
        l.addWidget(label("Puede demorar unos minutos: tené paciencia, no se colgó. No apagues la PC ni "
                          "desconectes el disco.", css_class="muted"))
        l.addWidget(label("Al terminar te puede pedir la contraseña de la PC otra vez, para abrir el disco.",
                          css_class="muted"))
        l.addWidget(barra())
        self.cuerpo.addWidget(c)
        self.cuerpo.addStretch(1)
        self.worker.run("repair", dev)

    # ---- resultados del helper ----
    def al_terminar(self, accion: str, dev: str, rc: int, out: str) -> None:
        d = parse(out)
        if rc != 0 and not d:
            if rc in (126, 127):  # el usuario canceló la contraseña
                self.mostrar_lista()
                return
            d = {"STATUS": "error", "DETAIL": "No se pudo completar la operación."}
        if accion == "check":
            self.resultado(dev, d)
        elif d.get("STATUS") == "ok":
            self.abrir_y_felicitar(dev)
        else:
            self.resultado(dev, d, True)

    def abrir_y_felicitar(self, dev: str) -> None:
        punto = ""
        if not NO_PKEXEC:
            subprocess.run(["udisksctl", "mount", "-b", dev], capture_output=True, text=True)
            r = subprocess.run(["findmnt", "-rn", "-S", dev, "-o", "TARGET"], capture_output=True, text=True)
            punto = r.stdout.split("\n")[0].strip()
        self.limpiar()
        c, l = card("hero")
        l.addWidget(label(f"{dot(OK_GREEN)}  Listo, el disco se arregló", "big"))
        l.addWidget(label("Tus archivos están como los dejaste. Para que no vuelva a pasar: apagá siempre la PC "
                          "desde el menú. Si los cortes de luz son seguido, un estabilizador con batería (UPS) "
                          "protege tu PC y tus datos."))
        fila = QHBoxLayout()
        fila.addStretch(1)
        if punto:
            fila.addWidget(button("Abrir el disco", lambda: subprocess.Popen(["xdg-open", punto]), "primary"))
        fila.addWidget(button("Volver", self.mostrar_lista))
        l.addLayout(fila)
        self.cuerpo.addWidget(c)
        self.cuerpo.addStretch(1)


def main() -> int:
    dispositivo = ""
    if "--dispositivo" in sys.argv:
        i = sys.argv.index("--dispositivo")
        dispositivo = sys.argv[i + 1] if i + 1 < len(sys.argv) else ""
    app = make_app(APP_ID, sys.argv)
    v = Ventana(dispositivo)
    v.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
