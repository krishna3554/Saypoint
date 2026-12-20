import asyncio
import threading
import time
from uuid import uuid4

from PySide6.QtCore import SLOT, ClassInfo, QObject, Qt, QTimer, Signal, Slot
from PySide6.QtDBus import QDBusConnection, QDBusMessage
from PySide6.QtGui import QImage, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from app.adapters.audio.microphone import Microphone
from app.adapters.capture.portal import capture
from app.adapters.vision.openai_provider import OpenAIProvider
from app.core.jobs import AsyncJob
from app.core.session import Turn
from app.core.settings import api_key, load_preferences
from app.ui.preferences import PreferencesDialog
from app.ui.selection import SelectionCanvas
from app.ui.surfaces import Workspace
from app.ui.theme import stylesheet


def button(text, callback, primary=False):
    result = QPushButton(text)
    result.clicked.connect(callback)
    if primary:
        result.setObjectName("primary")
    return result


class CaptureJob(AsyncJob):
    hide_for_frame = Signal(str)

    def __init__(self, turn):
        self.hidden = threading.Event()
        super().__init__(
            turn,
            lambda: capture(turn, self.before_frame),
            "Screen sharing failed or was denied. Check setup and try again.",
        )

    async def before_frame(self):
        self.hide_for_frame.emit(self.turn.turn_id)
        while not self.hidden.is_set():
            self.turn.check()
            await asyncio.sleep(0.03)
        # Allow the compositor a frame to remove our window before acquiring pixels.
        await asyncio.sleep(0.18)


