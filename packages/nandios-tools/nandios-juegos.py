#!/usr/bin/env python3
"""Modo juegos: prepares the PC for games with a window, never a terminal.

Runs /usr/bin/nandios-gaming-setup (nandios-defaults) through pkexec and turns
its output into three steps and a progress bar: "@@" lines mark the steps and
pacman's "(n/m) installing x" lines move the bar. The raw output stays behind
"Ver detalles" for support. See docs/19-juegos.md.
"""
import re
import shutil
import sys

sys.path.insert(0, "/usr/lib/nandios")
from nandiui import (  # noqa: E402
    BAD_RED, GOLD, OK_GREEN, STEEL, button, card, header, label, make_app,
)
from PySide6.QtCore import QProcess, Qt  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QHBoxLayout, QPlainTextEdit, QProgressBar, QVBoxLayout, QWidget,
)

APP_ID = "nandios-juegos"
SETUP = "/usr/bin/nandios-gaming-setup"
FIRSTBOOT = "/var/lib/nandios/firstboot-packages"
STEPS = [
    ("download", "Descargar e instalar Steam, Heroic, Lutris y las herramientas de juego"),
    ("drivers", "Instalar el driver de video adecuado para esta PC"),
    ("settings", "Dejar todo configurado para jugar"),
]
# pacman: "(12/85) installing steam" / "(3/9) upgrading mesa"
PROGRESS = re.compile(r"^\(\s*(\d+)/(\d+)\)\s+(installing|upgrading|reinstalling)\s+(\S+)")

BAR_STYLE = f"""
QProgressBar {{ background: #0F1A25; border: 1px solid #2B3B4B; border-radius: 6px; height: 14px;
                text-align: center; color: {STEEL}; }}
QProgressBar::chunk {{ background: {GOLD}; border-radius: 5px; }}
"""


def installing_in_background() -> bool:
    """The installer could not install the gaming pack (no internet at the
    time): the first-boot service is doing it now."""
    try:
        with open(FIRSTBOOT, encoding="utf-8") as f:
            return "nandios-gaming" in f.read().split()
    except OSError:
        return False


class GamesWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Modo juegos")
        self.setWindowIcon(QIcon.fromTheme("input-gaming", QIcon.fromTheme("applications-games")))
        self.resize(760, 560)
        self.proc: QProcess | None = None
        self.buffer = ""
        self.current = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 20)
        root.setSpacing(14)
        root.addLayout(header("Modo juegos",
                              "Todo lo necesario para jugar en esta PC, instalado y configurado de una vez.",
                              "input-gaming"))

        hero, h = card("hero")
        h.setContentsMargins(26, 22, 26, 22)
        h.setSpacing(10)
        self.status = label("", "big")
        self.detail = label("", css_class="muted")
        h.addWidget(self.status)
        h.addWidget(self.detail)

        self.step_labels: dict[str, object] = {}
        for key, text in STEPS:
            lab = label("", css_class="muted")
            lab.setProperty("text_plain", text)
            self.step_labels[key] = lab
            h.addWidget(lab)

        self.bar = QProgressBar()
        self.bar.setStyleSheet(BAR_STYLE)
        self.bar.setTextVisible(False)
        self.bar.hide()
        h.addWidget(self.bar)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(160)
        self.log.hide()
        h.addWidget(self.log)
        root.addWidget(hero)
        root.addStretch(1)

        footer = QHBoxLayout()
        self.details_button = button("Ver detalles", self.toggle_details)
        self.details_button.hide()
        footer.addWidget(self.details_button)
        footer.addStretch(1)
        self.start_button = button("Preparar la PC para juegos", self.start, "primary")
        self.steam_button = button("Abrir Steam", self.open_steam, "primary")
        self.reboot_button = button("Reiniciar ahora", self.reboot, "primary")
        self.close_button = button("Cerrar", self.close)
        for b in (self.start_button, self.steam_button, self.reboot_button, self.close_button):
            footer.addWidget(b)
        root.addLayout(footer)
        self.idle()

    # ------------------------------------------------------------ states
    def mark_steps(self, current: str = "", done_all: bool = False) -> None:
        keys = [k for k, _ in STEPS]
        now = len(keys) if done_all else (keys.index(current) if current in keys else -1)
        for i, (key, text) in enumerate(STEPS):
            if i < now:
                mark = f"<span style='color:{OK_GREEN}'>✔</span>&nbsp;&nbsp;{text}"
            elif i == now:
                mark = f"<span style='color:{GOLD}'>●</span>&nbsp;&nbsp;<b>{text}</b>"
            else:
                mark = f"<span style='color:{STEEL}'>○</span>&nbsp;&nbsp;{text}"
            self.step_labels[key].setText(mark)

    def buttons(self, *visible) -> None:
        for b in (self.start_button, self.steam_button, self.reboot_button):
            b.setVisible(b in visible)

    def idle(self) -> None:
        self.mark_steps()
        if shutil.which("steam"):
            self.status.setText("La PC ya está lista para jugar")
            self.detail.setText("Steam, Heroic y Lutris están instalados. Si algo falta, podés volver a "
                                "preparar la PC: no se pierde nada.")
            self.buttons(self.steam_button, self.start_button)
            self.start_button.setObjectName("")
            self.start_button.setText("Preparar de nuevo")
            self.start_button.style().polish(self.start_button)
        elif installing_in_background():
            self.status.setText("Se está instalando solo")
            self.detail.setText("Lo elegiste al instalar NandiOS y se está descargando en segundo plano. "
                                "Puede tardar un rato según tu internet; te avisamos cuando esté. "
                                "Si preferís verlo acá, tocá el botón.")
            self.buttons(self.start_button)
        else:
            self.status.setText("Preparar la PC para juegos")
            self.detail.setText("Se descargan alrededor de 1 GB. Podés seguir usando la computadora "
                                "mientras tanto. Al final conviene reiniciar.")
            self.buttons(self.start_button)

    def start(self) -> None:
        self.buttons()
        self.close_button.setEnabled(False)
        self.details_button.show()
        self.log.clear()
        self.buffer = ""
        self.status.setText("Preparando…")
        self.detail.setText("Escribí tu contraseña si te la pide.")
        self.bar.setRange(0, 0)   # busy until pacman says how many packages
        self.bar.show()
        self.mark_steps("download")
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyRead.connect(self.read)
        self.proc.finished.connect(self.finished)
        self.proc.start("pkexec", [SETUP])

    def read(self) -> None:
        self.buffer += bytes(self.proc.readAll()).decode(errors="replace")
        *lines, self.buffer = self.buffer.split("\n")
        for line in lines:
            line = line.rstrip("\r")
            if line.startswith("@@"):
                self.on_marker(line[2:].split())
                continue
            self.log.appendPlainText(line)
            m = PROGRESS.match(line.strip())
            if m and self.current == "download":
                n, total, pkg = int(m.group(1)), int(m.group(2)), m.group(4)
                self.bar.setRange(0, total)
                self.bar.setValue(n)
                self.status.setText(f"Instalando… {n * 100 // total} %")
                self.detail.setText(f"Instalando {pkg}")
            elif self.current == "download" and line.startswith(":: Retrieving packages"):
                self.status.setText("Descargando…")
                self.detail.setText("Puede tardar varios minutos según tu internet.")

    def on_marker(self, words: list[str]) -> None:
        kind, arg = words[0], (words[1] if len(words) > 1 else "")
        if kind == "step":
            self.current = arg
            self.mark_steps(arg)
            if arg == "wait":
                self.status.setText("Esperando…")
                self.detail.setText("La computadora está terminando una actualización. Seguimos apenas termine.")
            elif arg == "download":
                self.status.setText("Buscando lo necesario…")
                self.detail.setText("Puede tardar varios minutos según tu internet.")
            elif arg == "drivers":
                self.bar.setRange(0, 0)
                self.status.setText("Revisando el video…")
                self.detail.setText("Si esta PC tiene una placa NVIDIA, se instala su driver.")
            elif arg == "settings":
                self.status.setText("Terminando…")
                self.detail.setText("")
        elif kind == "retry":
            self.status.setText("La conexión falló, reintentando…")
            self.detail.setText(f"Intento {arg} de 3. Revisá que el Wi-Fi o el cable estén conectados.")
            self.bar.setRange(0, 0)
        elif kind == "done":
            self.current = "done"
        elif kind == "error":
            self.current = "error-" + arg

    def finished(self, code: int, _status) -> None:
        self.proc.deleteLater()
        self.proc = None
        self.close_button.setEnabled(True)
        self.bar.hide()
        if self.current == "done" and code == 0:
            self.mark_steps(done_all=True)
            self.status.setText(f"<span style='color:{OK_GREEN}'>¡Listo para jugar!</span>")
            self.detail.setText("Reiniciá la computadora para que todo quede activo. Después abrí Steam, "
                                "iniciá sesión y jugá. Los juegos de Windows funcionan con Proton.")
            self.buttons(self.reboot_button, self.steam_button)
            return
        if code in (126, 127) and not self.current:
            self.idle()   # the password was cancelled: nothing happened
            return
        self.status.setText(f"<span style='color:{BAD_RED}'>No se pudo terminar</span>")
        if self.current == "error-net":
            self.detail.setText("La conexión a internet no responde bien. Revisá el Wi-Fi o el cable y "
                                "probá de nuevo. Si sigue igual, abrí «¿Algo no anda?» y tocá "
                                "«Arreglar todo».")
        else:
            self.detail.setText("Algo falló durante la instalación. Probá de nuevo; si vuelve a pasar, "
                                "tocá «Ver detalles» y mandale eso al soporte técnico NANDI.")
        self.start_button.setText("Probar de nuevo")
        self.buttons(self.start_button)

    # ----------------------------------------------------------- actions
    def toggle_details(self) -> None:
        self.log.setVisible(not self.log.isVisible())
        self.details_button.setText("Ocultar detalles" if self.log.isVisible() else "Ver detalles")

    def open_steam(self) -> None:
        QProcess.startDetached("steam", [])
        self.close()

    def reboot(self) -> None:
        if not QProcess.startDetached("qdbus6", ["org.kde.LogoutPrompt", "/LogoutPrompt", "promptReboot"]):
            QProcess.startDetached("systemctl", ["reboot"])

    def closeEvent(self, event) -> None:
        if self.proc is not None:
            event.ignore()   # never leave pacman half done from here
            return
        super().closeEvent(event)


def main() -> int:
    app = make_app(APP_ID, sys.argv)
    w = GamesWindow()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
