"""Bounded Qt microphone recording. No temporary audio files or automatic uploads."""

import io
import wave

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtMultimedia import QAudioFormat, QAudioSource, QMediaDevices, QtAudio


def wav_bytes(pcm, rate, channels):
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(pcm)
    return output.getvalue()


class Microphone(QObject):
    changed = Signal(bool)
    failed = Signal(str)
    completed = Signal(bytes)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.source = None
        self.io = None
        self.pcm = bytearray()
        self.device_id = None
        self.format = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.finish)
        self.devices = QMediaDevices(self)
        self.devices.audioInputsChanged.connect(self.devices_changed)

    @property
    def active(self):
        return self.source is not None

    def start(self, device_id=""):
        self.cancel()
        devices = QMediaDevices.audioInputs()
        device = next((d for d in devices if bytes(d.id()).hex() == device_id), None)
        if device_id and device is None:
            raise RuntimeError("Selected microphone is unavailable. Choose another in Settings.")
        if device is None:
            device = QMediaDevices.defaultAudioInput()
        if device.isNull():
            raise RuntimeError("No microphone found. Connect one or type your question.")
        fmt = QAudioFormat()
        fmt.setSampleRate(16000)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        if not device.isFormatSupported(fmt):
            # API accepts valid WAV at native rates; do not relabel unconverted samples.
            fmt = device.preferredFormat()
            fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
            if not device.isFormatSupported(fmt) or fmt.channelCount() > 2:
                raise RuntimeError("This microphone format is unsupported. Try a different device.")
        self.format = fmt
        self.device_id = bytes(device.id())
        self.source = QAudioSource(device, fmt, self)
        source = self.source
        # Query the enum directly: older signal metadata still names QAudio::State.
        source.stateChanged.connect(lambda: self.state_changed(source.state()))
        self.io = source.start()
        if self.source is None or self.io is None or source.error() != QtAudio.Error.NoError:
            self.cancel()
            raise RuntimeError("Microphone could not start. Check sound settings or type instead.")
        self.io.readyRead.connect(self.read)
        self.changed.emit(True)
        self.timer.start(30000)

    def read(self):
        if self.io is None:
            return
        data = bytes(self.io.readAll())
        limit = min(10_000_000, self.format.sampleRate() * self.format.channelCount() * 2 * 30)
        remaining = limit - len(self.pcm)
        self.pcm.extend(data[: max(0, remaining)])
        if len(self.pcm) >= limit:
            QTimer.singleShot(0, self.finish)

    def state_changed(self, state):
        if self.source and state == QtAudio.State.StoppedState:
            if self.source.error() != QtAudio.Error.NoError:
                self.cancel()
                self.failed.emit("Microphone stopped unexpectedly. Record again or type instead.")

    def devices_changed(self):
        if self.active and self.device_id not in [
            bytes(d.id()) for d in QMediaDevices.audioInputs()
        ]:
            self.cancel()
            self.failed.emit("Microphone disconnected. Choose a device and record again.")

    def finish(self):
        if not self.active:
            return
        self.read()
        fmt = self.format
        alignment = fmt.channelCount() * 2
        pcm = bytes(self.pcm[: len(self.pcm) // alignment * alignment])
        self.cancel()
        if len(pcm) < fmt.sampleRate() * alignment // 4:
            self.failed.emit("Recording was too short. Try again or type your question.")
            return
        self.completed.emit(wav_bytes(pcm, fmt.sampleRate(), fmt.channelCount()))

    def cancel(self):
        self.timer.stop()
        source, self.source = self.source, None
        self.io = None
        if source is not None:
            source.stop()
            source.deleteLater()
        self.pcm.clear()
        self.changed.emit(False)
