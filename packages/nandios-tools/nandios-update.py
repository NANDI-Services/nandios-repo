#!/usr/bin/env python3
"""NandiOS Update: Windows Update for NandiOS.

Updates install by themselves (nandios-update.timer, when the PC is plugged
in), with a snapshot before each one (snap-pac). This window shows the state,
lets the user update now, restart, or go back to before an update with one
click (snapper undochange). Root work goes through nandios-update-helper
(polkit: no password for the active user). See docs/20-nandios-update.md.
"""
import os
import sys
import threading
import time

sys.path.insert(0, "/usr/lib/nandios")
from nandiui import (  # noqa: E402
    BAD_RED, GOLD, OK_GREEN, STEEL, WARN_AMBER, button, card, dot, header, label, make_app, run,
    scrollable,
)
from PySide6.QtCore import QObject, QProcess, Qt, Signal  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QCheckBox, QHBoxLayout, QMessageBox, QPlainTextEdit, QVBoxLayout, QWidget,
)

APP_ID = "nandios-update"
HELPER = "/usr/lib/nandios/nandios-update-helper"
STATE = "/var/lib/nandios-update/state"
MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def read_state() -> dict:
    try:
        with open(STATE, encoding="utf-8") as f:
            return dict(line.rstrip("\n").split("=", 1) for line in f if "=" in line)
    except OSError:
        return {}


def when(epoch: str) -> str:
    try:
        t = time.localtime(int(epoch))
    except (TypeError, ValueError):
        return ""
    return f"{t.tm_mday} {MONTHS[t.tm_mon - 1]} {t.tm_hour:02d}:{t.tm_min:02d}"


class CheckFailed(Exception):
    """The search itself failed (no internet, a mirror down): never "al día"."""


def pending_updates() -> list[str]:
    """Pacman (checkupdates: a temporary database, safe as a normal user) and Flathub.

    checkupdates exits 0 with updates, 2 with none, anything else on error.
    Treating an error as "none" once showed "Tu PC está al día" on every PC
    (fakeroot was missing, so checkupdates always failed)."""
    found = []
    code, out = run(["checkupdates"], timeout=120)
    if code == 0:
        found += [line.split()[0] for line in out.splitlines() if " -> " in line]
    elif code != 2:
        raise CheckFailed(out.strip().splitlines()[-1] if out.strip() else "")
    code, out = run(["flatpak", "remote-ls", "--updates", "--columns=name"], timeout=120)
    if code == 0:
        found += [f"{line.strip()} (Flathub)" for line in out.splitlines() if line.strip()]
    return found


def update_pairs() -> list[tuple[str, str, str, str]]:
    """(pre, post, date, description) of the pacman snapshots, newest first."""
    code, out = run(["snapper", "-c", "root", "--csvout", "list", "--columns",
                     "number,type,pre-number,date,description"], timeout=20)
    if code != 0:
        return []
    rows = [line.split(",", 4) for line in out.splitlines()[1:]]
    desc = {r[0]: r[4] for r in rows if len(r) == 5 and r[1] == "pre"}
    pairs = [(r[2], r[0], r[3], desc.get(r[2], "")) for r in rows if len(r) == 5 and r[1] == "post"]
    return list(reversed(pairs))[:5]


def auto_enabled() -> bool:
    code, _ = run(["systemctl", "is-enabled", "--quiet", "nandios-update.timer"])
    return code == 0 and not os.path.exists("/var/lib/nandios-update/disabled")


class Checker(QObject):
    done = Signal(object)   # list of updates, or a CheckFailed

    def start(self) -> None:
        def body() -> None:
            try:
                self.done.emit(pending_updates())
            except CheckFailed as e:
                self.done.emit(e)
        threading.Thread(target=body, daemon=True).start()


class UpdateWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("NandiOS Update")
        self.setWindowIcon(QIcon.fromTheme("system-software-update"))
        self.resize(900, 680)
        self.pending: list[str] | None = None
        self.check_failed = False
        self.proc: QProcess | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 20)
        root.setSpacing(14)
        root.addLayout(header("NandiOS Update",
                              "Tu sistema se mantiene al día solo, como Windows Update.",
                              "system-software-update"))

        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(0, 8, 12, 8)
        lay.setSpacing(16)

        # ---- status
        hero, h = card("hero")
        h.setContentsMargins(26, 22, 26, 22)
        self.status = label("", "big")
        self.detail = label("", css_class="muted")
        h.addWidget(self.status)
        h.addWidget(self.detail)
        h.addSpacing(6)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.update_now = button("Actualizar ahora", self.apply, "primary")
        self.check_now = button("Buscar actualizaciones", self.check)
        self.reboot_now = button("Reiniciar ahora", self.reboot, "primary")
        for b in (self.reboot_now, self.update_now, self.check_now):
            row.addWidget(b)
        row.addStretch(1)
        h.addLayout(row)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(180)
        self.log.hide()
        h.addWidget(self.log)
        lay.addWidget(hero)

        # ---- pending
        pend, p = card()
        p.addWidget(label("Actualizaciones disponibles", "cardTitle"))
        self.pending_label = label("Buscando…", css_class="muted")
        p.addWidget(self.pending_label)
        lay.addWidget(pend)

        # ---- go back
        back, b = card()
        b.addWidget(label("Volver atrás", "cardTitle"))
        b.addWidget(label(
            "Antes de cada actualización se guarda una instantánea del sistema. Si después de "
            "actualizar algo dejó de funcionar, deshacé esa actualización acá. Tus archivos "
            "personales no se tocan.", css_class="muted"))
        self.back_rows = QVBoxLayout()
        self.back_rows.setSpacing(6)
        b.addLayout(self.back_rows)
        lay.addWidget(back)
        lay.addStretch(1)
        root.addWidget(scrollable(inner), 1)

        footer = QHBoxLayout()
        self.auto = QCheckBox("Instalar las actualizaciones automáticamente (recomendado)")
        self.auto.setChecked(auto_enabled())
        self.auto.toggled.connect(self.toggle_auto)
        footer.addWidget(self.auto)
        footer.addStretch(1)
        footer.addWidget(button("Cerrar", self.close))
        root.addLayout(footer)

        self.checker = Checker()
        self.checker.done.connect(self.checked)
        self.refresh()
        self.fill_back()
        self.check()

    # ---------------------------------------------------------- state
    def refresh(self) -> None:
        st = read_state()
        busy = self.proc is not None
        reboot = st.get("reboot_needed") == "1"
        result = st.get("result", "")
        last = when(st.get("last_run", ""))
        if busy:
            text, color = "Actualizando…", GOLD
        elif reboot:
            text, color = "Reiniciá para terminar de actualizar", WARN_AMBER
        elif result == "error":
            text, color = "La última actualización no se pudo completar", BAD_RED
        elif result == "paused":
            text, color = "Actualizaciones en pausa", WARN_AMBER
        elif self.check_failed:
            text, color = "No se pudo buscar actualizaciones", WARN_AMBER
        elif self.pending:
            n = len(self.pending)
            text, color = f"Hay {n} actualización{'es' if n != 1 else ''} disponible{'s' if n != 1 else ''}", GOLD
        elif self.pending is None:
            text, color = "Buscando actualizaciones…", STEEL
        else:
            text, color = "Tu PC está al día", OK_GREEN
        self.status.setText(f"{dot(color)} {text}")
        details = []
        if st.get("message") and (result in ("error", "paused", "reverted") or reboot):
            details.append(st["message"])
        if last:
            details.append(f"Última actualización automática: {last}.")
        details.append("Se instalan solas cuando la computadora está enchufada; antes se guarda "
                       "una instantánea para poder volver atrás.")
        self.detail.setText(" ".join(details))
        self.reboot_now.setVisible(reboot and not busy)
        self.update_now.setEnabled(not busy)
        self.check_now.setEnabled(not busy)

    def fill_back(self) -> None:
        while self.back_rows.count():
            item = self.back_rows.takeAt(0)
            if item.layout():
                while item.layout().count():
                    w = item.layout().takeAt(0).widget()
                    if w:
                        w.deleteLater()
        pairs = update_pairs()
        if not pairs:
            self.back_rows.addLayout(self._row(label("Todavía no hay actualizaciones para deshacer.",
                                                     css_class="muted"), None))
            return
        for i, (pre, post, date, desc) in enumerate(pairs):
            text = f"<b>{date[:16]}</b>" + (f" · <span style='color:{STEEL}'>{desc[:70]}</span>" if desc else "")
            undo = button("Deshacer", lambda _=False, a=pre, z=post, d=date: self.undo(a, z, d),
                          "primary" if i == 0 else "")
            undo.setEnabled(self.proc is None)
            self.back_rows.addLayout(self._row(label(text), undo))

    @staticmethod
    def _row(text_widget, action) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addWidget(text_widget, 1)
        if action:
            row.addWidget(action)
        return row

    # ---------------------------------------------------------- check
    def check(self) -> None:
        self.pending = None
        self.check_failed = False
        self.pending_label.setText("Buscando…")
        self.refresh()
        self.checker.start()

    def checked(self, found) -> None:
        if isinstance(found, CheckFailed):
            self.check_failed = True
            self.pending = []
            self.pending_label.setText(
                "No me pude conectar con los servidores de actualización. Revisá que haya internet "
                "y tocá «Buscar actualizaciones». «Actualizar ahora» también busca e instala.")
            self.refresh()
            return
        self.pending = found
        if found:
            shown = ", ".join(found[:30]) + (f" y {len(found) - 30} más" if len(found) > 30 else "")
            self.pending_label.setText(shown)
        else:
            self.pending_label.setText("No hay actualizaciones pendientes.")
        self.refresh()

    # ---------------------------------------------------------- actions
    def run_helper(self, *args: str) -> None:
        self.log.clear()
        self.log.show()
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyRead.connect(self._read)
        self.proc.finished.connect(self._finished)
        self.proc.start("pkexec", [HELPER, *args])
        self.refresh()

    def _read(self) -> None:
        text = bytes(self.proc.readAll()).decode(errors="replace")
        self.log.appendPlainText(text.rstrip("\n"))

    def _finished(self, code: int, _status) -> None:
        self.proc.deleteLater()
        self.proc = None
        if code in (126, 127):
            self.log.appendPlainText("Cancelado.")
        self.fill_back()
        self.check()

    def apply(self) -> None:
        self.run_helper("apply")

    def undo(self, pre: str, post: str, date: str) -> None:
        if QMessageBox.question(
                self, "Volver atrás",
                f"Se va a deshacer la actualización del {date[:16]}: los programas vuelven a la "
                "versión anterior. Tus archivos no se tocan. Después hay que reiniciar.\n\n¿Seguimos?"
        ) == QMessageBox.Yes:
            self.run_helper("undo", pre, post)

    def toggle_auto(self, on: bool) -> None:
        QProcess.startDetached("pkexec", [HELPER, "autoupdates", "on" if on else "off"])

    def reboot(self) -> None:
        # Plasma's own restart dialog (asks to save open work); systemd as a fallback
        if not QProcess.startDetached("qdbus6", ["org.kde.LogoutPrompt", "/LogoutPrompt", "promptReboot"]):
            QProcess.startDetached("systemctl", ["reboot"])


def main() -> int:
    app = make_app(APP_ID, sys.argv)
    w = UpdateWindow()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
