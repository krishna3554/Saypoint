# Build status · 2026-12-08

Source: `/home/krishna-lokhande/Documents/Obsidian Vault/Linux Voice Assistant - End-to-End Build Plan.md`.
The source note has not been changed. This is a development alpha, not production ready.

## Implemented

- Separate popup and full-screen entry points; D-Bus reuses the running instance.
  Popup starts the portal consent flow immediately; Home starts no capture or mic.
- Single-monitor, single-frame ScreenCast/PipeWire adapter with denial/cancellation,
  file descriptor cleanup, UI hiding before acquisition and in-memory expiry.
- Freehand closed lasso on a frozen preview, local masked crop, exact upload preview,
  stale selection rejection and no full-desktop upload fallback.
- Explicit bounded Qt recording, disconnect handling, editable cloud transcription,
  typed fallback and configurable OpenAI vision/transcription models.
- Local-only default; key readiness without secret display; owner-only env file reader;
  bounded cancellable provider calls, stale-result rejection and plain-text output.
- Configurable GNOME shortcut with conflict detection, application-menu launcher,
  GNOME 46 top-bar/placement extension and separate experimental test ring.

## Verified here

- Ubuntu 24.04, GNOME 46.0, X11, Python 3.12.3. Actual X11 empty-Home startup passed.
- 72 automated tests passed, including isolated D-Bus entrypoint handoff, cancellation,
  masked-pixel payloads, mock provider/portal behavior and synthetic GStreamer RGB stride.
- The pipeline check used official Ubuntu GstApp/GstVideo typelibs extracted under
  `/tmp`, without installing system packages. Normal capture still needs those packages.
- ScreenCast v5 available; GlobalShortcuts portal absent. Custom shortcut
  Super+Alt+V was registered and read back; conflicting shortcuts were rejected.
- Application launcher installed and desktop-file validation passed.
- Synthetic crop preview rendered and visually inspected. No private screen was captured
  or uploaded and no physical microphone was opened during testing.
- Native synthetic microphone capture, valid silent WAV and stop passed without warnings.
  The test exposed a PySide QAudio/QtAudio enum mismatch;
  fixed using QtAudio and querying state directly in the callback.
- Wheel rebuilt and contents audited (code, tokens, entry point; no captures or credentials).
  Shell archive contents and installed compiled schema verified; syntax/schema checks passed. Shell archive
  installed, but live Shell does not discover it until logout/login; enablement pending.

## Open gates

- Secure key setup completed after the picker selection and local destination confirmation.
  Saypoint loads the ignored owner-only `.env.local`. A synthetic text request returned
  HTTP 429 (quota/rate limit); no successful live answer yet. Vision/audio remain untested.
- Real portal capture/deny/revoke, Wayland placement, mixed DPI, multiple monitors,
  physical mic disconnect, lock/suspend and accessibility need desktop acceptance.
- Original-plan local whisper.cpp, OCR grounding, cited search, speech output, trusted
  live-desktop marking, undo, onboarding, signed packaging and pilot benchmarks pending.
- No DEB, signing, upgrade/rollback or clean-machine installation validation yet.
- GitHub repository was empty when checked; no default branch or PR base exists.
  No default-branch push, PR, merge or release has been performed.

Automated fixtures and X11 startup do not satisfy Wayland release gates.
