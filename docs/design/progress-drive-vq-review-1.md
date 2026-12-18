> Mockups updated to match the build on 2026-12-18.

# Progress claims, Drive copies and voice quality: design review 1

Phase 1 (design only), 2026-12-17. Mockups are additions to approved screens and use the existing tokens, icons and components. No app code changed. Open the pages from `docs/design/mockups/`; PNGs are in `docs/design/png/`. The owner answers in Phase 2; nothing below is an answer.

Render with `node docs/design/mockups/render.cjs --axe <axe.min.js> --only settings-drive,progress-claim,progress-vq,home-claim,session-claim,session-vq`.

## How to open each state

| Part | Page and query | States |
|---|---|---|
| 1 Claims | `progress.html`, `home-returning.html`, `session.html` with `?v=` | `none` (sample data, +2.4 st), `up`, `down`, `nocomp`. Without `v` the approved page is unchanged. |
| 2 Drive | `settings-drive.html?s=` | (none) up to date, `list`, `list-empty`, `list-loading`, `list-error`, `list-confirm`, `conflict`, `pending`, `signout`, `signout-offline`, `signout-clean`, `signedout` |
| 3 Voice quality | `session.html?v=none&q=` and `progress.html?v=none&q=` | `noise`, `shift`, `nobase`, `gaps` (session only), `device` |

Every state is rendered at 1440 and 390 px; the main ones also in dark. Names: `<page>-claim-<v>`, `settings-drive-<s>`, `session-vq-<q>`, `progress-vq-<q>`. Sample numbers are invented, except thresholds and hit rates.

## 1. Progress claims

- Verdict wording on Progress, Home and Session compare: "Pitch: clear rise" / "clear drop" (accent icon, arrow plus words), "no clear change yet" (neutral equals icon), "not compared" (dashed microphone icon). Colour never carries the meaning.
- The sample user (168 to 193 Hz, +2.4 st) is below the frozen 3.8 st rule, so the honest verdict for the existing sample is "no clear change yet". The old "no check yet" text on the approved pages is out of date now that the rule ships.
- Small real changes are said plainly, in three places: one visible sentence on Progress, Home and Session compare ("A small real change often shows as 'no clear change yet'"), and a "How we decide a change is clear" disclosure with the registered rates in plain form: pitch 2 st about 1 time in 7 (14%), 3 st about 1 in 4 (27%), resonance 3% about 1 in 12 (8%), 5% about 1 in 5 (20%). It also says a false "clear change" appears about 1 in 25 times for an unchanged voice (4.1% pitch, 2.7% resonance).
- Not comparable: in `change.ts` `comparable` is false when the setup differs, and it applies to pitch as well as resonance, so both cards switch together (the brief named only resonance). Copy: "Your sessions used different microphones or setups, so a change can't be trusted. To compare, record on the same microphone as 18 Oct." Charts still show every session.

## 2. Drive

Drawn from `Settings.svelte` and `lib/drive`, as one "Google Drive" page.

- **Copies list:** newest first, header with count and total size, Refresh, rows with kind icon, "Recording, 12 Dec 2026" or "Session, 12 Dec 2026", size, Download and Delete (red outline). First 6 shown, "Show 4 more". States: loading, empty ("Nothing is saved in Google Drive."), error with Retry.
- **Finding in the built code:** `deleteItem` removes the item from Drive and also from this device, with no confirm and no undo. The row label does not say so. The mockup adds a confirm that says it plainly ("Removed from this device too").
- **Conflict notice:** a dedicated info notice, "2 items changed on two devices. The Google Drive copy was kept, so the changes made on this device were replaced", naming the items, with Got it. The built app only appends this to the status line.
- **Sign out with unsynced items:** a dialog that counts what is waiting, says it stays on this device and uploads after sign-in, and offers Sync now (primary), Sign out, Cancel. Offline: Sync now disabled. Nothing waiting: a short dialog. After sign-out, the card shows what is still waiting and a Sign in with Google button.
- Sign out moved from the Delete group to the Drive card, since it deletes nothing.

## 3. Weight and breathiness

Registered comparison failed for all four measures, so they appear only as change from the person's own earlier recordings on the same setup. No map, no other voices, no gender wording, no warnings, no health claims.

- Session: a "Weight and breathiness" card (Experimental badge) with one row per measure: a track with a zero line ("your baseline"), a dashed grey "noise band", the reading as a dot with its 95% range, and words ("Within noise" or "Higher / Lower than your baseline"), plus the dB value and band size as text.
- Progress: one chart per measure, change from baseline per session, the first 3 recordings shaded as baseline, the noise band, outside-band points filled. `shift` shows two recent points outside the band with "keep recording to see whether it holds" (descriptive, no new rule).
- Grey states with a reason: not enough earlier recordings (needs 3), different microphone or setup (hollow dashed markers on Progress), not measured in this recording, pitch out of the baseline's range.
- Sample bands use the registered cross-session SDCs (weight 6.0 dB, breathiness 2.2 dB). The shipped band must come from same-day repeats (voice-quality.md section 5), which are not measured in the app yet.

