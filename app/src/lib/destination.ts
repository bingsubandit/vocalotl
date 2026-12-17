// Storage destinations (design: docs/design/storage-architecture.md). The app talks to the interface; "This browser" and
// Google Drive are the two implementations. The registry, the active destination and what a finished take stores live here.
import { FEATURES } from './features';
import { driveDestination } from './drive/destination';
import { STORE_RATE } from './pcm';
import { savePlan, type StorageSettings } from './storageSettings';
import type { RecordingOnlyRow, Session } from './storage';
import {
  blobId,
  browserDestination,
  type StorageDestination,
} from './destinationBase';

export { blobId, browserDestination };
export type {
  BlobMeta,
  DestinationStatus,
  Kind,
  StorageDestination,
} from './destinationBase';

const enc = new TextEncoder();

/// Every destination the build offers, in the order the UI lists them (This browser first, then cloud storage).
export function registeredDestinations(): StorageDestination[] {
  return FEATURES.cloudStorage
    ? [browserDestination, driveDestination]
    : [browserDestination];
}

/// The active destination. An id this build does not know (a setting from a newer build) keeps data in this browser.
export function activeDestination(
  settings: Pick<StorageSettings, 'destinationId'>,
): StorageDestination {
  return (
    registeredDestinations().find((d) => d.id === settings.destinationId) ??
    browserDestination
  );
}

export interface TakeOutcome {
  /// The session is stored.
  progressSaved: boolean;
  /// The recording is stored.
  recordingSaved: boolean;
  /// The recording is stored without results: a minimal row stands for it (`RecordingOnlyRow`).
  recordingOnly: boolean;
  /// The recording was meant to be stored but the destination refused it (for example no space).
  recordingFailed: boolean;
}

/// Store a finished take as the settings say: the recording only if `keepRecordings`, the result only if `keepProgress`.
/// Anything not stored is not written anywhere (it stays in memory with the caller). A recording kept without progress
/// is stored on its own, without a session row. Throws when the result is meant to be stored and cannot be.
export async function saveTake(
  settings: Pick<
    StorageSettings,
    'keepRecordings' | 'keepProgress' | 'destinationId'
  >,
  session: Session,
  pcm: Int16Array | null,
  dest: StorageDestination = activeDestination(settings),
): Promise<TakeOutcome> {
  const plan = savePlan(settings);
  const out: TakeOutcome = {
    progressSaved: false,
    recordingSaved: false,
    recordingOnly: false,
    recordingFailed: false,
  };
  if (plan.recording && pcm) {
    try {
      await dest.put(
        blobId('recording', session.id),
        new Uint8Array(pcm.buffer, pcm.byteOffset, pcm.byteLength),
        { kind: 'recording', id: session.id, bytes: pcm.byteLength },
      );
      out.recordingSaved = true;
    } catch {
      out.recordingFailed = true; // quota or a blocked store: the numbers can still be kept
    }
  }
  if (!plan.progress && out.recordingSaved) {
    // a recording kept without results: a minimal row, so it can be listed and deleted
    const row: RecordingOnlyRow = {
      id: session.id,
      createdAt: session.createdAt,
      source: session.source,
      fileName: session.fileName,
      device: session.device,
      appVersion: session.appVersion,
      recordingOnly: true,
      durationS: pcm!.length / STORE_RATE,
      audio: { rate: STORE_RATE, samples: pcm!.length, bytes: pcm!.byteLength },
    };
    try {
      await dest.put(
        blobId('progress', session.id),
        enc.encode(JSON.stringify(row)),
        { kind: 'progress', id: session.id },
      );
      out.recordingOnly = true;
    } catch (e) {
      await dest.delete(blobId('recording', session.id)).catch(() => {});
      out.recordingSaved = false;
      throw e;
    }
  }
  if (plan.progress) {
    const s: Session = out.recordingSaved
      ? {
          ...session,
          audio: {
            rate: STORE_RATE,
            samples: pcm!.length,
            bytes: pcm!.byteLength,
          },
        }
      : { ...session, audio: undefined };
    try {
      await dest.put(
        blobId('progress', session.id),
        enc.encode(JSON.stringify(s)),
        { kind: 'progress', id: session.id },
      );
      out.progressSaved = true;
    } catch (e) {
      if (out.recordingSaved)
        await dest.delete(blobId('recording', session.id)).catch(() => {});
      throw e;
    }
  }
  return out;
}

/// How a destination is named in a sentence: "this browser", or the provider's name ("Google Drive").
export const placeName = (
  d: Pick<StorageDestination, 'kind' | 'displayName'>,
) => (d.kind === 'local' ? d.displayName.toLowerCase() : d.displayName);
