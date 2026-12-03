#!/usr/bin/env python3
"""Probar cámara y micrófono: before a Meet, Zoom, Teams or WhatsApp call.

Half of the calls to support are "no me ven" or "no me escuchan". One window
shows the camera, a bar that moves with the voice, records five seconds to
hear yourself back, and plays a test sound; each with what to do, in plain
words, when it does not work. See docs/25-avisos-y-camara.md.
"""
import os
import shutil
import struct
import sys

sys.path.insert(0, "/usr/lib/nandios")
from nandiui import BAD_RED, GOLD, NAVY_BORDER, OK_GREEN, STEEL, button, card, header, label, make_app  # noqa: E402
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QProcess, Qt, QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtMultimedia import (  # noqa: E402
    QAudioFormat, QAudioOutput, QAudioSink, QAudioSource, QCamera, QMediaCaptureSession, QMediaDevices,
    QMediaPlayer,
)
from PySide6.QtMultimediaWidgets import QVideoWidget  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QComboBox, QGridLayout, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget,
)

APP_ID = "nandios-camara"
TEST_SOUNDS = ["/usr/share/sounds/freedesktop/stereo/complete.oga",
               "/usr/share/sounds/freedesktop/stereo/bell.oga",
               "/usr/share/sounds/ocean/stereo/completion-success.oga"]
RECORD_SECONDS = 5
BAR_STYLE = f"""
QProgressBar {{ background: #0F1A25; border: 1px solid {NAVY_BORDER}; border-radius: 6px; height: 16px; }}
QProgressBar::chunk {{ background: {OK_GREEN}; border-radius: 5px; }}
"""
COMBO_STYLE = f"QComboBox {{ background: #1E3347; border: 1px solid {NAVY_BORDER}; border-radius: 6px; padding: 6px 10px; }}"


def colored(text: str, color: str) -> str:
    return f"<span style='color:{color}'>{text}</span>"


class CameraMicWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Probar cámara y micrófono")
        self.setWindowIcon(QIcon.fromTheme("camera-web"))
        self.setStyleSheet(COMBO_STYLE)
        self.resize(1000, 660)
        self.devices = QMediaDevices(self)
        self.camera: QCamera | None = None
        self.session = QMediaCaptureSession(self)
        self.source: QAudioSource | None = None
        self.level_io = None
        self.recording = QByteArray()
        self.record_buffer: QBuffer | None = None
        self.sink: QAudioSink | None = None
        self.loudest = 0.0
        self.player = QMediaPlayer(self)
        self.audio_out = QAudioOutput(self)
        self.player.setAudioOutput(self.audio_out)

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 20)
        root.setSpacing(14)
        root.addLayout(header("Probar cámara y micrófono",
                              "Antes de una videollamada (Meet, Zoom, Teams, WhatsApp): fijate que te vean y te escuchen.",
                              "camera-web"))
        grid = QGridLayout()
        grid.setSpacing(14)

        # ---- camera
        cam, c = card()
        c.addWidget(label("Cámara", "cardTitle"))
        self.cam_combo = QComboBox()
        self.cam_combo.currentIndexChanged.connect(self.start_camera)
        c.addWidget(self.cam_combo)
        self.video = QVideoWidget()
        self.video.setMinimumSize(420, 236)
        self.video.setStyleSheet("background: #0F1A25; border-radius: 8px;")
        self.session.setVideoOutput(self.video)
        c.addWidget(self.video, 1)
        self.cam_status = label("", css_class="muted")
        c.addWidget(self.cam_status)
        grid.addWidget(cam, 0, 0, 2, 1)

        # ---- microphone
        mic, m = card()
        m.addWidget(label("Micrófono", "cardTitle"))
        self.mic_combo = QComboBox()
        self.mic_combo.currentIndexChanged.connect(self.start_mic)
        m.addWidget(self.mic_combo)
        self.mic_hint = label("Hablá en voz normal: la barra se tiene que mover.", css_class="muted")
        m.addWidget(self.mic_hint)
        self.level = QProgressBar()
        self.level.setRange(0, 100)
        self.level.setTextVisible(False)
        self.level.setStyleSheet(BAR_STYLE)
        m.addWidget(self.level)
        self.mic_status = label("", css_class="muted")
        m.addWidget(self.mic_status)
        row = QHBoxLayout()
        self.rec_button = button(f"Grabar {RECORD_SECONDS} segundos y escucharme", self.record)
        row.addWidget(self.rec_button)
        self.mic_default = button("Usar siempre este", self.default_mic)
        row.addWidget(self.mic_default)
        row.addStretch(1)
        m.addLayout(row)
        grid.addWidget(mic, 0, 1)

        # ---- speakers
        spk, s = card()
        s.addWidget(label("Parlantes o auriculares", "cardTitle"))
        self.out_combo = QComboBox()
        self.out_combo.currentIndexChanged.connect(self.pick_output)
        s.addWidget(self.out_combo)
        self.out_status = label("Tocá el botón: tenés que escuchar un sonido.", css_class="muted")
        s.addWidget(self.out_status)
        row2 = QHBoxLayout()
        self.play_button = button("Reproducir un sonido de prueba", self.play_test, "primary")
        row2.addWidget(self.play_button)
        self.out_default = button("Usar siempre este", self.default_output)
        row2.addWidget(self.out_default)
        row2.addStretch(1)
        s.addLayout(row2)
        grid.addWidget(spk, 1, 1)
        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)
        root.addLayout(grid, 1)

        footer = QHBoxLayout()
        footer.addWidget(label("¿Sigue sin andar? Abrí «¿Algo no anda?» en la Bienvenida o pedí asistencia a NANDI.",
                               css_class="muted"), 1)
        footer.addWidget(button("Configuración de sonido",
                                lambda: QProcess.startDetached("systemsettings", ["kcm_pulseaudio"])))
        footer.addWidget(button("Cerrar", self.close))
        root.addLayout(footer)

        self.devices.videoInputsChanged.connect(self.fill_cameras)
        self.devices.audioInputsChanged.connect(self.fill_mics)
        self.devices.audioOutputsChanged.connect(self.fill_outputs)
        self.fill_cameras()
        self.fill_mics()
        self.fill_outputs()
        self.quiet_timer = QTimer(self)
        self.quiet_timer.timeout.connect(self.check_quiet)
        self.quiet_timer.start(6000)

    # ------------------------------------------------------------ camera
    def fill_cameras(self) -> None:
        self.cam_combo.blockSignals(True)
        self.cam_combo.clear()
        cams = QMediaDevices.videoInputs()
        for d in cams:
            self.cam_combo.addItem(d.description(), d)
        default = QMediaDevices.defaultVideoInput()
        for i, d in enumerate(cams):
            if d.id() == default.id():
                self.cam_combo.setCurrentIndex(i)
        self.cam_combo.blockSignals(False)
        self.cam_combo.setVisible(bool(cams))
        self.video.setVisible(bool(cams))
        if not cams:
            self.stop_camera()
            self.cam_status.setText(
                colored("No encontramos ninguna cámara.", BAD_RED) + "<br>"
                "• Si es una cámara USB, enchufala (y esperá unos segundos).<br>"
                "• En notebooks, fijate que no tenga una tapita corrida sobre la cámara o una tecla "
                "para apagarla (suele tener el dibujo de una cámara, muchas veces en F6, F8 o F10).")
            return
        self.start_camera()

    def stop_camera(self) -> None:
        if self.camera:
            self.camera.stop()
            self.camera.deleteLater()
            self.camera = None

    def start_camera(self) -> None:
        self.stop_camera()
        device = self.cam_combo.currentData()
        if device is None:
            return
        self.camera = QCamera(device, self)
        self.camera.errorOccurred.connect(self.camera_error)
        self.camera.activeChanged.connect(self.camera_active)
        self.session.setCamera(self.camera)
        self.cam_status.setText("Encendiendo la cámara…")
        self.camera.start()

    def camera_active(self, active: bool) -> None:
        if active:
            self.cam_status.setText(colored("✔ La cámara funciona.", OK_GREEN) + " Si la imagen se ve negra, "
                                    "fijate que no esté tapada.")

    def camera_error(self, _error, text: str) -> None:
        self.cam_status.setText(
            colored("La cámara no se pudo encender.", BAD_RED) + "<br>"
            "• Si tenés abierto Zoom, Meet, Teams u otro programa de videollamadas, cerralo: la cámara "
            "la puede usar un solo programa a la vez.<br>"
            "• Desenchufala y volvela a enchufar (si es USB).<br>"
            f"<span style='color:{STEEL}'>Detalle: {text}</span>")

    # -------------------------------------------------------- microphone
    def fill_mics(self) -> None:
        self.mic_combo.blockSignals(True)
        self.mic_combo.clear()
        mics = QMediaDevices.audioInputs()
        for d in mics:
            self.mic_combo.addItem(d.description(), d)
        default = QMediaDevices.defaultAudioInput()
        for i, d in enumerate(mics):
            if d.id() == default.id():
                self.mic_combo.setCurrentIndex(i)
        self.mic_combo.blockSignals(False)
        for w in (self.mic_combo, self.rec_button, self.mic_default, self.level, self.mic_hint):
            w.setVisible(bool(mics))
        if not mics:
            self.stop_mic()
            self.mic_status.setText(colored("No encontramos ningún micrófono.", BAD_RED) + " Si usás auriculares "
                                    "con micrófono, enchufalos. En notebooks el micrófono viene incorporado: "
                                    "abrí «¿Algo no anda?» para revisar el sonido.")
            return
        self.start_mic()

    def audio_format(self, device) -> QAudioFormat:
        fmt = QAudioFormat()
        fmt.setSampleRate(16000)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.Int16)
        return fmt if device.isFormatSupported(fmt) else device.preferredFormat()

    def stop_mic(self) -> None:
        if self.source:
            self.source.stop()
            self.source.deleteLater()
            self.source = None
        self.level.setValue(0)

    def start_mic(self) -> None:
        self.stop_mic()
        device = self.mic_combo.currentData()
        if device is None:
            return
        self.format = self.audio_format(device)
        self.source = QAudioSource(device, self.format, self)
        self.level_io = self.source.start()
        self.level_io.readyRead.connect(self.read_level)
        self.loudest = 0.0
        self.mic_status.setText("Escuchando…")

    def read_level(self) -> None:
        data = bytes(self.level_io.readAll())
        if self.record_buffer is not None:
            self.recording.append(data)
        if self.format.sampleFormat() != QAudioFormat.Int16 or len(data) < 2:
            return
        samples = struct.unpack(f"<{len(data) // 2}h", data[: len(data) // 2 * 2])
        peak = max(abs(s) for s in samples) / 32768
        self.loudest = max(self.loudest, peak)
        self.level.setValue(min(100, int(peak * 140)))
        if peak > 0.08:
            self.mic_status.setText(colored("✔ El micrófono te escucha.", OK_GREEN))

    def check_quiet(self) -> None:
        if self.source and self.loudest < 0.02 and self.record_buffer is None:
            self.mic_status.setText(
                colored("La barra no se mueve.", GOLD) + " Hablá más cerca. Si sigue igual: fijate que el "
                "micrófono no esté silenciado (tecla con un micrófono tachado), o elegí otro de la lista.")
        self.loudest = 0.0

    def record(self) -> None:
        if not self.source:
            return
        self.recording = QByteArray()
        self.record_buffer = QBuffer()
        self.rec_button.setEnabled(False)
        self.rec_button.setText(f"Grabando… hablá ({RECORD_SECONDS} s)")
        QTimer.singleShot(RECORD_SECONDS * 1000, self.play_recording)

    def play_recording(self) -> None:
        self.record_buffer = None
        self.rec_button.setText("Reproduciendo lo que grabaste…")
        out = self.out_combo.currentData() or QMediaDevices.defaultAudioOutput()
        self.sink = QAudioSink(out, self.format, self)
        self.playback = QBuffer(self)
        self.playback.setData(self.recording)
        self.playback.open(QIODevice.ReadOnly)
        self.sink.stateChanged.connect(self.playback_state)
        self.sink.start(self.playback)

    def playback_state(self, state) -> None:
        from PySide6.QtMultimedia import QtAudio
        if state == QtAudio.State.IdleState:
            self.sink.stop()
            self.rec_button.setEnabled(True)
            self.rec_button.setText(f"Grabar {RECORD_SECONDS} segundos y escucharme")
            self.mic_status.setText("¿Te escuchaste bien? Así te escuchan los demás en la llamada.")

    def default_mic(self) -> None:
        device = self.mic_combo.currentData()
        if device and shutil.which("pactl"):
            QProcess.startDetached("pactl", ["set-default-source", bytes(device.id()).decode()])
            self.mic_status.setText(colored("✔ Listo: las videollamadas van a usar este micrófono.", OK_GREEN))

    # ---------------------------------------------------------- speakers
    def fill_outputs(self) -> None:
        self.out_combo.blockSignals(True)
        self.out_combo.clear()
        outs = QMediaDevices.audioOutputs()
        for d in outs:
            self.out_combo.addItem(d.description(), d)
        default = QMediaDevices.defaultAudioOutput()
        for i, d in enumerate(outs):
            if d.id() == default.id():
                self.out_combo.setCurrentIndex(i)
        self.out_combo.blockSignals(False)
        for w in (self.out_combo, self.out_default, self.play_button):
            w.setVisible(bool(outs))
        if not outs:
            self.out_status.setText(colored("No encontramos parlantes ni auriculares.", BAD_RED) +
                                    " Abrí «¿Algo no anda?» para revisar el sonido.")
        self.pick_output()

    def pick_output(self) -> None:
        device = self.out_combo.currentData()
        if device is not None:
            self.audio_out.setDevice(device)

    def play_test(self) -> None:
        sound = next((p for p in TEST_SOUNDS if os.path.exists(p)), None)
        if not sound:
            return
        self.audio_out.setVolume(1.0)
        self.player.setSource(QUrl.fromLocalFile(sound))
        self.player.play()
        self.out_status.setText("¿Lo escuchaste? Si no: subí el volumen (abajo a la derecha, el parlante), "
                                "fijate que no esté en silencio, o elegí otra salida de la lista. Si usás un "
                                "monitor con parlantes por HDMI, puede ser esa.")

    def default_output(self) -> None:
        device = self.out_combo.currentData()
        if device and shutil.which("pactl"):
            QProcess.startDetached("pactl", ["set-default-sink", bytes(device.id()).decode()])
            self.out_status.setText(colored("✔ Listo: el sonido va a salir siempre por acá.", OK_GREEN))

    def closeEvent(self, event) -> None:
        self.stop_camera()
        self.stop_mic()
        super().closeEvent(event)


def main() -> int:
    app = make_app(APP_ID, sys.argv)
    w = CameraMicWindow()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
