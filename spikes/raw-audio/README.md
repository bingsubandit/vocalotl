# Spike M0.3: is the microphone really raw?

Question: which browsers and platforms honour `echoCancellation/noiseSuppression/autoGainControl: false`, and how does
the app find out when the request was ignored or processing was applied anyway? (plan.md, "Input quality")

Files: `index.html` (the whole test page, no build, no server logic), `make-wavs.js` (synthetic inputs), `test.js`
(Playwright run). Run `node test.js` (needs the `playwright` package and its Chromium).

## Evidence level

Verified in this session: only what is marked "observed" (headless Chromium 158, Linux, fake device) or "fetched"
(the page was read during the session). Everything marked "recall" comes from prior knowledge, was not re-checked
against a source here and must be treated as a hypothesis for the device test. No phone or Safari was available.

## Research summary

| Platform                             | Constraints honoured?                                                                                                                                                                                                                                                                                                       | Notes and evidence                                                                                                                                                                                                                                                                                                                                 |
| ------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Chrome / Edge desktop (Chromium)     | Yes (recall; observed on Chromium 158 Linux)                                                                                                                                                                                                                                                                                | Defaults are all on; `false` bypasses WebRTC APM. Observed: raw request gives `echoCancellation/noiseSuppression/autoGainControl: false` in `getSettings()`, defaults request gives all `true`. OS-level processing (Windows "audio enhancements", macOS Voice Isolation mic mode, headset DSP) is below the API and invisible to `getSettings()`. |
| Chrome Android                       | Yes for the WebRTC stage (recall)                                                                                                                                                                                                                                                                                           | Browser stage is switched off; the phone's OEM DSP, or the audio source Android picks, is not reported. Needs a device test; the detectors are the only evidence.                                                                                                                                                                                  |
| Safari macOS                         | Supported since Safari 11 (recall). Early reports that `echoCancellation:false` had no effect on Safari 11 desktop and iOS: WebKit bug 179411 (fetched; the first WebKit reply said it "should work on both MacOs and iOS"; resolution not read).                                                                           | Treat as unknown on current versions until tested. Mic Mode (below) is applied by the system.                                                                                                                                                                                                                                                      |
| Safari iOS 15 to 19                  | Unknown. Hypothesis (recall): the three booleans are accepted, but the user-chosen "Mic Mode" (Standard / Voice Isolation / Wide Spectrum, Control Center, appears for apps using the mic; iOS 15+) is a system effect that `getSettings()` does not report. Voice Isolation would then look like strong noise suppression. | Must be tested on the owner's iPhone in each Mic Mode. The A/B button shows whether the raw request lowers processing compared with defaults.                                                                                                                                                                                                      |
| Firefox desktop                      | Yes (recall); Firefox has `media.getusermedia.aec/agc/noise` prefs behind the same constraints                                                                                                                                                                                                                              | Not tested here (only Chromium is installed).                                                                                                                                                                                                                                                                                                      |
| Firefox Android                      | Unknown                                                                                                                                                                                                                                                                                                                     | Test.                                                                                                                                                                                                                                                                                                                                              |
| Bluetooth headset mics (any browser) | Not controllable                                                                                                                                                                                                                                                                                                            | HFP profile often delivers 8 or 16 kHz narrowband audio and vendor DSP (recall). The page's band-limit check flags it. Tell users to use the built-in or a wired mic.                                                                                                                                                                              |

`getSettings()` truthfulness. It reports what the browser pipeline believes it applied, not what the OS or hardware
did. Observed in Chromium here: with the fake device, `getSettings()` said `channelCount: 2` after asking for 1 and
`sampleRate` 44100 while the default-constraints track said 48000 and the AudioContext ran at 44100. So rate and
channel values in `getSettings()` are not what reaches the AudioWorklet: the worklet's context rate is the
authority (`contextSampleRate` in the report). The AudioContext default rate is the output device's rate and Chrome
resamples the mic to it (recall); do not assume 16 or 48 kHz.

Newer constraints. `voiceIsolation` (a W3C mediacapture-extensions constraint; the spec also defines
voice-isolation effort metrics, fetched) is reported in `getSupportedConstraints()` and `getSettings()` by Chromium 158
here (observed: `voiceIsolation:false`). The page adds `voiceIsolation:false` to the request when supported. MDN lists
`autoGainControl` as "Limited availability / not Baseline" (fetched), so support itself varies. Whether Safari exposes
`voiceIsolation` is unknown (recall: no); the page prints `getSupportedConstraints()` for every device.

Known pitfalls to design around (recall unless stated): Chromium and WebKit may share one capture between several
`getUserMedia` calls, so a later call with different constraints can inherit the first call's processing: reload the
page between raw and default runs; iOS Safari needs a user gesture to start an AudioContext and suspends it when the
page is backgrounded; Chromium on Android can switch to a voice-communication audio source when AEC is on.
Phone processing shifts F0, formants and spectral measures: Sanker et al. 2021, Jannetts et al. 2019 (cited in the
brief, not re-read here).

## What the page detects (all from the 10 s take: silence, soft-loud-soft hum, silence)

Pauses = frames below `p05 + 0.3*(peak - p05)` (20 ms RMS, dBFS), runs of at least 0.6 s. Constants are spike-level
choices, not derived; they are the first thing to revisit.

