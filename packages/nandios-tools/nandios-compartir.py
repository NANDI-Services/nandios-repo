#!/usr/bin/env python3
"""Compartir una carpeta: let your other computers open a folder of this PC.

  nandios-compartir [FOLDER]

The work that needs root is in nandios-compartir-helper. See docs/33.
"""
import getpass
import json
import socket
import sys
from pathlib import Path

sys.path.insert(0, "/usr/lib/nandios")
import nandiui as ui  # noqa: E402
from PySide6.QtCore import QProcess, Qt  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QCheckBox, QFileDialog, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget,
)

HELPER = "/usr/lib/nandios/nandios-compartir-helper"
SHARES = Path("/etc/samba/nandios-shares.conf")
PROBLEMS = {
    "clave": "Es la primera vez: escribí una contraseña para entrar desde las otras computadoras.",
    "corta": "La contraseña tiene que tener al menos 4 letras o números.",
    "carpeta": "Esa carpeta no existe.",
    "lugar": "Se pueden compartir carpetas de adentro de tu carpeta personal (no toda entera ni las ocultas) "
             "o de otros discos.",
    "nombre": "El nombre de la carpeta tiene un signo que no se puede usar (por ejemplo %). Cambiale el nombre.",
    "propio": "En esta PC ya hay un Samba configurado a mano: no lo toco.",
    "ajena": "Esa carpeta la compartió otra persona de esta PC.",
}


def shares() -> list[tuple[str, str]]:
    found, name = [], ""
    try:
        lines = SHARES.read_text().splitlines()
    except OSError:
        return []
    for line in lines:
        line = line.strip()
        if line.startswith("["):
            name = line.strip("[]")
        elif line.startswith("path =") and name:
            found.append((name, line.split("=", 1)[1].strip()))
    return found


def addresses() -> list[str]:
    ok, text = ui.run(["ip", "-j", "-4", "addr", "show", "scope", "global"])
    try:
        return [a["local"] for link in json.loads(text) if link["ifname"].startswith(("en", "eth", "wl"))
                for a in link.get("addr_info", [])]
    except (ValueError, KeyError):
        return []


def escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;")


class Window(QWidget):
    def __init__(self, folder: str) -> None:
        super().__init__()
        self.setWindowTitle("Compartir una carpeta")
        self.resize(680, 640)
        self.process: QProcess | None = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 22, 24, 22)
        outer.setSpacing(14)
        outer.addLayout(ui.header("Compartir una carpeta",
                                  "Para abrirla desde tus otras computadoras", "folder-network"))
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 8, 0)
        lay.setSpacing(12)
        outer.addWidget(ui.scrollable(body), 1)

        frame, box = ui.card()
        box.addWidget(ui.label("Compartir otra", "cardTitle"))
        line = QHBoxLayout()
        self.folder = QLineEdit(folder)
        self.folder.setPlaceholderText("Carpeta")
        line.addWidget(self.folder, 1)
        line.addWidget(ui.button("Elegir…", self.pick))
        box.addLayout(line)
        self.write = QCheckBox("Que puedan modificar y borrar archivos")
        box.addWidget(self.write)
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText("Contraseña para entrar (la primera vez, o para cambiarla)")
        box.addWidget(self.password)
        self.share = ui.button("Compartir", self.add, "primary")
        box.addWidget(self.share, 0, Qt.AlignLeft)
        self.status = ui.label("", "status")
        box.addWidget(self.status)
        lay.addWidget(frame)

        frame, box = ui.card()
        box.addWidget(ui.label("Carpetas compartidas", "cardTitle"))
        self.list = QVBoxLayout()
        box.addLayout(self.list)
        lay.addWidget(frame)
        lay.addWidget(ui.label("Solo se ve en redes marcadas como privadas (Seguridad de NandiOS). En una red "
                               "pública nadie puede entrar.", css_class="muted"))
        lay.addStretch(1)
        self.refresh()

    def pick(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Elegí la carpeta", str(Path.home()))
        if chosen:
            self.folder.setText(chosen)

    def add(self) -> None:
        if not self.folder.text().strip():
            self.pick()
            return
        self.helper(["add", self.folder.text().strip(), "rw" if self.write.isChecked() else "ro"],
                    self.password.text() + "\n", "Listo, ya está compartida.")

    def helper(self, args: list[str], stdin: str, done: str) -> None:
        if self.process:
            return
        self.status.setText("Esperá un momento…")
        self.share.setEnabled(False)
        self.process = QProcess(self)

        def finished() -> None:
            answer = bytes(self.process.readAllStandardOutput()).decode(errors="replace").strip()
            self.process = None
            self.share.setEnabled(True)
            if answer.endswith("OK"):
                self.status.setText(done)
                self.password.clear()
            else:
                code = answer.partition("ERR:")[2].split(" ")[0]
                self.status.setText(PROBLEMS.get(code, "No se pudo. " + ("" if code else "No se autorizó.")))
            self.refresh()

        self.process.finished.connect(lambda *_: finished())
        self.process.start("pkexec", [HELPER, *args])
        self.process.write(stdin.encode())
        self.process.closeWriteChannel()

    def refresh(self) -> None:
        while self.list.count():
            item = self.list.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        items = shares()
        if not items:
            self.list.addWidget(ui.label("Ninguna por ahora.", css_class="muted"))
        hosts = addresses() or [socket.gethostname()]
        for name, path in items:
            row = QWidget()
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 0, 0, 0)
            where = " &nbsp;o&nbsp; ".join(f"\\\\{h}\\{escape(name)}" for h in hosts)
            line.addWidget(ui.label(f"<b>{escape(name)}</b><br>{escape(path)}<br>Desde Windows: {where}<br>"
                                    f"Usuario: <b>{getpass.getuser()}</b>"), 1)
            line.addWidget(ui.button("Dejar de compartir",
                                     lambda _=False, n=name: self.helper(["remove", n], "", "Ya no se comparte.")))
            self.list.addWidget(row)


def main() -> int:
    app = ui.make_app("nandios-compartir", sys.argv)
    window = Window(sys.argv[1] if len(sys.argv) > 1 else "")
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
