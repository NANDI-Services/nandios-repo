#!/usr/bin/env python3
"""Modo juegos: prepares the PC for games, or removes it, with a window,
never a terminal.

Runs /usr/bin/nandios-gaming-setup (nandios-defaults) through pkexec and turns
its output into steps and a progress bar: "@@" lines mark the steps and
pacman's "(n/m) installing x" lines move the bar. The raw output stays behind
"Ver detalles" for support.

    nandios-juegos            install (or open Steam if it is there)
    nandios-juegos --remove   ask "¿Desinstalar?" and remove it

See docs/19-juegos.md.
"""
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, "/usr/lib/nandios")
from nandiui import (  # noqa: E402
    BAD_RED, GOLD, OK_GREEN, STEEL, button, card, header, label, make_app,
)
from PySide6.QtCore import QProcess, QTimer  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QCheckBox, QDialog, QHBoxLayout, QPlainTextEdit, QProgressBar, QVBoxLayout, QWidget,
)

APP_ID = "nandios-juegos"
SETUP = "/usr/bin/nandios-gaming-setup"
FIRSTBOOT = "/var/lib/nandios/firstboot-packages"
INSTALL_STEPS = [
    ("download", "Descargar e instalar Steam, Heroic, Lutris y las herramientas de juego"),
    ("drivers", "Instalar el driver de video adecuado para esta PC"),
    ("settings", "Dejar todo configurado para jugar"),
]
REMOVE_STEPS = [
    ("remove", "Quitar Steam, Heroic, Lutris, Wine y las herramientas de juego"),
    ("data", "Borrar los juegos descargados y sus ajustes"),
]
# What the stores keep in the user's folder: games, saves kept locally,
# settings. Only deleted when the user ticks it. ~/.wine stays: the Windows
# program helper uses it for things that are not games.
GAME_DATA = [".local/share/Steam", ".steam", ".steampath", ".steampid",
             ".config/heroic", "Games/Heroic", ".local/share/lutris", ".config/lutris",
             ".cache/lutris", ".local/share/umu", ".cache/umu"]
# pacman: "(12/85) installing steam" / "(3/9) upgrading mesa"
PROGRESS = re.compile(r"^\(\s*(\d+)/(\d+)\)\s+(installing|upgrading|reinstalling)\s+(\S+)")

BAR_STYLE = f"""
QProgressBar {{ background: #0F1A25; border: 1px solid #2B3B4B; border-radius: 6px; height: 14px;
                text-align: center; color: {STEEL}; }}
QProgressBar::chunk {{ background: {GOLD}; border-radius: 5px; }}
"""
DANGER_STYLE = f"""
QPushButton#danger {{ background: {BAD_RED}; color: #FFFFFF; border: 1px solid {BAD_RED}; font-weight: 600; }}
QPushButton#danger:hover {{ background: #C4574A; border-color: #C4574A; }}
"""


def gaming_installed() -> bool:
    try:
        return any(d.startswith("nandios-gaming-") for d in os.listdir("/var/lib/pacman/local"))
    except OSError:
        return False


def installing_in_background() -> bool:
    """The installer could not install the gaming pack (no internet at the
    time): the first-boot service is doing it now."""
    try:
        with open(FIRSTBOOT, encoding="utf-8") as f:
            return "nandios-gaming" in f.read().split()
    except OSError:
        return False


def game_data_size() -> int:
    total = 0
    home = Path.home()
    for rel in GAME_DATA:
        p = home / rel
        if p.is_symlink() or p.is_file():
            continue
        for root, _dirs, files in os.walk(p):
            for f in files:
                try:
                    total += os.lstat(os.path.join(root, f)).st_size
                except OSError:
                    pass
    return total


def human(size: int) -> str:
    if size >= 1 << 30:
        return f"{size / (1 << 30):.1f} GB".replace(".", ",")
    return f"{max(size >> 20, 1)} MB"