- Settings ignored: any of the three requested `false` but not `false` in `getSettings()` gives "treat as processed".
- Gating / noise suppression: more than half of pause frames below -90 dBFS (digital silence); or the floor falling
  more than 12 dB during a pause of 1.2 s or more (gate closing).
- AGC: noise floor rising more than 3 dB between 0.1-0.3 s and the last 0.5 s of a pause after voice (gain recovery).
  Weak extra hint: voiced loudness spread (p90 - p10) under 4 dB.
- Band-limiting / resampling: judged only below the normal anti-alias edge (5/12 of the sample rate, 20 kHz at
  48 kHz). Flagged when the pause spectrum (500 Hz bands) falls, from one band to the next, by more than the steepest
  natural noise tilt (brown noise, 6 dB/octave: 6*log2(edge/3 kHz) = 16 dB) and stays that low to the edge, or when a
  band is digital zero (exactly zero power; real capture never is). It does not compare against the 1-3 kHz level.
  Reports "nothing above X kHz" when the rate itself is under 16 kHz. Derivations are in the code comments.
- Voice Isolation: digital zero in the pause spectrum below the edge is the iOS Voice Isolation signature; the page
  then says to switch Mic Mode to Standard. (A very low floor goes with it on the real take, -87 dBFS, but is not
  part of the rule: exact digital zero needs no second condition.)
- A/B button: 4 s of silence with the raw request and 4 s with defaults. Compares both the silence floor and the
  energy above 10 kHz, in either direction, with a 3 dB limit (3x the 1 dB repeat spread of two raw runs). Default
  floor lower = noise suppression; higher = gain applied (Safari voice processing); highs lower = low-pass.
  No difference means either no processing exists on that device or the request is ignored.
- `node test-bands.js` runs the band and A/B checks on the stored `device-results/*.json` arrays.
- Limits: cannot detect gentle slow AGC or mild noise suppression that keeps a plausible floor; the pause must be
  quiet and the take must follow the protocol; the page cannot see the unprocessed truth. A steady reference tone from
  a second device would make the AGC test stronger (not built).

## Playwright result (`node test.js`, Chromium 158 headless, fake device from WAV, Linux)

Synthetic 48 kHz inputs: 2 s noise at -58 dBFS, 5 s 200 Hz harmonic hum soft to -15 dB to soft, 3 s noise.
Processed variants made in Node: feedback AGC (+30 dB max, about 4 dB/s release), hard gate at -50 dBFS, 8-stage 3.8 kHz
low-pass. Raw request on each; last row is the same clean file with browser-default constraints.

| Input           | getSettings (AGC/NS/AEC) | Verdict                                                |
| --------------- | ------------------------ | ------------------------------------------------------ |
| clean           | false/false/false        | no sign of processing                                  |
| agc             | false/false/false        | suspect: floor rises 3.8 dB in pause (AGC recovery)    |
| gate            | false/false/false        | suspect: 100% digital silence in pauses                |
| lowpass         | false/false/false        | suspect: nothing above 4000 Hz                         |
| clean, defaults | true/true/true           | control: bandlimit flagged from 15.5 kHz (WebRTC path) |

Honest caveats: the synthetic processed inputs are written by the same author as the detectors, so this shows the
code works, not that it generalises; the AGC margin (3.8 dB vs 3 dB threshold) is thin; Chromium's own processing of a
clean file with defaults showed no AGC or gating signature (the fake device has no real noise to suppress).
The A/B check is meaningless with the fake device (the looped file contains the hum); it needs a real silent room.

## Device test checklist for the owner

Open the page, tick nothing, do the take, press Download, send the JSON. Quiet room, phone 20 cm from the mouth,
Live Photo irrelevant, no music. On each device do: (1) raw take; (2) A/B button in silence; (3) reload the page
before the next condition.

- iPhone, Safari: Mic Mode Standard, then Voice Isolation, then Wide Spectrum (Control Center while the page records);
  also Low Power Mode on/off if convenient. iOS version noted.
- iPhone, Chrome (it uses WebKit): Standard mode once.
- Android phone, Chrome: built-in mic; then with a wired or USB mic if available.
- Android, Firefox: one take.
- Bluetooth earbuds as input on one phone: expect band-limiting.
- Laptop: Chrome, Edge (Windows), Safari and Chrome (macOS; check macOS Mic Mode Voice Isolation on and off), Firefox.
- Windows: once with "Audio enhancements" on and once off in the sound settings.

## Opening the page on a phone

getUserMedia and AudioWorklet need a secure context (HTTPS, or `localhost`); `file://` and plain `http://<lan-ip>`
fail. GitHub Pages on a private repo needs a paid plan (recall: Pro/Team/Enterprise); nothing was deployed. Options,
for the owner to choose:

1. Temporary tunnel from the laptop: `npx serve spikes/raw-audio` plus `cloudflared tunnel --url http://localhost:3000`
   (or `ngrok http 3000`): public HTTPS URL while it runs; the page is harmless (no upload) but the URL is public.
2. Android only, no hosting: USB debugging, `chrome://inspect` port forwarding, open `http://localhost:3000` on the phone.
3. LAN HTTPS: `mkcert` for the laptop's LAN IP, serve with it, install the mkcert root CA on the phone (iOS: install
   profile, then enable full trust). Private, more steps.
4. One-file drop on a static host (Netlify Drop, a public gist-backed host, a throwaway public repo with Pages),
   deleted afterwards.
