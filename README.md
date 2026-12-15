# Vocalotl

A free, open-source voice analysis project, built by trans people with the team's consent, for anyone exploring their voice. It measures pitch and resonance from a read passage, shows how sure each reading is, and places you among reference voices. Everything is analysed in your browser; recordings stay on your device unless you export them. There is no account, no tracking and no server copy.

Live site: https://bingsubandit.github.io/vocalotl/ (early version 0.1.0). Contributors may choose whether to disclose their identity; this is voluntary.

## What works today

Available in the site:

- Recording the Rainbow Passage with the microphone (unprocessed audio requested), or uploading a file; a short sound check first, with plain-language findings about level, clipping, noise, gating and band limits.
- Pitch (median, upper range, variability) and a resonance scale, each with a 95% range, and what the reading means.
- A map of your voice among about 2000 reference speakers from two open corpora (LibriSpeech, VCTK), with playable clips. The female and male labels are corpus metadata, not self-descriptions.
- Sessions saved in your browser with an optional saved recording, history and charts, pitch and resonance targets, recomputation when the measurement method changes, JSON export and import, delete of recordings or of everything.

Experimental (in the repository, limited or unfinished):

- The aligner and measurement core are validated on open corpora only (see below); accuracy on other recording conditions and on trans and non-binary voices is not established.
- A blinded listening audit page (`#/listen`) for the project's own label checks. It is internal study material and will move out of the public build.

Planned, not built: guided practice exercises; a perceived-gender estimate (the site says "coming soon"); a vocal weight measure; optional encrypted sync to your own cloud account; any voluntary research participation. Nothing about these is claimed to work.

## Privacy

Analysis runs on the device. The site makes requests only for its own files and for a reference clip when you press play; tests check this (`app/e2e/privacy.spec.ts`). Loading the site and playing clips contacts GitHub Pages, which logs IP addresses. Details, storage keys and the hosting caveat (other sites on the same origin): `docs/assets-inventory.md`.

## Source, versions and validation

- Source: this repository; each deploy is a commit of `main` (`.github/workflows/pages.yml`).
- Measurement method version: 1 (`app/src/lib/method.ts`). Sessions record the version that measured them.
- Validation and evaluation: `data/validation/README.md` (data checks), `bench/RESULTS_v2.md` (resonance estimator), `docs/research/` (protocols and decisions). Results are reported as measured, on held-out data where stated.
- Self-hosting and build from a clean checkout: `docs/self-hosting.md`.
- Project plan: `docs/plan.md` (a plan, parts of which are not built). Design system: `docs/design/design-system.md`.

## Licence and credits

The original software is MIT-licensed (`LICENSE`, Copyright (c) 2026 Vocalotl contributors). Reference clips, trained models, the passage text, fonts and other third-party material keep their own terms: see `ATTRIBUTION.md`, `crates/align/DATA_LICENCES.md` and the full inventory with open licence questions in `docs/assets-inventory.md`.