@ClassInfo(**{"D-Bus Interface": "org.saypoint.App1"})
class DesktopSignals(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        session = QDBusConnection.sessionBus()
        self.lock_connected = session.connect(
            "org.gnome.ScreenSaver",
            "/org/gnome/ScreenSaver",
            "org.gnome.ScreenSaver",
            "ActiveChanged",
            self,
            SLOT("on_lock(bool)"),
        )
        self.sleep_connected = QDBusConnection.systemBus().connect(
            "org.freedesktop.login1",
            "/org/freedesktop/login1",
            "org.freedesktop.login1.Manager",
            "PrepareForSleep",
            self,
            SLOT("on_lock(bool)"),
        )
        self.registered = session.registerService("org.saypoint.App")
        if self.registered:
            session.registerObject(
                "/org/saypoint/App", self, QDBusConnection.RegisterOption.ExportAllSlots
            )

    @Slot(bool)
    def on_lock(self, active):
        if active:
            self.window.cancel()
            self.window.hide()

    @Slot()
    def QuickAsk(self):
        self.window.quick_ask()

    @Slot()
    def OpenApp(self):
        self.window.open_app()

    @Slot()
    def Activate(self):
        self.QuickAsk()

    @Slot()
    def Stop(self):
        self.window.cancel()


def activate_existing(mode="popup"):
    bus = QDBusConnection.sessionBus()
    interface = bus.interface()
    if interface and interface.isServiceRegistered("org.saypoint.App").value():
        reply = bus.call(
            QDBusMessage.createMethodCall(
                "org.saypoint.App",
                "/org/saypoint/App",
                "org.saypoint.App1",
                "OpenApp" if mode == "app" else "QuickAsk",
            )
        )
        return reply.type() != QDBusMessage.MessageType.ErrorMessage
    return False


class Window(QMainWindow):
    def __init__(self, preferences=None, microphone=None, provider_factory=OpenAIProvider):
        super().__init__()
        self.preferences = preferences or load_preferences()
        self.provider_factory = provider_factory
        self.mode = "popup"
        self.turn = None
        self.jobs = set()
        self.region = None
        self.frame_id = ""
        self.frame_expires = 0
        self.wav = b""
        self.audio_expires = 0
        self.closing = False
        self.capture_hidden = False
        self.setStyleSheet(stylesheet())
        self.setWindowTitle("Saypoint · Quick ask")
        self.setMinimumWidth(540)
        root = Workspace()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(24, 24, 24, 24)
        self.sidebar = QWidget()
        self.sidebar.setFixedWidth(190)
        nav = QVBoxLayout(self.sidebar)
        brand = QLabel("↗  saypoint")
        brand.setObjectName("heading")
        nav.addWidget(brand)
        nav.addSpacing(28)
        nav.addWidget(button("New conversation", self.open_app))
        nav.addWidget(button("Settings", self.settings))
        nav.addStretch()
        privacy = QLabel("Your screen, your choice.\nOne frame. Only your selection.")
        privacy.setWordWrap(True)
        privacy.setObjectName("muted")
        nav.addWidget(privacy)
        outer.addWidget(self.sidebar)
        outer.addStretch()
        self.content = QWidget()
        self.content.setObjectName("assistantCard")
        self.content.setMaximumWidth(880)
        outer.addWidget(self.content, 1, Qt.AlignmentFlag.AlignVCenter)
        outer.addStretch()
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        header = QHBoxLayout()
        header.addWidget(QLabel("↗  saypoint"))
        self.indicators = QLabel("MIC OFF · SCREEN OFF")
        self.indicators.setObjectName("muted")
        header.addWidget(self.indicators, 1)
        header.addWidget(button("Settings", self.settings))
        header.addWidget(button("Stop · Esc", self.cancel))
        layout.addLayout(header)
        self.welcome = QLabel("A little help, right where you are.")
        self.welcome.setObjectName("heading")
        self.welcome.setWordWrap(True)
        layout.addWidget(self.welcome)
        self.subtitle = QLabel("Ask a question. Circle something. Figure it out together.")
        self.subtitle.setObjectName("muted")
        self.subtitle.setWordWrap(True)
        layout.addWidget(self.subtitle)
        layout.addSpacing(12)
        self.status_label = QLabel("Ready. Share a screen or ask a text question.")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.canvas = SelectionCanvas()
        self.canvas.selected.connect(self.selected)
        self.canvas.invalid.connect(self.selection_error)
        self.canvas.drawing_started.connect(self.clear_selection)
        self.canvas.hide()
        layout.addWidget(self.canvas, 1)
        self.selection_tools = QWidget()
        selection_controls = QHBoxLayout(self.selection_tools)
        selection_controls.setContentsMargins(0, 0, 0, 0)
        selection_controls.addWidget(button("Undo selection", self.canvas.undo_selection))
        selection_controls.addWidget(button("Clear selection", self.canvas.clear_selection))
        layout.addWidget(self.selection_tools)
        self.selection_tools.hide()
        self.review = QLabel()
        self.review.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.review.setAccessibleName("Exact masked image to be sent")
        self.review.hide()
        layout.addWidget(self.review)
        row = QHBoxLayout()
        self.share_button = button("Share screen", self.share)
        row.addWidget(self.share_button)
        self.record_button = button("Record question", self.record)
        row.addWidget(self.record_button)
        self.transcribe_button = button("Send audio to transcribe", self.transcribe)
        self.transcribe_button.setEnabled(False)
        row.addWidget(self.transcribe_button)
        layout.addLayout(row)
        self.query = QLineEdit()
        self.query.setAccessibleName("Question or editable transcript")
        self.query.setPlaceholderText("Type here, or record and review your transcript…")
        self.query.setMaxLength(4000)
        self.query.returnPressed.connect(self.send)
        layout.addWidget(self.query)
        self.disclosure = QLabel("Send shares your question only with OpenAI.")
        self.disclosure.setWordWrap(True)
        self.disclosure.setObjectName("muted")
        layout.addWidget(self.disclosure)
        self.send_button = button("Send question", self.send, True)
        layout.addWidget(self.send_button)
        self.answer = QTextBrowser()
        self.answer.setOpenExternalLinks(False)
        self.answer.setAccessibleName("Assistant answer")
        self.answer.setMinimumHeight(90)
        self.answer.hide()
        layout.addWidget(self.answer, 1)
        self.mic = microphone or Microphone(self)
        self.mic.changed.connect(self.mic_changed)
        self.mic.completed.connect(self.recorded)
        self.mic.failed.connect(self.audio_error)
        self.escape = QShortcut(QKeySequence("Escape"), self, self.cancel)
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.tick)
        self.clock.start(100)
        self.desktop = DesktopSignals(self)
        app = QApplication.instance()
        app.screenRemoved.connect(lambda _: self.cancel())
        app.screenAdded.connect(self.watch_screen)
        for screen in app.screens():
            self.watch_screen(screen)
        self.refresh_disclosure()

    def watch_screen(self, screen):
        screen.geometryChanged.connect(lambda _: self.cancel())
        screen.logicalDotsPerInchChanged.connect(lambda _: self.cancel())

    def position_popup(self):
        screen = QApplication.screenAt(self.cursor().pos()) or QApplication.primaryScreen()
        area = screen.availableGeometry()
        self.resize(min(760, area.width()), min(self.sizeHint().height(), area.height() - 40))
        self.move(area.x() + (area.width() - self.width()) // 2, area.y() + 12)
        # Native GNOME extension applies top placement on Wayland; Qt request is best effort.

    def quick_ask(self):
        self.cancel()
        self.mode = "popup"
        self.sidebar.hide()
        self.welcome.hide()
        self.subtitle.hide()
        self.setWindowTitle("Saypoint · Quick ask")
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.showNormal()
        self.position_popup()
        self.raise_()
        self.query.setFocus()
        # The user's global activation is the capture intent; portal still owns permission.
        self.share()

    def open_app(self):
        self.cancel()
        self.mode = "app"
        self.sidebar.show()
        self.welcome.show()
        self.subtitle.show()
        self.setWindowTitle("Saypoint · Home")
        self.setWindowFlags(Qt.WindowType.Window)
        self.showFullScreen()
        self.query.setFocus()
        self.set_status("Ready when you are. Type a question or share a screen.")

    def set_status(self, text):
        self.status_label.setText(text)
        self.status_label.setAccessibleDescription(text)

    def refresh_disclosure(self):
        if self.preferences.local_only:
            self.disclosure.setText(
                "Local-only is on. Drawing stays local; API requests are blocked."
            )
        elif self.region:
            self.disclosure.setText(
                f"Send shares your question and only the {self.region.width} × "
                f"{self.region.height} masked image shown above with OpenAI. No audio is included."
            )
        elif self.canvas.image is not None:
            self.disclosure.setText(
                "Circle an object to send screen context. The full image cannot be sent."
            )
        else:
            self.disclosure.setText(
                "Send shares your question only with OpenAI. No screen or audio."
            )

    def new_turn(self, seconds=30):
        if self.turn:
            self.turn.cancelled.set()
        self.turn = Turn(query="", deadline=time.monotonic() + seconds)
        return self.turn

    def accepts(self, turn_id):
        return bool(
            self.turn
            and self.turn.turn_id == turn_id
            and not self.turn.cancelled.is_set()
            and time.monotonic() < self.turn.deadline
        )

    def busy(self):
        return bool(self.jobs)

    def run_job(self, job, callback):
        self.jobs.add(job)
        job.result.connect(callback)
        job.failed.connect(self.failed)
        job.finished.connect(lambda: self.retire(job))
        job.start()

    def retire(self, job):
        self.jobs.discard(job)
        job.deleteLater()

    def share(self):
        if self.busy():
            self.cancel()
            self.set_status("Stopping the previous request. Press Share screen again in a moment.")
            return
        self.cancel()
        turn = self.new_turn(60)
        turn.consented = True
        self.set_status("Choose a display in the system picker. Nothing is uploaded.")
        self.indicators.setText("MIC OFF · SCREEN PERMISSION PENDING")
        job = CaptureJob(turn)
        job.hide_for_frame.connect(lambda tid: self.hide_for_frame(tid, job))
        self.run_job(job, self.captured)

    def hide_for_frame(self, turn_id, job):
        if self.accepts(turn_id):
            self.capture_hidden = True
            self.hide()
            job.hidden.set()

    def restore(self):
        if self.capture_hidden:
            self.capture_hidden = False
            if self.mode == "app":
                self.showFullScreen()
            else:
                self.showNormal()
                self.position_popup()

    def captured(self, turn_id, pixels):
        if not self.accepts(turn_id):
            return
        self.restore()
        self.frame_id = uuid4().hex
        self.frame_expires = time.monotonic() + 120
        image = QImage(
            pixels.rgb, pixels.width, pixels.height, pixels.width * 3, QImage.Format.Format_RGB888
        ).copy()
        self.canvas.set_image(image, self.frame_id)
        self.canvas.show()
        self.selection_tools.show()
        self.indicators.setText("MIC OFF · CAPTURE CLOSED · ONE FRAME")
        self.turn = None
        self.set_status(
            "Circle the object in this frozen image. Only your marked region can be sent."
        )
        self.refresh_disclosure()
        if self.mode == "popup":
            self.resize(760, 650)

    def clear_selection(self):
        if self.turn:
            self.turn.cancelled.set()
            self.turn = None
        self.region = None
        self.review.clear()
        self.review.hide()
        self.answer.clear()
        self.answer.hide()
        self.refresh_disclosure()

    def selection_error(self, message):
        self.clear_selection()
        self.set_status(message)

    def selected(self, region):
        if region.frame_id != self.frame_id or time.monotonic() >= self.frame_expires:
            self.cancel()
            return
        self.region = region
        image = QImage.fromData(region.png, "PNG")
        self.review.setPixmap(
            QPixmap.fromImage(image).scaled(
                360,
                160,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self.review.show()
        self.refresh_disclosure()
        self.set_status("Review the masked crop, then type or record your question.")

    def record(self):
        if self.mic.active:
            self.mic.finish()
            return
        if self.busy():
            self.set_status("Stop the current request before recording.")
            return
        self.wav = b""
        self.transcribe_button.setEnabled(False)
        self.answer.clear()
        try:
            self.mic.start(self.preferences.microphone_id)
        except RuntimeError as exc:
            self.set_status(str(exc))

    def mic_changed(self, active):
        self.record_button.setText("Finish recording" if active else "Record question")
        context = "LOCAL FRAME" if self.canvas.image is not None else "SCREEN OFF"
        self.indicators.setText(("MIC ON" if active else "MIC OFF") + " · " + context)
        if active:
            self.set_status(
                "Listening locally · up to 30 seconds. Finish to review before transcription."
            )

    def recorded(self, wav):
        self.wav = wav
        self.audio_expires = time.monotonic() + 120
        self.transcribe_button.setEnabled(True)
        self.set_status(
            "Recording ready. Send audio to transcribe uploads this recording to OpenAI only."
        )

    def audio_error(self, text):
        self.wav = b""
        self.transcribe_button.setEnabled(False)
        self.set_status(text)

    def provider(self):
        if self.preferences.local_only:
            self.set_status("Local-only is on. Enable cloud in Settings to use AI.")
            return None
        key = api_key()
        if not key:
            self.set_status(
                "API key is not configured. Finish secure key setup; local drawing still works."
            )
            return None
        return self.provider_factory(self.preferences, key)

    def transcribe(self):
        if self.busy() or self.mic.active or not self.wav:
            return
        if time.monotonic() >= self.audio_expires:
            self.audio_error("Recording expired. Please record again.")
            return
        provider = self.provider()
        if provider is None:
            return
        turn = self.new_turn()
        wav, self.wav = self.wav, b""
        self.transcribe_button.setEnabled(False)
        self.set_status("Transcribing your recording · audio sent to OpenAI. Esc cancels.")
        self.run_job(AsyncJob(turn, lambda: provider.transcribe(turn, wav)), self.transcribed)

    def transcribed(self, turn_id, text):
        if self.accepts(turn_id):
            self.query.setText(text)
            self.turn = None
            self.set_status("Review your transcript and selected image, then press Send.")

    def send(self):
        if self.busy() or self.mic.active:
            self.set_status("Finish recording or stop the current request first.")
            return
        question = self.query.text().strip()
        if not question:
            self.set_status("Type or transcribe your question first.")
            return
        if self.canvas.image is not None and self.region is None:
            self.set_status("Circle an object first. Full-screen uploads are disabled.")
            return
        if self.region and time.monotonic() >= self.frame_expires:
            self.cancel()
            self.set_status("Image expired. Share and select again.")
            return
        provider = self.provider()
        if provider is None:
            return
        turn = self.new_turn()
        region = self.region
        self.answer.clear()
        self.answer.hide()
        self.set_status("Thinking · reviewed question and selection sent to OpenAI. Esc cancels.")
        self.run_job(AsyncJob(turn, lambda: provider.answer(turn, question, region)), self.answered)

    def answered(self, turn_id, text):
        if self.accepts(turn_id):
            self.turn = None
            self.answer.setPlainText(text)
            self.answer.show()
            self.set_status("Answer · no desktop action was performed.")

    def failed(self, turn_id, message):
        if self.accepts(turn_id):
            self.restore()
            self.turn = None
            self.mic.cancel()
            self.indicators.setText("MIC OFF · SCREEN OFF")
            self.set_status(message)

    def cancel(self):
        if self.turn:
            self.turn.cancelled.set()
        self.turn = None
        for job in self.jobs:
            job.turn.cancelled.set()
        self.restore()
        self.mic.cancel()
        self.wav = b""
        self.audio_expires = 0
        self.frame_id = ""
        self.frame_expires = 0
        self.region = None
        self.canvas.clear()
        self.canvas.hide()
        self.selection_tools.hide()
        self.review.clear()
        self.review.hide()
        self.query.clear()
        self.answer.clear()
        self.answer.hide()
        self.transcribe_button.setEnabled(False)
        self.refresh_disclosure()
        self.indicators.setText("MIC OFF · SCREEN CLOSING" if self.jobs else "MIC OFF · SCREEN OFF")
        self.set_status("Stopped. Local audio, image and question cleared.")

    def tick(self):
        now = time.monotonic()
        if self.turn and (now >= self.turn.deadline or self.turn.cancelled.is_set()):
            self.cancel()
            self.set_status("Request stopped or timed out. Try again.")
        if self.frame_expires and now >= self.frame_expires:
            self.cancel()
            self.set_status("Image expired. Share again for fresh context.")
        if self.audio_expires and now >= self.audio_expires:
            self.wav = b""
            self.audio_expires = 0
            self.transcribe_button.setEnabled(False)
        if not self.jobs and "CLOSING" in self.indicators.text():
            self.indicators.setText("MIC OFF · SCREEN OFF")

    def settings(self):
        self.cancel()
        dialog = PreferencesDialog(self.preferences, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.preferences = dialog.preferences
            self.refresh_disclosure()

    def closeEvent(self, event):
        self.cancel()
        if self.jobs:
            event.ignore()
            self.hide()
            QTimer.singleShot(100, self.close)
        else:
            event.accept()
