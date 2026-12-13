// The chosen microphone is remembered in this browser (localStorage, like the theme). A device that is gone falls back
// to the default one (openMic).
const KEY = 'vocalotl-mic';
export function savedMic(): string | undefined {
  try {
    return localStorage.getItem(KEY) ?? undefined;
  } catch {
    return undefined;
  }
}
export function rememberMic(id: string | undefined) {
  try {
    if (id) localStorage.setItem(KEY, id);
    else localStorage.removeItem(KEY);
  } catch {
    /* private mode: the choice is just not remembered */
  }
}
export interface MicInfo {
  id: string;
  label: string;
}
/// The audio inputs. Labels are only given after the microphone permission, so call this after openMic.
export async function listMics(): Promise<MicInfo[]> {
  if (!navigator.mediaDevices?.enumerateDevices) return [];
  const all = await navigator.mediaDevices.enumerateDevices();
  const ins = all.filter(
    (d) =>
      d.kind === 'audioinput' && d.deviceId && d.deviceId !== 'communications',
  );
  // "default" is an alias of a real device that is listed too (same group): keep the alias, drop its twin
  const def = ins.find((d) => d.deviceId === 'default');
  const list = def
    ? [def, ...ins.filter((d) => d !== def && d.groupId !== def.groupId)]
    : ins;
  return list.map((d, i) => ({
    id: d.deviceId,
    label: d.label || `Microphone ${i + 1}`,
  }));
}
