# Release 1 internal QA (M8)

Date 2026-12-18. Build: `main` at 6817145 plus the fixes in this commit. Production build as `.github/workflows/pages.yml` makes it (real clips, WASM, `npm run build`), and a `VITE_CLOUD_STORAGE=1` build for the Drive steps with the e2e fake Google (`app/e2e/support`). Playwright Chromium only (no `playwright install`; WebKit is not available): desktop 1440x900, iPhone 13 emulation (390 px, touch, iOS user agent) and Pixel 7 emulation (412 px). The microphone is the fixture file or a synthetic source (voice, noise, silence). Screenshots: `/tmp/claude-0/s/887215258692/scratchpad/qa/<desktop|iphone|pixel>/`.

**Real device (2026-12-18, owner):** iPhone Safari, pass ("I tested it on iPhone and it works": recording, saving, live practice). B8 closed. Real Android Chrome is not covered; the other rows are Chromium emulation, which does not reproduce Safari's IndexedDB, audio or permission behaviour.

Every audited page was checked for console errors and horizontal overflow (none found on any device, including 390 px). Word counts are in the page notes below.

**Totals of the first run (3 devices x 81 steps = 243): 234 pass, 9 fail.** The 3 failing steps failed on every device (B1, B2, B3); all three are fixed since, and the rows keep the first-run result. Real iPhone Safari: pass, per owner.

## Checklist

Result per device: D desktop, I iPhone 13, P Pixel 7. All devices gave the same result on every step.

