# Google Drive storage: security review and sign-in design

AI security review (owner decision, 2026-12-15: done by an AI review agent, not an independent human review). Written 2026-12-15. Research and documentation only: no app code changed.

Inputs: `storage-architecture.md`, `storage-review-2.md`, `docs/assets-inventory.md` section 6, `docs/plan.md` (M6), `app/index.html`, `app/vite.config.ts`, `app/src/lib/destination.ts`, `app/src/lib/storage.ts`, `.github/workflows/pages.yml` and the live headers of https://vocalotl.github.io/vocalotl/.

Sources are listed at the end, numbered [1] to [27]. A claim marked **(unverified)** comes from developer reports or from behaviour that Google does not document. The build must test it.

## Fixed owner decisions

- Sign-in is through third parties only. Google first, others later.
- Files go in the app's private folder in the user's own Drive.
- No Vocalotl accounts and no server.
- No app-level encryption.
- Recordings are optional and off by default.
- The data model and `destinationId` follow `storage-architecture.md`. Cloud rows sit behind `FEATURES.cloudStorage`.

## Summary

| Topic        | Recommendation                                                                                                     |
| ------------ | ------------------------------------------------------------------------------------------------------------------ |
| Sign-in flow | Google Identity Services (GIS) token model, popup, `prompt: ''`. No refresh token. Token in memory only.           |
| Scope        | `drive.appdata` only. Nothing else (no `openid`, `email` or `profile`).                                            |
| CSP          | Add a `<meta>` CSP before GIS ships. Proposed policy in section 3.1.                                               |
| GIS script   | Load it only when the user picks Google Drive or presses Sign in. Never on a fresh visit.                          |
| Writes       | One file per item, created with a pre-generated Drive id, so a retry never makes a duplicate. Read back to verify. |
| Sign out     | Drop the token. Do not revoke.                                                                                     |
| Delete all   | List, delete every file, check the list is empty, then revoke.                                                     |
| Owner setup  | One Cloud project, one Web client, one origin: `https://vocalotl.github.io`. Separate project for development.     |

Blocking items are in section 7. Owner decisions are in section 8.

## Terms used here

- **Access token:** a short-lived key that lets the app call the Drive API for the user. Whoever holds it can use it.
- **Refresh token:** a long-lived key that gets new access tokens without asking the user. The recommended flow has none.
- **Origin:** scheme plus host, here `https://vocalotl.github.io`. Browsers separate storage and scripts by origin, not by path.
- **CSP (Content Security Policy):** a list, sent with the page, of the places the page may load scripts and data from.
- **XSS (cross-site scripting):** someone else's script running inside this page.

---

## 1. Flow choice for a site with no server

### 1.1 The two options

**A. GIS token model.** `google.accounts.oauth2.initTokenClient` and `requestAccessToken()`. Google's own comparison table calls it the "implicit flow": no backend, no refresh token, and "a user gesture such as button press or clicking on a link is required" to get a new token [1]. Google rates its user security "Least" and recommends the code flow overall [1].

**B. Authorization code with PKCE from the browser.** PKCE is a one-time secret the browser makes for each sign-in so a stolen code cannot be used. RFC 9700 says public clients must use PKCE and should not use the implicit grant [5]. RFC 10017 (OAuth 2.0 for Browser-Based Applications, August 2026) goes further: browser clients "MUST use the Authorization Code grant type" and "MUST NOT use the Implicit grant type" [6].

### 1.2 Does Google allow B without a client secret?

Not for "Web application" clients, as far as can be established.

- The GIS code model sends the code to "your backend server" for the exchange [3]. It does not mention PKCE [3].
- Google's web-server guide lists `client_secret` as "Optional" in its token-exchange table, but does not mention PKCE there [4]. **(unverified)** whether a secretless exchange then succeeds.
- Developers report that Google's token endpoint answers `invalid_request: client_secret is missing` for Web clients, even with a PKCE verifier [7][8]. One forum post says Google "does not support public applications under the 'Web Application' profile" [8]. Some report the same error for Desktop clients [7][8]. No Google statement confirms or denies this **(unverified)**.
- Google's own legacy implicit-flow page now says the implicit grant "is considered insecure" and points to "the Authorization Code flow with PKCE" via the GIS code model [2]. That code model still needs a backend [3].

So B needs either a server (excluded by owner decision) or a client secret shipped inside the public JavaScript. A shipped secret is not a secret. It would also bring a refresh token into the browser, which RFC 9700 says must be sender-bound or rotated [5]. Google does neither for this case **(unverified)**.

### 1.3 Token lifetime and later sessions

