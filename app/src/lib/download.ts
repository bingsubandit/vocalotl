// "Download recording (WAV)": the stored recording of a session as a WAV file, in the browser.
import { encodeWav } from './pcm';
import { loadAudio, type Session } from './storage';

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