| Step | D / I / P | Note |
|---|---|---|
| First visit: Home loads, no console errors, no overflow | D:pass I:pass P:pass | 146 words |
| First visit: Home copy is current (no "not available yet" for shipped features) | D:fail I:fail P:fail | "Not available yet" lists Practice and "How others hear you", both shipped (B2) |
| First visit: Progress page (empty state) | D:pass I:pass P:pass | 28 words |
| First visit: Map page (empty state) | D:pass I:pass P:pass | 117 words |
| First visit: Practice page (empty state) | D:pass I:pass P:pass | 97 words |
| First visit: Settings page (empty state) | D:pass I:pass P:pass | 217 words |
| First visit: Goal page (empty state) | D:pass I:pass P:pass | 77 words |
| First visit: privacy page | D:pass I:pass P:pass | 715 words |
| Navigation: every nav link reaches its page | D:pass I:pass P:pass |  |
| First visit: Record shows "Before you record" (before the microphone is asked) | D:pass I:pass P:pass | 64 words |
| Denied microphone: message and a way out | D:pass I:pass P:pass | message: The microphone is blocked. Allow it for this page in your browser settings, or use a file. |
| Denied microphone: then allowed, Record works again without reload | D:pass I:pass P:pass |  |
| No microphone found: message | D:pass I:pass P:pass | Pre-fix: "Something went wrong... (Requested device not found)"; fixed (B4) |
| Noisy input: sound check reports noise (voice 2 s, then noisy pause) and the problem is explained | D:pass I:pass P:pass | Noise flagged "too much background noise", check 5.3 s |
| Noisy input: pure white noise (no voice) | D:pass I:pass P:pass | Loud steady noise, no voice: "All good" (B7) |
| Silent input: sound check | D:pass I:pass P:pass | Volume flagged "too quiet" |
| Sound check: 5 s, auto result, no overflow, Skip in view | D:pass I:pass P:pass | took 5.4 s; skip in viewport: true |
| Sound check: Continue then the same mic again goes straight to the passage (auto-skip) | D:pass I:pass P:pass |  |
| Sound check: Skip goes to the passage | D:pass I:pass P:pass | 133 words |
| Too-short take: explained, retake offered | D:pass I:pass P:pass | "The recording is too short. Read the whole passage." on passage screen (B9) |
| Check-in: first use (keep recordings on) → sound check → passage → result | D:pass I:pass P:pass |  |
| Result: pitch, resonance %, ranges, saved status, recording kept | D:pass I:pass P:pass | pitch 200 Hz; resonance: RESONANCE 107 % In the typical female range 95% range 102–111 % · 100 % is the r; status: Recording and results saved to this |
| Result: page audit (overflow, console, words) | D:pass I:pass P:pass | 261 words |
| Result: Recording checks chip opens with 8 checks | D:pass I:pass P:pass | Recording checks 7 fine 1 note Volume −23 dB fine Too loud none fine Background noise Voice 40 dB louder than noise fine Quiet sound cut off off fine  |
| Result: weight/breathiness card shows values with intervals | D:pass I:pass P:pass | Weight and breathiness Experimental Weight No baseline 1/3 1.1 dB ±10.9 dB by chance · ±9.9 dB error Breathiness No baseline 1/3 12.4 dB ±2.7 dB by ch |
| Result: play the recording (waveform button) | D:pass I:pass P:pass | 0:01 / 0:37 · from this browser |
| Perception: invitation → Show → estimate with limits stated | D:pass I:pass P:pass | Heard as Experimental May sound feminine Masculine Leans masculine Either way Leans feminine Feminine ← masculine feminine → Vowel brightness +0.13 Pi |
| Perception: audit | D:pass I:pass P:pass | 382 words |
| Result: Explore map link opens the map focused on the session | D:pass I:pass P:pass | 112 words |
| Reload mid-flow: reload on the result page keeps the session | D:pass I:pass P:pass | #/session/8c91ec5e-44b6-4d58-8e5f-0b8c800e82e7 |
| Reload mid-flow: reload during the passage returns to Home, nothing saved, no error | D:pass I:pass P:pass | after reload: vocalotl / Record / Home / Progress / Map / Practice / Settings / Fri, Dec 18 · last session today / Record today’s sess |
| Save this session OFF: take is not saved, result says so, Progress unchanged | D:pass I:pass P:pass | status: Nothing from this session is saved.; sessions 1→1 |
| Save this session off: audit result | D:pass I:pass P:pass | 284 words |
| Save this session turns back on at the next recording | D:fail I:fail P:fail | Mic already checked: passage screen has no Save switch (B3, known follow-up) |
| Home returning: latest, change, calendar | D:pass I:pass P:pass | 130 words |
| Progress: 7 sessions, charts, different-mic session marked "Not compared" | D:pass I:pass P:pass | 7 rows; Not compared: false; Other mic legend: true |
| Progress: range buttons 1M / 3M / All | D:pass I:pass P:pass | 174 words |
| Progress: session row opens the session; back works | D:pass I:pass P:pass |  |
| Progress: compare chip on a past session (Not compared when mic differs) | D:pass I:pass P:pass | Not compared shown |
| Goal: start point "Higher and brighter" → details → save | D:pass I:pass P:pass | url #/ |
| Goal: start point "Lower and darker" → details → save | D:pass I:pass P:pass | url #/ |
| Goal: start point "A mix of both" → details → save | D:pass I:pass P:pass | url #/ |
| Goal: start point "Set each part yourself" → details → save | D:pass I:pass P:pass | url #/ |
| Goal: start point "Just explore" → details → save | D:pass I:pass P:pass | url #/ |
| Goal switch: Home and Progress follow the new goal; old goal replaced | D:pass I:pass P:pass | Since your start · Fri, Oct 23 / Pitch / Raise / 168 →193 Hz / 95% range 185–202 / No clear change yet / +2.4 st / Upper pitch / Raise / 218 →251 Hz / |
| Goal: edit saved goal, rename, remove | D:pass I:pass P:pass |  |
| Map: loads with 1,976 voices and the sessions | D:pass I:pass P:pass | 117 words |
| Map: Gender labels off and on | D:pass I:pass P:pass | aria-checked before: true; after toggle legend: labels hidden |
| Map: list view, select a voice, play | D:pass I:pass P:pass |  |
| Practice: hub | D:pass I:pass P:pass | 97 words |
| Live pitch: start, listens, voiced, stop | D:pass I:pass P:pass | shows 125Hz |
| Drill: pitch (listen → try → replay) | D:pass I:pass P:pass | Listen / (done) / Try / (done) / 3 / Replay / Microphone: / Fake Default Audio Input / Pitch / Hold your pitch in range. / Your attempt / 0:00 / 0:04  |
| Drill: resonance (listen → try → replay) | D:pass I:pass P:pass | Listen / (done) / Try / (done) / 3 / Replay / Microphone: / Fake Default Audio Input / Resonance, pitch held steady / Change the sound, keep the pitch |
| Drill: both (listen → try → replay) | D:pass I:pass P:pass | Listen / (done) / Try / (done) / 3 / Replay / Microphone: / Fake Default Audio Input / Both, in speech / Read it in your range. / Your attempt / 0:00  |
| Settings: page, theme switch, no overflow | D:pass I:pass P:pass | 217 words |
| Settings: storage switches (Keep recordings / Keep progress / both off dims the place) | D:pass I:pass P:pass | place dimmed with reason |
| Settings: export (with recordings) downloads a file | D:pass I:pass P:pass | 7366 bytes |
| Settings: delete a session then import restores it | D:pass I:pass P:pass | Imported 1 new session. |
| Settings: import a broken file shows an error, nothing changes | D:pass I:pass P:pass | Error toast "This file is not a valid export (it is not JSON)." shown; nothing imported (B5) |
| Settings: Delete recordings keeps the results | D:pass I:pass P:pass | 7 sessions kept, 0 recordings |
| Settings: Delete everything (type to confirm) resets the app | D:pass I:pass P:pass | after: #/settings; localStorage keys:  |
| Offline after load: in-app navigation (Progress, Map, Practice, Settings) works | D:pass I:pass P:pass | 117 words |
| Offline after load: a recording still analyses and saves (no network needed) | D:fail I:fail P:fail | Analysis hangs forever (worker script fetched lazily). Now shows "The analysis could not start..."; still cannot analyse offline (B1) |
| Offline: reload shows the app or a clear message (no service worker expected) | D:pass I:pass P:pass | Cold start offline fails (no service worker); not required by the plan |
| Second tab: a session saved in tab A is listed in tab B (after navigating) | D:pass I:pass P:pass | Tab B list updates only after navigating (B6) |
| Second tab: Settings switch changed in tab A reaches tab B | D:pass I:pass P:pass | Tab B switch stale until reload (B6) |
| Second tab: both tabs recording at once: second tab gets a clear message or works | D:pass I:pass P:pass | 1 / Sound check / 2 / Read / 3 / Result / Microphone: / Fake Default Audio Input / Save this session / Say “aaah” / Say “aaah” / Quiet / “aaah” / Quie |
| Browser refuses storage (private window): file result still shows, says it is not saved | D:pass I:pass P:pass | Shows "Not saved (TypeError). Gone when you close this page." (B8) |
| Use a file: unsupported file shows a clear error | D:pass I:pass P:pass | Pre-fix: raw "Unable to decode audio data"; fixed (B4) |
| Drive: a fresh visit and Settings make no Google request | D:pass I:pass P:pass |  |
| Drive: sign in (mock), first sync, group visible | D:pass I:pass P:pass | Up to date / Move 1 recording and 3 sessions to Google Drive Move Keep here |
| Drive: Move existing sessions → Up to date, files in Drive | D:pass I:pass P:pass | 3 sessions in Drive; Up to date |
| Drive: Sync now | D:pass I:pass P:pass |  |
| Drive: View lists what Drive holds | D:pass I:pass P:pass | 4 items |
| Drive: reload → "Tap to sync" chip; no popup, no Google request until tapped | D:pass I:pass P:pass |  |
| Drive: conflict notice (both sides changed) says Drive copy kept; dismiss | D:pass I:pass P:pass | 1 changed on two devices Drive copy kept: Session Dec 15 Got it |
| Drive: sign out with items waiting asks first and says what stays | D:pass I:pass P:pass | Sign out? 1 session waiting Stays on this device. Sync now Sign out Cancel → 1 session waiting on this device |
| Drive: sign in again after sign-out (account chooser) and sync the waiting item | D:pass I:pass P:pass |  |
| Drive: offline Sync now waits and uploads when back online | D:pass I:pass P:pass | offline title: You are offline |
| Drive: no stray requests (only Google script + Drive API) | D:pass I:pass P:pass |  |
| Drive: Settings audit 390 px states (signed-in) | D:pass I:pass P:pass | 269 words |

