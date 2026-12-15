#!/usr/bin/env python3
"""Restablecer esta PC, like Windows' "Reset this PC".

Two choices, what will happen in plain words (the programs that go away, by
name), a confirmation (typing BORRAR to remove everything), then the PC
restarts and nandios-reset does the work before the desktop starts, with
messages on the boot screen. See docs/26-restablecer.md.
"""
import subprocess
import sys

sys.path.insert(0, "/usr/lib/nandios")
from nandiui import BAD_RED, GOLD, NAVY_BORDER, OK_GREEN, STEEL, button, card, header, label, make_app, scrollable  # noqa: E402
from PySide6.QtCore import QObject, QProcess, Qt, Signal  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QCheckBox, QFrame, QHBoxLayout, QLineEdit, QMessageBox, QStackedWidget, QVBoxLayout, QWidget,
)

APP_ID = "nandios-restablecer"
RESET = "/usr/lib/nandios/nandios-reset"
STYLE = f"""
QFrame#choice {{ background: #1A2B3C; border: 1px solid {NAVY_BORDER}; border-radius: 12px; }}
QFrame#choice:hover {{ border-color: {GOLD}; }}
QPushButton#danger {{ background: {BAD_RED}; color: #FFFFFF; border: 1px solid {BAD_RED}; font-weight: 600; }}
QPushButton#danger:disabled {{ background: #1E3347; color: {STEEL}; border-color: {NAVY_BORDER}; }}
QLineEdit {{ background: #0F1A25; border: 1px solid {NAVY_BORDER}; border-radius: 6px; padding: 8px; font-size: 16px; }}
"""


def plan() -> list[tuple[str, str]]:
    """(kind, name) of what goes away; kind = programa | app de la Tienda."""
    r = subprocess.run([RESET, "plan"], capture_output=True, text=True, timeout=120)
    items = []
    for line in r.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            kind, ident = parts[0], parts[1]
            name = parts[2] if len(parts) > 2 and parts[2] else ident
            items.append(("app de la Tienda" if kind == "flatpak" else "programa", name))
    return sorted(set(items), key=lambda x: x[1].lower())


class Planner(QObject):
    done = Signal(object)

    def start(self) -> None:
        import threading
        threading.Thread(target=lambda: self.done.emit(plan()), daemon=True).start()


class Choice(QFrame):
    def __init__(self, icon: str, title: str, text: str, on_click) -> None:
        super().__init__()
        self.setObjectName("choice")
        self.setCursor(Qt.PointingHandCursor)
        self.on_click = on_click
        lay = QHBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(16)
        ico = label("")
        ico.setPixmap(QIcon.fromTheme(icon, QIcon.fromTheme("edit-undo")).pixmap(48, 48))
        lay.addWidget(ico, alignment=Qt.AlignTop)
        texts = QVBoxLayout()
        texts.addWidget(label(title, "cardTitle"))
        texts.addWidget(label(text, css_class="muted"))
        lay.addLayout(texts, 1)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.on_click()


class ResetWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Restablecer esta PC")
        self.setWindowIcon(QIcon.fromTheme("edit-undo"))
        self.setStyleSheet(STYLE)
        self.resize(860, 640)
        self.mode = ""
        self.items: list | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 20)
        root.setSpacing(14)
        root.addLayout(header("Restablecer esta PC",
                              "Si la PC anda mal y nada lo arregló, la dejamos como recién instalada.",
                              "edit-undo"))
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.stack.addWidget(self.page_choose())
        self.stack.addWidget(self.page_confirm())

        footer = QHBoxLayout()
        self.back_button = button("Volver", lambda: self.stack.setCurrentIndex(0))
        self.back_button.hide()
        footer.addWidget(self.back_button)
        footer.addStretch(1)
        footer.addWidget(button("Cancelar", self.close))
        root.addLayout(footer)

        self.planner = Planner()
        self.planner.done.connect(self.planned)
        self.planner.start()

    # ------------------------------------------------------------ pages
    def page_choose(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(14)
        lay.addWidget(label("Elegí una opción:", "cardTitle"))
        lay.addWidget(Choice("folder-documents", "Conservar mis archivos",
                             "Quita los programas que instalaste después, repara el sistema y lo deja como vino. "
                             "Tus documentos, fotos, descargas y todo lo de tu carpeta quedan como están.",
                             lambda: self.choose("keep")))
        lay.addWidget(Choice("edit-delete", "Quitar todo",
                             "Lo mismo, y además deja vacía tu carpeta personal. Las carpetas de otras cuentas "
                             "de esta PC no se tocan. Tu usuario y tu contraseña se mantienen.",
                             lambda: self.choose("all")))
        lay.addWidget(label(
            "Antes de empezar se guarda una instantánea del sistema. Si algo sale mal, se puede volver atrás "
            "desde NandiOS Update (lo que se borra de tu carpeta con «Quitar todo» no se recupera).",
            css_class="muted"))
        lay.addStretch(1)
        return page

    def page_confirm(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(12)
        self.confirm_title = label("", "big")
        lay.addWidget(self.confirm_title)
        box, b = card()
        b.addWidget(label("Esto es lo que va a pasar", "cardTitle"))
        self.what = label("", css_class="muted")
        b.addWidget(self.what)
        self.programs = label("Calculando qué programas se quitan…", css_class="muted")
        b.addWidget(self.programs)
        b.addStretch(1)
        lay.addWidget(scrollable(box), 1)
        self.desktop_box = QCheckBox("Volver también el escritorio a como venía (fondo, barra de tareas, íconos, "
                                     "menú). Se guarda una copia de cómo estaba.")
        self.desktop_box.setChecked(True)
        lay.addWidget(self.desktop_box)
        self.erase_hint = label(f"<span style='color:{BAD_RED}'><b>Se borra TODO lo de tu carpeta personal: "
                                "documentos, fotos, descargas, escritorio.</b></span> Si hay otras cuentas en la PC, "
                                "sus archivos quedan: antes de venderla o regalarla, borralas desde "
                                "Configuración → Usuarios. Si querés guardar algo, hacé primero una copia de seguridad. Para confirmar, escribí <b>BORRAR</b>:")
        lay.addWidget(self.erase_hint)
        self.erase_edit = QLineEdit()
        self.erase_edit.setPlaceholderText("BORRAR")
        self.erase_edit.textChanged.connect(self.update_go)
        lay.addWidget(self.erase_edit)
        row = QHBoxLayout()
        self.backup_button = button("Hacer una copia de seguridad antes",
                                    lambda: QProcess.startDetached("nandios-backup", []))
        row.addWidget(self.backup_button)
        row.addStretch(1)
        self.go = button("Restablecer", self.reset, "danger")
        row.addWidget(self.go)
        lay.addLayout(row)
        return page

    # ----------------------------------------------------------- flow
    def choose(self, mode: str) -> None:
        self.mode = mode
        everything = mode == "all"
        self.confirm_title.setText("Quitar todo" if everything else "Conservar mis archivos")
        self.what.setText(
            "<ul>"
            "<li>La PC se reinicia y se restablece antes de que aparezca el escritorio. Tarda unos minutos: "
            "<b>no la apagues</b>.</li>"
            "<li>Los programas que vinieron con NandiOS quedan, en su versión actual. Si falta alguno, se "
            "vuelve a instalar (con internet).</li>"
            "<li>Los archivos del sistema dañados o modificados se reparan.</li>"
            + ("<li><b>Tu carpeta personal queda vacía.</b></li>" if everything else
               "<li>Tus archivos personales <b>no se tocan</b>.</li>")
            + "<li>Tu usuario, tu contraseña y las redes Wi-Fi guardadas se mantienen.</li></ul>")
        self.desktop_box.setVisible(not everything)
        self.erase_hint.setVisible(everything)
        self.erase_edit.setVisible(everything)
        self.erase_edit.clear()
        self.backup_button.setVisible(everything)
        self.back_button.show()
        self.stack.setCurrentIndex(1)
        self.show_plan()
        self.update_go()

    def planned(self, items: list) -> None:
        self.items = items
        self.show_plan()

    def show_plan(self) -> None:
        if self.items is None:
            return
        if not self.items:
            self.programs.setText(f"<span style='color:{OK_GREEN}'>No instalaste programas aparte: no se quita "
                                  "ninguno.</span>")
            return
        names = "".join(f"<li>{name} <span style='color:{STEEL}'>({kind})</span></li>" for kind, name in self.items)
        self.programs.setText(f"<b>Se quitan {len(self.items)} programa{'s' if len(self.items) != 1 else ''} que "
                              f"instalaste después:</b><ul>{names}</ul>Los podés volver a instalar desde la Tienda.")

    def update_go(self) -> None:
        self.go.setEnabled(self.mode != "all" or self.erase_edit.text().strip().upper() == "BORRAR")

    def reset(self) -> None:
        mode = self.mode
        if mode == "keep" and self.desktop_box.isChecked():
            mode = "keep-desktop"
        if QMessageBox.question(
                self, "Restablecer esta PC",
                "La PC se va a reiniciar ahora y se restablece antes de mostrar el escritorio. Guardá lo que "
                "tengas abierto.\n\nTarda unos minutos: no la apagues. ¿Seguimos?") != QMessageBox.Yes:
            return
        r = subprocess.run(["pkexec", RESET, "schedule", mode], capture_output=True, text=True)
        if r.returncode != 0:
            if r.returncode not in (126, 127):
                QMessageBox.warning(self, "Restablecer esta PC",
                                    "No se pudo preparar el restablecimiento. Pedí asistencia técnica.\n\n"
                                    + (r.stdout + r.stderr).strip()[-300:])
            return
        if not QProcess.startDetached("qdbus6", ["org.kde.Shutdown", "/Shutdown", "logoutAndReboot"]):
            QProcess.startDetached("systemctl", ["reboot"])


def main() -> int:
    app = make_app(APP_ID, sys.argv)
    w = ResetWindow()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
