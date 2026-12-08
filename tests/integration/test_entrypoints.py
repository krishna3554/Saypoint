"""Exercise the installed CLI and a second-process D-Bus activation on an isolated bus."""

import os
import shutil
import subprocess
import sys

import pytest


def test_popup_then_menu_uses_one_instance():
    if not shutil.which("dbus-run-session"):
        pytest.skip("dbus-run-session unavailable")
    script = """
import sys
from PySide6.QtCore import QProcess, QTimer
from PySide6.QtWidgets import QApplication
from app.adapters.capture.portal import Pixels
from app.ui import window as ui
from app.__main__ import main

captures = []
async def synthetic_capture(turn, before_frame=None):
    assert turn.consented
    captures.append(turn.turn_id)
    return Pixels(20, 20, b"\\0" * 1200, "synthetic")
ui.capture = synthetic_capture
Original = ui.Window
class CheckedWindow(Original):
    def __init__(self):
        super().__init__()
        QTimer.singleShot(300, self.check_popup)
    def check_popup(self):
        try:
            assert self.mode == "popup" and not self.isFullScreen()
            assert len(captures) == 1 and self.canvas.image is not None
            assert not self.mic.active
            self.client = QProcess(self)
            self.client.finished.connect(self.check_menu)
            self.client.start(sys.executable, ["-m", "app", "--app"])
        except Exception:
            QApplication.exit(2)
    def check_menu(self, code, status):
        try:
            assert code == 0
            assert self.mode == "app" and self.isFullScreen()
            assert len(captures) == 1 and self.canvas.image is None
            assert not self.mic.active
            self.cancel()
            print("ENTRYPOINTS_OK")
            QApplication.exit(0)
        except Exception:
            QApplication.exit(3)
ui.Window = CheckedWindow
sys.argv = ["saypoint", "--popup"]
raise SystemExit(main())
"""
    result = subprocess.run(
        ["dbus-run-session", "--", sys.executable, "-c", script],
        capture_output=True,
        text=True,
        timeout=15,
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
    )
    assert result.returncode == 0, result.stderr[-2000:]
    assert "ENTRYPOINTS_OK" in result.stdout
