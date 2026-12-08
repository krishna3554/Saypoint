"""Read-only capability inventory. Does not open a microphone or request capture."""

import importlib.util
import json
import os
import shutil
import subprocess


def command(argv):
    try:
        result = subprocess.run(argv, capture_output=True, text=True, timeout=5)
        return result.stdout.strip() if result.returncode == 0 else "unavailable"
    except (OSError, subprocess.TimeoutExpired):
        return "unavailable"


def main():
    results = {
        "session": os.environ.get("XDG_SESSION_TYPE", "unknown"),
        "desktop": os.environ.get("XDG_CURRENT_DESKTOP", "unknown"),
        "gnome": command(["gnome-shell", "--version"]),
        "python_gi": importlib.util.find_spec("gi") is not None,
        "whisper_cli": bool(shutil.which("whisper-cli")),
        "tesseract": bool(shutil.which("tesseract")),
    }
    try:
        import gi

        for namespace in ("Gst", "GstApp", "GstVideo"):
            gi.require_version(namespace, "1.0")
        results["capture_typelibs"] = True
    except (ImportError, ValueError):
        results["capture_typelibs"] = False
    for name in ("ScreenCast", "GlobalShortcuts"):
        results[name] = command(
            [
                "gdbus",
                "call",
                "--session",
                "--dest",
                "org.freedesktop.portal.Desktop",
                "--object-path",
                "/org/freedesktop/portal/desktop",
                "--method",
                "org.freedesktop.DBus.Properties.GetAll",
                f"org.freedesktop.portal.{name}",
            ]
        )
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
