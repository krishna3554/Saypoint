import os
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from app.adapters.capture.portal import Pixels
from app.core.selection import SelectedRegion
from app.core.settings import Preferences
from app.ui.window import Window


class FakeMicrophone(QObject):
    changed = Signal(bool)
    failed = Signal(str)
    completed = Signal(bytes)

    def __init__(self):
        super().__init__()
        self.active = False
        self.starts = 0

    def start(self, device):
        self.active = True
        self.starts += 1
        self.changed.emit(True)

    def cancel(self):
        self.active = False
        self.changed.emit(False)

    def finish(self):
        self.cancel()
        self.completed.emit(b"RIFFsynthetic-only")


@pytest.fixture(scope="module")
def qt():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qt):
    w = Window(Preferences(), FakeMicrophone())
    yield w
    w.close()


def test_menu_is_fullscreen_without_capture_or_mic(window):
    window.open_app()
    assert window.isFullScreen()
    assert not window.jobs and not window.mic.active
    assert window.canvas.image is None


def test_shortcut_uses_popup_and_immediately_requests_portal(window, monkeypatch):
    jobs = []
    monkeypatch.setattr(window, "run_job", lambda job, callback: jobs.append(job))
    window.desktop.QuickAsk()
    assert not window.isFullScreen()
    assert window.mode == "popup"
    assert len(jobs) == 1
    assert jobs[0].turn.consented
    assert not window.mic.active
    jobs[0].deleteLater()


def test_late_frame_is_discarded_after_stop(window):
    turn = window.new_turn()
    window.cancel()
    window.captured(turn.turn_id, Pixels(2, 2, b"\0" * 12, "fake"))
    assert window.canvas.image is None


def test_full_frame_is_never_sent_without_circle(window, monkeypatch):
    turn = window.new_turn()
    window.captured(turn.turn_id, Pixels(20, 20, b"\0" * 1200, "fake"))
    monkeypatch.setattr(window, "provider", lambda: pytest.fail("Provider reached"))
    window.query.setText("What is this?")
    window.send()
    assert "Circle" in window.status_label.text()


def test_recording_indicators_and_upload_are_separate(window, monkeypatch):
    monkeypatch.setattr(window, "provider", lambda: pytest.fail("Automatic upload"))
    window.record()
    assert window.mic.active and "MIC ON" in window.indicators.text()
    window.record()
    assert not window.mic.active and window.wav
    assert "MIC OFF" in window.indicators.text()
    assert window.transcribe_button.isEnabled()
    window.cancel()
    assert not window.wav


def test_expiry_and_lock_drop_all_context(window):
    window.canvas.set_image(QImage(30, 30, QImage.Format.Format_RGB888), "f")
    window.frame_expires = time.monotonic() - 1
    window.tick()
    assert window.canvas.image is None
    window.record()
    window.desktop.on_lock(True)
    assert not window.mic.active and not window.wav


def test_changed_selection_invalidates_result(window):
    turn = window.new_turn()
    window.clear_selection()
    window.answered(turn.turn_id, "Late answer")
    assert window.answer.toPlainText() == ""


def test_expired_selection_does_not_send(window, monkeypatch):
    window.region = SelectedRegion("f", b"test", 1, 1)
    window.frame_expires = time.monotonic() - 1
    window.query.setText("Question")
    monkeypatch.setattr(window, "provider", lambda: pytest.fail("Provider reached"))
    window.send()
    assert window.region is None


def test_missing_key_preserves_typed_fallback_and_recovers(window, monkeypatch):
    window.preferences.local_only = False
    monkeypatch.setattr("app.ui.window.api_key", lambda: None)
    window.query.setText("Question")
    window.send()
    assert "not configured" in window.status_label.text()
    assert window.query.text() == "Question"
    assert not window.jobs


def test_fifty_synthetic_turns_stop_without_retained_context(window):
    for index in range(50):
        turn = window.new_turn()
        window.captured(turn.turn_id, Pixels(20, 20, b"\0" * 1200, "fixture"))
        window.query.setText(f"Synthetic question {index}")
        window.record()
        window.record()
        assert window.wav and not window.mic.active
        window.cancel()
        assert window.canvas.image is None and window.region is None
        assert not window.wav and not window.jobs and window.turn is None
        assert not window.query.text() and not window.answer.toPlainText()
        assert window.indicators.text() == "MIC OFF · SCREEN OFF"


def test_undo_and_clear_never_reuse_previous_frame(window):
    from PySide6.QtCore import QPointF

    turn = window.new_turn()
    window.captured(turn.turn_id, Pixels(40, 40, b"\0" * 4800, "fixture"))
    first = [QPointF(x, y) for x, y in [(1, 1), (15, 1), (15, 15), (1, 15), (1, 1)]]
    second = [QPointF(x, y) for x, y in [(20, 20), (35, 20), (35, 35), (20, 35), (20, 20)]]
    window.canvas.history = [first, second]
    window.canvas.points = second
    window.canvas.undo_selection()
    assert window.region is not None and window.region.frame_id == window.frame_id
    assert window.canvas.points == first
    window.canvas.clear_selection()
    assert window.region is None and not window.canvas.history
    window.canvas.undo_selection()
    assert window.region is None
    window.cancel()
    assert not window.canvas.history
