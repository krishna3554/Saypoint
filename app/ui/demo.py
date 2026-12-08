import asyncio
import time
from uuid import uuid4

from PySide6.QtCore import SLOT, ClassInfo, QObject, Qt, QThread, QTimer, Signal, Slot
from PySide6.QtDBus import QDBusConnection, QDBusMessage
from PySide6.QtGui import QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.adapters.capture.portal import capture
from app.core.contracts import Annotation, Box
from app.core.session import Session, State
from app.ui.preview import Preview, fixture_image
from app.ui.theme import stylesheet


class CaptureWorker(QThread):
    result = Signal(str, object)
    failed = Signal(str, str)

    def __init__(self, turn):
        super().__init__()
        self.turn = turn

    def run(self):
        try:
            pixels = asyncio.run(capture(self.turn))
            self.result.emit(self.turn.turn_id, pixels)
        except InterruptedError:
            pass
        except PermissionError:
            self.failed.emit(self.turn.turn_id, "Sharing cancelled or denied. No frame captured.")
        except TimeoutError:
            self.failed.emit(self.turn.turn_id, "Question timed out. Try again.")
        except Exception:
            # Do not surface D-Bus diagnostics, full paths or captured data in logs/UI.
            self.failed.emit(
                self.turn.turn_id, "Capture unavailable. Check desktop setup in Settings."
            )


