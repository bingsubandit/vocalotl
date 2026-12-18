// "Download recording (WAV)": the stored recording of a session as a WAV file, in the browser.
import { encodeWav } from './pcm';
import {
  exportJson,
  listAudio,
  listRecordingOnly,
  listSessions,
  loadAudio,
  type Session,
} from './storage';
import { loadGoal } from './goal';

export async function downloadRecording(session: Session): Promise<void> {
  const r = await loadAudio(session.id);
  if (!r) return;
  const url = URL.createObjectURL(
    new Blob([encodeWav(r.pcm, r.rate) as BlobPart], { type: 'audio/wav' }),
  );
  const a = document.createElement('a');
  a.href = url;
  a.download = `vocalotl-${session.createdAt.slice(0, 16).replace(/[:T]/g, '-')}.wav`;
  a.click();
  URL.revokeObjectURL(url);
}

/// The export file of every session (with their recordings if asked). Returns how many sessions it holds.
export async function downloadExport(withAudio: boolean): Promise<number> {
  const sessions = await listSessions();
  const alone = withAudio ? await listRecordingOnly() : [];
  const goal = loadGoal();
  if (!sessions.length && !alone.length && !goal) return 0;
  const blob = new Blob(
    [
      exportJson(
        sessions,
        withAudio ? await listAudio() : undefined,
        alone,
        goal,
      ),
    ],
    { type: 'application/json' },
  );
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `vocalotl-sessions-${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(a.href);
  return sessions.length + alone.length;
}