class ConfirmRemove(QDialog):
    """"¿Estás seguro?" in the NANDI style, with the choice to delete the games."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle("Desinstalar Modo juegos")
        self.setStyleSheet(DANGER_STYLE)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 20)
        lay.setSpacing(12)
        lay.addWidget(label("¿Desinstalar el Modo juegos?", "big"))
        lay.addWidget(label(
            "Se quitan <b>Steam, Heroic, Lutris, Wine</b> y las herramientas de juego, junto con los "
            "ajustes para jugar. Se liberan unos 3,5 GB.<br><br>"
            "El driver de video queda instalado: la computadora sigue funcionando igual. Podés "
            "volver a instalar el Modo juegos cuando quieras desde la Bienvenida.", css_class="muted"))
        size = game_data_size()
        self.wipe = QCheckBox(
            "Borrar también los juegos descargados y sus ajustes"
            + (f" ({human(size)})" if size else " (no hay juegos descargados)"))
        self.wipe.setEnabled(size > 0)
        lay.addWidget(self.wipe)
        lay.addWidget(label("Las partidas guardadas en la nube de Steam no se pierden.", css_class="muted"))
        row = QHBoxLayout()
        row.addStretch(1)
        cancel = button("Cancelar", self.reject)
        cancel.setDefault(True)   # Enter never removes by accident
        row.addWidget(cancel)
        row.addWidget(button("Desinstalar", self.accept, "danger"))
        lay.addLayout(row)
        self.resize(560, 0)


class GamesWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Modo juegos")
        self.setWindowIcon(QIcon.fromTheme("input-gaming", QIcon.fromTheme("applications-games")))
        self.setStyleSheet(DANGER_STYLE)
        self.resize(760, 560)
        self.proc: QProcess | None = None
        self.buffer = ""
        self.current = ""
        self.mode = "install"
        self.wipe_data = False
        self.steps = INSTALL_STEPS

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
        self.steps_box = QVBoxLayout()
        self.steps_box.setSpacing(10)
        h.addLayout(self.steps_box)
        self.step_labels: dict[str, object] = {}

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
        self.remove_button = button("Desinstalar Modo juegos", self.ask_remove)
        footer.addWidget(self.remove_button)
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
    def set_steps(self, steps: list[tuple[str, str]]) -> None:
        self.steps = steps
        while self.steps_box.count():
            w = self.steps_box.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.step_labels = {}
        for key, _ in steps:
            self.step_labels[key] = label("", css_class="muted")
            self.steps_box.addWidget(self.step_labels[key])

    def mark_steps(self, current: str = "", done_all: bool = False) -> None:
        keys = [k for k, _ in self.steps]
        now = len(keys) if done_all else (keys.index(current) if current in keys else -1)
        for i, (key, text) in enumerate(self.steps):
            if i < now:
                mark = f"<span style='color:{OK_GREEN}'>✔</span>&nbsp;&nbsp;{text}"
            elif i == now:
                mark = f"<span style='color:{GOLD}'>●</span>&nbsp;&nbsp;<b>{text}</b>"
            else:
                mark = f"<span style='color:{STEEL}'>○</span>&nbsp;&nbsp;{text}"
            self.step_labels[key].setText(mark)

    def buttons(self, *visible) -> None:
        for b in (self.start_button, self.steam_button, self.reboot_button, self.remove_button):
            b.setVisible(b in visible)

    def idle(self) -> None:
        self.mode = "install"
        self.set_steps(INSTALL_STEPS)
        self.mark_steps()
        self.details_button.hide()
        self.log.hide()
        self.remove_button.setText("Desinstalar Modo juegos")
        if gaming_installed() or shutil.which("steam"):
            self.status.setText("La PC ya está lista para jugar")
            self.detail.setText("Steam, Heroic y Lutris están instalados. Si algo falta, podés volver a "
                                "preparar la PC: no se pierde nada.")
            self.start_button.setObjectName("")
            self.start_button.setText("Preparar de nuevo")
            self.start_button.style().polish(self.start_button)
            shown = [self.steam_button, self.start_button]
            if gaming_installed():
                shown.append(self.remove_button)
            self.buttons(*shown)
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
            self.start_button.setObjectName("primary")
            self.start_button.setText("Preparar la PC para juegos")
            self.start_button.style().polish(self.start_button)
            self.buttons(self.start_button)

    def run_setup(self, *args: str) -> None:
        self.buttons()
        self.close_button.setEnabled(False)
        self.details_button.show()
        self.log.clear()
        self.buffer = ""
        self.current = ""
        self.status.setText("Preparando…")
        self.detail.setText("Escribí tu contraseña si te la pide.")
        self.bar.setRange(0, 0)   # busy until pacman says how many packages
        self.bar.show()
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyRead.connect(self.read)
        self.proc.finished.connect(self.finished)
        self.proc.start("pkexec", [SETUP, *args])

    def start(self) -> None:
        self.mode = "install"
        self.set_steps(INSTALL_STEPS)
        self.mark_steps("download")
        self.run_setup()

    def ask_remove(self) -> None:
        if not gaming_installed():
            self.idle()
            return
        dialog = ConfirmRemove(self)
        if dialog.exec() != QDialog.Accepted:
            return
        self.wipe_data = dialog.wipe.isChecked()
        self.mode = "remove"
        self.set_steps(REMOVE_STEPS if self.wipe_data else REMOVE_STEPS[:1])
        self.mark_steps("remove")
        self.run_setup("--remove")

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
            elif arg == "remove":
                self.status.setText("Desinstalando…")
                self.detail.setText("Podés seguir usando la computadora.")
        elif kind == "pkg" and len(words) >= 4 and self.mode == "remove":
            n, total, pkg = int(words[1]), int(words[2]), words[3]
            self.bar.setRange(0, total)
            self.bar.setValue(n)
            self.status.setText(f"Desinstalando… {n * 100 // max(total, 1)} %")
            self.detail.setText(f"Quitando {pkg}")
        elif kind == "retry":
            self.status.setText("La conexión falló, reintentando…")
            self.detail.setText(f"Intento {arg} de 3. Revisá que el Wi-Fi o el cable estén conectados.")
            self.bar.setRange(0, 0)
        elif kind == "done":
            self.current = "done"
        elif kind == "error":
            self.current = "error-" + arg

    def delete_game_data(self) -> None:
        self.mark_steps("data")
        self.status.setText("Borrando los juegos descargados…")
        self.detail.setText("")
        self.bar.setRange(0, 0)
        home = Path.home()
        for rel in GAME_DATA:
            p = home / rel
            try:
                if p.is_symlink() or p.is_file():
                    p.unlink()
                elif p.is_dir():
                    shutil.rmtree(p, ignore_errors=True)
            except OSError:
                pass
        heroic_games = home / "Games"
        if heroic_games.is_dir() and not any(heroic_games.iterdir()):
            heroic_games.rmdir()   # only if it is now empty

    def finished(self, code: int, _status) -> None:
        self.proc.deleteLater()
        self.proc = None
        self.close_button.setEnabled(True)
        if code in (126, 127) and not self.current:
            self.bar.hide()
            self.idle()   # the password was cancelled: nothing happened
            return
        if self.current == "done" and code == 0:
            if self.mode == "remove":
                if self.wipe_data:
                    self.delete_game_data()
                self.bar.hide()
                self.mark_steps(done_all=True)
                self.status.setText(f"<span style='color:{OK_GREEN}'>El Modo juegos se desinstaló</span>")
                self.detail.setText("Steam, Heroic, Lutris y las herramientas de juego ya no están. Podés "
                                    "volver a instalarlo cuando quieras.")
                self.start_button.setObjectName("primary")
                self.start_button.setText("Instalar de nuevo")
                self.start_button.style().polish(self.start_button)
                self.buttons(self.start_button)
                return
            self.bar.hide()
            self.mark_steps(done_all=True)
            self.status.setText(f"<span style='color:{OK_GREEN}'>¡Listo para jugar!</span>")
            self.detail.setText("Reiniciá la computadora para que todo quede activo. Después abrí Steam, "
                                "iniciá sesión y jugá. Los juegos de Windows funcionan con Proton.")
            self.buttons(self.reboot_button, self.steam_button)
            return
        self.bar.hide()
        self.status.setText(f"<span style='color:{BAD_RED}'>No se pudo terminar</span>")
        if self.current == "error-net":
            self.detail.setText("La conexión a internet no responde bien. Revisá el Wi-Fi o el cable y "
                                "probá de nuevo. Si sigue igual, abrí «¿Algo no anda?» y tocá "
                                "«Arreglar todo».")
        elif self.current == "error-notinstalled":
            self.idle()
            return
        else:
            what = "la desinstalación" if self.mode == "remove" else "la instalación"
            self.detail.setText(f"Algo falló durante {what}. Probá de nuevo; si vuelve a pasar, "
                                "tocá «Ver detalles» y mandale eso al soporte técnico NANDI.")
        if self.mode == "remove":
            self.remove_button.setText("Probar de nuevo")
            self.buttons(self.remove_button)
        else:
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
    if "--remove" in sys.argv:
        QTimer.singleShot(0, w.ask_remove)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
