// The perception estimate setting (M3c): 'ask' until the person chooses (the first result shows an invitation), then 'on' or 'off'.
// Kept in this browser only (listed in reset.ts). Nothing about it is sent anywhere.
export const PERCEPTION_KEY = 'vocalotl-perception';
export type PerceptionSetting = 'ask' | 'on' | 'off';

export const parsePerception = (text: string | null): PerceptionSetting =>
  text === 'on' || text === 'off' ? text : 'ask';

export function loadPerception(): PerceptionSetting {
  try {
    return parsePerception(localStorage.getItem(PERCEPTION_KEY));
  } catch {
    return 'ask';
  }
}
export function savePerception(v: PerceptionSetting) {
  try {
    if (v === 'ask') localStorage.removeItem(PERCEPTION_KEY);
    else localStorage.setItem(PERCEPTION_KEY, v);
  } catch {
    /* blocked storage: the choice lasts until the page closes */
  }
}
