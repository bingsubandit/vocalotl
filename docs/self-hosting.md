# Self-hosting Vocalotl

Vocalotl is a static site: no server, database or account. You can build it from a clean checkout and serve the files from any web host. The software is MIT-licensed (`LICENSE`); the reference clips and models carry their own terms (`docs/assets-inventory.md`, `ATTRIBUTION.md`). If you serve them, keep the credits.

What the official site does is in `.github/workflows/pages.yml`; this page is the same recipe by hand.

## Requirements

- Git, Rust stable with the `wasm32-unknown-unknown` target, Node 22 and npm. (No Git LFS: the repository stores no LFS files.)
- For the reference clips: the GitHub CLI (`gh`) or a browser, to download two release files.

## Build

```sh
git clone https://github.com/vocalotl/vocalotl && cd vocalotl || exit

# 1. the measurement core as WASM
rustup target add wasm32-unknown-unknown
cargo build --release --target wasm32-unknown-unknown --manifest-path crates/dsp/Cargo.toml

# 2. reference clips (optional, see below): release clips-v2 of the project repository
mkdir -p app/public/clips/webm app/public/clips/m4a
gh release download clips-v2 -R vocalotl/vocalotl --pattern 'clips-*.tar' --dir /tmp/clips
tar -xf /tmp/clips/clips-webm.tar -C app/public/clips/webm
tar -xf /tmp/clips/clips-m4a.tar -C app/public/clips/m4a
# without gh: download clips-webm.tar and clips-m4a.tar from the release page
# https://github.com/vocalotl/vocalotl/releases/tag/clips-v2 into /tmp/clips

# 3. the app
cd app || exit
npm ci
npm run prepare-data     # copies the WASM modules, aligner weights, passage, graph and perception model; builds data/reference.json and THIRD-PARTY-NOTICES.txt
npm run check && npm test
npm run build            # output: app/dist
```

Serve `app/dist` from any static host, under any path (every URL is relative, `base: './'`). Quick local check: `npx vite preview --port 4173`.

## Inputs, by name

| Input                                                             | Where it comes from                                                                                                                                                                                |
| ----------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `crates/dsp` source, built to `vocalotl_dsp.wasm`                 | this repository (step 1)                                                                                                                                                                           |
| aligner `align.wasm`, `align.bin`, `rainbow.graph`, `rainbow.txt` | committed in `crates/align/models` and `crates/align/data`                                                                                                                                         |
| perception model `m3_model.json`                                  | committed `bench/m3/m3_model.json` (written by `bench/m3/export_app.py`; aggregates only)                                                                                                          |
| speaker table (`reference.json`)                                  | built by `app/scripts/prepare-data.mjs` from `data/cues/*.speakers.v3.jsonl`, `data/splits/m3_speakers.json`, `data/validation/exclusions.json` and `data/clips/selection.v2.json` (all committed) |
| reference clips                                                   | GitHub release `clips-v2` (`clips-webm.tar`, `clips-m4a.tar`), built by `.github/workflows/clips.yml` from LibriSpeech and VCTK (rules in `data/clips/README.md`); never committed                 |
| listening audit audio                                             | release `listening-v1`, built by `listening.yml`; only for the development-only `#/listen` page. `pages.yml` does not use it; leave it out of a self-hosted copy                                   |

Without the clips the app works; "Voices near you" and the map's play buttons then show an error when pressed. To rebuild the clips yourself, run the `clips` workflow (needs the LibriSpeech and VCTK downloads it describes) or follow `data/clips/README.md`.

## Google Drive sync (optional)

The official site lets people keep their data in their own Google Drive (Settings, Where to store). The code is in `app/src/lib/drive`; the design and its security review are `docs/design/storage-architecture.md` and `docs/design/drive-security-review.md`. Your data goes from the browser straight to the person's Drive, in the app's hidden folder (scope `drive.appdata` only, nothing else). There is no server, no client secret and no refresh token: the access token lives in memory only.

**Which client id the build uses.** The official id (`649540462469-jja9onkioqa2cqa9qk4omqvpetltdve5.apps.googleusercontent.com`) is public and is registered for `https://vocalotl.github.io` only, so it does not work on another origin. For your own site, register your own client and build with it:

```sh
VITE_GOOGLE_CLIENT_ID=<your-client-id>.apps.googleusercontent.com npm run build
```

A client id is not a secret. There is no client secret anywhere in this app: never create, ask for or ship one. Your site's Drive folder is separate from the official site's (Drive keeps one app folder per client): nobody's data moves between the two.

**Set up your own OAuth client** (Google Cloud console; use an account you will keep, with two-step verification on):

