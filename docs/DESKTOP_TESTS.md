# Desktop acceptance matrix

Use synthetic material on the shared display. Record session and backend versions.
No X11 result satisfies a Wayland gate.

| Check | Automated / local evidence | Real Wayland |
| --- | --- | --- |
| Home opens full-screen without capture/mic | X11 startup + Qt tests pass | Pending |
| Shortcut popup immediately starts picker | Mocked Qt + isolated D-Bus pass; binding read back | Pending |
| Second menu launch reuses instance and opens Home | Isolated D-Bus subprocess test passes | Pending |
| Portal selection / denial / cancellation / FD cleanup | Mocked lifecycle passes | Pending |
| One RGB frame / correct stride / pipeline teardown | Real GStreamer synthetic source passes | Pending |
| Circle/lasso crop and excluded pixels | Pixel-level tests and preview inspection pass | Pending |
| 100%, 125%, 150%, portrait and monitor offsets | Geometry fixtures pass | Pending |
| Full frame never sent without region | Mock provider payload tests pass | Pending |
| Mic recording, stop, bounded WAV | Silent virtual source native smoke | Physical-device checks pending |
| Mic unplug / source permission changes | Handling implemented | Pending |
| Cloud transcription and answer | Mocks pass; key configured; live text request returned 429 | Pending |
| Esc/Stop, expiry, stale replies, lock hooks | Qt tests pass; global Esc absent | Pending |
| Monitor unplug / scale changes | Geometry tests and cancellation hooks | Pending |
| Top-bar menu / popup placement / test ring click-through | JS/schema checks only; Shell reload needed | Pending |
| Shortcut conflicts | Two conflicts rejected; Super+Alt+V registered | Physical invocation pending |
| Orca / keyboard / high contrast / 150% text | Pending | Pending |
| Ten turns without stale work or leaked resources | Pending | Pending |
| Signed package install / upgrade / rollback | Wheel build only | Pending |