## Checks

- axe-core 4 (wcag2a, wcag2aa, wcag21aa, best-practice) on every rendered state at 1440 and 390, light and dark: no violations. Dialog states make the page inert and hide the phone tab bar behind the sheet.
- Self critique: `progress-drive-vq-self-critique.md`.

## Owner questions

1. Pitch and resonance share the "not compared" state because the logic does. Is one combined message fine, or should each card say it separately?
2. Should chart points recorded on a different setup be marked on Progress (as drawn for voice quality), or only the card text?
3. Is the 1-in-7 / 1-in-5 wording right, or would you rather show percentages (14%, 20%)? Should it sit in the visible text on Home too, or only in the disclosure?
4. Drive Delete also deletes from this device. Do you want the confirm shown (drawn), a different action name, or a Drive-only delete that keeps the local copy?
5. Conflicts replace the local change. Is a notice that must be dismissed right, and should the affected sessions also be marked in Progress?
6. Sign out: keep Sync now as the primary in the dialog, and keep sign out on the Drive card rather than under Delete?
7. Voice quality: which measure represents "weight" (H1\*-H2\*, H2\*-H4\* or H1\*-A3\*)? The drawing uses H1\*-H2\* and CPPS.
8. May the "How this is measured" text say which direction goes with which sound (higher usually lighter, higher breathiness measure usually clearer)? voice-quality.md asks for no interpreted wording, so the headline only says higher or lower.
9. Show a voice quality card on every session, or only after 3 same-setup recordings exist (drawn for Progress, the grey state on Session)?
10. Label "Experimental" for the voice quality card: keep, or use the same "still being tested" wording as the perception estimate?

## Owner feedback

Quoted verbatim, 2026-12-17.

> Approved, go with your recommendations

This approves **section 3 (weight and breathiness) only**, with the lead's four recommendations:

1. "Weight" is H1\*-H2\*; breathiness is CPPS (vowels).
2. Direction wording ("higher usually means a lighter voice", and the CPPS direction) appears only inside the "How this is measured" disclosure; the headline says only higher, lower or within noise. The disclosure also says that one tilt number cannot tell a light voice from a breathy one (as `docs/research/voice-quality.md` section 2 already says).
3. The badge label is "Experimental".
4. The plain dB value, with its stated limit, is shown from the first recording, before a baseline exists. The baseline band appears once 3 same-setup recordings exist.

Status: section 3 **approved**. Sections 1 (claims) and 2 (Drive) are **still open**; nothing in them is approved by this answer.

### Answers to the voice quality questions

- **7.** H1\*-H2\* for weight; CPPS (vowels) for breathiness.
- **8.** Yes, in the "How this is measured" disclosure only. The headline and the card say only higher, lower or within noise.
- **10.** Keep "Experimental".
- **9.** Not asked in this answer. Decision 4 changes the drawn grey `nobase` state on Session: it now shows the plain dB value and its limit from the first recording, with the comparison itself waiting for 3 same-setup recordings. Progress still waits for 3 recordings.
- The noise band shipped in the app uses the registered confirm-phase cross-session SDCs (H1\*-H2\* 10.9 dB, the larger of the female and male values because the app does not know sex; CPPS 2.74 dB), labelled provisional until same-day repeats exist. The drawn sample bands (6.0 and 2.2 dB) were samples only.

## Owner feedback, round 2

Quoted verbatim, 2026-12-18.

> Approved. But why don't we stay in sync with Google immediately rather than dealing with this upload download issue

And the standing rule for every screen: "Don't use too many words. Use visual cues."

This approves **sections 1 (Progress claims) and 2 (Drive)**, to be built trimmed to the fewer-words rule, with the lead's recommendations as the answers:

1. One combined "not compared" message (pitch and resonance share it).
2. Points recorded on a different setup are marked on the Progress charts (hollow, dashed, like voice quality).
3. The miss rates (1 in 7 and so on) sit only inside "How we decide", not as visible text.
4. Delete in the Drive list deletes from Drive only and keeps this device's copy (the code does this since 7f3f4b1 and 4ed005d; the finding above is out of date). The confirm says so in a few words.
5. A conflict is a dismissible notice (Got it); no marking in Progress.
6. Sync now is the primary button in the sign-out dialog; Sign out lives on the Drive card.

**Immediate sync:** the app syncs with Google when it opens, when the page becomes visible again, and when the connection returns, whenever this page holds a token. It never opens a Google pop-up without a tap: after a reload or an expired token, one small "Tap to sync" chip signs in and syncs. The token is still not stored (docs/design/drive-security-review.md).

Trimmed copy (what the build shows, instead of the long sentences drawn): verdict = icon + 2 to 4 words + the numbers; one "How we decide" disclosure holds the rule and the rates; the stale legend item "Pitch 2+ semitones above start" is gone (removed in goals round 2).
