# Vocalotl

A free, open-source voice analysis project, built by trans people with the team's consent, for anyone exploring their voice. It measures pitch and resonance from a read passage, shows how sure each reading is, places you among reference voices, and offers live pitch practice. Everything is analysed in your browser; recordings stay on your device unless you export them. There is no account, no tracking and no server copy.

Live site: https://vocalotl.github.io/vocalotl/ (early version 0.1.0). Contributors may choose whether to disclose their identity; this is voluntary.

## What works today

Available:

- Reading check-in (Rainbow Passage, North Wind, Bakery or Storm) (microphone or file) with a short sound check: level, clipping, noise, gating, band limit, hum.
- Pitch (median, upper range, variability) and resonance, each with a 95% range.
- Progress claims on Progress, Home and Session: a change counts only above 3.8 st (pitch) or 7.6 % (resonance) and the reading's own uncertainty. Takes on a different microphone or setup are not compared.
- Goals: five starting points (feminine, masculine, androgynous, custom, explore), an aim per part, favourite voices.
- Map of about 2000 reference voices (LibriSpeech, VCTK) with playable clips, a list view and a label-free view. The female and male labels are corpus metadata.
- Practice: live pitch against your own range, and three drills (pitch, resonance, both). Nothing is recorded or stored.
- History in this browser (recordings only if you choose), export and import, full reset.

Experimental (marked in the app):

- Perceived-gender estimate: optional, hideable for good, words only (no percentages). It uses corpus-labelled voices; agreement with human listeners is still being tested.
- Weight and breathiness: change against your own first recordings on the same setup only, never against other voices (the comparison failed its registered test).
- Everything is validated on open corpora only; accuracy on other devices and on trans and non-binary voices is not established.

Planned or off:

- Google Drive sync: built, off on the public site until tested with a real Google account (`VITE_CLOUD_STORAGE=1` turns it on). Not encrypted by Vocalotl; no server copy.
- Live resonance, multi-session progress alerts, research participation.

The listening audit (`#/listen`) and the component gallery are in development builds only.

## Privacy

Analysis runs on the device. The site makes requests only for its own files and for a reference clip when you press play; tests check this (`app/e2e/privacy.spec.ts`). Loading the site and playing clips contacts GitHub Pages, which logs IP addresses. Details, storage keys and the hosting caveat (other sites on the same origin): `docs/assets-inventory.md`.

## Source, versions and validation

- Source: this repository; each deploy is a commit of `main` (`.github/workflows/pages.yml`).
- Measurement method version: 2, resonance by the `fuse` estimator (`app/src/lib/method.ts`). Sessions record the version that measured them, as provenance only: nothing is recomputed.
- Validation and evaluation: `data/validation/README.md` (data checks), `bench/RESULTS_v3.md` (resonance estimator: `fuse` beat the earlier m0avg by the pre-registered rule on synthetic, LibriSpeech and Common Voice test sets; earlier report `bench/RESULTS_v2.md`), `docs/research/pitch-sdc-locked-results.md` (day-to-day change limits, scored once on a locked set: resonance 7.6%, pitch 3.8 st, no claim across microphones; multi-session alerts not scorable, not shipped), `bench/m3/results/locked/` (perception model; the app ships the frozen core model, `bench/m3/DECISIONS.md` A5), `docs/research/` (protocols and decisions). Results are reported as measured, on held-out data where stated.
- Self-hosting and build from a clean checkout: `docs/self-hosting.md`.
- Project plan: `docs/plan.md` (a plan, parts of which are not built). Design system: `docs/design/design-system.md`.

## Licence and credits

The original software is MIT-licensed (`LICENSE`, Copyright (c) 2026 Vocalotl contributors). Reference clips, trained models, the passage text, fonts and other third-party material keep their own terms: see `ATTRIBUTION.md`, `crates/align/DATA_LICENCES.md` and the full inventory with open licence questions in `docs/assets-inventory.md`.