- Access tokens are short-lived "by design" [9]. The lifetime arrives as `expires_in`, in seconds [10]. It is about one hour in practice (`3599`) **(unverified as a fixed value; always read `expires_in`)**.
- No refresh token. "Automatic refresh of expired access tokens has been removed" [11].
- `prompt: ''` asks for consent only the first time [10]. The default is `'select_account'`, which shows the account chooser every time [10].
- A new token still needs a user gesture. GIS always opens a popup, even with `prompt: ''` or `'none'`. With an active Google session and existing consent, the popup opens and closes by itself. Without a click, the browser blocks it [12] **(unverified, developer reports; `error_callback` gets `popup_failed_to_open` [10])**.
- Across reloads and new tabs: the token is gone (memory only, section 3.3). The Drive row shows "needs reconnect" and one click gets a new token.

### 1.4 Recommendation: A, the GIS token model

Reasons:

1. B is not possible without a server or a published secret.
2. RFC 10017 notes that once malicious script runs in the page, "the attacker will still be able to request a new set of tokens", whatever the storage [6]. The real defence is keeping hostile script out (section 3.1), not the flow.
3. The main weaknesses of the classic implicit flow are tokens in the URL fragment, browser history and referrer headers [6]. The GIS popup returns the token to a JavaScript callback, not to a URL of this site **(unverified as to GIS internals; the build must check that no token appears in `location`)**.
4. No refresh token means a stolen token works for about an hour at most, and only on the app's hidden folder (section 2).

This deviates from RFC 10017 section 7.2. The owner must accept that (section 8, decision 1). Review again if Google supports secretless PKCE for browser clients.

Settings for `initTokenClient`:

| Setting                  | Value                                                          | Why                                                           |
| ------------------------ | -------------------------------------------------------------- | ------------------------------------------------------------- |
| `client_id`              | build-time `VITE_GOOGLE_CLIENT_ID`                             | Public value. Self-hosters set their own.                     |
| `scope`                  | `https://www.googleapis.com/auth/drive.appdata`                | Section 2.                                                    |
| `prompt`                 | `''` (`'select_account'` on first sign-in, and after Sign out) | Quiet reconnect; account choice when it matters.              |
| `include_granted_scopes` | `false`                                                        | Defaults to `true` [10]. Keeps each token to this scope only. |
| `callback`               | checks `hasGrantedAllScopes(resp, DRIVE_APPDATA)` [10]         | A user can untick the scope. Then the app is not connected.   |
| `error_callback`         | maps `popup_failed_to_open`, `popup_closed`, `unknown` [10]    | Each has a failure state in section 4.                        |
| `state`                  | not set                                                        | Google: "Not recommended" for the token client [10].          |
| `login_hint`             | not set                                                        | It needs the email, which needs another scope. Not worth it.  |

`enable_granular_consent` is deprecated and has no effect [10].

---

## 2. Scope

### 2.1 What each scope gives

| Scope           | Access                                                                                    | Google class           |
| --------------- | ----------------------------------------------------------------------------------------- | ---------------------- |
| `drive.appdata` | "View and manage the app's own configuration data in your Google Drive" [13]              | Non-sensitive [13][14] |
| `drive.file`    | Files the app creates, or files the user opens with it or picks in the Google Picker [13] | Non-sensitive [13]     |

The app data folder [14]:

- "is only accessible by your app and its contents are hidden from the user and from other Google Drive apps".
- "can't be accessed using the Drive user interface".
- files in it cannot be shared or moved out (`notSupportedForAppDataFolderFiles`), and cannot be trashed. A delete is final.
- "Only the app that created the data can access it." The app is the Cloud project. A self-hosted copy with its own client id gets a different, empty folder.
- "Users can also delete your app's data folder manually."

### 2.2 What "the user can see and delete their files" means with `drive.appdata`

- In Drive itself, the user does not see the files. They can see the app, its hidden data size and delete it: Drive, Settings, Manage apps, the app's Options, "Delete hidden app data" [21] **(unverified: only university help pages and blogs describe this menu; no Google help page found)**. The same menu has "Disconnect from Drive".
- Whether hidden app data counts towards the user's storage quota is not stated by Google [14] **(unverified; the help pages above suggest it does)**.
- So "see and delete" must happen in Vocalotl: the "View" list, "Download", per-item "Delete" and "Delete everything" in Settings (approved in `storage-review-2.md`). The privacy policy should also name the Manage apps route for people who no longer use the app.
- If the owner deletes the Cloud project, users can no longer reach their data through any app. They can only delete it in Manage apps. Export is the only way to keep a copy. The owner must keep the project (section 5).

