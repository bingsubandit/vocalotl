# Owner review 1: privacy policy page

Phase 1 mockup, 2026-12-15. No app code. Needed before Google Drive sign-in ships (`drive-security-review.md` section 7 item 2). Source: `mockups/privacy.html`; add `?theme=dark`.

The owner asked the lead to write the text ("You can handle privacy policy", 2026-12-15). Every statement below was checked against the app on `main` (30f2677) or the approved Drive design. Statements about Drive describe the planned build and become true only when it ships behind `FEATURES.cloudStorage`.

## Screens

| Screen | PNGs (`png/`) |
|---|---|
| Privacy page | [1440](png/privacy-1440-full.png), [390](png/privacy-390-full.png), [dark 1440](png/privacy-dark-1440-full.png), [dark 390](png/privacy-dark-390-full.png) |

## Build shape (proposed)

- A static page, `app/public/privacy.html`, served at `https://vocalotl.github.io/vocalotl/privacy.html`. No script, no app shell, the same strict CSP, the same tokens and self-hosted fonts. It is plain HTML so that Google's checks and people without JavaScript can read it. The app's hash routes would need JavaScript to render.
- That URL goes into the OAuth branding page (owner setup, section 5 step 3).
- Links to it: a **Privacy** link next to **Source** at the foot of Settings, and one line on the first-use storage step and the Google Drive sign-in step ("How your data is handled: Privacy"). These are text links in existing approved layouts, so they get no mockup of their own unless the owner wants one.

## Facts the text relies on (checked)

| Statement | Evidence |
|---|---|
| Analysis on device, no server | Analysis loads `dsp` and `graph` from the same origin (`app/src/lib/analysis.ts`); the CSP has `connect-src 'self'` (`app/index.html`). |
| A visit loads files from vocalotl.github.io only | Every `fetch` is same-origin (`reference.ts`, `thresholds.ts`, `App.svelte`, `ListenPage.svelte`); fonts are self-hosted; the privacy e2e spec checks the request log. |
| Settings kept in this browser | `localStorage` for theme, microphone and storage settings (`theme.ts`, `micpref.ts`, `storageSettings.ts`). |
| Recordings off by default, progress on by default | `storage-architecture.md` rule 1. |
| One Google permission, hidden folder, token in memory | `drive-security-review.md` sections 2.5, 3.3; owner decisions 2026-12-15. |
| Delete everything revokes; Drive deletes are final | `drive-security-review.md` sections 3.6, 4.5. |
| No cookies | The app sets none. Google's sign-in popup is on Google's own domain and is covered by Google's policy. |

## Self-critique and accessibility

- axe-core 4 (wcag2a, wcag2aa, wcag21aa, best-practice): no violations in light and dark, at 1440 and 390.
- Line length is capped at 68 characters; body text is 16 px at 1.6 line height.
- Headings are in order (h1, then h2; the summary card has its own h2). Icons are decorative and hidden from screen readers; every line of the summary is complete as text.
- On phones the table becomes stacked rows, so nothing scrolls sideways.
- Touch targets: "Back to the app" and the brand link are at least 44 px tall.
- Fixed in this round before showing: icons were drawn twice; two paragraphs had no gap; an unchecked "not a medical service" line was removed.
- Known weakness: the page is long (about 2 screens on desktop, 7 on a phone). The "In short" card carries the main points so most people can stop there.

## Open questions

1. **Contact.** The text says "open an issue" on GitHub. Google's consent screen already shows a support email. Should the page also list an email address, and if so, which one?
2. **Age.** The page says nothing about age. Many apps say "not for children under 13". Voice training is used by teenagers, so a ban could turn away people it helps. The lead recommends saying nothing, because Vocalotl collects nothing about anyone. Agree?
3. **Account name in Settings.** The approved Settings mockup shows the signed-in Google address (`name@example.com`). With only the `drive.appdata` permission, the app may not be allowed to read the address. If it can't, that row shows "Google Drive" without an address. The privacy text does not claim either way. This will be settled in the live test before the build.

## Owner answers, 2026-12-15 (verbatim)

> Privacy plan: sure you can list m.coox@outlook.com and no age

1. Contact: the page lists m.coox@outlook.com as well as GitHub issues (done in the mockup).
2. Age: nothing about age.
3. Open: the account-name row is settled by the live test.

## Approval, 2026-12-15 (verbatim)

> Privacy mockup is good.

Approved for build as `app/public/privacy.html`.
