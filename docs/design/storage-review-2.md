> Mockups updated to match the build on 2026-12-18.

# Owner review round 2: storage and sync mockups

## Approval

Owner (2026-12-15), verbatim:

> "Much better designs approved"

Build step 1 (settings model, "Before you record", upgrade notice; local storage only) follows these mockups.

Quotes verbatim.

> "Designs are still a little confusing. Like buttons with lots of words in them instead of standard colors and naming. For example having a "don't use this rocording" instead of a normal delete. And it doesn't clearly separate the three decisions: should we store your voice? should we store your progress? where do we store it?"

> "This is the same feedback as the rewording one. You're too verbose."

## What changed

1. **Three separate decisions**, each its own card and heading, always in this order, on first use and in Settings (one shared renderer, `assets/storage.js`, `decisions()`): Keep recordings (switch, off by default), Keep progress (switch, on by default), Where to store (This browser by default, then a "Cloud storage" list with Google Drive as one row). The place applies to both recordings and progress. With both switches off, the place is dimmed and says what to turn on. A new cloud row is one more row in that list.
2. **Standard buttons.** Primary is filled accent, secondary is outline, destructive is red (`--danger`, outline for inline rows, filled for the final confirm; AA in both themes, axe-checked). Labels: Delete, Sign in with Google, Sign out, Move, Keep here, Retry, Undo, Cancel, Continue, Not now, Keep recordings, View, Update.
3. **One session switch** on the sound check, "Save this session" (on by default; off and disabled with a reason when both settings are off: `soundcheck.html?s=locked`; off: `?s=off`). After the take, the status line says where the session went and has a red "Delete" button. Delete shows an Undo toast (`result-status.html?s=deleted`), no confirm dialog. The segmented controls are gone.
4. **Drive without sign-in** keeps data on this device until sign-in, then uploads. The Drive row has one line: "Anyone with access to your Google account can play these recordings." `storage-architecture.md` now covers both data kinds.
5. **Approved copy** on the result, sound check and session screens: "Your result today", "Where you are", "highest 10% above N Hz", "1.00 is typical for the comparison voices", "5 closest voices of 2,023", check names (Volume, Too loud, Background noise, Quiet sound cut off, Automatic volume, High sounds), sound-check chips (Volume good, Not too loud, Background noise low, Microphone), "Keep saying “aaah” at a steady volume".
6. **Shorter.** Helper lines only where needed, at most one short sentence; no reassurance, no explanatory paragraphs. Removed the per-state "Results saved" badge, the sync states explainer, scope badges, the Stop saving row, the move-offer paragraph, and the export warning.

## Words on screen, 1440 px, before (commit c5e7701) and after

| Screen                                         | Before      | After |
| ---------------------------------------------- | ----------- | ----- |
| Before you record (first use)                  | 155         | 72    |
| Sound check (whole page; storage part 20 to 3) | 47          | 32    |
| Result status line                             | 24          | 6     |
| Settings, Your data to Export (signed in)      | 491         | 135   |
| Settings, same, signed out                     | not counted | 102   |
| Upgrade notice                                 | 79          | 27    |
| Delete everything dialog                       | 62          | 23    |

Settings is at 27 percent of before; first use 46 percent. The sound check is mostly the existing meter and chips, which keep their approved wording.

## Before and after: buttons and labels

| Where          | Before                                                                                 | After                                              |
| -------------- | -------------------------------------------------------------------------------------- | -------------------------------------------------- |
| Result         | Don't save this session / Save this session (toggle)                                   | Delete (red), then Undo toast                      |
| Sound check    | Save as usual / Don't save anything (segmented)                                        | Save this session (switch)                         |
| Settings       | Move 3 recordings / Keep them here                                                     | Move / Keep here                                   |
| Settings       | Sign out… / Delete…, Delete everywhere…                                                | Sign out / Delete / Delete everything              |
| Settings       | Open list                                                                              | View                                               |
| Settings       | Stop saving (button row)                                                               | Removed: it is the Keep recordings switch          |
| Settings       | Where recordings go (radio of 3 with Don't keep)                                       | Keep recordings, Keep progress, Where to store     |
| Upgrade notice | Open settings / Continue without keeping / Keep recordings in this browser             | Not now / Keep recordings                          |
| Delete dialog  | Keep my data / Delete everywhere                                                       | Cancel / Delete everything                         |
| Session page   | Update this session; Delete recording only…; Download recording (WAV); Delete session… | Update; Delete recording; Download; Delete session |
| Sync states    | Try again                                                                              | Retry                                              |
| Sound check    | Gating: checking / Processing: checking                                                | Microphone: checking                               |

## Pass 5: ux-copy and design critique

- Button length: every action has at most 2 words, except "Sign in with Google" (the provider's own wording). Three older navigation buttons on the session page are 3 words ("Back to Progress", "Compare with latest") and the chip "7 of 8 checks fine"; they are approved Progress/session screens and were not changed.
- Standard naming: Delete, Save, Cancel, Retry, Undo, Sign in, Sign out. A delete is always called Delete; the object is in the row title.
- One decision per section: each card has one heading and one control (two switches, one radio list). The place cannot be misread as a third switch.
- Destructive pattern: inline Delete is red outline; "Delete everything" is the only filled red button and still needs typing DELETE; session Delete uses Undo, not a confirm.
- Findings: the Sign in button sat inside a radio (nested interactive); it moved below the radio in the same box. Yellow: the session switch on the sound check still pushes the meter down (fold into the header in the build).
- Accessibility: axe-core 4.14.1 (wcag2a, wcag2aa, wcag21aa, best-practice), 1440 and 390, light and dark, every re-rendered page and state: 0 violations after the nested-interactive fix. Switches are `role="switch"` with names; the disabled place and the disabled session switch carry reasons (`aria-describedby` or visible text); the Undo toast is `role="status"`.

## Open questions

- Delete on a session removes its recording and results together. Should it offer recording only? (The session page menu still has "Delete recording".)

## Follow-ups: mockups the Drive build needed and does not have

Drive sync (`app/src/lib/drive/`) was built from the approved mockups. Three screens had none; the build uses the simplest reading, and the owner should say whether to design them (lead decision 2026-12-17: no new dialogs without mockups):

- **Drive list view** (Settings, "View"): an inline list in the Drive card, one row per item with Download and Delete. No mockup exists for the list.
- **Conflict notice**: when an item changed on two devices the Google Drive copy is kept and the sync row says "N items changed on two devices; the Google Drive copy was kept." There is no dialog to choose which copy to keep.
- **Sign out with pending items** (security review section 4.4): Sign out revokes the token and keeps pending items on this device. It does not offer a "delete pending items?" choice.
