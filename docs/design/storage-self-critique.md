# Self-critique: saving, syncing and the "Your data" screens

> Superseded by owner review round 1: see `storage-review-1.md` (one-time destination, one per-session choice, no recovery secret, new wording). The notes below describe the first round (ba7ebb1) and are kept as history.

Design round 4, 2026-12-15. Phase 1 (design only, no app code). For owner review. Source: owner decisions of 2026-12-15 (recordings temporary by default; opt-in local and cloud saving; history separate; private session; one-take save; sync off; research absent).

Screens (all at 1440 and 390 px; dark where marked; `png/`, sources `mockups/`):

| # | Screen | Mockup | PNGs |
|---|---|---|---|
| 1 | Before the first recording | `first-use.html` | `first-use-{1440,390}`, `-dark-` |
| 2 | Result: temporary, saved, offline, private | `result-save.html?s=temp\|saved\|offline\|private[&c=0]` | `result-save-temp`, `-temp-nocloud`, `-saved`, `-offline`, `-private` (temp, saved, offline also dark) |
| 3 | Settings, Your data (connected; not connected) | `settings-data.html[?c=off]` | `settings-data`, `settings-data-off` (+ dark) |
| 3 | All sync states | `settings-sync.html` | `settings-sync` (+ dark) |
| 3 | Recovery secret setup and loss warning | `settings-recovery.html` | `settings-recovery` (+ dark) |
| 3 | Delete everywhere confirmation | `settings-delete.html` | `settings-delete` (+ dark) |
| 4 | Upgrade notice | `upgrade-notice.html` | `upgrade-notice` (+ dark) |
| 5 | Session without audio (never saved; cloud only) | `session-audio.html?s=none\|cloud` | `session-audio-none` (+ dark), `-cloud` |
| 5 | Progress rows with recording status, row menu | `progress-audio.html[?menu=1]` | `progress-audio` (+ dark), `progress-audio-menu-1440` |

New files: `mockups/assets/storage.css`, `storage.js`, six new Lucide icons in `icons.js`; `render.cjs` gained `--only <prefix,...>` and a themes field for variants. No new tokens, no illustrations (icons, type and colour only).

## Decisions worth the owner's eye

- One vocabulary everywhere: "Temporary", "This browser", "Google Drive", "Both". A destination chip (icon plus words, dashed when temporary) shows it before saving (first-use, result), after saving (result) and in Settings ("where it goes now": three rows for new recordings, results history, cloud).
- Microphone is explained as "only listening" on the first-use screen. Saving is a separate act: per-take buttons ("Save to this browser", "Discard recording") with an always-save switch below, off by default, in its own divider.
- Offline: the take stays in memory, three explicit actions (try again, save to this browser instead, discard), and the screen says nothing is queued. No persistent queue.
- Private session switch sits on the first-use screen (and is explained in Settings with a start button). A private result shows no save panel and says why.
- Cloud sync: results-only by default; Recordings is its own switch; "upload new automatically" and "upload the 3 already saved" are two more, disabled until Recordings is on, and the second is a separate step. The recovery secret dialog says what it is, shows it, offers copy, file and print, warns that loss is permanent, and asks the user to retype the last group plus tick an acknowledgement before "Turn on sync".
- Delete is five rows, each with a scope badge (This device, Google Drive, This browser's access, Future recordings) and a sentence about what stays. "Delete everywhere" is the only filled red button and needs typing DELETE; it names what is not touched (exports, other devices).
- Export defaults to results only; "Include recordings" is off and warns the file is readable.
- Upgrade notice: states nothing was moved or deleted, new recordings are temporary, sync is off; the default choice is "Ask me after each take", the old behaviour is one explicit tap away. Nothing is sent anywhere.
- No audio: replay ring is shown but `aria-disabled` with a reason in its label; "Update this session" is disabled with the reason attached by `aria-describedby`. Progress rows carry an icon plus word (Device, Cloud, Device + cloud, No recording); the word hides on phone, the icon keeps its `aria-label`.
- Research participation is not drawn: no study exists, and none of these screens mention it.

## Pass 1: design critique

| Finding | Severity | Change made |
|---|---|---|
| First render of the icons: pages that call `icon()` in script threw; the rest showed no icons | red | Icons file repaired (missing quote), every page re-rendered and viewed |
| Progress menu screenshot showed the top of the page, not the sessions, and a stale calendar tooltip | yellow | Menu variant scrolls to the list, anchors the menu to the no-recording row, tooltip removed |
| Menu items for a session without audio read "(none)" | yellow | Muted label plus "no recording" on the right |
| Legend line on phone wrapped to three lines | green | Shortened to "No recording" |
| Disabled rows in Settings were dimmed to 55% opacity | yellow | Kept at full contrast, only the title muted; the button carries the disabled state |
| Hierarchy | ok | Result: numbers lead, the save panel is the second card; first-use has one primary button |

Open for the owner: the Settings connected mockup shows "save every new recording in this browser" turned on so that "Stop saving" is meaningful, while the result mockups show the default (off). They are different users, not a contradiction.

## Pass 2: accessibility review (WCAG 2.1 AA)

Automated: axe-core 4.14.1, wcag2a/aa, wcag21aa and best-practice, over every new page and state at 1440 and 390, light and dark. First run: 1 nested-interactive (a link inside a disabled radio card, 2 scans) and 7 to 10 contrast hits (dimmed rows, 4 scans). Both fixed (link text made plain; dimming removed). Final run: 0 violations on every new page and state.

| Check | Result |
|---|---|
| Colour is never the only signal | Destination, sync state and recording status each carry an icon and words |
| Contrast | Tokens unchanged; `--warn`, `--ok`, `--danger` pairs as audited in `self-critique.md` |
| Dialogs | `role="dialog"` or `alertdialog`, `aria-modal`, labelled by the heading; the page behind is inert in the mockup; on phone they become a bottom sheet with full-width buttons |
| Radio cards | `role="radiogroup"` with `role="radio"` and `aria-checked`; disabled ones `aria-disabled` |
| Switches | `role="switch"`, `aria-checked`, named by visible text |
| Reasons for disabled controls | Programmatic (`aria-describedby` or label), not only visible |
| Status changes | Sync status and the result badge are `role="status"` |
| Touch targets | Buttons, choice cards, rows 44 px or more; switches are 44 x 26 as in the existing Settings |

Keyboard order to build: first-use (back, private switch, continue); result (radio group with arrows, save, discard, always-save switch); Settings top to bottom; dialogs trap focus, Escape cancels, focus returns to the opener; the delete dialog's confirm button stays disabled until DELETE is typed.

Not checked: screen readers; 200 percent zoom and 320 px reflow; forced-colors mode; real copy testing with users. The recovery flow (generated secret, confirmation) is a design proposal and needs the independent security review the handoff requires before it is built.
