# Storage destinations: the interface the build follows

Design input for M6 (`docs/plan.md`). Screens: `storage-review-1.md`. Goal: adding a storage place later is one new module and its sign-in screen, with no change to the result page, the Settings layout or the session flow.

## Interface

```ts
type Kind = 'none' | 'local' | 'cloud';
type DestinationStatus =
  | { state: 'connected' }
  | { state: 'needs-reconnect' }
  | { state: 'offline' }
  | { state: 'error'; message: string };

interface StorageDestination {
  id: string; // stable, stored in settings
  displayName: string; // "Google Drive"; the only place a place's name is written
  kind: Kind;
  needsConnection: boolean;
  status(): DestinationStatus;
  connect(): Promise<void>; // sign in to the provider; the sign-in screen is part of the module
  disconnect(): Promise<void>; // signs this browser out only
  put(blobId: string, bytes: Uint8Array, meta: BlobMeta): Promise<void>;  // meta.kind: 'recording' or 'progress'
  get(blobId: string): Promise<Uint8Array>;
  delete(blobId: string): Promise<void>;
  list(): Promise<BlobMeta[]>;
  usage?(): Promise<{ usedBytes: number; quotaBytes?: number }>;
}
```

`none` stores nothing (every call rejects), `local` is this browser, `cloud` needs a signed-in account.

## Rules

1. Three separate settings: `keepRecordings` (default off), `keepProgress` (default on) and `destinationId` (default This browser). Exactly one destination is active, and it holds both kinds of data: recordings and progress (sessions and results). The destination choice is disabled when both switches are off.
2. A cloud destination is a third-party sign-in provider (owner decision: "Yes sign in through the third parties"). `connect()` runs the provider's OAuth sign-in in the browser; signing in on another device restores access to the same files. Files live in the app's private folder in the user's own storage. There are no Vocalotl accounts, no Vocalotl server and no app-level encryption or recovery secret.
3. Moving between destinations is a move: copy, verify (read back and compare), then delete the source. It runs from a resumable queue, so a closed tab or a failure continues later and never loses the only copy.
4. Choosing a cloud destination without being signed in keeps data on this device until sign-in, then uploads it. The pending-upload buffer is shared code, not per destination. A new recording waits in it on this device until the active cloud destination has it, then it is deleted locally. It also drives "Waiting to upload" and "Upload failed".
5. The UI reads only `displayName`, `kind`, `needsConnection` and `status()`. Lists render one row per registered cloud destination under "Cloud storage" (first use, Settings, the delete and disconnect rows, status lines as "Saved to {place}"). Generic strings say "cloud storage"; a destination's name appears only in its own row, its sign-in step and status lines.
6. Adding a destination: one module implementing the interface, one sign-in screen, one registry entry. Nothing else changes. A contract test suite runs every registered module through put, get, list, delete and a failure path.
7. Playback of a cloud recording fetches it with `get` on demand into memory (the session page shows "Loading from Google Drive").
