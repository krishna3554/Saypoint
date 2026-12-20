# Reference interaction and Linux differences

Reviewed the official [HeyClicky site](https://www.heyclicky.com/),
[changelog](https://www.heyclicky.com/changelog), and portions of its linked
[spatial-context demo](https://www.youtube.com/watch?v=bLnkvjw7j84).
The demo shows pointing/circling a region and asking about it. The changelog describes
voice activation, spatial selection, typed fallback and device/monitor fixes.
This review is not an exhaustive replay or a claim of feature parity.

Saypoint implements a shortcut, a compact question UI, region selection and typed/voice
input. Linux requires a system screen-sharing consent step. Selection currently occurs
on the frozen preview after consent, not as a live cursor trail across arbitrary apps.
Only the masked region is supplied to vision; full-screen fallback is disallowed.
Recording and upload are separate explicit steps. Spoken answers are not implemented.

The [ScreenCast portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html)
provides capture consent; GNOME custom shortcuts are the local fallback when the
GlobalShortcuts portal is absent. The optional GNOME 46 extension provides placement
and a top-bar menu because Wayland applications cannot assume absolute placement.
Its actual desktop behavior remains an acceptance gate.

Audio follows [Qt QAudioSource](https://doc.qt.io/qt-6/qaudiosource.html) and QtAudio enums.
Cloud adapters follow the official [speech-to-text guide](https://developers.openai.com/api/docs/guides/speech-to-text)
and [GPT-4.1 mini model documentation](https://developers.openai.com/api/docs/models/gpt-4.1-mini).
The original plan's local whisper path remains separate outstanding work.

## December 20 interface pass

Revisited the official site and v1.1.7 changelog. Its documented design uses soft dotted
backgrounds, flat cards and a compact island, with a larger chat surface and sidebar.
Saypoint now uses a light dotted workspace, quieter rounded cards, a Home sidebar,
compact popup headings and selection controls shown only when a frame exists.
This is a native Linux adaptation, not an assertion of exact visual or feature parity.
