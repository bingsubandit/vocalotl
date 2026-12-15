// Delete on the result page, with Undo. Nothing is destroyed when Delete is pressed: the session stays stored and the
// page shows it from memory. The delete is carried out when the Undo toast closes, when the person leaves the page, or
// when the page closes; Undo before that simply drops the request.
import { bumpSessions } from './sessionsStore.svelte';
import { deleteSession, loadAudio, memoryAudio, type Session } from './storage';

/// `session`: the session whose delete was asked (also kept after the delete, so the page can keep showing it from
/// memory); `committed`: the stored copy is gone.
export const pendingDelete = $state<{
  session: Session | null;
  committed: boolean;
}>({ session: null, committed: false });

/// Ask to delete `s` (a session as the page shows it). Its recording, if stored, is held in memory for the player.
export async function requestDelete(s: Session) {
  await commitDelete();
  if (s.audio && !memoryAudio.has(s.id)) {
    const a = await loadAudio(s.id);
    if (a) memoryAudio.set(s.id, a);
  }
  pendingDelete.session = s;
  pendingDelete.committed = false;
}

/// Carry out the delete now (toast closed, page left, page closing).
export async function commitDelete() {
  const s = pendingDelete.session;
  if (!s || pendingDelete.committed) return;
  pendingDelete.committed = true;
  await deleteSession(s.id);
  bumpSessions();
}

/// Drop the request: the session is as it was. Returns false when it was already deleted.
export function undoDelete(): boolean {
  const s = pendingDelete.session;
  if (!s || pendingDelete.committed) return false;
  if (s.audio) memoryAudio.delete(s.id); // the stored recording plays again
  pendingDelete.session = null;
  return true;
}

/// Forget the request after the page is left (commit first).
export async function endDelete() {
  await commitDelete();
  const s = pendingDelete.session;
  if (s) memoryAudio.delete(s.id);
  pendingDelete.session = null;
  pendingDelete.committed = false;
}
