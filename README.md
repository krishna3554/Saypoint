# Saypoint

Linux screen assistant alpha for Ubuntu 24.04 / GNOME 46, based on the Obsidian
**Linux Voice Assistant — End-to-End Build Plan**. Desktop and cloud release gates
remain open; see [status](docs/STATUS.md).

## Install and run

Install native prerequisites once:

```bash
sudo apt install libxcb-cursor0 python3-gi gir1.2-gtk-3.0 gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0 gstreamer1.0-pipewire
uv venv --python /usr/bin/python3 --system-site-packages
UV_CACHE_DIR=/tmp/saypoint-uv-cache uv sync --python /usr/bin/python3 --extra dev
.venv/bin/saypoint --app
```

`uv sync` installs Python packages, not Ubuntu libraries. The X11 startup check
explains a missing `libxcb-cursor0` before Qt aborts. Existing development environments
already have system-site-packages enabled.

- `saypoint --app`: full-screen Home; no capture or recording on entry.
- `saypoint --popup` (also the default): compact quick ask; immediately opens the
  system screen-sharing picker. Choose a monitor or cancel.
- `saypoint --demo`: offline practice fixture from the first milestone.

Commands above use `.venv/bin/saypoint`; the installed console entry point works
from any directory. Register the app-menu launcher and a configurable shortcut:

```bash
.venv/bin/saypoint --install-desktop --shortcut '<Super><Alt>v'
```

Settings also exposes these actions. Registration checks existing GNOME bindings
and refuses conflicts. The shortcut opens quick ask; the application menu opens Home.

## Ask about a region

1. Open quick ask and approve one monitor in the system picker. Saypoint hides itself
   briefly, receives one frame in memory, and closes the sharing session.
2. Draw a closed circle or lasso on the frozen preview. Review the cropped image:
   pixels outside the selection are black. Only this masked crop can be sent.
   Undo selection restores the previous region; Clear selection removes selection history.
3. Type a question, or explicitly **Record**, stop, then **Transcribe**. Transcription
   uploads the recording; its editable text is returned to the question field.
4. Explicitly send the question. An image requires a valid selected region; there is
   no full-desktop fallback. Text-only questions work without a captured frame.

Local-only mode is enabled by default and blocks provider requests. Cloud use needs
an OpenAI key and local-only disabled in Settings. Secure key setup completed for this checkout. The first live test returned `credit_balance_exhausted` (HTTP 429); successful cloud answers remain unverified. Never paste a key into a chat or commit it. The app reads
`OPENAI_API_KEY`, or an owner-only (0600) `.env.local` / XDG `saypoint/.env` file.
Vision and transcription models are configurable; defaults are `gpt-4.1-mini` and
`gpt-4o-mini-transcribe`.

Recording is explicit, at most 30 seconds, and stays in memory until Transcribe.
No screenshot, audio or transcript is written by the app. Responses use `store=False`;
that is not a guarantee of zero provider retention. Python/Qt cannot guarantee secure
memory erasure. The current transcription adapter is cloud-based; local whisper.cpp
from the original plan remains pending.

Esc while focused or Stop clears the turn and cancels work. Top-bar Stop is available
with the Shell extension. Frame/audio expiry, lock/suspend and display changes cancel
work; actual desktop signal delivery still needs acceptance testing. Global Esc is
not registered. No computer-control actions, continuous recording or telemetry exist.

## Optional GNOME 46 integration

```bash
gnome-extensions pack shell/gnome46 --out-dir dist --force
gnome-extensions install --force dist/saypoint@local.shell-extension.zip
```

Log out and back in so Shell discovers a newly installed extension, then enable:

```bash
gnome-extensions enable saypoint@local
gsettings --schemadir ~/.local/share/gnome-shell/extensions/saypoint@local/schemas set org.gnome.shell.extensions.saypoint executable '/home/krishna-lokhande/Saypoint/.venv/bin/saypoint'
```

Substitute your checkout path. The extension adds Quick ask, full app and Stop to the
top bar and positions Saypoint's popup at the top on Wayland. Native placement and
click-through are unverified. Disable with `gnome-extensions disable saypoint@local`.
The separate expiring test ring is not connected to captured-screen coordinates.

## Validation and packaging

```bash
.venv/bin/ruff check app tests scripts
.venv/bin/ruff format --check app tests scripts
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q
QT_QPA_PLATFORM=offscreen .venv/bin/saypoint --smoke-test
.venv/bin/python scripts/doctor.py
node --input-type=module --check < shell/gnome46/extension.js
UV_CACHE_DIR=/tmp/saypoint-uv-cache uv build --wheel
```

Automated tests use synthetic pixels and mocked provider/portal calls. The opt-in
`PYTHONPATH=. .venv/bin/python tests/manual/synthetic_microphone.py` creates a temporary
silent virtual microphone and removes it afterward; it never selects a physical mic.
Some restricted sandboxes block Qt or threaded shutdown; run tests in a normal terminal.
The wheel and extension archive are development artifacts, not a signed Linux release.
See the [desktop matrix](docs/DESKTOP_TESTS.md) and [reference comparison](docs/REFERENCE.md).
