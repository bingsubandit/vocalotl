# Device results from the mic test page

Reports from the owner's devices, with `deviceId` and `groupId` removed.

## 2026-12-12: MacBook Air built-in mic, Chrome 158, macOS

- **Raw request** (`*-raw.json`): Chrome honoured it.
  - `getSettings` shows echo cancellation, noise suppression and auto gain all off.
  - Pause noise stays flat at about -62 dBFS from 11.5 kHz up to about 23 kHz. That is a full-band signal, so the page's "bandlimit suspect" is a false alarm: the detector compares against the 1-3 kHz room-noise level instead of looking for a steep drop.
  - Energy above 7 kHz relative to the speech band: -25.6 dB.
- **Defaults** (`*-defaults.json`): Chrome's call processing is on.
  - The pause spectrum falls steeply from about 12 kHz to below -120 dBFS by 16.5 kHz, a real low-pass.
  - Energy above 7 kHz: -56.3 dB, about 30 dB less than raw.
  - The pause floor is 3.6 dB lower.
- **The A/B button** compares only the broadband silence floor, with a 3 dB threshold. It gave 3.6 dB in one run (pass) and 2.9 dB in the other (inconclusive) on the same device. It is too weak to rely on.

**Conclusion:** on Chrome for Mac, the app can get unprocessed audio by asking for it, and must ask: the defaults strip high frequencies and suppress noise.

**Page fixes to make:**
- Make the band-limit check look for a steep drop, not a level relative to 1-3 kHz.
- Make A/B compare the energy above 10 kHz, not the broadband floor.

## 2026-12-12: same Mac, Chrome 158, macOS Mic Mode set to Voice Isolation, raw request (`*-raw-voiceisolation.json`)

- Chrome still reports `voiceIsolation: false`. It can't see the macOS Mic Mode.
- **No sign that Voice Isolation was applied:**
  - No gating; full band up to about 23 kHz.
  - The mic's own hiss floor above 12 kHz is unchanged (about -62 dBFS).
  - Room noise from 0.5 to 11 kHz was about 8 dB lower than in the Standard take. That is far less than Apple's voice isolation normally removes, and a quieter room would explain it equally well.
  - Likely cause: macOS Mic Modes apply only to apps using Apple's voice-processing path, which a raw request does not use. This is unconfirmed.
- **A/B:** defaults sit 7.4 dB below raw. Chrome's own processing still works on top.
- **Decision (owner, 2026-12-12): the fan test is skipped.** We assume that macOS Mic Modes do not affect a raw Chrome capture. Revisit only if real users report otherwise.
