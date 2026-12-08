import pytest

from app.core.startup import startup_error


def missing(_):
    raise OSError("Library not found")


@pytest.mark.parametrize(
    "env",
    [
        {"XDG_SESSION_TYPE": "x11"},
        {"DISPLAY": ":0"},
        {"QT_QPA_PLATFORM": "xcb", "WAYLAND_DISPLAY": "wayland-0"},
    ],
)
def test_x11_missing_cursor_gives_install_command(env):
    assert "sudo apt install libxcb-cursor0" in startup_error(env, missing)


@pytest.mark.parametrize("platform", ["offscreen", "minimal", "wayland", "wayland-egl"])
def test_other_backends_do_not_require_xcb(platform):
    assert startup_error({"QT_QPA_PLATFORM": platform, "DISPLAY": ":0"}, missing) is None


def test_available_cursor_allows_startup():
    assert startup_error({"XDG_SESSION_TYPE": "x11"}, lambda _: object()) is None