@ClassInfo(**{"D-Bus Interface": "org.saypoint.App1"})
class DesktopSignals(QObject):
    """Trusted desktop signals only; no polling of unrelated windows or pixels."""

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        session = QDBusConnection.sessionBus()
        session.connect(
            "org.gnome.ScreenSaver",
            "/org/gnome/ScreenSaver",
            "org.gnome.ScreenSaver",
            "ActiveChanged",
            self,
            SLOT("on_lock(bool)"),
        )
        QDBusConnection.systemBus().connect(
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

    @Slot()
    def Activate(self):
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()
        self.window.query.setFocus()


def label(text, name=None):
    item = QLabel(text)
    item.setWordWrap(True)
    if name:
        item.setObjectName(name)
    return item


def button(text, callback, primary=False):
    item = QPushButton(text)
    item.clicked.connect(callback)
    if primary:
        item.setObjectName("primary")
    return item


class Settings(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Saypoint · Settings")
        self.resize(840, 520)
        layout = QHBoxLayout(self)
        nav = QListWidget()
        nav.setFixedWidth(200)
        stack = QStackedWidget()
        pages = {
            "General": [
                "Desktop alpha · v0.1.0a1",
                "Local features need no account.",
                "Startup and language preferences are planned.",
            ],
            "Voice": [
                "Microphone off",
                "Voice recording and whisper.cpp are not connected yet.",
                "Use a typed question. No microphone is opened.",
            ],
            "Screen": [
                "One frame per approved question",
                "Select a monitor in the system picker.",
                "Capture uses ScreenCast, PipeWire and GStreamer.",
                "Annotations stay inside this preview until mapping is verified.",
                "Required: python3-gi, gir1.2-gstreamer-1.0, "
                "gir1.2-gst-plugins-base-1.0 and gstreamer1.0-pipewire.",
            ],
            "Search": [
                "No provider configured",
                "Cited web search is a later milestone.",
                "This build makes no provider calls.",
            ],
            "Privacy": [
                "Local-only mode · On",
                "Ask before each screenshot · Always",
                "Keep transcripts · Off",
                "Audio, frames and questions are not saved.",
                "Esc, Stop, lock and source changes discard the active turn.",
            ],
            "Shortcuts": [
                "Esc · Cancel while this window is focused",
                "Enter · Submit the typed question",
                "Global shortcut · Not registered",
                "Use the documented GNOME custom shortcut to open Saypoint.",
                "Super + Space may already switch input sources.",
            ],
        }
        for title, rows in pages.items():
            nav.addItem(title)
            page = QWidget()
            column = QVBoxLayout(page)
            column.setSpacing(20)
            column.addWidget(label(title, "heading"))
            for text in rows:
                column.addWidget(label(text))
            column.addStretch()
            stack.addWidget(page)
        nav.currentRowChanged.connect(stack.setCurrentIndex)
        nav.setCurrentRow(0)
        layout.addWidget(nav)
        layout.addWidget(stack, 1)


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Saypoint · Desktop alpha")
        self.resize(1060, 820)
        self.setMinimumSize(680, 620)
        self.setStyleSheet(stylesheet())
        self.session = Session()
        self.workers = set()
        self.fixture = False
        self.expiry = 0
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)
        header = QHBoxLayout()
        header.addWidget(label("Saypoint", "heading"))
        header.addStretch()
        header.addWidget(label("LOCAL ONLY  ·  MIC OFF", "muted"))
        header.addWidget(button("Settings", self.settings))
        layout.addLayout(header)
        layout.addWidget(label("A little guidance. Right where you need it.", "muted"))
        self.mode = label("Preview mode · Nothing shared", "muted")
        layout.addWidget(self.mode)
        self.preview = Preview()
        layout.addWidget(self.preview, 1)
        controls = QHBoxLayout()
        self.practice_button = button("Practice screen", self.practice)
        controls.addWidget(self.practice_button)
        self.real_button = button("Use my screen", self.real_mode)
        controls.addWidget(self.real_button)
        controls.addStretch()
        controls.addWidget(button("Clear / Stop", self.cancel))
        layout.addLayout(controls)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Try: Where is Export?  ·  Or: draw circle in the centre")
        self.query.setAccessibleName("Your question")
        self.query.setMaxLength(2000)
        self.query.returnPressed.connect(self.ask)
        compose = QHBoxLayout()
        compose.addWidget(self.query, 1)
        compose.addWidget(button("Ask", self.ask, True))
        layout.addLayout(compose)
        pill = QFrame()
        pill.setObjectName("pill")
        pill_layout = QVBoxLayout(pill)
        pill_layout.setContentsMargins(24, 16, 24, 16)
        self.state = label("READY", "state")
        self.message = label("Type a question or try the practice screen.")
        self.message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.message.setAccessibleName("Assistant answer")
        pill_layout.addWidget(self.state)
        pill_layout.addWidget(self.message)
        self.consent = QWidget()
        consent_layout = QHBoxLayout(self.consent)
        consent_layout.addWidget(button("Allow once", self.allow, True))
        consent_layout.addWidget(button("Not now", self.deny))
        consent_layout.addStretch()
        pill_layout.addWidget(self.consent)
        self.consent.hide()
        layout.addWidget(pill)
        layout.addWidget(
            label("Alpha · Static preview · No desktop actions · Esc to stop", "muted")
        )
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

    def watch_screen(self, screen):
        screen.geometryChanged.connect(lambda _: self.cancel())
        screen.logicalDotsPerInchChanged.connect(lambda _: self.cancel())

    def status(self, state, text):
        self.session.state = state
        self.state.setText(state.value.upper())
        self.message.setText(text)
        self.message.setAccessibleDescription(state.value + ": " + text)
        self.consent.setVisible(state == State.CONSENT)

    def cancel(self):
        self.session.cancel()
        self.expiry = 0
        self.preview.clear()
        self.status(State.IDLE, "Stopped. No screen or microphone is active.")

    def practice(self):
        self.cancel()
        self.fixture = True
        self.mode.setText("Practice screen · Synthetic image · No screen shared")
        self.preview.image = fixture_image()
        self.preview.update()
        self.status(State.IDLE, "Try asking: Where is Export?")

    def real_mode(self):
        self.cancel()
        self.fixture = False
        self.mode.setText("Your screen · One frame only after consent")
        self.status(
            State.IDLE, "Try: draw circle in the centre. Screen reasoning is not connected yet."
        )

    def ask(self):
        query = self.query.text().strip()
        if not query:
            return
        if self.workers:
            self.cancel()
            self.status(State.IDLE, "Screen sharing is closing. Try again in a moment.")
            return
        # New turns cannot leave old sensitive pixels or annotations visible.
        self.preview.clear()
        self.expiry = 0
        turn = self.session.begin(query)
        if self.fixture:
            self.preview.image = fixture_image()
            self.present(turn.turn_id)
        else:
            self.status(State.CONSENT, "One frame, this question only. Nothing leaves this device.")

    def allow(self):
        if self.session.state != State.CONSENT:
            return
        try:
            turn = self.session.allow()
        except (InterruptedError, TimeoutError):
            self.cancel()
            return
        self.status(
            State.CAPTURING, "Choose one display in the system picker. Esc stops this question."
        )
        worker = CaptureWorker(turn)
        self.workers.add(worker)
        worker.result.connect(self.captured)
        worker.failed.connect(self.failed)
        worker.finished.connect(lambda: self.retire(worker))
        worker.start()

    def retire(self, worker):
        self.workers.discard(worker)
        worker.deleteLater()

    def deny(self):
        self.cancel()
        self.status(State.IDLE, "No screen captured. Try the practice screen.")

    def captured(self, turn_id, pixels):
        if not self.session.accepts(turn_id):
            return
        self.preview.image = QImage(
            pixels.rgb, pixels.width, pixels.height, pixels.width * 3, QImage.Format.Format_RGB888
        ).copy()
        self.present(turn_id)

    def present(self, turn_id):
        if not self.session.accepts(turn_id):
            return
        turn = self.session.turn
        query = turn.query.casefold().strip(" .?!")
        bbox = None
        if query in {"draw circle in the centre", "draw circle in the center"}:
            bbox = Box(x=0.45, y=0.45, width=0.1, height=0.1)
            text = "Here is the centre of this image."
        elif self.fixture and query in {"where is export", "where is the export button"}:
            bbox = Box(x=0.78, y=0.035, width=0.18, height=0.11)
            text = "Export is at the top right of the practice screen."
        else:
            text = "Screen reasoning is not connected yet. Try: draw circle in the centre."
        self.expiry = time.monotonic() + 15
        if bbox:
            self.preview.annotation = Annotation(
                frame_id=uuid4().hex, normalized_bbox=bbox, text=text, expires_at=self.expiry
            )
        self.preview.update()
        turn.query = ""
        self.query.clear()
        self.status(State.ANSWER, text)

    def failed(self, turn_id, message):
        if self.session.accepts(turn_id):
            self.cancel()
            self.status(State.ERROR, message)

    def tick(self):
        now = time.monotonic()
        if self.session.turn and self.session.turn.cancelled.is_set():
            self.cancel()
            return
        if self.session.turn and self.session.state not in {State.ANSWER, State.ERROR}:
            if now >= self.session.turn.deadline:
                self.cancel()
                self.status(State.ERROR, "Question timed out. Try again.")
        if self.expiry and now >= self.expiry:
            self.cancel()

    def settings(self):
        Settings(self).exec()

    def closeEvent(self, event):
        self.cancel()
        if any(worker.isRunning() for worker in self.workers):
            # Keep the Qt objects alive while capture closes its request/session.
            event.ignore()
            self.hide()
            QTimer.singleShot(100, self.close)
        else:
            event.accept()


def activate_existing():
    bus = QDBusConnection.sessionBus()
    interface = bus.interface()
    if interface and interface.isServiceRegistered("org.saypoint.App").value():
        bus.call(
            QDBusMessage.createMethodCall(
                "org.saypoint.App", "/org/saypoint/App", "org.saypoint.App1", "Activate"
            )
        )
        return True
    return False