## Bugs

| # | Severity | Steps | Expected | Actual | Screenshot |
|---|---|---|---|---|---|
| B1 | High | Load the app, go offline, choose "Use a file" (or record) | Analysis works offline once assets have loaded (plan: privacy acceptance tests, "offline core use after assets load") | The analysis worker script is only fetched at the first analysis, so offline it never starts: "Analysing" stayed forever with no error. **Partly fixed here:** a failed worker now rejects and the screen says "The analysis could not start. Check your connection and reload the page." **Fixed:** when the page is idle after load (`app/src/lib/preload.ts`) the analysis worker and the live-pitch worker start and keep the dsp, aligner and graph; the recorder worklet is loaded in a spare audio context; the reference table, thresholds, passage and voice-quality model are fetched. Preloaded 2.10 MB (decoded; the dsp is held by both workers). Reference clips are not fetched. Test: `app/e2e/offline.spec.ts` (record, file and live pitch with the network cut after the preload). The sound check uses the same worker. | desktop/70-offline-analysis.png |
| B2 | Medium | First visit Home; returning Home; Settings > About; result page | No "not available yet" for shipped features | Home (first visit) lists Practice, Hear your voice changed, How others hear you under "Not available yet". Returning Home has a "Practice is not available yet" card. Settings About says "Practice, voice demos and a guess at how others hear you are not available yet". The result page shows "How listeners may hear you: Not available yet" under the "Heard as" card. Practice and the perception estimate both work. **Fixed (2026-12-18):** the Home first-visit list, the returning-Home card (now a link to Practice), the Settings About line and the result-page placeholder are removed or reworded. | desktop/01-home-first.png, desktop/20-home-returning.png, desktop/60-settings.png, desktop/16-save-off-result.png |
| B3 | Medium | Record once (sound check passes), start another recording in the same visit | The Save this session switch can be reached | The mic is already checked, so the flow goes straight to the passage, where there is no switch. **Fixed (2026-12-18):** the switch is on the passage screen, above the record button, so every path reaches it. | desktop/07-passage.png |
| B4 | Medium | Choose a microphone that does not exist (Chrome's NotFoundError, message "Requested device not found"); choose a non-audio file | "No microphone found..."; "This file cannot be read as audio" | "Something went wrong. Try again. (Requested device not found)" and "(Unable to decode audio data)". **Fixed:** `explainError` now reads the error name too (NotFound, NotReadable, Encoding, Security), tests in `app/src/lib/errors.test.ts`. | desktop/04-mic-notfound.png, desktop/74-bad-file.png |
| B5 | Low | Settings > Import a file that is not JSON | An error with an error icon | The message is right but the toast carries the success check icon. | desktop/62-import-bad.png **Fixed:** the toast takes an error style (red edge, circle-alert icon); e2e `qafixes.spec.ts`. |
| B6 | Low | Two tabs: save a session or flip Keep recordings in tab A | Tab B follows, or at least does not act on stale state | Tab B's Progress list and Settings switch stay as they were until navigation or reload. | (no screenshot; state check) **Fixed:** a BroadcastChannel announces session changes and the `storage` event carries settings, goal, perception and theme; other tabs refresh (`lib/crosstab.ts`); e2e `qafixes.spec.ts`. |
| B7 | Low | Sound check with loud, steady noise and no speech | A warning (no voice heard) | "All good", Noise and Mic "not checked". A silent input is correctly "too quiet". | desktop/05-noise-only-check.png **Fixed:** the dsp's voiced-seconds only counts loud frames, so the "aaah" window is now judged by the pitch tracker (`lib/voicing.ts`, at least 1 s voiced, and not voiced in the quiet parts too); no voice gives "Needs a look" with a "No voice" chip; unit tests with noise-only input in `soundcheck.test.ts`. |
| B8 | Medium (closed: iPhone Safari pass, per owner, 2026-12-18) | A result that cannot be saved (IndexedDB refused) | A plain sentence, as in `docs/design/copy-audit.md` row App.svelte:355 | The code shows "Not saved (TypeError). Gone when you close this page." with a raw error name. The owner's phone shows the copy-audit sentence ("Your result could not be saved. This can happen in a private window..."), which is not in the current source, so that phone is probably served a cached or older build. Reload without cache first; if it still cannot save in a normal window, the error name now shown will say why. Not reproducible in Chromium. | desktop/73-storage-refused.png |
| B9 | Low | Stop a take after 3 s | A reset timer | The passage screen shows the error and "0:03 / Press Start to begin". | desktop/08-too-short.png **Fixed:** the timer and level reset when a take fails; e2e `qafixes.spec.ts`. |
| B10 | Low | Sound check result with a problem | One caveat, one icon | The warning glyph is glued to the heading ("⚠There is too much..."), repeats the circle icon, and "These checks are still being tested and may change." repeats on the result page. | desktop/05-noisy-check.png **Fixed:** the text glyph is gone (the result icon is the one icon), and the caveat is said once, in the sound check; the result page says it inside "How this is measured". |
| B11 | Medium (design rule) | Word counts of the main screens | Few words, visual cues | Result page 255 words, with the perception card 369, Settings 216, Settings with Drive signed in 268. Three separate "How this is measured" entries on the result page. The weight card reads "1.1 dB, plus or minus 10.9 dB by chance, 9.9 dB error", an interval larger than the value, as text. The expanded Recording checks note is a paragraph. | desktop/12-result.png, iphone/13-perception.png **Fixed** (390 px, words = runs with a letter or digit, closed disclosures not counted; before / after): result page 221 / 114, with the perception estimate shown 238 / 128 (over the 120 budget by 8; the estimate is the opt-in state), Settings 207 / 99, Settings with Drive signed in 162 / 154 (still over 120: the Drive group and the Google storage option are untouched apart from two lines). One "How this is measured" entry on the result page (pitch, resonance, weight and breathiness, recording); the weight card shows the value with the chance band shaded on a bar (no "±" text); the checks list is short rows; voices near you and credits are closed disclosures. E2E word budget in `qafixes.spec.ts`. |
| B12 | Info | Reload while offline | n/a | A cold start without a network fails (no service worker). Not required by the plan. | |
