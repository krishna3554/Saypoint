import os
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest
from PySide6.QtWidgets import QApplication

from app.adapters.capture.portal import Pixels
from app.core.session import State
from app.ui.demo import Window


@pytest.fixture(scope="module")
def qt():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qt):
    widget = Window()
    yield widget
    widget.close()


def test_startup_and_denial_capture_nothing(window):
    assert window.preview.image is None
    assert not window.workers
    window.query.setText("Where is Export?")
    window.ask()
    assert window.session.state == State.CONSENT
    assert not window.session.turn.consented
    window.deny()
    assert window.preview.image is None
    assert not window.workers


def test_fixture_answer_is_cleared_and_expires(window):
    window.practice()
    window.query.setText("Where is Export?")
    window.ask()
    assert window.preview.annotation is not None
    assert window.session.state == State.ANSWER
    window.expiry = time.monotonic() - 1
    window.tick()
    assert window.preview.annotation is None
    assert window.preview.image is None


def test_late_capture_never_reappears(window):
    window.query.setText("draw circle in the centre")
    window.ask()
    turn = window.session.turn
    window.cancel()
    window.captured(turn.turn_id, Pixels(2, 2, b"\0" * 12, "fake"))
    assert window.preview.image is None


def test_unknown_screen_question_abstains(window):
    window.query.setText("Send this message and run a command")
    window.ask()
    turn = window.session.turn
    window.captured(turn.turn_id, Pixels(2, 2, b"\0" * 12, "fake"))
    assert window.preview.annotation is None
    assert "not connected" in window.message.text()


def test_new_question_clears_previous_frame(window):
    window.practice()
    window.query.setText("Where is Export?")
    window.ask()
    window.fixture = False
    window.query.setText("Another question")
    window.ask()
    assert window.preview.image is None
    assert window.preview.annotation is None


def test_lock_clears_preview(window):
    window.practice()
    window.desktop.on_lock(True)
    assert window.preview.image is None
    assert window.session.turn is None
