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
  HTTP 429: `credit_balance_exhausted`, type `insufficient_quota`. This is exhausted
  API balance, not transient throttling. No successful live answer yet; vision/audio
  remain blocked. Billing was not changed and private content was not transmitted.
- Real portal capture/deny/revoke, Wayland placement, mixed DPI, multiple monitors,
  physical mic disconnect, lock/suspend and accessibility need desktop acceptance.
- Original-plan local whisper.cpp, OCR grounding, cited search, speech output, trusted
  live-desktop marking, onboarding, signed packaging and pilot benchmarks pending.
- No DEB, signing, upgrade/rollback or clean-machine installation validation yet.
- GitHub repository was empty when checked; no default branch or PR base exists.
  No default-branch push, PR, merge or release has been performed.

Automated fixtures and X11 startup do not satisfy Wayland release gates.

## Follow-up validation

- Added bounded selection undo and clear; history is discarded when its frame clears.
- Added distinct sanitized messages for exhausted quota, temporary throttling, and
  unclassified HTTP 429. Tests cover malformed errors without echoing response bodies.
- Fifty synthetic capture/record/stop turns clear context and return indicators to off.
  This checks state cleanup, not real-device leak measurements or suspend/reconnect.
- Native X11 empty-Home and temporary silent-microphone checks passed again.
- Current GStreamer run skips: system GstApp/GstVideo remain missing; the earlier
  temporary typelibs are no longer available. The historical synthetic pass stands.
- GitHub publication is gated on live AI and outstanding desktop acceptance. Owner
  authorized a minimal main baseline if necessary, focused PRs and normal merges only
  after those gates pass. No baseline, PR, push or merge has been performed.

- Final regression: 76 passed, 1 skipped (missing GStreamer base typelibs); lint and
  formatting pass. Current wheel content audit passed, including exclusion of credentials
  and captured media. Installed into a separate temporary environment for startup checks.

## December 20 continuation

- Refreshed the native interface against the official Clicky site/changelog: dotted
  light workspace, flat cards, sidebar Home and compact popup. Rendered Home for review.
- Regression suite: 76 passed, 1 skipped for missing GStreamer base typelibs.
- Live synthetic text retry still returns HTTP 429 exhausted quota. End-to-end cloud
  vision/transcription cannot be certified without available API credits.
- Latest owner request explicitly asks to push development code. Feature-branch publication
  is authorized; remaining acceptance gates still prevent claiming completion or merging.

## PR hardening pass

- A new improvement branch targets the existing GitHub default branch,
  `codex/desktop-assistant-alpha`; creating `main` is unnecessary for this PR.
- Releasing a lasso outside the image now rejects the selection. Undoing an unfinished
  or rejected stroke restores the previous completed selection instead of deleting it.
- Capture validates dimensions, stride, offset and mapped-buffer length before copying
  RGB rows. Truncated frames are rejected instead of reaching Qt image construction.
- Added a threaded synthetic flow through recording, editable transcription, reviewed
  crop upload and answer display using a mock API client. This is not live-AI evidence.
- Validation: 87 tests passed, one GStreamer test skipped for missing system typelibs;
  Ruff lint/format and native X11 startup smoke passed.
- Live API credit exhaustion and actual Wayland/device acceptance remain open. GitHub
  does not permit an author to approve their own PR; independent approval is outstanding.
