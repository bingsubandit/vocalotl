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

## 2026-12-12: iPhone, iOS 18.7, Safari, Mic Mode Standard, raw request (`*-iphone-*-raw-standard.json`)

- Safari supports only the `echoCancellation` constraint; there is no separate noise-suppression or auto-gain switch. Turning echo cancellation off is the one switch, and it was applied.
- **The raw request is honoured:**
  - no gating;
  - the noise floor is stable (0.9 dB change);
  - full band, with the normal anti-alias roll-off above about 20.5 kHz;
  - loudness is not flattened (10 dB spread).
- **A/B:** the defaults floor is 9.4 dB lower, so Safari's default path processes the audio and the raw request bypasses it.
- **Level is low:** voice peak -41 dBFS against a -66.5 dBFS floor. With no auto gain, the app needs a level check that asks the user to hold the phone closer when speech is too quiet.

## 2026-12-12: iPhone, iOS 18.7, Safari, Mic Mode Voice Isolation, raw request (`*-iphone-*-raw-voiceisolation.json`)

- **Voice Isolation DOES process the raw capture on iOS**, unlike on Mac Chrome. Safari reports the same settings as in Standard (`echoCancellation: false`), so the page cannot see the mode.
- **Its signature in the audio:**
  - The pause floor is -87 dBFS, against -66.5 in Standard: about 20 dB of noise removed.
  - The spectrum is hard-cut at about 14 kHz, with digital zero (-200 dB) from about 15 kHz up.
  - Energy above 7 kHz is -78 dB relative to 1-3 kHz, against -32 in Standard.
- **A/B:** raw is 9.6 dB below the defaults. The defaults floor (-78.4) equals the Standard run's, so the mode changes the raw path, not the echo-cancelling one.
- **Page bug:** the band-limit check said "reaches 24 kHz" although every band above about 15 kHz is digital zero. Fix it together with the steep-drop check.
- **Implication for the app:**
  - Detect this signature: near-zero energy above about 15 kHz, plus an unusually low floor.
  - Then ask the user to switch Mic Mode to Standard. ML voice isolation may change the spectral envelope, harmonics and /s/, so treat it as unsupported until measured.

## 2026-12-12: iPhone, iOS 18.7, Safari, Wide Spectrum

- Not tested: Control Center shows Wide Spectrum greyed out for Safari, so users can't select it there. Users can only choose Standard or Voice Isolation, and the app detects Voice Isolation from the audio.

## 2026-12-12: MacBook Air built-in mic, Safari 26.6, raw request (`*-mac-safari26.6-raw.json`)

- **Raw is honoured:**
  - full band to about 23 kHz, with the mic hiss intact (about -68 dBFS);
  - no gating;
  - 13.6 dB loudness spread.
- **A/B:** the defaults floor is 12 dB HIGHER than raw. Safari's echo-cancel path (Apple voice processing) applies gain, so a processed floor can sit above raw, not only below it. The page's floor-only A/B verdict ("unexpected") is therefore wrong for Safari. The A/B check should test for a difference in either direction, plus the band change.
