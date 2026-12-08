"""Check known native prerequisites before Qt can abort the process."""

import ctypes
import os


def startup_error(environ=None, load_library=None):
    env = os.environ if environ is None else environ
    load = ctypes.CDLL if load_library is None else load_library
    platform = env.get("QT_QPA_PLATFORM", "").split(":", 1)[0]
    uses_xcb = platform == "xcb" or (
        not platform
        and (
            env.get("XDG_SESSION_TYPE") == "x11"
            or (env.get("DISPLAY") and not env.get("WAYLAND_DISPLAY"))
        )
    )
    if uses_xcb:
        try:
            load("libxcb-cursor.so.0")
        except OSError:
            return (
                "Saypoint cannot start: Qt's X11 cursor library is unavailable.\n"
                "On Ubuntu, install it in your terminal:\n\n"
                "  sudo apt install libxcb-cursor0\n\n"
                "Then run Saypoint again."
            )
    return None
