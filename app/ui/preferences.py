from PySide6.QtMultimedia import QMediaDevices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from app.core.desktop import install_launcher, install_shortcut
from app.core.settings import api_key, save_preferences


class PreferencesDialog(QDialog):
    def __init__(self, preferences, parent=None):
        super().__init__(parent)
        self.preferences = preferences.model_copy(deep=True)
        self.setWindowTitle("Saypoint · Settings")
        self.resize(680, 520)
        layout = QVBoxLayout(self)
        self.local = QCheckBox("Local-only: block all API traffic")
        self.local.setChecked(preferences.local_only)
        layout.addWidget(self.local)
        help_text = QLabel(
            "When cloud is enabled, each Send shares the reviewed question and masked selection "
            "with OpenAI. Transcribe shares only your reviewed recording. Nothing is sent "
            "automatically. API use may incur charges."
        )
        help_text.setWordWrap(True)
        layout.addWidget(help_text)
        form = QFormLayout()
        self.vision = QLineEdit(preferences.vision_model)
        self.transcription = QLineEdit(preferences.transcription_model)
        self.microphone = QComboBox()
        self.microphone.addItem("System default (chosen when recording starts)", "")
        for device in QMediaDevices.audioInputs():
            self.microphone.addItem(device.description(), bytes(device.id()).hex())
        index = self.microphone.findData(preferences.microphone_id)
        if index < 0:
            self.microphone.addItem(
                "Previously selected microphone (unavailable)", preferences.microphone_id
            )
            index = self.microphone.count() - 1
        self.microphone.setCurrentIndex(index)
        self.shortcut = QLineEdit(preferences.shortcut)
        form.addRow("Vision model", self.vision)
        form.addRow("Transcription model", self.transcription)
        form.addRow("Microphone", self.microphone)
        form.addRow("GNOME shortcut", self.shortcut)
        layout.addLayout(form)
        key_status = (
            "Configured" if api_key() else "Not configured — finish secure key setup in Codex"
        )
        layout.addWidget(QLabel("API key: " + key_status))
        layout.addWidget(QLabel("Audio, screenshots and transcripts are not written to disk."))
        self.message = QLabel("")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        shortcut = QPushButton("Register shortcut")
        shortcut.clicked.connect(self.register_shortcut)
        layout.addWidget(shortcut)
        launcher = QPushButton("Add full app to application menu")
        launcher.clicked.connect(self.register_launcher)
        layout.addWidget(launcher)
        save = QPushButton("Save settings")
        save.clicked.connect(self.save)
        layout.addWidget(save)

    def register_shortcut(self):
        try:
            value = install_shortcut(self.shortcut.text().strip())
            self.shortcut.setText(value)
            self.message.setText(
                "Shortcut registered. It opens Quick ask and the system screen picker."
            )
        except (ValueError, RuntimeError) as exc:
            self.message.setText(str(exc))
        except Exception:
            self.message.setText("Shortcut setup failed. Use GNOME Keyboard settings; see README.")

    def register_launcher(self):
        try:
            install_launcher()
            self.message.setText("Saypoint was added to the application menu.")
        except OSError:
            self.message.setText(
                "Could not write the application launcher. Check folder permissions."
            )

    def save(self):
        from app.core.settings import Preferences

        try:
            values = self.preferences.model_dump()
            values.update(
                local_only=self.local.isChecked(),
                vision_model=self.vision.text().strip(),
                transcription_model=self.transcription.text().strip(),
                microphone_id=self.microphone.currentData(),
                shortcut=self.shortcut.text().strip(),
            )
            preferences = Preferences(**values)
            save_preferences(preferences)
        except (ValueError, OSError):
            self.message.setText("Could not save. Check model names and configuration permissions.")
            return
        self.preferences = preferences
        self.accept()
