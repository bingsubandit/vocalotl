# Self-hosting Vocalotl

Vocalotl is a static site: no server, database or account. You can build it from a clean checkout and serve the files from any web host. The software is MIT-licensed (`LICENSE`); the reference clips and models carry their own terms (`docs/assets-inventory.md`, `ATTRIBUTION.md`). If you serve them, keep the credits.

What the official site does is in `.github/workflows/pages.yml`; this page is the same recipe by hand.

## Requirements

- Git with Git LFS (`git lfs install`), Rust stable with the `wasm32-unknown-unknown` target, Node 22 and npm.
- For the reference clips: the GitHub CLI (`gh`) or a browser, to download two release files.

## Build

```sh
git clone https://github.com/bingsubandit/vocalotl && cd vocalotl || exit
git lfs install && git lfs pull        # if the clone reported LFS pointers

# 1. the measurement core as WASM
rustup target add wasm32-unknown-unknown
cargo build --release --target wasm32-unknown-unknown --manifest-path crates/dsp/Cargo.toml

# 2. reference clips (optional, see below): release clips-v2 of the project repository
mkdir -p app/public/clips/webm app/public/clips/m4a
gh release download clips-v2 -R bingsubandit/vocalotl --pattern 'clips-*.tar' --dir /tmp/clips
tar -xf /tmp/clips/clips-webm.tar -C app/public/clips/webm
tar -xf /tmp/clips/clips-m4a.tar -C app/public/clips/m4a

# 3. the app
cd app || exit
npm ci
npm run prepare-data     # copies the WASM modules, aligner weights, passage and graph, and builds data/reference.json
npm run check && npm test
npm run build            # output: app/dist
```

Serve `app/dist` from any static host, under any path (every URL is relative, `base: './'`). Quick local check: `npx vite preview --port 4173`.

## Inputs, by name

| Input                                                             | Where it comes from                                                                                                                                                                                                  |
| ----------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `crates/dsp` source, built to `vocalotl_dsp.wasm`                 | this repository (step 1)                                                                                                                                                                                             |
| aligner `align.wasm`, `align.bin`, `rainbow.graph`, `rainbow.txt` | committed in `crates/align/models` and `crates/align/data` (Git LFS or plain git, as stored)                                                                                                                         |
| speaker table (`reference.json`)                                  | built by `app/scripts/prepare-data.mjs` from `data/cues/*.speakers.v1.jsonl`, `data/splits/m3_speakers.json`, `data/validation/exclusions.json` and `data/clips/selection.v2.json` (all committed)                   |
| reference clips                                                   | GitHub release `clips-v2` (`clips-webm.tar`, `clips-m4a.tar`), built by `.github/workflows/clips.yml` from LibriSpeech and VCTK (rules in `data/clips/README.md`); never committed                                   |
| listening audit audio                                             | release `listening-v1`, built by `listening.yml`; only needed for the internal `#/listen` page; `pages.yml` unpacks it into `app/public/listening/`. Leave it out of a self-hosted copy: the page then shows nothing |

Without the clips the app works; "Voices near you" and the map's play buttons then show an error when pressed. To rebuild the clips yourself, run the `clips` workflow (needs the LibriSpeech and VCTK downloads it describes) or follow `data/clips/README.md`.

## Check your build

- End-to-end tests (Chromium, fake microphone): `cd app && npx playwright install --with-deps chromium && npm run e2e`.
- Network behaviour: `E2E_BASE_URL=https://your.host/path/ npx playwright test --project=prod e2e/privacy.spec.ts` must pass against your deployment (own files only, no third-party hosts, nothing sent while offline).
- Everything is processed in the browser. Your host sees the requests for the site's files and for a reference clip when a user presses play, nothing else.

## Origin and storage

Browser storage belongs to the origin (scheme, host, port), not the path. Do not host Vocalotl on an origin that also serves other applications you do not control: they could read the stored sessions and recordings (`docs/assets-inventory.md`, section 6). A dedicated host name or account is best. Moving to a new origin starts with an empty store: use Settings, "Export" (with recordings) on the old address and "Import" on the new one.

## Versions

- Source revision: the commit you built (`git rev-parse HEAD`).
- Measurement method version: `app/src/lib/method.ts` (`METHOD_VERSION`); sessions record the version that measured them.
- Validation: `data/validation/README.md`, `bench/RESULTS_v2.md`, `docs/research/`.
