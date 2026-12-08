"""GNOME's custom keyboard binding is the supported portal-less shortcut fallback."""

import os
import shlex
import sys
from pathlib import Path

SHORTCUT_PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/saypoint/"


def launch_command(mode="popup"):
    # The installed console entry point has an absolute interpreter and no cwd dependency.
    executable = Path(sys.executable).parent / "saypoint"
    if not executable.is_file():
        raise RuntimeError("Install Saypoint first with uv sync, then register the shortcut.")
    return shlex.join([str(executable), "--" + mode])


def install_shortcut(accelerator):
    import gi

    gi.require_version("Gio", "2.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gio, Gtk

    key, mods = Gtk.accelerator_parse(accelerator)
    if not key or not mods or not Gtk.accelerator_valid(key, mods):
        raise ValueError("Choose a shortcut with modifiers, for example <Super><Alt>v.")
    normalized = Gtk.accelerator_name(key, mods)
    source = Gio.SettingsSchemaSource.get_default()
    schemas, _ = source.list_schemas(True)
    # Scan desktop binding schemas and user custom bindings, not unrelated preferences.
    for schema_id in schemas:
        if schema_id not in {
            "org.gnome.desktop.wm.keybindings",
            "org.gnome.shell.keybindings",
            "org.gnome.mutter.keybindings",
            "org.gnome.settings-daemon.plugins.media-keys",
        }:
            continue
        settings = Gio.Settings.new(schema_id)
        schema = source.lookup(schema_id, True)
        for name in schema.list_keys():
            variant = settings.get_value(name)
            if variant.get_type_string() != "as" or name == "custom-keybindings":
                continue
            for existing in variant.unpack():
                if Gtk.accelerator_parse(existing) == (key, mods):
                    raise ValueError(f"Shortcut conflicts with GNOME's {name}. Choose another.")
    parent = Gio.Settings.new("org.gnome.settings-daemon.plugins.media-keys")
    paths = list(parent.get_strv("custom-keybindings"))
    for path in paths:
        other = Gio.Settings.new_with_path(
            "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding", path
        )
        if path == SHORTCUT_PATH:
            if other.get_string("name") not in ("", "Saypoint"):
                raise ValueError("The Saypoint shortcut slot is used by another application.")
        elif Gtk.accelerator_parse(other.get_string("binding")) == (key, mods):
            raise ValueError("Shortcut is already assigned to another custom command.")
    own = Gio.Settings.new_with_path(
        "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding", SHORTCUT_PATH
    )
    own.delay()
    for name, value in {
        "name": "Saypoint",
        "command": launch_command(),
        "binding": normalized,
    }.items():
        if not own.set_string(name, value):
            own.revert()
            raise RuntimeError("GNOME refused the shortcut settings.")
    own.apply()
    if SHORTCUT_PATH not in paths:
        if not parent.set_strv("custom-keybindings", paths + [SHORTCUT_PATH]):
            raise RuntimeError("GNOME refused to enable the shortcut.")
    Gio.Settings.sync()
    # Read back persisted state, not just a label in our UI.
    if own.get_string("binding") != normalized or SHORTCUT_PATH not in parent.get_strv(
        "custom-keybindings"
    ):
        raise RuntimeError("Shortcut registration could not be verified.")
    return normalized


def install_launcher():
    directory = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "applications"
    directory.mkdir(parents=True, exist_ok=True)
    executable = Path(sys.executable).parent / "saypoint"
    # Desktop Exec has its own quoting rules, unlike GNOME's command-line parser.
    escaped = str(executable).replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
    (directory / "org.saypoint.App.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=Saypoint\n"
        "Comment=Ask about a selected part of your screen\n"
        f'Exec="{escaped}" --app\nIcon=audio-input-microphone\n'
        "Terminal=false\nCategories=Utility;Accessibility;\nStartupWMClass=Saypoint\n"
    )
