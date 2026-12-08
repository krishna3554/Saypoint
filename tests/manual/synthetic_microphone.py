"""Opt-in desktop smoke test. Records only an explicitly created silent virtual source.

Run from repository root: python -m tests.manual.synthetic_microphone is not required;
use PYTHONPATH=. .venv/bin/python tests/manual/synthetic_microphone.py.
"""

import io
import subprocess
import wave
from uuid import uuid4

from PySide6.QtCore import QTimer
from PySide6.QtMultimedia import QMediaDevices
from PySide6.QtWidgets import QApplication

from app.adapters.audio.microphone import Microphone


def pactl(*args):
    return subprocess.check_output(["pactl", *args], text=True, timeout=5).strip()


def main():
    name = "saypoint_test_" + uuid4().hex[:8]
    modules = []
    outcome = []
    try:
        modules.append(pactl("load-module", "module-null-sink", f"sink_name={name}"))
        modules.append(
            pactl(
                "load-module",
                "module-remap-source",
                f"master={name}.monitor",
                f"source_name={name}_input",
                "source_properties=device.description=SaypointSyntheticTest",
            )
        )
        app = QApplication([])
        microphone = Microphone()

        def fail(message):
            outcome.append("FAIL: " + message)
            microphone.cancel()
            app.quit()

        def completed(data):
            with wave.open(io.BytesIO(data), "rb") as source:
                samples = source.readframes(source.getnframes())
                if not samples or any(samples):
                    fail("Synthetic source did not produce silence")
                    return
            if microphone.active:
                fail("Microphone remained active after finish")
                return
            outcome.append("PASS: native Qt recording produced a valid silent WAV and stopped")
            app.quit()

        def start():
            devices = [
                d for d in QMediaDevices.audioInputs() if d.description() == "SaypointSyntheticTest"
            ]
            if len(devices) != 1:
                fail("Synthetic microphone is unavailable; no other input was opened")
                return
            try:
                microphone.start(bytes(devices[0].id()).hex())
            except RuntimeError as exc:
                fail(str(exc))
                return
            QTimer.singleShot(1500, microphone.finish)

        microphone.completed.connect(completed)
        microphone.failed.connect(fail)
        QTimer.singleShot(500, start)
        QTimer.singleShot(6000, lambda: fail("Timed out"))
        app.exec()
        print("\n".join(outcome))
        return 0 if outcome and all(s.startswith("PASS") for s in outcome) else 1
    finally:
        for module in reversed(modules):
            subprocess.run(["pactl", "unload-module", module], capture_output=True, timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