### 2.3 `drive.file`, compared

- Visible in My Drive. The user can open, rename, move, share and trash the files.
- Risks: a user can share a recording folder by link by mistake; files edited outside the app reach the app as untrusted input; other apps with wide Drive access can read them.
- The user can see the files, but the raw files (JSON and audio) mean little outside the app.

### 2.4 Verification and the user cap

- Both scopes are non-sensitive. Non-sensitive scopes "only require basic" verification [13].
- The unverified-app screen and the 100-user cap apply to sensitive and restricted scopes that are not approved [15][16]. They do not apply here.
- Publishing status matters. In "Testing", only up to 100 listed test users can sign in, they see a warning, and their consent ends after 7 days [16]. The app must be set to "In production" before launch [16].
- Brand verification is needed to show the app name and logo on the consent screen [17]. It needs a homepage and a privacy policy on the same domain, the domain listed under authorised domains, and ownership proved in Search Console [17].
- `github.io` is on the public suffix list, so the "top private domain" for this site is `vocalotl.github.io` itself [17]. Search Console can verify a URL-prefix property for it with an HTML file or meta tag **(unverified that Google's brand check accepts a URL-prefix property on `github.io`)**.
- Without brand verification, the consent screen shows the domain, not the name and logo **(unverified; one Google page says only that users may trust the request less [17])**.

### 2.5 Recommendation: `drive.appdata` only

Consequences, plainly:

- The files are out of sight. Deleting them depends on the app or on Manage apps.
- A stolen token can only touch Vocalotl's hidden folder. It cannot read the user's other Drive files.
- Users cannot share a recording by mistake.
- The privacy policy and the Drive row must not say "you can see your files in Drive".

---

## 3. Threat model and mitigations

Assets: the access token, recordings (voice, which identifies a person), results and session history, the pending-upload buffer in IndexedDB, the Cloud project and its OAuth client.

Attackers: hostile script in the page (XSS or a compromised dependency), a hostile site that frames or links to Vocalotl, the next person at a shared computer, someone who controls the user's Google account, Google itself, a compromised build pipeline.

### 3.1 XSS and token theft; the CSP

Current state, checked 2026-12-15:

- `app/index.html` has no CSP. The built page has no CSP.
- The live response headers (`curl -I https://vocalotl.github.io/vocalotl/`) have no `Content-Security-Policy`, `X-Frame-Options`, `Referrer-Policy` or COOP. They do have `access-control-allow-origin: *`.
- GitHub Pages cannot set headers, so only a `<meta http-equiv="Content-Security-Policy">` is possible [18].
- A meta policy cannot use `frame-ancestors`, `report-uri` or `sandbox`, and does not cover content parsed before it [19]. It must be the first element after `<meta charset>`.
- No `{@html}` or `innerHTML` in `app/src` (checked). Svelte escapes text by default. Keep it that way with a lint rule.
- The page already needs: WebAssembly (`WebAssembly.instantiate` in `dsp.ts`, needs `'wasm-unsafe-eval'` [19]), a module Worker (`client.ts`), an AudioWorklet loaded from a `blob:` URL (`capture.ts`), and `blob:` audio playback and downloads.

Proposed meta CSP (one line in the real file):

```
default-src 'self';
script-src 'self' 'wasm-unsafe-eval' https://accounts.google.com/gsi/client;
worker-src 'self';
connect-src 'self' https://www.googleapis.com https://accounts.google.com/gsi/;
frame-src https://accounts.google.com/gsi/;
style-src 'self' https://accounts.google.com/gsi/style;
style-src-attr 'unsafe-inline';
img-src 'self' data: blob:;
media-src 'self' blob:;
font-src 'self';
object-src 'none';
base-uri 'self';
form-action 'none'
```

Notes:

- The GIS hosts follow Google's CSP guidance [20]. Drive calls go to `www.googleapis.com` (uploads use `/upload/drive/v3`).
- Move the AudioWorklet source from a `blob:` URL to a static file, so `script-src` does not need `blob:`. `blob:` in `script-src` would let any injected code that can make a Blob run it. **(unverified: which directive browsers apply to `audioWorklet.addModule`; the CSP spec does not say [19]. Test in Chromium, Firefox and WebKit.)**
- `style-src-attr 'unsafe-inline'` allows inline `style=""` attributes that Svelte writes. If the build has none, drop it. Test it.
- `connect-src` must stay narrow. It is the main barrier against sending a token or recording to another host.
- Add `<meta name="referrer" content="no-referrer">`. No token is ever in a URL, but it costs nothing.
- No COOP header is possible, and none is needed: the default allows the GIS popup to talk back [20].
- Clickjacking: `frame-ancestors` is not possible in meta. Add a check at start-up: if `window.top !== window.self`, disable Sign in, Delete and Delete everything. "Delete everything" already needs typing DELETE.
- Violations cannot be reported to a server. The e2e suite must fail on any `securitypolicyviolation` event (section 6).

### 3.2 Supply chain

- **npm:** `app/package-lock.json` resolves 191 packages. Runtime dependencies are `@lucide/svelte`, `bits-ui`, `d3-*` and `idb`. CI uses `npm ci`. Add: Dependabot or `npm audit --omit=dev` in CI, and a review of every new runtime dependency.
- **No Google npm packages.** Call the Drive REST API with `fetch`. Do not add `gapi` or `googleapis`. The only Google code is the GIS script.
- **GIS script:** it must load from `https://accounts.google.com/gsi/client`. Google does not publish versioned URLs or hashes, so Subresource Integrity is not possible **(unverified that no hash or versioned URL exists)**. It runs with full rights in the page. Mitigations: load it only after the user picks Google Drive or presses Sign in (the plan's privacy test requires no third-party scripts on a fresh visit), pin its host in CSP, and never load it when `FEATURES.cloudStorage` is off.
- **Build pipeline:** `pages.yml` uses `actions/checkout@v4`, `actions/setup-node@v4` by tag, with `pages: write` and `id-token: write`. A compromised action could change the deployed site. Pin actions to full commit hashes. Protect the `github-pages` environment to `main`.

### 3.3 Token storage: memory or sessionStorage

| Option          | Survives reload | Readable by injected script    | Shared with other tabs |
| --------------- | --------------- | ------------------------------ | ---------------------- |
| Module variable | No              | Only while it runs in this tab | No                     |
| sessionStorage  | Yes, same tab   | Yes, any time later            | No                     |
| localStorage    | Yes             | Yes                            | Yes                    |

RFC 10017: in-memory storage "limits the exposure of the tokens to the current execution context only", and "none of these options can fully mitigate token exfiltration" [6]. OWASP: do not keep session keys in web storage, which "is always accessible by JavaScript" [22].

Recommendation: memory only, in one module-scoped variable in the Drive module. Never log it, never put it in a URL, IndexedDB, a Worker message or an error message. Clear it 60 seconds before `expires_in` ends, on any 401, on Sign out and on `pagehide`. Persist only non-secret facts: `destinationId = 'drive'` and the store id (section 3.9). The cost is one click per page load, which the GIS popup usually closes by itself.

### 3.4 Origin isolation

- The site is now on its own origin, `https://vocalotl.github.io` (`assets-inventory.md` section 6). The organisation root answers 404 (checked 2026-12-15).
- Any other repository in the `vocalotl` organisation with Pages turned on is served at `https://vocalotl.github.io/<repo>/`. That is the same origin. It would share IndexedDB and could request Drive tokens with Vocalotl's client id, because authorised origins have no path [2].
- Rules: no other Pages site in the organisation, including a `vocalotl.github.io` repository. Keep organisation membership to the owner. Turn on two-step verification for every member.
- `github.io` is on the public suffix list, so other `*.github.io` sites cannot set cookies for this site. Vocalotl uses no cookies.

### 3.5 Consent screen and privacy policy

- Google requires a privacy policy that "fully documents how your application interacts with user data", listed in the OAuth configuration [23]. For brand verification it must be on the same domain as the homepage, and the homepage must describe the app and link the policy [17].
- No privacy policy exists in the repo today (checked). A page at `https://vocalotl.github.io/vocalotl/privacy` (or similar) is needed. It is a visible page, so it goes through the UI design process in `AGENTS.md`.
- The policy must say: what goes to Drive (progress always when Drive is the place; recordings only if Keep recordings is on), that it is stored unencrypted in the user's Google account, that Vocalotl has no server and never receives it, how to delete it in the app and in Manage apps, and that Google's own policy covers Google's handling.

### 3.6 Revocation and "Delete everything"

- `google.accounts.oauth2.revoke(token, done)` removes all scopes the user gave the app, and needs a valid access token [10]. The raw revoke endpoint does not allow CORS [2]. Use the GIS function.
- Revoking does not delete files. Delete first, then revoke.
- Files in the app data folder cannot be trashed [14]. `files.delete` is final. "Delete everything" must say so in the confirm dialog (approved copy: 23 words).
- Order: list every file (`spaces=appDataFolder`, follow `nextPageToken`), delete each with backoff, list again, require zero, then revoke, then clear the local token and the store id. If any delete fails, stop before revoke, so a retry is still possible.

### 3.7 Shared or public computers

- Signing out of Vocalotl does not sign the browser out of Google. With `prompt: ''`, the next person at the same browser profile can press Sign in and reach the data with no password **(unverified that the popup closes without a prompt for a different person; it does for the same Google session)**.
- After Sign out, use `prompt: 'select_account'` for the next sign-in, so the account chooser shows.
- Recordings wait in this browser's IndexedDB until uploaded (pending-upload buffer). Sign out must offer to delete anything not yet uploaded.
- The Drive row line approved in round 2 covers the account side: "Anyone with access to your Google account can play these recordings."

### 3.8 What Google can see

The owner decided against app-level encryption. Plainly, this means:

- Google stores the recordings and results in a form Google's systems can read. What Google does with them is set by Google's terms and privacy policy, not by Vocalotl.
- Anyone who gets into the user's Google account can open Vocalotl and play the recordings.
- A work or school Google account is run by an administrator. The administrator may block the app or be able to reach the user's Drive data **(unverified for app data folders)**.
- Legal requests to Google can cover the data.
- Vocalotl itself never receives the data. There is no Vocalotl copy.

Conflict to fix: `docs/plan.md` M6 item 5 still says "on-device authenticated encryption with a user-held recovery secret" and scopes this review to "key derivation and storage, AEAD use". Its public wording says data "goes encrypted". With the owner's decision, that wording would be false. The plan must change before any of that text reaches the site (section 7).

### 3.9 Rate limits, partial writes and sync conflicts

Limits: 325,000 quota units per user per minute and 1,000,000 per project per minute. A list costs 100 units, an edit 50, a download 200 [24]. A sync of tens of files is far below this. Over the limit, Drive answers 403 "User rate limit exceeded" or 429. Retry with truncated exponential backoff: `min(2^n + random up to 1000 ms, 32 s)`, then stop after a set count [24]. Treat 5xx the same way.

Partial writes:

- One Drive file per item: `progress-<id>.json` and `recording-<id>.wav`, with `appProperties` `{ kind, id, v }`. No big shared index file that can be half-written.
- Get ids in advance with `files.generateIds?space=appDataFolder` [25]. Create with that id. A retry after a timeout then answers 409 and never makes a duplicate [26].
- Progress files are a few kB: multipart upload. A one-minute recording at 48 kHz, 16-bit, mono is about 5.8 MB: resumable upload above 5 MB [26]. A resumable session lasts one week; a 404 on resume means start again [26].
- After each upload, read back and compare bytes before the local copy goes (storage rule 3). Only then delete the item from the pending buffer.

Conflicts:

- Items are created once and rarely changed. Two devices make different ids, so new items never clash.
- "Update" on a session rewrites one file. Drive v3 has no documented conditional write (`If-Match`) [27] **(unverified)**. Use last-writer-wins, with a `revision` number inside the file. Before writing, read `headRevisionId`; if it changed since this device last read it, ask before overwriting. This check is not atomic; the window is small.
- Delete is final on Drive. A second device that still shows the item gets a 404 on `get` and drops it from its list.

Account switch: on first connect, write `store.json` with a random `storeId` and keep that id in this browser. On every connect, read it. If it differs, the user picked a different Google account. Ask before uploading anything pending. This needs no email and no extra scope.

### 3.10 Export and import

Export (`exportJson` in `app/src/lib/storage.ts`) writes sessions and, if chosen, recordings as base64 PCM in one JSON file. The file is as private as the recordings. It is unencrypted and the user decides where it goes. That is acceptable under the owner's decisions.

Import (`parseExportFull`) treats the file as untrusted but checks only a few fields. Before Drive ships, because imported items get uploaded:

- Cap the file size before reading (for example 500 MB) and fail with a plain message.
- Check `id` against one pattern (`^[A-Za-z0-9_-]{1,64}$`). Ids become Drive file names and `appProperties`.
- Range-check numbers: `rate` in 8,000–192,000; sample count and byte length agree.
- Copy only known fields into stored rows. Drop the rest.
- Apply the same checks to everything read back from Drive. A stolen token can write to the folder.
- Keep all imported text as escaped text. No `{@html}`.

---

## 4. Step-by-step flow

States map to `DestinationStatus` in `storage-architecture.md`: `connected`, `needs-reconnect`, `offline`, `error`.

### 4.1 Sign in

1. The user picks Google Drive under "Where to store", then presses "Sign in with Google".
2. The app loads `accounts.google.com/gsi/client` (first time in this page).
3. In the same click handler, `requestAccessToken({ prompt: 'select_account' })`.
4. Google shows account choice and consent for "the app's own configuration data".
5. The callback checks `hasGrantedAllScopes`. Token goes to memory.
6. Read or create `store.json` (section 3.9). Status `connected`.

Failures:

| Case                                    | Result                                                                                |
| --------------------------------------- | ------------------------------------------------------------------------------------- |
| Script fails to load (blocked, offline) | `error`: "Could not reach Google. Check your connection." Data stays in this browser. |
| `popup_failed_to_open`                  | `needs-reconnect`: tell the user to allow pop-ups for this site, then Retry.          |
| `popup_closed` or callback never runs   | Stay signed out. No message beyond the unchanged button (GIS may not call back [9]).  |
| Scope unticked                          | `needs-reconnect`: "Vocalotl needs access to its Drive folder to save there."         |
| `access_denied` or other OAuth error    | `error` with Retry.                                                                   |
| Different `storeId`                     | Ask before upload: which account to use. Nothing uploads until answered.              |

### 4.2 First sync

1. Build the queue from this browser: pending items, and, if the user chose Move, every local item.
2. For each item: generate id, upload, read back, compare, then delete the local copy.
3. Show "Waiting to upload" and "Upload failed" from the shared pending buffer.

Failures: 401 → drop token, `needs-reconnect`, keep the queue. 403 rate or 429 or 5xx → backoff, then "Upload failed" with Retry. 403 storage full → "Your Google storage is full." and keep the data here. Offline → `offline`, resume on `online`. Tab closed → the queue resumes next time (storage rule 3). Read-back mismatch → delete the Drive copy, keep the local one, retry once, then "Upload failed".

### 4.3 Later sessions

1. Page load: `destinationId` is `drive`, no token → `needs-reconnect`. No popup on load.
2. The user records as normal. Results and opted-in recordings go to the pending buffer.
3. On "Sign in with Google" (or Retry, or the Drive row): `requestAccessToken({ prompt: '' })`. The popup usually closes by itself.
4. Upload the queue. Lists and playback use `list` and `get` on demand.
5. Near expiry (under 5 minutes left), renew on the user's next click. Never renew without a click.

### 4.4 Sign out (this browser)

1. Drop the token and any in-memory list of Drive items.
2. If items are still pending: ask "Delete them from this browser, or keep them to upload later?"
3. Next sign-in uses `prompt: 'select_account'`.
4. No revoke. Drive files and Google consent stay.

### 4.5 Delete everything

1. Confirm dialog with typed DELETE (approved).
2. Needs a fresh token: if none, sign in first.
3. Delete this browser's data (existing reset), then every Drive file as in section 3.6.
4. List again; it must be empty. Then revoke. Then clear `storeId`.
5. On failure part-way: "Some files were not deleted." with Retry. Do not revoke. Show the count left.
6. Offline: refuse to start the Drive part. Say so.

### 4.6 Disconnect (remove access)

1. Revoke with the current token. Drop it. Clear `storeId`.
2. Files stay in Drive. Say where to delete them later: in Vocalotl after signing in again, or in Drive's Manage apps.
3. If revoke fails: tell the user to remove access at their Google account's third-party connections page.

Whether this is its own button is an owner decision (section 8).

---

## 5. Owner setup checklist

Use the Google account that will own Vocalotl long term. Turn on two-step verification first.

**Project**

1. Go to https://console.cloud.google.com/. Create a project named `vocalotl`.
2. APIs and Services, Library: enable "Google Drive API".

**Branding and audience** (Google Auth Platform)

3. Google Auth Platform, Branding:
   - App name: `Vocalotl`
   - User support email: an address the owner reads
   - App logo: optional (needs brand verification to show; no AI art)
   - Application home page: `https://vocalotl.github.io/vocalotl/`
   - Privacy policy link: the published policy URL (section 3.5)
   - Terms of service: optional
   - Authorised domains: `vocalotl.github.io`
   - Developer contact email: the owner's address
4. Audience: User type **External**. Do not choose Personal (it is permanent [16]).
5. Data Access: add one scope, `.../auth/drive.appdata`. Nothing else.

**Client**

6. Clients, Create client: type **Web application**, name `vocalotl-web`.
7. Authorised JavaScript origins: `https://vocalotl.github.io` only. No path, no trailing slash, no localhost.
8. Authorised redirect URIs: none.
9. Copy the client id. Add it as a repository variable `VITE_GOOGLE_CLIENT_ID` (GitHub, Settings, Secrets and variables, Actions, Variables). It is public; it is not a secret. Ignore the client secret; do not put it anywhere.

**Development**

10. Create a second project, `vocalotl-dev`, with the same scope, External, left in **Testing**, with the owner's account as a test user. Its client has origins `http://localhost:5173` and `http://localhost`. Never add localhost to the production client.

**Launch**

11. Audience: Publish app, to **In production**. Without this, only test users can sign in and consent ends after 7 days [16].
12. Optional, to show the name: Search Console, add a URL-prefix property `https://vocalotl.github.io/`, verify by HTML tag or file (a small site change), then Branding, Verify branding [17].
13. Keep the project. Deleting it cuts users off from their data (section 2.2).

---

## 6. Tests the build must have

All tests use synthetic audio and mocked Google endpoints only. No real Google account in CI.

**Mock**

- A fake `window.google.accounts.oauth2` (`initTokenClient`, `requestAccessToken`, `hasGrantedAllScopes`, `revoke`), injected in unit tests and served by Playwright `page.route` for `https://accounts.google.com/gsi/client`.
- A fake Drive at `https://www.googleapis.com/drive/v3` and `/upload/drive/v3`, in memory, with switches for 401, 403 rate, 403 storage full, 429, 500, timeout, 409 and a corrupted read-back.

**Unit (Vitest)**

1. The Drive module passes the shared destination contract suite (put, get, list, delete, failure path; storage rule 6).
2. Token is never written to localStorage, sessionStorage, IndexedDB, `location`, `console` or a Worker message (spy on all).
3. Token cleared on expiry, on 401, on Sign out and on `pagehide`.
4. Scope unticked → not connected.
5. Each `error_callback` type maps to the state in section 4.1.
6. Retry after timeout with a pre-generated id → 409 → treated as success, one file.
7. Backoff: 403 rate and 429 retry with growing waits, then stop.
8. Read-back mismatch keeps the local copy.
9. `storeId` mismatch blocks upload until the user answers.
10. Delete everything: one failed delete → no revoke; all done → empty list, then revoke, then local state cleared.
11. Import rejects: oversize file, bad id, `rate` out of range, mismatched lengths; drops unknown fields. Same validator for data read from Drive.
12. `FEATURES.cloudStorage` off → no Drive row, no GIS code path reachable.

**End-to-end (Playwright, production build)**

13. Fresh visit makes no request outside the origin, and does not load GIS (plan privacy test).
14. CSP: the meta tag is the first child after charset; no `securitypolicyviolation` events over the full flow (record, analyse, play, download, sign in, sync, delete).
15. A request to any host outside the CSP list is blocked (inject one).
16. Sign in → first sync → reload → `needs-reconnect` with no popup on load → Sign in → quiet reconnect → list matches.
17. Expired token mid-upload → `needs-reconnect`, queue kept, upload completes after reconnect.
18. Offline during sync → `offline`, then completes when back online.
19. Tab closed mid-move → reopened → move completes, nothing lost, no duplicates.
20. Sign out with pending items → both choices work; next sign-in shows the account chooser.
21. Delete everything with Drive connected → Drive empty, revoke called, local data gone.
22. Framed page (load in an iframe) → Sign in and Delete disabled.
23. Second "device" (new browser context, same fake account) sees the first device's items; a different fake account triggers the store-id question.
24. Popup blocked → the "allow pop-ups" message.
25. Axe accessibility check on every new state (as in storage review 2).

---

## 7. Blocking the build

1. **No CSP yet.** Add and pass the meta CSP (section 3.1) before the GIS script is ever loaded, including the AudioWorklet change.
2. **No privacy policy page.** Google requires one in the OAuth setup [23]. It is a visible page, so it needs mockups and owner approval first.
3. **Client id.** The owner must finish section 5 steps 1–9 and set `VITE_GOOGLE_CLIENT_ID`.
4. **Plan text conflicts** with "no app-level encryption" (`docs/plan.md` M6 item 5 and the release wording). Update before public copy is written.
5. **Origin rule.** Confirm no other Pages site will be added to the `vocalotl` organisation.
6. **A short spike against real Google** (owner's dev project, test account, synthetic data) to settle the unverified points: quiet popup with `prompt: ''`, token not in `location`, AudioWorklet and CSP, `expires_in` value.

## 8. Owner decisions

**Answered 2026-12-15 (owner, verbatim): "Drive: yes to all. You can handle privacy policy."** So: (1) the token model is accepted; (2) hidden app-folder files are accepted; (3) no separate Disconnect button: Sign out drops the token, and access is revoked only by "Delete everything" (the privacy policy says how to remove access in the Google account); (4) brand verification later, launch showing the domain; (5) the lead drafts the privacy policy, which still goes through mockups and owner approval. The owner made the production OAuth client; its id is `649540462469-jja9onkioqa2cqa9qk4omqvpetltdve5.apps.googleusercontent.com` (public, not a secret). The dev project (section 5 step 10) is not confirmed.

The questions as asked:

1. **Accept the token model** although RFC 10017 says browser apps must not use implicit-style flows. The only compliant path with Google needs a server, which is excluded.
2. **Accept hidden files** (`drive.appdata`): users see and delete them in Vocalotl or in Drive's Manage apps, not as files in Drive.
3. **Sign out vs Disconnect:** a separate "Disconnect" (revoke) button, or revoke only as part of "Delete everything". Recommendation: no separate button; say in the privacy policy how to remove access in the Google account. Fewer buttons matches review round 2.
4. **Brand verification:** do it (needs a Search Console file or tag on the site) or launch showing the domain only.
5. **Text for the privacy policy**, including the plain statement in section 3.8.

## Sources

Fetched or searched 2026-12-15.

1. Google, "Choose a user authorization model". https://developers.google.com/identity/oauth2/web/guides/choose-authorization-model
2. Google, "OAuth 2.0 for Client-side Web Applications" (implicit flow, authorised origins, revoke and CORS). https://developers.google.com/identity/protocols/oauth2/javascript-implicit-flow
3. Google, "Use the code model". https://developers.google.com/identity/oauth2/web/guides/use-code-model
4. Google, "Using OAuth 2.0 for Web Server Applications". https://developers.google.com/identity/protocols/oauth2/web-server
5. RFC 9700, OAuth 2.0 Security Best Current Practice, January 2025, sections 2.1.1, 2.1.2, 2.2, 2.3. https://www.rfc-editor.org/rfc/rfc9700.html
6. RFC 10017, OAuth 2.0 for Browser-Based Applications, August 2026, sections 5.1.3, 7.2, 8. https://www.rfc-editor.org/rfc/rfc10017.html
7. GitHub issues reporting "client_secret is missing" with PKCE, for example https://github.com/taylorwilsdon/google_workspace_mcp/issues/1008 and https://github.com/netbirdio/netbird/issues/5753 (developer reports)
8. Google Developer forums, "Authorization Code Flow without client secret". https://discuss.google.dev/t/authorization-code-flow-without-client-secret/168113 (developer reports)
9. Google, "Using the token model". https://developers.google.com/identity/oauth2/web/guides/use-token-model
10. Google, "Google Account Authorization JavaScript API reference". https://developers.google.com/identity/oauth2/web/reference/js-reference
11. Google, "Google Identity Services overview" (authorization). https://developers.google.com/identity/oauth2/web/guides/overview
12. Stack Overflow archive, "refresh google oauth2 token automatically" and "google oauth session lost after page reload". https://kiwix.lema.org/stackoverflow.com_en_all_2023-11/questions/72080698/refresh-google-oauth2-token-automatically (developer reports)
13. Google, "Choose Google Drive API scopes". https://developers.google.com/workspace/drive/api/guides/api-specific-auth
14. Google, "Store application-specific data". https://developers.google.com/workspace/drive/api/guides/appdata
15. Google Cloud Help, "Unverified apps". https://support.google.com/cloud/answer/7454865
16. Google Cloud Help, "Manage App Audience". https://support.google.com/cloud/answer/15549945
17. Google, "Submit for brand verification". https://developers.google.com/identity/protocols/oauth2/production-readiness/brand-verification
18. MDN, "Content Security Policy (CSP)". https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP
19. W3C, Content Security Policy Level 3, section 3.3 (meta) and keyword sources. https://www.w3.org/TR/CSP3/
20. Google, "Get your Google API client ID" (CSP and COOP for GIS). https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid
21. Brown University IT, "Cleaning up Google Drive" (Manage apps, Delete hidden app data). https://ithelp.brown.edu/kb/articles/cleaning-up-google-drive-2 (not a Google page)
22. OWASP, HTML5 Security Cheat Sheet, Local Storage. https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html
23. Google API Services User Data Policy. https://developers.google.com/terms/api-services-user-data-policy
24. Google, "Usage limits" (Drive API). https://developers.google.com/workspace/drive/api/guides/limits
25. Google, Drive API `files.generateIds`. https://developers.google.com/workspace/drive/api/reference/rest/v3/files/generateIds
26. Google, "Upload file data". https://developers.google.com/workspace/drive/api/guides/manage-uploads
27. Google Developer forums, "Drive API v3: supported If-Match contract for media-only file replacement?" https://discuss.google.dev/t/drive-api-v3-supported-if-match-contract-for-media-only-file-replacement/410305 (open question, no answer)