1. Create a project (for example `my-vocalotl`) and enable "Google Drive API" (APIs and Services, Library).
2. Google Auth Platform, Branding: app name, a support email, the application home page (your site) and the privacy policy link (`privacy.html` on your site; rewrite it if your hosting or contact details differ). Authorised domain: your site's domain.
3. Audience: user type External. Data Access: add one scope, `https://www.googleapis.com/auth/drive.appdata`, and nothing else.
4. Clients, Create client: type Web application. Authorised JavaScript origins: your site's origin only (`https://your.host`, no path, no trailing slash). No redirect URIs. Put `http://localhost:5173` in a separate development client, never in the production one.
5. Copy the client id into `VITE_GOOGLE_CLIENT_ID` for the build. Ignore the client secret the console shows; do not store it anywhere.
6. Before real users sign in, set the audience to "In production". While it is in "Testing" only listed test users can sign in and their consent lapses after 7 days. `drive.appdata` is a non-sensitive scope, so there is no scope review; the consent screen shows your domain until you also complete brand verification (optional).
7. Keep the project. Deleting it cuts people off from the data they saved (they can then only delete it in their Google account, Settings, Manage apps).

**What the build does with it.**

- The Google sign-in script (`https://accounts.google.com/gsi/client`) is loaded only when a person presses "Sign in with Google" (or Sync now, Retry, Delete everything while signed out). A visit loads nothing from Google.
- The page's Content-Security-Policy (a `<meta>` tag; GitHub Pages cannot set headers) names exactly `https://accounts.google.com/gsi/client`, `https://accounts.google.com/gsi/`, `https://accounts.google.com/gsi/style` and `https://www.googleapis.com`. `app/vite.config.ts` adds them to `index.html` in builds that have the feature. If you serve the page with real headers, send the same policy and add `frame-ancestors 'none'`.
- The feature is **off by default in every build** (the official site too, until it has been tested with a real Google account). Turn it on with `VITE_CLOUD_STORAGE=1` at build time. Off: no Drive row, no Google host in the policy, no code path that can load the script. `privacy.html` describes Drive as off by default; edit it if you switch the feature on.
- Origin rule (security review, section 3.4): no other site you do not fully control on the same origin, since it could request tokens with your client id and read the stored sessions.

**Test it.** `npm run e2e` runs `e2e/drive.spec.ts` against a fake Google (the sign-in script and the Drive API answered in memory by `e2e/support/fakeGoogle.ts`); it needs no account and no network. The spec runs only when `E2E_DRIVE=1` and the build has the flag: `cd app && VITE_CLOUD_STORAGE=1 npm run build && E2E_DRIVE=1 npx playwright test --project=prod e2e/drive.spec.ts`.

**Try it with a real Google account (owner test).** Locally: `cd app && VITE_CLOUD_STORAGE=1 npx vite --port 5173` (a development OAuth client with `http://localhost:5173` as an authorised origin, `VITE_GOOGLE_CLIENT_ID` set), a test Google account, synthetic recordings only. Without a local setup: run the `drive-preview` workflow (Actions, "drive-preview", Run workflow). It builds the site with the flag on, runs the Drive e2e against the fake Google, and uploads the build as the artifact `drive-preview-dist`, kept for 3 days. It is not published on the public site. Download it and serve it from an origin your OAuth client lists (for example `cd dist && python3 -m http.server 5173`). Check: sign-in without a blocked popup (`prompt:''` quiet re-sign-in), token expiry, and a recording played back from Drive (AudioWorklet under the CSP).

## Check your build

- End-to-end tests (Chromium, fake microphone): `cd app && npx playwright install --with-deps chromium && npm run e2e`.
- Network behaviour (a fresh visit asks Google for nothing; the sign-in script loads only on request): `E2E_BASE_URL=https://your.host/path/ npx playwright test --project=prod e2e/privacy.spec.ts` must pass against your deployment (own files only, no third-party hosts, nothing sent while offline).
- Everything is processed in the browser. Your host sees the requests for the site's files and for a reference clip when a user presses play, nothing else.

## Origin and storage

Browser storage belongs to the origin (scheme, host, port), not the path. Do not host Vocalotl on an origin that also serves other applications you do not control: they could read the stored sessions and recordings (`docs/assets-inventory.md`, section 6). A dedicated host name or account is best. Moving to a new origin starts with an empty store: use Settings, "Export" (with recordings) on the old address and "Import" on the new one.

## Versions

- Source revision: the commit you built (`git rev-parse HEAD`).
- Measurement method version: `app/src/lib/method.ts` (`METHOD_VERSION`); now 2 (resonance by `fuse`); sessions record the version that measured them, as provenance only.
- Validation: `data/validation/README.md`, `bench/RESULTS_v3.md`, `docs/research/`.
